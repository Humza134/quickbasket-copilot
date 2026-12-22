"""Offline acceptance tests for the customer help index."""

import re
from inspect import signature
from pathlib import Path
from shutil import copyfile
from unittest.mock import Mock, patch

import pytest
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore

from copilot import cli, config, knowledge as kb
from tests.fakes import fake_embeddings, fake_pinecone

HELP = Path(__file__).resolve().parents[1] / "data" / "help"
REFUND = "07-refund-policy.md"
DELIVERY = "03-delivery-times-and-fees.md"
INDEX = "quickbasket-help"
MISS = {"found": False, "results": [], "error": None}


def section(file: str, heading: str) -> Document:
    """Read expected text directly from the supplied article."""
    article = (HELP / file).read_text(encoding="utf-8")
    title = article.splitlines()[0].removeprefix("# ")
    body = article.split(f"## {heading}\n")[1].split("\n## ")[0].strip()
    return Document(page_content=body, metadata={
        "file": file, "title": title, "heading": heading, "source": f"{title} › {heading}"
    })


@pytest.fixture
def store() -> InMemoryVectorStore:
    client = fake_pinecone()
    client.embedding = fake_embeddings().model_copy(update={"size": 768})
    return client


def test_K1a_loads_help_only() -> None:
    pages = kb.load_help_pages()
    assert pages is not None
    assert len(pages) == 20
    assert sorted(p.metadata["file"] for p in pages) == sorted(p.name for p in HELP.glob("*.md"))
    refund, = [p for p in pages if p.metadata["file"] == REFUND]
    assert refund.metadata["title"] == "Refund policy"
    assert "3 to 5 working days" in refund.page_content


def test_K2a_preserves_sections() -> None:
    page = Document(page_content=(HELP / DELIVERY).read_text(encoding="utf-8"),
                    metadata={"file": DELIVERY, "title": "Delivery times and fees"})
    chunks = kb.split_pages([page])
    assert chunks is not None
    assert len(chunks) == 3
    for chunk, heading in zip(chunks, ["Delivery hours", "Delivery fee", "Same day and next day"]):
        expected = section(DELIVERY, heading)
        assert chunk.metadata.items() >= expected.metadata.items()
        assert chunk.page_content.strip() == expected.page_content


def test_K2b_bounds_overlap() -> None:
    paid = section(REFUND, "How refunds are paid")
    text = paid.page_content + " " + "".join(f"{i:04d}" for i in range(200))
    for size in (800, 801):
        body = text[:size]
        page = Document(page_content=f"# Refund policy\n\n## How refunds are paid\n{body}",
                        metadata={"file": REFUND, "title": "Refund policy"})
        chunks = kb.split_pages([page])
        assert chunks is not None
        assert len(chunks) == 1 if size == 800 else len(chunks) > 1
        for chunk in chunks:
            assert chunk.metadata.items() >= paid.metadata.items()
            assert 0 < len(chunk.page_content) <= 800
        rebuilt = chunks[0].page_content
        for chunk in chunks[1:]:
            part = chunk.page_content
            overlaps = [n for n in range(1, len(part)) if rebuilt.endswith(part[:n])]
            assert overlaps
            rebuilt += part[max(overlaps):]
        assert rebuilt == body


def test_K3a_shares_embeddings(store: InMemoryVectorStore, tmp_path: Path,
                              monkeypatch: pytest.MonkeyPatch) -> None:
    copyfile(HELP / REFUND, tmp_path / REFUND)
    monkeypatch.setenv("GOOGLE_API_KEY", "offline")
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    monkeypatch.delenv("EMBEDDING_DIM", raising=False)
    spy = Mock(wraps=store.embedding)
    store.embedding = spy
    with patch.object(config, "load_dotenv"), patch.object(
        config, "GoogleGenerativeAIEmbeddings", return_value=spy
    ) as factory:
        embeddings = config.get_embeddings()
    factory.assert_called_once_with(model="gemini-embedding-001", output_dimensionality=768)
    kb.build_index(store, embeddings, folder=str(tmp_path))
    question = "Is the delivery fee refunded?"
    kb.HelpSearch(store, embeddings).search(question)
    passages = [text for call in spy.embed_documents.call_args_list for text in call.args[0]]
    assert len(passages) == 4
    for heading in ("Who can get a refund", "Reasons we accept", "How refunds are approved",
                    "How refunds are paid"):
        assert section(REFUND, heading).page_content in passages
    spy.embed_query.assert_any_call(question)
    assert len(embeddings.embed_query(question)) == 768
    assert [len(row["vector"]) for row in store.store.values()] == [768] * 4


def test_K4a_stores_delivery_records(store: InMemoryVectorStore, tmp_path: Path) -> None:
    copyfile(HELP / DELIVERY, tmp_path / DELIVERY)
    for entry in (kb.build_index, kb.HelpSearch):
        assert signature(entry).parameters["collection"].default == INDEX
    kb.build_index(store, store.embedding, folder=str(tmp_path))
    rows = list(store.store.values())
    assert len(rows) == 3
    expected = section(DELIVERY, "Delivery fee")
    fee, = [row for row in rows if row["text"] == expected.page_content]
    assert fee["metadata"].items() >= expected.metadata.items()
    assert len(fee["vector"]) == 768
    assert fee["vector"] == store.embedding.embed_documents([expected.page_content])[0]


@pytest.mark.parametrize("exists", [False, True])
def test_K4_K5_pinecone_lifecycle(exists: bool, tmp_path: Path) -> None:
    """Exercise the real LangChain adapter against a local SDK double."""
    copyfile(HELP / DELIVERY, tmp_path / DELIVERY)
    client = Mock()
    client.has_index.return_value = exists
    client.create_index.return_value.host = "offline.invalid"
    index = client.Index.return_value
    index.config.host = "offline.invalid"
    index.config.api_key = "offline"
    embeddings = fake_embeddings().model_copy(update={"size": 768})
    assert kb.build_index(client, embeddings, folder=str(tmp_path)) == {"pages": 1, "chunks": 3}
    client.has_index.assert_called_once_with(INDEX)
    if exists:
        assert client.delete_index.call_args.args[0] == INDEX
    else:
        client.delete_index.assert_not_called()
    settings = client.create_index.call_args.kwargs
    assert settings["name"] == INDEX and settings["dimension"] == 768
    assert settings["metric"] == "cosine"
    vectors = index.upsert.call_args.kwargs["vectors"]
    assert len(vectors) == 3
    key, vector, metadata = vectors[1]
    assert len(vector) == 768
    assert metadata["source"] == "Delivery times and fees › Delivery fee"
    index.query.return_value = {"matches": [{"id": key, "score": 0.9, "metadata": metadata}]}
    result = kb.HelpSearch(client, embeddings).search("What is the fee?")
    assert result["found"] and "Rs 150" in result["results"][0]["text"]
    assert index.query.call_args.kwargs["top_k"] == 3


def test_K5a_rebuilds_twice(store: InMemoryVectorStore, monkeypatch: pytest.MonkeyPatch,
                            capsys: pytest.CaptureFixture[str]) -> None:
    store.add_texts(["obsolete"], ids=["stale"])
    monkeypatch.setenv("PINECONE_INDEX_NAME", INDEX)
    monkeypatch.setattr(config, "load_dotenv", Mock())
    for module in (config, cli):
        monkeypatch.setattr(module, "get_embeddings", lambda: store.embedding, raising=False)
        monkeypatch.setattr(module, "get_vector_client", lambda: store, raising=False)
    for _ in range(2):
        assert kb.build_index(store, store.embedding) == {"pages": 20, "chunks": 53}
        assert len(store.store) == 53
        assert "stale" not in store.store
        refunds = [r["metadata"]["heading"] for r in store.store.values()
                   if r["metadata"]["file"] == REFUND]
        assert len(refunds) == len(set(refunds)) == 4
    capsys.readouterr()
    for _ in range(2):
        cli.main(["rebuild-index"])
        output = capsys.readouterr().out.lower()
        for label, count in (("pages", 20), ("chunks", 53)):
            assert re.search(rf"\b({label}\D*{count}|{count}\s+{label})\b", output)
        assert len(store.store) == 53


def test_K6a_ranks_refund_results(store: InMemoryVectorStore) -> None:
    matches = [(section(REFUND, heading), score) for heading, score in [
        ("Reasons we accept", 0.72), ("How refunds are paid", 0.95),
        ("Who can get a refund", 0.65), ("How refunds are approved", 0.83),
    ]]
    with patch.object(store, "similarity_search_with_score_by_vector", return_value=matches):
        result = kb.HelpSearch(store, store.embedding).search("When will my refund arrive?")
    expected = [{"text": doc.page_content, "source": doc.metadata["source"],
                 "file": REFUND, "score": score}
                for doc, score in sorted(matches, key=lambda pair: -pair[1])[:3]]
    assert result == {"found": True, "results": expected, "error": None}


def test_K7a_rejects_weak_match(store: InMemoryVectorStore) -> None:
    search = kb.HelpSearch(store, store.embedding)
    question = "Can I get a discount on the Rs 150 fee?"
    with patch.object(store, "similarity_search_with_score_by_vector",
                      return_value=[(section(DELIVERY, "Delivery fee"), 0.599)]):
        assert search.search(question) == MISS
    assert search.search(question) == MISS


def test_K7b_accepts_cutoff(store: InMemoryVectorStore) -> None:
    question = "Is delivery free for Rs 5,000 of items?"
    fee = section(DELIVERY, "Delivery fee")
    matches = [(fee, 0.600), (section(DELIVERY, "Delivery hours"), 0.4)]
    with patch.object(store, "similarity_search_with_score_by_vector", return_value=matches):
        result = kb.HelpSearch(store, store.embedding).search(question)
        assert result is not None
        assert result["found"] is True and result["error"] is None
        assert [row["score"] for row in result["results"]] == [0.6, 0.4]
        assert result["results"][0]["source"] == fee.metadata["source"]
        assert kb.HelpSearch(store, store.embedding, min_score=0.61).search(question) == MISS


def test_K8a_recovers_after_timeout(store: InMemoryVectorStore) -> None:
    question = "Does a Rs 1,000 refund need staff approval?"
    approval = section(REFUND, "How refunds are approved")
    search = kb.HelpSearch(store, store.embedding)
    for target, method in [(store, "similarity_search_with_score_by_vector"),
                           (type(store.embedding), "embed_query")]:
        with patch.object(target, method, side_effect=TimeoutError("private-key-123")):
            result = search.search(question)
        assert result is not None
        assert result["found"] is False and result["results"] == []
        assert "private-key-123" not in result["error"]
        assert re.search("unavailable|cannot reach|try again|temporarily down",
                         result["error"], re.I)
        with patch.object(store, "similarity_search_with_score_by_vector",
                          return_value=[(approval, 0.93)]):
            recovered = search.search(question)
        assert recovered["found"] is True and recovered["error"] is None
        assert recovered["results"][0]["source"] == approval.metadata["source"]
