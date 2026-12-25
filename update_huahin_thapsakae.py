import pandas as pd
import requests
from supabase import create_client

# 1. ใส่ Key ของคุณ (นำมาจากไฟล์ .env หรือ secrets.toml ของโปรเจกต์)
LONGDO_KEY = "ใส่_LONGDO_API_KEY_ของคุณ"
SUPABASE_URL = "ใส่_SUPABASE_URL_ของคุณ"
SUPABASE_KEY = "ใส่_SUPABASE_KEY_ของคุณ"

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


# 2. คำค้นหาเจาะจงโซนหัวหิน และ ทับสะแก ด้วย tag สถานีชาร์จของ Longdo Map
queries = [
    {"keyword": "ทับสะแก", "tag": "ev_charging_station"},
    {"keyword": "ปตท ทับสะแก", "tag": "ev_charging_station"},
    {"keyword": "บางจาก ทับสะแก", "tag": "ev_charging_station"},
    {"keyword": "หัวหิน", "tag": "ev_charging_station"},
    {"keyword": "บ้านชาร์จ หัวหิน", "tag": "ev_charging_station"},
]

records = {}
print("กำลังดึงข้อมูลสถานีชาร์จโซนหัวหิน และ ทับสะแก จาก Longdo Map...")

for q in queries:
  res = requests.get(
      "https://longdo.com",
      params={
          "keyword": q["keyword"],
          "tag": q["tag"],
          "limit": 100,
          "key": LONGDO_KEY,
      },
  ).json()

  for item in res.get("data", []):
    poi_id = item.get("id")
    name = item.get("name", "")
    # กรองเฉพาะจุดชาร์จสาธารณะ ไม่เอา Home Charger
    if poi_id and poi_id not in records and "home" not in name.lower():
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

# 3. อัปเดตเข้า Supabase และเซฟเป็นไฟล์ CSV สำรองไว้ดูใน Excel
if records:
  data_list = list(records.values())
  supabase.table("ev_stations").upsert(
      data_list, on_conflict="external_id"
  ).execute()
  print(f"✅ อัปเดตข้อมูลเข้า Supabase สำเร็จทั้งหมด {len(data_list)} สถานี!")

  df = pd.DataFrame(data_list)
  df.to_csv("huahin_thapsakae_updated.csv", index=False, encoding="utf-8-sig")
  print(
      "📁 บันทึกไฟล์ huahin_thapsakae_updated.csv เรียบร้อย (เปิดใน Excel"
      " ภาษาไทยไม่เพี้ยน)"
  )
else:
  print("⚠️ ไม่พบข้อมูลใหม่ โปรดตรวจสอบ LONGDO_KEY")
