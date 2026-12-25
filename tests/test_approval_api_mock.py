"""Tests du contrat API avec un graphe simulé (sans modèles ni appels externes).
Exécuter ce fichier dans un processus Python distinct.
"""
import asyncio
import importlib
import os
import sys
import tempfile
import time
import types
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch
from pydantic import BaseModel
from fastapi.testclient import TestClient

class MockGraph:
    def __init__(self):self.states={}; self.resumes=0
    async def aget_state(self,config):
        return self.states.get(config["configurable"]["thread_id"],SimpleNamespace(values={},tasks=()))
    async def ainvoke(self,body,config):
        thread=config["configurable"]["thread_id"]
        if isinstance(body,dict):
            if body["operation"]=="draft_ticket":
                self.states[thread]=SimpleNamespace(values=body,tasks=[SimpleNamespace(interrupts=[1])])
                return {"__interrupt__":[SimpleNamespace(value={"type":"approval_required",**body})]}
            return {"status":"history_retrieved","result":{"history":[]}}
        await asyncio.sleep(.01)
        self.resumes+=1
        state=self.states[thread]
        state.tasks=[]
        return {"status":"rejected","result":{"message":"Création refusée"}}

def setup_api(tmp):
    os.environ.update({"API_KEY_TECHNICIEN":"key-test-a","API_KEY_RESPONSABLE":"key-test-b",
                       "APPROVAL_SECRET":"test-only-secret","MAINTIDOC_LOG_DIR":tmp})
    fake=MockGraph()
    g=types.ModuleType("agent.graph");g.graph=fake
    lg=types.ModuleType("langgraph.types");lg.Command=lambda resume:SimpleNamespace(resume=resume)
    rag=types.ModuleType("rag.chain")
    rag.answer=lambda *a,**k:{"answer":"","citations":[]}
    rag.detect_prompt_injection=lambda q:False
    rag.SECURITY_REFUSAL="blocked"
    multi=types.ModuleType("rag.multimodal")
    class AnalyzeResponse(BaseModel):
        status:str
        answer:str
    multi.AnalyzeResponse=AnalyzeResponse;multi.analyze=lambda *a:None
    sys.modules.update({"agent.graph":g,"langgraph.types":lg,"rag.chain":rag,"rag.multimodal":multi})
    api=importlib.import_module("api.main")
    return api,fake

class ApiMockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.api,cls.graph=setup_api(cls.tmp.name)
        cls.client=TestClient(cls.api.app)
    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        from security.audit import logger
        for handler in list(logger.handlers):
            handler.close()
            logger.removeHandler(handler)
        cls.tmp.cleanup()
    def post(self,path,data,key="key-test-a"):
        return self.client.post(path,json=data,headers={"x-api-key":key})
    def draft(self):
        r=self.post("/agent/draft",{"equipment_id":"EQ-001","title":"Test","description":"Test refus"})
        self.assertEqual(r.status_code,200,r.text)
        return {"thread_id":r.json()["thread_id"],"approved":False}
    def test_owner_replay(self):
        payload=self.draft()
        self.assertEqual(self.post("/agent/approve",payload,"key-test-b").status_code,403)
        self.assertEqual(self.post("/agent/approve",payload).status_code,200)
        self.assertEqual(self.post("/agent/approve",payload).status_code,409)
    def test_forbidden_draft(self):
        self.assertEqual(self.post("/agent/draft",{"equipment_id":"EQ-003","title":"Test","description":"Test refus"}).status_code,403)
    def test_expired(self):
        payload=self.draft()
        self.graph.states[payload["thread_id"]].values["draft_created_at"]=time.time()-601
        self.assertEqual(self.post("/agent/approve",payload).status_code,410)
    def test_invalid_id(self):
        self.assertEqual(self.post("/agent/approve",{"thread_id":"bad","approved":False}).status_code,422)
if __name__=="__main__":unittest.main(verbosity=2)
