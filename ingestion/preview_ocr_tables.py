"""Export de prévisualisation, sans remplacer les chunks ni réindexer Qdrant."""
import argparse
from pathlib import Path
import pymupdf

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pdf",type=Path)
    p.add_argument("--page",type=int,default=1,help="Numéro de page PDF, base 1")
    p.add_argument("--ocr",action="store_true",help="Nécessite Tesseract + langues installées")
    p.add_argument("--lang",default="fra+eng")
    args=p.parse_args()
    with pymupdf.open(args.pdf) as doc:
        if not 1<=args.page<=len(doc):p.error("Page invalide")
        page=doc[args.page-1]
        text=page.get_text()
        if args.ocr and len(text.strip())<30:
            tp=page.get_textpage_ocr(language=args.lang,dpi=150,full=True)
            text=page.get_text(textpage=tp)
        lines=[f"# Aperçu {args.pdf.name}, page {args.page}","",text,""]
        for i,table in enumerate(page.find_tables().tables,1):
            lines.extend([f"## Tableau {i} (à vérifier visuellement)",table.to_markdown(),""])
        out=Path("eval/previews")
        out.mkdir(parents=True,exist_ok=True)
        file=out/f"{args.pdf.stem}_page_{args.page}.md"
        file.write_text("\n".join(lines),encoding="utf-8")
        print(file)
if __name__=="__main__": main()
