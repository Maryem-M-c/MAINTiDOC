import json
from pathlib import Path

chunks = {c["chunk_id"]: c for c in
          json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))}
path = Path("eval/candidates.json")
items = json.loads(path.read_text(encoding="utf-8"))

for i, it in enumerate(items):
    if it["verifie"] is not None:
        continue
    print("\n" + "=" * 70)
    print(f"[{i + 1}/{len(items)}] {it['document_id']} page {it['page']}")
    print("QUESTION :", it["question"])
    print("-" * 70)
    print(chunks[it["chunk_id"]]["text"][:900])
    r = input("\nLa réponse est dans ce passage ? (o/n/s=passer/q=quitter) : ").strip().lower()
    if r == "q":
        break
    if r == "o":
        it["verifie"] = True
    elif r == "n":
        it["verifie"] = False
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

ok = sum(1 for x in items if x["verifie"] is True)
print(f"\n{ok} questions vérifiées sur {len(items)}.")