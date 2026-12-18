"""Settings and model construction for QuickBasket."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter


def get_model() -> BaseChatModel:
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
        model_name, api_key=api_key, rate_limiter=rate_limiter, max_retries=2
    )


def store_today() -> str:
    """Return the configured store date."""
    load_dotenv()
    return os.getenv("STORE_TODAY", "2026-12-21")


if __name__ == "__main__":
    model = get_model()
    reply = model.invoke("Reply with: QuickBasket model check OK.")
    print(reply.text)
