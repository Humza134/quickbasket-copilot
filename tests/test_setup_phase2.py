"""Phase 2 setup checks without credentials or network access."""

from unittest.mock import patch

import pytest

from copilot import config
from tests import fakes


def test_fake_embeddings_are_repeatable() -> None:
    embeddings = fakes.fake_embeddings()
    vector = embeddings.embed_query("delivery")
    assert len(vector) == 64
    assert vector == embeddings.embed_documents(["delivery"])[0]
    assert vector != embeddings.embed_query("returns")


def test_fake_pinecone_search_is_local_and_isolated() -> None:
    store = fakes.fake_pinecone()
    store.add_texts(["delivery", "returns"], metadatas=[{"id": 1}, {"id": 2}])
    doc, score = store.similarity_search_with_score("returns", k=1)[0]
    assert doc.metadata["id"] == 2
    assert score == pytest.approx(1.0)
    assert fakes.fake_pinecone().similarity_search("returns") == []


def test_rag_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-google")
    monkeypatch.setenv("PINECONE_API_KEY", "fake-pinecone")
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("EMBEDDING_DIM", "256")
    with patch.object(config, "load_dotenv"), patch.object(
        config, "GoogleGenerativeAIEmbeddings"
    ) as embeddings, patch.object(config, "Pinecone") as client:
        assert config.get_embeddings() is embeddings.return_value
        embeddings.assert_called_once_with(model="test-model", output_dimensionality=256)
        assert config.get_vector_client() is client.return_value
        client.assert_called_once_with(api_key="fake-pinecone")


def test_rag_check(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("PINECONE_INDEX_NAME", "test-index")
    with patch.object(config, "get_embeddings") as embeddings, patch.object(
        config, "get_vector_client"
    ) as client:
        embeddings.return_value.embed_query.return_value = [0.0] * 768
        describe = client.return_value.describe_index
        describe.return_value.dimension = 768
        describe.return_value.status.ready = True
        config.check_rag()
        describe.assert_called_once_with("test-index")
        assert capsys.readouterr().out.splitlines() == ["Embedding dimension: 768", "Pinecone OK"]
        describe.return_value.dimension = 512
        with pytest.raises(SystemExit):
            config.check_rag()
        assert "Pinecone OK" not in capsys.readouterr().out
