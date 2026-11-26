import os
import sys
import requests
from datetime import datetime
from zoneinfo import ZoneInfo
from deep_translator import GoogleTranslator

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
MODE = sys.argv[1] if len(sys.argv) > 1 else "daily"

FF_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
TZ_IST = ZoneInfo("Europe/Istanbul")

GUNLER = {
    0: "Pazartesi", 1: "Salı", 2: "Çarşamba",
    3: "Perşembe", 4: "Cuma", 5: "Cumartesi", 6: "Pazar",
}

# Sık gelen USD verileri için doğru finansal Türkçe sözlüğü
SOZLUK = {
    "Non-Farm Employment Change": "Tarım Dışı İstihdam (NFP)",
    "Unemployment Rate": "İşsizlik Oranı",
    "Average Hourly Earnings m/m": "Ortalama Saatlik Kazançlar (Aylık)",
    "CPI m/m": "TÜFE (Aylık)",
    "CPI y/y": "TÜFE (Yıllık)",
    "Core CPI m/m": "Çekirdek TÜFE (Aylık)",
    "PPI m/m": "ÜFE (Aylık)",
    "Core PPI m/m": "Çekirdek ÜFE (Aylık)",
    "Core PCE Price Index m/m": "Çekirdek PCE Fiyat Endeksi (Aylık)",
    "Federal Funds Rate": "Fed Faiz Kararı",
    "FOMC Statement": "FOMC Karar Metni",
    "FOMC Press Conference": "FOMC Basın Toplantısı",
    "FOMC Economic Projections": "FOMC Ekonomik Projeksiyonları",
    "FOMC Meeting Minutes": "FOMC Toplantı Tutanakları",
    "Fed Chair Powell Speaks": "Fed Başkanı Powell'ın Konuşması",
    "Fed Chair Powell Testifies": "Fed Başkanı Powell'ın Sunumu",
    "Retail Sales m/m": "Perakende Satışlar (Aylık)",
    "Core Retail Sales m/m": "Çekirdek Perakende Satışlar (Aylık)",
    "Unemployment Claims": "İşsizlik Haklarından Yararlanma Başvuruları",
    "ADP Non-Farm Employment Change": "ADP Tarım Dışı İstihdam",
    "ISM Manufacturing PMI": "ISM İmalat PMI",
    "ISM Services PMI": "ISM Hizmet PMI",
    "Flash Manufacturing PMI": "Öncü İmalat PMI",
    "Flash Services PMI": "Öncü Hizmet PMI",
    "Advance GDP q/q": "Öncü GSYH (Çeyreklik)",
    "Prelim GDP q/q": "GSYH - 2. Okuma (Çeyreklik)",
    "Final GDP q/q": "Nihai GSYH (Çeyreklik)",
    "JOLTS Job Openings": "JOLTS İş İmkanları",
    "CB Consumer Confidence": "CB Tüketici Güveni",
    "Prelim UoM Consumer Sentiment": "Michigan Tüketici Güveni (Öncü)",
    "Bank Holiday": "ABD Banka Tatili",
}

def cevir(baslik):
    if baslik in SOZLUK:
        return SOZLUK[baslik]
    try:
        return GoogleTranslator(source="en", target="tr").translate(baslik)
    except Exception:
        return baslik

def get_usd_events():
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(FF_URL, headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    events = []
    for item in data:
        if item.get("country") == "USD" and item.get("impact") in ("High", "Holiday"):
            dt_ist = datetime.fromisoformat(item["date"]).astimezone(TZ_IST)
            events.append({
                "title": cevir(item["title"]),
                "impact": item["impact"],
                "dt": dt_ist,
                "forecast": item.get("forecast", ""),
                "previous": item.get("previous", ""),
            })
    return sorted(events, key=lambda x: x["dt"])

def format_event(ev):
    if ev["impact"] == "Holiday":
        return f"🏦 <b>Tüm Gün</b> | {ev['title']}"

    saat = ev["dt"].strftime("%H:%M")
    detaylar = []
    if ev["forecast"]:
        detaylar.append(f"Beklenti: {ev['forecast']}")
    if ev["previous"]:
        detaylar.append(f"Önceki: {ev['previous']}")

    detay_str = f"\n   <i>{' | '.join(detaylar)}</i>" if detaylar else ""
    return f"🔴 <b>{saat}</b> | {ev['title']}{detay_str}"

def build_weekly_message(events):
    if not events:
        return "📅 <b>HAFTALIK USD EKONOMİK TAKVİMİ</b>\n\nBu hafta USD için yüksek etkili veri veya banka tatili bulunmuyor."

    lines = ["📅 <b>HAFTALIK USD EKONOMİK TAKVİMİ (TSİ)</b>\n"]
    grouped = {}
    for ev in events:
        grouped.setdefault(ev["dt"].date(), []).append(ev)

    for date_key, day_events in grouped.items():
        gun_adi = GUNLER[date_key.weekday()]
        tarih_str = date_key.strftime("%d.%m.%Y")
        lines.append(f"<b>📌 {tarih_str} {gun_adi}</b>")
        for ev in day_events:
            lines.append(format_event(ev))
        lines.append("")

    return "\n".join(lines)

def build_daily_message(events):
    today = datetime.now(TZ_IST).date()
    today_events = [ev for ev in events if ev["dt"].date() == today]

    if not today_events:
        return None  # Bugün kritik veri yoksa mesaj göndermez

    gun_adi = GUNLER[today.weekday()]
    tarih_str = today.strftime("%d.%m.%Y")
    lines = [f"🔔 <b>GÜNÜN USD HABERLERİ — {tarih_str} {gun_adi} (TSİ)</b>\n"]
    for ev in today_events:
        lines.append(format_event(ev))

    return "\n".join(lines)

def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    resp = requests.post(url, json=payload, timeout=15)
    resp.raise_for_status()

if __name__ == "__main__":
    events = get_usd_events()
    msg = build_weekly_message(events) if MODE == "weekly" else build_daily_message(events)
    if msg:
        send_telegram(msg)
