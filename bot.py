import os
import html
import logging
from urllib.parse import quote

import httpx
from langdetect import detect, LangDetectException
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes,
    MessageHandler, filters,
)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("linguabot")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
MYMEMORY_EMAIL = os.getenv("MYMEMORY_EMAIL", "").strip()

# Common languages supported by MyMemory. Codes are standard language codes.
LANGUAGES = [
    ("Arabic", "ar"), ("Bengali", "bn"), ("Chinese (Simplified)", "zh-CN"),
    ("Chinese (Traditional)", "zh-TW"), ("Czech", "cs"), ("Danish", "da"),
    ("Dutch", "nl"), ("English", "en"), ("Finnish", "fi"), ("French", "fr"),
    ("German", "de"), ("Greek", "el"), ("Hausa", "ha"), ("Hebrew", "he"),
    ("Hindi", "hi"), ("Hungarian", "hu"), ("Indonesian", "id"),
    ("Italian", "it"), ("Japanese", "ja"), ("Korean", "ko"),
    ("Malay", "ms"), ("Norwegian", "no"), ("Persian", "fa"),
    ("Polish", "pl"), ("Portuguese", "pt"), ("Romanian", "ro"),
    ("Russian", "ru"), ("Spanish", "es"), ("Swahili", "sw"),
    ("Swedish", "sv"), ("Thai", "th"), ("Turkish", "tr"),
    ("Ukrainian", "uk"), ("Urdu", "ur"), ("Vietnamese", "vi"),
    ("Yoruba", "yo"),
]
LANG_BY_CODE = {code: name for name, code in LANGUAGES}
PAGE_SIZE = 12
MAX_CHARS = 500  # Conservative limit for the free, unauthenticated MyMemory tier.


def language_keyboard(kind: str, page: int = 0) -> InlineKeyboardMarkup:
    start = page * PAGE_SIZE
    subset = LANGUAGES[start:start + PAGE_SIZE]
    rows = []
    for i in range(0, len(subset), 3):
        rows.append([
            InlineKeyboardButton(
                name, callback_data=f"lang:{kind}:{code}"
            )
            for name, code in subset[i:i + 3]
        ])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("‹ Previous", callback_data=f"page:{kind}:{page-1}"))
    if start + PAGE_SIZE < len(LANGUAGES):
        nav.append(InlineKeyboardButton("Next ›", callback_data=f"page:{kind}:{page+1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton("Cancel", callback_data="cancel")])
    return InlineKeyboardMarkup(rows)


async def translate_text(text: str, source: str, target: str) -> str:
    params = {
        "q": text,
        "langpair": f"{source}|{target}",
    }
    if MYMEMORY_EMAIL:
        params["de"] = MYMEMORY_EMAIL

    async with httpx.AsyncClient(timeout=25) as client:
        response = await client.get(
            "https://api.mymemory.translated.net/get",
            params=params,
        )
        response.raise_for_status()
        data = response.json()

    translated = data.get("responseData", {}).get("translatedText")
    status = data.get("responseStatus")
    if not translated or status not in (200, "200"):
        detail = data.get("responseDetails") or "The translation service did not return a result."
        raise RuntimeError(str(detail))
    return html.unescape(translated)


def detect_language(text: str) -> str:
    try:
        code = detect(text)
    except LangDetectException as exc:
        raise ValueError("I couldn't identify the language. Try a longer sentence or set it with /from.") from exc

    # Map common detector output to MyMemory's language codes.
    aliases = {"zh-cn": "zh-CN", "zh-tw": "zh-TW"}
    code = aliases.get(code.lower(), code.lower())
    if code not in LANG_BY_CODE:
        raise ValueError(
            f"I detected `{code}`, but that language isn't in my current language list. "
            "Set the source manually with /from."
        )
    return code


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data.clear()
    await update.message.reply_text(
        "🌍 Welcome to LinguaBot!\n\n"
        "Send me any text and I'll detect its language. Choose a target language "
        "when prompted, and I'll translate it here in the chat.\n\n"
        "Commands:\n"
        "/to — choose the language to translate into\n"
        "/from — choose the source language manually\n"
        "/from auto — turn automatic detection back on\n"
        "/help — see how to use LinguaBot\n\n"
        "Your translation history is not saved."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "How to use LinguaBot\n\n"
        "1. Send or paste a message.\n"
        "2. LinguaBot detects its language automatically.\n"
        "3. Choose a target language with /to.\n"
        "4. The translation appears in this chat.\n\n"
        "Use /from to manually choose the source language, or /from auto "
        "to switch back to automatic detection. Use /to any time to change "
        "your target language.\n\n"
        "Free translation services have usage limits and may occasionally "
        "return imperfect translations. Avoid sending private or sensitive text."
    )


async def to_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Choose the language you want to translate into:",
        reply_markup=language_keyboard("to"),
    )


async def from_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.args and context.args[0].lower() == "auto":
        context.user_data.pop("source_lang", None)
        await update.message.reply_text("Source language set to automatic detection.")
        return
    await update.message.reply_text(
        "Choose the source language, or send /from auto for automatic detection:",
        reply_markup=language_keyboard("from"),
    )


async def languages_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    names = ", ".join(name for name, _ in LANGUAGES)
    await update.message.reply_text("Languages currently listed:\n" + names)


async def translate_in_chat(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
) -> None:
    if len(text) > MAX_CHARS:
        await update.message.reply_text(
            f"That message is {len(text)} characters. The free translation service "
            f"currently works best with messages up to {MAX_CHARS} characters. "
            "Please split it into shorter parts."
        )
        return

    source = context.user_data.get("source_lang")
    detected_code = source
    if not detected_code:
        try:
            detected_code = detect_language(text)
        except ValueError as exc:
            await update.message.reply_text(str(exc))
            return

    target = context.user_data.get("target_lang")
    if not target:
        context.user_data["pending_text"] = text
        context.user_data["pending_detected"] = detected_code
        source_name = LANG_BY_CODE.get(detected_code, detected_code)
        await update.message.reply_text(
            f"Detected language: {source_name}\n\n"
            "Now choose the language you want to translate into:",
            reply_markup=language_keyboard("to"),
        )
        return

    if detected_code == target:
        await update.message.reply_text(
            f"The text is already in {LANG_BY_CODE[target]}. Choose another target with /to."
        )
        return

    await update.message.reply_text("Translating…")
    try:
        result = await translate_text(text, detected_code, target)
    except Exception:
        logger.exception("Translation request failed")
        await update.message.reply_text(
            "Sorry, the translation service is unavailable right now. Please try again shortly."
        )
        return

    source_name = LANG_BY_CODE.get(detected_code, detected_code)
    target_name = LANG_BY_CODE.get(target, target)
    await update.message.reply_text(
        f"🌐 {source_name} → {target_name}\n\n{result}\n\n"
        "Use /to to change your target language.",
    )


async def text_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text.strip()
    if not text:
        return
    await translate_in_chat(update, context, text)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data == "cancel":
        await query.edit_message_text("Selection cancelled.")
        return

    if data.startswith("page:"):
        _, kind, page = data.split(":")
        prompt = "Choose a target language:" if kind == "to" else "Choose a source language:"
        await query.edit_message_text(
            prompt,
            reply_markup=language_keyboard(kind, int(page)),
        )
        return

    if data.startswith("lang:"):
        _, kind, code = data.split(":")
        if code not in LANG_BY_CODE:
            await query.edit_message_text("That language selection is not available.")
            return

        if kind == "to":
            context.user_data["target_lang"] = code
            await query.edit_message_text(
                f"Target language set to {LANG_BY_CODE[code]}."
            )
            pending = context.user_data.pop("pending_text", None)
            detected = context.user_data.pop("pending_detected", None)
            if pending:
                if detected == code:
                    await query.message.reply_text(
                        f"The text is already in {LANG_BY_CODE[code]}. Send another message "
                        "or choose a different target with /to."
                    )
                else:
                    try:
                        result = await translate_text(pending, detected, code)
                        await query.message.reply_text(
                            f"🌐 {LANG_BY_CODE.get(detected, detected)} → {LANG_BY_CODE[code]}\n\n{result}"
                        )
                    except Exception:
                        logger.exception("Translation request failed after language selection")
                        await query.message.reply_text(
                            "Sorry, I couldn't translate that just now. Please send the text again."
                        )
        elif kind == "from":
            context.user_data["source_lang"] = code
            await query.edit_message_text(
                f"Source language set to {LANG_BY_CODE[code]}. "
                "Send your text when you're ready."
            )
        return


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Unhandled bot error", exc_info=context.error)


def main() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing. Copy .env.example to .env and add your bot token."
        )

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("to", to_command))
    app.add_handler(CommandHandler("from", from_command))
    app.add_handler(CommandHandler("languages", languages_command))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_message))
    app.add_error_handler(error_handler)

    logger.info("LinguaBot is starting…")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
