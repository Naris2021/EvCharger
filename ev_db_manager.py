import os
import math
import threading
import requests
import streamlit as st
from datetime import datetime, timezone
from supabase import create_client, Client

SUPABASE_URL = st.secrets.get("SUPABASE_URL", os.environ.get("SUPABASE_URL", "")).strip()
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", os.environ.get("SUPABASE_KEY", "")).strip()
LONGDO_API_KEY = st.secrets.get("LONGDO_API_KEY", os.environ.get("LONGDO_API_KEY", "")).strip()

@st.cache_resource
def get_supabase() -> Client:
    return create_client(SUPABASE_URL, SUPABASE_KEY)

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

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

# จังหวะที่ 1: โหลดข้อมูลจาก Supabase มาแสดงก่อนทันที
def get_stations_from_supabase(user_lat, user_lon, radius_km=30.0):
    sb = get_supabase()
    deg_offset = (radius_km / 111.0) * 1.3
    res = sb.table("ev_stations").select("*") \
        .gte("latitude", user_lat - deg_offset) \
        .lte("latitude", user_lat + deg_offset) \
        .gte("longitude", user_lon - deg_offset) \
        .lte("longitude", user_lon + deg_offset) \
        .execute()
    
    stations = []
    for row in res.data:
        if row.get("latitude") and row.get("longitude"):
            dist = haversine_km(user_lat, user_lon, row["latitude"], row["longitude"])
            if dist <= radius_km:
                row["straight_dist_km"] = round(dist, 2)
                stations.append(row)
                
    stations.sort(key=lambda x: x["straight_dist_km"])
    return stations

# จังหวะที่ 2: เช็กอัปเดตสถานีใหม่กับ Longdo หลังบ้าน (Background Worker)
def _sync_worker(lat, lon, span_deg=0.3):
    if not LONGDO_API_KEY:
        return
    try:
        host = "search." + "longdo.com"
        path = "/mapsearch/json/search"
        url = f"https://{host}{path}"
        params = {
            "key": LONGDO_API_KEY,
            "keyword": "EV Charger",
            "lat": lat,
            "lon": lon,
            "span": f"{span_deg}deg",
            "limit": 50
        }
        res = requests.get(url, params=params, timeout=8)
        items = res.json().get("data", [])
        if not items:
            return

        sb = get_supabase()
        existing_res = sb.table("ev_stations").select("external_id").execute()
        existing_ids = {r["external_id"] for r in existing_res.data}

        new_records = []
        for item in items:
            ext_id = f"LD_{item.get('id', '')}"
            if ext_id == "LD_" or ext_id in existing_ids:
                continue
            name = item.get("name", "ไม่ระบุชื่อ")
            tel = item.get("tel", "")
            new_records.append({
                "external_id": ext_id,
                "station_name": name,
                "provider": detect_provider(name),
                "latitude": item.get("lat"),
                "longitude": item.get("lon"),
                "address": item.get("address", ""),
                "field_notes": f"โทร: {tel}" if tel else "",
                "station_status": "ยังไม่ตรวจสอบ",
                "is_verified": False,
                "updated_at": datetime.now(timezone.utc).isoformat()
            })

        if new_records:
            sb.table("ev_stations").insert(new_records).execute()
            st.session_state["new_stations_synced"] = len(new_records)
    except Exception:
        pass

def trigger_background_sync(lat, lon):
    sync_key = f"synced_{round(lat, 2)}_{round(lon, 2)}"
    if sync_key not in st.session_state:
        st.session_state[sync_key] = True
        thread = threading.Thread(target=_sync_worker, args=(lat, lon), daemon=True)
        thread.start()

# ฟังก์ชันบันทึกข้อมูลจริงหน้างานกลับขึ้น Supabase
def update_station_real_data(external_id, real_kw, rate_peak, rate_off_peak, status, notes):
    sb = get_supabase()
    sb.table("ev_stations").update({
        "real_avg_power_kw": real_kw,
        "real_rate_on_peak": rate_peak,
        "real_rate_off_peak": rate_off_peak,
        "station_status": status,
        "field_notes": notes,
        "is_verified": True,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }).eq("external_id", external_id).execute()
