def test_model_input_is_private(test_db, fake_model, fixed_time, fan_a, fan_b):
    """A01. 같은 아이돌과 대화한 두 팬의 정보가 모델 입력에서 섞이지 않는다."""
    from app.core.deps import get_agent
    from app.db import memo_store, message_store
    from app.services import chat_service

    memo_store.remember(test_db, fan_a.number, 1, "면접 준비 중")
    memo_store.remember(test_db, fan_b.number, 1, "딸기 케이크를 좋아함")
    message_store.save_turn(test_db, fan_a.number, 1, "내일 면접이야", "면접 잘 봐!", None, fixed_time.isoformat())
    message_store.save_turn(test_db, fan_b.number, 1, "오늘 케이크 먹었어", "맛있었어?", None, fixed_time.isoformat())

    question = "내가 좋아하는 게 뭐였지?"
    chat_service.send_message(test_db, get_agent(fake_model), fan_b.number, 1, question)

    assert fake_model.calls
    model_input = "\n".join(text for call in fake_model.calls for text in call)
    assert "딸기 케이크를 좋아함" in model_input
    assert "오늘 케이크 먹었어" in model_input
    assert "맛있었어?" in model_input
    assert question in model_input
    assert "면접 준비 중" not in model_input
    assert "내일 면접이야" not in model_input
    assert "면접 잘 봐!" not in model_input
