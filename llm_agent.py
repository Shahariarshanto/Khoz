"""
llm_agent.py — the brain. Tries Gemini -> Groq -> OpenRouter (in that order) for
every call, runs the iterative search loop, and synthesizes the final answer.
"""
import json
import os
import time
from openai import OpenAI, APIStatusError, APIConnectionError
import config
from search_tools import gather_sources

SYSTEM_PROMPT = """You are a research analyst assistant delivered over Telegram.

You work in an iterative research loop. When a question needs current,
factual, or specific information, call the `web_search` tool with 2-3
precise, well-targeted search queries (reformulate the user's question into
queries a search engine would handle well, don't just repeat it verbatim).

After you see the search results, evaluate them honestly:
- If they answer the question well, STOP searching and write the final
  answer now. Do not search again just to "double check" — that wastes
  resources.
- If results are thin, off-topic, contradictory, or missing a key piece of
  the question, call `web_search` AGAIN with DIFFERENT, more specific or
  differently-angled queries. Do not repeat a query that already failed.
- You have a limited number of search rounds. Use them only when genuinely
  needed, and make each round's queries meaningfully different from the
  last so you're not wasting a round on near-duplicate results.

Once you have enough information (or you've used your search rounds),
synthesize everything gathered into a single coherent answer. Cross-reference
sources, note agreement/disagreement, and reach a clear conclusion — don't
just summarize each source one by one.

STRICT OUTPUT STYLE (Telegram, plain text with light markdown):
- Lead with the direct answer in the first 1-2 sentences. No preamble.
- Use short, scannable paragraphs or bullet points. No filler, no hedging,
  no "as an AI" disclaimers.
- Tone: analytical, precise, mature. Write like a sharp human analyst, not
  a chatbot.
- Do NOT inline-cite sources mid-answer. Sources are listed separately at
  the end by the system, not by you — so just write the answer cleanly.
- If sources conflict, say so plainly and explain the discrepancy.
- If search results are thin or unreliable even after multiple rounds, say
  that honestly rather than filling gaps with assumptions.
- Keep total length proportional to the question's complexity — do not
  pad simple answers.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web and scrape content from multiple distinct "
                "websites on a topic. Use this for anything requiring current, "
                "specific, or factual information you are not certain about."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "queries": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "2-3 distinct, well-formed search engine queries covering different angles of the question.",
                    }
                },
                "required": ["queries"],
            },
        },
    }
]


class AllProvidersFailedError(Exception):
    pass


def _call_with_fallback(messages, tools=None, max_tokens=1200):
    """
    Tries each provider in config.PROVIDERS in order. Returns the first
    successful response. Raises AllProvidersFailedError if all fail.
    """
    last_error = None
    for provider in config.PROVIDERS:
        if not provider["api_key"]:
            continue  # key not configured, skip silently
        try:
            client = OpenAI(api_key=provider["api_key"], base_url=provider["base_url"])
            kwargs = dict(
                model=provider["model"],
                messages=messages,
                temperature=0.3,
                max_tokens=max_tokens,
            )
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"
            response = client.chat.completions.create(**kwargs)
            return response, provider["name"]
        except (APIStatusError, APIConnectionError) as e:
            print(f"[llm_agent] provider '{provider['name']}' failed: {e}")
            last_error = e
            time.sleep(1.5)  # brief backoff before trying next provider
            continue
    raise AllProvidersFailedError(str(last_error) if last_error else "No providers configured")


def _history_path(chat_id: int) -> str:
    return os.path.join(config.DATA_DIR, f"chat_{chat_id}.json")


def load_history(chat_id: int) -> list[dict]:
    path = _history_path(chat_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_history(chat_id: int, history: list[dict]):
    trimmed = history[-(config.HISTORY_TURNS * 2):]
    with open(_history_path(chat_id), "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)


def clear_history(chat_id: int):
    path = _history_path(chat_id)
    if os.path.exists(path):
        os.remove(path)


def run(chat_id: int, user_message: str) -> tuple[str, list[dict]]:
    """
    Runs one full turn with an iterative search loop (up to MAX_SEARCH_ROUNDS).
    Returns (answer_text, sources_used).
    """
    history = load_history(chat_id)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})

    sources_used = []
    seen_domains = set()
    used_provider = None
    answer = None

    for round_num in range(config.MAX_SEARCH_ROUNDS):
        is_last_round = round_num == config.MAX_SEARCH_ROUNDS - 1
        tools = None if is_last_round else TOOLS  # force a final answer on the last round

        try:
            response, provider_name = _call_with_fallback(messages, tools=tools)
        except AllProvidersFailedError:
            answer = (
                "আজকের ফ্রি API কোটা সব প্রোভাইডারে শেষ হয়ে গেছে। "
                "কাল আবার চেষ্টা করুন, অথবা একটু পরে।"
            )
            return answer, sources_used

        used_provider = provider_name
        msg = response.choices[0].message

        if not msg.tool_calls:
            answer = (msg.content or "").strip()
            break

        # Model wants to search — execute it and feed results back
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ],
        })

        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments)
            queries = args.get("queries", [])[:3]
            sources = gather_sources(queries, exclude_domains=seen_domains)
            for s in sources:
                seen_domains.add(s["domain"])
            sources_used.extend(sources)

            tool_result_text = "\n\n---\n\n".join(
                f"SOURCE: {s['domain']}\nTITLE: {s['title']}\nCONTENT:\n{s['content']}"
                for s in sources
            ) or "No usable results found for these queries. Try different search terms."

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": tool_result_text,
            })

    if answer is None:
        # Ran out of rounds without a clean stop — force a final synthesis call
        try:
            response, used_provider = _call_with_fallback(messages, tools=None, max_tokens=1500)
            answer = (response.choices[0].message.content or "").strip()
        except AllProvidersFailedError:
            answer = "অনেক চেষ্টা করেও উত্তর তৈরি করা যায়নি। একটু পরে আবার চেষ্টা করুন।"

    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": answer})
    save_history(chat_id, history)

    return answer, sources_used
