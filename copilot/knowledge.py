"""Build and search the customer help center."""

import os
import re
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_pinecone import PineconeVectorStore
from pinecone import ServerlessSpec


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
    """Replace the designated help index and report completed writes."""
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    if not chunks:
        raise ValueError("No help sections found. The index was left unchanged.")
    if isinstance(client, InMemoryVectorStore):
        client.embedding = embeddings
        client.delete(ids=list(client.store))
        client.add_documents(chunks)
    else:
        # Validate the embedding provider before removing a working index.
        dimension = len(embeddings.embed_query("QuickBasket help index"))
        spec = ServerlessSpec(
            cloud=os.getenv("PINECONE_CLOUD", "aws"),
            region=os.getenv("PINECONE_REGION", "us-east-1"),
        )
        if client.has_index(collection):
            client.delete_index(collection, timeout=120)
        created = client.create_index(
            name=collection, dimension=dimension, metric="cosine", spec=spec, timeout=120,
        )
        index = client.Index(host=created.host)
        try:
            store = PineconeVectorStore(index=index, embedding=embeddings)
            store.add_documents(chunks, async_req=False)
        finally:
            index.close()
    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    def __init__(self, client: Any, embeddings: Embeddings,
                 collection: str = "quickbasket-help", min_score: float = 0.6) -> None:
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.min_score = min_score

    def search(self, query: str) -> dict[str, Any]:
        """Return ranked evidence, distinguishing no match from an outage."""
        try:
            matches = self._matches(query)
            best = sorted(matches, key=lambda pair: pair[1], reverse=True)[:3]
            if not best or best[0][1] < self.min_score:
                return {"found": False, "results": [], "error": None}
            results = [
                {"text": doc.page_content, "source": doc.metadata["source"],
                 "file": doc.metadata["file"], "score": float(score)}
                for doc, score in best
            ]
            return {"found": True, "results": results, "error": None}
        except Exception:
            # Provider messages can include credentials or customer queries.
            return {"found": False, "results": [],
                    "error": "The help center is temporarily unavailable. Please try again."}

    def _matches(self, query: str) -> list[tuple[Document, float]]:
        if isinstance(self.client, InMemoryVectorStore):
            vector = self.embeddings.embed_query(query)
            return self.client.similarity_search_with_score_by_vector(vector, k=3)
        index = self.client.Index(self.collection)
        try:
            store = PineconeVectorStore(index=index, embedding=self.embeddings)
            return store.similarity_search_with_score(query, k=3)
        finally:
            index.close()
