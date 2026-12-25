# Monitoring local
Le responsable peut afficher GET /metrics dans Swagger ou l'onglet Évaluation et audit.
Les compteurs proviennent des journaux conservés (rotation limitée) et non d'une base permanente.
Lancer avec la clé responsable dans le champ x-api-key; ne publier ni clé ni journal.
L'évaluation API enregistre taux de citations, page attendue trouvée et latence moyenne.
Pour le suivi MLflow facultatif :
`python -m pip install mlflow` puis `python eval/evaluate_api.py --limit 34 --mlflow`.
`mlflow ui --backend-store-uri ./mlruns --host 127.0.0.1 --port 5000`.
Les résultats ne sont pas préremplis.
