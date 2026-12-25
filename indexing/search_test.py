
from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny
from sentence_transformers import SentenceTransformer

import os
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
os.environ["TRANSFORMERS_VERBOSITY"] = "error"


COLLECTION = "maintidoc"

print("Chargement de BGE-M3...")

model = SentenceTransformer(
    "BAAI/bge-m3",
    cache_folder="D:/maintidoc/models/huggingface",
    device="cpu",
    local_files_only=True
)

client = QdrantClient(url="http://localhost:6333")


def search(question: str, user_group: str, k: int = 20):
    vector = model.encode(
        question,
        normalize_embeddings=True
    ).tolist()

    access_filter = Filter(
        must=[
            FieldCondition(
                key="allowed_groups",
                match=MatchAny(any=[user_group])
            )
        ]
    )

    result = client.query_points(
        collection_name=COLLECTION,
        query=vector,
        query_filter=access_filter,
        limit=k,
        with_payload=True
    )

    return result.points


if __name__ == "__main__":
    question = input("Question : ")
    group = input("Groupe (techniciens / responsables) : ").strip().lower()

    if group not in ["techniciens", "responsables"]:
        print("Groupe invalide.")
    else:
        results = search(question, group)

        if not results:
            print("Aucun passage trouvé.")

        for p in results:
            pl = p.payload
            print(f"\nScore : {p.score:.3f}")
            print(f"Document : {pl['document_id']}")
            print(f"Page : {pl['page']}")
            print(f"Passage :\n{pl['text'][:300]}")
            print("-" * 60)
