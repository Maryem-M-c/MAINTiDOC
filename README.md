# MAINTiDOC — Assistant documentaire multimodal et agentique pour la maintenance

## 1. Présentation du projet

MAINTiDOC est un assistant intelligent destiné à faciliter l'accès aux informations techniques contenues dans les manuels de maintenance industrielle.

Il utilise une architecture RAG (Retrieval-Augmented Generation) pour rechercher des passages pertinents dans une documentation technique et générer des réponses accompagnées de références aux sources.

## 2. Objectif

- Faciliter la consultation des manuels techniques.
- Retrouver rapidement les informations utiles.
- Générer des réponses contextualisées en français.
- Présenter les références documentaires.
- Contrôler les affirmations générées.
- Adapter l'accès aux documents selon le groupe utilisateur.

## 3. Périmètre de l'étape 1

La première version concerne le RAG textuel appliqué à deux familles d'équipements :

- Pompes industrielles.
- Moteurs électriques.

Le système constitue une aide documentaire. Il ne remplace pas un technicien qualifié, les procédures de sécurité ni un diagnostic technique réalisé sur le terrain. La validité des réponses dépend notamment de la qualité des documents, de la recherche et de la génération.

## 4. Architecture technique

| Composant | Technologie | Rôle |
|---|---|---|
| Interface | Streamlit | Interaction utilisateur |
| API | FastAPI | Communication avec le système RAG |
| Embeddings | BGE-M3 | Vectorisation des passages |
| Base vectorielle | Qdrant | Stockage et recherche sémantique |
| LLM | Groq API | Génération des réponses |
| Validation | Pydantic | Structuration des réponses |
| Traitement PDF | PyMuPDF | Extraction du texte |

### Fonctionnement

1. L'utilisateur pose une question.
2. L'API reçoit la question et le groupe utilisateur.
3. BGE-M3 transforme la question en vecteur.
4. Qdrant recherche les passages pertinents.
5. Les passages et la question sont transmis au modèle Groq.
6. La réponse structurée est vérifiée.
7. Streamlit affiche la réponse et les références.

## 5. Installation

Cloner le projet, créer l'environnement virtuel et installer les dépendances :

```powershell
cd D:\maintidoc
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configurer la variable `GROQ_API_KEY` dans un fichier `.env` à la racine du projet.

Ne jamais publier ce fichier.

## 6. Lancement

### Qdrant

Démarrer le conteneur Docker Qdrant configuré pour le projet.

Interface de contrôle :
http://localhost:6333/dashboard

### API FastAPI

Démarrer l'API depuis le module FastAPI du projet :

```powershell
python -m uvicorn MODULE_API:app --reload --port 8000
```

Remplacer `MODULE_API` par le chemin réel du module Python contenant l'objet `app`.

### Interface Streamlit

```powershell
streamlit run app/streamlit_app.py
```

## 7. Limites identifiées

- Dépendance à la qualité et à la couverture des documents PDF.
- Possibilité de récupérer des passages incomplets ou hors sujet.
- Répétitions de passages dans certaines recherches multilingues.
- Variabilité des réponses générées.
- Possibilité de réponses partielles ou d'affirmations incorrectes.
- Problèmes ponctuels de formatage des tableaux.
- Limites de quotas de l'API Groq.
- Transmission des passages documentaires à un service externe.
- Absence de garantie de diagnostic technique.

## 8. Sécurité et confidentialité

Les documents sont indexés localement dans Qdrant. Toutefois, les questions et les passages récupérés sont transmis à Groq pour la génération des réponses.

Les documents confidentiels ne doivent pas être transmis sans autorisation.

La clé API est conservée dans `.env`, exclu du dépôt Git.

## 9. Évolutions prévues

L'étape 2 portera sur l'intégration d'un modèle multimodal (VLM) hébergé localement afin d'exploiter également les informations visuelles des documents techniques.

## 10. Conclusion

MAINTiDOC V1 constitue une première implémentation d'un assistant documentaire RAG pour la maintenance industrielle. Les résultats expérimentaux et les limites observées sont documentés afin de permettre l'amélioration progressive du système.