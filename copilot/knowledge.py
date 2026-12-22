"""Feature 4 contract stubs for red-phase test collection."""

from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


def load_help_pages(folder: str = "data/help") -> list[Document]:
    ...


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    ...


def build_index(client: Any, embeddings: Embeddings, collection: str = "quickbasket-help",
                folder: str = "data/help") -> dict[str, int]:
    ...


class HelpSearch:
    def __init__(self, client: Any, embeddings: Embeddings,
                 collection: str = "quickbasket-help", min_score: float = 0.6) -> None:
        ...

    def search(self, query: str) -> dict[str, Any]:
        ...
