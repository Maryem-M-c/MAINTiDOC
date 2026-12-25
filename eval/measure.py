import json
import math
import re
import time
import unicodedata
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue
from sentence_transformers import CrossEncoder, SentenceTransformer

CACHE = "D:/maintidoc/models/huggingface"
COLLECTION = "maintidoc"
GROUP = "responsables"
USE_FAMILY = False
DEPTH = 20            # candidats récupérés, puis reclassés
RERANKER = "BAAI/bge-reranker-v2-m3"

FAMILY_KEYWORDS = {
    "pompe": ["pompe", "pompes", "pump", "paco", "pip", "submersible"],
    "moteur": ["moteur", "moteurs", "motor", "abb"],
}


def squash(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s).lower())


def detect_family(q):
    words = set(re.findall(r"\w+", q.lower()))
    found = [f for f, kws in FAMILY_KEYWORDS.items() if words & set(kws)]
    return found[0] if len(found) == 1 else None


chunks = json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))
by_text = {}
for c in chunks:
    by_text.setdefault(squash(c["text"]), set()).add(c["chunk_id"])
text_of = {c["chunk_id"]: squash(c["text"]) for c in chunks}


def relevant_ids(chunk_id):
    """Le passage annoté + ses copies exactes (ex. même texte dans pompe_a et pompe_b)."""
    return by_text[text_of[chunk_id]]


items = [i for i in json.loads(Path("eval/candidates.json").read_text(encoding="utf-8"))
         if i["verifie"] is True]
print(f"{len(items)} questions vérifiées")

print("Chargement de BGE-M3...")
embedder = SentenceTransformer("BAAI/bge-m3", cache_folder=CACHE, device="cpu",
                               local_files_only=True)
client = QdrantClient(url="http://localhost:6333")
print("Chargement du reranker (téléchargement la 1re fois, ~2 Go)...")
reranker = CrossEncoder(RERANKER, cache_folder=CACHE, device="cpu", max_length=512)


def search(question):
    cond = [FieldCondition(key="allowed_groups", match=MatchAny(any=[GROUP])),
            FieldCondition(key="primary", match=MatchValue(value=True))]
    fam = detect_family(question) if USE_FAMILY else None
    if fam:
        cond.append(FieldCondition(key="equipment_family", match=MatchValue(value=fam)))
    vec = embedder.encode(question, normalize_embeddings=True).tolist()
    return client.query_points(COLLECTION, query=vec, query_filter=Filter(must=cond),
                               limit=DEPTH, with_payload=True).points


def rerank(question, points):
    scores = reranker.predict([(question, p.payload["text"]) for p in points])
    order = sorted(range(len(points)), key=lambda i: scores[i], reverse=True)
    return [points[i] for i in order]


def metrics(ranked_ids, rel):
    hits = [1 if cid in rel else 0 for cid in ranked_ids]
    recall5 = 1.0 if any(hits[:5]) else 0.0
    recall20 = 1.0 if any(hits[:DEPTH]) else 0.0
    dcg = sum(h / math.log2(i + 2) for i, h in enumerate(hits[:5]))
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(rel), 5)))
    ndcg5 = dcg / idcg if idcg else 0.0
    mrr10 = 0.0
    for i, h in enumerate(hits[:10]):
        if h:
            mrr10 = 1 / (i + 1)
            break
    return recall5, recall20, ndcg5, mrr10


rows_base, rows_rr, details = [], [], []
t_rerank = 0.0
for n, it in enumerate(items, start=1):
    rel = relevant_ids(it["chunk_id"])
    pts = search(it["question"])
    base_ids = [p.payload["chunk_id"] for p in pts]
    t0 = time.time()
    rr_ids = [p.payload["chunk_id"] for p in rerank(it["question"], pts)]
    t_rerank += time.time() - t0
    mb, mr = metrics(base_ids, rel), metrics(rr_ids, rel)
    rows_base.append(mb)
    rows_rr.append(mr)
    details.append({"question": it["question"], "attendu": it["chunk_id"],
                    "base_top3": base_ids[:3], "rerank_top3": rr_ids[:3],
                    "base_mrr10": mb[3], "rerank_mrr10": mr[3]})
    print(f"  {n}/{len(items)}")


def avg(rows, k):
    return sum(r[k] for r in rows) / len(rows)


print("\n" + "=" * 60)
print(f"{'Métrique':<14}{'Sans reranker':>16}{'Avec reranker':>16}")
for k, name in enumerate(["Recall@5", "Recall@20", "nDCG@5", "MRR@10"]):
    print(f"{name:<14}{avg(rows_base, k):>16.3f}{avg(rows_rr, k):>16.3f}")
print(f"\nTemps de reranking moyen : {t_rerank / len(items):.1f} s par question "
      f"({DEPTH} passages, CPU)")

Path("eval/results_reranker.json").write_text(json.dumps({
    "n_questions": len(items), "group": GROUP, "use_family": USE_FAMILY,
    "reranker": RERANKER,
    "baseline": {n: avg(rows_base, k) for k, n in enumerate(["recall5", "recall20", "ndcg5", "mrr10"])},
    "reranked": {n: avg(rows_rr, k) for k, n in enumerate(["recall5", "recall20", "ndcg5", "mrr10"])},
    "details": details}, ensure_ascii=False, indent=2), encoding="utf-8")
print("Détails par question dans eval/results_reranker.json")