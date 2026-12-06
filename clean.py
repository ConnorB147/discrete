import json

with open("game_ids.json", "r") as f:
    data = json.load(f)

cleaned = {}
for season, ids in data.items():
    cleaned[season] = [id.split("?")[0] for id in ids]

with open("game_ids.json", "w") as f:
    json.dump(cleaned, f, indent=2)

print("Done cleaning game_ids.json")