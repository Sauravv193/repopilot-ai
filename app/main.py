import logging

logger = logging.getLogger(__name__)

from fastapi import FastAPI, HTTPException
from app.repo_reader import read_repository
from app.repo_reader import read_repository_contents
from pydantic import BaseModel,Field
from app.ai_service import explain_code, answer_repository_question,review_code,review_code_structured,generate_unit_tests
from pathlib import Path
from app.repo_indexer import build_repository_chunks
from app.repository_embeddings import embed_repository_chunks
from app.repository_storage import store_repository_embeddings
from app.semantic_search import search_repository
from app.test_runner import run_python_tests
app = FastAPI(
    title="RepoPilot AI",
    description="An AI assistant for understanding and reviewing code",
    version="0.1.0",
)

class RepositoryEmbeddingRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    max_chunks: int = Field(default=10, ge=1, le=10)

class RepositoryStorageRequest(BaseModel):
    path: str
    max_chunks: int = Field(default=5, ge=1, le=10)
    start_after: str | None = None
    resume_file_path: str | None = None
    start_chunk_index: int = Field(default=0, ge=0)

class SemanticSearchRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    question: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=5)

class RunTestsRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    filename: str = Field(min_length=1, max_length=300)
    code: str = Field(min_length=1, max_length=20_000)
    generated_tests: str = Field(min_length=1, max_length=20_000)



@app.get("/")
def root():
    return {"message": "RepoPilot AI is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}
@app.get("/repository/files")
def repository_files(path: str):
    try:
        files = read_repository(path)
        return {
            "file_count": len(files),
            "files": files,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@app.get("/repository/file")
def repository_file(path: str, filename: str):
    try:
        root = Path(path).resolve()

        if not root.is_dir():
            raise HTTPException(
                status_code=400,
                detail="Repository path is not a valid directory."
            )

        target = (root / filename).resolve()

        if not target.is_relative_to(root):
            raise HTTPException(
                status_code=400,
                detail="File must be inside the selected repository."
            )

        if not target.is_file():
            raise HTTPException(
                status_code=404,
                detail="File not found."
            )

        if target.suffix.lower() not in {
            ".py", ".java", ".js", ".jsx", ".ts", ".tsx"
        }:
            raise HTTPException(
                status_code=400,
                detail="Unsupported source file type."
            )

        if target.stat().st_size > 100_000:
            raise HTTPException(
                status_code=400,
                detail="File exceeds the 100 KB viewing limit."
            )

        content = target.read_text(encoding="utf-8")

        return {
            "filename": target.relative_to(root).as_posix(),
            "size_bytes": target.stat().st_size,
            "content": content,
        }

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="File is not valid UTF-8 text."
        )
    except OSError:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested file."
        )

@app.get("/repository/contents")
def repository_contents(path: str):
    try:
        return read_repository_contents(path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))



class ExplainRequest(BaseModel):
    code: str
    question: str = "Explain what this code does."


@app.post("/ai/explain")
def ai_explain(request: ExplainRequest):
    try:
        explanation = explain_code(request.code, request.question)
        return {"explanation": explanation}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

class RepositoryQuestionRequest(BaseModel):
    path: str
    question: str



@app.post("/repository/ask")
def ask_repository(request: RepositoryQuestionRequest):
    try:
        # Retrieve code chunks relevant to the user's question.
        retrieval = search_repository(
            repo_path=request.path,
            question=request.question,
            limit=5,
        )

        results = retrieval["results"]

        # Avoid generating an answer without relevant indexed code.
        if not results:
            return {
                "question": request.question,
                "chunks_retrieved": 0,
                "sources": [],
                "answer": (
                    "No relevant indexed code chunks were found. "
                    "Store the repository embeddings and try again."
                ),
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
            request.question,
            context,
        )

        return {
            "question": request.question,
            "chunks_retrieved": len(results),
            "characters_sent_to_ai": len(context),
            "sources": sources,
            "answer": answer,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception:
        logger.exception("Repository Q&A failed")
        raise HTTPException(
            status_code=502,
            detail="Repository Q&A failed. Check the server logs.",
        )

class CodeReviewRequest(BaseModel):
    code: str
    filename: str = "unknown"
class GenerateTestsRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=1, max_length=20_000)


@app.post("/ai/review")
def ai_review(request: CodeReviewRequest):
    try:
        review = review_code(request.code, request.filename)
        return {
            "filename": request.filename,
            "review": review,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
@app.post("/ai/generate-tests")
def ai_generate_tests(request: GenerateTestsRequest):
    try:
        tests = generate_unit_tests(
            code=request.code,
            filename=request.filename,
        )
        return {
            "filename": request.filename,
            "framework": (
                "pytest"
                if request.filename.lower().endswith(".py")
                else "JUnit 5"
            ),
            "generated_tests": tests,
            "executed": False,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Test generation failed. Check the server logs and AI configuration.",
        ) from exc

@app.post("/ai/run-tests")
def run_generated_tests(request: RunTestsRequest):
    try:
        return run_python_tests(
            filename=request.filename,
            code=request.code,
            generated_tests=request.generated_tests,
            repo_path=request.path,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

@app.post("/repository/review-file")
def review_repository_file(path: str, filename: str):
    try:
        root = Path(path).resolve()

        if not root.is_dir():
            raise HTTPException(
                status_code=400,
                detail="Repository path is not a valid directory."
            )

        target = (root / filename).resolve()

        # Prevent reviewing files outside the selected repository.
        if not target.is_relative_to(root):
            raise HTTPException(
                status_code=400,
                detail="File must be inside the selected repository."
            )

        if not target.is_file():
            raise HTTPException(
                status_code=404,
                detail="File not found."
            )

        if target.suffix not in {
            ".py", ".java", ".js", ".jsx", ".ts", ".tsx"
        }:
            raise HTTPException(
                status_code=400,
                detail="Unsupported source file type."
            )

        if target.stat().st_size > 20_000:
            raise HTTPException(
                status_code=400,
                detail="File exceeds the 20 KB review limit."
            )

        code = target.read_text(encoding="utf-8")
        review = review_code(code, target.name)

        return {
            "filename": target.relative_to(root).as_posix(),
            "review": review
        }

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="File is not valid UTF-8 text."
        )
    except OSError:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested file."
        )

class RepositoryReviewRequest(BaseModel):
    path: str
    max_files: int = 3


@app.post("/repository/review")
def review_repository(request: RepositoryReviewRequest):
    if not 1 <= request.max_files <= 3:
        raise HTTPException(
            status_code=400,
            detail="max_files must be between 1 and 3 for this initial test."
        )

    try:
        repository = read_repository_contents(request.path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    results = []
    skipped_files = []

    for file in repository["files"][:request.max_files]:
        filename = file["path"]
        code = file["content"]

        # Keep each AI request small and predictable.
        if len(code) > 20_000:
            skipped_files.append({
                "filename": filename,
                "reason": "File exceeds the 20,000-character review limit."
            })
            continue

        try:
            review = review_code(code, filename)
            results.append({
                "filename": filename,
                "review": review
            })
        except ValueError as exc:
            skipped_files.append({
                "filename": filename,
                "reason": str(exc)
            })

    return {
        "repository_path": request.path,
        "files_discovered_by_reader": repository["file_count"],
        "files_reviewed": len(results),
        "files_skipped": skipped_files,
        "reviews": results
    }

@app.post("/ai/review-structured")
def ai_review_structured(request: CodeReviewRequest):
    try:
        review = review_code_structured(
            request.code,
            request.filename
        )
        return {
            "filename": request.filename,
            "review": review
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
class RepositoryChunksRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    max_chunks: int = Field(default=100, ge=1, le=200)
@app.post("/repository/chunks")
def repository_chunks(request: RepositoryChunksRequest):
    try:
        return build_repository_chunks(
            repo_path=request.path,
            max_chunks=request.max_chunks,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested repository.",
        ) from exc
    
@app.post("/repository/embed")
def repository_embed(request: RepositoryEmbeddingRequest):
    try:
        return embed_repository_chunks(
            repo_path=request.path,
            max_chunks=request.max_chunks,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested repository.",
        ) from exc



@app.post("/repository/store-embeddings")
def repository_store_embeddings(request: RepositoryStorageRequest):
    try:
        return store_repository_embeddings(
            repo_path=request.path,
            max_chunks=request.max_chunks,
            start_after=request.start_after,
            resume_file_path=request.resume_file_path,
            start_chunk_index=request.start_chunk_index,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested repository.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(
                "Embedding storage failed. Check the server logs "
                "and cloud configuration."
            ),
        ) from exc

@app.post("/repository/search")
def repository_search(request: SemanticSearchRequest):
    try:
        return search_repository(
            repo_path=request.path,
            question=request.question,
            limit=request.limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Repository semantic search failed")
        raise HTTPException(
            status_code=502,
            detail="Repository semantic search failed. Check server logs."
        )
