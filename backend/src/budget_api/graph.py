import json
from typing import Any, Literal

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel

from budget_api.tools import (
    _ist_today,
    add_expense,
    budget_and_savings_status,
    delete_expense,
    highest_spend_day,
    request_delete_expense,
    resolve_date_range,
    search_purchases,
    spend_by_date_range,
    total_by_category,
)

PRIMARY_MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"

EXPENSE_TOOLS = [resolve_date_range, add_expense, search_purchases, request_delete_expense]
REPORT_TOOLS = [
    resolve_date_range,
    search_purchases,
    spend_by_date_range,
    highest_spend_day,
    total_by_category,
    budget_and_savings_status,
]

checkpointer = InMemorySaver()


class RouteDecision(BaseModel):
    route: Literal["chat", "expense_action", "report"]


class AgentState(MessagesState):
    route: Literal["chat", "expense_action", "report"]
    pending_delete: dict[str, Any] | None


def _build_llm() -> Runnable[Any, Any]:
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
        "6. To delete an expense, call request_delete_expense with its ID (look it up first with search_purchases if needed).\n"
        "7. Use Rs. for currency amounts."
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


def _latest_turn_messages(messages: list[Any]) -> list[Any]:
    last_human = max(
        (i for i, msg in enumerate(messages) if isinstance(msg, HumanMessage)),
        default=0,
    )
    return messages[last_human:]


def _find_pending_delete(messages: list[Any]) -> dict[str, Any] | None:
    for msg in reversed(_latest_turn_messages(messages)):
        if not isinstance(msg, ToolMessage) or not isinstance(msg.content, str):
            continue
        try:
            payload = json.loads(msg.content)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and payload.get("status") == "pending_confirmation":
            row = payload.get("row")
            if isinstance(row, dict):
                return row
    return None


def route_message(state: AgentState) -> dict[str, Any]:
    llm = _build_llm().with_structured_output(RouteDecision)
    decision = llm.invoke([SystemMessage(content=_router_prompt()), *state["messages"]])
    return {"route": decision.route, "pending_delete": None}


def chat_node(state: AgentState) -> dict[str, list[AIMessage]]:
    llm = _build_llm()
    reply = llm.invoke([SystemMessage(content=_chat_prompt()), *state["messages"]])
    return {"messages": [reply]}


def expense_action_node(state: AgentState) -> dict[str, Any]:
    agent = create_agent(_build_llm(), tools=EXPENSE_TOOLS, system_prompt=_agent_prompt("expense actions"))
    result = agent.invoke({"messages": state["messages"]})
    new_messages = result["messages"]
    return {
        "messages": new_messages,
        "pending_delete": _find_pending_delete(new_messages),
    }


def confirm_delete_node(state: AgentState) -> dict[str, Any]:
    pending = state.get("pending_delete")
    if not pending:
        return {"pending_delete": None}

    prompt = (
        f"Confirm deleting expense #{pending['id']}: "
        f"{pending['item']} (Rs. {pending['amount']} on {pending['spent_on']})?"
    )
    approved = interrupt({"action": "delete_expense", "row": pending, "message": prompt})

    if not approved:
        return {
            "pending_delete": None,
            "messages": [
                AIMessage(
                    content=f"Deletion cancelled. Expense #{pending['id']} ({pending['item']}) was kept."
                )
            ],
        }

    result = delete_expense.invoke({"expense_id": pending["id"]})
    if result.get("status") == "deleted":
        row = result["row"]
        return {
            "pending_delete": None,
            "messages": [
                ToolMessage(content=json.dumps(result), tool_call_id=f"confirm-delete-{row['id']}"),
                AIMessage(
                    content=f"Deleted expense #{row['id']}: {row['item']} (Rs. {row['amount']} on {row['spent_on']})."
                ),
            ],
        }

    return {
        "pending_delete": None,
        "messages": [AIMessage(content=result.get("error", "Could not delete expense."))],
    }


def report_node(state: AgentState) -> dict[str, Any]:
    agent = create_agent(_build_llm(), tools=REPORT_TOOLS, system_prompt=_agent_prompt("spending and budget reports"))
    result = agent.invoke({"messages": state["messages"]})
    return {"messages": result["messages"]}


def _select_route(state: AgentState) -> Literal["chat", "expense_action", "report"]:
    return state["route"]


def _after_expense_action(state: AgentState) -> Literal["confirm_delete", "__end__"]:
    return "confirm_delete" if state.get("pending_delete") else "__end__"


def build_graph(saver: Any = checkpointer) -> CompiledStateGraph[Any, Any, Any, Any]:
    builder = StateGraph(AgentState)
    builder.add_node("router", route_message)
    builder.add_node("chat", chat_node)
    builder.add_node("expense_action", expense_action_node)
    builder.add_node("confirm_delete", confirm_delete_node)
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
    builder.add_conditional_edges(
        "expense_action",
        _after_expense_action,
        {
            "confirm_delete": "confirm_delete",
            "__end__": END,
        },
    )
    builder.add_edge("chat", END)
    builder.add_edge("confirm_delete", END)
    builder.add_edge("report", END)
    return builder.compile(checkpointer=saver)


def _extract_tool_metadata(
    messages: list[Any],
) -> tuple[dict[str, str] | None, list[dict[str, Any]], bool]:
    date_range: dict[str, str] | None = None
    rows: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    action_performed = False

    for msg in _latest_turn_messages(messages):
        if not isinstance(msg, ToolMessage) or not isinstance(msg.content, str):
            continue
        try:
            payload = json.loads(msg.content)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue

        if payload.get("status") in {"created", "deleted"}:
            action_performed = True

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

    return date_range, rows, action_performed


def _format_response(result: dict[str, Any]) -> dict[str, Any]:
    interrupts = result.get("__interrupt__")
    if interrupts:
        payload = interrupts[0].value
        row = payload.get("row")
        return {
            "answer": payload.get("message", "Please confirm this action."),
            "route": result.get("route", "expense_action"),
            "date_range": None,
            "rows_used": [row] if isinstance(row, dict) else [],
            "requires_confirmation": True,
            "pending_action": row if isinstance(row, dict) else None,
            "action_performed": False,
        }

    messages = result["messages"]
    answer = ""
    for msg in reversed(_latest_turn_messages(messages)):
        if isinstance(msg, AIMessage) and msg.text:
            answer = msg.text
            break

    date_range, rows_used, action_performed = _extract_tool_metadata(messages)
    return {
        "answer": answer,
        "route": result.get("route", "chat"),
        "date_range": date_range,
        "rows_used": rows_used,
        "requires_confirmation": False,
        "pending_action": None,
        "action_performed": action_performed,
    }


def run_chat(message: str, session_id: str, confirm: bool | None = None) -> dict[str, Any]:
    graph = build_graph()
    config = {"configurable": {"thread_id": session_id}}
    snapshot = graph.get_state(config)

    if snapshot.next:
        normalized = message.strip().lower()
        if confirm is not None:
            result = graph.invoke(Command(resume=confirm), config=config)
            return _format_response(result)
        if normalized in {"yes", "y", "confirm", "ok", "delete"}:
            result = graph.invoke(Command(resume=True), config=config)
            return _format_response(result)
        if normalized in {"no", "n", "cancel", "stop"}:
            result = graph.invoke(Command(resume=False), config=config)
            return _format_response(result)
        graph.invoke(Command(resume=False), config=config)

    result = graph.invoke(
        {"messages": [HumanMessage(content=message)], "pending_delete": None},
        config=config,
    )
    return _format_response(result)
