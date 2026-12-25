import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


import asyncio
from agent.graph import graph
from langgraph.types import Command
from mcp_server.approval import make_token




async def main():
    thread_id = "test-approval-002"

    config = {"configurable": {"thread_id": thread_id}}

    title = "Vibrations anormales"
    description = (
        "Des vibrations anormales ont été détectées "
        "sur le moteur EQ-001. Une inspection est nécessaire."
    )

    # 1. Demander la création du ticket
    result = await graph.ainvoke(
        {
            "operation": "draft_ticket",
            "user_id": "tech1",
            "user_group": "techniciens",
            "equipment_id": "EQ-001",
            "title": title,
            "description": description,
        },
        config=config,
    )

    print("AVANT APPROBATION :", result.get("__interrupt__"))

    # 2. Simuler l'approbation côté API
    token = make_token(
        "tech1",
        "EQ-001",
        title,
        description,
    )

    # 3. Reprendre le graphe
    result = await graph.ainvoke(
        Command(
            resume={
                "approved": True,
                "approval_token": token,
            }
        ),
        config=config,
    )

    print("APRÈS APPROBATION :", result)


if __name__ == "__main__":
    asyncio.run(main())
