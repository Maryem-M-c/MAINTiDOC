import hashlib
import json
import sys
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml
from langdetect import DetectorFactory, detect
from qdrant_client import QdrantClient
from qdrant_client.models import (Distance, FieldCondition, Filter,
                                  FilterSelector, MatchValue, PointStruct,
                                  VectorParams)
from sentence_transformers import SentenceTransformer

from ingestion.chunk import split_text
from ingestion.extract import extract_pdf

DetectorFactory.seed = 0

PDF_DIR = Path("data/pdfs")
META_FILE = Path("data/documents_meta.yaml")
PROV_FILE = Path("data/provenance.json")
PAGES_FILE = Path("data/extracted_pages.json")
CHUNKS_FILE = Path("data/chunks.json")
COLLECTION = "maintidoc"
CACHE = "D:/maintidoc/models/huggingface"
BATCH = 16


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def meta_hash(entry: dict) -> str:
    return hashlib.sha256(
        json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def load_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def doc_filter(doc_id: str) -> Filter:
    return Filter(must=[FieldCondition(key="document_id",
                                       match=MatchValue(value=doc_id))])


def delete_doc(client, doc_id: str):
    client.delete(COLLECTION, points_selector=FilterSelector(filter=doc_filter(doc_id)))


def build_chunks(doc_id, doc_meta, pages, sha, ingested_at):
    chunks = []
    for page in pages:
        if page["needs_ocr"]:
            continue
        for n, passage in enumerate(split_text(page["text"]), start=1):
            chunks.append({
                "chunk_id": f"{doc_id}_p{page['page']}_c{n}",
                "document_id": doc_id,
                "title": doc_meta["title"],
                "version": doc_meta["version"],
                "equipment_family": doc_meta["equipment_family"],
                "allowed_groups": doc_meta["allowed_groups"],
                "page": page["page"],
                "text": passage,
                "source_sha256": sha,
                "ingested_at": ingested_at,
            })
    # langue détectée par page (vote pondéré par la longueur)
    by_page = defaultdict(list)
    for c in chunks:
        by_page[c["page"]].append(c)
    primary_lang = doc_meta.get("primary_lang")
    for group in by_page.values():
        votes = Counter()
        for c in group:
            try:
                votes[detect(c["text"])] += len(c["text"])
            except Exception:
                pass
        lang = votes.most_common(1)[0][0] if votes else "unknown"
        for c in group:
            c["lang"] = lang
            c["primary"] = (lang == primary_lang) if primary_lang else True
    return chunks


def main(force: bool = False):
    meta = yaml.safe_load(META_FILE.read_text(encoding="utf-8"))
    prov = load_json(PROV_FILE, {})
    pdfs = {p.stem: p for p in sorted(PDF_DIR.glob("*.pdf"))}

    todo = []
    for doc_id, path in pdfs.items():
        if doc_id not in meta:
            print(f"Pas de métadonnées pour {doc_id}, ignoré")
            continue
        sha, mh = sha256_file(path), meta_hash(meta[doc_id])
        old = prov.get(doc_id)
        if not force and old and old["sha256"] == sha and old["meta_hash"] == mh:
            print(f"{doc_id} : inchangé, ignoré")
            continue
        todo.append((doc_id, path, sha, mh))
    removed = [d for d in prov if d not in pdfs]

    if not todo and not removed:
        print("\nIndex à jour : rien à faire.")
        return

    client = QdrantClient(url="http://localhost:6333")
    all_pages = load_json(PAGES_FILE, [])
    all_chunks = load_json(CHUNKS_FILE, [])

    for doc_id in removed:
        print(f"{doc_id} : PDF supprimé, retrait de l'index")
        delete_doc(client, doc_id)
        all_pages = [p for p in all_pages if p["document_id"] != doc_id]
        all_chunks = [c for c in all_chunks if c["document_id"] != doc_id]
        del prov[doc_id]

    if todo:
        print("Chargement de BGE-M3...")
        model = SentenceTransformer("BAAI/bge-m3", cache_folder=CACHE,
                                    device="cpu", local_files_only=True)
        dim = model.get_sentence_embedding_dimension()
        if not client.collection_exists(COLLECTION):
            client.create_collection(
                COLLECTION,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE))

    for doc_id, path, sha, mh in todo:
        print(f"\n{doc_id} : nouveau ou modifié, indexation...")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        pages = extract_pdf(path)
        chunks = build_chunks(doc_id, meta[doc_id], pages, sha, now)

        delete_doc(client, doc_id)      # retire d'abord l'ancienne version
        for start in range(0, len(chunks), BATCH):
            batch = chunks[start:start + BATCH]
            vecs = model.encode([c["text"] for c in batch], normalize_embeddings=True)
            client.upsert(COLLECTION, points=[
                PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, c["chunk_id"])),
                            vector=vecs[i].tolist(), payload=c)
                for i, c in enumerate(batch)
            ])
            print(f"  {min(start + BATCH, len(chunks))}/{len(chunks)}")

        n_qdrant = client.count(COLLECTION, count_filter=doc_filter(doc_id),
                                exact=True).count
        status = "OK" if n_qdrant == len(chunks) else "ÉCART !"
        print(f"  vérification : {len(chunks)} passages, {n_qdrant} dans Qdrant ({status})")

        all_pages = [p for p in all_pages if p["document_id"] != doc_id] + pages
        all_chunks = [c for c in all_chunks if c["document_id"] != doc_id] + chunks
        prov[doc_id] = {"sha256": sha, "meta_hash": mh,
                        "version": meta[doc_id]["version"], "ingested_at": now,
                        "pages": len(pages), "chunks": len(chunks)}

    save_json(PAGES_FILE, all_pages)
    save_json(CHUNKS_FILE, all_chunks)
    save_json(PROV_FILE, prov)
    print("\nTerminé. Provenance enregistrée dans", PROV_FILE)


if __name__ == "__main__":
    main(force="--force" in sys.argv)