import os
import requests
import time
from datetime import datetime, timezone
from supabase import create_client, Client

LONGDO_API_KEY = os.environ.get("LONGDO_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

# แสดงรูปแบบ URL เพื่อตรวจสอบ (เช่น https://vbad...co) โดยไม่เปิดเผยรหัสลับ
masked_url = f"{SUPABASE_URL[:12]}...{SUPABASE_URL[-12:]}" if len(SUPABASE_URL) > 24 else SUPABASE_URL
print(f"🔍 ตรวจสอบรูปแบบ URL: '{masked_url}' (ความยาว: {len(SUPABASE_URL)} ตัวอักษร)")

if not SUPABASE_URL.startswith("https://") or not SUPABASE_URL.endswith(".supabase.co"):
    raise ValueError(f"❌ รูปแบบ SUPABASE_URL ไม่ถูกต้อง! ต้องขึ้นต้นด้วย https:// และลงท้ายด้วย .supabase.co เท่านั้น (ค่าที่ได้รับ: '{masked_url}')")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

TARGET_PROVINCES = ["10", "74", "75", "76", "77", "86"]
SEARCH_KEYWORDS = ["EV Charger", "สถานีชาร์จ", "PEA VOLTA", "EV Station PluZ", "EleX", "EA Anywhere", "iGreen+"]

def detect_provider(name):
    n = str(name).upper()
    if "PEA" in n or "VOLTA" in n: return "PEA VOLTA"
    if "PTT" in n or "PLUZ" in n: return "PTT EV Station PluZ"
    if "ELEX" in n or "EGAT" in n: return "EleX by EGAT"
    if "IGREEN" in n: return "iGreen+"
    if "EA ANYWHERE" in n or "EA " in n: return "EA Anywhere"
    if "TESLA" in n: return "Tesla Supercharger"
    if "BYD" in n or "REVER" in n: return "RÊVERSHARGER"
    return "Other / Unspecified"

def fetch_longdo_stations():
    host = "search." + "longdo.com"
    path = "/mapsearch/json/search"
    url = f"https://{host}{path}"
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
                        tel = item.get("tel", "")
                        tags = ", ".join(item.get("tag", [])) if isinstance(item.get("tag"), list) else ""
                        detail_text = f"โทร: {tel} | หมวด: {tags}".strip(" |")

                        collected[ext_id] = {
                            "external_id": f"LD_{ext_id}",
                            "station_name": name,
                            "provider": detect_provider(name),
                            "latitude": item.get("lat"),
                            "longitude": item.get("lon"),
                            "address": item.get("address", ""),
                            "province_code": prov,
                            "field_notes": detail_text if (tel or tags) else "",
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
