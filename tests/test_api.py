from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def test_ask_returns_answer(monkeypatch):
    fake = {"answer": "Hamilton", "route": "data", "sql": "SELECT 1"}
    monkeypatch.setattr(main, "ask", lambda q, **kw: fake)
    response = client.post("/ask", json={"question": "Who won?"})
    assert response.status_code == 200
    assert response.json()["answer"] == "Hamilton"
