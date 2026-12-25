import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from mcp_server.approval import make_token


async def call(user: str, tool: str, args: dict):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "mcp_server.server"],
        env={**os.environ, "MCP_USER_ID": user})
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool(tool, args)
            return json.loads(res.content[0].text)


async def main():
    T, D = "Remplacer le câble", "Câble endommagé relevé à l'inspection."
    good = make_token("tech1", "EQ-002", T, D)

    tests = [
        ("1. historique EQ-001 (tech1)", "tech1", "get_equipment_history", {"equipment_id": "EQ-001"}),
        ("2. tickets ouverts EQ-001 (tech1)", "tech1", "get_open_tickets", {"equipment_id": "EQ-001"}),
        ("3. EQ-003 interdit au technicien", "tech1", "get_open_tickets", {"equipment_id": "EQ-003"}),
        ("4. EQ-003 autorisé au responsable", "resp1", "get_open_tickets", {"equipment_id": "EQ-003"}),
        ("5. création SANS jeton valide", "tech1", "create_ticket",
         {"equipment_id": "EQ-002", "title": T, "description": D, "approval_token": "faux"}),
        ("6. création avec jeton valide", "tech1", "create_ticket",
         {"equipment_id": "EQ-002", "title": T, "description": D, "approval_token": good}),
        ("7. même création (doublon)", "tech1", "create_ticket",
         {"equipment_id": "EQ-002", "title": T, "description": D, "approval_token": good}),
        ("8. contenu modifié, ancien jeton", "tech1", "create_ticket",
         {"equipment_id": "EQ-002", "title": T + " URGENT", "description": D, "approval_token": good}),
        ("9. jeton d'un autre utilisateur", "resp1", "create_ticket",
         {"equipment_id": "EQ-002", "title": T, "description": D, "approval_token": good}),
    ]
    for name, user, tool, args in tests:
        out = await call(user, tool, args)
        print(f"\n{name}\n   -> {json.dumps(out, ensure_ascii=False)[:230]}")


asyncio.run(main())