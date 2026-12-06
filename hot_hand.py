"""Hot hand study: fetch ESPN 3PT shot sequences, then test each player with Markov chains of order 1-3."""

import requests
import json
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from scipy.stats import chi2_contingency

# ─────────────────────────────────────────
# STEP 1: GET ALL GAME IDs
# ─────────────────────────────────────────

BASE_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard"
BASE_SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary"

CORE_API_URL = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events"

def get_game_ids_for_date(d):
    date_str = d.strftime("%Y%m%d")
    params = {
        "dates": date_str,
        "groups": 50,
        "limit": 300
    }
    try:
        response = requests.get(CORE_API_URL, params=params, timeout=10)
        data = response.json()

        # Core API returns refs, need to extract IDs from the $ref URLs
        items = data.get("items", [])
        ids = []
        for item in items:
            ref = item.get("$ref", "")
            if ref:
                # URL looks like: .../events/401856533
                game_id = ref.rstrip("/").split("/")[-1]
                ids.append(game_id)
        return date_str, ids
    except Exception as e:
        print(f"  Error on {date_str}: {e}")
        return date_str, []

def get_season_dates(season_start_year):
    dates = []
    current = date(season_start_year, 11, 1)
    end = date(season_start_year + 1, 4, 15)
    while current <= end:
        dates.append(current)
        current += timedelta(days=1)
    return dates

def get_all_game_ids(start_year=2000, end_year=2025, max_workers=20):
    all_games = {}

    for season_start in range(start_year, end_year + 1):
        season_key = f"{season_start}-{str(season_start + 1)[-2:]}"
        dates = get_season_dates(season_start)
        season_ids = []

        print(f"Fetching game IDs: {season_key} ({len(dates)} days)...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(get_game_ids_for_date, d): d for d in dates}
            for future in as_completed(futures):
                date_str, ids = future.result()
                if ids:
                    season_ids.extend(ids)

        before_dedup = len(season_ids)
        season_ids = list(set(season_ids))
        after_dedup = len(season_ids)

        if all_games:
            prev_key = list(all_games.keys())[-1]
            overlap = set(season_ids) & set(all_games[prev_key])
            if overlap:
                print(f"  WARNING: {len(overlap)} games overlap with {prev_key}")

        print(f"  -> {before_dedup} raw, {after_dedup} after dedup")
        all_games[season_key] = season_ids

        with open("data/game_ids.json", "w") as f:
            json.dump(dict(sorted(all_games.items())), f, indent=2)

    total = sum(len(ids) for ids in all_games.values())
    print(f"Done! {total} total games saved to game_ids.json\n")
    return all_games


# ─────────────────────────────────────────
# STEP 2: EXTRACT 3PT ATTEMPTS PER GAME
# ─────────────────────────────────────────

def parse_shooter_name(play_text):
    text = play_text.lower()
    if "makes" in text:
        return play_text.split(" makes")[0]
    elif "misses" in text:
        return play_text.split(" misses")[0]
    elif "made" in text:
        return play_text.split(" made")[0]
    elif "missed" in text:
        return play_text.split(" missed")[0]
    return None

def get_three_point_attempts(game_id):
    try:
        response = requests.get(BASE_SUMMARY_URL, params={"event": game_id}, timeout=10)
        data = response.json()
        plays = data.get("plays", [])
        player_shots = {}
        for play in sorted(plays, key=lambda x: int(x["sequenceNumber"])):
            if not play.get("shootingPlay"): continue

            text = play.get("text", "")
            text_lower = text.lower()
            if not any(term in text_lower for term in ["three point", "3-point", "3pt", "3-pt"]): continue
                
            name = parse_shooter_name(text)
            if not name: continue
                
            made = "1" if play["scoringPlay"] else "0"
            if name not in player_shots:
                player_shots[name] = ""
            player_shots[name] += made

        return player_shots
    except Exception as e:
        print(f"  Error on game {game_id}: {e}")
        return {}

def process_season(season_key, game_ids, max_workers=10):
    season_shots = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(get_three_point_attempts, gid): gid for gid in game_ids}
        for i, future in enumerate(as_completed(futures)):
            game_shots = future.result()
            for player, shots in game_shots.items():
                if player not in season_shots:
                    season_shots[player] = ""
                season_shots[player] += shots
            if i % 100 == 0:
                print(f"  {season_key}: {i}/{len(game_ids)} games done")

    return season_shots

def get_all_shot_strings(all_game_ids, max_workers=10):
    results_by_season = {}

    for season_key, game_ids in all_game_ids.items():
        print(f"\nProcessing season {season_key} ({len(game_ids)} games)...")
        results_by_season[season_key] = process_season(season_key, game_ids, max_workers)

        with open("data/shot_strings.json", "w") as f:
            json.dump(results_by_season, f, indent=2)
        print(f"  Saved.")

    return results_by_season


def build_transition_counts(shot_string, order=1):
    """Build transition counts for 1st, 2nd, or 3rd order Markov chains."""
    counts = defaultdict(lambda: defaultdict(int))
    for i in range(len(shot_string) - order):
        state = shot_string[i:i + order]
        next_shot = int(shot_string[i + order])
        counts[state][next_shot] += 1
    return counts

def transition_probabilities(counts):
    probs = {}
    for state, transitions in counts.items():
        total = sum(transitions.values())
        if total > 0:
            probs[state] = {k: v / total for k, v in transitions.items()}
    return probs

def significance_test(counts, state_a, state_b):
    """Chi-squared test comparing make probability between two states."""
    try:
        table = [
            [counts[state_a][0], counts[state_a][1]],
            [counts[state_b][0], counts[state_b][1]],
        ]
        if any(sum(row) == 0 for row in table):
            return None
        _, p_value, _, _ = chi2_contingency(table)
        return float(round(p_value, 4))
    except Exception:
        return None

def analyze_order(shots, order):
    """Analyze hot hand effect for a given Markov order."""
    if len(shots) < order + 10:
        return None

    counts = build_transition_counts(shots, order)
    probs = transition_probabilities(counts)

    if order == 1:
        # P(make | prev make) vs P(make | prev miss)
        p_after_make = probs.get("1", {}).get(1, 0)
        p_after_miss = probs.get("0", {}).get(1, 0)
        effect = p_after_make - p_after_miss
        p_value = significance_test(counts, "1", "0")
        return {
            "p_make_after_make": round(p_after_make, 3),
            "p_make_after_miss": round(p_after_miss, 3),
            "hot_hand_effect": round(effect, 3),
            "p_value": p_value,
            "significant": bool(p_value is not None and p_value < 0.05)
        }

    elif order == 2:
        # P(make | prev 2 made) vs P(make | prev 2 missed)
        p_after_mm = probs.get("11", {}).get(1, 0)  # made, made
        p_after_xx = probs.get("00", {}).get(1, 0)  # missed, missed
        p_after_mo = probs.get("10", {}).get(1, 0)  # made, missed
        p_after_om = probs.get("01", {}).get(1, 0)  # missed, made
        effect = p_after_mm - p_after_xx
        p_value = significance_test(counts, "11", "00")
        return {
            "p_make_after_2_makes": round(p_after_mm, 3),
            "p_make_after_2_misses": round(p_after_xx, 3),
            "p_make_after_make_miss": round(p_after_mo, 3),
            "p_make_after_miss_make": round(p_after_om, 3),
            "hot_hand_effect": round(effect, 3),
            "p_value": p_value,
            "significant": bool(p_value is not None and p_value < 0.05)
        }

    elif order == 3:
        # P(make | prev 3 made) vs P(make | prev 3 missed)
        p_after_mmm = probs.get("111", {}).get(1, 0)  # made, made, made
        p_after_xxx = probs.get("000", {}).get(1, 0)  # missed, missed, missed
        p_after_mmx = probs.get("110", {}).get(1, 0)  # made, made, missed
        p_after_xxm = probs.get("001", {}).get(1, 0)  # missed, missed, made
        effect = p_after_mmm - p_after_xxx
        p_value = significance_test(counts, "111", "000")
        return {
            "p_make_after_3_makes": round(p_after_mmm, 3),
            "p_make_after_3_misses": round(p_after_xxx, 3),
            "p_make_after_make_make_miss": round(p_after_mmx, 3),
            "p_make_after_miss_miss_make": round(p_after_xxm, 3),
            "hot_hand_effect": round(effect, 3),
            "p_value": p_value,
            "significant": bool(p_value is not None and p_value < 0.05)
        }

def analyze_hot_hand(results_by_season, min_attempts=50):
    player_shots_combined = defaultdict(str)
    for season_key, players in results_by_season.items():
        for player, shots in players.items():
            player_shots_combined[player] += shots

    results = {}
    for player, shots in player_shots_combined.items():
        if len(shots) < min_attempts:
            continue

        results[player] = {
            "total_attempts": len(shots),
            "order_1": analyze_order(shots, order=1),
            "order_2": analyze_order(shots, order=2),
            "order_3": analyze_order(shots, order=3),
        }

    return results

def print_hot_hand_results(results, top_n=20, order=1):
    order_key = f"order_{order}"
    print(f"\n{'='*65}")
    print(f"HOT HAND ANALYSIS — Order {order} — Top {top_n} players")
    print(f"{'='*65}")

    sortable = [
        (player, stats) for player, stats in results.items()
        if stats.get(order_key) is not None
    ]
    sortable.sort(key=lambda x: -x[1][order_key]["hot_hand_effect"])

    for player, stats in sortable[:top_n]:
        o = stats[order_key]
        sig = "* SIGNIFICANT" if o["significant"] else ""
        print(f"\n{player} ({stats['total_attempts']} attempts)")
        for k, v in o.items():
            if k not in ("significant",):
                print(f"  {k}: {v}")
        print(f"  {sig}")


# ─────────────────────────────────────────
# FILTERING
# ─────────────────────────────────────────

def filter_hot_hand(min_effect=None, max_effect=None, min_attempts=None,
                    significant_only=False, top_n=None, order=1):

    with open("data/hot_hand_results.json", "r") as f:
        results = json.load(f)

    order_key = f"order_{order}"
    filtered = []

    for player, stats in results.items():
        o = stats.get(order_key)
        if o is None:
            continue
        if min_effect is not None and o["hot_hand_effect"] < min_effect:
            continue
        if max_effect is not None and o["hot_hand_effect"] > max_effect:
            continue
        if min_attempts is not None and stats["total_attempts"] < min_attempts:
            continue
        if significant_only and not o["significant"]:
            continue
        filtered.append((player, stats))

    filtered.sort(key=lambda x: -x[1][order_key]["hot_hand_effect"])

    if top_n is not None:
        filtered = filtered[:top_n]

    print(f"\n{len(filtered)} players match filters (Order {order}):")
    print(f"{'='*65}")
    for player, stats in filtered:
        o = stats[order_key]
        sig = "* SIGNIFICANT" if o["significant"] else ""
        print(f"\n{player} ({stats['total_attempts']} attempts)")
        for k, v in o.items():
            if k != "significant":
                print(f"  {k}: {v}")
        if sig:
            print(f"  {sig}")

    return dict(filtered)


# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────

if __name__ == "__main__":

    # --- Step 1: Get game IDs (skip if already saved) ---
    try:
        with open("data/game_ids.json", "r") as f:
            all_game_ids = json.load(f)
        print(f"Loaded game_ids.json ({sum(len(v) for v in all_game_ids.values())} games)")
    except FileNotFoundError:
        print("game_ids.json not found, fetching...")
        all_game_ids = get_all_game_ids(start_year=2000, end_year=2025)

    # --- Step 2: Get shot strings (skip if already saved) ---
    try:
        with open("data/shot_strings.json", "r") as f:
            results_by_season = json.load(f)
        print("Loaded shot_strings.json")
    except FileNotFoundError:
        print("shot_strings.json not found, fetching...")
        results_by_season = get_all_shot_strings(all_game_ids)

    # --- Step 3: Analyze ---
    print("\nRunning hot hand analysis...")
    results = analyze_hot_hand(results_by_season, min_attempts=50)

    with open("data/hot_hand_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Saved to hot_hand_results.json")

    # --- Step 4: Print top players for each order ---
    # print_hot_hand_results(results, top_n=10, order=1)
    # print_hot_hand_results(results, top_n=10, order=2)
    # print_hot_hand_results(results, top_n=10, order=3)

    # --- Step 5: Filter examples — change these as needed ---
    print("\n--- Filter: Order 1 ---")
    filter_hot_hand(min_effect=0.05, min_attempts=100, significant_only=True, top_n=20, order=1)

    # print("\n--- Filter: Order 2 ---")
    # filter_hot_hand(min_effect=0.05, min_attempts=100, significant_only=True, top_n=20, order=2)

    # print("\n--- Filter: Order 3 ---")
    # filter_hot_hand(min_effect=0.05, min_attempts=100, significant_only=True, top_n=20, order=3)