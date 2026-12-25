# MAINTiDOC — finalisation du prototype

## Lancement normal (Windows, recommandé sur 8 Go de RAM)

1. Garder le conteneur Qdrant existant et le fichier .env. Ne pas réindexer.
2. Depuis D:\maintidoc, utiliser le terminal PowerShell :
   ```powershell
   .\venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1
   ```
3. Dans un second terminal :
   ```powershell
   .\venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
   ```
   Ou lancer `start_maintidoc.ps1` (si Qdrant tourne déjà).
4. Ouvrir http://localhost:8501, saisir la clé API correspondant au rôle.
   Swagger : http://localhost:8000/docs.
5. Les onglets existants question et photo sont conservés; maintenance permet une consultation et un brouillon/accord/refus explicites; évaluation montre les résultats historiques et l'audit agrégé côté responsable.

## Tests
`powershell -ExecutionPolicy Bypass -File .\test_all.ps1` : tests avec stockage temporaire et tests du contrat API avec graphe simulé.
Avec l'API lancée : `powershell -ExecutionPolicy Bypass -File .\test_all.ps1 -Live`
Ce dernier test ne crée aucun ticket; il prépare et refuse un brouillon de démonstration.
Les clés sont lues dans .env; elles ne sont jamais affichées.

## Architecture
```mermaid
flowchart TD
 A[Streamlit / Swagger / Telegram lecture seule] --> B[FastAPI + RBAC + limite]
 B --> G[LangGraph]
 G --> R[RAG BGE-M3 + Qdrant + Groq]
 G --> C[Clarification / sécurité]
 R --> V{Citations présentes ?}
 V -- Non, max 2 essais --> R
 V -- Oui --> A
 G --> M[MCP historique / tickets]
 G --> H[Interruption et validation humaine]
 H -- Accord --> T[HMAC + MCP]
 T --> J[JSON tickets avec verrou]
 B --> L[Audit JSONL]
 G --> L
 B --> I[Vision et recherche hybride]
```

## Sécurité
- Rôles de démonstration : tech1 (EQ-001/002), resp1 (EQ-001/002/003).
- Le brouillon dure 10 minutes. Le jeton HMAC (10 minutes) n'est généré côté API qu'après accord.
- Le serveur interdit les approbations provenant d'un autre rôle, les répétitions et les mutations de contenu. Verrou API global pour les demandes concurrentes dans une seule instance; fichier tickets protégé par verrou interprocessus et écriture atomique.
- Une limite de 60 requêtes authentifiées par minute et utilisateur, configurable via MAINTIDOC_RATE_LIMIT dans .env. Les appels rejetés sont tracés.
- Les messages de sécurité, permissions et confirmations sont contrôlés par le code, jamais par le LLM. Détection d'injections par règles: couverture partielle, ne remplace pas RBAC.
- Le fichier audit ne contient ni clés ni contenu de question; compteurs consultables par le responsable. Durée de conservation limitée et journal non inviolable.
- Important: ne pas lancer plusieurs workers. Les checkpoints demeurent en RAM et sont perdus lors du redémarrage. Pas de serveur public: TLS, authentification individuelle et stockage durable requis en production.

## Évaluation (facultative après démarrage)
```powershell
.\venv\Scripts\python.exe eval/evaluate_api.py --limit 5
```
Puis --limit 34 pour les questions validées. Résultats réels écrits dans eval/results_api_final.json.
Indicateurs: taux de réussite API, de citations, de page attendue et latence. Ils ne mesurent pas la fidélité sémantique; une revue humaine est nécessaire.
Le fichier historique results_reranker.json n'est pas modifié. Sur 34 questions: hit@5 0,765 → 0,853; nDCG@5 0,606 → 0,771; MRR@10 0,558 → 0,744. Le code historique appelle Recall@5 une mesure binaire de présence d'au moins un passage pertinent : il est plus juste de l'appeler Hit@5 dans ce protocole.
Le reranking mesuré précédemment n'était pas activé dans la recherche RAG principale.

## Apprentissage ciblé, léger
```powershell
.\venv\Scripts\python.exe eval/train_light_reranker.py
```
Utilise data/chunks.json (resté sur ton PC), les annotations existantes et scikit-learn. Sépare les pages entraînement/test, apprend à classer les passages avec trois features lexicales. Résultat dans eval/results_light_reranker.json. C'est un modèle léger expérimental et non un fine-tuning BGE; il n'est pas activé dans le RAG principal sans validation. Les négatifs sont échantillonnés et non tous revus humainement. Ne pas comparer directement ses scores au reranker BGE sur candidats Qdrant. Fine-tuning complet du cross-encoder + évaluation 150 scénarios : à réaliser si obligatoire.

## Tableaux et OCR (prévisualisation)
```powershell
.\venv\Scripts\python.exe ingestion/preview_ocr_tables.py "data/pdfs/NOM_DU_PDF.pdf" --page 80
```
Ajouter --ocr seulement si Tesseract et les langues fra/eng sont installés.
L'export de prévisualisation ne change ni les chunks ni les vecteurs. Vérifier les colonnes manuellement avant de réindexer. Pas d'OCR complet automatique.

## MLflow optionnel
Suivre monitoring/README_monitoring.md. Pas d'installation imposée sur 8 Go.

## Telegram optionnel (lecture seule)
Dans .env ajouter TELEGRAM_BOT_TOKEN et TELEGRAM_ALLOWED_USER_IDS (IDs numériques séparés par virgules). Ne pas envoyer ces valeurs dans le chat.
`python telegram/maintidoc_bot.py` dans le venv.
Le bot utilise la clé technicien et n'exécute aucune écriture. Les messages et réponses transitent par Telegram; réserver aux données de démonstration non sensibles.

## Docker Compose optionnel
Lancer uniquement si RAM et disque suffisants. Arrêter Uvicorn et Streamlit natifs avant.
`docker compose -f docker-compose.maintidoc.yml up --build`
Cette configuration utilise Qdrant existant via host.docker.internal:6333 et préserve tous les fichiers. Elle ne crée ni n'efface une base Qdrant. Nécessite que le port 6333 du Qdrant actuel soit accessible depuis Docker Desktop, que le cache local soit utilisable sous Linux, et du réseau pour installer les dépendances. Les dépendances Docker sont à valider sur la machine. Le déploiement local Windows est conseillé.
`docker compose -f docker-compose.maintidoc.yml down` arrête les deux services; aucune commande -v.

## Ce qui reste à valider sur le PC
Le ZIP fourni excluait les modèles, les données et les secrets : tests live Groq / Qdrant / LangGraph, OCR réel, entraînement complet, MLflow, Docker et Telegram ne peuvent pas être déclarés réussis ici. Le prototype reste un assistant documentaire, pas un outil de diagnostic ou de sécurité industrielle certifié.
