
from collections import Counter

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchValue
from sentence_transformers import SentenceTransformer

print("Connexion à Qdrant...")
client = QdrantClient(url="http://localhost:6333")

print("Chargement de BGE-M3...")
model = SentenceTransformer(
    "BAAI/bge-m3",
    cache_folder="D:/maintidoc/models/huggingface",
    device="cpu",
    local_files_only=True
)

# TEST 1 : nombre de passages par document
points, _ = client.scroll(
    collection_name="maintidoc",
    limit=2000,
    with_payload=True
)

print("\n=== 1. NOMBRE DE PASSAGES ===")
print(Counter(p.payload["document_id"] for p in points))

# TEST 2 : afficher les extraits des manuels des pompes
for doc in ["manuel_pompe_a", "manuel_pompe_b"]:
    print(f"\n=== {doc} ===")

    shown = 0

    for p in points:
        if p.payload["document_id"] == doc and p.payload["page"] in (2, 3, 4):
            print(f"Page {p.payload['page']}:")
            print(p.payload["text"][:250])
            print("-" * 50)

            shown += 1

            if shown == 3:
                break

# TEST 3 : recherche uniquement dans manuel_pompe_b
question = "installation et raccordement électrique de la pompe"

vector = model.encode(
    question,
    normalize_embeddings=True
).tolist()

results = client.query_points(
    collection_name="maintidoc",
    query=vector,
    limit=3,
    query_filter=Filter(
        must=[
            FieldCondition(
                key="document_id",
                match=MatchValue(value="manuel_pompe_b")
            )
        ]
    )
).points

print("\n=== 3. RECHERCHE DANS MANUEL_POMPE_B ===")

for r in results:
    print(f"\nScore : {r.score:.3f}")
    print(f"Page : {r.payload['page']}")
    print(r.payload["text"][:250])
