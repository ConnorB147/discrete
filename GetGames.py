import requests
import json
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/womens-college-basketball/scoreboard"

def get_game_ids_for_date(d):
    date_str = d.strftime("%Y%m%d")
    params = {
        "dates": date_str,
        "groups": 50,
        "limit": 200
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()
        ids = [event["id"] for event in data.get("events", [])]
        return date_str, ids
    except Exception as e:
        print(f"  Error on {date_str}: {e}")
        return date_str, []

def get_season_dates(season_start_year):
    """Generate all dates in a college basketball season."""
    dates = []
    current = date(season_start_year, 11, 1)
    end = date(season_start_year + 1, 4, 15)
    while current <= end:
        dates.append(current)
        current += timedelta(days=1)
    return dates

def get_all_game_ids(start_year=2025, end_year=2026, max_workers=20):
    all_games = {}

    for season_start in range(start_year, end_year + 1):
        season_key = f"{season_start}-{str(season_start + 1)[-2:]}"
        dates = get_season_dates(season_start)
        season_ids = []

        print(f"Fetching {season_key} ({len(dates)} days)...")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(get_game_ids_for_date, d): d for d in dates}
            for future in as_completed(futures):
                date_str, ids = future.result()
                if ids:
                    season_ids.extend(ids)

        season_ids = list(set(season_ids))  # deduplicate
        all_games[season_key] = season_ids
        print(f"  -> {len(season_ids)} games found")

        # Save after each season
        with open("game_ids.json", "w") as f:
            json.dump(dict(sorted(all_games.items())), f, indent=2)

    total = sum(len(ids) for ids in all_games.values())
    print(f"\nDone! {total} total games. Saved to game_ids.json")
    return all_games

if __name__ == "__main__":
    all_games = get_all_game_ids(start_year=2025, end_year=2026)