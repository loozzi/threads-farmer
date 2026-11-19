"""Fakes dùng chung cho test persona agent."""
from datetime import datetime, timedelta, timezone

from src.models import Account, Persona


def make_persona(db, username: str = "p1", **overrides) -> Persona:
    now = datetime.now(timezone.utc)
    acc = Account(
        username=username, access_token="SECRET_TKN", threads_user_id="U1",
        token_expires_at=now + timedelta(days=50), token_refreshed_at=now - timedelta(days=1),
    )
    db.add(acc)
    db.flush()
    data = dict(account_id=acc.id, core_prompt="Tôi là " + username)
    data.update(overrides)
    p = Persona(**data)
    db.add(p)
    db.flush()
    db.refresh(p)
    return p


class FixedClock:
    def __init__(self, dt: datetime):
        self.dt = dt

    def now(self) -> datetime:
        return self.dt

    def advance(self, **kw) -> None:
        self.dt = self.dt + timedelta(**kw)


from src.publisher.base import Page, ThreadsPost  # noqa: E402
from tests.publisher.fakes import FakePublisher  # noqa: E402


class ScriptedPublisher(FakePublisher):
    """FakePublisher có thể đặt sẵn kết quả đọc: `pages["get_replies:<post_id>"]`, `pages["get_mentions"]`..."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.pages: dict[str, list[ThreadsPost]] = {}

    def _page(self, name, *args):
        self._rec(name, *args)
        key = f"{name}:{args[0]}" if name in ("get_replies", "get_conversation") else name
        return Page[ThreadsPost](items=self.pages.get(key, []))

    def search(self, query, limit=25):
        self._rec("search", query, limit)
        return self.pages.get("search", [])


from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402
from pydantic import PrivateAttr  # noqa: E402


class ScriptedChatModel(BaseChatModel):
    """LLM giả: trả lần lượt các AIMessage cho sẵn; hết kịch bản → AIMessage("xong")."""

    responses: list = []
    error: Exception | None = None
    _idx: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        if self.error is not None:
            raise self.error
        if self._idx < len(self.responses):
            msg = self.responses[self._idx]
            self._idx += 1
        else:
            msg = AIMessage(content="xong")
        return ChatResult(generations=[ChatGeneration(message=msg)])


def tool_call(name: str, call_id: str = "c1", **args) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])
