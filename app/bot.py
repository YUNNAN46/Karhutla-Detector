import html
import logging
import sqlite3
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode

from app.database import get_health_stats, get_recent_hotspots

WIB = timezone(timedelta(hours=7))
RISK_EMOJI = {'LOW': '🟡', 'MEDIUM': '🟠', 'HIGH': '🔴'}
logger = logging.getLogger(__name__)


def _is_admin(update: Update, admin_id: int) -> bool:
    user = update.effective_user
    return user is not None and user.id == admin_id


async def health_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    admin_id = context.bot_data['admin_id']
    if not _is_admin(update, admin_id):
        await update.message.reply_text("⛔ Unauthorized.")
        return

    db_path = context.bot_data['db_path']
    state = context.bot_data['state']

    try:
        conn = sqlite3.connect(db_path)
        try:
            stats = get_health_stats(conn)
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"DB error in /health: {e}")
        await update.message.reply_text("⚠️ Gagal membaca database.")
        return

    last_run = state.get('last_run')
    if last_run:
        last_run_str = last_run.astimezone(WIB).strftime('%Y-%m-%d %H:%M WIB')
    else:
        last_run_str = 'Belum jalan'

    text = (
        f"✅ <b>System Health</b>\n\n"
        f"⏱ Last pipeline         : {last_run_str}\n"
        f"📊 Hotspot hari ini      : {stats['total_today']}\n"
        f"🔥 Dalam 6 jam terakhir  : {stats['count_6h']}\n"
        f"⚙️ Scheduler             : Running"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.HTML)


async def recent_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    admin_id = context.bot_data['admin_id']
    if not _is_admin(update, admin_id):
        await update.message.reply_text("⛔ Unauthorized.")
        return

    db_path = context.bot_data['db_path']

    try:
        conn = sqlite3.connect(db_path)
        try:
            hotspots = get_recent_hotspots(conn)
        finally:
            conn.close()
    except Exception as e:
        logger.error(f"DB error in /recent: {e}")
        await update.message.reply_text("⚠️ Gagal membaca database.")
        return

    if not hotspots:
        await update.message.reply_text("Tidak ada hotspot dalam 6 jam terakhir.")
        return

    lines = [f"📋 <b>Hotspot dalam 6 jam terakhir ({len(hotspots)} titik)</b>\n"]
    for i, h in enumerate(hotspots, 1):
        emoji = RISK_EMOJI.get(h['risk_level'], '❓')
        loc = html.escape(h['location_name']) if h['location_name'] else f"{h['lat']:.2f}°, {h['lon']:.2f}°"
        alerted_wib = datetime.fromisoformat(h['alerted_at']).astimezone(WIB).strftime('%H:%M WIB')
        maps_url = f"https://maps.google.com/?q={h['lat']},{h['lon']}"
        lines.append(f"{i}. {emoji} {h['risk_level']} — {loc} — {alerted_wib}\n📍 {maps_url}")

    await update.message.reply_text('\n'.join(lines), parse_mode=ParseMode.HTML)


def build_application(bot_token: str, admin_id: int, db_path: str, state: dict) -> Application:
    app = Application.builder().token(bot_token).build()
    app.bot_data['admin_id'] = admin_id
    app.bot_data['db_path'] = db_path
    app.bot_data['state'] = state
    app.add_handler(CommandHandler('health', health_handler))
    app.add_handler(CommandHandler('recent', recent_handler))
    return app
