import json
from collections import Counter, defaultdict
from pathlib import Path

from langdetect import DetectorFactory, detect

DetectorFactory.seed = 0

# langue de référence de chaque document
PRIMARY = {
    "manuel_moteur_a": "fr",
    "manuel_pompe_a": "en",
    "manuel_pompe_b": "en",
}

f = Path("data/chunks.json")
chunks = json.loads(f.read_text(encoding="utf-8"))

by_page = defaultdict(list)
for c in chunks:
    by_page[(c["document_id"], c["page"])].append(c)

for (doc_id, page), group in by_page.items():
    votes = Counter()
    for c in group:
        try:
            votes[detect(c["text"])] += len(c["text"])
        except Exception:
            pass
    lang = votes.most_common(1)[0][0] if votes else "unknown"
    for c in group:
        c["lang"] = lang
        c["primary"] = (lang == PRIMARY.get(doc_id))

f.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")

for doc_id in PRIMARY:
    docs = [c for c in chunks if c["document_id"] == doc_id]
    prim = [c for c in docs if c["primary"]]
    pages = sorted({c["page"] for c in prim})
    print(f"{doc_id} : {len(prim)}/{len(docs)} passages primaires, "
          f"{len(pages)} pages (de {pages[0]} à {pages[-1]})" if pages else f"{doc_id} : aucun")