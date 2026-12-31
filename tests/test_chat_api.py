import json

import pytest

MESSAGES = "/idols/1/messages"
STREAM = MESSAGES + "/stream"
both_apis = pytest.mark.parametrize("suffix", ["", "/stream"], ids=["regular", "stream"])


def read_events(response):
    """SSE 본문에서 이벤트 이름과 JSON 데이터를 전송 순서대로 읽는다."""
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == "text/event-stream"
    events = []
    for block in response.text.replace("\r\n", "\n").split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if line and not line.startswith(":"))
        if fields:
            events.append((fields["event"].strip(), json.loads(fields["data"])))
    return events


def read_reply(events):
    # 답변 조각의 개수는 고정하지 않고 공백까지 그대로 이어 붙인다.
    assert len(events) >= 2
    assert events[-1][0] == "done"
    assert all(name == "token" for name, _ in events[:-1])
    return "".join(data["text"] for _, data in events[:-1])


@both_apis
@pytest.mark.parametrize(
    "authenticated, idol, message, status",
    [
        pytest.param(False, 1, "안녕", 401, id="F01-no-login"),
        pytest.param(True, 999, "안녕", 404, id="F02-missing-idol"),
        pytest.param(True, 1, "", 422, id="F03-empty"),
        pytest.param(True, 1, "   ", 422, id="F04-spaces"),
    ],
)
def test_rejected_messages(client, fan_a, fake_model, suffix, authenticated, idol, message, status):
    headers = fan_a.headers if authenticated else {"X-API-Key": fan_a.headers["X-API-Key"]}
    response = client.post(f"/idols/{idol}/messages{suffix}", headers=headers, json={"message": message})

    assert response.status_code == status
    assert response.headers["content-type"].split(";")[0] == "application/json"
    assert isinstance(response.json()["detail"], str)
    assert fake_model.calls == []


def test_greeting_stream(client, fan_a, fake_model):
    """F05. 도구 없이 인사하면 답변 조각과 종료 이벤트만 온다."""
    fake_model.reply = ("안녕!", " 반가워!")
    response = client.post(STREAM, headers=fan_a.headers, json={"message": "안녕"})

    events = read_events(response)
    assert read_reply(events) == "안녕! 반가워!"
    assert events[-1][1]["photo_url"] is None


def test_photo_stream(client, fan_a, fake_model, fake_photo, monkeypatch):
    """F06. 사진 안내가 실제 생성 요청보다 먼저 나오는지도 확인한다."""
    from app.services import chat_service

    original_stream = chat_service.stream

    async def record_stream(*args, **kwargs):
        async for event, value in original_stream(*args, **kwargs):
            if event == "status":
                fake_photo.append("status")
            yield event, value

    monkeypatch.setattr(chat_service, "stream", record_stream)
    fake_model.request_photo = True
    fake_model.reply = ("사진 찍었어.", " 어때?")
    response = client.post(STREAM, headers=fan_a.headers, json={"message": "셀카 한 장 보내줘"})

    events = read_events(response)
    assert fake_photo == ["status", "generate"]
    assert events[0] == ("status", {"text": "사진을 그리고 있습니다"})
    assert read_reply(events[1:]) == "사진 찍었어. 어때?"
    assert events[-1][1]["photo_url"] == str(client.base_url.join("/photos/sample.png"))


@both_apis
def test_completed_chat_saved(client, fan_a, test_db, fake_model, suffix):
    """F07. 응답을 끝까지 받은 뒤 별도 연결로 저장된 두 행을 검사한다."""
    response = client.post(MESSAGES + suffix, headers=fan_a.headers, json={"message": "안녕"})
    assert response.status_code == 200
    assert fake_model.calls
    if suffix:
        assert read_reply(read_events(response)) == "반가워!"
    else:
        assert response.json() == {"reply": "반가워!", "photo_url": None}

    rows = test_db.execute(
        "SELECT user_number, idol_number, sender, content, photo_filename FROM messages ORDER BY message_number"
    )
    assert [tuple(row) for row in rows] == [
        (fan_a.number, 1, "user", "안녕", None),
        (fan_a.number, 1, "idol", "반가워!", None),
    ]


@both_apis
def test_chat_history_is_private(client, fan_a, fan_b, suffix):
    """F08. 같은 아이돌의 기록을 조회해도 다른 팬의 대화는 보이지 않는다."""
    response = client.post(MESSAGES + suffix, headers=fan_a.headers, json={"message": "안녕"})
    assert response.status_code == 200

    history_a = client.get(MESSAGES, headers=fan_a.headers)
    history_b = client.get(MESSAGES, headers=fan_b.headers)
    assert history_a.status_code == history_b.status_code == 200
    assert history_a.json() == [
        {"sender": "user", "content": "안녕", "photo_url": None},
        {"sender": "idol", "content": "반가워!", "photo_url": None},
    ]
    assert history_b.json() == []
