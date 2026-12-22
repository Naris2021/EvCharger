import requests
import time
from datetime import datetime, timezone
from supabase import create_client, Client

# ================= 1. ใส่รหัสของคุณตรงนี้ =================
LONGDO_API_KEY = "ใส่_LONGDO_API_KEY_ของคุณ"
SUPABASE_URL = "ใส่_PROJECT_URL_ของคุณ"
SUPABASE_KEY = "ใส่_API_KEY_ของคุณ"

# รหัสจังหวัดเส้นทาง กทม. -> สายใต้ (10=กทม., 74=สมุทรสาคร, 75=สมุทรสงคราม, 76=เพชรบุรี, 77=ประจวบฯ, 86=ชุมพร)
TARGET_PROVINCES = ["10", "74", "75", "76", "77", "86"]
SEARCH_KEYWORDS = ["EV Charger", "สถานีชาร์จ", "PEA VOLTA", "EV Station PluZ", "EleX", "EA Anywhere", "iGreen+"]
# ========================================================

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def detect_provider(name):
    name_upper = str(name).upper()
    if "PEA" in name_upper or "VOLTA" in name_upper: return "PEA VOLTA"
    elif "PTT" in name_upper or "PLUZ" in name_upper: return "PTT EV Station PluZ"
    elif "ELEX" in name_upper or "EGAT" in name_upper: return "EleX by EGAT"
    elif "IGREEN" in name_upper: return "iGreen+"
    elif "EA ANYWHERE" in name_upper or "EA " in name_upper: return "EA Anywhere"
    elif "TESLA" in name_upper: return "Tesla Supercharger"
    elif "BYD" in name_upper or "REVER" in name_upper: return "RÊVERSHARGER"
    return "Other / Unspecified"

def fetch_longdo_stations():
    url = "https://longdo.com"
    collected = {}

    for prov in TARGET_PROVINCES:
        print(f"📍 กำลังดึงข้อมูลจังหวัดรหัส: {prov} ...")
        for kw in SEARCH_KEYWORDS:
            offset = 0
            limit = 50
            while True:
                params = {"key": LONGDO_API_KEY, "keyword": kw, "area": prov, "limit": limit, "offset": offset}
                try:
                    res = requests.get(url, params=params, timeout=10)
                    items = res.json().get("data", [])
                    if not items: break
                        
                    for item in items:
                        ext_id = str(item.get("id", ""))
                        if not ext_id or ext_id in collected: continue
                            
                        name = item.get("name", "ไม่ระบุชื่อ")
                        collected[ext_id] = {
                            "external_id": f"LD_{ext_id}",
                            "station_name": name,
                            "provider": detect_provider(name),
                            "latitude": item.get("lat"),
                            "longitude": item.get("lon"),
                            "address": item.get("address", ""),
                            "province_code": prov,
                            "station_status": "ยังไม่ตรวจสอบ",
                            "is_verified": False,
                            "updated_at": datetime.now(timezone.utc).isoformat()
                        }
                    
                    if len(items) < limit: break
                    offset += limit
                    time.sleep(1.2)
                except Exception as e:
                    print(f"   ⚠️ Error ({kw}): {e}")
                    break
                    
    return list(collected.values())

def push_to_supabase():
    print("🚀 เริ่มดึงข้อมูลจาก Longdo Map...")
    stations = fetch_longdo_stations()
    if not stations:
        print("⚠️ ไม่พบข้อมูล กรุณาเช็ก LONGDO_API_KEY")
        return

    print(f"📦 พบสถานีทั้งหมด {len(stations)} แห่ง กำลังเช็กข้อมูลซ้ำบน Supabase...")
    existing_res = supabase.table("ev_stations").select("external_id").execute()
    existing_ids = {row["external_id"] for row in existing_res.data}
    
    new_stations = [s for s in stations if s["external_id"] not in existing_ids]
    if not new_stations:
        print("✅ ข้อมูลบน Supabase อัปเดตครบถ้วนแล้ว")
        return

    for i in range(0, len(new_stations), 100):
        batch = new_stations[i:i + 100]
        supabase.table("ev_stations").insert(batch).execute()
        print(f"   ⬆️ อัปโหลดแล้ว {min(i + 100, len(new_stations))}/{len(new_stations)} แห่ง")

    print(f"🎉 ส่งข้อมูลสถานีใหม่ {len(new_stations)} แห่งขึ้น Supabase สำเร็จ!")

if __name__ == "__main__":
    push_to_supabase()
