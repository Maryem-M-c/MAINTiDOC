import os
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny
from sentence_transformers import SentenceTransformer
from rag.chain import embedder as bge

CACHE = os.getenv("MAINTIDOC_MODEL_CACHE", "models/huggingface")
client = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))
clip_text = SentenceTransformer(
    "sentence-transformers/clip-ViT-B-32-multilingual-v1",
    cache_folder=CACHE, device="cpu")



def _search(collection, vec, group, k):
    flt = Filter(must=[FieldCondition(key="allowed_groups",
                                      match=MatchAny(any=[group]))])
    return client.query_points(collection, query=vec, query_filter=flt,
                               limit=k, with_payload=True).points


def hybrid_search(question: str, group: str, k: int = 3):
    a = _search("maintidoc_images",
                clip_text.encode(question, normalize_embeddings=True).tolist(), group, 10)
    b = _search("maintidoc_image_context",
                bge.encode(question, normalize_embeddings=True).tolist(), group, 10)
    scores, info = {}, {}
    for hits in (a, b):
        for rank, p in enumerate(hits, start=1):
            key = p.payload["image_key"]
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)   # RRF
            info[key] = p.payload
    best = sorted(scores, key=scores.get, reverse=True)[:k]
    return [(scores[x], info[x]) for x in best]


if __name__ == "__main__":
    q = input("Recherche d'image : ")
    g = input("Groupe (techniciens / responsables) : ").strip().lower()
    for s, pl in hybrid_search(q, g):
        print(f"[{s:.4f}] {pl['document_id']}, page {pl['page']}, {pl['element_id']}")
        print(f"        {pl['path']}")