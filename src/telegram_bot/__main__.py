"""Bot Telegram duyệt bản nháp của persona. Chạy: `uv run python -m src.telegram_bot`."""
import logging
import sys

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

from src.core.config import settings
from src.core.database import db_session
from src.persona_agent.approvals import ApprovalService
from src.publisher.service import PublisherService
from src.telegram_bot.logic import BotLogic, Buttons

logger = logging.getLogger("src.telegram_bot")

PUSH_INTERVAL_SECONDS = 15
EXPIRE_INTERVAL_SECONDS = 300


def _markup(buttons: Buttons | None) -> InlineKeyboardMarkup | None:
    if not buttons:
        return None
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data=data) for label, data in buttons]])


class PTBBot:
    def __init__(self, app: Application):
        self.app = app

    async def send(self, chat_id: int, text: str, buttons: Buttons | None = None) -> int:
        msg = await self.app.bot.send_message(chat_id=chat_id, text=text, reply_markup=_markup(buttons))
        return msg.message_id

    async def edit(self, chat_id: int, message_id: int, text: str, buttons: Buttons | None = None) -> None:
        await self.app.bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text,
                                             reply_markup=_markup(buttons))


def _approvals(db) -> ApprovalService:
    from datetime import datetime, timezone

    now = lambda: datetime.now(timezone.utc)  # noqa: E731
    return ApprovalService(db, PublisherService(db, now=now), now=now)


def build_application(token: str) -> Application:
    app = Application.builder().token(token).build()
    logic = BotLogic(PTBBot(app), admin_chat_ids=settings.TELEGRAM_ADMIN_CHAT_IDS,
                     session_factory=db_session, approval_factory=_approvals)

    async def on_callback(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        q = update.callback_query
        answer = await logic.on_callback(q.message.chat_id, q.data or "")
        await q.answer(answer[:200])

    async def on_text(update: Update, _: ContextTypes.DEFAULT_TYPE) -> None:
        reply = await logic.on_text(update.effective_chat.id, update.message.text or "")
        if reply:
            await update.message.reply_text(reply)

    async def on_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        command = (update.message.text or "").split()[0].lstrip("/").split("@")[0]
        await update.message.reply_text(await logic.on_command(update.effective_chat.id, command, context.args or []))

    async def push(_: ContextTypes.DEFAULT_TYPE) -> None:
        await logic.push_pending()
        await logic.sync_decided()

    async def expire(_: ContextTypes.DEFAULT_TYPE) -> None:
        await logic.expire_job()

    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(CommandHandler(["pause", "resume", "status"], on_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.job_queue.run_repeating(push, interval=PUSH_INTERVAL_SECONDS, first=1)
    app.job_queue.run_repeating(expire, interval=EXPIRE_INTERVAL_SECONDS, first=5)
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # URL của Bot API chứa token — không để thư viện log request.
    for name in ("httpx", "httpcore", "telegram"):
        logging.getLogger(name).setLevel(logging.WARNING)
    if settings.TELEGRAM_BOT_TOKEN is None or not settings.TELEGRAM_BOT_TOKEN.get_secret_value():
        logger.error("Thiếu TELEGRAM_BOT_TOKEN trong .env — không khởi động bot")
        sys.exit(1)
    if not settings.TELEGRAM_ADMIN_CHAT_IDS:
        logger.warning("TELEGRAM_ADMIN_CHAT_IDS trống — bot sẽ từ chối mọi người")
    build_application(settings.TELEGRAM_BOT_TOKEN.get_secret_value()).run_polling()


if __name__ == "__main__":
    main()
