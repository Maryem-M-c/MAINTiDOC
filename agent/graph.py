
import json
import os
import sys
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt
from langchain_mcp_adapters.client import MultiServerMCPClient

# Module de journalisation des décisions de l'agent
from security.audit import audit_event

# Import du RAG et des mécanismes de sécurité
from rag.chain import (
    answer,
    detect_prompt_injection,
    SECURITY_REFUSAL, detect_family
)


class MaintiDocState(TypedDict, total=False):
    operation: str
    question: str
    user_group: str
    user_id: str
    equipment_id: str
    title: str
    description: str
    approval_token: str
    result: dict
    status: str
    draft_created_at: float
    attempts: int
    search_query: str


async def get_mcp_tools(user_id: str):
    client = MultiServerMCPClient({
        "maintenance": {
            "transport": "stdio",
            "command": sys.executable,
            "args": ["-m", "mcp_server.server"],
            "env": {
                **{k: v for k, v in os.environ.items() if k.upper() in {
                    "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE",
                    "HOME", "APPDATA", "LOCALAPPDATA", "APPROVAL_SECRET",
                    "MAINTIDOC_TICKETS_FILE", "PYTHONPATH"}},
                "MCP_USER_ID": user_id,
            },
        }
    })

    tools = await client.get_tools()
    return {tool.name: tool for tool in tools}


# ---------- Nœud 1 : RAG ----------

def documentary_answer(state: MaintiDocState):
    """Effectue une recherche documentaire avec le RAG."""

    # Calcul du nombre de tentatives de recherche
    attempts = state.get("attempts", 0) + 1

    # Appel du système RAG
    result = answer(
        state["question"],
        state["user_group"],
        search_query=state.get("search_query")
    )

    # Détermination du résultat de la recherche
    if result.get("status") == "security_blocked":
        audit_status = "blocked"
    elif result.get("citations"):
        audit_status = "citations_found"
    else:
        audit_status = "no_citations"

    # Journalisation sans enregistrer la question
    # ni le contenu des documents
    audit_event(
        event="rag_search",
        user_id=state["user_id"],
        status=audit_status
    )

    print(f"[LangGraph] Recherche RAG : tentative {attempts}/2")

    return {
        "result": result,
        "attempts": attempts,
        "status": "answered"
    }
#Cette fonction transforme la réponse MCP en dictionnaire Python exploitable.
def normalize_mcp_result(result):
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
            try:
                result = json.loads(text_result)
            except json.JSONDecodeError:
                result = None

    if not isinstance(result, dict):
        return {
            "status": "error",
            "error": "Réponse MCP invalide."
        }

    return result

def audit_mcp_operation(
    state: MaintiDocState,
    event: str,
    status: str
):
    """Enregistre le résultat d'une opération MCP."""

    # Récupération de l'identifiant de l'équipement
    equipment_id = state.get("equipment_id")

    # Ne conserver que les identifiants connus
    if equipment_id not in ["EQ-001", "EQ-002", "EQ-003"]:
        equipment_id = None

    # Journalisation sans données confidentielles
    audit_event(
        event=event,
        user_id=state["user_id"],
        status=status,
        equipment_id=equipment_id
    )

# ---------- Nœud 2 : Historique ----------
async def equipment_history(state: MaintiDocState):

    try:
        # Récupération des outils MCP
        tools = await get_mcp_tools(state["user_id"])

        # Consultation de l'historique
        result = await tools["get_equipment_history"].ainvoke({
            "equipment_id": state["equipment_id"]
        })

        # Normalisation de la réponse MCP
    except Exception:
        audit_mcp_operation(state, "mcp_history", "communication_error")
        return {"status": "error", "result": {"error": "Erreur de communication MCP."}}

    result = normalize_mcp_result(result)

    # Gestion et journalisation des erreurs
    if "error" in result:
        status = result.get("status", "error")

        audit_mcp_operation(
            state,
            "mcp_history",
            status
        )

        return {
            "result": result,
            "status": status
        }

    # Journalisation de la consultation réussie
    audit_mcp_operation(
        state,
        "mcp_history",
        "history_retrieved"
    )

    return {
        "result": result,
        "status": "history_retrieved"
    }

# ---------- Nœud 3 : Tickets ouverts ----------
async def open_tickets(state: MaintiDocState):

    try:
        # Récupération des outils MCP
        tools = await get_mcp_tools(state["user_id"])

        # Consultation des tickets ouverts
        result = await tools["get_open_tickets"].ainvoke({
            "equipment_id": state["equipment_id"]
        })

        # Normalisation de la réponse
    except Exception:
        audit_mcp_operation(state, "mcp_tickets", "communication_error")
        return {"status": "error", "result": {"error": "Erreur de communication MCP."}}

    result = normalize_mcp_result(result)

    # Journalisation des erreurs et des accès refusés
    if "error" in result:
        status = result.get("status", "error")

        audit_mcp_operation(
            state,
            "mcp_tickets",
            status
        )

        return {
            "result": result,
            "status": status
        }

    # Journalisation de la consultation réussie
    audit_mcp_operation(
        state,
        "mcp_tickets",
        "tickets_retrieved"
    )

    return {
        "result": result,
        "status": "tickets_retrieved"
    }
# ---------- Nœud 4 : Approbation humaine ----------
async def create_approved_ticket(state: MaintiDocState):
    """Création d'un ticket après validation humaine."""

    # Suspension du workflow en attendant la décision humaine
    decision = interrupt({
        "type": "approval_required",
        "message": "Confirmez-vous la création de ce ticket ?",
        "equipment_id": state["equipment_id"],
        "title": state["title"],
        "description": state["description"]
    })

    # Cas 1 : l'utilisateur refuse la création
    if not decision.get("approved"):

        audit_mcp_operation(
            state,
            "ticket_approval",
            "rejected"
        )

        return {
            "status": "rejected",
            "result": {
                "message": "Création refusée par l'utilisateur."
            }
        }

    # Enregistrement de la validation humaine
    audit_mcp_operation(
        state,
        "ticket_approval",
        "approved"
    )

    # Vérification de la présence du jeton d'approbation
    token = decision.get("approval_token")

    if not token:

        audit_mcp_operation(
            state,
            "mcp_create_ticket",
            "missing_token"
        )

        return {
            "status": "error",
            "result": {
                "error": "Jeton d'approbation manquant."
            }
        }

    try:
        # Récupération des outils MCP
        tools = await get_mcp_tools(state["user_id"])

        # Création du ticket via le serveur MCP
        result = await tools["create_ticket"].ainvoke({
            "equipment_id": state["equipment_id"],
            "title": state["title"],
            "description": state["description"],
            "approval_token": token
        })

        # Normalisation de la réponse MCP
        result = normalize_mcp_result(result)

        status = result.get("status", "error")
        if status not in ("created", "already_exists") and "error" not in result:
            result = {"status": "error", "error": "Réponse MCP inattendue."}
            status = "error"

    except Exception:
        # Journalisation sans exposer les détails sensibles
        audit_mcp_operation(
            state,
            "mcp_create_ticket",
            "communication_error"
        )

        return {
            "status": "error",
            "result": {
                "error": "Erreur de communication MCP."
            }
        }

    # Enregistrement du résultat réel de la création
    audit_mcp_operation(
        state,
        "mcp_create_ticket",
        status
    )

    return {
        "result": result,
        "status": status
    }

# ---------- Construction du graphe ----------
def check_access(state: MaintiDocState):
    allowed_users = {
        "techniciens": "tech1",
        "responsables": "resp1",
    }

    group = state.get("user_group")
    user_id = state.get("user_id")

    if group not in allowed_users:
        raise PermissionError("Groupe non autorisé.")

    if allowed_users[group] != user_id:
        raise PermissionError("Identité non autorisée.")

    return {"status": "access_granted"}

def analyze_request(state: MaintiDocState):
    operation = state.get("operation")

    allowed_operations = [
        "question",
        "history",
        "tickets",
        "draft_ticket"
    ]

    if operation not in allowed_operations:
        raise ValueError("Opération non reconnue.")

    return {"status": "request_analyzed"}
def clarify_question(state: MaintiDocState):
    """Demande une précision lorsque l'équipement est ambigu."""

    # Traçabilité de la décision de clarification
    audit_event(
        event="question_clarification",
        user_id=state["user_id"],
        status="needs_clarification"
    )

    return {
        "status": "needs_clarification",
        "result": {
            "answer": (
                "Pouvez-vous préciser l'équipement concerné : "
                "moteur ABB ou pompe PACO ?"
            ),
            "citations": []
        }
    }

def verify_response(state: MaintiDocState):
    result = state.get("result", {})
    # Ne jamais relancer une recherche bloquée par le RAG
    if result.get("status") == "security_blocked":
        return {"status": "security_blocked"}

    if result.get("citations"):
        return {"status": "answered"}

    if state.get("attempts", 0) < 2:
        return {"status": "retry_required"}

    return {
        "status": "needs_clarification",
        "result": {
            "answer": (
                "Je ne trouve pas de source suffisante. "
                "Pouvez-vous préciser votre question ?"
            ),
            "citations": []
        }
    }

def reformulate_query(state: MaintiDocState):
    question = state["question"]

    new_query = (
        f"{question} documentation technique "
        "manuel constructeur maintenance"
    )

    return {
        "search_query": new_query,
        "status": "query_reformulated"
    }


def route_after_verification(state: MaintiDocState):
    if state.get("status") == "retry_required":
        return "reformulate"

    return END

def security_blocked(state: MaintiDocState):
    """Bloque les demandes suspectes sans appeler le LLM."""

    print("[SECURITY] Prompt injection détecté.")

    # Enregistrement de la tentative de manipulation
    # Sans conserver le contenu de la question
    audit_event(
        event="prompt_injection",
        user_id=state["user_id"],
        status="blocked"
    )

    return {
        "status": "security_blocked",
        "result": {
            "answer": SECURITY_REFUSAL,
            "citations": []
        }
    }

def build_graph():

    workflow = StateGraph(MaintiDocState)

    workflow.add_node("check_access", check_access)
    workflow.add_node("analyze", analyze_request)
    workflow.add_node("clarify", clarify_question)  
    workflow.add_node("verify_response", verify_response)
    workflow.add_node("reformulate", reformulate_query)
    workflow.add_node("rag", documentary_answer)
    workflow.add_node("history", equipment_history)
    workflow.add_node("tickets", open_tickets)
    workflow.add_node("create_ticket", create_approved_ticket)
    # Nœud chargé de bloquer les demandes suspectes
    workflow.add_node("security_blocked", security_blocked)
    def route(state: MaintiDocState):
        operation = state.get("operation")

        if operation == "question":
                # Vérification de sécurité avant la clarification
                # et avant toute recherche documentaire
            if detect_prompt_injection(state.get("question", "")):
               return "security_blocked"


            question = state.get("question", "").lower()

            if detect_family(question) is None:
                return "clarify"

        routes = {
            "question": "rag",
            "history": "history",
            "tickets": "tickets",
            "draft_ticket": "create_ticket",
        }

        if operation not in routes:
            raise ValueError("Opération inconnue.")

        return routes[operation]

    workflow.add_edge(START, "check_access")
    workflow.add_edge("check_access", "analyze")
    workflow.add_conditional_edges("analyze", route)

    workflow.add_edge("rag", "verify_response")

    workflow.add_conditional_edges(
    "verify_response",
    route_after_verification,
    {
        "reformulate": "reformulate",
        END: END
    }
)

    workflow.add_edge("reformulate", "rag")

    for node in ["history", "tickets", "create_ticket", "clarify"]:
        workflow.add_edge(node, END)

    # Une demande bloquée termine immédiatement le workflow
    workflow.add_edge("security_blocked", END)

    memory = MemorySaver()

    return workflow.compile(checkpointer=memory)


graph = build_graph()
