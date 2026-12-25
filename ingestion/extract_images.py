
import json
from pathlib import Path

import pymupdf
import yaml

# Chemins du projet
PDF_DIR = Path("data/pdfs")
META_FILE = Path("data/documents_meta.yaml")
IMG_DIR = Path("data/images")
OUTPUT_FILE = Path("data/images_meta.json")

# Taille minimale pour ignorer les petites icônes
MIN_SIDE = 150


def main():
    meta = yaml.safe_load(META_FILE.read_text(encoding="utf-8"))
    records = []

    for pdf_path in sorted(PDF_DIR.glob("*.pdf")):
        doc_id = pdf_path.stem
        doc_meta = meta.get(doc_id)

        if doc_meta is None:
            print(f"Metadonnees absentes : {doc_id}")
            continue

        out_dir = IMG_DIR / doc_id
        out_dir.mkdir(parents=True, exist_ok=True)

        doc = pymupdf.open(pdf_path)
        seen_xrefs = set()
        count = 0

        print(f"\nTraitement : {doc_id}")

        # Parcourir toutes les pages du PDF
        for page_num, page in enumerate(doc, start=1):
            for img in page.get_images(full=True):
                xref = img[0]

                if xref in seen_xrefs:
                    continue

                try:
                    # Extraire l'image dans son format original
                    image_info = doc.extract_image(xref)

                    width = image_info["width"]
                    height = image_info["height"]
                    image_bytes = image_info["image"]
                    image_ext = image_info["ext"]

                    # Ignorer les petites images
                    if width < MIN_SIDE or height < MIN_SIDE:
                        continue

                    element_num = count + 1
                    element_id = f"figure_{page_num}_{element_num}"

                    image_path = (
                        out_dir / f"p{page_num}_f{element_num}.{image_ext}"
                    )

                    image_path.write_bytes(image_bytes)

                    seen_xrefs.add(xref)
                    count += 1

                    records.append({
                        "element_id": element_id,
                        "document_id": doc_id,
                        "title": doc_meta["title"],
                        "version": doc_meta["version"],
                        "equipment_family": doc_meta["equipment_family"],
                        "allowed_groups": doc_meta["allowed_groups"],
                        "page": page_num,
                        "path": image_path.as_posix(),
                        "width": width,
                        "height": height,
                    })

                except Exception as e:
                    print(
                        f"Image ignoree page {page_num}, "
                        f"xref {xref} : {e}"
                    )

        doc.close()
        print(f"{doc_id} : {count} images extraites")

    # Sauvegarder les métadonnées
    OUTPUT_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"\nTotal : {len(records)} images extraites")
    print(f"Metadonnees : {OUTPUT_FILE}")


if __name__ == "__main__":
    main()