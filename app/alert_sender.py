import asyncio
from datetime import datetime, timezone, timedelta
from telegram import Bot
from telegram.constants import ParseMode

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
        f"🔥 <b>HOTSPOT TERDETEKSI</b>\n"
        f"<b>Lokasi</b>  : <i>{lat:.2f}°, {lon:.2f}° ({location_name})</i>\n"
        f"<b>FRP</b>     : {frp:.1f} MW\n"
        f"<b>Humidity</b>: {humidity:.0f}%\n"
        f"<b>Angin</b>   : {wind_speed:.1f} km/h\n"
        f"─────────────────────\n"
        f"<b>RISIKO  : {emoji} {risk_level}</b>\n"
        f"<b>Waktu</b>   : {now}\n"
        f"Sumber  : NASA FIRMS VIIRS\n"
        f"📍 {maps_url}\n\n"
        f"<i>⚠️ Deteksi berbasis satelit. Verifikasi lapangan tetap diperlukan.</i>"
    )


def send_methodology_note(bot_token: str, channel_id: str, count: int) -> None:
    text = (
        f"📡 <b>Tentang {count} deteksi di atas</b>\n\n"
        f"Titik api dideteksi satelit <b>VIIRS NASA</b> via sistem <b>FIRMS</b> "
        f"— 2 satelit aktif (Suomi-NPP &amp; NOAA-20) meliput Indonesia setiap "
        f"~6 jam dengan resolusi ~375m per piksel.\n\n"
        f"<b>Tingkat risiko</b> dihitung dari 3 faktor:\n"
        f"• 🔥 <b>FRP</b> (Fire Radiative Power) — energi panas yang dipancarkan api, diukur dalam <b>megawatt (MW)</b>\n"
        f"• 💧 <b>Kelembaban</b> — makin kering, makin mudah menyebar\n"
        f"• 💨 <b>Angin</b> — potensi perluasan api\n\n"
        f"<b>Panduan skala FRP</b> (berdasarkan data VIIRS NASA &amp; studi karhutla Indonesia):\n"
        f"• <b>&lt; 10 MW</b> — pembakaran kecil: ladang, semak, atau sisa pertanian\n"
        f"• <b>10–50 MW</b> — intensitas <b>tipikal kebakaran gambut Indonesia</b> <i>(rata-rata puncak karhutla 2015: ~44–46 MW)</i>\n"
        f"• <b>50–95 MW</b> — kebakaran gambut <b>berdampak tinggi</b>, kategori prioritas penanganan\n"
        f"• <b>&gt; 95 MW</b> — kebakaran ekstrem; ambang ini terlampaui pada kejadian karhutla parah\n"
        f"VIIRS dapat mendeteksi api sekecil <b>0.5 MW</b> — termasuk titik api yang sangat kecil sekalipun.\n\n"
        f"🟠 Channel ini hanya menampilkan hotspot dengan risiko <b>MEDIUM</b> dan <b>HIGH</b>. "
        f"Hotspot risiko rendah (<b>LOW</b>) tetap dicatat di database namun tidak dikirim ke sini "
        f"untuk mengurangi kebisingan notifikasi.\n\n"
        f"⏱ <b>Estimasi keterlambatan deteksi:</b>\n"
        f"Sejak api muncul → satelit mendeteksi → NASA memproses → alert masuk channel "
        f"membutuhkan <b>~4–10 jam</b> (tergantung kapan satelit terakhir melintas).\n\n"
        f"<i>Sistem ini bukan pemantauan real-time. Verifikasi lapangan tetap diperlukan.</i>"
    )
    asyncio.run(_send_text(bot_token, channel_id, text))


async def _send(bot_token: str, channel_id: str, text: str,
                lat: float, lon: float) -> None:
    async with Bot(token=bot_token) as bot:
        await bot.send_message(chat_id=channel_id, text=text, parse_mode=ParseMode.HTML)
        await bot.send_location(chat_id=channel_id, latitude=lat, longitude=lon)


async def _send_text(bot_token: str, channel_id: str, text: str) -> None:
    async with Bot(token=bot_token) as bot:
        await bot.send_message(chat_id=channel_id, text=text, parse_mode=ParseMode.HTML)
