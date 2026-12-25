
import os
import base64
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

# Charger les variables du fichier .env
load_dotenv()

# Image technique à analyser
IMAGE = Path("data/images/manuel_moteur_a/p28_f4.png")

if not IMAGE.exists():
    raise FileNotFoundError(f"Image introuvable : {IMAGE}")

# Vérifier la clé API
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY absente du fichier .env")

# Encoder l'image en Base64
image_base64 = base64.b64encode(
    IMAGE.read_bytes()
).decode("utf-8")

# Déterminer le format de l'image
mime_type = "image/png" if IMAGE.suffix.lower() == ".png" else "image/jpeg"

# Connexion à Groq
client = Groq(api_key=api_key)

# Analyse de l'image
response = client.chat.completions.create(
    model="qwen/qwen3.8-27b",
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Décris ce schéma technique en français. "
                        "Identifie les éléments visibles et les connexions. "
                        "Sépare les observations certaines des incertitudes. "
                        "N'invente aucun détail et ne donne aucun diagnostic."
                    )
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime_type};base64,{image_base64}"
                    }
                }
            ]
        }
    ],
    temperature=0.2,
    max_completion_tokens=1024
)

print("\n===== ANALYSE DU MODÈLE DE VISION =====\n")
print(response.choices[0].message.content)
