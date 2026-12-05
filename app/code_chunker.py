
import ast
from pathlib import Path


def chunk_source(
    source: str,
    file_path: str,
    max_chars: int = 4000,
    overlap_lines: int = 10,
    max_lines: int = 100,
) -> list[dict]:
    """Split source into bounded chunks, preferring Python code boundaries."""
    if max_chars < 1 or max_lines < 1:
        raise ValueError("max_chars and max_lines must be positive.")

    if overlap_lines < 0 or overlap_lines >= max_lines:
        raise ValueError(
            "overlap_lines must be between 0 and max_lines - 1."
        )

    if not source:
        return []

    lines = source.splitlines()
    if not lines:
        return []

    # For valid Python, prefer ending chunks after complete top-level
    # functions, async functions, or classes when they fit within limits.
    python_boundaries = set()
    valid_python = False

    if Path(file_path).suffix.lower() == ".py":
        try:
            tree = ast.parse(source)
            valid_python = True

            for node in tree.body:
                if isinstance(
                    node,
                    (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef),
                ):
                    if node.end_lineno is not None:
                        python_boundaries.add(node.end_lineno)

        except (SyntaxError, ValueError, TypeError):
            # Incomplete or invalid Python falls back to line-based chunking.
            pass

    chunks = []
    start = 0

    # Avoid deliberately overlapping Python chunks. This helps keep
    # complete functions/classes together when their size permits.
    effective_overlap = 0 if python_boundaries else overlap_lines

    while start < len(lines):
        end = start
        char_count = 0

        while end < len(lines) and end - start < max_lines:
            line_length = len(lines[end])

            if end == start and line_length > max_chars:
                break

            if end > start and char_count + line_length + 1 > max_chars:
                break

            char_count += line_length + (1 if end > start else 0)
            end += 1

        # Prefer the latest complete Python function/class boundary
        # within the current size limit.
        used_boundary = False

        if valid_python and end > start:
            eligible = [
                boundary
                for boundary in python_boundaries
                if start < boundary <= end
            ]

            if eligible:
                end = max(eligible)
                used_boundary = True

        if end == start:
            # Split an unusually long line into bounded fragments.
            line = lines[start]

            for offset in range(0, len(line), max_chars):
                chunks.append({
                    "chunk_index": len(chunks),
                    "file_path": file_path,
                    "start_line": start + 1,
                    "end_line": start + 1,
                    "content": line[offset:offset + max_chars],
                })

            start += 1
            continue

        content = "\n".join(lines[start:end])
        if end == len(lines) and source.endswith("\n"):
            content += "\n"

        chunks.append({
            "chunk_index": len(chunks),
            "file_path": file_path,
            "start_line": start + 1,
            "end_line": end,
            "content": content,
        })

        if end == len(lines):
            break

        start = max(start + 1, end - effective_overlap)
        if valid_python and used_boundary:
            while start < len(lines) and not lines[start].strip():
                start += 1

    return chunks
