import os
import time
import math
import requests
import pandas as pd

DB_FILE = "ev_stations_th.csv"
PROGRESS_FILE = "sync_progress.txt"

THAILAND_GRID = [
    ("กรุงเทพฯ และปริมณฑล", 13.7563, 100.5018),
    ("สมุทรสงคราม / เพชรบุรี", 13.1119, 99.9447),
    ("หัวหิน / ประจวบคีรีขันธ์", 12.1500, 99.8500),
    ("บางสะพาน / ชุมพร / ปะทิว", 10.6500, 99.2500),
    ("สุราษฎร์ธานี / นครศรีธรรมราช", 8.8000, 99.5000),
    ("ภูเก็ต / พังงา / กระบี่", 8.1000, 98.6000),
    ("หาดใหญ่ / สงขลา / ตรัง", 7.2000, 100.2000),
    ("ชลบุรี / พัทยา / ระยอง", 12.9236, 101.0000),
    ("จันทบุรี / ตราด", 12.6112, 102.1039),
    ("อยุธยา / สระบุรี / ลพบุรี", 14.5289, 100.9101),
    ("นครราชสีมา / ปากช่อง", 14.8500, 101.8000),
    ("ขอนแก่น / มหาสารคาม", 16.4322, 102.8236),
    ("อุดรธานี / หนองคาย", 17.4138, 102.7872),
    ("อุบลราชธานี / ศรีสะเกษ", 15.2287, 104.8564),
    ("นครสวรรค์ / พิษณุโลก", 16.2000, 100.2000),
    ("ลำปาง / เชียงใหม่ / เชียงราย", 18.7883, 98.9853),
]

def detect_provider(station_name: str) -> str:
    lower = station_name.lower()
    if "pea" in lower or "volta" in lower:
        return "PEA VOLTA"
    if "ptt" in lower or "pluz" in lower:
        return "PTT EV Station PluZ"
    if "egat" in lower or "elex" in lower:
        return "EleX by EGAT"
    if "igreen" in lower or "หัวหิน 52" in lower:
        return "iGreen+ (เช่น บ้านชาร์จหัวหิน 52)"
    if "ea" in lower or "anywhere" in lower:
        return "EA Anywhere"
    return "PEA VOLTA"

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def load_existing_db() -> list:
    if os.path.exists(DB_FILE):
        try:
            return pd.read_csv(DB_FILE).to_dict(orient="records")
        except Exception:
            return []
    return []

def save_db(records: list):
    if records:
        pd.DataFrame(records).to_csv(DB_FILE, index=False, encoding="utf-8-sig")

def get_last_index() -> int:
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
                idx = int(f.read().strip())
                return idx if idx < len(THAILAND_GRID) else 0
        except Exception:
            return 0
    return 0

def save_last_index(idx: int):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        f.write(str(idx))

def fetch_zone(lat: float, lon: float, radius_km: float = 85.0, ocm_key: str = ""):
    url = "https://api.openchargemap.io/v3/poi/"
    params = {
        "output": "json",
        "latitude": lat,
        "longitude": lon,
        "distance": radius_km,
        "distanceunit": "KM",
        "maxresults": 100,
        "compact": True,
        "verbose": False,
    }
    headers = {"User-Agent": "EVThailandIncrementalSync/1.0"}
    if ocm_key.strip():
        headers["X-API-Key"] = ocm_key.strip()

    resp = requests.get(url, params=params, headers=headers, timeout=15)
    resp.raise_for_status()
    results = []
    for item in resp.json():
        addr = item.get("AddressInfo", {})
        s_lat, s_lon = addr.get("Latitude"), addr.get("Longitude")
        if s_lat is None or s_lon is None:
            continue
        title = str(addr.get("Title", "EV Charger")).strip()
        conns = item.get("Connections", [])
        max_kw = max([c.get("PowerKW") or 50 for c in conns]) if conns else 50
        results.append({
            "name": title,
            "provider": detect_provider(title),
            "lat": round(float(s_lat), 6),
            "lon": round(float(s_lon), 6),
            "kw": float(max_kw),
            "updated_at": time.strftime("%Y-%m-%d %H:%M"),
        })
    return results

def run_incremental_sync(ocm_key: str = "", delay_sec: float = 2.5):
    records = load_existing_db()
    start_idx = get_last_index()
    print(f"เริ่มทยอยดึงข้อมูลสถานีชาร์จทั่วไทย (โซน {start_idx + 1}/{len(THAILAND_GRID)}) | มีอยู่แล้ว {len(records)} แห่ง")

    for idx in range(start_idx, len(THAILAND_GRID)):
        zone_name, lat, lon = THAILAND_GRID[idx]
        print(f"[{idx + 1}/{len(THAILAND_GRID)}] {zone_name}...", end=" ", flush=True)
        try:
            fetched = fetch_zone(lat, lon, radius_km=85.0, ocm_key=ocm_key)
            added = 0
            for item in fetched:
                if not any(haversine_km(item["lat"], item["lon"], r["lat"], r["lon"]) < 0.2 for r in records):
                    records.append(item)
                    added += 1
            save_db(records)
            save_last_index(idx + 1)
            print(f"เพิ่มใหม่ {added} แห่ง (รวม {len(records)} แห่ง)")
        except Exception as e:
            print(f"หยุดชั่วคราว ({e}) -> รันซ้ำเพื่อทำต่อจากโซน {idx + 1} ได้เลย")
            break
        time.sleep(delay_sec)

    if get_last_index() >= len(THAILAND_GRID):
        print(f"เสร็จสมบูรณ์! รวมทั้งหมด {len(records)} สถานี -> {DB_FILE}")

if __name__ == "__main__":
    run_incremental_sync(ocm_key=os.environ.get("OCM_API_KEY", ""))
