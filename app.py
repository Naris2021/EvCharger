import streamlit as st
import pandas as pd
import numpy as np
import requests
import folium
from streamlit_folium import st_folium
from datetime import datetime, timezone, timedelta
import math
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

# Sample / Fallback Stations (Prachuap - Hua Hin - Bangkok Corridor & Thailand)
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
    st.session_state.waypoints = []  # List of dicts: {"name": str, "lat": float, "lon": float}
if "charging_history" not in st.session_state:
    st.session_state.charging_history = []
if "show_history" not in st.session_state:
    st.session_state.show_history = False
if "locked_ev" not in st.session_state:
    st.session_state.locked_ev = "Chery V23 Play (59.93 kWh)"
if "lock_ev_toggle" not in st.session_state:
    st.session_state.lock_ev_toggle = True
if "map_layer" not in st.session_state:
    st.session_state.map_layer = "Satellite Hybrid (ภาพถ่ายดาวเทียม + ชื่อถนน)"

# ==========================================
# 3. HELPER FUNCTIONS
# ==========================================
def get_thai_tou_status(dt_th=None):
    if dt_th is None:
        tz_th = timezone(timedelta(hours=7))
        dt_th = datetime.now(tz_th)
    date_str = dt_th.strftime("%Y-%m-%d")
    weekday = dt_th.weekday()  # 0=Mon, 5=Sat, 6=Sun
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

@st.cache_data(ttl=3600, show_spinner=False)
def geocode_place(query):
    query = query.strip()
    if not query:
        return None
    # Check if user entered raw "lat, lon"
    if "," in query:
        parts = query.split(",")
        if len(parts) == 2:
            try:
                lat, lon = float(parts[0].strip()), float(parts[1].strip())
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    return {"name": f"พิกัด ({lat:.5f}, {lon:.5f})", "lat": lat, "lon": lon}
            except ValueError:
                pass
    try:
        url = "https://nominatim.openstreetmap.org/search"
        params = {"q": query, "format": "json", "limit": 1, "countrycodes": "th"}
        headers = {"User-Agent": "ThaiEVRoutePlanner/2.0"}
        resp = requests.get(url, params=params, headers=headers, timeout=6)
        data = resp.json()
        if data:
            return {
                "name": data[0].get("display_name", query).split(",")[0],
                "full_name": data[0].get("display_name", query),
                "lat": float(data[0]["lat"]),
                "lon": float(data[0]["lon"])
            }
    except Exception:
        pass
    return None

@st.cache_data(ttl=1800, show_spinner=False)
def get_osrm_route(coords_tuple):
    """
    coords_tuple: tuple of (lat, lon) pairs in order [origin, wp1, wp2, ..., destination]
    Returns distance_km, duration_min, geometry_coords [(lat, lon), ...], legs_info
    """
    if len(coords_tuple) < 2:
        return 0.0, 0.0, [], []
    coord_str = ";".join([f"{lon},{lat}" for lat, lon in coords_tuple])
    url = f"http://router.project-osrm.org/route/v1/driving/{coord_str}"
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
    # Fallback straight line * 1.25 road factor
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
    # Sample every 5th point for fast distance check
    sampled = route_geom[::5] if len(route_geom) > 20 else route_geom
    return min(haversine_km(lat, lon, r_lat, r_lon) for r_lat, r_lon in sampled)

def build_gmaps_multi_url(points_list):
    """points_list: list of (lat, lon) tuples"""
    if len(points_list) < 2:
        return ""
    origin = f"{points_list[0][0]},{points_list[0][1]}"
    dest = f"{points_list[-1][0]},{points_list[-1][1]}"
    base = f"https://www.google.com/maps/dir/?api=1&origin={origin}&destination={dest}&travelmode=driving"
    if len(points_list) > 2:
        wps = "|".join([f"{p[0]},{p[1]}" for p in points_list[1:-1]])
        base += f"&waypoints={urllib.parse.quote(wps)}"
    return base

# ==========================================
# 4. SIDEBAR: EV SPEC, AMENITIES & MAP SETTINGS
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
        default=["ห้องน้ำสะอาด (Restroom)", "ร้านกาแฟ (Cafe)"]
    )
    min_amenity_score = st.slider("คะแนนสิ่งอำนวยความสะดวกขั้นต่ำ (จำนวนรายการ)", 0, 6, 0)

    st.divider()
    st.header("🔌 ตัวกรองหัวชาร์จ & กำลังไฟ")
    charger_type_filter = st.multiselect(
        "ประเภทการชาร์จ",
        ["DC Fast Charge", "AC Normal Charge"],
        default=["DC Fast Charge", "AC Normal Charge"]
    )
    min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 22, step=10)
    corridor_radius_km = st.slider("รัศมีค้นหาจากเส้นทาง (กม.)", 1, 30, 8)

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
# 6. ROUTE & CUSTOM WAYPOINTS BUILDER
# ==========================================
st.subheader("🗺️ วางแผนเส้นทาง & เพิ่มจุดแวะพักระหว่างทาง (Waypoints)")

col_r1, col_r2, col_r3 = st.columns([2, 2, 1])
with col_r1:
    origin_input = st.text_input("📍 จุดเริ่มต้น (Origin)", value="สุขุมวิท 85 กรุงเทพ")
with col_r2:
    dest_input = st.text_input("🏁 จุดหมายปลายทาง (Destination)", value="ประจวบคีรีขันธ์")
with col_r3:
    st.write("")
    st.write("")
    if st.button("🔄 สลับต้นทาง-ปลายทาง", use_container_width=True):
        origin_input, dest_input = dest_input, origin_input

# Custom Waypoint Adder
with st.expander("➕ เพิ่ม / จัดการจุดแวะพักระหว่างทางแบบเลือกเอง (Custom Waypoints)", expanded=True):
    wp_c1, wp_c2, wp_c3 = st.columns([3, 1.5, 1])
    with wp_c1:
        new_wp_query = st.text_input(
            "ค้นหาชื่อสถานที่ หรือใส่พิกัด Lat, Lon",
            placeholder="เช่น ครัวคุณน้อย หาดสามร้อยยอด, ปราณบุรี, หรือ 12.5835, 99.9482",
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
            geo = geocode_place(target_str)
            if geo:
                if custom_label:
                    geo["name"] = custom_label
                st.session_state.waypoints.append(geo)
                st.rerun()
            else:
                st.warning("ไม่พบพิกัดสถานที่นี้ กรุณาลองระบุชื่อให้ชัดเจนขึ้น หรือใส่ค่า Lat, Lon")

    # Display active waypoints with ordering & removal controls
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
    else:
        st.caption("ยังไม่มีจุดแวะพักระหว่างทาง (สามารถเพิ่มได้ไม่จำกัดเพื่อคำนวณระยะทางรวมและแสดงบนแผนที่)")

# Geocode Origin & Destination
origin_geo = geocode_place(origin_input) or {"name": origin_input, "lat": 13.7058, "lon": 100.6012}
dest_geo = geocode_place(dest_input) or {"name": dest_input, "lat": 11.8124, "lon": 99.7956}

# Build full sequence of points
all_route_points = [origin_geo] + st.session_state.waypoints + [dest_geo]
coords_tuple = tuple((p["lat"], p["lon"]) for p in all_route_points)
total_dist_km, total_dur_min, route_geom, route_legs = get_osrm_route(coords_tuple)

# ==========================================
# 7. FILTER STATIONS BY ROUTE & AMENITIES
# ==========================================
filtered_stations = []
for st_item in DEFAULT_STATIONS:
    if st_item["type"] not in charger_type_filter:
        continue
    if st_item["power_kw"] < min_power_kw:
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

    dist_from_route = point_to_route_min_dist(st_item["lat"], st_item["lon"], route_geom)
    if dist_from_route <= corridor_radius_km:
        dist_from_origin = haversine_km(origin_geo["lat"], origin_geo["lon"], st_item["lat"], st_item["lon"])
        st_copy = dict(st_item)
        st_copy["dist_from_route_km"] = round(dist_from_route, 2)
        st_copy["dist_from_origin_km"] = round(dist_from_origin, 1)
        st_copy["amenity_count"] = len(st_amenities)
        filtered_stations.append(st_copy)

filtered_stations.sort(key=lambda x: x["dist_from_origin_km"])

# ==========================================
# 8. INTERACTIVE SATELLITE MAP WITH HOVER TOOLTIPS
# ==========================================
st.subheader("🛰️ แผนที่เส้นทางและสถานีชาร์จ (ชี้ที่หมุดเพื่อดูชื่อและรายละเอียด)")

center_lat = np.mean([p["lat"] for p in all_route_points])
center_lon = np.mean([p["lon"] for p in all_route_points])

m = folium.Map(location=[center_lat, center_lon], zoom_start=8, tiles=None)

# Configure Tile Layers (Esri World Imagery for crisp Satellite)
if "Satellite Hybrid" in map_style:
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Satellite Imagery",
        overlay=False,
        control=True
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        attr="Esri Labels",
        name="Labels & Roads",
        overlay=True,
        control=True
    ).add_to(m)
elif "Satellite Pure" in map_style:
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Satellite Pure",
        overlay=False,
        control=True
    ).add_to(m)
else:
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(m)

# Draw Driving Route Polyline with Hover Tooltip
if len(route_geom) >= 2:
    folium.PolyLine(
        locations=route_geom,
        color="#00E5FF" if "Satellite" in map_style else "#1E88E5",
        weight=5,
        opacity=0.9,
        tooltip=f"เส้นทางรวม {total_dist_km:.1f} กม. (~{int(total_dur_min // 60)} ชม. {int(total_dur_min % 60)} นาที)"
    ).add_to(m)

# 1. Origin Marker (Hover Tooltip + Click Popup)
folium.Marker(
    location=[origin_geo["lat"], origin_geo["lon"]],
    tooltip=folium.Tooltip(f"🟢 <b>จุดเริ่มต้น:</b> {origin_geo['name']}", sticky=True),
    popup=folium.Popup(f"<b>จุดเริ่มต้น</b><br>{origin_geo['name']}<br>พิกัด: {origin_geo['lat']:.5f}, {origin_geo['lon']:.5f}", max_width=260),
    icon=folium.Icon(color="green", icon="play", prefix="fa")
).add_to(m)

# 2. Custom Waypoint Markers (Hover Tooltip + Click Popup)
for idx, wp in enumerate(st.session_state.waypoints):
    leg_dist = route_legs[idx]["distance_km"] if idx < len(route_legs) else 0
    folium.Marker(
        location=[wp["lat"], wp["lon"]],
        tooltip=folium.Tooltip(
            f"🟠 <b>จุดแวะที่ {idx + 1}:</b> {wp['name']} (ระยะช่วงนี้ {leg_dist:.1f} กม.)",
            sticky=True
        ),
        popup=folium.Popup(
            f"<b>จุดแวะที่ {idx + 1}</b><br>{wp['name']}<br>"
            f"ระยะทางช่วงก่อนหน้า: {leg_dist:.1f} กม.<br>"
            f"พิกัด: {wp['lat']:.5f}, {wp['lon']:.5f}",
            max_width=260
        ),
        icon=folium.Icon(color="orange", icon="flag", prefix="fa")
    ).add_to(m)

# 3. Destination Marker (Hover Tooltip + Click Popup)
folium.Marker(
    location=[dest_geo["lat"], dest_geo["lon"]],
    tooltip=folium.Tooltip(f"🔴 <b>จุดหมายปลายทาง:</b> {dest_geo['name']} (รวม {total_dist_km:.1f} กม.)", sticky=True),
    popup=folium.Popup(f"<b>จุดหมายปลายทาง</b><br>{dest_geo['name']}<br>ระยะทางรวม: {total_dist_km:.1f} กม.", max_width=260),
    icon=folium.Icon(color="red", icon="stop", prefix="fa")
).add_to(m)

# 4. EV Charging Station Markers (Hover Tooltip + Detailed Popup)
for st_item in filtered_stations:
    is_dc = st_item["type"] == "DC Fast Charge"
    pin_color = "blue" if is_dc else "purple"
    amenities_str = ", ".join(st_item["amenities"]) if st_item["amenities"] else "ไม่มีข้อมูล"
    tooltip_html = (
        f"⚡ <b>{st_item['name']}</b> ({st_item['provider']})<br>"
        f"หัวชาร์จ: {st_item['type']} {st_item['power_kw']} kW | ห่างแนวเส้นทาง {st_item['dist_from_route_km']} กม.<br>"
        f"สิ่งอำนวยความสะดวก: {amenities_str}"
    )
    popup_html = (
        f"<b>{st_item['name']}</b><br>"
        f"ผู้ให้บริการ: {st_item['provider']}<br>"
        f"กำลังไฟ: {st_item['power_kw']} kW ({st_item['connectors']})<br>"
        f"สิ่งอำนวยความสะดวก: {amenities_str}"
    )
    folium.Marker(
        location=[st_item["lat"], st_item["lon"]],
        tooltip=folium.Tooltip(tooltip_html, sticky=True),
        popup=folium.Popup(popup_html, max_width=300),
        icon=folium.Icon(color=pin_color, icon="bolt", prefix="fa")
    ).add_to(m)

st_folium(m, width=None, height=500, returned_objects=[])

# Route Summary Metrics & Google Maps Export
m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางรวมทั้งหมด", f"{total_dist_km:.1f} กม.")
m2.metric("เวลาขับขี่โดยประมาณ", f"{int(total_dur_min // 60)} ชม. {int(total_dur_min % 60)} นาที")
m3.metric("พลังงานที่ใช้ทั้งทริป", f"{(total_dist_km / eff_km_kwh):.1f} kWh")
m4.metric("สถานีชาร์จที่ผ่านเกณฑ์", f"{len(filtered_stations)} แห่ง")

gmaps_url = build_gmaps_multi_url(coords_tuple)
if gmaps_url:
    st.link_button("🧭 เปิดเส้นทางพร้อมจุดแวะทั้งหมดใน Google Maps", gmaps_url)

# ==========================================
# 9. STATION SELECTION & AUTO CHARGING CALCULATOR
# ==========================================
st.divider()
st.subheader("⚡ คำนวณแบตเตอรี่คงเหลือและค่าชาร์จไฟอัตโนมัติ")

if not filtered_stations:
    st.warning("ไม่พบสถานีชาร์จที่ตรงตามเกณฑ์สิ่งอำนวยความสะดวกหรือรัศมีที่กำหนด กรุณาปรับตัวกรองที่แถบด้านซ้าย")
else:
    station_labels = [
        f"{s['name']} | {s['type']} {s['power_kw']} kW | ห่างต้นทาง {s['dist_from_origin_km']} กม. ({len(s['amenities'])} สิ่งอำนวยความสะดวก)"
        for s in filtered_stations
    ]
    selected_st_idx = st.selectbox("เลือกสถานีชาร์จที่ต้องการแวะ", range(len(station_labels)), format_func=lambda i: station_labels[i])
    chosen_st = filtered_stations[selected_st_idx]

    # Display selected station amenities as clean badges
    st.markdown(
        "**สิ่งอำนวยความสะดวกที่สถานีนี้:** " +
        (" • ".join([f"`{a}`" for a in chosen_st["amenities"]]) if chosen_st["amenities"] else "ไม่มีข้อมูล")
    )

    # 2-Column Battery Input (Arrival % calculated automatically)
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        start_batt_pct = st.number_input("🔋 แบตเตอรี่เริ่มต้นออกจากจุดเริ่มต้น (%)", min_value=5, max_value=100, value=100, step=1)
    with col_b2:
        target_batt_pct = st.number_input("🎯 เป้าหมายแบตเตอรี่ที่ต้องการชาร์จ (%)", min_value=10, max_value=100, value=80, step=5)

    # Calculate leg distance to chosen station via OSRM
    leg_to_st_km, _, _, _ = get_osrm_route(
        ((origin_geo["lat"], origin_geo["lon"]), (chosen_st["lat"], chosen_st["lon"]))
    )
    kwh_used_to_st = leg_to_st_km / eff_km_kwh
    pct_used_to_st = (kwh_used_to_st / batt_cap) * 100.0
    arrival_batt_pct = max(0.0, start_batt_pct - pct_used_to_st)

    # Charging calculation
    pct_to_charge = max(0.0, target_batt_pct - arrival_batt_pct)
    net_kwh_needed = (pct_to_charge / 100.0) * batt_cap
    billed_kwh = net_kwh_needed * (1.0 + loss_pct / 100.0)

    provider_info = PROVIDER_RATES.get(chosen_st["provider"], PROVIDER_RATES["Other / General"])
    if chosen_st["type"] == "AC Normal Charge":
        unit_rate = provider_info["ac"]
    else:
        unit_rate = provider_info["on_peak"] if tou_status == "On-Peak" else provider_info["off_peak"]

    est_cost_thb = billed_kwh * unit_rate
    effective_kw = min(car_dc_max, chosen_st["power_kw"]) if chosen_st["type"] == "DC Fast Charge" else min(ev_spec["ac_max"], chosen_st["power_kw"])
    est_charge_min = (billed_kwh / effective_kw) * 60.0 if effective_kw > 0 else 0.0

    # Remaining leg from station to destination
    leg_to_dest_km, _, _, _ = get_osrm_route(
        ((chosen_st["lat"], chosen_st["lon"]), (dest_geo["lat"], dest_geo["lon"]))
    )
    pct_used_to_dest = ((leg_to_dest_km / eff_km_kwh) / batt_cap) * 100.0
    dest_arrival_pct = max(0.0, target_batt_pct - pct_used_to_dest)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("แบตเมื่อถึงสถานี (คำนวณอัตโนมัติ)", f"{arrival_batt_pct:.1f}%", f"-{pct_used_to_st:.1f}% ({leg_to_st_km:.1f} กม.)")
    c2.metric("พลังงานที่ชาร์จเข้า (รวม Loss)", f"{billed_kwh:.2f} kWh", f"+{pct_to_charge:.1f}%")
    c3.metric("ค่าไฟฟ้าโดยประมาณ", f"{est_cost_thb:.2f} บาท", f"{unit_rate:.2f} บ./หน่วย ({tou_status})")
    c4.metric("เวลาชาร์จ & แบตถึงปลายทาง", f"{int(est_charge_min)} นาที", f"ถึงปลายทางเหลือ {dest_arrival_pct:.1f}%")

    col_act1, col_act2 = st.columns(2)
    with col_act1:
        st_nav_url = f"https://www.google.com/maps/dir/?api=1&origin={origin_geo['lat']},{origin_geo['lon']}&destination={chosen_st['lat']},{chosen_st['lon']}&travelmode=driving"
        st.link_button(f"📍 นำทางไปสถานี {chosen_st['name']}", st_nav_url, use_container_width=True)
    with col_act2:
        if st.button("💾 บันทึกประวัติการคำนวณชาร์จ", use_container_width=True):
            st.session_state.charging_history.append({
                "เวลา": now_th.strftime("%Y-%m-%d %H:%M"),
                "สถานี": chosen_st["name"],
                "ผู้ให้บริการ": chosen_st["provider"],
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
