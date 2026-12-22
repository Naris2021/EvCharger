import os
import time
import requests
from supabase import create_client, Client

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
LONGDO_API_KEY = os.environ.get("LONGDO_API_KEY") or os.environ.get("LONGDO_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY in environment secrets.")

if not LONGDO_API_KEY:
    raise ValueError("Missing LONGDO_API_KEY in environment secrets.")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

ZONES = [
    ("กรุงเทพฯ ชั้นใน", 13.7563, 100.5018),
    ("กรุงเทพฯ ตะวันออก/บางนา", 13.6682, 100.6042),
    ("กรุงเทพฯ เหนือ/ดอนเมือง/รังสิต", 13.9892, 100.6177),
    ("นนทบุรี/ปทุมธานี", 13.8591, 100.5217),
    ("สมุทรปราการ/สุวรรณภูมิ", 13.6899, 100.7501),
    ("ชลบุรี/พัทยา", 12.9236, 100.8825),
    ("ระยอง/จันทบุรี", 12.6814, 101.2816),
    ("อยุธยา/สระบุรี", 14.3532, 100.5684),
    ("นครราชสีมา/ปากช่อง", 14.9799, 102.0978),
    ("ขอนแก่น/อุดรธานี", 16.4322, 102.8236),
    ("เชียงใหม่/ลำพูน", 18.7883, 98.9853),
    ("เชียงราย/ลำปาง", 19.9105, 99.8406),
    ("นครสวรรค์/พิษณุโลก", 15.7047, 100.1372),
    ("เพชรบุรี/หัวหิน/ประจวบฯ", 12.5684, 99.9577),
    ("ชุมพร/สุราษฎร์ธานี", 10.4930, 99.1800),
    ("ภูเก็ต/กระบี่", 7.8804, 98.3923),
    ("หาดใหญ่/สงขลา", 7.0084, 100.4747),
]

KEYWORDS = [
    "สถานีชาร์จรถไฟฟ้า",
    "EV Charger",
    "PEA VOLTA",
    "EV Station PluZ",
    "EleX",
    "EA Anywhere",
    "iGreen+",
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://map.longdo.com/",
    "Origin": "https://map.longdo.com",
    "Accept": "application/json, text/plain, */*",
}

def detect_provider(name: str) -> str:
    n = name.upper()
    if "PEA" in n or "VOLTA" in n:
        return "PEA VOLTA"
    if "PTT" in n or "PLUZ" in n or "ปตท" in n:
        return "PTT EV Station PluZ"
    if "ELEX" in n or "EGAT" in n or "กฟผ" in n:
        return "EleX by EGAT"
    if "EA" in n or "ANYWHERE" in n:
        return "EA Anywhere"
    if "IGREEN" in n:
        return "iGreen+"
    if "EVOLT" in n:
        return "EVolt"
    if "SHARGE" in n:
        return "SHARGE"
    if "TESLA" in n or "SUPERCHARGER" in n:
        return "Tesla Supercharger"
    return "อื่นๆ"

def estimate_kw(name: str) -> int:
    n = name.upper()
    if "SUPERCHARGER" in n or "250" in n:
        return 250
    if "180" in n:
        return 180
    if "160" in n:
        return 160
    if "150" in n:
        return 150
    if "120" in n:
        return 120
    if "60" in n:
        return 60
    if "50" in n:
        return 50
    if "AC" in n or "22KW" in n:
        return 22
    return 120

def fetch_longdo(keyword: str, lat: float, lon: float, debug_first: bool = False):
    endpoints = [
        "https://search.longdo.com/mapsearch/json/search",
        "https://search.longdo.com/smartsearch/json/search",
    ]
    for url in endpoints:
        params = {
            "keyword": keyword,
            "lat": lat,
            "lon": lon,
            "span": "100km",
            "limit": 100,
            "key": LONGDO_API_KEY,
        }
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
            text = resp.text.strip()
            if debug_first:
                print(f"   [DEBUG] {url} -> Status {resp.status_code} | Body: {text[:180]}")
            if resp.status_code == 200 and text.startswith("{"):
                data = resp.json()
                items = data.get("data", [])
                if items:
                    return items
        except Exception as e:
            if debug_first:
                print(f"   [DEBUG] Exception on {url}: {e}")
    return []

def main():
    seen = {}
    print("เริ่มดึงข้อมูลสถานีชาร์จ EV จาก Longdo Map ทั่วประเทศ...")

    for idx, (zone_name, lat, lon) in enumerate(ZONES):
        zone_added = 0
        for kw_idx, kw in enumerate(KEYWORDS):
            debug_flag = (idx == 0 and kw_idx == 0)
            items = fetch_longdo(kw, lat, lon, debug_first=debug_flag)
            for item in items:
                name = str(item.get("name", "")).strip()
                ilat = item.get("lat")
                ilon = item.get("lon")
                if not name or ilat is None or ilon is None:
                    continue
                ilat = float(ilat)
                ilon = float(ilon)
                dedup_key = f"{name.lower()}_{round(ilat, 4)}_{round(ilon, 4)}"
                if dedup_key not in seen:
                    seen[dedup_key] = {
                        "station_id": str(item.get("id") or dedup_key),
                        "name": name,
                        "provider": detect_provider(name),
                        "lat": ilat,
                        "lon": ilon,
                        "kw": estimate_kw(name),
                        "address": str(item.get("address", "")).strip(),
                        "source": "Longdo Map",
                    }
                    zone_added += 1
            time.sleep(0.4)
        print(f"- {zone_name}: พบเพิ่ม {zone_added} สถานี (สะสม {len(seen)})")

    records = list(seen.values())
    print(f"ดึงข้อมูลเสร็จสิ้น รวมทั้งหมด {len(records)} สถานี กำลังบันทึกลง Supabase...")

    if not records:
        print("ไม่พบข้อมูลสถานี กรุณาดูข้อความ [DEBUG] ด้านบนเพื่อตรวจสอบสาเหตุ")
        return

    batch_size = 100
    saved = 0
    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        try:
            supabase.table("ev_stations").upsert(batch, on_conflict="station_id").execute()
            saved += len(batch)
        except Exception as e:
            print(f"Upsert error at batch {i}: {e}")
            try:
                basic_batch = [
                    {
                        "name": r["name"],
                        "provider": r["provider"],
                        "lat": r["lat"],
                        "lon": r["lon"],
                        "kw": r["kw"],
                    }
                    for r in batch
                ]
                supabase.table("ev_stations").insert(basic_batch).execute()
                saved += len(basic_batch)
            except Exception as e2:
                print(f"Fallback insert error: {e2}")

    print(f"บันทึกเข้า Supabase สำเร็จทั้งหมด {saved} รายการ!")

if __name__ == "__main__":
    main()
