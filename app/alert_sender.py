import asyncio
from datetime import datetime, timezone, timedelta
from telegram import Bot

WIB = timezone(timedelta(hours=7))

RISK_EMOJI = {'LOW': '🟡', 'MEDIUM': '🟠', 'HIGH': '🔴'}


def send_alert(bot_token: str, channel_id: str, lat: float, lon: float,
               frp: float, humidity: float, wind_speed: float, risk_level: str,
               location_name: str = 'Indonesia') -> None:
    text = _format_message(lat, lon, frp, humidity, wind_speed, risk_level, location_name)
    asyncio.run(_send(bot_token, channel_id, text, lat, lon))


def _format_message(lat: float, lon: float, frp: float, humidity: float,
                    wind_speed: float, risk_level: str,
                    location_name: str = 'Indonesia') -> str:
    emoji = RISK_EMOJI[risk_level]
    now = datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB")
    maps_url = f"https://maps.google.com/?q={lat},{lon}"
    return (
        f"🔥 HOTSPOT TERDETEKSI\n"
        f"Lokasi  : {lat:.2f}°, {lon:.2f}° ({location_name})\n"
        f"FRP     : {frp:.1f} MW\n"
        f"Humidity: {humidity:.0f}%\n"
        f"Angin   : {wind_speed:.1f} km/h\n"
        f"─────────────────────\n"
        f"RISIKO  : {emoji} {risk_level}\n"
        f"Waktu   : {now}\n"
        f"Sumber  : NASA FIRMS VIIRS\n"
        f"📍 {maps_url}\n\n"
        f"⚠️ Deteksi berbasis satelit. Verifikasi lapangan tetap diperlukan."
    )


async def _send(bot_token: str, channel_id: str, text: str,
                lat: float, lon: float) -> None:
    async with Bot(token=bot_token) as bot:
        await bot.send_message(chat_id=channel_id, text=text)
        await bot.send_location(chat_id=channel_id, latitude=lat, longitude=lon)
