import logging
import os
from apscheduler.schedulers.blocking import BlockingScheduler
from app.scheduler import run_pipeline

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
        'db_path': os.path.join(
            os.environ.get('DATA_DIR', '/app/data'), 'karhutla.db'
        ),
    }


def main() -> None:
    config = _get_config()
    logger.info("Karhutla Detection System starting")

    run_pipeline(config)  # run once immediately on startup

    scheduler = BlockingScheduler()
    scheduler.add_job(run_pipeline, 'interval', hours=1, args=[config])
    logger.info("Scheduler started — pipeline runs every 1 hour")
    scheduler.start()


if __name__ == '__main__':
    main()
