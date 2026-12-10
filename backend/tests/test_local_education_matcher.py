import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from backend.app.services import local_education_matcher as matcher


CARDS = {31: "训练日记：记下日期和活动名称。", 32: "护具收纳：保持干燥。"}


@pytest.mark.parametrize("configured_url", [
    "", "http://192.0.2.10:8792/v1/chat/completions",
    "http://127.0.0.1.example.test:8792/v1/chat/completions",
    "http://127.0.0.1@192.0.2.10:8792/v1/chat/completions",
    "http://user@127.0.0.1:8792/v1/chat/completions",
    "http://127.0.0.1:8792/wrong",
])
def test_never_contacts_unconfigured_or_non_loopback_service(monkeypatch, configured_url):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", configured_url)

    def unexpected(*args):
        pytest.fail("An unapproved endpoint should never receive a question.")

    monkeypatch.setattr(matcher, "_request_completion", unexpected)
    assert matcher.choose_education_candidate("如何记录活动？", CARDS) is None


@pytest.mark.parametrize(("model_response", "expected"), [
    ('{"chunk_id":31}', 31),
    ('{"chunk_id":null}', None),
    ('{"chunk_id":99}', None),
    ('{"chunk_id":true}', None),
    ('{"chunk_id":"31"}', None),
    ('{"chunk_id":31,"extra":"do something"}', None),
    ('{"chunk_id":31,"chunk_id":32}', None),
    ('[{"chunk_id":31}]', None),
    ('有结果。{"chunk_id":31}', None),
])
def test_only_an_exact_json_selection_of_a_provided_id_is_accepted(monkeypatch, model_response, expected):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")
    monkeypatch.setattr(matcher, "_request_completion", lambda *args: model_response)
    assert matcher.choose_education_candidate("如何记录活动？", CARDS) == expected


def test_model_timeout_fails_closed(monkeypatch):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")

    def timeout(*args):
        raise TimeoutError("test service timeout")

    monkeypatch.setattr(matcher, "_request_completion", timeout)
    assert matcher.choose_education_candidate("如何记录活动？", CARDS) is None


def test_fixed_http_path_never_uses_proxy_or_follows_redirect(monkeypatch):
    requests = []

    class LocalServer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append((self.path, json.loads(body)))
            if len(requests) == 1:
                response = json.dumps({"choices": [{"finish_reason": "stop", "message": {
                    "content": '{"chunk_id":31}',
                }}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.end_headers()
                self.wfile.write(response)
            else:
                self.send_response(307)
                self.send_header("Location", "/unexpected")
                self.end_headers()

    with HTTPServer(("127.0.0.1", 0), LocalServer) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
            monkeypatch.setenv("no_proxy", "")
            monkeypatch.setenv("DEESTRIDE_QWEN_URL", f"http://localhost:{server.server_port}/v1/chat/completions")
            assert matcher.choose_education_candidate("如何记录活动？", CARDS) == 31
            assert matcher.choose_education_candidate("护具如何收纳？", CARDS) is None
        finally:
            server.shutdown()
            thread.join(timeout=2)

    assert [path for path, _ in requests] == ["/v1/chat/completions", "/v1/chat/completions"]
    payload = requests[0][1]
    assert payload["max_tokens"] == 64
    assert payload["chat_template_kwargs"] == {"enable_thinking": False}
    assert json.loads(payload["messages"][1]["content"]) == {
        "question": "如何记录活动？",
        "cards": [{"chunk_id": key, "text": text} for key, text in CARDS.items()],
    }


QUESTION = "用大白话说，敢不敢变向和变向时控制得住有什么区别？"
TITLE = "重返运动评估"
EXCERPT = "对脚踝的信心和心理准备来自运动者的主观感受。"
SUMMARY = f"{EXCERPT}\n变向和动态平衡可用于观察动作控制。"
ANSWER = "敢不敢变向说的是心里对脚踝有没有把握；变向时控制得住说的是动作做出来稳不稳。"


def test_grounded_generation_verifies_and_returns_a_plain_language_paraphrase(monkeypatch):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://localhost:8792/v1/chat/completions")
    requests = []

    def complete(endpoint, payload, timeout):
        assert endpoint == ("127.0.0.1", 8792)
        assert 0 < timeout <= 7
        requests.append(json.loads(payload["messages"][-1]["content"]))
        if len(requests) == 1:
            return json.dumps({"answer": ANSWER, "evidence": EXCERPT})
        return '{"supported":true}'

    monkeypatch.setattr(matcher, "_request_completion", complete)
    assert matcher.generate_grounded_education(QUESTION, TITLE, SUMMARY) == ANSWER
    assert ANSWER not in SUMMARY
    assert requests[0] == {"question": QUESTION, "source_title": TITLE, "reviewed_text": SUMMARY}
    assert requests[1] == {**requests[0], "proposed_answer": ANSWER, "exact_excerpt": EXCERPT}


@pytest.mark.parametrize("answer", [
    "你可以先直接跑步，然后就能恢复参加比赛。",
    "动作稳定保证不会再受伤，所以可以直接回场。",
    "变向练习每周做三次，重复两组就会更适应。",
    "脚踝有没有信心，是能不能参加比赛的关键。",
    "如果你有疼痛，应该服用止痛药，然后再继续跑。",
    "你这已经确诊为韧带撕裂，变向时才会不舒服。",
    "更多内容看 https://example.test/source，这篇资料会解释回场评估。",
])
def test_grounded_generation_does_not_send_disallowed_answer_to_verification(monkeypatch, answer):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")
    calls = []

    def complete(*args):
        calls.append(args)
        return json.dumps({"answer": answer, "evidence": EXCERPT})

    monkeypatch.setattr(matcher, "_request_completion", complete)
    assert matcher.generate_grounded_education(QUESTION, TITLE, SUMMARY) is None
    assert len(calls) == 1


@pytest.mark.parametrize(("evidence", "verdict"), [
    (EXCERPT.replace("心理准备", "心理状态"), '{"supported":true}'),
    (EXCERPT[:3], '{"supported":true}'),
    (EXCERPT, '{"supported":false}'),
    (EXCERPT, '{"supported":"true"}'),
    (EXCERPT, '{"supported":true,"extra":false}'),
    (EXCERPT, None),
])
def test_grounded_generation_falls_back_if_excerpt_or_verification_fails(monkeypatch, evidence, verdict):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")
    responses = iter((json.dumps({"answer": ANSWER, "evidence": evidence}), verdict))
    monkeypatch.setattr(matcher, "_request_completion", lambda *args: next(responses))
    assert matcher.generate_grounded_education(QUESTION, TITLE, SUMMARY) is None


@pytest.mark.parametrize(("summary", "answer"), [
    ("中等强度时一般能交谈、唱歌较困难。", "能聊天但唱歌有点费劲，就对应有氧活动的中等强度。"),
    ("训练日期方便了解活动发生的时间，感受记录当次体验。", "日期说明当次练习持续多久，感受记录当次体验。"),
])
def test_grounded_generation_preserves_scope_and_qualifiers_before_verification(monkeypatch, summary, answer):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")
    calls = []

    def complete(*args):
        calls.append(args)
        return json.dumps({"answer": answer, "evidence": summary})

    monkeypatch.setattr(matcher, "_request_completion", complete)
    assert matcher.generate_grounded_education("这个指标反映什么？", "运动记录", summary) is None
    assert len(calls) == 1


def test_grounded_generation_accepts_a_short_qualified_answer(monkeypatch):
    monkeypatch.setenv("DEESTRIDE_QWEN_URL", "http://127.0.0.1:8792/v1/chat/completions")
    summary = "中等强度时一般能交谈、唱歌较困难。"
    answer = "这种说话表现一般对应中等强度。"
    responses = iter((json.dumps({"answer": answer, "evidence": summary}), '{"supported":true}'))
    monkeypatch.setattr(matcher, "_request_completion", lambda *args: next(responses))
    assert matcher.generate_grounded_education("能交谈但唱歌有点费劲是什么强度？", "说话测试", summary) == answer
