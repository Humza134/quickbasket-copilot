"""Build and search the customer help center."""

import re
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Read the supplied Markdown files in stable filename order."""
    pages = []
    for path in sorted(Path(folder).glob("*.md")):
        text = path.read_text(encoding="utf-8-sig")
        title = re.search(r"^#[ \t]+(.+)$", text, re.MULTILINE)
        if not title:
            raise ValueError(f"Missing help page title in {path.name}")
        pages.append(Document(page_content=text, metadata={
            "file": path.name, "title": title.group(1).strip(),
        }))
    return pages


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Keep overlap inside a single section and within the character budget."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    overlap = min(50, max_chars // 2)
    chunks = []
    for page in pages:
        sections = re.split(r"^##[ \t]+(.+)$", page.page_content, flags=re.MULTILINE)
        for section, (heading, body) in enumerate(zip(sections[1::2], sections[2::2])):
            heading = heading.strip()
            body = body.strip()
            metadata = {
                **page.metadata, "heading": heading,
                "source": f"{page.metadata['title']} › {heading}",
            }
            for start in range(0, len(body), max_chars - overlap):
                chunks.append(Document(
                    id=f"{metadata['file']}:{section}:{start}",
                    page_content=body[start:start + max_chars], metadata=metadata,
                ))
                if start + max_chars >= len(body):
                    break
    return chunks


def build_index(client: Any, embeddings: Embeddings, collection: str = "quickbasket-help",
                folder: str = "data/help") -> dict[str, int]:
    ...


class HelpSearch:
    def __init__(self, client: Any, embeddings: Embeddings,
                 collection: str = "quickbasket-help", min_score: float = 0.6) -> None:
        ...

    def search(self, query: str) -> dict[str, Any]:
        ...
