<div align="center">

# MAINTiDOC

### Assistant intelligent multimodal pour la maintenance industrielle

**RAG documentaire · Vision par IA · Orchestration agentique · Maintenance sécurisée**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Interface-FF4B4B?logo=streamlit&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Search-DC244C)
![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-5942A7)
![MCP](https://img.shields.io/badge/MCP-Outils-27364A)
![MLflow](https://img.shields.io/badge/MLflow-Evaluation-0194E2)

**Projet intégrateur — EMSI · Cycle ingénieur IIR · 2026–2027**

Réalisé par **Maryem Mafrouz**

[Présentation](#présentation) · [Démonstration](#démonstration) · [Architecture](#architecture) · [Résultats](#résultats-expérimentaux) · [Installation](#installation-et-lancement)

</div>

---

## Présentation

MAINTiDOC aide les techniciens de maintenance à retrouver des informations pertinentes dans des manuels techniques, à interpréter les observations issues d'une image et à consulter les données de maintenance d'un équipement. Il fournit des réponses accompagnées de références documentaires et demande une clarification lorsque les preuves sont insuffisantes.

Le prototype associe le RAG (Retrieval-Augmented Generation), la recherche multimodale et un workflow LangGraph connecté à des outils MCP. Toute création de ticket nécessite une validation humaine explicite.

> [!IMPORTANT]
> MAINTiDOC est un prototype pédagogique, pas un système certifié de diagnostic industriel. Les historiques et tickets de démonstration sont fictifs. Les réponses doivent être vérifiées dans la documentation officielle avant toute intervention.

## Démonstration

### Recherche documentaire avec citations

![Recherche documentaire MAINTiDOC](docs/screenshots/01-recherche.png)

### Analyse visuelle d'un équipement

![Analyse visuelle MAINTiDOC](docs/screenshots/02-analyse.png)

### Maintenance et validation humaine des tickets

![Maintenance et tickets](docs/screenshots/03-maintenance.png)

### Tableau de bord d'évaluation et d'audit

![Évaluation et audit](docs/screenshots/04-evaluation.png)

### API et suivi des expérimentations

| Swagger / FastAPI | MLflow |
| :---: | :---: |
| ![Swagger](docs/screenshots/05-swagger.png) | ![MLflow](docs/screenshots/06-mlflow.png) |

## Fonctionnalités

- **Recherche RAG sourcée** : extraction des manuels, embeddings BGE-M3, filtrage Qdrant et contrôle des extraits cités.
- **Analyse multimodale** : vision par API, recherche d'images avec CLIP et fusion de classements RRF ; les observations visuelles ne sont pas des preuves documentaires.
- **Orchestration LangGraph** : contrôle d'accès, routage conditionnel, recherche, seconde tentative contrôlée, clarification et opérations MCP.
- **Outils MCP** : consultation des historiques et tickets, préparation et création contrôlée d'un ticket après approbation.
- **Sécurité** : authentification par clé, RBAC, accès documentaire, règles de détection d'injections, limites de requêtes, audit et protection contre le rejeu.
- **Interfaces** : Streamlit, API FastAPI/Swagger et client Telegram textuel en lecture seule.
- **Évaluation** : comparaison avant/après reranking, mesures API, reranker léger expérimental et suivi MLflow.

## Architecture

```mermaid
flowchart TD
    USER["Technicien / Responsable"] --> UI["Streamlit / Telegram / Swagger"]
    UI --> API["FastAPI : authentification et RBAC"]
    API --> LG["LangGraph : workflow contrôlé"]
    API --> VM["Analyse photo : Qwen et recherche hybride"]
    LG --> RAG["RAG : BGE-M3 et validation des citations"]
    VM --> RAG
    VM --> QD[("Qdrant : index texte, images et contexte")]
    RAG --> QD
    RAG --> LLM["Groq : génération"]
    VM --> LLM
    LG --> MCP["MCP : outils de maintenance"]
    LG --> HITL["Brouillon et approbation humaine"]
    HITL -- Accord --> MCP
    MCP --> DATA[("Historiques fictifs et tickets JSON")]
    API --> AUDIT["Journalisation et métriques"]
    LG --> AUDIT
    EVAL["Scripts d’évaluation"] --> MLF["MLflow"]
    EVAL -. Tests .-> API
    classDef ui fill:#E8F0FF,stroke:#4671BB,color:#16345D
    classDef logic fill:#E8E6FA,stroke:#7E68C7,color:#27204A
    classDef data fill:#DEF3ED,stroke:#339882,color:#16483F
    classDef secure fill:#FFF1D7,stroke:#C48D29,color:#624000
    class USER,UI,API ui
    class LG,VM,RAG,LLM logic
    class QD,DATA,EVAL,MLF data
    class HITL,MCP,AUDIT secure
```

### Les sept blocs du projet

| Bloc | Réalisation |
|---|---|
| **1. Stockage vectoriel** | Qdrant, index séparés, métadonnées, provenance et mise à jour. |
| **2. Recherche multimodale** | RAG, CLIP, RRF, citations vérifiées ; prévisualisation des tableaux, OCR non intégré. |
| **3. Orchestration agentique** | LangGraph, routage programmé, clarification et boucles limitées. |
| **4. MCP** | Trois outils métier, approbation humaine, HMAC et idempotence. |
| **5. Sécurité** | RBAC, protection documentaire, journalisation, limites de requêtes et tests. |
| **6. Évaluation** | Métriques de recherche et API, reranker léger expérimental et MLflow. |
| **7. Déploiement** | Interface web et bot testés ; configuration Docker Compose validée, exécution complète à vérifier. |

### Technologies principales

| Domaine | Technologies |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic |
| Frontend | Streamlit |
| Orchestration et outils | LangChain, LangGraph, MCP / FastMCP |
| Modèles | BAAI/bge-m3, CLIP ViT-B/32, GPT-OSS-120B et Qwen via Groq |
| Recherche | Qdrant, similarité cosinus, Reciprocal Rank Fusion |
| Documents | PyMuPDF, langdetect |
| Évaluation | unittest, scikit-learn, MLflow |
| Déploiement | Docker, Docker Compose, Telegram |

## Résultats expérimentaux

### Corpus indexé

| Manuels PDF | Pages | Passages textuels | Images |
| :---: | :---: | :---: | :---: |
| 3 | 306 | 1 036 | 14 |

### Recherche documentaire — 34 questions annotées

| Métrique | Recherche initiale | Avec reranker BGE |
|---|---:|---:|
| Hit@5 (nommé Recall@5 dans le script historique) | 0,765 | **0,853** |
| Hit@20 | 0,941 | 0,941 |
| nDCG@5 | 0,606 | **0,771** |
| MRR@10 | 0,558 | **0,744** |

Le reranker BGE a été évalué hors ligne, avec un coût d'environ 39,7 secondes par question sur CPU. Il n'est pas activé systématiquement dans le RAG principal.

### Évaluation API — 34 questions

| Indicateur | Résultat observé |
|---|---:|
| Succès HTTP | 100 % (34/34) |
| Réponses avec citations | 44,1 % (15/34) |
| Page attendue citée | 29,4 % (10/34) |
| Latence moyenne | 12,07 s |

Le succès HTTP ne garantit pas l'exactitude d'une réponse. Une validation sémantique humaine reste nécessaire.

### Tests et expérimentation légère

- 8 tests locaux et simulés réussis.
- 13 scénarios d'intégration API réussis.
- Reranker lexical par régression logistique : 260 paires d'entraînement et 8 requêtes de test ; MRR sur candidats échantillonnés de 0,395 à 0,536 (non comparable directement au test BGE).
- Deux expériences enregistrées dans MLflow. Pas de fine-tuning complet de BGE.

## Structure du dépôt

```text
MAINTiDOC/
├── agent/            # LangGraph et orchestration
├── api/              # FastAPI et routes protégées
├── app/              # Interface Streamlit
├── data/             # Métadonnées documentaires
├── ingestion/        # Extraction, découpage et mise à jour
├── indexing/         # Index texte et image
├── rag/              # Génération, citations et analyse visuelle
├── mcp_server/       # Outils métier et approbations
├── security/         # Accès, limites, audit et métriques
├── eval/             # Évaluation et reranking
├── monitoring/       # Documentation MLflow
├── telegram/         # Bot en lecture seule
├── deployment/       # Configuration conteneurisée
├── tests/            # Tests locaux et d'intégration
├── docs/screenshots/ # Captures de démonstration
├── README_FINAL.md   # Guide détaillé
├── requirements.txt
└── docker-compose.maintidoc.yml
```

## Installation et lancement

### Prérequis

Python 3.11, Docker Desktop, Qdrant, un corpus PDF autorisé, les modèles locaux en cache et une clé Groq valide. Les PDF, modèles, index, résultats détaillés et secrets sont exclus du dépôt. Un clonage seul ne restaure pas les données. Certains scripts historiques d'indexation utilisent un chemin Windows absolu : l'adapter si nécessaire.

### 1. Préparer l'environnement (Windows)

```powershell
git clone https://github.com/Maryem-M-c/MAINTiDOC.git
cd MAINTiDOC
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pip install mcp langchain-mcp-adapters
```

Si l'environnement existe déjà, il est préférable de le conserver.

### 2. Configurer les variables locales

Créer un fichier `.env` à la racine et renseigner les valeurs :

```dotenv
GROQ_API_KEY=
API_KEY_TECHNICIEN=
API_KEY_RESPONSABLE=
APPROVAL_SECRET=
QDRANT_URL=http://localhost:6333
MAINTIDOC_MODEL_CACHE=models/huggingface
```

Générer séparément les secrets avec un générateur sécurisé. Ne jamais publier `.env`.

### 3. Préparer le corpus et Qdrant

Conserver les index existants si Qdrant est déjà configuré. Pour une installation neuve, placer les PDF autorisés dans `data/pdfs/`, adapter `data/documents_meta.yaml`, préparer les modèles en cache, puis utiliser les scripts d'[ingestion](ingestion/) et d'[indexation](indexing/). Certains scripts visuels recréent leurs collections : ne pas les lancer sur des données existantes sans sauvegarde.

### 4. Démarrer les services

Garder Qdrant démarré. Premier terminal :

```powershell
.\venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Deuxième terminal :

```powershell
.\venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

| Service | Adresse locale |
|---|---|
| Streamlit | http://127.0.0.1:8501 |
| Swagger / FastAPI | http://127.0.0.1:8000/docs |
| Qdrant | http://127.0.0.1:6333/dashboard |

### 5. Tester le projet

```powershell
powershell -ExecutionPolicy Bypass -File .\test_all.ps1
```

Lorsque l'API est démarrée :

```powershell
.\venv\Scripts\python.exe tests\smoke_api_final.py
```

Consulter le [guide complet](README_FINAL.md) pour Telegram, MLflow, l'évaluation et Docker Compose.

## Sécurité et limites

Le rôle provient de la clé API. Les documents sont filtrés avant génération, les outils MCP vérifient les droits et la création de ticket exige une confirmation liée à son contenu.

- La détection d'injections par règles n'est pas exhaustive.
- La présence de citations ne garantit pas l'exactitude technique.
- Le VLM peut se tromper ; les photos et passages utilisés par Groq sont transmis à un service tiers.
- Les checkpoints LangGraph sont conservés en mémoire ; les données métier sont fictives.
- L'OCR, la gestion des tableaux, l'évaluation étendue, le fine-tuning complet et le build Docker Compose restent à approfondir.
- Une mise en production nécessite des mesures de sécurité et de persistance supplémentaires.

## Documentation et transparence

- [Guide de lancement](README_FINAL.md)
- [Documentation MLflow](monitoring/README_monitoring.md)
- [Tests](tests/)

Projet pédagogique développé avec une assistance substantielle de ChatGPT pour la génération du code, le débogage et la documentation. Les intégrations, les exécutions et les résultats de tests ont été vérifiés progressivement sur l'environnement de développement de l'étudiante. Les résultats présentés ne constituent pas une certification.

**Maryem Mafrouz — EMSI — Année universitaire 2026–2027**
