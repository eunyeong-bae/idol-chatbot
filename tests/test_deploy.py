import os
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from test_chat_api import read_events, read_reply

MESSAGES = "/idols/4/messages"


@pytest.fixture
def fake_photo(test_db, monkeypatch):
    """사진 도구는 그대로 실행하고, 외부 명령을 시작하는 지점에서만 실패시킨다."""
    from app.agents import image_generator

    process = Mock(side_effect=FileNotFoundError("codex"))
    monkeypatch.setattr(image_generator, "subprocess", Mock(Popen=process))
    return process


@pytest.mark.parametrize("suffix", ["", "/stream"], ids=["D01-regular", "D02-stream"])
def test_chat_without_service_key(client, fan_a, fake_model, suffix):
    headers = {"Authorization": fan_a.headers["Authorization"]}
    response = client.post(MESSAGES + suffix, headers=headers, json={"message": "안녕!"})

    assert response.status_code == 401
    assert response.json() == {"detail": "서비스 API 키가 필요합니다."}
    assert fake_model.calls == []


def test_manager_without_service_key(client, test_db):
    """D03. 매니저로 로그인해도 서비스 키가 없으면 일정이 추가되지 않는다."""
    credentials = {"login_id": "manager", "password": os.environ["MANAGER_PASSWORD"]}
    login = client.post("/auth/login", json=credentials)
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    schedule = {"idol_number": 4, "title": "배포 테스트", "kind": "라이브 방송", "starts_at": "2027-02-14T19:00"}
    before = test_db.execute("SELECT COUNT(*) FROM schedules").fetchone()[0]
    response = client.post("/manager/schedules", headers=headers, json=schedule)

    assert response.status_code == 401
    assert response.json() == {"detail": "서비스 API 키가 필요합니다."}
    assert test_db.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] == before


def test_existing_manager_password_is_updated(chat_app, test_db):
    """D04. 이전 버전에서 만든 계정을 유지하면서 비밀번호만 갱신한다."""
    from app.db import user_store
    from app.db.init_db import init_db
    from app.services.auth_service import _hash_password

    init_db()
    old = {"login_id": "manager", "password": "manager1234"}
    with test_db:
        user_store.insert_user(test_db, "manager", _hash_password(old["password"]), "매니저", "manager")
    before = user_store.find_by_login_id(test_db, "manager")
    assert before is not None

    with TestClient(chat_app) as client:
        assert client.post("/auth/login", json=old).status_code == 401
        current = {"login_id": "manager", "password": os.environ["MANAGER_PASSWORD"]}
        assert client.post("/auth/login", json=current).status_code == 200
        assert user_store.find_by_login_id(test_db, "manager")["user_number"] == before["user_number"]


def test_chat_survives_restart(chat_app):
    """D05. 같은 임시 DB로 앱을 다시 시작하고, 재가입 없이 로그인해 대화를 조회한다."""
    credentials = {"login_id": "returning_fan", "password": "test-password"}
    with TestClient(chat_app) as first:
        signup = first.post("/auth/signup", json={**credentials, "nickname": "달빛"})
        assert signup.status_code == 201
        login = first.post("/auth/login", json=credentials)
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['token']}", "X-API-Key": os.environ["SERVICE_API_KEY"]}
        sent = first.post(MESSAGES, headers=headers, json={"message": "안녕!"})
        assert sent.status_code == 200
        assert sent.json()["reply"] == "반가워!"

    with TestClient(chat_app) as second:
        login = second.post("/auth/login", json=credentials)
        assert login.status_code == 200
        history = second.get(MESSAGES, headers={"Authorization": f"Bearer {login.json()['token']}"})
        assert history.status_code == 200
        assert history.json() == [
            {"sender": "user", "content": "안녕!", "photo_url": None},
            {"sender": "idol", "content": "반가워!", "photo_url": None},
        ]


@pytest.mark.parametrize("suffix", ["", "/stream"], ids=["D06-regular", "D07-stream"])
def test_photo_without_codex(client, fan_a, fake_model, fake_photo, suffix):
    fake_model.request_photo = True
    response = client.post(MESSAGES + suffix, headers=fan_a.headers, json={"message": "셀카 한 장 보내줘"})

    assert response.status_code == 200
    fake_photo.assert_called_once()
    assert fake_photo.call_args.args[0][0] == "codex"
    if suffix:
        events = read_events(response)
        assert events[0][0] == "status"
        reply = read_reply(events[1:])
        assert events[-1] == ("done", {"photo_url": None})
    else:
        reply = response.json()["reply"]
        assert response.json()["photo_url"] is None
    assert reply.strip() and "사진" in reply
