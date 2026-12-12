import json
from typing import Any, Literal

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from budget_api.tools import (
    _ist_today,
    add_expense,
    budget_and_savings_status,
    delete_expense,
    highest_spend_day,
    resolve_date_range,
    search_purchases,
    spend_by_date_range,
    total_by_category,
)

PRIMARY_MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"

EXPENSE_TOOLS = [resolve_date_range, add_expense, search_purchases, delete_expense]
REPORT_TOOLS = [
    resolve_date_range,
    search_purchases,
    spend_by_date_range,
    highest_spend_day,
    total_by_category,
    budget_and_savings_status,
]


class RouteDecision(BaseModel):
    route: Literal["chat", "expense_action", "report"]


class AgentState(MessagesState):
    route: Literal["chat", "expense_action", "report"]


def _build_llm():
    primary = ChatGoogleGenerativeAI(model=PRIMARY_MODEL, timeout=30, max_retries=1)
    fallback = ChatGoogleGenerativeAI(model=FALLBACK_MODEL, timeout=30, max_retries=1)
    return primary.with_fallbacks([fallback])


def _router_prompt() -> str:
    return (
        "Classify the user's latest message into exactly one route:\n"
        "- 'expense_action': adding, recording, logging, or deleting an expense.\n"
        "- 'report': asking about saved expenses, purchases, totals, dates, top spending day, "
        "category spending, budgets, or savings (including follow-ups like 'and last week?').\n"
        "- 'chat': greetings, unclear requests that need clarification, or questions unrelated "
        "to personal budgets and expenses."
    )


def _agent_prompt(role: str) -> str:
    today = _ist_today().isoformat()
    return (
        f"You are the AI Budget Planner assistant ({role}).\n"
        f"Today's date in Asia/Kolkata is {today}.\n"
        "Rules you must always follow:\n"
        "1. Answer ONLY from saved database data returned by your tools. Never invent numbers or do math yourself.\n"
        "2. For relative dates ('today', 'yesterday', 'this week', 'last week', 'this month', 'last month'), "
        "call resolve_date_range first.\n"
        "3. State the date range used (when applicable) and list the matching rows.\n"
        "4. If a search finds several purchases, list all of them. If none match, say 'Not found'.\n"
        "5. If the request is unclear (for example missing an amount or category when adding), ask a clear follow-up question.\n"
        "6. Use Rs. for currency amounts."
    )


def _chat_prompt() -> str:
    return (
        "You are the AI Budget Planner assistant.\n"
        "If the user greets you, briefly explain you can help record expenses and answer questions about "
        "their spending, budgets, and savings.\n"
        "If the user's budget question is unclear, ask a short clarifying question.\n"
        "If the question is unrelated to their budget, income, savings, or expenses, politely decline and "
        "explain you only help with budget and expense planning."
    )


def route_message(state: AgentState) -> dict[str, str]:
    llm = _build_llm().with_structured_output(RouteDecision)
    decision = llm.invoke([SystemMessage(content=_router_prompt()), *state["messages"]])
    return {"route": decision.route}


def chat_node(state: AgentState) -> dict[str, list[AIMessage]]:
    llm = _build_llm()
    reply = llm.invoke([SystemMessage(content=_chat_prompt()), *state["messages"]])
    return {"messages": [reply]}


def expense_action_node(state: AgentState) -> dict[str, Any]:
    agent = create_agent(_build_llm(), tools=EXPENSE_TOOLS, system_prompt=_agent_prompt("expense actions"))
    result = agent.invoke({"messages": state["messages"]})
    return {"messages": result["messages"]}


def report_node(state: AgentState) -> dict[str, Any]:
    agent = create_agent(_build_llm(), tools=REPORT_TOOLS, system_prompt=_agent_prompt("spending and budget reports"))
    result = agent.invoke({"messages": state["messages"]})
    return {"messages": result["messages"]}


def _select_route(state: AgentState) -> Literal["chat", "expense_action", "report"]:
    return state["route"]


def build_graph() -> CompiledStateGraph[Any, Any, Any, Any]:
    builder = StateGraph(AgentState)
    builder.add_node("router", route_message)
    builder.add_node("chat", chat_node)
    builder.add_node("expense_action", expense_action_node)
    builder.add_node("report", report_node)

    builder.add_edge(START, "router")
    builder.add_conditional_edges(
        "router",
        _select_route,
        {
            "chat": "chat",
            "expense_action": "expense_action",
            "report": "report",
        },
    )
    builder.add_edge("chat", END)
    builder.add_edge("expense_action", END)
    builder.add_edge("report", END)
    return builder.compile()


def _extract_tool_metadata(messages: list[Any]) -> tuple[dict[str, str] | None, list[dict[str, Any]]]:
    date_range: dict[str, str] | None = None
    rows: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    for msg in messages:
        if not isinstance(msg, ToolMessage) or not isinstance(msg.content, str):
            continue
        try:
            payload = json.loads(msg.content)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue

        if isinstance(payload.get("date_range"), dict):
            date_range = payload["date_range"]
        elif "start_date" in payload and "end_date" in payload:
            date_range = {"start": payload["start_date"], "end": payload["end_date"]}

        if isinstance(payload.get("rows"), list):
            for row in payload["rows"]:
                if isinstance(row, dict):
                    row_id = row.get("id")
                    if row_id is None or row_id not in seen_ids:
                        if isinstance(row_id, int):
                            seen_ids.add(row_id)
                        rows.append(row)
        elif isinstance(payload.get("row"), dict):
            row = payload["row"]
            row_id = row.get("id")
            if row_id is None or row_id not in seen_ids:
                if isinstance(row_id, int):
                    seen_ids.add(row_id)
                rows.append(row)

    return date_range, rows


def run_chat(message: str, session_id: str) -> dict[str, Any]:
    graph = build_graph()
    result = graph.invoke(
        {"messages": [HumanMessage(content=message)]},
        config={"configurable": {"thread_id": session_id}},
    )
    messages = result["messages"]
    answer = ""
    for msg in reversed(messages):
        if isinstance(msg, AIMessage) and msg.text:
            answer = msg.text
            break

    date_range, rows_used = _extract_tool_metadata(messages)
    return {
        "answer": answer,
        "route": result.get("route", "chat"),
        "date_range": date_range,
        "rows_used": rows_used,
    }
