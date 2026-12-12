from google.genai.errors import APIError

from budget_api import main as app_main
from budget_api.graph import build_graph
from budget_api.seed import main as seed
from budget_api.tools import (
    budget_and_savings_status,
    highest_spend_day,
    resolve_date_range,
    search_purchases,
    total_by_category,
)


def test_chat_returns_answer_and_metadata(client, monkeypatch):
    def fake_run_chat(message: str, session_id: str):
        return {
            "answer": "You bought the iPhone on 2026-11-14 for Rs. 79,900.00.",
            "route": "report",
            "date_range": {"start": "2026-11-01", "end": "2026-11-30"},
            "rows_used": [{"id": 1, "item": "iPhone", "amount": "79900.00"}],
        }

    monkeypatch.setattr(app_main, "run_chat", fake_run_chat)
    resp = client.post("/chat", json={"message": "Which day did I buy the iPhone?", "session_id": "s1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["route"] == "report"
    assert body["date_range"] == {"start": "2026-11-01", "end": "2026-11-30"}
    assert body["rows_used"][0]["item"] == "iPhone"


def test_chat_rejects_blank_message(client):
    resp = client.post("/chat", json={"message": "   ", "session_id": "s1"})
    assert resp.status_code == 422


def test_chat_rate_limit_returns_429(client, monkeypatch):
    def fake_run_chat(message: str, session_id: str):
        raise APIError(429, {"error": {"message": "rate limit"}})

    monkeypatch.setattr(app_main, "run_chat", fake_run_chat)
    resp = client.post("/chat", json={"message": "What is my savings?", "session_id": "s1"})
    assert resp.status_code == 429


def test_chat_timeout_returns_504(client, monkeypatch):
    def fake_run_chat(message: str, session_id: str):
        raise TimeoutError("model timed out")

    monkeypatch.setattr(app_main, "run_chat", fake_run_chat)
    resp = client.post("/chat", json={"message": "What is my savings?", "session_id": "s1"})
    assert resp.status_code == 504


def test_agent_tools_match_brief_sample_data(client):
    seed()

    iphone = search_purchases.invoke({"item_query": "iPhone"})
    assert iphone["found"] is True
    assert iphone["rows"][0]["spent_on"] == "2026-11-14"
    assert iphone["rows"][0]["amount"] == "79900.00"

    top_day = highest_spend_day.invoke({"month": "2026-11"})
    assert top_day["top_day"] == "2026-11-14"
    assert top_day["total"] == "81350.00"

    food = total_by_category.invoke({"category": "Food", "month": "2026-11"})
    assert food["total"] == "4650.00"

    status = budget_and_savings_status.invoke({"month": "2026-11"})
    assert status["savings"] == "44500.00"
    assert status["goal_met"] is True

    laptop = search_purchases.invoke({"item_query": "laptop"})
    assert laptop["found"] is False
    assert laptop["rows"] == []

    last_week = resolve_date_range.invoke({"period": "last_week"})
    assert "start_date" in last_week and "end_date" in last_week


def test_graph_builds_with_expected_nodes():
    graph = build_graph()
    assert {"router", "chat", "expense_action", "report"}.issubset(set(graph.nodes))
