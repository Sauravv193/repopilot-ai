
from typing import Any, Literal, TypedDict


AgentOperation = Literal["ask", "review", "generate_tests"]


class AgentState(TypedDict, total=False):
    operation: AgentOperation

    path: str
    question: str
    filename: str
    code: str

    result: dict[str, Any]
    error: str
