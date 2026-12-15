import json

from fastapi.testclient import TestClient

from backend.tools import PENDING_ACTIONS, calculate, propose_action
from main import app


def test_calculator_allows_arithmetic_only():
    assert calculate("(2 + 3) * 4") == "20"
    assert calculate("__import__('os').system('whoami')").startswith("Tool error:")


def test_proposal_waits_until_approval(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    PENDING_ACTIONS.clear()
    message = propose_action("Call the insurer", "Friday")
    assert "pending user approval" in message
    assert not (tmp_path / "actions.json").exists()
    client = TestClient(app)
    action_id = next(iter(PENDING_ACTIONS))
    assert client.get("/actions/pending").json()[0]["id"] == action_id
    response = client.post(f"/actions/{action_id}/approve")
    assert response.json()["status"] == "approved"
    assert json.loads((tmp_path / "actions.json").read_text())[0]["task"] == "Call the insurer"


def test_agent_endpoint_uses_fake_llm(monkeypatch):
    from backend import api
    from backend.agent import AgentAnswer
    monkeypatch.setattr(api, "ask_agent", lambda question: AgentAnswer(answer="Grounded.", tools_used=["search_documents"]))
    result = TestClient(app).post("/agent", json={"question": "What applies?"})
    assert result.json()["tools_used"] == ["search_documents"]
