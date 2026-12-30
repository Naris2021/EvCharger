import streamlit as st
import pandas as pd
import numpy as np
import requests
import folium
from streamlit_folium import st_folium
from datetime import datetime, timezone, timedelta
import math
import re
import urllib.parse

st.set_page_config(
    page_title="EV Route & Charging Calculator (Thailand)",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# 1. THAI EV DATABASE & CONSTANTS
# ==========================================
THAI_EV_MODELS = {
    "Chery V23 Play (59.93 kWh)": {"battery": 59.93, "dc_max": 85, "ac_max": 6.6, "eff": 6.2},
    "BYD Dolphin Standard (44.9 kWh)": {"battery": 44.9, "dc_max": 60, "ac_max": 7.0, "eff": 6.8},
    "BYD Dolphin Extended (60.48 kWh)": {"battery": 60.48, "dc_max": 80, "ac_max": 7.0, "eff": 6.5},
    "BYD Atto 3 Standard (49.92 kWh)": {"battery": 49.92, "dc_max": 70, "ac_max": 7.0, "eff": 6.3},
    "BYD Atto 3 Extended (60.48 kWh)": {"battery": 60.48, "dc_max": 88, "ac_max": 7.0, "eff": 6.2},
    "BYD Seal Dynamic (61.44 kWh)": {"battery": 61.44, "dc_max": 110, "ac_max": 7.0, "eff": 6.6},
    "BYD Seal Premium (82.56 kWh)": {"battery": 82.56, "dc_max": 150, "ac_max": 7.0, "eff": 6.4},
    "BYD Seal Performance (82.56 kWh)": {"battery": 82.56, "dc_max": 150, "ac_max": 7.0, "eff": 5.8},
    "BYD M6 (71.8 kWh)": {"battery": 71.8, "dc_max": 115, "ac_max": 7.0, "eff": 5.9},
    "BYD Sealion 6 DM-i (18.3 kWh)": {"battery": 18.3, "dc_max": 18, "ac_max": 6.6, "eff": 5.5},
    "BYD Sealion 7 (82.5 kWh)": {"battery": 82.5, "dc_max": 150, "ac_max": 11.0, "eff": 5.8},
    "Tesla Model 3 RWD (57.5 kWh)": {"battery": 57.5, "dc_max": 170, "ac_max": 11.0, "eff": 7.2},
    "Tesla Model 3 Long Range (75.0 kWh)": {"battery": 75.0, "dc_max": 250, "ac_max": 11.0, "eff": 7.0},
    "Tesla Model Y RWD (57.5 kWh)": {"battery": 57.5, "dc_max": 170, "ac_max": 11.0, "eff": 6.5},
    "Tesla Model Y Long Range (75.0 kWh)": {"battery": 75.0, "dc_max": 250, "ac_max": 11.0, "eff": 6.3},
    "MG4 Electric Standard (51.0 kWh)": {"battery": 51.0, "dc_max": 88, "ac_max": 6.6, "eff": 6.4},
    "MG4 Electric Long Range (64.0 kWh)": {"battery": 64.0, "dc_max": 140, "ac_max": 11.0, "eff": 6.3},
    "MG EP Plus (50.3 kWh)": {"battery": 50.3, "dc_max": 75, "ac_max": 6.6, "eff": 6.0},
    "MG ZS EV (50.3 kWh)": {"battery": 50.3, "dc_max": 75, "ac_max": 6.6, "eff": 5.8},
    "MG Maxus 9 (90.0 kWh)": {"battery": 90.0, "dc_max": 120, "ac_max": 11.0, "eff": 5.0},
    "MG Cyberster (77.0 kWh)": {"battery": 77.0, "dc_max": 144, "ac_max": 11.0, "eff": 5.7},
    "NETA V / V-II (40.7 kWh)": {"battery": 40.7, "dc_max": 45, "ac_max": 6.6, "eff": 7.0},
    "NETA X (51.8 kWh)": {"battery": 51.8, "dc_max": 65, "ac_max": 6.6, "eff": 6.2},
    "NETA X Smart (62.0 kWh)": {"battery": 62.0, "dc_max": 65, "ac_max": 6.6, "eff": 6.1},
    "ORA Good Cat 400 Pro (47.8 kWh)": {"battery": 47.8, "dc_max": 60, "ac_max": 6.6, "eff": 6.5},
    "ORA Good Cat 500 Ultra (63.1 kWh)": {"battery": 63.1, "dc_max": 60, "ac_max": 6.6, "eff": 6.3},
    "ORA 07 Long Range (83.5 kWh)": {"battery": 83.5, "dc_max": 88, "ac_max": 11.0, "eff": 6.4},
    "AION Y Plus 490 (63.2 kWh)": {"battery": 63.2, "dc_max": 80, "ac_max": 7.0, "eff": 6.3},
    "AION ES (55.2 kWh)": {"battery": 55.2, "dc_max": 75, "ac_max": 6.6, "eff": 6.4},
    "AION V (75.3 kWh)": {"battery": 75.3, "dc_max": 180, "ac_max": 11.0, "eff": 6.1},
    "DEEPAL S07 (66.8 kWh)": {"battery": 66.8, "dc_max": 85, "ac_max": 7.0, "eff": 6.0},
    "DEEPAL L07 (66.8 kWh)": {"battery": 66.8, "dc_max": 85, "ac_max": 7.0, "eff": 6.4},
    "Lumin L (27.98 kWh)": {"battery": 27.98, "dc_max": 35, "ac_max": 3.3, "eff": 7.8},
    "Omoda C5 EV (61.0 kWh)": {"battery": 61.0, "dc_max": 80, "ac_max": 9.9, "eff": 6.2},
    "Jaecoo 6 EV (65.69 kWh)": {"battery": 65.69, "dc_max": 80, "ac_max": 6.6, "eff": 5.6},
    "ZEEKR X Standard (66.0 kWh)": {"battery": 66.0, "dc_max": 150, "ac_max": 11.0, "eff": 6.1},
    "ZEEKR 009 (116.0 kWh)": {"battery": 116.0, "dc_max": 310, "ac_max": 11.0, "eff": 4.8},
    "XPENG G6 Standard (66.0 kWh)": {"battery": 66.0, "dc_max": 215, "ac_max": 11.0, "eff": 6.4},
    "Volvo EX30 Extended (69.0 kWh)": {"battery": 69.0, "dc_max": 153, "ac_max": 11.0, "eff": 6.2},
}

PROVIDER_RATES = {
    "PEA VOLTA": {"on_peak": 7.9, "off_peak": 4.5, "ac": 4.5},
    "PTT EV Station PluZ": {"on_peak": 7.5, "off_peak": 4.5, "ac": 4.5},
    "EleX by EGAT": {"on_peak": 7.5, "off_peak": 5.5, "ac": 5.5},
    "iGreen+": {"on_peak": 7.0, "off_peak": 4.5, "ac": 4.5},
    "EA Anywhere": {"on_peak": 7.7, "off_peak": 5.5, "ac": 5.5},
    "Evolt": {"on_peak": 7.5, "off_peak": 5.5, "ac": 5.5},
    "ReverSharger": {"on_peak": 7.5, "off_peak": 5.0, "ac": 5.0},
    "Tesla Supercharger": {"on_peak": 8.5, "off_peak": 6.5, "ac": 6.5},
    "Other / General": {"on_peak": 7.5, "off_peak": 5.0, "ac": 5.0},
}

AMENITY_OPTIONS = [
    "ร้านกาแฟ (Cafe)",
    "ร้านสะดวกซื้อ 7-11",
    "ห้องน้ำสะอาด (Restroom)",
    "ร้านอาหาร (Restaurant)",
    "ห้างสรรพสินค้า (Mall)",
    "ที่พัก/โรงแรม (Hotel)",
    "มีหลังคากันแดด/ฝน (Roof)",
    "เปิด 24 ชั่วโมง (24/7)",
    "Wi-Fi ฟรี"
]

THAI_HOLIDAYS_2026 = {
    "2026-01-01", "2026-03-03", "2026-04-06", "2026-04-13", "2026-04-14", "2026-04-15",
    "2026-05-01", "2026-05-04", "2026-05-31", "2026-06-01", "2026-06-03", "2026-07-28",
    "2026-07-29", "2026-07-30", "2026-08-12", "2026-10-13", "2026-10-23", "2026-12-05",
    "2026-12-07", "2026-12-10", "2026-12-31"
}

DEFAULT_STATIONS = [
    {
        "id": "st_01", "name": "บ้านชาร์จรถไฟฟ้าหัวหิน 52 (iGreen+)", "provider": "iGreen+",
        "lat": 12.5835, "lon": 99.9482, "type": "DC Fast Charge", "power_kw": 120,
        "connectors": "CCS2", "amenities": ["ร้านกาแฟ (Cafe)", "ห้องน้ำสะอาด (Restroom)", "มีหลังคากันแดด/ฝน (Roof)", "เปิด 24 ชั่วโมง (24/7)", "Wi-Fi ฟรี"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_02", "name": "PTT EV Station PluZ ปตท. วังมะนาว", "provider": "PTT EV Station PluZ",
        "lat": 13.3442, "lon": 99.8321, "type": "DC Fast Charge", "power_kw": 120,
        "connectors": "CCS2, Type 2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "ร้านอาหาร (Restaurant)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "เพชรบุรี"
    },
    {
        "id": "st_03", "name": "PEA VOLTA ชะอำ", "provider": "PEA VOLTA",
        "lat": 12.7981, "lon": 99.9675, "type": "DC Fast Charge", "power_kw": 50,
        "connectors": "CCS2, CHAdeMO, Type 2", "amenities": ["ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "เพชรบุรี"
    },
    {
        "id": "st_04", "name": "EleX by EGAT ปตท. ปราณบุรี", "provider": "EleX by EGAT",
        "lat": 12.3854, "lon": 99.9142, "type": "DC Fast Charge", "power_kw": 125,
        "connectors": "CCS2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_05", "name": "PTT EV Station PluZ กุยบุรี", "provider": "PTT EV Station PluZ",
        "lat": 12.0621, "lon": 99.8543, "type": "DC Fast Charge", "power_kw": 120,
        "connectors": "CCS2, Type 2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "ร้านอาหาร (Restaurant)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_06", "name": "PEA VOLTA เมืองประจวบคีรีขันธ์", "provider": "PEA VOLTA",
        "lat": 11.8124, "lon": 99.7956, "type": "DC Fast Charge", "power_kw": 50,
        "connectors": "CCS2, Type 2", "amenities": ["ห้องน้ำสะอาด (Restroom)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_07", "name": "PTT EV Station PluZ ทับสะแก", "provider": "PTT EV Station PluZ",
        "lat": 11.5032, "lon": 99.6214, "type": "DC Fast Charge", "power_kw": 120,
        "connectors": "CCS2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_08", "name": "PEA VOLTA บางสะพาน", "provider": "PEA VOLTA",
        "lat": 11.2145, "lon": 99.5123, "type": "DC Fast Charge", "power_kw": 50,
        "connectors": "CCS2, Type 2", "amenities": ["ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "ประจวบคีรีขันธ์"
    },
    {
        "id": "st_09", "name": "EA Anywhere สุขุมวิท 85 (BTS อ่อนนุช)", "provider": "EA Anywhere",
        "lat": 13.7058, "lon": 100.6012, "type": "AC Normal Charge", "power_kw": 22,
        "connectors": "Type 2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้างสรรพสินค้า (Mall)"],
        "province": "กรุงเทพมหานคร"
    },
    {
        "id": "st_10", "name": "PTT EV Station PluZ พระราม 2 ขาออก กม.35", "provider": "PTT EV Station PluZ",
        "lat": 13.5684, "lon": 100.2845, "type": "DC Fast Charge", "power_kw": 120,
        "connectors": "CCS2, Type 2", "amenities": ["ร้านกาแฟ (Cafe)", "ร้านสะดวกซื้อ 7-11", "ห้องน้ำสะอาด (Restroom)", "ร้านอาหาร (Restaurant)", "มีหลังคากันแดด/ฝน (Roof)", "เปิด 24 ชั่วโมง (24/7)"],
        "province": "สมุทรสาคร"
    }
]

# ==========================================
# 2. SESSION STATE INITIALIZATION
# ==========================================
if "waypoints" not in st.session_state:
    st.session_state.waypoints = []
if "charging_history" not in st.session_state:
    st.session_state.charging_history = []
if "show_history" not in st.session_state:
    st.session_state.show_history = False
if "locked_ev" not in st.session_state:
    st.session_state.locked_ev = "Chery V23 Play (59.93 kWh)"
if "lock_ev_toggle" not in st.session_state:
    st.session_state.lock_ev_toggle = True
if "gps_coords" not in st.session_state:
    st.session_state.gps_coords = None
if "auto_gps_fetched" not in st.session_state:
    st.session_state.auto_gps_fetched = False
if "gps_query_text" not in st.session_state:
    st.session_state.gps_query_text = ""
if "origin_text" not in st.session_state:
    st.session_state.origin_text = ""
if "dest_text" not in st.session_state:
    st.session_state.dest_text = ""
if "search_radius_km" not in st.session_state:
    st.session_state.search_radius_km = 15
# รับค่าพิกัดที่ส่งมาจากเบราว์เซอร์ผู้ใช้อัตโนมัติ
qp = st.query_params
if "auto_lat" in qp and "auto_lon" in qp and not st.session_state.auto_gps_fetched:
    coord_str = f"{float(qp['auto_lat']):.5f}, {float(qp['auto_lon']):.5f}"
    st.session_state.gps_query_text = coord_str
    st.session_state.origin_text = coord_str
    st.session_state.auto_gps_fetched = True



# ==========================================
# 3. HELPER FUNCTIONS (TOU, GOOGLE MAPS PARSER, SUPABASE, OSRM)
# ==========================================
import html
@st.cache_data(ttl=1800, show_spinner=False)
def get_ip_location():
    try:
        resp = requests.get("https://ipapi.co", timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            lat = data.get("latitude")
            lon = data.get("longitude")
            city = data.get("city", "")
            region = data.get("region", "")
            if lat and lon:
                return {"name": f"ตำแหน่งปัจจุบัน ({city} {region})".strip(), "lat": float(lat), "lon": float(lon)}
    except Exception:
        pass
    return None


def get_thai_tou_status(dt_th=None):
    if dt_th is None:
        tz_th = timezone(timedelta(hours=7))
        dt_th = datetime.now(tz_th)
    date_str = dt_th.strftime("%Y-%m-%d")
    weekday = dt_th.weekday()
    hour = dt_th.hour
    if weekday >= 5 or date_str in THAI_HOLIDAYS_2026:
        return "Off-Peak", "วันหยุดเสาร์-อาทิตย์ / นักขัตฤกษ์ (ทั้งวัน)"
    if 9 <= hour < 22:
        return "On-Peak", "จันทร์-ศุกร์ 09:00 - 22:00 น."
    return "Off-Peak", "จันทร์-ศุกร์ 22:00 - 09:00 น."

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def parse_clean_coords(raw_lat, raw_lon):
    if raw_lat is None or raw_lon is None:
        return None, None
    try:
        lat = float(str(raw_lat).strip())
        lon = float(str(raw_lon).strip())
    except (ValueError, TypeError):
        return None, None
    if math.isnan(lat) or math.isnan(lon) or lat == 0.0 or lon == 0.0:
        return None, None
    if lat > 50.0 and lon < 50.0:
        lat, lon = lon, lat
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return None, None
    return lat, lon

@st.cache_data(ttl=3600, show_spinner=False)
def extract_coords_from_gmaps_url(url_or_text):
    text = url_or_text.strip()
    if not ("http://" in text or "https://" in text or "goo.gl" in text or "maps.google" in text):
        return None
    target_url = text
    try:
        if "goo.gl" in text or "maps.app" in text:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
            resp = requests.get(text, headers=headers, allow_redirects=True, timeout=8)
            target_url = resp.url
    except Exception:
        pass
    decoded_url = urllib.parse.unquote(target_url)
    patterns = [
        r"@(-?\d+\.\d+),(-?\d+\.\d+)",
        r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)",
        r"[?&](?:q|ll|destination|origin)=(-?\d+\.\d+),(-?\d+\.\d+)",
        r"/place/[^/]+/@(-?\d+\.\d+),(-?\d+\.\d+)",
        r"/dir/[^/]+/(-?\d+\.\d+),(-?\d+\.\d+)"
    ]
    for pat in patterns:
        match = re.search(pat, decoded_url)
        if match:
            lat, lon = parse_clean_coords(match.group(1), match.group(2))
            if lat is not None and lon is not None:
                return {"name": f"พิกัดจากลิงก์ ({lat:.5f}, {lon:.5f})", "lat": lat, "lon": lon}
    place_match = re.search(r"/place/([^/@?]+)", decoded_url)
    if place_match:
        return {"place_name_fallback": place_match.group(1).replace("+", " ").strip()}
    return None

@st.cache_data(ttl=3600, show_spinner=False)
def geocode_place(query, ld_key=""):
    query = query.strip()
    if not query:
        return None
    gmaps_res = extract_coords_from_gmaps_url(query)
    if gmaps_res:
        if "lat" in gmaps_res:
            return gmaps_res
        elif "place_name_fallback" in gmaps_res:
            query = gmaps_res["place_name_fallback"]
    if "," in query:
        parts = query.split(",")
        if len(parts) == 2:
            lat, lon = parse_clean_coords(parts[0], parts[1])
            if lat is not None and lon is not None:
                return {"name": f"พิกัด ({lat:.5f}, {lon:.5f})", "lat": lat, "lon": lon}
    active_ld_key = ld_key.strip() if ld_key else (st.secrets.get("LONGDO_API_KEY", "") if hasattr(st, "secrets") else "")
    if active_ld_key:
        try:
            ld_url = "https://" + "search." + "longdo.com" + "/mapsearch/json/search"
            resp = requests.get(ld_url, params={"keyword": query, "limit": 1, "key": active_ld_key}, timeout=5)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if items:
                    lat, lon = parse_clean_coords(items[0].get("lat"), items[0].get("lon"))
                    if lat is not None and lon is not None:
                        return {"name": items[0].get("name", query), "lat": lat, "lon": lon}
        except Exception:
            pass
    try:
        nom_url = "https://" + "nominatim." + "openstreetmap.org" + "/search"
        params = {"q": query, "format": "json", "limit": 1, "countrycodes": "th"}
        headers = {"User-Agent": "ThaiEVRoutePlanner/6.0"}
        resp = requests.get(nom_url, params=params, headers=headers, timeout=6)
        data = resp.json()
        if data:
            lat, lon = parse_clean_coords(data[0]["lat"], data[0]["lon"])
            if lat is not None and lon is not None:
                return {"name": data[0].get("display_name", query).split(",")[0], "lat": lat, "lon": lon}
    except Exception:
        pass
    return None



@st.cache_data(ttl=600, show_spinner=False)
def fetch_supabase_stations(sb_url, sb_key):
    if not sb_url or not sb_key:
        return [], "ยังไม่ได้ระบุ URL หรือ Key ของ Supabase"
    try:
        endpoint = f"{sb_url.rstrip('/')}/rest/v1/ev_stations?select=*"
        all_rows = []
        batch_size = 1000
        start = 0

        while True:
            end = start + batch_size - 1
            headers = {
                "apikey": sb_key.strip(),
                "Authorization": f"Bearer {sb_key.strip()}",
                "Content-Type": "application/json",
                "Range": f"{start}-{end}"
            }
            resp = requests.get(endpoint, headers=headers, timeout=12)
            if resp.status_code in (200, 206):
                batch = resp.json()
                all_rows.extend(batch)
                if len(batch) < batch_size:
                    break
                start += batch_size
            else:
                if all_rows:
                    break
                return [], f"Supabase ตอบกลับสถานะ {resp.status_code}: {resp.text[:100]}"

        normalized = []
        for idx, r in enumerate(all_rows):
            raw_lat = r.get("lat") if r.get("lat") is not None else (r.get("latitude") or r.get("Lat") or r.get("LAT"))
            raw_lon = r.get("lon") if r.get("lon") is not None else (r.get("lng") or r.get("long") or r.get("longitude") or r.get("Lon") or r.get("Lng") or r.get("LON"))
            lat, lon = parse_clean_coords(raw_lat, raw_lon)
            if lat is None or lon is None:
                continue

            raw_type = str(r.get("charger_type") or r.get("type") or "DC Fast Charge")
            st_type = "AC Normal Charge" if ("AC" in raw_type.upper() or "TYPE 2" in raw_type.upper()) and "DC" not in raw_type.upper() else "DC Fast Charge"
            try:
                power_val = float(r.get("power_kw") or r.get("max_power") or (120 if st_type == "DC Fast Charge" else 22))
            except (ValueError, TypeError):
                power_val = 120.0 if st_type == "DC Fast Charge" else 22.0

            raw_amen = r.get("amenities")
            if isinstance(raw_amen, list):
                amen_list = [str(x).strip() for x in raw_amen if str(x).strip()]
            elif isinstance(raw_amen, str) and raw_amen.strip():
                amen_list = [x.strip() for x in raw_amen.split(",") if x.strip()]
            else:
                amen_list = []

            raw_conn = str(r.get("connectors") or r.get("connector_type") or "").strip()
            if not raw_conn or raw_conn.lower() == "none":
                raw_conn = "CCS2" if st_type == "DC Fast Charge" else "Type 2"

            normalized.append({
                "id": str(r.get("external_id") or r.get("id") or f"sb_{idx}"),
                "name": str(r.get("name") or r.get("station_name") or "สถานีชาร์จ EV").strip(),
                "provider": str(r.get("provider") or r.get("operator") or "Other / General").strip(),
                "lat": lat,
                "lon": lon,
                "type": st_type,
                "power_kw": power_val,
                "connectors": raw_conn,
                "amenities": amen_list,
                "province": str(r.get("province") or r.get("address") or "-")
            })
        return normalized, f"เชื่อมต่อ Supabase สำเร็จ ({len(normalized):,} สถานีที่มีพิกัดถูกต้อง)"
    except Exception as e:
        return [], f"เชื่อมต่อ Supabase ไม่สำเร็จ: {e}"

def detect_provider_from_name(name_str):
    n = name_str.upper()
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
    if "EVOLT" in n:
        return "Evolt"
    if "REVER" in n:
        return "ReverSharger"
    if "TESLA" in n or "SUPERCHARGER" in n:
        return "Tesla Supercharger"
    return "Other / General"

@st.cache_data(ttl=900, show_spinner=False)
def search_longdo_live(lat, lon, radius_km, api_key):
    if not api_key:
        return []
    keywords = ["สถานีชาร์จ", "EV Station", "PEA VOLTA", "PluZ", "EleX"]
    found_map = {}
    span_deg = max(0.05, min(0.8, (radius_km / 111.0) * 1.3))
    url = "https://" + "search." + "longdo.com" + "/mapsearch/json/search"
    headers = {"Referer": "https://longdo.com"}

    for kw in keywords:
        try:
            params = {
                "keyword": kw,
                "lat": lat,
                "lon": lon,
                "span": f"{span_deg:.4f},{span_deg:.4f}",
                "limit": 50,
                "key": api_key.strip()
            }
            resp = requests.get(url, headers=headers, params=params, timeout=6)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                for item in items:
                    st_id = str(item.get("id") or "")
                    st_name = str(item.get("name") or "").strip()
                    st_lat, st_lon = parse_clean_coords(item.get("lat"), item.get("lon"))
                    if not st_name or st_lat is None or st_lon is None:
                        continue
                    key_id = st_id if st_id else f"{st_lat:.5f}_{st_lon:.5f}"
                    if key_id not in found_map:
                        is_ac = "AC" in st_name.upper() or "TYPE 2" in st_name.upper()
                        st_type = "AC Normal Charge" if is_ac else "DC Fast Charge"
                        found_map[key_id] = {
                            "id": f"ld_{key_id}",
                            "name": f"{st_name} [Longdo Live]",
                            "provider": detect_provider_from_name(st_name),
                            "lat": st_lat,
                            "lon": st_lon,
                            "type": st_type,
                            "power_kw": 22.0 if is_ac else 120.0,
                            "connectors": "Type 2" if is_ac else "CCS2",
                            "amenities": [],
                            "province": "-"
                        }
        except Exception:
            continue
    return list(found_map.values())

@st.cache_data(ttl=1800, show_spinner=False)
def get_osrm_route(coords_tuple):
    if len(coords_tuple) < 2:
        return 0.0, 0.0, [], []
    coord_str = ";".join([f"{lon},{lat}" for lat, lon in coords_tuple])
    url = "http://" + "router." + "project-osrm.org" + f"/route/v1/driving/{coord_str}"
    params = {"overview": "full", "geometries": "geojson", "steps": "false"}
    try:
        resp = requests.get(url, params=params, timeout=8)
        data = resp.json()
        if data.get("code") == "Ok" and data.get("routes"):
            route = data["routes"][0]
            dist_km = route["distance"] / 1000.0
            dur_min = route["duration"] / 60.0
            geom = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
            legs = [
                {"distance_km": leg["distance"] / 1000.0, "duration_min": leg["duration"] / 60.0}
                for leg in route.get("legs", [])
            ]
            return dist_km, dur_min, geom, legs
    except Exception:
        pass
    total_km = 0.0
    legs = []
    for i in range(len(coords_tuple) - 1):
        d = haversine_km(*coords_tuple[i], *coords_tuple[i + 1]) * 1.25
        total_km += d
        legs.append({"distance_km": d, "duration_min": (d / 75.0) * 60.0})
    return total_km, (total_km / 75.0) * 60.0, list(coords_tuple), legs

def point_to_route_min_dist(lat, lon, route_geom):
    if not route_geom:
        return 999.0
    sampled = route_geom[::5] if len(route_geom) > 20 else route_geom
    return min(haversine_km(lat, lon, r_lat, r_lon) for r_lat, r_lon in sampled)

def build_gmaps_multi_url(points_list):
    if len(points_list) < 2:
        return ""
    origin = f"{points_list[0][0]},{points_list[0][1]}"
    dest = f"{points_list[-1][0]},{points_list[-1][1]}"
    base = "https://" + "www." + "google.com" + f"/maps/dir/?api=1&origin={origin}&destination={dest}&travelmode=driving"
    if len(points_list) > 2:
        wps = "|".join([f"{p[0]},{p[1]}" for p in points_list[1:-1]])
        base += f"&waypoints={urllib.parse.quote(wps)}"
    return base

# ==========================================
# 4. SIDEBAR: EV SPEC, SUPABASE, AMENITIES & MAP
# ==========================================
with st.sidebar:
    st.header("🚗 ข้อมูลรถยนต์ไฟฟ้า (EV)")
    lock_ev = st.checkbox("ล็อกรุ่นรถเริ่มต้น (Chery V23 Play)", value=st.session_state.lock_ev_toggle)
    st.session_state.lock_ev_toggle = lock_ev

    model_names = list(THAI_EV_MODELS.keys())
    default_idx = 0 if lock_ev else model_names.index(st.session_state.locked_ev)
    selected_model = st.selectbox("เลือกรุ่นรถ EV", model_names, index=default_idx, disabled=lock_ev)
    if not lock_ev:
        st.session_state.locked_ev = selected_model
    ev_spec = THAI_EV_MODELS[selected_model]

    col_ev1, col_ev2 = st.columns(2)
    with col_ev1:
        batt_cap = st.number_input("ความจุแบต (kWh)", value=float(ev_spec["battery"]), step=0.5)
        eff_km_kwh = st.number_input("อัตราสิ้นเปลือง (กม./kWh)", value=float(ev_spec["eff"]), step=0.1)
    with col_ev2:
        car_dc_max = st.number_input("รับไฟ DC สูงสุด (kW)", value=float(ev_spec["dc_max"]), step=5.0)
        loss_pct = st.number_input("Charging Loss (%)", value=5.0, step=1.0)

    st.divider()
    st.header("🗄️ ฐานข้อมูลสถานีชาร์จ (Supabase)")
    default_sb_url = st.secrets.get("SUPABASE_URL", "") if hasattr(st, "secrets") else ""
    default_sb_key = st.secrets.get("SUPABASE_KEY", "") if hasattr(st, "secrets") else ""
    use_supabase = st.checkbox("เปิดใช้งานฐานข้อมูล Supabase", value=bool(default_sb_url and default_sb_key))
    sb_url_input = st.text_input("SUPABASE_URL", value=default_sb_url, placeholder="https://xxxx.supabase.co")
    sb_key_input = st.text_input("SUPABASE_KEY", value=default_sb_key, type="password")

    active_stations = list(DEFAULT_STATIONS)
    if use_supabase and sb_url_input and sb_key_input:
        sb_data, sb_msg = fetch_supabase_stations(sb_url_input, sb_key_input)
        if sb_data:
            active_stations = sb_data
            st.success(sb_msg)
        else:
            st.warning(f"{sb_msg} (ใช้ข้อมูลสำรองในระบบแทน)")
    else:
        st.caption(f"กำลังใช้ฐานข้อมูลในตัว ({len(DEFAULT_STATIONS)} สถานีหลัก)")

    default_ld_key = st.secrets.get("LONGDO_API_KEY", "") if hasattr(st, "secrets") else ""
    use_longdo_live = st.checkbox("ค้นหาสดจาก Longdo Map API (Live)", value=bool(default_ld_key))
    ld_key_input = st.text_input("LONGDO_API_KEY", value=default_ld_key, type="password")

    st.divider()
    st.header("🛰️ รูปแบบแผนที่ (Map Style)")
    map_style = st.radio(
        "เลือกมุมมองแผนที่",
        [
            "Satellite Hybrid (ภาพถ่ายดาวเทียม + ชื่อถนน)",
            "Satellite Pure (ภาพถ่ายดาวเทียมล้วน)",
            "Standard Street (แผนที่ถนนปกติ)"
        ],
        index=0
    )

    st.divider()
    st.header("☕ เกณฑ์สิ่งอำนวยความสะดวก")
    amenity_match_mode = st.radio(
        "เงื่อนไขการคัดกรองสิ่งอำนวยความสะดวก",
        ["มีอย่างน้อย 1 อย่างที่เลือก (Any)", "ต้องมีครบทุกอย่างที่เลือก (All)"],
        index=0
    )
    selected_amenities = st.multiselect(
        "เลือกสิ่งอำนวยความสะดวกที่ต้องการ",
        AMENITY_OPTIONS,
        default=[]
    )
    min_amenity_score = st.slider("จำนวนสิ่งอำนวยความสะดวกขั้นต่ำ (รายการ)", 0, 6, 0)

    st.divider()
    st.header("🔌 ตัวกรองหัวชาร์จ & รัศมี")
    charger_type_filter = st.multiselect(
        "ประเภทการชาร์จ",
        ["DC Fast Charge", "AC Normal Charge"],
        default=["DC Fast Charge", "AC Normal Charge"]
    )
    connector_filter = st.multiselect(
        "ประเภทหัวชาร์จ (Connector)",
        ["CCS2", "Type 2", "CHAdeMO"],
        default=["CCS2", "Type 2", "CHAdeMO"]
    )
    min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 0, step=10)

# ==========================================
# 5. MAIN HEADER & TOU STATUS
# ==========================================
tz_th = timezone(timedelta(hours=7))
now_th = datetime.now(tz_th)
tou_status, tou_reason = get_thai_tou_status(now_th)

st.title("⚡ EV Route & Charging Calculator (Thailand)")
st.caption(
    f"🕒 เวลาปัจจุบัน (ประเทศไทย): **{now_th.strftime('%d/%m/%Y %H:%M น.')}** | "
    f"อัตราค่าไฟปัจจุบัน: **{tou_status}** ({tou_reason})"
)

# ==========================================
# 6. MODE SELECTOR: GPS NEARBY VS ROUTE & WAYPOINTS
# ==========================================
from streamlit_geolocation import streamlit_geolocation

st.markdown("📡 **ดึงพิกัด GPS ปัจจุบัน (กดปุ่มรูปเป้าด้านล่างหากใช้งานบนมือถือ):**")
loc_gps = streamlit_geolocation()

if (
    loc_gps
    and loc_gps.get("latitude") is not None
    and loc_gps.get("longitude") is not None
):
    new_coord_str = f"{float(loc_gps['latitude']):.6f}, {float(loc_gps['longitude']):.6f}"
    if st.session_state.get("last_gps_str") != new_coord_str:
        st.session_state.last_gps_str = new_coord_str
        st.session_state.gps_query_text = new_coord_str
        st.session_state.origin_text = new_coord_str
        st.session_state.auto_gps_fetched = True
        st.rerun()

search_mode = st.radio(
    "เลือกโหมดการค้นหาและคำนวณ",
    ["ค้นหาสถานีรอบพิกัด GPS / จุดเดียว", "วางแผนเส้นทาง (ต้นทาง -> ปลายทาง)"],
    horizontal=True
)

all_route_points = []
route_geom = []
route_legs = []
total_dist_km = 0.0
total_dur_min = 0.0
origin_geo = None
dest_geo = None

if search_mode == "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
    st.subheader("📡 ค้นหาสถานีชาร์จรอบพิกัด GPS หรือลิงก์ Google Maps")
    col_g1, col_g2 = st.columns([2.5, 1.5])
    with col_g1:
        gps_query = st.text_input(
            "พิกัด GPS ปัจจุบัน หรือวางลิงก์ Google Maps / ชื่อสถานที่",
            value=st.session_state.gps_query_text,
            placeholder="พิมพ์ชื่อสถานที่ (เช่น วังทองหลาง, หัวหิน) หรือวางลิงก์ Google Maps..."
        )
        st.session_state.gps_query_text = gps_query
    with col_g2:
        corridor_radius_km = st.slider(
            "📏 ปรับระยะการค้นหารอบจุด (กม.)",
            min_value=1,
            max_value=100,
            value=st.session_state.search_radius_km,
            step=1,
            key="gps_radius_slider"
        )
        st.session_state.search_radius_km = corridor_radius_km

    if gps_query.strip():
        parsed_gps = geocode_place(gps_query.strip(), ld_key_input)
        if parsed_gps:
            origin_geo = parsed_gps
            all_route_points = [origin_geo]
            st.success(f"📌 ศูนย์กลางการค้นหา: **{origin_geo['name']}** (`{origin_geo['lat']:.5f}, {origin_geo['lon']:.5f}`) ในรัศมี **{corridor_radius_km} กม.**")
        else:
            st.warning(f"⚠️ ไม่พบสถานที่ '{gps_query}' ลองพิมพ์ชื่อเต็ม (เช่น 'ประจวบคีรีขันธ์') หรือวางลิงก์ Google Maps")

else:
    st.subheader("🗺️ วางแผนเส้นทาง & เพิ่มจุดแวะพักระหว่างทาง")
    col_r1, col_r2, col_r3 = st.columns([2, 2, 1])
    with col_r1:
        origin_input = st.text_input(
            "📍 จุดเริ่มต้น (กดปุ่มเป้าด้านบนเพื่อดึง GPS หรือพิมพ์ชื่อสถานที่)",
            value=st.session_state.origin_text,
            placeholder="เช่น วังทองหลาง กรุงเทพ หรือ 13.7780, 100.6080"
        )
        st.session_state.origin_text = origin_input
    with col_r2:
        dest_input = st.text_input(
            "🏁 จุดหมายปลายทาง (ชื่อสถานที่ / พิกัด / ลิงก์ Google Maps)",
            value=st.session_state.dest_text,
            placeholder="เช่น หัวหิน, พัทยา หรือวางลิงก์ Google Maps"
        )
        st.session_state.dest_text = dest_input
    with col_r3:
        st.write("")
        st.write("")
        if st.button("🔄 สลับต้นทาง-ปลายทาง", use_container_width=True):
            st.session_state.origin_text, st.session_state.dest_text = (
                st.session_state.dest_text,
                st.session_state.origin_text,
            )
            st.rerun()

    corridor_radius_km = st.slider(
        "📏 ปรับระยะการค้นหาสถานีชาร์จห่างจากแนวเส้นทางไม่เกิน (กม.)",
        min_value=1,
        max_value=50,
        value=min(st.session_state.search_radius_km, 50),
        step=1,
        key="route_radius_slider"
    )
    st.session_state.search_radius_km = corridor_radius_km

    # Custom Waypoint Adder
    with st.expander("➕ เพิ่ม / จัดการจุดแวะพักระหว่างทางแบบเลือกเอง (Custom Waypoints)", expanded=False):
        wp_c1, wp_c2, wp_c3 = st.columns([3, 1.5, 1])
        with wp_c1:
            new_wp_query = st.text_input(
                "ค้นหาชื่อสถานที่, พิกัด Lat, Lon หรือวางลิงก์ Google Maps",
                placeholder="เช่น ครัวคุณน้อย หาดสามร้อยยอด, https://goo.gl..., หรือ 12.5835, 99.9482",
                key="new_wp_input"
            )
        with wp_c2:
            quick_preset = st.selectbox(
                "หรือเลือกจุดแวะยอดนิยม",
                [
                    "-- เลือกจุดแวะ --",
                    "บ้านชาร์จหัวหิน 52 (12.5835, 99.9482)",
                    "ครัวคุณน้อย หาดสามร้อยยอด (12.2241, 99.9912)",
                    "ปราณบุรี (12.3854, 99.9142)",
                    "ชะอำ (12.7981, 99.9675)",
                    "อ่าวมะนาว ประจวบฯ (11.7875, 99.7932)",
                    "บ้านกรูด บางสะพาน (11.3512, 99.5741)"
                ]
            )
        with wp_c3:
            st.write("")
            st.write("")
            add_wp_clicked = st.button("➕ เพิ่มจุดแวะ", use_container_width=True, type="primary")

        if add_wp_clicked:
            target_str = new_wp_query.strip()
            custom_label = None
            if not target_str and quick_preset != "-- เลือกจุดแวะ --":
                custom_label = quick_preset.split("(")[0].strip()
                target_str = quick_preset.split("(")[1].replace(")", "").strip()
            if target_str:
                geo = geocode_place(target_str, ld_key_input)
                if geo:
                    if custom_label:
                        geo["name"] = custom_label
                    st.session_state.waypoints.append(geo)
                    st.rerun()
                else:
                    st.warning("ไม่พบพิกัดสถานที่นี้ กรุณาลองวางลิงก์ Google Maps หรือระบุค่า Lat, Lon")

        if st.session_state.waypoints:
            st.markdown("**รายการจุดแวะพักระหว่างทางตามลำดับ:**")
            for idx, wp in enumerate(st.session_state.waypoints):
                wcol1, wcol2, wcol3, wcol4 = st.columns([4, 0.7, 0.7, 0.8])
                with wcol1:
                    st.info(f"**จุดแวะที่ {idx + 1}:** {wp['name']} (`{wp['lat']:.5f}, {wp['lon']:.5f}`)")
                with wcol2:
                    if idx > 0 and st.button("⬆️", key=f"up_{idx}", help="เลื่อนขึ้น"):
                        st.session_state.waypoints[idx - 1], st.session_state.waypoints[idx] = (
                            st.session_state.waypoints[idx],
                            st.session_state.waypoints[idx - 1],
                        )
                        st.rerun()
                with wcol3:
                    if idx < len(st.session_state.waypoints) - 1 and st.button("⬇️", key=f"dn_{idx}", help="เลื่อนลง"):
                        st.session_state.waypoints[idx + 1], st.session_state.waypoints[idx] = (
                            st.session_state.waypoints[idx],
                            st.session_state.waypoints[idx + 1],
                        )
                        st.rerun()
                with wcol4:
                    if st.button("🗑️ ลบ", key=f"del_{idx}", help="ลบจุดแวะนี้"):
                        st.session_state.waypoints.pop(idx)
                        st.rerun()

    st.button("🔍 คำนวณเส้นทางและค้นหาสถานีชาร์จ", type="primary", use_container_width=True)

    if origin_input.strip() and dest_input.strip():
        with st.spinner("กำลังค้นหาพิกัดและคำนวณเส้นทาง..."):
            origin_geo = geocode_place(origin_input.strip(), ld_key_input)
            dest_geo = geocode_place(dest_input.strip(), ld_key_input)
        if not origin_geo:
            st.warning(f"⚠️ ไม่พบพิกัดจุดเริ่มต้น '{origin_input}' ลองพิมพ์ชื่ออำเภอ/จังหวัด หรือกดปุ่ม GPS ด้านบน")
        elif not dest_geo:
            st.warning(f"⚠️ ไม่พบพิกัดจุดหมายปลายทาง '{dest_input}' ลองพิมพ์ชื่ออำเภอ/จังหวัด หรือวางลิงก์ Google Maps")
        else:
            all_route_points = [origin_geo] + st.session_state.waypoints + [dest_geo]
            coords_tuple = tuple((p["lat"], p["lon"]) for p in all_route_points)
            total_dist_km, total_dur_min, route_geom, route_legs = get_osrm_route(coords_tuple)
            st.success(f"🛣️ เส้นทางจาก **{origin_geo['name']}** ไป **{dest_geo['name']}** ระยะทางรวม **{total_dist_km:.1f} กม.** (~{int(total_dur_min // 60)} ชม. {int(total_dur_min % 60)} นาที)")
    elif origin_input.strip() and not dest_input.strip():
        st.info("ℹ️ กรุณาระบุ **จุดหมายปลายทาง** แล้วกดปุ่ม **ค้นหาเส้นทาง**")
    elif not origin_input.strip() and dest_input.strip():
        st.info("ℹ️ กรุณาระบุ **จุดเริ่มต้น** หรือกดปุ่มรูปเป้า GPS ด้านบน")

if not all_route_points:
    st.stop()

# ==========================================
# 6.5 MERGE LONGDO LIVE SEARCH RESULTS
# ==========================================
if use_longdo_live and ld_key_input:
    live_pts = [origin_geo]
    if dest_geo and search_mode != "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
        live_pts.append(dest_geo)
        if len(route_geom) > 10:
            mid_pt = route_geom[len(route_geom) // 2]
            live_pts.append({"lat": mid_pt[0], "lon": mid_pt[1]})

    longdo_fetched = []
    for pt in live_pts:
        longdo_fetched.extend(search_longdo_live(pt["lat"], pt["lon"], corridor_radius_km, ld_key_input))

    merged_list = list(active_stations)
    for ld_st in longdo_fetched:
        is_dup = any(
            haversine_km(ld_st["lat"], ld_st["lon"], ex["lat"], ex["lon"]) < 0.12
            for ex in merged_list
        )
        if not is_dup:
            merged_list.append(ld_st)
    active_stations = merged_list

# ==========================================
# 7. FILTER STATIONS BY MODE, CONNECTORS & AMENITIES
# ==========================================
filtered_stations = []
for st_item in active_stations:
    if charger_type_filter and st_item["type"] not in charger_type_filter:
        continue
    if st_item["power_kw"] < min_power_kw:
        continue
    if connector_filter:
        st_conns = str(st_item["connectors"]).lower()
        if not any(c.strip().lower() in st_conns for c in connector_filter):
            continue

    st_amenities = st_item.get("amenities", [])
    if len(st_amenities) < min_amenity_score:
        continue

    if selected_amenities:
        matched_count = sum(1 for a in selected_amenities if a in st_amenities)
        if amenity_match_mode.startswith("ต้องมีครบ") and matched_count < len(selected_amenities):
            continue
        if amenity_match_mode.startswith("มีอย่างน้อย") and matched_count == 0:
            continue

    dist_from_origin = haversine_km(origin_geo["lat"], origin_geo["lon"], st_item["lat"], st_item["lon"])
    if search_mode == "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
        dist_check = dist_from_origin
    else:
        dist_check = point_to_route_min_dist(st_item["lat"], st_item["lon"], route_geom)

    if dist_check <= corridor_radius_km:
        st_copy = dict(st_item)
        st_copy["dist_from_route_km"] = round(dist_check, 2)
        st_copy["dist_from_origin_km"] = round(dist_from_origin, 1)
        st_copy["amenity_count"] = len(st_amenities)
        filtered_stations.append(st_copy)

filtered_stations.sort(key=lambda x: x["dist_from_origin_km"])

# ==========================================
# 8. INTERACTIVE SATELLITE MAP WITH HOVER TOOLTIPS
# ==========================================
import streamlit.components.v1 as components

st.subheader("🛰️ แผนที่เส้นทางและสถานีชาร์จ (ชี้ที่หมุดเพื่อดูชื่อและรายละเอียด)")
st.caption(f"📍 กำลังแสดงหมุดสถานีชาร์จบนแผนที่จำนวน **{len(filtered_stations)} แห่ง** (จากฐานข้อมูลทั้งหมด {len(active_stations):,} แห่ง)")

center_lat = float(np.mean([p["lat"] for p in all_route_points]))
center_lon = float(np.mean([p["lon"] for p in all_route_points]))
zoom_level = 12 if search_mode == "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว" else 8

sub = "server"
dom = "arcgisonline.com"
esri_base = f"https://{sub}.{dom}/ArcGIS/rest/services/"
tile_suffix = "/MapServer/tile/{z}/{y}/{x}"

m = folium.Map(location=[center_lat, center_lon], zoom_start=zoom_level, tiles="OpenStreetMap")

if "Satellite Hybrid" in map_style:
    folium.TileLayer(
        tiles=esri_base + "World_Imagery" + tile_suffix,
        attr="Esri World Imagery",
        name="Satellite Imagery",
        overlay=False,
        control=True
    ).add_to(m)
    folium.TileLayer(
        tiles=esri_base + "Reference/World_Boundaries_and_Places" + tile_suffix,
        attr="Esri Labels",
        name="Labels & Roads",
        overlay=True,
        control=True
    ).add_to(m)
elif "Satellite Pure" in map_style:
    folium.TileLayer(
        tiles=esri_base + "World_Imagery" + tile_suffix,
        attr="Esri World Imagery",
        name="Satellite Pure",
        overlay=False,
        control=True
    ).add_to(m)

if len(route_geom) >= 2:
    folium.PolyLine(
        locations=route_geom,
        color="#00E5FF" if "Satellite" in map_style else "#1E88E5",
        weight=5,
        opacity=0.9,
        tooltip=f"เส้นทางรวม {total_dist_km:.1f} กม. (~{int(total_dur_min // 60)} ชม. {int(total_dur_min % 60)} นาที)"
    ).add_to(m)

# Origin / GPS Pin
origin_label = "จุดพิกัดค้นหา (GPS)" if search_mode == "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว" else "จุดเริ่มต้น"
safe_origin_name = html.escape(str(origin_geo['name']))
folium.Marker(
    location=[origin_geo["lat"], origin_geo["lon"]],
    tooltip=folium.Tooltip(f"🟢 <b>{origin_label}:</b> {safe_origin_name}", sticky=True),
    popup=folium.Popup(f"<b>{origin_label}</b><br>{safe_origin_name}<br>พิกัด: {origin_geo['lat']:.5f}, {origin_geo['lon']:.5f}", max_width=260),
    icon=folium.Icon(color="green", icon="play", prefix="fa")
).add_to(m)

# Radius Circle for GPS Mode
if search_mode == "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
    folium.Circle(
        location=[origin_geo["lat"], origin_geo["lon"]],
        radius=corridor_radius_km * 1000,
        color="#00E5FF",
        fill=True,
        fill_opacity=0.1,
        tooltip=f"รัศมีค้นหา {corridor_radius_km} กม."
    ).add_to(m)

# Custom Waypoints & Destination Pins (Route Mode)
if search_mode != "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
    for idx, wp in enumerate(st.session_state.waypoints):
        leg_dist = route_legs[idx]["distance_km"] if idx < len(route_legs) else 0
        safe_wp_name = html.escape(str(wp['name']))
        folium.Marker(
            location=[wp["lat"], wp["lon"]],
            tooltip=folium.Tooltip(
                f"🟠 <b>จุดแวะที่ {idx + 1}:</b> {safe_wp_name} (ระยะช่วงนี้ {leg_dist:.1f} กม.)",
                sticky=True
            ),
            popup=folium.Popup(
                f"<b>จุดแวะที่ {idx + 1}</b><br>{safe_wp_name}<br>"
                f"ระยะทางช่วงก่อนหน้า: {leg_dist:.1f} กม.<br>"
                f"พิกัด: {wp['lat']:.5f}, {wp['lon']:.5f}",
                max_width=260
            ),
            icon=folium.Icon(color="orange", icon="flag", prefix="fa")
        ).add_to(m)

    if dest_geo:
        safe_dest_name = html.escape(str(dest_geo['name']))
        folium.Marker(
            location=[dest_geo["lat"], dest_geo["lon"]],
            tooltip=folium.Tooltip(f"🔴 <b>จุดหมายปลายทาง:</b> {safe_dest_name} (รวม {total_dist_km:.1f} กม.)", sticky=True),
            popup=folium.Popup(f"<b>จุดหมายปลายทาง</b><br>{safe_dest_name}<br>ระยะทางรวม: {total_dist_km:.1f} กม.", max_width=260),
            icon=folium.Icon(color="red", icon="stop", prefix="fa")
        ).add_to(m)

# EV Charging Station Pins
all_map_coords = [[p["lat"], p["lon"]] for p in all_route_points]
for st_item in filtered_stations:
    is_dc = st_item["type"] == "DC Fast Charge"
    pin_color = "blue" if is_dc else "purple"
    safe_st_name = html.escape(str(st_item["name"]))
    safe_provider = html.escape(str(st_item["provider"]))
    safe_conns = html.escape(str(st_item["connectors"]))
    amenities_str = html.escape(", ".join(st_item["amenities"])) if st_item["amenities"] else "ไม่มีข้อมูล"

    tooltip_html = (
        f"⚡ <b>{safe_st_name}</b> ({safe_provider})<br>"
        f"หัวชาร์จ: {st_item['type']} {st_item['power_kw']} kW | ห่าง {st_item['dist_from_route_km']} กม.<br>"
        f"สิ่งอำนวยความสะดวก: {amenities_str}"
    )
    popup_html = (
        f"<b>{safe_st_name}</b><br>"
        f"ผู้ให้บริการ: {safe_provider}<br>"
        f"กำลังไฟ: {st_item['power_kw']} kW ({safe_conns})<br>"
        f"พิกัด: {st_item['lat']:.5f}, {st_item['lon']:.5f}<br>"
        f"สิ่งอำนวยความสะดวก: {amenities_str}"
    )
    folium.Marker(
        location=[st_item["lat"], st_item["lon"]],
        tooltip=folium.Tooltip(tooltip_html, sticky=True),
        popup=folium.Popup(popup_html, max_width=300),
        icon=folium.Icon(color=pin_color, icon="bolt", prefix="fa")
    ).add_to(m)
    all_map_coords.append([st_item["lat"], st_item["lon"]])

if len(all_map_coords) > 1:
    m.fit_bounds(all_map_coords, padding=(30, 30))

components.html(m._repr_html_(), height=520)

# ==========================================
# 9. STATION TABLE & AUTO CHARGING CALCULATOR
# ==========================================
st.divider()
st.subheader("⚡ ตารางสถานีชาร์จ & คำนวณค่าไฟฟ้าอัตโนมัติ (พร้อมแสดงสูตรคำนวณ)")

if not filtered_stations:
    st.warning("ไม่พบสถานีชาร์จที่ตรงตามเกณฑ์สิ่งอำนวยความสะดวกหรือรัศมีที่กำหนด กรุณาปรับตัวกรองที่แถบด้านซ้าย")
else:
    # --- เพิ่มปุ่มเลือกประเภทหัวชาร์จ และตัวเลือกเรียงลำดับ (Sort) ตรงนี้ ---
    f_col1, f_col2 = st.columns([2, 1.5])
    with f_col1:
        quick_charger_btn = st.radio(
            "🔌 เลือกประเภทหัวชาร์จด่วน",
            ["ทั้งหมด (All)", "DC Fast Charge", "AC Normal Charge"],
            horizontal=True
        )
    with f_col2:
        sort_option = st.selectbox(
            "🔃 เรียงลำดับสถานีตาม",
            [
                "ระยะทางใกล้จุดเริ่มต้นสุด",
                "กำลังไฟสูงสุด (kW มาก -> น้อย)",
                "ประเภทหัวชาร์จ (DC ก่อน AC)",
                "ประเภทหัวชาร์จ (AC ก่อน DC)"
            ]
        )

    # กรองตามปุ่มที่เลือก
    display_stations = list(filtered_stations)
    if quick_charger_btn != "ทั้งหมด (All)":
        display_stations = [s for s in display_stations if s["type"] == quick_charger_btn]

    # เรียงลำดับตามตัวเลือก
    if sort_option == "กำลังไฟสูงสุด (kW มาก -> น้อย)":
        display_stations.sort(key=lambda x: (-x["power_kw"], x["dist_from_origin_km"]))
    elif sort_option == "ประเภทหัวชาร์จ (DC ก่อน AC)":
        display_stations.sort(key=lambda x: (0 if x["type"] == "DC Fast Charge" else 1, x["dist_from_origin_km"]))
    elif sort_option == "ประเภทหัวชาร์จ (AC ก่อน DC)":
        display_stations.sort(key=lambda x: (0 if x["type"] == "AC Normal Charge" else 1, x["dist_from_origin_km"]))
    else:
        display_stations.sort(key=lambda x: x["dist_from_origin_km"])

    if not display_stations:
        st.info(f"ไม่พบสถานีประเภท {quick_charger_btn} ในรายการที่กรองไว้")
    else:
        st.success(f"🔍 พบสถานีชาร์จที่ตรงตามเงื่อนไขทั้งหมด **{len(display_stations)} แห่ง** (จากที่กรองในรัศมี {len(filtered_stations)} แห่ง)")
        with st.expander("📋 ดูตารางเปรียบเทียบสถานีชาร์จทั้งหมดที่ผ่านเกณฑ์", expanded=False):
            df_st = pd.DataFrame([
                {
                    "ชื่อสถานี": s["name"],
                    "ผู้ให้บริการ": s["provider"],
                    "ประเภท": s["type"],
                    "กำลังไฟ (kW)": s["power_kw"],
                    "หัวชาร์จ": s["connectors"],
                    "ห่างจุดเริ่มต้น (กม.)": s["dist_from_origin_km"],
                    "ห่างเส้นทาง/จุดค้นหา (กม.)": s["dist_from_route_km"],
                    "สิ่งอำนวยความสะดวก": ", ".join(s["amenities"])
                }
                for s in display_stations
            ])
            st.dataframe(df_st, use_container_width=True)

        station_labels = [

            f"{s['name']} | {s['type']} {s['power_kw']} kW | ห่างต้นทาง {s['dist_from_origin_km']} กม. ({len(s['amenities'])} สิ่งอำนวยความสะดวก)"
            for s in display_stations
        ]
        selected_st_idx = st.selectbox("เลือกสถานีชาร์จที่ต้องการแวะ", range(len(station_labels)), format_func=lambda i: station_labels[i])
        chosen_st = display_stations[selected_st_idx]

        st.markdown(
            "**สิ่งอำนวยความสะดวกที่สถานีนี้:** " +
            (" • ".join([f"`{a}`" for a in chosen_st["amenities"]]) if chosen_st["amenities"] else "ไม่มีข้อมูล")
        )

        # 2-Column Battery Input
        col_b1, col_b2 = st.columns(2)
        with col_b1:
            start_batt_pct = st.number_input("🔋 แบตเตอรี่เริ่มต้นออกจากจุดเริ่มต้น (%)", min_value=5, max_value=100, value=100, step=1)
        with col_b2:
            target_batt_pct = st.number_input("🎯 เป้าหมายแบตเตอรี่ที่ต้องการชาร์จ (%)", min_value=10, max_value=100, value=80, step=5)

        # Calculate leg distance & arrival time
        leg_to_st_km, leg_to_st_min, _, _ = get_osrm_route(
            ((origin_geo["lat"], origin_geo["lon"]), (chosen_st["lat"], chosen_st["lon"]))
        )
        arrival_dt_th = now_th + timedelta(minutes=leg_to_st_min)
        arr_tou_status, arr_tou_reason = get_thai_tou_status(arrival_dt_th)

        kwh_used_to_st = leg_to_st_km / eff_km_kwh
        pct_used_to_st = (kwh_used_to_st / batt_cap) * 100.0
        arrival_batt_pct = max(0.0, start_batt_pct - pct_used_to_st)

        pct_to_charge = max(0.0, target_batt_pct - arrival_batt_pct)
        net_kwh_needed = (pct_to_charge / 100.0) * batt_cap
        billed_kwh = net_kwh_needed * (1.0 + loss_pct / 100.0)

        provider_info = PROVIDER_RATES.get(chosen_st["provider"], PROVIDER_RATES["Other / General"])
        if chosen_st["type"] == "AC Normal Charge":
            unit_rate = provider_info["ac"]
            rate_rule_desc = f"เรต AC Normal Charge ของ {chosen_st['provider']}"
        else:
            unit_rate = provider_info["on_peak"] if arr_tou_status == "On-Peak" else provider_info["off_peak"]
            rate_rule_desc = f"เรต DC {arr_tou_status} ของ {chosen_st['provider']} ({arr_tou_reason})"

        est_cost_thb = billed_kwh * unit_rate
        effective_kw = min(car_dc_max, chosen_st["power_kw"]) if chosen_st["type"] == "DC Fast Charge" else min(ev_spec["ac_max"], chosen_st["power_kw"])
        est_charge_min = (billed_kwh / effective_kw) * 60.0 if effective_kw > 0 else 0.0

        dest_arrival_pct = None
        leg_to_dest_km = 0.0
        if dest_geo and search_mode != "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
            leg_to_dest_km, _, _, _ = get_osrm_route(
                ((chosen_st["lat"], chosen_st["lon"]), (dest_geo["lat"], dest_geo["lon"]))
            )
            pct_used_to_dest = ((leg_to_dest_km / eff_km_kwh) / batt_cap) * 100.0
            dest_arrival_pct = max(0.0, target_batt_pct - pct_used_to_dest)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("แบตเมื่อถึงสถานี (อัตโนมัติ)", f"{arrival_batt_pct:.1f}%", f"-{pct_used_to_st:.1f}% ({leg_to_st_km:.1f} กม.)")
        c2.metric("พลังงานที่ชาร์จเข้า (รวม Loss)", f"{billed_kwh:.2f} kWh", f"+{pct_to_charge:.1f}%")
        c3.metric("ค่าไฟฟ้าโดยประมาณ", f"{est_cost_thb:.2f} บาท", f"{unit_rate:.2f} บ./หน่วย ({arr_tou_status})")
        if dest_arrival_pct is not None:
            c4.metric("เวลาชาร์จ & แบตถึงปลายทาง", f"{int(est_charge_min)} นาที", f"ถึงปลายทางเหลือ {dest_arrival_pct:.1f}%")
        else:
            c4.metric("เวลาชาร์จโดยประมาณ", f"{int(est_charge_min)} นาที", f"กำลังไฟเฉลี่ย {effective_kw:.1f} kW")

        # Detailed Formula & TOU Breakdown Box
        with st.expander("🧮 ดูรายละเอียดสูตรคำนวณพลังงานรวม Loss และเงื่อนไขเรตค่าไฟ On-Peak / Off-Peak", expanded=True):
            st.markdown(f"""
- **เวลาคาดว่าจะถึงสถานีชาร์จ:** `{arrival_dt_th.strftime('%d/%m/%Y %H:%M น.')}` (ใช้เวลาเดินทาง `{int(leg_to_st_min)} นาที` ระยะทาง `{leg_to_st_km:.1f} กม.`)
- **เงื่อนไขช่วงเวลาค่าไฟฟ้า (TOU):** เลือกใช้ **{arr_tou_status}** อัตโนมัติ เนื่องจาก *{arr_tou_reason}*
- **อัตราค่าไฟฟ้าที่ใช้คำนวณ:** `{unit_rate:.2f} บาท/หน่วย` ({rate_rule_desc} | เปรียบเทียบ On-Peak: `{provider_info['on_peak']:.2f}` บ. vs Off-Peak: `{provider_info['off_peak']:.2f}` บ.)
- **สูตรคำนวณพลังงานสุทธิเข้าแบตเตอรี่:** `({target_batt_pct}% - {arrival_batt_pct:.1f}%) ÷ 100 × {batt_cap} kWh = {net_kwh_needed:.2f} kWh`
- **สูตรคำนวณหน่วยไฟที่ตู้จ่ายจริง (รวม Loss {loss_pct:.0f}%):** `{net_kwh_needed:.2f} kWh × (1 + {loss_pct / 100:.2f}) = {billed_kwh:.2f} kWh`
- **สูตรคำนวณค่าไฟฟ้าสุทธิ:** `{billed_kwh:.2f} kWh × {unit_rate:.2f} บาท/หน่วย = {est_cost_thb:.2f} บาท`
            """)

        col_act1, col_act2 = st.columns(2)
        with col_act1:
            st_nav_url = f"https://www.google.com/maps/dir/?api=1&origin={origin_geo['lat']},{origin_geo['lon']}&destination={chosen_st['lat']},{chosen_st['lon']}&travelmode=driving"
            st.link_button(f"📍 นำทางไปสถานี {chosen_st['name']}", st_nav_url, use_container_width=True)
        with col_act2:
            if st.button("💾 บันทึกประวัติการคำนวณชาร์จ", use_container_width=True):
                st.session_state.charging_history.append({
                    "เวลา": arrival_dt_th.strftime("%Y-%m-%d %H:%M"),
                    "สถานี": chosen_st["name"],
                    "ผู้ให้บริการ": chosen_st["provider"],
                    "ช่วงเวลาไฟ": arr_tou_status,
                    "แบตเข้า (%)": round(arrival_batt_pct, 1),
                    "แบตออก (%)": target_batt_pct,
                    "หน่วยไฟ (kWh)": round(billed_kwh, 2),
                    "ค่าไฟ (บาท)": round(est_cost_thb, 2)
                })
                st.success("บันทึกข้อมูลลงประวัติเรียบร้อยแล้ว")

# ==========================================
# 10. CHARGING HISTORY TOGGLE
# ==========================================
st.divider()
h_col1, h_col2 = st.columns([2, 1])
with h_col1:
    if st.button("📜 แสดง / ซ่อน ประวัติการชาร์จไฟ"):
        st.session_state.show_history = not st.session_state.show_history
with h_col2:
    if st.session_state.show_history and st.session_state.charging_history:
        if st.button("🗑️ ล้างประวัติทั้งหมด"):
            st.session_state.charging_history = []
            st.rerun()

if st.session_state.show_history:
    if st.session_state.charging_history:
        st.dataframe(pd.DataFrame(st.session_state.charging_history), use_container_width=True)
    else:
        st.info("ยังไม่มีประวัติการบันทึกการชาร์จ")
