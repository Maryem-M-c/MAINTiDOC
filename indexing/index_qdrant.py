
import json
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

CHUNKS_FILE = Path("data/chunks.json")
COLLECTION = "maintidoc"
BATCH_SIZE = 2

def main():
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    print(f"{len(chunks)} passages à indexer")

    print("Chargement de BGE-M3 sur CPU...")

    model = SentenceTransformer(
        "BAAI/bge-m3",
        cache_folder="D:/maintidoc/models/huggingface",
        device="cpu",
        local_files_only=True
    )

    dim = model.get_sentence_embedding_dimension()
    print(f"Dimension des vecteurs : {dim}")

    client = QdrantClient(url="http://localhost:6333")

    # Création de la collection uniquement si elle n'existe pas
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(
                size=dim,
                distance=Distance.COSINE
            ),
        )

    # Indexation par petits lots pour limiter la RAM
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]

        vectors = model.encode(
            [c["text"] for c in batch],
            normalize_embeddings=True,
            show_progress_bar=False
        )

        points = [
            PointStruct(
                id=start + i,
                vector=vectors[i].tolist(),
                payload=batch[i]
            )
            for i in range(len(batch))
        ]

        client.upsert(
            collection_name=COLLECTION,
            points=points
        )

        print(f"Progression : {min(start + BATCH_SIZE, len(chunks))}/{len(chunks)}")

    total = client.count(COLLECTION, exact=True).count

    print("\n=== RÉSULTAT DE L'INDEXATION ===")
    print(f"Passages dans chunks.json : {len(chunks)}")
    print(f"Points dans Qdrant : {total}")

    if total >= len(chunks):
        print("Indexation terminée avec succès !")
    else:
        print("Indexation incomplète. Relancer le script.")

if __name__ == "__main__":
    main()
