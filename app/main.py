import logging
import os
from apscheduler.schedulers.background import BackgroundScheduler

from app.scheduler import run_pipeline
from app.bot import build_application

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(name)s — %(message)s',
)
logger = logging.getLogger(__name__)


def _get_config() -> dict:
    return {
        'firms_api_key': os.environ['FIRMS_API_KEY'],
        'telegram_bot_token': os.environ['TELEGRAM_BOT_TOKEN'],
        'telegram_channel_id': os.environ['TELEGRAM_CHANNEL_ID'],
        'google_sheet_id': os.environ['GOOGLE_SHEET_ID'],
        'google_service_account_json': os.environ['GOOGLE_SERVICE_ACCOUNT_JSON'],
        'telegram_admin_id': int(os.environ['TELEGRAM_ADMIN_ID']),
        'db_path': os.path.join(
            os.environ.get('DATA_DIR', '/app/data'), 'karhutla.db'
        ),
    }


def main() -> None:
    config = _get_config()
    logger.info("Karhutla Detection System starting")

    state = {'last_run': None}

    run_pipeline(config, state)

    scheduler = BackgroundScheduler()
    scheduler.add_job(run_pipeline, 'interval', hours=1, args=[config, state])
    scheduler.start()
    logger.info("Scheduler started — pipeline runs every 1 hour")

    application = build_application(
        config['telegram_bot_token'],
        config['telegram_admin_id'],
        config['db_path'],
        state,
    )
    logger.info("Bot polling started — waiting for commands")
    try:
        application.run_polling()
    finally:
        scheduler.shutdown()


if __name__ == '__main__':
    main()
