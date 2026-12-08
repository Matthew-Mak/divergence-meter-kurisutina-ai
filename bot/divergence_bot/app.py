"""Telegram wiring (python-telegram-bot, long polling)."""
from __future__ import annotations

import logging

from telegram import LinkPreviewOptions, Update
from telegram.constants import ParseMode
from telegram.ext import (Application, CommandHandler, ContextTypes, Defaults, MessageHandler,
                          filters)

from . import replies
from .config import Settings
from .contract import Predictor
from .service import analyze

log = logging.getLogger("divergence_bot")


def build_application(settings: Settings, predictor: Predictor) -> Application:
    defaults = Defaults(parse_mode=ParseMode.HTML,
                        link_preview_options=LinkPreviewOptions(is_disabled=True))
    app = Application.builder().token(settings.token).defaults(defaults).build()

    async def on_start(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(replies.start(predictor))

    async def on_help(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(replies.help_text(settings.max_chars))

    async def on_about(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(replies.about(predictor))

    async def on_text(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.effective_message
        reply = await analyze(message.text, predictor, settings.max_chars,
                              settings.predict_timeout)
        await message.reply_text(reply)

    async def on_unknown_command(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(replies.UNKNOWN_COMMAND)

    async def on_not_text(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        await update.effective_message.reply_text(replies.NOT_TEXT)

    async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        # Log only the error type: tracebacks from handlers could include message text.
        log.error("handler error: %s", type(context.error).__name__)

    only_new = filters.UpdateType.MESSAGE  # ignore edited messages and channel posts
    app.add_handler(CommandHandler("start", on_start, filters=only_new))
    app.add_handler(CommandHandler("help", on_help, filters=only_new))
    app.add_handler(CommandHandler("about", on_about, filters=only_new))
    app.add_handler(MessageHandler(only_new & filters.COMMAND, on_unknown_command))
    app.add_handler(MessageHandler(only_new & filters.TEXT, on_text))
    app.add_handler(MessageHandler(only_new & ~filters.TEXT, on_not_text))
    app.add_error_handler(on_error)
    return app
