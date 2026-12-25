import json
import os
import sys
import tempfile
from security.file_lock import file_lock
from security.access import USERS, EQUIPMENT, equipment_error
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from mcp_server.approval import content_hash, verify_token

mcp = FastMCP("maintenance-demo")

TICKETS_FILE = Path(os.getenv("MAINTIDOC_TICKETS_FILE", "data/mcp_tickets.json"))

#« J'ai développé un workflow agentique avec LangGraph, composé
#  de quatre nœuds spécialisés et connecté à un serveur MCP qui expose
#  trois outils de maintenance. »

HISTORY = {
    "EQ-001": [
        {"date": "2026-08-12", "type": "Graissage", "note": "Roulements regraissés."},
        {"date": "2026-10-03", "type": "Inspection", "note": "Vibrations légères relevées."},
    ],
    "EQ-002": [
        {"date": "2026-09-20", "type": "Contrôle", "note": "Câble d'alimentation inspecté."},
    ],
    "EQ-003": [
        {"date": "2026-07-01", "type": "Remplacement", "note": "Garniture mécanique remplacée."},
    ],
}

SEED_TICKETS = [
    {"ticket_id": "T-1001", "equipment_id": "EQ-001", "status": "open",
     "title": "Vibrations anormales", "description": "Suivi des vibrations.",
     "created_by": "seed", "idempotency_key": "seed-1"},
]


def log(msg: str):
    # JAMAIS print() : stdout sert au protocole MCP
    print(f"[mcp-server] {msg}", file=sys.stderr)


def current_user():
    """Identité fixée par le backend au lancement du serveur (jamais par le LLM)."""
    uid = os.getenv("MCP_USER_ID", "")
    group = USERS.get(uid)
    return (uid, group) if group else (None, None)


def check_access(equipment_id: str):
    uid, _ = current_user()
    err = equipment_error(uid, equipment_id)
    if err:
        log(f"ACCÈS REFUSÉ user={uid} status={err['status']}")
    return (None, err["error"]) if err else (uid, None)


def access_error(err: str) -> dict:
    codes = {
        "Utilisateur inconnu.": "unauthorized",
        "Équipement introuvable.": "not_found",
        "Accès refusé à cet équipement.": "access_denied",
    }

    return {
        "status": codes.get(err, "error"),
        "error": err
    }

def ticket_lock():
    # Tous les processus MCP utilisent le même verrou de fichier.
    TICKETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    return file_lock(str(TICKETS_FILE) + ".lock", timeout=20)


def load_tickets() -> list:
    # À appeler sous verrou si une lecture/modification/écriture est prévue.
    if TICKETS_FILE.exists():
        return json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
    save_tickets(SEED_TICKETS)
    return list(SEED_TICKETS)


def save_tickets(tickets: list):
    # Écriture atomique : le fichier d'origine reste intact en cas d'échec.
    TICKETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=TICKETS_FILE.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(tickets, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, TICKETS_FILE)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@mcp.tool()
def get_equipment_history(equipment_id: str) -> dict:
    """Historique des interventions d'un équipement (lecture seule)."""
    uid, err = check_access(equipment_id)
    if err:
        return access_error(err)
    log(f"history user={uid} equipment={equipment_id}")
    return {"equipment_id": equipment_id, "name": EQUIPMENT[equipment_id]["name"],
            "history": HISTORY.get(equipment_id, [])}


@mcp.tool()
def get_open_tickets(equipment_id: str) -> dict:
    """Tickets ouverts d'un équipement (lecture seule)."""
    uid, err = check_access(equipment_id)
    if err:
        return access_error(err)
    log(f"open_tickets user={uid} equipment={equipment_id}")
    with ticket_lock():
        tickets = [t for t in load_tickets()
                   if t["equipment_id"] == equipment_id and t["status"] == "open"]
    return {"equipment_id": equipment_id, "tickets": tickets}


@mcp.tool()
def create_ticket(equipment_id: str, title: str, description: str,
                  approval_token: str) -> dict:
    """Crée un ticket. Exige un jeton d'approbation humaine lié au contenu exact."""
    uid, err = check_access(equipment_id)
    if err:
        return access_error(err)
    if ("\x1f" in title or "\x1f" in description or
            not (3 <= len(title.strip()) <= 120) or not (3 <= len(description.strip()) <= 2000)):
        return {
    "status": "invalid_input",
    "error": "Titre ou description de longueur invalide."
}
    if not verify_token(approval_token, uid, equipment_id, title, description):
        log(f"JETON REFUSÉ user={uid} equipment={equipment_id}")
        return {
    "status": "approval_denied",
    "error": "Approbation absente, expirée ou ne correspondant pas au contenu."
}
    # Le verrou couvre aussi le contrôle anti-doublon.
    with ticket_lock():
        key = content_hash(uid, equipment_id, title, description)
        tickets = load_tickets()
        for t in tickets:
            if t.get("idempotency_key") == key:
                return {"status": "already_exists", "ticket": t}

        ticket = {
            "ticket_id": f"T-{1001 + len(tickets)}",
            "equipment_id": equipment_id, "status": "open",
            "title": title, "description": description,
            "created_by": uid, "idempotency_key": key,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        tickets.append(ticket)
        save_tickets(tickets)
        log(f"TICKET CRÉÉ {ticket['ticket_id']} user={uid}")
        return {"status": "created", "ticket": ticket}


if __name__ == "__main__":
    mcp.run()  # transport stdio