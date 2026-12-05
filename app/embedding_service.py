
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768
MAX_TEXT_CHARS = 12_000
MAX_BATCH_SIZE = 8


def embed_texts(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
    batch_size: int = 5,
) -> list[list[float]]:
    """Generate hosted embeddings for text using the Gemini API."""
    if task_type not in {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}:
        raise ValueError("Unsupported embedding task type.")

    if not 1 <= batch_size <= MAX_BATCH_SIZE:
        raise ValueError("batch_size must be between 1 and 8.")

    if not texts:
        return []

    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Embedding inputs must be non-empty strings.")
        if len(text) > MAX_TEXT_CHARS:
            raise ValueError("An embedding input exceeds the character limit.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing from .env")

    client = genai.Client(api_key=api_key)
    all_vectors = []

    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]

        response = client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(
                task_type=task_type,
                output_dimensionality=EMBEDDING_DIMENSIONS,
            ),
        )

        embeddings = response.embeddings
        if embeddings is None or len(embeddings) != len(batch):
            raise ValueError("The embedding API returned an unexpected result.")

        for embedding in embeddings:
            values = embedding.values if embedding else None
            if values is None or len(values) != EMBEDDING_DIMENSIONS:
                raise ValueError("The embedding API returned an invalid vector.")

            all_vectors.append([float(value) for value in values])

    return all_vectors
