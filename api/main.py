import hmac
import os

import uuid
import asyncio
import time
from security.access import equipment_error
from security.limits import RateLimiter
from rag.chain import detect_prompt_injection, SECURITY_REFUSAL

from langgraph.types import Command
from agent.graph import graph
from mcp_server.approval import make_token

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from fastapi import File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool

from rag.multimodal import AnalyzeResponse, analyze

from rag.chain import answer

# Module de journalisation des événements de sécurité
from security.audit import audit_event

load_dotenv()

app = FastAPI(title="MaintiDoc API", version="1.0")
# Un seul worker Uvicorn pour les checkpoints et les verrous en mémoire.
approval_lock = asyncio.Lock()
limiter = RateLimiter(limit=max(1, int(os.getenv("MAINTIDOC_RATE_LIMIT", "60"))))
DRAFT_TTL = 600


# clé API -> groupe (défini côté serveur, jamais par le client)
KEYS = {}
for env_name, group in [("API_KEY_TECHNICIEN", "techniciens"),
                        ("API_KEY_RESPONSABLE", "responsables")]:
    value = os.getenv(env_name)
    if value:
        if value in KEYS:
            raise RuntimeError("Les deux clés API doivent être différentes.")
        KEYS[value] = group


def group_from_key(api_key: str | None):

    # Vérification de la présence de la clé API
    if not api_key:
        audit_event(
            event="authentication",
            status="missing_key"
        )

        raise HTTPException(
            status_code=401,
            detail="Clé API manquante."
        )

    # Comparaison sécurisée avec les clés autorisées
    for key, group in KEYS.items():
        if hmac.compare_digest(api_key.encode(), key.encode()):

            # Récupération de l'identité côté serveur
            user_id = USER_BY_GROUP[group]

            # Enregistrement de l'authentification réussie
            audit_event(
                event="authentication",
                user_id=user_id,
                status="success"
            )

            if not limiter.allow(user_id):
                audit_event("rate_limit", user_id, "blocked")
                raise HTTPException(429, "Trop de requêtes. Réessayez dans une minute.",
                                    headers={"Retry-After": "60"})
            return group

    # Enregistrement du refus sans exposer la clé API
    audit_event(
        event="authentication",
        status="invalid_key"
    )

    raise HTTPException(
        status_code=401,
        detail="Clé API invalide."
    )
# Identité MCP déterminée exclusivement côté backend
USER_BY_GROUP = {
    "techniciens": "tech1",
    "responsables": "resp1",
}

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)



class EquipmentRequest(BaseModel):
    equipment_id: str = Field(min_length=1, max_length=32)


class DraftTicketRequest(BaseModel):
    equipment_id: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=3, max_length=2000)


class ApprovalRequest(BaseModel):
    thread_id: uuid.UUID
    approved: bool


class Citation(BaseModel):
    ref: int
    document_id: str
    title: str
    page: int
    score: float
    extraits: list[str]


class AskResponse(BaseModel):
    answer: str
    citations: list[Citation]


@app.get("/health")
def health():
    return {"status": "ok"}

'''
@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, x_api_key: str | None = Header(default=None)):
    group = group_from_key(x_api_key)
    return answer(body.question, group)
'''

@app.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest,
    x_api_key: str | None = Header(default=None)
):
    group = group_from_key(x_api_key)
    user_id = USER_BY_GROUP[group]

    result = await graph.ainvoke(
        {
            "operation": "question",
            "attempts": 0,
            "question": body.question,
            "user_group": group,
            "user_id": user_id,
        },
        config={
            "configurable": {
                "thread_id": str(uuid.uuid4())
            }
        }
    )

    return result["result"]

MAX_IMAGE = 5 * 1024 * 1024


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_endpoint(
    question: str = Form(..., min_length=3, max_length=1000),
    image: UploadFile = File(...),
    x_api_key: str | None = Header(default=None),
):
    group = group_from_key(x_api_key)
    if detect_prompt_injection(question):
        audit_event("prompt_injection", USER_BY_GROUP[group], "blocked")
        return AnalyzeResponse(status="needs_clarification", answer=SECURITY_REFUSAL)
    if image.content_type not in ("image/png", "image/jpeg"):
        raise HTTPException(status_code=400, detail="Format accepté : PNG ou JPEG.")
    data = await image.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        raise HTTPException(status_code=413, detail="Image trop lourde (5 Mo max).")
    try:
        return await run_in_threadpool(analyze, data, question, group)
    except Exception as e:
        print("Erreur /analyze :", type(e).__name__)
        raise HTTPException(status_code=502, detail="Analyse indisponible.")


# ---------- BLOC 4 : LANGGRAPH + MCP ----------

def parse_mcp_result(result):
    """Convertit les blocs de réponse MCP en données JSON."""
    if isinstance(result, list):
        text_result = next(
            (
                item["text"]
                for item in result
                if isinstance(item, dict)
                and item.get("type") == "text"
            ),
            None
        )

        if text_result:
            import json
            return json.loads(text_result)

    return result

def check_mcp_error(result: dict):
    status = result.get("status")

    error_codes = {
        "unauthorized": 401,
        "access_denied": 403,
        "not_found": 404,
        "invalid_input": 422,
        "approval_denied": 403,
        "error": 502,
        "unknown": 502
    }

    if status in error_codes:
        details = result.get("result", {})

        if not isinstance(details, dict):
            details = {}

        raise HTTPException(
            status_code=error_codes[status],
            detail=details.get("error", "Erreur MCP.")
        )


@app.post("/agent/history")
async def agent_history(
    body: EquipmentRequest,
    x_api_key: str | None = Header(default=None)
):
    group = group_from_key(x_api_key)
    user_id = USER_BY_GROUP[group]

    result = await graph.ainvoke(
        {
            "operation": "history",
            "user_group": group,
            "user_id": user_id,
            "equipment_id": body.equipment_id,
        },
        config={
            "configurable": {
                "thread_id": str(uuid.uuid4())
            }
        }
    )
    check_mcp_error(result)
    return {
        "status": result["status"],
        "result": parse_mcp_result(result["result"])
    }


@app.post("/agent/tickets")
async def agent_tickets(
    body: EquipmentRequest,
    x_api_key: str | None = Header(default=None)
):
    group = group_from_key(x_api_key)
    user_id = USER_BY_GROUP[group]

    result = await graph.ainvoke(
        {
            "operation": "tickets",
            "user_group": group,
            "user_id": user_id,
            "equipment_id": body.equipment_id,
        },
        config={
            "configurable": {
                "thread_id": str(uuid.uuid4())
            }
        }
    )

    check_mcp_error(result)
    return {
        "status": result["status"],
        "result": parse_mcp_result(result["result"])
    }


@app.post("/agent/draft")
async def agent_draft(
    body: DraftTicketRequest,
    x_api_key: str | None = Header(default=None)
):
    group = group_from_key(x_api_key)
    user_id = USER_BY_GROUP[group]

    err = equipment_error(user_id, body.equipment_id)
    if err:
        audit_event("ticket_draft", user_id, err["status"])
        check_mcp_error({"status": err["status"], "result": err})
    if "\x1f" in body.title or "\x1f" in body.description or len(body.title.strip()) < 3 or len(body.description.strip()) < 3:
        raise HTTPException(422, "Titre ou description invalide.")
    thread_id = str(uuid.uuid4())

    result = await graph.ainvoke(
        {
            "operation": "draft_ticket",
            "draft_created_at": time.time(),
            "user_group": group,
            "user_id": user_id,
            "equipment_id": body.equipment_id,
            "title": body.title,
            "description": body.description,
        },
        config={
            "configurable": {
                "thread_id": thread_id
            }
        }
    )

    interruptions = result.get("__interrupt__", [])

    if not interruptions:
        raise HTTPException(
            status_code=500,
            detail="La demande de confirmation n'a pas été créée."
        )

    audit_event("ticket_draft", user_id, "approval_required", body.equipment_id)
    return {
        "status": "approval_required",
        "thread_id": thread_id,
        "confirmation": interruptions[0].value
    }


@app.post("/agent/approve", responses={403: {"description": "Accès refusé"},
                                          409: {"description": "Déjà traité"},
                                          410: {"description": "Brouillon expiré"}})
async def agent_approve(body: ApprovalRequest,
                        x_api_key: str | None = Header(default=None)):
    group = group_from_key(x_api_key)
    user_id = USER_BY_GROUP[group]
    config = {"configurable": {"thread_id": str(body.thread_id)}}
    # Le verrou couvre lecture, validation et reprise pour éviter le replay simultané.
    # Ce verrou global est adapté à une seule instance API.
    async with approval_lock:
        snapshot = await graph.aget_state(config)
        saved = snapshot.values
        if not saved or saved.get("operation") != "draft_ticket":
            raise HTTPException(404, "Brouillon introuvable ou expiré.")
        if saved.get("user_id") != user_id or saved.get("user_group") != group:
            audit_event("approval_owner", user_id, "access_denied")
            raise HTTPException(403, "Accès refusé à ce brouillon.")
        if not any(task.interrupts for task in snapshot.tasks):
            audit_event("approval_replay", user_id, "blocked")
            raise HTTPException(409, "Cette demande a déjà été traitée.")
        created = saved.get("draft_created_at", 0)
        if not 0 <= time.time() - created <= DRAFT_TTL:
            audit_event("approval_expired", user_id, "blocked")
            raise HTTPException(410, "Brouillon expiré. Préparez un nouveau ticket.")
        err = equipment_error(user_id, saved["equipment_id"])
        if err:
            check_mcp_error({"status": err["status"], "result": err})
        decision = {"approved": body.approved}
        if body.approved:
            # Jeton signé côté serveur; le client ne fournit jamais le contenu à signer.
            decision["approval_token"] = make_token(
                user_id, saved["equipment_id"], saved["title"], saved["description"])
        result = await graph.ainvoke(Command(resume=decision), config=config)
        check_mcp_error(result)
        return {"status": result["status"], "result": parse_mcp_result(result.get("result"))}


@app.get("/metrics")
def metrics(x_api_key: str | None = Header(default=None)):
    """Indicateurs d'audit agrégés; accessibles uniquement au responsable."""
    if group_from_key(x_api_key) != "responsables":
        raise HTTPException(403, "Réservé aux responsables.")
    from security.metrics import audit_summary
    return audit_summary()
