import json
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

CACHE = "D:/maintidoc/models/huggingface"
SRC = "maintidoc_images"            # images déjà retenues (sans les négatifs)
DST = "maintidoc_image_context"

pages = json.loads(Path("data/extracted_pages.json").read_text(encoding="utf-8"))
page_text = {(p["document_id"], p["page"]): p["text"] for p in pages}

client = QdrantClient(url="http://localhost:6333")
model = SentenceTransformer("BAAI/bge-m3", cache_folder=CACHE, device="cpu",
                            local_files_only=True)

records, _ = client.scroll(SRC, limit=500, with_payload=True)

if client.collection_exists(DST):
    client.delete_collection(DST)
client.create_collection(
    DST, vectors_config=VectorParams(size=1024, distance=Distance.COSINE)
)

points = []
for i, r in enumerate(records):
    pl = dict(r.payload)
    context = page_text.get((pl["document_id"], pl["page"]), "")[:1500]
    pl["context"] = context
    vec = model.encode(context or "figure", normalize_embeddings=True).tolist()
    points.append(PointStruct(id=i, vector=vec, payload=pl))

client.upsert(DST, points=points)
print(f"{len(points)} figures reliées au texte de leur page.")