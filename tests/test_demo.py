from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from google.genai import errors

import config
import demo


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(demo, "gemini_model", lambda: "synthetic-model")
    return Mock()


def reply(text, reason="STOP", block=None):
    candidate = SimpleNamespace(finish_reason=SimpleNamespace(name=reason))
    return SimpleNamespace(text=text, candidates=[candidate],
                           prompt_feedback=SimpleNamespace(block_reason=block) if block else None)


def test_request_preserves_grounding_and_extracts_text(client):
    client.models.generate_content.return_value = reply("Evidence [1].")
    chunks = [{"doc_id": "nice_ng28", "title": "Example", "version": "1",
               "page_start": 13, "page_end": 13, "text": "Synthetic evidence"}]
    assert demo.answer("Question?", chunks, client) == "Evidence [1]."
    args = client.models.generate_content.call_args.kwargs
    assert args["model"] == "synthetic-model"
    assert args["config"].system_instruction == demo.RULES
    assert args["contents"] == demo.build_prompt("Question?", chunks)
    assert "(v1), page 13" in args["contents"]


@pytest.mark.parametrize("response,expected", [
    (reply(None, "SAFETY"), "declined"),
    (reply(None, block="SAFETY"), "declined"),
    (reply(""), "No answer text"),
    (reply("Partial", "MAX_TOKENS"), "truncated"),
])
def test_response_edge_cases(client, response, expected):
    client.models.generate_content.return_value = response
    assert expected in demo.answer("q", [], client)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500])
def test_api_errors_do_not_expose_response_details(client, status):
    client.models.generate_content.side_effect = errors.APIError(
        status, {"error": {"message": "private-response-marker"}})
    with pytest.raises(RuntimeError) as caught:
        demo.answer("q", [], client)
    assert "private-response-marker" not in str(caught.value)
    assert "Gemini" in str(caught.value)


@pytest.mark.parametrize("kind", [httpx.ConnectError, httpx.ReadTimeout])
def test_network_errors_are_handled(client, kind):
    client.models.generate_content.side_effect = kind("private-network-detail")
    with pytest.raises(RuntimeError, match="Gemini") as caught:
        demo.answer("q", [], client)
    assert "private-network-detail" not in str(caught.value)


def test_client_reads_local_dummy_key_without_request(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=synthetic-test\n")
    monkeypatch.setattr(config, "ENV_FILE", path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    factory = Mock()
    monkeypatch.setattr(demo.genai, "Client", factory)
    assert demo.create_client() is factory.return_value
    assert factory.call_args.kwargs["api_key"] == "synthetic-test"
    assert factory.call_args.kwargs["http_options"].retry_options.attempts == 1
