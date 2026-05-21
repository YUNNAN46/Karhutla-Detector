import logging
import time
from datetime import datetime, timezone

from app.database import init_db, save_hotspot
from app.fetcher import fetch_hotspots
from app.filter import filter_hotspots
from app.deduplicator import is_duplicate
from app.risk_scorer import get_weather, calculate_risk
from app.alert_sender import send_alert, send_methodology_note
from app.sheet_logger import log_to_sheet
from app.geocoder import get_location_name
from app.land_checker import is_on_land

logger = logging.getLogger(__name__)


def run_pipeline(config: dict, state: dict) -> None:
    conn = init_db(config['db_path'])
    try:
        try:
            hotspots = fetch_hotspots(config['firms_api_key'])
            hotspots = filter_hotspots(hotspots)
        except Exception as e:
            logger.error(f"Failed to fetch hotspots: {e}")
            return
        logger.info(f"Fetched {len(hotspots)} valid hotspots after filtering")

        alerted = 0
        for hotspot in hotspots:
            lat = hotspot['latitude']
            lon = hotspot['longitude']

            if is_duplicate(conn, lat, lon):
                continue

            try:
                weather = get_weather(lat, lon)
            except Exception as e:
                logger.warning(f"Weather fetch failed for ({lat},{lon}): {e} — using neutral fallback")
                weather = {'humidity': 50.0, 'wind_speed': 10.0}

            risk = calculate_risk(hotspot['frp'], weather['humidity'], weather['wind_speed'])
            alerted_at = datetime.now(timezone.utc).isoformat()

            if is_on_land(lat, lon):
                location_name = get_location_name(lat, lon)
            else:
                location_name = "Perairan - Kemungkinan gas flare atau kapal laut"

            save_hotspot(conn, lat, lon, hotspot['frp'], hotspot['confidence'],
                         risk, hotspot['acq_date'], alerted_at, location_name)

            try:
                log_to_sheet(
                    config['google_sheet_id'],
                    config['google_service_account_json'],
                    lat, lon, hotspot['frp'],
                    weather['humidity'], weather['wind_speed'], risk,
                )
            except Exception as e:
                logger.warning(f"Sheet logging failed: {repr(e)}")

            if risk == 'LOW':
                logger.info(f"Skipped Telegram alert for ({lat:.2f}, {lon:.2f}) risk=LOW")
                continue

            try:
                send_alert(
                    config['telegram_bot_token'],
                    config['telegram_channel_id'],
                    lat, lon, hotspot['frp'],
                    weather['humidity'], weather['wind_speed'], risk,
                    location_name,
                )
            except Exception as e:
                logger.warning(f"Telegram alert failed for ({lat:.2f},{lon:.2f}): {e}")

            time.sleep(2)

            logger.info(f"Alerted hotspot ({lat:.2f}, {lon:.2f}) risk={risk}")
            alerted += 1

        if alerted > 0:
            try:
                send_methodology_note(
                    config['telegram_bot_token'],
                    config['telegram_channel_id'],
                    alerted,
                )
            except Exception as e:
                logger.warning(f"Methodology note failed: {e}")

        state['last_run'] = datetime.now(timezone.utc)
        logger.info(f"Pipeline complete — {alerted} new hotspot(s) alerted")
    finally:
        conn.close()
