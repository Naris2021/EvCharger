import os
import requests

# ดึงค่าจาก GitHub Secrets หรือใส่ค่าตรงนี้ชั่วคราวเพื่อทดสอบ
LONGDO_API_KEY = os.environ.get("LONGDO_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

# พิกัดศูนย์กลาง อ.เมืองประจวบคีรีขันธ์ (ครอบคลุมอ่าวน้อย - เกาะหลัก - คลองวาฬ - ร่อนทอง)
CENTER_LAT = 11.8124
CENTER_LON = 99.7956
SPAN = "0.25,0.25"  # รัศมีครอบคลุมประมาณ 25-30 กม. รอบตัวเมืองประจวบฯ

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
    url = "https://longdo.com"

    for kw in KEYWORDS:
        params = {
            "keyword": kw,
            "lat": CENTER_LAT,
            "lon": CENTER_LON,
            "span": SPAN,
            "limit": 100,
            "key": LONGDO_API_KEY
        }
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code != 200:
            print(f"Error HTTP {resp.status_code} for keyword: {kw}")
            continue

        data = resp.json()
        if "error" in data:
            print(f"Longdo API Error: {data['error']}")
            break

        for item in data.get("data", []):
            name = str(item.get("name", "")).strip()
            lat = item.get("lat")
            lon = item.get("lon")
            ext_id = str(item.get("id", ""))

            # กรองเฉพาะหมุดที่เกี่ยวกับจุดชาร์จรถไฟฟ้า (ป้องกันติดปั๊มน้ำมันทั่วไปจากคำว่า PTT Station)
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

    return list(found.values())

def upsert_to_supabase(stations):
    if not stations:
        print("ไม่พบข้อมูลสถานีชาร์จใหม่ในโซนเมืองประจวบคีรีขันธ์")
        return

    endpoint = f"{SUPABASE_URL.rstrip('/')}/rest/v1/ev_stations"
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
    stations = fetch_prachuap_from_longdo()
    for s in stations:
        print(f"- {s['name']} ({s['lat']}, {s['lon']})")
    upsert_to_supabase(stations)
