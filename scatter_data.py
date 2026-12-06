"""Turn data/hot_hand_results.json into per-order scatter data (data/scatter_data_order{1,2,3}.json)."""

import json
import requests
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed

def get_player_headshot(player_name, cache={}):
    """Search ESPN for a player headshot URL."""
    if player_name in cache:
        return cache[player_name]
    
    try:
        # Search ESPN for the player
        search_url = "https://site.api.espn.com/apis/common/v3/search"
        params = {"query": player_name, "sport": "basketball", "league": "mens-college-basketball", "limit": 1}
        response = requests.get(search_url, params=params, timeout=10)
        data = response.json()

        # Dig into results for athlete headshot
        results = data.get("results", [])
        for result in results:
            items = result.get("contents", [])
            for item in items:
                headshot = item.get("images", [{}])[0].get("url", None)
                if headshot:
                    cache[player_name] = headshot
                    return headshot
    except Exception:
        pass

    cache[player_name] = None
    return None

def build_scatter_data(results_path="data/hot_hand_results.json", order=1, min_attempts=50, fetch_headshots=False, max_workers=10):
    """
    Build scatter plot data from hot_hand_results.json.
    
    Returns a list of dicts ready to be written to a JSON file
    that can be loaded by a chart or passed to a visualizer.

    Each entry looks like:
    {
        "player": "Jake Davis",
        "effect": 0.12,
        "p_value": 0.03,
        "significant": true,
        "total_attempts": 180,
        "headshot_url": "https://..."  # or null if not fetched
    }
    """
    with open(results_path, "r") as f:
        results = json.load(f)

    order_key = f"order_{order}"
    points = []

    for player, stats in results.items():
        o = stats.get(order_key)
        if not o:
            continue
        if stats["total_attempts"] < min_attempts:
            continue

        points.append({
            "player": player,
            "effect": o["hot_hand_effect"],
            "p_value": o["p_value"],
            "significant": o["significant"],
            "total_attempts": stats["total_attempts"],
            "headshot_url": None
        })

    # Fetch headshots in parallel if requested
    if fetch_headshots:
        print(f"Fetching headshots for {len(points)} players...")
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(get_player_headshot, p["player"]): i for i, p in enumerate(points)}
            for future in as_completed(futures):
                i = futures[future]
                points[i]["headshot_url"] = future.result()
        found = sum(1 for p in points if p["headshot_url"])
        print(f"  Found headshots for {found}/{len(points)} players")

    # Save to JSON for use in chart
    output_path = f"data/scatter_data_order{order}.json"
    with open(output_path, "w") as f:
        json.dump(points, f, indent=2)
    print(f"Saved {len(points)} players to {output_path}")

    return points


# --- Run it ---
if __name__ == "__main__":
    for order in (1, 2, 3):
        points = build_scatter_data(
            results_path="data/hot_hand_results.json",
            order=order,
            min_attempts=50,
            fetch_headshots=False   # set True to look up player headshots on ESPN (slow)
        )

        # Quick summary
        positive = sum(1 for p in points if p["effect"] > 0)
        negative = sum(1 for p in points if p["effect"] < 0)
        significant = sum(1 for p in points if p["significant"])
        print(f"\nOrder {order}:")
        print(f"Positive effect: {positive} players")
        print(f"Negative effect: {negative} players")
        print(f"Significant (p<0.05): {significant} players\n")