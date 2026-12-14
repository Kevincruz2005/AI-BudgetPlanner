import json

from google.genai.errors import APIError
from langchain_core.messages import AIMessage, ToolMessage

from budget_api import graph as graph_mod
from budget_api import main as app_main
from budget_api.graph import build_graph
from budget_api.seed import main as seed
from budget_api.tools import (
    budget_and_savings_status,
    highest_spend_day,
    request_delete_expense,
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
    assert {"router", "chat", "expense_action", "confirm_delete", "report"}.issubset(
        set(graph.nodes)
    )


def test_session_memory_keeps_earlier_context(client, monkeypatch):
    monkeypatch.setattr(
        graph_mod,
        "route_message",
        lambda state: {"route": "report", "pending_delete": None},
    )
    monkeypatch.setattr(
        graph_mod,
        "report_node",
        lambda state: {
            "messages": [AIMessage(content=f"Seen {len(state['messages'])} messages")]
        },
    )

    r1 = client.post("/chat", json={"message": "Food spend?", "session_id": "mem-1"})
    r2 = client.post("/chat", json={"message": "and last week?", "session_id": "mem-1"})
    r3 = client.post("/chat", json={"message": "Food spend?", "session_id": "mem-2"})

    assert r1.status_code == 200 and r1.json()["answer"] == "Seen 1 messages"
    assert r2.status_code == 200 and r2.json()["answer"] == "Seen 3 messages"
    assert r3.status_code == 200 and r3.json()["answer"] == "Seen 1 messages"


def test_delete_pauses_for_confirmation_and_executes_only_after_approval(client, monkeypatch):
    seed()
    cab_id = search_purchases.invoke({"item_query": "Cab"})["rows"][0]["id"]

    def fake_expense_action(state):
        pending = request_delete_expense.invoke({"expense_id": cab_id})
        return {
            "messages": [ToolMessage(content=json.dumps(pending), tool_call_id="call-1")],
            "pending_delete": pending["row"],
        }

    monkeypatch.setattr(
        graph_mod,
        "route_message",
        lambda state: {"route": "expense_action", "pending_delete": None},
    )
    monkeypatch.setattr(graph_mod, "expense_action_node", fake_expense_action)

    paused = client.post("/chat", json={"message": "Delete Cab", "session_id": "del-1"}).json()
    assert paused["requires_confirmation"] is True
    assert paused["action_performed"] is False
    assert client.get(f"/expenses/{cab_id}").status_code == 200

    cancelled = client.post(
        "/chat", json={"message": "cancel", "session_id": "del-1", "confirm": False}
    ).json()
    assert cancelled["action_performed"] is False
    assert "cancelled" in cancelled["answer"].lower()
    assert client.get(f"/expenses/{cab_id}").status_code == 200

    paused_again = client.post(
        "/chat", json={"message": "Delete Cab", "session_id": "del-2"}
    ).json()
    assert paused_again["requires_confirmation"] is True

    confirmed = client.post(
        "/chat", json={"message": "confirm", "session_id": "del-2", "confirm": True}
    ).json()
    assert confirmed["action_performed"] is True
    assert client.get(f"/expenses/{cab_id}").status_code == 404
