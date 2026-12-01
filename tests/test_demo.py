from types import SimpleNamespace
from unittest.mock import Mock

import anthropic
import httpx
import pytest

import config
import demo


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(demo, "anthropic_model", lambda: "synthetic-model")
    return Mock()


def test_request_preserves_grounding_and_extracts_text(client):
    client.messages.create.return_value = SimpleNamespace(
        stop_reason="end_turn", content=[
            SimpleNamespace(type="thinking"),
            SimpleNamespace(type="text", text="Evidence [1]."),
        ],
    )
    chunks = [{"doc_id": "nice_ng28", "title": "Example", "version": "1",
               "page_start": 13, "page_end": 13, "text": "Synthetic evidence"}]
    assert demo.answer("Question?", chunks, client) == "Evidence [1]."
    args = client.messages.create.call_args.kwargs
    assert args["model"] == "synthetic-model"
    assert args["system"] == demo.RULES
    assert args["messages"] == [{"role": "user", "content": demo.build_prompt("Question?", chunks)}]
    assert "(v1), page 13" in args["messages"][0]["content"]


@pytest.mark.parametrize("stop,blocks,expected", [
    ("refusal", [], "declined"),
    ("end_turn", [], "No answer text"),
    ("max_tokens", [SimpleNamespace(type="text", text="Partial")], "truncated"),
])
def test_response_edge_cases(client, stop, blocks, expected):
    client.messages.create.return_value = SimpleNamespace(stop_reason=stop, content=blocks)
    assert expected in demo.answer("q", [], client)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500])
def test_api_errors_do_not_expose_response_details(client, status):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(status, request=request)
    client.messages.create.side_effect = anthropic.APIStatusError(
        "private-response-marker", response=response, body={"message": "private-response-marker"},
    )
    with pytest.raises(RuntimeError) as caught:
        demo.answer("q", [], client)
    assert "private-response-marker" not in str(caught.value)
    assert "Anthropic" in str(caught.value)


@pytest.mark.parametrize("kind", [anthropic.APIConnectionError, anthropic.APITimeoutError])
def test_network_errors_are_handled(client, kind):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    client.messages.create.side_effect = kind(request=request)
    with pytest.raises(RuntimeError, match="Anthropic"):
        demo.answer("q", [], client)


def test_client_reads_local_dummy_key_without_request(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("ANTHROPIC_API_KEY=synthetic-test\n")
    monkeypatch.setattr(config, "ENV_FILE", path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    factory = Mock()
    monkeypatch.setattr(demo.anthropic, "Anthropic", factory)
    assert demo.create_client() is factory.return_value
    assert factory.call_args.kwargs["api_key"] == "synthetic-test"
    assert factory.call_args.kwargs["max_retries"] == 0
