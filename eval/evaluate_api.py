"""Évaluation sur les questions déjà annotées, sans création de ticket.
La correspondance document/page n'est PAS une mesure de vérité de la réponse.
"""
import argparse
import json
import os
import time
from pathlib import Path
import requests
from dotenv import load_dotenv

def main():
    load_dotenv()
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=34)
    p.add_argument("--mlflow", action="store_true")
    a = p.parse_args()
    if a.limit < 1:
        p.error("--limit doit être positif")
    key = os.getenv("API_KEY_RESPONSABLE")
    if not key:
        raise SystemExit("API_KEY_RESPONSABLE absente du .env")
    url = os.getenv("MAINTIDOC_API_URL", "http://127.0.0.1:8000")
    headers = {"x-api-key": key}
    annotated = [x for x in json.loads(Path("eval/candidates.json").read_text(encoding="utf-8"))
                 if x.get("verifie") is True][:a.limit]
    rows = []
    for i, case in enumerate(annotated, 1):
        start = time.perf_counter()
        try:
            r = requests.post(url+"/ask", headers=headers, json={"question":case["question"]}, timeout=300)
            r.raise_for_status()
            citations = r.json().get("citations",[])
            rows.append({"id": i, "expected_document":case["document_id"],"expected_page":case["page"],
                         "ok": True,"has_citations":bool(citations),
                         "page_hit":any(c["document_id"]==case["document_id"] and c["page"]==case["page"] for c in citations),
                         "seconds":time.perf_counter()-start})
        except (requests.RequestException, ValueError, KeyError):
            rows.append({"id":i,"ok":False,"seconds":time.perf_counter()-start})
        print(f"{i}/{len(annotated)}")
    n = len(rows)
    if not n:
        raise SystemExit("Aucune annotation validée.")
    metrics = {"n_questions":n, "api_success_rate":sum(r["ok"] for r in rows)/n,
               "citation_rate":sum(r.get("has_citations",False) for r in rows)/n,
               "expected_page_hit_rate":sum(r.get("page_hit",False) for r in rows)/n,
               "mean_latency_seconds":sum(r["seconds"] for r in rows)/n}
    report = {"metrics":metrics,"details":rows}
    Path("eval/results_api_final.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(metrics,indent=2))
    if a.mlflow:
        import mlflow
        mlflow.set_tracking_uri(Path("mlruns").resolve().as_uri())
        mlflow.set_experiment("MaintiDoc-API")
        with mlflow.start_run():
            mlflow.log_metrics(metrics)
            mlflow.log_artifact("eval/results_api_final.json")

if __name__ == "__main__":
    main()
