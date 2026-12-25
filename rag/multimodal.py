from typing import Literal

from pydantic import BaseModel, Field

from indexing.search_images_hybrid import hybrid_search
from rag.chain import LLM_ERROR, NO_ANSWER, UNVERIFIABLE, answer, detect_family, detect_prompt_injection, SECURITY_REFUSAL
from rag.vision import analyze_image

import re
from typing import Literal

class Figure(BaseModel):
    document_id: str
    title: str
    page: int
    element_id: str


class AnalyzeResponse(BaseModel):
    status: Literal["answered", "needs_clarification"]
    answer: str
    citations: list[dict] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)
    observations: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    proposed_action: None = None


def _clarify(msg: str, question: str, obs=None, unc=None) -> AnalyzeResponse:
    return AnalyzeResponse(
        status="needs_clarification",
        answer=msg,
        observations=obs.observations if obs else [],
        uncertainties=unc or [],
        clarification_question=question,
    )


def analyze(image_bytes: bytes, question: str, group: str) -> AnalyzeResponse:
    if detect_prompt_injection(question):
        return AnalyzeResponse(status="needs_clarification", answer=SECURITY_REFUSAL)
    obs = analyze_image(image_bytes, question)
    unc = list(obs.incertitudes)

    if obs.qualite_image == "illisible":
        return _clarify(
            "La photographie est illisible : je ne peux pas l'exploiter.",
            "Pouvez-vous envoyer une photo plus nette et mieux éclairée ?",
            obs, unc + ["Image illisible."])

    texts = [
    t[:40]
    for t in obs.textes_lisibles
    if len(t) > 3 and not re.fullmatch(r"[A-Z]{1,2}\d?", t.strip())
       ][:10]
    search_query = " ".join([question] + texts)

    if not texts and detect_family(question) is None:
        return _clarify(
            "Je ne peux pas identifier l'équipement sur la photo ni dans la question.",
            "Pouvez-vous photographier la plaque signalétique ou préciser l'équipement ?",
            obs, unc + ["Équipement non identifiable."])

     # Recherche documentaire
    res = answer(question, group, search_query=search_query)

    if res.get("status") == "security_blocked":
        return AnalyzeResponse(status="needs_clarification", answer=SECURITY_REFUSAL)

    # Détecter la famille d'équipement
    family = detect_family(question)

    # Rechercher les figures de la bonne famille
    figures = [
        Figure(
            document_id=pl["document_id"],
            title=pl["title"],
            page=pl["page"],
            element_id=pl["element_id"]
        )
        for _, pl in hybrid_search(search_query, group, k=6)
        if family is None or pl.get("equipment_family") == family
    ][:2]


    if res["answer"] in (NO_ANSWER, UNVERIFIABLE, LLM_ERROR) or not res["citations"]:
        return AnalyzeResponse(
            status="needs_clarification",
            answer=res["answer"],
            observations=obs.observations,
            uncertainties=unc + ["Aucune source documentaire accessible n'a confirmé la demande."],
            clarification_question="Pouvez-vous préciser le modèle de l'équipement ou reformuler la question ?",
        )

    unc.append("Les observations visuelles ne sont pas des sources et ne confirment aucun diagnostic.")
    unc.append("Les figures proposées sont des pistes de recherche visuelle, à vérifier dans le manuel.")
    unc.append(
    "Les observations ci-dessus viennent d'un modèle de vision "
    "instable : elles peuvent être fausses."
)
    return AnalyzeResponse(
        status="answered",
        answer=res["answer"],
        citations=res["citations"],
        figures=figures,
        observations=obs.observations,
        uncertainties=unc,
    )