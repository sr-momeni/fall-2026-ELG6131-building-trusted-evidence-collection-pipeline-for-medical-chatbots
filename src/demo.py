import sys

import anthropic
from config import anthropic_api_key, anthropic_model

from search import load_search, search

def create_client():
    return anthropic.Anthropic(api_key=anthropic_api_key(), timeout=60.0, max_retries=0)

RULES = """You answer questions about clinical guidelines.
Use ONLY the numbered sources given. If they don't contain the answer, say you don't know.
After each fact, cite the source number like [1]. Keep the answer short."""


def source_label(c):
    # nice_ng28 -> NICE NG28
    code = c["doc_id"].replace("_", " ").upper()
    pages = f"page {c['page_start']}" if c["page_start"] == c["page_end"] else f"pages {c['page_start']}-{c['page_end']}"
    return f"{code}: {c['title']} (v{c['version']}), {pages}"


def build_prompt(question, chunks):
    sources = []
    for n, c in enumerate(chunks, start=1):
        sources.append(f"[{n}] {source_label(c)}\n{c['text']}")
    return "Sources:\n\n" + "\n\n".join(sources) + f"\n\nQuestion: {question}"


def answer(question, chunks, client):
    try:
        response = client.messages.create(
            model=anthropic_model(),
            max_tokens=2000,
            system=RULES,
            messages=[{"role": "user", "content": build_prompt(question, chunks)}],
        )
    except anthropic.APIStatusError as exc:
        messages = {
            400: "Anthropic rejected the request. Check the model and API account configuration.",
            401: "Anthropic authentication failed. Check your API key.",
            403: "Anthropic access denied. Check key permissions and model access.",
            404: "The configured Anthropic model is unavailable. Check ANTHROPIC_MODEL.",
            429: "Anthropic rate or usage limit reached. Check your account limits and try later.",
        }
        raise RuntimeError(messages.get(exc.status_code, f"Anthropic request failed (HTTP {exc.status_code}). Try again later.")) from None
    except anthropic.APITimeoutError:
        raise RuntimeError("Anthropic request timed out. Try again later.") from None
    except anthropic.APIConnectionError:
        raise RuntimeError("Cannot connect to Anthropic. Check your network and try again.") from None
    except anthropic.APIError:
        raise RuntimeError("Anthropic could not complete the request. Check your account and try again later.") from None
    if response.stop_reason == "refusal":
        return "(the model declined to answer)"
    text = "".join(block.text for block in response.content if block.type == "text")
    if not text.strip():
        return "No answer text was returned by Anthropic. Review the retrieved sources below."
    if response.stop_reason == "max_tokens":
        text += "\n\n[Answer truncated at the output limit.]"
    return text



if __name__ == "__main__":
    client = create_client()
    question = " ".join(sys.argv[1:]) or "What HbA1c target should most adults with type 2 diabetes aim for?"
    model, chunks, index = load_search()
    top = search(question, model, chunks, index)

    try:
        with client:
            print(answer(question, top, client))
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
    print("\nSources:")
    for n, c in enumerate(top, start=1):
        print(f"[{n}] {source_label(c)}")
