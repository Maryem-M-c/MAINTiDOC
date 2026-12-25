"""Autorisations de démonstration; source commune pour API et MCP."""
USERS = {"tech1": "techniciens", "resp1": "responsables"}
EQUIPMENT = {
    "EQ-001": {"name": "Moteur ABB atelier 1", "family": "moteur",
               "groups": ["techniciens", "responsables"]},
    "EQ-002": {"name": "Pompe PACO PIP 1 HP", "family": "pompe",
               "groups": ["techniciens", "responsables"]},
    "EQ-003": {"name": "Pompe PACO PIP 2 HP", "family": "pompe",
               "groups": ["responsables"]},
}

def equipment_error(user_id, equipment_id):
    """Retourne un code métier stable sans exposer de données."""
    group = USERS.get(user_id)
    if not group:
        return {"status": "unauthorized", "error": "Utilisateur inconnu."}
    equipment = EQUIPMENT.get(equipment_id)
    if equipment is None:
        return {"status": "not_found", "error": "Équipement introuvable."}
    if group not in equipment["groups"]:
        return {"status": "access_denied", "error": "Accès refusé à cet équipement."}
    return None
