import json
import os
import logging
from pathlib import Path
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler


# ---------- Configuration du journal d'audit ----------

# Récupération du dossier principal du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# Création du dossier des journaux
LOG_DIR = Path(os.getenv("MAINTIDOC_LOG_DIR", str(BASE_DIR / "logs")))
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Fichier contenant les événements de sécurité
AUDIT_FILE = LOG_DIR / "audit.jsonl"

# Création du logger dédié à MAINTiDOC
logger = logging.getLogger("maintidoc.audit")
logger.setLevel(logging.INFO)
logger.propagate = False

# Éviter la duplication des handlers
if not logger.handlers:

    # Rotation automatique pour limiter l'espace disque
    handler = RotatingFileHandler(
        AUDIT_FILE,
        maxBytes=2 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )

    handler.setFormatter(
        logging.Formatter("%(message)s")
    )

    logger.addHandler(handler)


# ---------- Enregistrement des événements ----------

def audit_event(
    event: str,
    user_id: str = "unknown",
    status: str = "success",
    equipment_id: str | None = None
):
    """
    Enregistre un événement de sécurité au format JSON.

    Aucun secret, mot de passe, jeton ou contenu
    complet de question ne doit être transmis.
    """

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "user_id": user_id,
        "status": status,
        "equipment_id": equipment_id
    }

    # Écriture d'un événement JSON par ligne
    logger.info(
        json.dumps(record, ensure_ascii=False)
    )