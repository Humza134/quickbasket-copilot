import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from langchain.agents import create_agent
from langchain_core.messages import ToolMessage

from copilot import config
from tests.fakes import FakeChatModel


def test_S7_starter_data_loads() -> None:
    data_dir = Path(__file__).resolve().parents[1] / "data"
    orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((data_dir / "products.json").read_text(encoding="utf-8"))

    assert len(orders) == 25
    assert len({order["order_id"] for order in orders}) == 25
    assert len(products) == 20
    assert len({product["sku"] for product in products}) == 20


def test_S6_S7_fake_model_calls_a_tool_inside_an_agent() -> None:
    def echo(value: str) -> str:
        """Return the supplied text."""
        return value

    model = FakeChatModel(
        replies=[{"name": "echo", "args": {"value": "hello"}}, "Done."]
    )
    agent = create_agent(model, tools=[echo])
    result = agent.invoke({"messages": [{"role": "user", "content": "Echo hello."}]})

    assert result["messages"][-1].content == "Done."
    assert len(model.received_messages) == 2
    assert model.received_messages[0][-1].content == "Echo hello."
    tool_reply = model.received_messages[1][-1]
    assert isinstance(tool_reply, ToolMessage)
    assert tool_reply.content == "hello"


def test_S4_S7_settings_come_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "load_dotenv", Mock())
    initializer = Mock()
    monkeypatch.setattr(config, "init_chat_model", initializer)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-placeholder")
    monkeypatch.setenv("MODEL", "google_genai:test-model")
    monkeypatch.setenv("STORE_TODAY", "2026-12-22")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "12")

    assert config.store_today() == "2026-12-22"
    assert config.get_model() is initializer.return_value
    assert initializer.call_args.args == ("google_genai:test-model",)
    options = initializer.call_args.kwargs
    assert options["rate_limiter"].requests_per_second == pytest.approx(12 / 60)
    assert "temperature" not in options
    config.get_model(timeout=60)
    assert initializer.call_args.kwargs["timeout"] == 60


@pytest.mark.parametrize("missing", ["GOOGLE_API_KEY", "MODEL"])
def test_S4_missing_setting_exits_cleanly(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setattr(config, "load_dotenv", Mock())
    initializer = Mock()
    monkeypatch.setattr(config, "init_chat_model", initializer)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-placeholder")
    monkeypatch.setenv("MODEL", "google_genai:test-model")
    monkeypatch.delenv(missing)

    with pytest.raises(SystemExit, match=missing):
        config.get_model()

    initializer.assert_not_called()


def test_S4_store_today_has_a_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "load_dotenv", Mock())
    monkeypatch.delenv("STORE_TODAY", raising=False)

    assert config.store_today() == "2026-12-21"
