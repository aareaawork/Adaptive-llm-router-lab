import json

with open("results.json", encoding="utf-8") as f:
    results = json.load(f)

for qid in [22, 25, 27, 30]:
    key = f"{qid}_small"
    print(f"\nQUESTION ID: {qid}")
    print("ANSWER:")
    print(results[key]["answer"])
    print("-" * 50)