import json
from pathlib import Path

import pymupdf

PDF_DIR = Path("data/pdfs")
OUTPUT_FILE = Path("data/extracted_pages.json")


def extract_pdf(pdf_path: Path) -> list[dict]:
    """Lit un PDF page par page et retourne une liste de pages."""
    pages = []
    doc = pymupdf.open(pdf_path)
    for i, page in enumerate(doc, start=1):
        text = page.get_text().strip()
        pages.append({
            "document_id": pdf_path.stem,
            "page": i,
            "text": text,
            "needs_ocr": len(text) < 20,  # page vide = probablement scannée
        })
    doc.close()
    return pages


def main():
    all_pages = []
    pdf_files = sorted(PDF_DIR.glob("*.pdf"))

    if not pdf_files:
        print("Aucun PDF trouvé dans data/pdfs/")
        return

    for pdf_path in pdf_files:
        pages = extract_pdf(pdf_path)
        all_pages.extend(pages)
        scanned = sum(p["needs_ocr"] for p in pages)
        print(f"{pdf_path.name} : {len(pages)} pages, {scanned} sans texte (OCR ?)")

    OUTPUT_FILE.write_text(
        json.dumps(all_pages, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nTotal : {len(all_pages)} pages sauvegardées dans {OUTPUT_FILE}")


if __name__ == "__main__":
    main()