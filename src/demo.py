import sys

import httpx
from google import genai
from google.genai import errors, types

from config import gemini_api_key, gemini_model
from search import load_search, search


def create_client():
    # timeout is in milliseconds
    return genai.Client(api_key=gemini_api_key(),
                        http_options=types.HttpOptions(timeout=60_000, retry_options=types.HttpRetryOptions(attempts=1)))

RULES = """You answer questions about clinical guidelines.
Use ONLY the numbered sources given. If they don't contain the answer, say you don't know.
After each fact, cite the source number like [1]. Keep the answer short."""

# finish reasons that mean the model would not answer
BLOCKED = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}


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


def finish_reason(response):
    candidates = response.candidates or []
    reason = candidates[0].finish_reason if candidates else None
    return getattr(reason, "name", reason)


def answer(question, chunks, client):
    try:
        response = client.models.generate_content(
            model=gemini_model(),
            contents=build_prompt(question, chunks),
            config=types.GenerateContentConfig(system_instruction=RULES, max_output_tokens=4096),
        )
    except errors.APIError as exc:
        messages = {
            400: "Gemini rejected the request. Check the API key and GEMINI_MODEL.",
            401: "Gemini authentication failed. Check your API key.",
            403: "Gemini access denied. Check key permissions and model access.",
            404: "The configured Gemini model is unavailable. Check GEMINI_MODEL.",
            429: "Gemini rate or usage limit reached. Check your account limits and try later.",
        }
        raise RuntimeError(messages.get(exc.code, f"Gemini request failed (HTTP {exc.code}). Try again later.")) from None
    except httpx.TimeoutException:
        raise RuntimeError("Gemini request timed out. Try again later.") from None
    except httpx.TransportError:
        raise RuntimeError("Cannot connect to Gemini. Check your network and try again.") from None

    reason = finish_reason(response)
    feedback = response.prompt_feedback
    if reason in BLOCKED or (feedback is not None and feedback.block_reason):
        return "(the model declined to answer)"
    text = response.text or ""
    if not text.strip():
        return "No answer text was returned by Gemini. Review the retrieved sources below."
    if reason == "MAX_TOKENS":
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
