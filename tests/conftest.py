import secrets
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from pydantic import Field, SecretStr
from pydantic_settings import DotEnvSettingsSource

TEST_SERVICE_KEY = secrets.token_urlsafe()


class FakeModel(BaseChatModel):
    """일반 답변과 실시간 답변의 생성 요청을 같은 목록에 기록한다."""

    calls: list[list[str]] = Field(default_factory=list)
    reply: tuple[str, ...] = ("반가워!",)
    request_photo: bool = False

    @property
    def _llm_type(self):
        return "test-model"

    def bind_tools(self, tools, **kwargs):
        return self

    def _photo_calls(self):
        if self.request_photo and len(self.calls) == 1:
            scene = {"location": "연습실", "action": "셀카"}
            return [{"name": "send_photo", "args": {"scene": scene}, "id": "photo-1"}]
        return []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append([message.text for message in messages])
        calls = self._photo_calls()
        answer = AIMessage(content="" if calls else "".join(self.reply), tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=answer)])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append([message.text for message in messages])
        if calls := self._photo_calls():
            # 첫 응답으로 도구를 요청하고, 도구 결과를 받은 뒤에 답변을 보낸다.
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_calls=calls))
            return
        for text in self.reply:
            yield ChatGenerationChunk(message=AIMessageChunk(content=text))


@pytest.fixture
def fake_model():
    return FakeModel()


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    # 설정을 처음 불러올 때부터 프로젝트와 상위 폴더의 .env를 읽지 않는다.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    monkeypatch.setattr(DotEnvSettingsSource, "_read_env_files", lambda self: {})
    monkeypatch.delenv("UPSTAGE_API_KEY", raising=False)
    monkeypatch.setenv("SERVICE_API_KEY", TEST_SERVICE_KEY)
    manager_password = secrets.token_urlsafe()
    monkeypatch.setenv("MANAGER_PASSWORD", manager_password)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    from app.core.config import settings
    from app.db.connection import open_connection

    monkeypatch.setattr(settings, "db_path", tmp_path / "test.db")
    monkeypatch.setattr(settings, "manager_password", SecretStr(manager_password))
    monkeypatch.setattr(settings, "photos_dir", tmp_path / "photos")
    monkeypatch.setattr(settings, "upstage_api_key", None)
    with closing(open_connection()) as conn:
        yield conn


@pytest.fixture
def fixed_time(test_db, monkeypatch):
    from app.services import auth_service, chat_service

    now = datetime(2027, 1, 4, 15, tzinfo=chat_service.KST)
    monkeypatch.setattr(chat_service, "datetime", SimpleNamespace(now=now.astimezone))
    monkeypatch.setattr(auth_service, "time", SimpleNamespace(time=now.timestamp))
    return now


@pytest.fixture
def fake_photo(test_db, monkeypatch):
    from app.agents import image_generator

    events = []

    def generate_photo(idol, scene):
        events.append("generate")
        return "sample.png"

    monkeypatch.setattr(image_generator, "generate_photo", generate_photo)
    return events


@pytest.fixture
def chat_app(fixed_time, fake_model, monkeypatch):
    from app.core.deps import get_llm
    from app.main import app

    # 모델과 DB는 첫 요청보다 앞선 앱 시작 시점에 준비된다.
    monkeypatch.setitem(app.dependency_overrides, get_llm, lambda: fake_model)
    return app


@pytest.fixture
def client(chat_app, fake_photo):
    with TestClient(chat_app) as client:
        yield client


@dataclass
class Fan:
    number: int
    headers: dict[str, str]


def login_fan(client, db, login_id):
    credentials = {"login_id": login_id, "password": "test-password"}
    signup = client.post("/auth/signup", json={**credentials, "nickname": login_id})
    assert signup.status_code == 201
    login = client.post("/auth/login", json=credentials)
    assert login.status_code == 200
    number = db.execute("SELECT user_number FROM users WHERE login_id = ?", (login_id,)).fetchone()[0]
    return Fan(number, {"Authorization": f"Bearer {login.json()['token']}", "X-API-Key": TEST_SERVICE_KEY})


@pytest.fixture
def fan_a(client, test_db):
    return login_fan(client, test_db, "fan_a")


@pytest.fixture
def fan_b(client, test_db):
    return login_fan(client, test_db, "fan_b")
