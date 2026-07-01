"""
bot.py — Telegram bot entrypoint. Run this with: python bot.py
"""
import telebot
import config
import llm_agent

bot = telebot.TeleBot(config.TELEGRAM_BOT_TOKEN, parse_mode=None)

TELEGRAM_MAX_LEN = 4000  # leave headroom under the 4096 hard limit


def split_message(text: str) -> list[str]:
    """Split long text into Telegram-safe chunks, breaking on paragraph boundaries."""
    if len(text) <= TELEGRAM_MAX_LEN:
        return [text]
    chunks = []
    current = ""
    for para in text.split("\n\n"):
        if len(current) + len(para) + 2 > TELEGRAM_MAX_LEN:
            if current:
                chunks.append(current.strip())
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        chunks.append(current.strip())
    return chunks


def format_sources_footer(sources: list[dict]) -> str:
    if not sources:
        return ""
    lines = ["", "—" * 20, "Sources:"]
    for i, s in enumerate(sources, 1):
        lines.append(f"{i}. {s['domain']} — {s['url']}")
    return "\n".join(lines)


@bot.message_handler(commands=["start"])
def handle_start(message):
    bot.reply_to(
        message,
        "Online. Ask me anything — I'll search and analyze multiple sources "
        "before answering.\n\nCommands:\n/clear — wipe this chat's memory",
    )


@bot.message_handler(commands=["clear"])
def handle_clear(message):
    llm_agent.clear_history(message.chat.id)
    bot.reply_to(message, "Conversation memory cleared.")


@bot.message_handler(func=lambda m: True, content_types=["text"])
def handle_message(message):
    chat_id = message.chat.id
    bot.send_chat_action(chat_id, "typing")

    try:
        answer, sources = llm_agent.run(chat_id, message.text)
    except Exception as e:
        bot.reply_to(message, f"Something broke: {e}")
        return

    full_text = answer + format_sources_footer(sources)

    for chunk in split_message(full_text):
        bot.send_message(chat_id, chunk)


if __name__ == "__main__":
    print("Bot starting (long polling)...")
    bot.infinity_polling(timeout=30, long_polling_timeout=30)
