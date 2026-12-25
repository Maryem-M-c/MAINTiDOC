
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

PDF_DIR = Path("data/pdfs")
OUTPUT = Path("data/images/planche_pompes.png")

pages_a_examiner = []

for pdf_path in sorted(PDF_DIR.glob("manuel_pompe_*.pdf")):
    doc = pymupdf.open(pdf_path)

    for page_num, page in enumerate(doc, start=1):
        if len(page.get_drawings()) > 0:
            pix = page.get_pixmap(
                matrix=pymupdf.Matrix(0.6, 0.6),
                alpha=False
            )

            img = Image.frombytes(
                "RGB",
                [pix.width, pix.height],
                pix.samples
            )

            img.thumbnail((300, 380))

            pages_a_examiner.append(
                (pdf_path.stem, page_num, img.copy())
            )

    doc.close()

# Créer la planche
cols = 4
cell_width = 320
cell_height = 420
rows = (len(pages_a_examiner) + cols - 1) // cols

planche = Image.new(
    "RGB",
    (cols * cell_width, rows * cell_height),
    "white"
)

draw = ImageDraw.Draw(planche)

for i, (doc_id, page_num, img) in enumerate(pages_a_examiner):
    x = (i % cols) * cell_width
    y = (i // cols) * cell_height

    planche.paste(img, (x + 10, y + 30))

    draw.text(
        (x + 10, y + 8),
        f"{doc_id} - Page {page_num}",
        fill="black"
    )

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
planche.save(OUTPUT)

print(f"Pages visualisées : {len(pages_a_examiner)}")
print(f"Planche créée : {OUTPUT}")
