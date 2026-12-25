from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny
from sentence_transformers import SentenceTransformer

COLLECTION = "maintidoc_images"
CACHE = "D:/maintidoc/models/huggingface"

text_model = SentenceTransformer(
    "sentence-transformers/clip-ViT-B-32-multilingual-v1",
    cache_folder=CACHE, device="cpu",
)
client = QdrantClient(url="http://localhost:6333")


def search_images(question: str, user_group: str, k: int = 3):
    vec = text_model.encode(question, normalize_embeddings=True).tolist()
    flt = Filter(must=[FieldCondition(key="allowed_groups", match=MatchAny(any=[user_group]))])
    return client.query_points(
        COLLECTION, query=vec, query_filter=flt, limit=k, with_payload=True
    ).points


if __name__ == "__main__":
    q = input("Recherche d'image : ")
    g = input("Groupe (techniciens / responsables) : ").strip().lower()
    for p in search_images(q, g):
        pl = p.payload
        print(f"[{p.score:.3f}] {pl['document_id']}, page {pl['page']}, {pl['element_id']}")
        print(f"        {pl['path']}")