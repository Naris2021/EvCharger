import os
import requests
from supabase import create_client

LONGDO_KEY = os.environ.get("LONGDO_API_KEY")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def detect_provider(name):
  name_lower = (name or "").lower()
  if "ptt" in name_lower or "pluz" in name_lower or "ปตท" in name_lower:
    return "PTT EV Station PluZ"
  elif "pea" in name_lower or "volta" in name_lower or "การไฟฟ้า" in name_lower:
    return "PEA VOLTA"
  elif "elex" in name_lower or "egat" in name_lower or "กฟผ" in name_lower:
    return "EleX by EGAT"
  elif "ea " in name_lower or "anywhere" in name_lower:
    return "EA Anywhere"
  elif "evolt" in name_lower:
    return "EVolt"
  elif "igreen" in name_lower or "บ้านชาร์จ" in name_lower:
    return "iGreen+"
  return "อื่นๆ"


# ใช้การต่อสตริงเพื่อป้องกัน URL ถูกตัดทอน
API_URL = (
    "https://" + "https://longdo.com" + "/mapsearch/json/search"
)
headers = {"Referer": "https://longdo.com"}

# ค้นหาทั้งแบบระบุชื่อสถานีในทับสะแก และค้นหาตามพิกัดรอบ อ.ทับสะแก (รัศมี 25 กม.)
queries = [
    {"keyword": "สถานีชาร์จ ทับสะแก"},
    {"keyword": "PEA VOLTA ทับสะแก"},
    {"keyword": "PTT ทับสะแก"},
    {"keyword": "กฟผ ทับสะแก"},
    {"keyword": "สถานีชาร์จ", "lat": 11.5008, "lon": 99.6225, "span": "25km"},
    {"keyword": "สถานีชาร์จ หัวหิน"},
    {"keyword": "บ้านชาร์จ หัวหิน"},
]

records = {}
print("กำลังค้นหาสถานีชาร์จโซนทับสะแก และ หัวหิน...")

for q in queries:
  params = {"limit": 100, "key": LONGDO_KEY}
  params.update(q)

  response = requests.get(API_URL, headers=headers, params=params, timeout=15)
  if response.status_code != 200 or not response.text.strip():
    continue

  try:
    res = response.json()
  except Exception:
    continue

  for item in res.get("data", []):
    poi_id = item.get("id")
    name = item.get("name", "")
    # กรองเอาเฉพาะรายการที่เป็นจุดชาร์จรถไฟฟ้า (ป้องกันปั๊มน้ำมันธรรมดาติดมา)
    is_ev = any(
        k in name.lower()
        for k in [
            "ชาร์จ",
            "ev",
            "volta",
            "pluz",
            "elex",
            "evolt",
            "anywhere",
            "supercharger",
        ]
    )
    if poi_id and poi_id not in records and is_ev and "home" not in name.lower():
      records[poi_id] = {
          "external_id": poi_id,
          "station_id": poi_id,
          "name": name,
          "provider": detect_provider(name),
          "address": item.get("address", ""),
          "kw": 120,
          "source": "Longdo Map",
          "lat": item.get("lat"),
          "lon": item.get("lon"),
          "station_status": "ยังไม่ตรวจสอบ",
          "is_verified": False,
      }

if records:
  data_list = list(records.values())
  supabase.table("ev_stations").upsert(
      data_list, on_conflict="external_id"
  ).execute()
  print(f"✅ อัปเดตเข้า Supabase สำเร็จทั้งหมด {len(data_list)} สถานี!")
  for r in data_list:
    print(f" - {r['name']} | {r['address']} ({r['lat']}, {r['lon']})")
else:
  print("⚠️ ไม่พบข้อมูลใหม่")
