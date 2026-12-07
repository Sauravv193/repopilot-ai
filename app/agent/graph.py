
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    ask_repository_node,
    generate_tests_node,
    review_code_node,
)
from app.agent.state import AgentState


def route_operation(
    state: AgentState,
) -> Literal["ask", "review", "generate_tests"]:
    operation = state.get("operation")

    if operation not in {"ask", "review", "generate_tests"}:
        raise ValueError("Unsupported agent operation.")

    return operation


builder = StateGraph(AgentState)

builder.add_node("ask", ask_repository_node)
builder.add_node("review", review_code_node)
builder.add_node("generate_tests", generate_tests_node)

builder.add_conditional_edges(
    START,
    route_operation,
    {
        "ask": "ask",
        "review": "review",
        "generate_tests": "generate_tests",
    },
)

builder.add_edge("ask", END)
builder.add_edge("review", END)
builder.add_edge("generate_tests", END)

agent_graph = builder.compile()


def run_agent(state: AgentState) -> dict:
    result = agent_graph.invoke(state)
    return result["result"]
