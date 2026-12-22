"""Scripted offline chat model for agent tests."""

from collections.abc import Callable, Sequence
from typing import Any, TypedDict
from uuid import uuid4

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import BaseTool
from langchain_core.vectorstores import InMemoryVectorStore
from pydantic import PrivateAttr


def fake_embeddings() -> DeterministicFakeEmbedding:
    return DeterministicFakeEmbedding(size=64)


def fake_pinecone() -> InMemoryVectorStore:
    """Provide an isolated replacement for the LangChain Pinecone vector store."""
    return InMemoryVectorStore(embedding=fake_embeddings())


class ScriptedToolCall(TypedDict):
    name: str
    args: dict[str, Any]


class FakeChatModel(BaseChatModel):
    """Return scripted replies in order and record each model input."""

    replies: list[str | ScriptedToolCall | AIMessage]
    structured_reply: dict[str, Any] | None = None
    _next_reply: int = PrivateAttr(default=0)
    _received_messages: list[list[BaseMessage]] = PrivateAttr(default_factory=list)

    @property
    def received_messages(self) -> list[list[BaseMessage]]:
        return self._received_messages

    @property
    def _llm_type(self) -> str:
        return "quickbasket-scripted-chat"

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Runnable:
        """Keep optional ticket classification independent of the chat script."""
        def classify(_: Any) -> Any:
            if self.structured_reply is None:
                raise ValueError("No structured result configured")
            return schema.model_validate(self.structured_reply)

        return RunnableLambda(classify)

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> Runnable[Any, BaseMessage]:
        """Keep the same script and history when an agent binds tools."""
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self._received_messages.append([message.model_copy(deep=True) for message in messages])
        if self._next_reply >= len(self.replies):
            raise AssertionError("FakeChatModel ran out of scripted replies.")

        reply = self.replies[self._next_reply]
        self._next_reply += 1
        if isinstance(reply, AIMessage):
            response = reply.model_copy(deep=True)
        elif isinstance(reply, str):
            response = AIMessage(content=reply)
        else:
            response = AIMessage(
                content="",
                tool_calls=[
                    {"name": reply["name"], "args": reply["args"], "id": f"call_{uuid4().hex}"}
                ],
            )
        return ChatResult(generations=[ChatGeneration(message=response)])
