"""Tests sans Groq, Qdrant, ni modification des tickets/journaux réels."""
import os
import tempfile
import unittest
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from security.limits import RateLimiter
from security.access import equipment_error
from mcp_server import approval, server

class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = patch.dict(os.environ, {"APPROVAL_SECRET": "secret-test-only",
                                           "MCP_USER_ID": "tech1"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.file = patch.object(server, "TICKETS_FILE", Path(self.tmp.name)/"tickets.json")
        self.file.start()
        self.addCleanup(self.file.stop)

    def test_access(self):
        self.assertIsNone(equipment_error("tech1", "EQ-001"))
        self.assertEqual(server.get_equipment_history("EQ-003")["status"], "access_denied")
        self.assertEqual(server.get_open_tickets("EQ-999")["status"], "not_found")
        with patch.dict(os.environ, {"MCP_USER_ID": "resp1"}):
            self.assertIn("history", server.get_equipment_history("EQ-003"))

    def test_token(self):
        args = ("tech1","EQ-002","Test ticket","Description test")
        token = approval.make_token(*args)
        self.assertTrue(approval.verify_token(token,*args))
        self.assertFalse(approval.verify_token(token,*args[:-1],"modifié"))
        self.assertFalse(approval.verify_token(token,"resp1",*args[1:]))
        self.assertFalse(approval.verify_token(approval.make_token(*args,ts=int(time.time())-601),*args))
        self.assertFalse(approval.verify_token(approval.make_token(*args,ts=int(time.time())+100),*args))
        self.assertFalse(approval.verify_token("invalide",*args))
        self.assertFalse(approval.verify_token("1.é",*args))

    def test_ticket_and_idempotence(self):
        equipment,title,description = "EQ-002","Test ticket","Description test"
        self.assertEqual(server.create_ticket(equipment,title,description,"wrong")["status"], "approval_denied")
        token = approval.make_token("tech1",equipment,title,description)
        def create(_):
            return server.create_ticket(equipment,title,description,token)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(create,range(4)))
        self.assertEqual(sum(r["status"]=="created" for r in results),1)
        self.assertEqual(sum(r["status"]=="already_exists" for r in results),3)
        self.assertEqual(len(server.get_open_tickets(equipment)["tickets"]),1)

    def test_rate_limit(self):
        now = [0]
        limiter = RateLimiter(2, 60, lambda: now[0])
        self.assertTrue(limiter.allow("tech1"))
        self.assertTrue(limiter.allow("tech1"))
        self.assertFalse(limiter.allow("tech1"))
        self.assertTrue(limiter.allow("resp1"))
        now[0]=60
        self.assertTrue(limiter.allow("tech1"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
