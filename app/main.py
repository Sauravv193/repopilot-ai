import logging
import difflib
import hashlib
import os
import stat
import tempfile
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
from app.java_test_runner import run_java_tests
from app.agent.graph import run_agent
from app.ai_service import (
    explain_code,
    answer_repository_question,
    review_code,
    review_code_structured,
    generate_unit_tests,
    generate_code_patch,
)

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
class GeneratePatchRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    filename: str = Field(min_length=1, max_length=300)
    instruction: str = Field(min_length=1, max_length=2000)


class ApplyPatchRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    filename: str = Field(min_length=1, max_length=300)
    replacement_code: str = Field(min_length=1, max_length=100000)
    original_sha256: str = Field(min_length=64, max_length=64)
    approved: bool = False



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
PATCH_SUPPORTED_EXTENSIONS = {
    ".py", ".java", ".js", ".jsx", ".ts", ".tsx"
}


def resolve_patch_target(repository_path: str, filename: str) -> tuple[Path, Path]:
    root = Path(repository_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    target = (root / filename).resolve()

    if not target.is_relative_to(root):
        raise ValueError("File must be inside the selected repository.")

    if not target.is_file():
        raise ValueError("File not found.")

    if target.suffix.lower() not in PATCH_SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported source file type.")

    if target.stat().st_size > 100_000:
        raise ValueError("File exceeds the 100 KB patch limit.")

    return root, target


@app.post("/ai/generate-patch")
def ai_generate_patch(request: GeneratePatchRequest):
    try:
        _, target = resolve_patch_target(
            request.path,
            request.filename,
        )

        original_bytes = target.read_bytes()
        original_code = original_bytes.decode("utf-8")

        replacement_code = generate_code_patch(
            code=original_code,
            filename=target.name,
            instruction=request.instruction,
        )

        diff = "".join(
            difflib.unified_diff(
                original_code.splitlines(keepends=True),
                replacement_code.splitlines(keepends=True),
                fromfile=f"original/{request.filename}",
                tofile=f"proposed/{request.filename}",
            )
        )

        return {
            "filename": request.filename,
            "replacement_code": replacement_code,
            "diff": diff,
            "original_sha256": hashlib.sha256(original_bytes).hexdigest(),
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail="Source file is not valid UTF-8 text.",
        ) from exc
    except OSError as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not read the requested source file.",
        ) from exc
    except Exception as exc:
        logger.exception("Patch generation failed")
        raise HTTPException(
            status_code=502,
            detail="AI patch generation failed. Check the model/API configuration.",
        ) from exc


@app.post("/ai/apply-patch")
def ai_apply_patch(request: ApplyPatchRequest):
    if request.approved is not True:
        raise HTTPException(
            status_code=400,
            detail="Explicit approval is required before applying a patch.",
        )

    if not all(c in "0123456789abcdefABCDEF" for c in request.original_sha256):
        raise HTTPException(
            status_code=400,
            detail="Invalid original file hash.",
        )

    temporary_path = None

    try:
        _, target = resolve_patch_target(
            request.path,
            request.filename,
        )

        original_bytes = target.read_bytes()
        current_hash = hashlib.sha256(original_bytes).hexdigest()

        if current_hash != request.original_sha256.lower():
            raise HTTPException(
                status_code=409,
                detail=(
                    "The source file has changed since this patch was generated. "
                    "Generate a new patch before applying it."
                ),
            )

        replacement_bytes = request.replacement_code.encode("utf-8")

        if len(replacement_bytes) > 100_000:
            raise HTTPException(
                status_code=400,
                detail="Replacement file exceeds the 100 KB limit.",
            )

        original_mode = stat.S_IMODE(target.stat().st_mode)

        # Write the proposed content to a temporary file in the same directory.
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=target.parent,
            prefix=".repopilot-patch-",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(replacement_bytes)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())

        os.chmod(temporary_path, original_mode)

        # Check once more immediately before replacing the original file.
        latest_bytes = target.read_bytes()
        latest_hash = hashlib.sha256(latest_bytes).hexdigest()

        if latest_hash != request.original_sha256.lower():
            raise HTTPException(
                status_code=409,
                detail=(
                    "The source file changed while the patch was being prepared. "
                    "No patch was applied."
                ),
            )

        os.replace(temporary_path, target)
        temporary_path = None

        return {
            "success": True,
            "filename": request.filename,
            "message": "Approved patch applied successfully.",
            "new_sha256": hashlib.sha256(replacement_bytes).hexdigest(),
        }

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        logger.exception("Patch application failed")
        raise HTTPException(
            status_code=500,
            detail="Could not safely apply the approved patch.",
        ) from exc
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove temporary patch file.")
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
class AgentRunRequest(BaseModel):
    operation: str = Field(min_length=1, max_length=30)
    path: str | None = Field(default=None, max_length=1000)
    question: str | None = Field(default=None, max_length=2000)
    filename: str | None = Field(default=None, max_length=300)
    code: str | None = Field(default=None, max_length=20_000)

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
        filename = request.filename.lower()

        if filename.endswith(".py"):
            return run_python_tests(
                filename=request.filename,
                code=request.code,
                generated_tests=request.generated_tests,
                repo_path=request.path,
            )

        if filename.endswith(".java"):
            return run_java_tests(
                filename=request.filename,
                code=request.code,
                generated_tests=request.generated_tests,
                repo_path=request.path,
            )

        raise ValueError(
            "Test execution currently supports Python (.py) and Java (.java) files only."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc   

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

@app.post("/agent/run")
def run_repository_agent(request: AgentRunRequest):
    operation = request.operation.strip().lower()

    if operation not in {"ask", "review", "generate_tests"}:
        raise HTTPException(
            status_code=400,
            detail="Operation must be ask, review, or generate_tests.",
        )

    if operation == "ask":
        if not request.path or not request.question:
            raise HTTPException(
                status_code=400,
                detail="Repository path and question are required for ask.",
            )

    else:
        if not request.filename or not request.code:
            raise HTTPException(
                status_code=400,
                detail="Filename and source code are required.",
            )

    try:
        return run_agent({
            "operation": operation,
            "path": request.path or "",
            "question": request.question or "",
            "filename": request.filename or "",
            "code": request.code or "",
        })

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception:
        logger.exception("LangGraph agent execution failed")
        raise HTTPException(
            status_code=502,
            detail="Agent execution failed. Check server logs and AI configuration.",
        )


    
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
