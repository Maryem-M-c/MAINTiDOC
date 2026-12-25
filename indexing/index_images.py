import json
from pathlib import Path

from PIL import Image, ImageStat
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

META_FILE = Path("data/images_meta.json")
COLLECTION = "maintidoc_images"
CACHE = "D:/maintidoc/models/huggingface"
DARK_THRESHOLD = 100   # luminosité moyenne sous ce seuil = négatif/masque


def load_rgb(path: str) -> Image.Image:
    """Ouvre l'image sur fond blanc (évite les fonds noirs des PNG transparents)."""
    img = Image.open(path)
    if img.mode in ("RGBA", "LA") or "transparency" in img.info:
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        bg.alpha_composite(img)
        return bg.convert("RGB")
    return img.convert("RGB")


def main():
    records = json.loads(META_FILE.read_text(encoding="utf-8"))
    print("Chargement de CLIP (téléchargement la première fois)...")
    model = SentenceTransformer("clip-ViT-B-32", cache_folder=CACHE, device="cpu")

    client = QdrantClient(url="http://localhost:6333")
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION, vectors_config=VectorParams(size=512, distance=Distance.COSINE)
    )

    points, skipped = [], 0
    for i, rec in enumerate(records):
        img = load_rgb(rec["path"])
        brightness = ImageStat.Stat(img.convert("L")).mean[0]
        if brightness < DARK_THRESHOLD:
            print(f"  ignorée (négatif/masque) : {rec['path']}")
            skipped += 1
            continue
        vec = model.encode(img, normalize_embeddings=True).tolist()
        payload = dict(rec)
        payload["image_key"] = f"{rec['document_id']}_{rec['element_id']}"
        points.append(PointStruct(id=i, vector=vec, payload=payload))

    client.upsert(COLLECTION, points=points)
    print(f"\n{len(points)} images indexées, {skipped} ignorée(s).")


if __name__ == "__main__":
    main()