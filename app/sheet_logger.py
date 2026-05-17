from datetime import datetime, timezone, timedelta
import gspread
from google.oauth2.service_account import Credentials

_SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
_WIB = timezone(timedelta(hours=7))


def log_to_sheet(sheet_id: str, creds_path: str, lat: float, lon: float,
                 frp: float, humidity: float, wind_speed: float, risk_level: str) -> None:
    creds = Credentials.from_service_account_file(creds_path, scopes=_SCOPES)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(sheet_id).sheet1
    now = datetime.now(_WIB).strftime("%Y-%m-%d %H:%M WIB")
    maps_link = f"https://maps.google.com/?q={lat},{lon}"
    sheet.append_row([now, lat, lon, frp, f"{humidity:.0f}%",
                      f"{wind_speed:.1f}", risk_level, maps_link])
