import json
import os
import requests
from playwright.sync_api import sync_playwright

URL = os.environ["TARGET_URL"]
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
STATE_FILE = "cent_home_dates.json"


def notify_telegram(message: str) -> None:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    resp = requests.post(
        api_url,
        json={"chat_id": CHAT_ID, "text": message, "disable_web_page_preview": True},
        timeout=15,
    )
    print("TELEGRAM CEVAP:", resp.status_code, resp.text)


def get_cent_home_rows() -> list[str]:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(URL, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(3000)

        rows = page.locator("table tr").all_inner_texts()
        browser.close()

    # Sadece CEnT@HOME geçen satırları temizleyip filtrele
    filtered = []
    for row in rows:
        clean = " | ".join(line.strip() for line in row.splitlines() if line.strip())
        if "cent@home" in clean.lower() or "cent-s@home" in clean.lower():
            filtered.append(clean)

    return sorted(set(filtered))


def main() -> None:
    current_rows = get_cent_home_rows()

    previous_rows = []
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            previous_rows = json.load(f)

    # Yeni eklenen veya durumu değişen satırları bul
    new_or_changed = [r for r in current_rows if r not in previous_rows]

    # Sadece dolu olmayan (available) bir değişiklik varsa bildir
    interesting = [
        r for r in new_or_changed
        if "not longer available" not in r.lower() and "esauriti" not in r.lower()
    ]

    if previous_rows and interesting:
        text = "🚨 Yeni CEnT@HOME Kontenjanı / Değişiklik:\n\n" + "\n\n".join(interesting) + f"\n\n🔗 {URL}"
        notify_telegram(text)

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(current_rows, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
    notify_telegram("Test bildirimi: CEnT@HOME takip botu calisiyor!")
