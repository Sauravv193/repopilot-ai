
from app.ai_service import (
    answer_repository_question,
    generate_unit_tests,
    review_code_structured,
)
from app.semantic_search import search_repository


def ask_repository_node(state: dict) -> dict:
    retrieval = search_repository(
        repo_path=state["path"],
        question=state["question"],
        limit=5,
    )

    results = retrieval.get("results", [])

    if not results:
        return {
            "result": {
                "operation": "ask",
                "question": state["question"],
                "chunks_retrieved": 0,
                "characters_sent_to_ai": 0,
                "sources": [],
                "answer": (
                    "No relevant indexed code chunks were found. "
                    "Store the repository embeddings and try again."
                ),
            }
        }

    context_parts = []
    sources = []

    for item in results:
        file_path = item["file_path"]
        start_line = item["start_line"]
        end_line = item["end_line"]
        content = item["content"]

        context_parts.append(
            f"FILE: {file_path}\n"
            f"LINES: {start_line}-{end_line}\n"
            f"CODE:\n"
            f"```text\n{content}\n```"
        )

        sources.append({
            "file_path": file_path,
            "start_line": start_line,
            "end_line": end_line,
            "score": item.get("score"),
        })

    context = "\n\n".join(context_parts)

    answer = answer_repository_question(
        state["question"],
        context,
    )

    return {
        "result": {
            "operation": "ask",
            "question": state["question"],
            "chunks_retrieved": len(results),
            "characters_sent_to_ai": len(context),
            "sources": sources,
            "answer": answer,
        }
    }


def review_code_node(state: dict) -> dict:
    review = review_code_structured(
        code=state["code"],
        filename=state["filename"],
    )

    return {
        "result": {
            "operation": "review",
            "filename": state["filename"],
            "review": review,
        }
    }


def generate_tests_node(state: dict) -> dict:
    tests = generate_unit_tests(
        code=state["code"],
        filename=state["filename"],
    )

    extension = state["filename"].lower()

    if extension.endswith(".py"):
        framework = "pytest"
    else:
        framework = "JUnit 5"

    return {
        "result": {
            "operation": "generate_tests",
            "filename": state["filename"],
            "framework": framework,
            "generated_tests": tests,
            "executed": False,
        }
    }
