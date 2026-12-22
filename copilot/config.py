"""Settings and model construction for QuickBasket."""

import os
import sys

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pinecone import Pinecone


def get_model(*, timeout: int | None = None) -> BaseChatModel:
    """Create the configured Gemini chat model."""
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("Set GOOGLE_API_KEY in .env before running the model check.")

    model_name = os.getenv("MODEL", "").strip()
    if not model_name:
        raise SystemExit("Set MODEL in .env (google_genai:MODEL-NAME).")

    try:
        requests_per_minute = int(os.getenv("REQUESTS_PER_MINUTE", "6"))
        if requests_per_minute <= 0:
            raise ValueError
    except ValueError:
        raise SystemExit("REQUESTS_PER_MINUTE must be a positive integer.") from None

    rate_limiter = InMemoryRateLimiter(
        requests_per_second=requests_per_minute / 60,
        max_bucket_size=1,
    )
    return init_chat_model(
        model_name, api_key=api_key, rate_limiter=rate_limiter, max_retries=2,
        **({"timeout": timeout} if timeout is not None else {}),
    )


def store_today() -> str:
    """Return the configured store date."""
    load_dotenv()
    return os.getenv("STORE_TODAY", "2026-12-21")


def get_embeddings() -> GoogleGenerativeAIEmbeddings:
    """Build Gemini embeddings using the backend environment."""
    load_dotenv()
    if not os.getenv("GOOGLE_API_KEY", "").strip():
        raise SystemExit("Set GOOGLE_API_KEY in .env before using embeddings.")
    try:
        dimension = int(os.getenv("EMBEDDING_DIM", "768"))
        if dimension <= 0:
            raise ValueError
    except ValueError:
        raise SystemExit("EMBEDDING_DIM must be a positive integer.") from None
    return GoogleGenerativeAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
        output_dimensionality=dimension,
    )


def get_vector_client() -> Pinecone:
    """Build the Pinecone client without creating or changing an index."""
    load_dotenv()
    key = os.getenv("PINECONE_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set PINECONE_API_KEY in .env before using Pinecone.")
    return Pinecone(api_key=key)


def help_index_name() -> str:
    """Resolve the approved help index, including the old setup placeholder."""
    load_dotenv()
    name = os.getenv("PINECONE_INDEX_NAME", "").strip()
    return "quickbasket-help" if name in ("", "quick-basket") else name


def redact_keys(text: str) -> str:
    """Remove configured secrets without exposing the credentials to callers."""
    for name in ("GOOGLE_API_KEY", "PINECONE_API_KEY"):
        key = os.getenv(name, "").strip()
        if key:
            text = text.replace(key, "[REDACTED]")
    return text


def backend_settings() -> dict[str, str]:
    """Load backend options without creating external clients."""
    load_dotenv()
    return {key: os.getenv(key, default) for key, default in (
        ("DB_PATH", "db/quickbasket.db"), ("FRONTEND_ORIGIN", "http://localhost:3000"),
        ("MAX_MESSAGES_PER_10_MIN", "20"), ("MIN_SCORE", "0.6"),
        ("SESSION_TTL_SECONDS", ""),
    )}


def check_rag() -> None:
    """Check an embedding against the configured Pinecone index."""
    try:
        embeddings = get_embeddings()
        client = get_vector_client()
        dimension = len(embeddings.embed_query("QuickBasket setup check"))
        print(f"Embedding dimension: {dimension}")
        index = client.describe_index(help_index_name())
    except Exception:
        raise SystemExit("RAG check failed. Check credentials, model and index name.") from None
    if not index.status.ready:
        raise SystemExit("Pinecone index is not ready.")
    if index.dimension != dimension:
        raise SystemExit("Pinecone index dimension differs from the embedding dimension.")
    print("Pinecone OK")


if __name__ == "__main__" and sys.argv[1:] == ["rag"]:
    check_rag()
elif __name__ == "__main__":
    model = get_model()
    reply = model.invoke("Reply with: QuickBasket model check OK.")
    print(reply.text)
