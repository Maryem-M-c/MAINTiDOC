import json
import re
from pathlib import Path

import yaml

PAGES_FILE = Path("data/extracted_pages.json")
META_FILE = Path("data/documents_meta.yaml")
OUTPUT_FILE = Path("data/chunks.json")

MAX_CHARS = 800      # taille maximale d'un passage
OVERLAP = 100        # chevauchement entre deux passages
MIN_CHARS = 40       # on ignore les passages trop courts


def split_text(text: str) -> list[str]:
    """Découpe un texte en passages d'environ MAX_CHARS caractères."""
    text = re.sub(r"[ \t]+", " ", text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]

    chunks = []
    current = ""
    for para in paragraphs:
        # paragraphe géant : on le coupe de force
        while len(para) > MAX_CHARS:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:MAX_CHARS])
            para = para[MAX_CHARS - OVERLAP:]
        if len(current) + len(para) + 1 <= MAX_CHARS:
            current = f"{current}\n{para}".strip()
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)

    return [c for c in chunks if len(c) >= MIN_CHARS]


def main():
    pages = json.loads(PAGES_FILE.read_text(encoding="utf-8"))
    meta = yaml.safe_load(META_FILE.read_text(encoding="utf-8"))

    all_chunks = []
    for page in pages:
        if page["needs_ocr"]:
            continue
        doc_meta = meta.get(page["document_id"])
        if doc_meta is None:
            print(f"Pas de métadonnées pour {page['document_id']}, ignoré")
            continue

        for n, passage in enumerate(split_text(page["text"]), start=1):
            all_chunks.append({
                "chunk_id": f"{page['document_id']}_p{page['page']}_c{n}",
                "document_id": page["document_id"],
                "title": doc_meta["title"],
                "version": doc_meta["version"],
                "equipment_family": doc_meta["equipment_family"],
                "allowed_groups": doc_meta["allowed_groups"],
                "page": page["page"],
                "text": passage,
            })

    OUTPUT_FILE.write_text(
        json.dumps(all_chunks, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"{len(all_chunks)} passages créés dans {OUTPUT_FILE}")
    for doc_id in meta:
        count = sum(1 for c in all_chunks if c["document_id"] == doc_id)
        print(f"  {doc_id} : {count} passages")


if __name__ == "__main__":
    main()