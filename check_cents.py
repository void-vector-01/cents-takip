from datetime import datetime
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
import requests

URL = os.environ["TARGET_URL"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
STATE_FILE = Path("cent_home_dates.json")

STATUS_MAP = {
    "disponibile": "Available",
    "posti disponibili": "Available",
    "posto disponibile": "Available",
    "esaurito": "Full",
    "posti esauriti": "Full",
    "non disponibile": "Unavailable",
    "iscrizioni concluse": "Bookings Closed",
    "chiuso": "Closed",
    "aperto": "Open",
}


def translate_status(stato: str) -> str:
    cleaned = " ".join(stato.split())
    return STATUS_MAP.get(cleaned.lower(), cleaned)


def is_future_or_today(date_str: str) -> bool:
    try:
        test_date = datetime.strptime(date_str.strip(), "%d/%m/%Y").date()
        today_it = datetime.now(ZoneInfo("Europe/Rome")).date()
        return test_date > today_it
    except ValueError:
        return True


def notify_telegram(message: str) -> None:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(
        api_url,
        json={
            "chat_id": CHAT_ID,
            "text": message,
            "disable_web_page_preview": True,
        },
        timeout=15,
    )


def fetch_cent_casa_rows() -> list[dict[str, str]]:
    resp = requests.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    rows: list[dict[str, str]] = []
    for tr in soup.select("table tr"):
        cols = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        if len(cols) >= 8 and "CASA" in cols[0].upper():
            data_test = cols[7]
            if not is_future_or_today(data_test):
                continue
            rows.append(
                {
                    "modalita": cols[0],
                    "universita": cols[1],
                    "regione": cols[2],
                    "citta": cols[3],
                    "fine_iscrizioni": cols[4],
                    "posti": cols[5],
                    "stato": cols[6],
                    "data_test": data_test,
                }
            )
    return rows


def main() -> None:
    current = fetch_cent_casa_rows()
    previous = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else []

    if current != previous:
        STATE_FILE.write_text(
            json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        lines = ["CEnT@HOME Değişiklik Algılandı:"]
        for item in current[:15]:
            status_en = translate_status(item["stato"])
            lines.append(
                f"- {item['data_test']} | {item['universita']} - {status_en}"
            )
        notify_telegram("\n".join(lines))
        print(f"Güncellendi. Kayıt sayısı: {len(current)}")
    else:
        print(f"Değişiklik yok. Kayıt sayısı: {len(current)}")
        now_tr = datetime.now(ZoneInfo("Europe/Istanbul"))
        if now_tr.hour == 9 and now_tr.minute < 5:
            notify_telegram(
                f"CEnT@HOME Monitor Aktif ({now_tr.strftime('%d.%m.%Y %H:%M')} TR) — "
                f"Takip edilen kayıt sayısı: {len(current)}"
            )


if __name__ == "__main__":
    main()