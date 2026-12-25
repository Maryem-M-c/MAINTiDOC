import json
import random
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()
random.seed(42)

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.3,
               max_tokens=4000, reasoning_effort="low")

all_chunks = json.loads(Path("data/chunks.json").read_text(encoding="utf-8"))
chunks = [c for c in all_chunks
          if c.get("primary", True) and len(c["text"]) > 300
          and sum(ch.isdigit() for ch in c["text"]) / len(c["text"]) < 0.15]

# 14 passages par document pour avoir un mélange
sample = []
for doc in ("manuel_moteur_a", "manuel_pompe_a", "manuel_pompe_b"):
    pool = [c for c in chunks if c["document_id"] == doc]
    sample += random.sample(pool, min(14, len(pool)))

PROMPT = """Voici un passage d'un manuel technique. Écris UNE question en français
qu'un technicien de maintenance poserait et dont la réponse se trouve dans ce
passage. Ne recopie pas les mots du passage : reformule. Réponds uniquement
avec la question.

PASSAGE :
{text}"""

out = []
for c in sample:
    try:
        q = (llm.invoke(PROMPT.format(text=c["text"][:1200])).content or "").strip()
    except Exception as e:
        print("erreur", type(e).__name__)
        continue
    if not q:
        continue
    out.append({"question": q, "chunk_id": c["chunk_id"],
                "document_id": c["document_id"], "page": c["page"],
                "allowed_groups": c["allowed_groups"], "verifie": None})
    print(q)

Path("eval").mkdir(exist_ok=True)
Path("eval/candidates.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n{len(out)} questions candidates dans eval/candidates.json")