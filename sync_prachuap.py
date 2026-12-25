import os
import time
import requests

LONGDO_API_KEY = os.environ.get("LONGDO_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

CENTER_LAT = 11.8124
CENTER_LON = 99.7956
SPAN = "0.25,0.25"

KEYWORDS = [
    "สถานีอัดประจุไฟฟ้า",
    "สถานีชาร์จประจุ",
    "สถานีชาร์จรถไฟฟ้า",
    "EV Station",
    "PTT Station",
    "PEA VOLTA",
    "EleX",
    "EA Anywhere"
]

def detect_provider(name):
    n = name.upper()
    if "PTT" in n or "PLUZ" in n:
        return "PTT EV Station PluZ"
    if "PEA" in n or "VOLTA" in n:
        return "PEA VOLTA"
    if "ELEX" in n or "EGAT" in n:
        return "EleX by EGAT"
    if "EA ANYWHERE" in n or "EA " in n:
        return "EA Anywhere"
    if "IGREEN" in n:
        return "iGreen+"
    return "Other / General"

def fetch_prachuap_from_longdo():
    found = {}
    url = "https://search.longdo.com/mapsearch/json/search"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://map.longdo.com/"
    }

    for kw in KEYWORDS:
        params = {
            "keyword": kw,
            "lat": CENTER_LAT,
            "lon": CENTER_LON,
            "span": SPAN,
            "limit": 100,
            "key": LONGDO_API_KEY
        }
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=12)
        except Exception as e:
            print(f"Request error for '{kw}': {e}")
            continue

        if resp.status_code != 200:
            print(f"Error HTTP {resp.status_code} for '{kw}': {resp.text[:150]}")
            continue

        if not resp.text or not resp.text.strip():
            print(f"Warning: Longdo ส่งค่าว่าง (Empty body) สำหรับ '{kw}' — โปรดตรวจสอบสิทธิ์ Referer/Domain ของ LONGDO_API_KEY ในเว็บ Longdo (ตั้งเป็น *)")
            continue

        try:
            data = resp.json()
        except Exception:
            print(f"Warning: ข้อมูลไม่ใช่ JSON สำหรับ '{kw}' -> {resp.text[:150]}")
            continue

        if "error" in data:
            print(f"Longdo API Error: {data['error']}")
            break

        items = data.get("data", [])
        print(f"Keyword '{kw}': พบ {len(items)} รายการ")

        for item in items:
            name = str(item.get("name", "")).strip()
            lat = item.get("lat")
            lon = item.get("lon")
            ext_id = str(item.get("id", ""))

            ev_hints = ["ชาร์จ", "อัดประจุ", "EV", "VOLTA", "PLUZ", "ELEX", "ANYWHERE"]
            if not any(h in name.upper() for h in ev_hints):
                continue

            if not name or lat is None or lon is None:
                continue

            unique_key = ext_id if ext_id else f"{lat:.5f}_{lon:.5f}"
            if unique_key not in found:
                is_ac = "AC" in name.upper() or "TYPE 2" in name.upper()
                found[unique_key] = {
                    "external_id": f"ld_{unique_key}",
                    "name": name,
                    "provider": detect_provider(name),
                    "lat": float(lat),
                    "lon": float(lon),
                    "charger_type": "AC Normal Charge" if is_ac else "DC Fast Charge",
                    "power_kw": 22 if is_ac else 120,
                    "connectors": "Type 2" if is_ac else "CCS2",
                    "province": "ประจวบคีรีขันธ์"
                }
        time.sleep(0.3)

    return list(found.values())

def upsert_to_supabase(stations):
    if not stations:
        print("ไม่พบข้อมูลสถานีชาร์จใหม่ในโซนเมืองประจวบคีรีขันธ์ (โปรดเช็กข้อความเตือนด้านบน)")
        return

    endpoint = f"{SUPABASE_URL.rstrip('/')}/rest/v1/ev_stations?on_conflict=external_id"
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }
    resp = requests.post(endpoint, headers=headers, json=stations, timeout=15)
    print(f"บันทึกข้อมูลลง Supabase สถานะ: {resp.status_code} ({len(stations)} สถานี)")
    if resp.status_code not in (200, 201):
        print("รายละเอียด:", resp.text)

if __name__ == "__main__":
    if not LONGDO_API_KEY or not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("กรุณาตั้งค่า Secrets: LONGDO_API_KEY, SUPABASE_URL, SUPABASE_KEY ใน GitHub ก่อนรัน")
    stations = fetch_prachuap_from_longdo()
    for s in stations:
        print(f"- {s['name']} ({s['lat']}, {s['lon']})")
    upsert_to_supabase(stations)
