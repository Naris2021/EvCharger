import streamlit as st
import pandas as pd
import requests
import math
import datetime
import os
from urllib.parse import quote
from supabase import create_client, Client

st.set_page_config(page_title="EV Route & Charging Calculator TH", page_icon="⚡", layout="wide")

SUPABASE_URL = st.secrets.get("SUPABASE_URL", os.getenv("SUPABASE_URL", ""))
SUPABASE_KEY = st.secrets.get("SUPABASE_KEY", os.getenv("SUPABASE_KEY", ""))
LONGDO_API_KEY = st.secrets.get("LONGDO_API_KEY", os.getenv("LONGDO_API_KEY", ""))

@st.cache_resource
def init_supabase():
    if SUPABASE_URL and SUPABASE_KEY:
        try:
            return create_client(SUPABASE_URL, SUPABASE_KEY)
        except Exception:
            return None
    return None

supabase = init_supabase()

EV_MODELS = {
    "Chery V23 Play (59.93 kWh)": {"battery_kwh": 59.93, "max_dc_kw": 85.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.5},
    "BYD Atto 3 Extended Range (60.48 kWh)": {"battery_kwh": 60.48, "max_dc_kw": 88.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 14.9},
    "BYD Dolphin Extended Range (60.48 kWh)": {"battery_kwh": 60.48, "max_dc_kw": 80.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 13.8},
    "BYD Seal Performance (82.56 kWh)": {"battery_kwh": 82.56, "max_dc_kw": 150.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.5},
    "BYD M6 Extended (71.8 kWh)": {"battery_kwh": 71.8, "max_dc_kw": 115.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 16.0},
    "BYD Sealion 6 DM-i (18.3 kWh)": {"battery_kwh": 18.3, "max_dc_kw": 18.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.0},
    "BYD Sealion 7 Performance (82.5 kWh)": {"battery_kwh": 82.5, "max_dc_kw": 150.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 17.5},
    "Tesla Model 3 Long Range (75.0 kWh)": {"battery_kwh": 75.0, "max_dc_kw": 250.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 13.5},
    "Tesla Model 3 RWD (60.0 kWh)": {"battery_kwh": 60.0, "max_dc_kw": 170.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 13.2},
    "Tesla Model Y Long Range (75.0 kWh)": {"battery_kwh": 75.0, "max_dc_kw": 250.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 15.2},
    "Tesla Model Y RWD (60.0 kWh)": {"battery_kwh": 60.0, "max_dc_kw": 170.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 14.8},
    "MG4 Electric XPower (64.0 kWh)": {"battery_kwh": 64.0, "max_dc_kw": 140.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.8},
    "MG4 Electric Long Range (64.0 kWh)": {"battery_kwh": 64.0, "max_dc_kw": 140.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 14.5},
    "MG EP Plus (50.3 kWh)": {"battery_kwh": 50.3, "max_dc_kw": 80.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.2},
    "MG ZS EV (50.3 kWh)": {"battery_kwh": 50.3, "max_dc_kw": 80.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.8},
    "MG Maxus 9 (90.0 kWh)": {"battery_kwh": 90.0, "max_dc_kw": 120.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 20.5},
    "NETA V-II (36.1 kWh)": {"battery_kwh": 36.1, "max_dc_kw": 45.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 12.5},
    "NETA X (62.0 kWh)": {"battery_kwh": 62.0, "max_dc_kw": 65.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.0},
    "ORA Good Cat 500 Ultra (63.1 kWh)": {"battery_kwh": 63.1, "max_dc_kw": 60.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 14.8},
    "ORA Good Cat GT (63.1 kWh)": {"battery_kwh": 63.1, "max_dc_kw": 60.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 15.5},
    "ORA 07 Performance (83.5 kWh)": {"battery_kwh": 83.5, "max_dc_kw": 88.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.2},
    "Deepal S07 (66.8 kWh)": {"battery_kwh": 66.8, "max_dc_kw": 80.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 15.6},
    "Deepal L07 (66.8 kWh)": {"battery_kwh": 66.8, "max_dc_kw": 80.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 14.5},
    "Deepal E07 (89.9 kWh)": {"battery_kwh": 89.9, "max_dc_kw": 240.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 17.8},
    "AION Y Plus 490 Premium (63.2 kWh)": {"battery_kwh": 63.2, "max_dc_kw": 80.0, "max_ac_kw": 7.0, "efficiency_kwh_100km": 14.6},
    "AION V (75.3 kWh)": {"battery_kwh": 75.3, "max_dc_kw": 180.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 15.8},
    "AION ES (55.2 kWh)": {"battery_kwh": 55.2, "max_dc_kw": 75.0, "max_ac_kw": 6.6, "efficiency_kwh_100km": 14.2},
    "Zeekr X Flagship (66.0 kWh)": {"battery_kwh": 66.0, "max_dc_kw": 150.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.5},
    "Zeekr 009 (116.0 kWh)": {"battery_kwh": 116.0, "max_dc_kw": 310.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 21.0},
    "XPENG G6 Long Range (87.5 kWh)": {"battery_kwh": 87.5, "max_dc_kw": 280.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.0},
    "Volvo EX30 Twin Motor (69.0 kWh)": {"battery_kwh": 69.0, "max_dc_kw": 153.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.3},
    "Volvo XC40 Recharge (78.0 kWh)": {"battery_kwh": 78.0, "max_dc_kw": 150.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 18.0},
    "Hyundai IONIQ 5 First Edition (72.6 kWh)": {"battery_kwh": 72.6, "max_dc_kw": 220.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.8},
    "Kia EV6 GT-Line (77.4 kWh)": {"battery_kwh": 77.4, "max_dc_kw": 233.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.5},
    "Kia EV9 Earth Long Range (99.8 kWh)": {"battery_kwh": 99.8, "max_dc_kw": 210.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 20.2},
    "BMW iX3 M Sport (80.0 kWh)": {"battery_kwh": 80.0, "max_dc_kw": 150.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 18.5},
    "BMW i4 eDrive35 (70.2 kWh)": {"battery_kwh": 70.2, "max_dc_kw": 180.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 16.0},
    "Mercedes-Benz EQB 250 (66.5 kWh)": {"battery_kwh": 66.5, "max_dc_kw": 100.0, "max_ac_kw": 11.0, "efficiency_kwh_100km": 17.5},
    "Omoda C5 EV (61.0 kWh)": {"battery_kwh": 61.0, "max_dc_kw": 80.0, "max_ac_kw": 9.9, "efficiency_kwh_100km": 15.5},
}

PROVIDERS = {
    "PEA VOLTA": {"on_peak": 7.9, "off_peak": 4.5, "ac_rate": 4.5, "note": "On-Peak 09:00-22:00 จ.-ศ. / Off-Peak 22:00-09:00 และวันหยุด"},
    "PTT EV Station PluZ": {"on_peak": 7.7, "off_peak": 4.5, "ac_rate": 4.5, "note": "On-Peak 09:00-22:00 จ.-ศ. / Off-Peak 22:00-09:00 และวันหยุด"},
    "EleX by EGAT": {"on_peak": 7.5, "off_peak": 5.5, "ac_rate": 5.5, "note": "อัตราค่าไฟตามช่วงเวลาและสถานี"},
    "iGreen+": {"on_peak": 6.5, "off_peak": 5.5, "ac_rate": 5.5, "note": "อัตราค่าบริการคงที่หรือตามช่วงเวลาของแต่ละจุด"},
    "EA Anywhere": {"on_peak": 7.7, "off_peak": 5.5, "ac_rate": 5.5, "note": "DC Fast Charge / AC Normal Charge"},
    "อื่นๆ / กำหนดเอง": {"on_peak": 7.5, "off_peak": 4.5, "ac_rate": 4.5, "note": "สามารถปรับแก้ราคาต่อหน่วยได้เอง"},
}

THAI_HOLIDAYS_2026 = {
    datetime.date(2026, 1, 1),
    datetime.date(2026, 1, 2),
    datetime.date(2026, 3, 3),
    datetime.date(2026, 4, 6),
    datetime.date(2026, 4, 13),
    datetime.date(2026, 4, 14),
    datetime.date(2026, 4, 15),
    datetime.date(2026, 5, 1),
    datetime.date(2026, 5, 4),
    datetime.date(2026, 6, 1),
    datetime.date(2026, 6, 3),
    datetime.date(2026, 7, 28),
    datetime.date(2026, 7, 29),
    datetime.date(2026, 8, 12),
    datetime.date(2026, 10, 13),
    datetime.date(2026, 10, 23),
    datetime.date(2026, 12, 5),
    datetime.date(2026, 12, 7),
    datetime.date(2026, 12, 10),
    datetime.date(2026, 12, 31),
}

def get_thailand_now():
    tz = datetime.timezone(datetime.timedelta(hours=7))
    return datetime.datetime.now(tz)

def is_on_peak(dt_th):
    if dt_th.weekday() >= 5 or dt_th.date() in THAI_HOLIDAYS_2026:
        return False
    return 9 <= dt_th.hour < 22

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

def get_osrm_distance(lat1, lon1, lat2, lon2):
    try:
        url = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
        resp = requests.get(url, timeout=4)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("routes"):
                dist_km = data["routes"][0]["distance"] / 1000.0
                dur_min = data["routes"][0]["duration"] / 60.0
                return round(dist_km, 2), round(dur_min, 1)
    except Exception:
        pass
    est_km = haversine_km(lat1, lon1, lat2, lon2) * 1.25
    return round(est_km, 2), round((est_km / 65.0) * 60.0, 1)

def geocode_place(query):
    if not query.strip():
        return None
    if "," in query:
        parts = [p.strip() for p in query.split(",")]
        if len(parts) == 2:
            try:
                return float(parts[0]), float(parts[1]), query
            except ValueError:
                pass
    if LONGDO_API_KEY:
        try:
            url = f"https://search.longdo.com/mapsearch/json/search?keyword={quote(query)}&limit=1&key={LONGDO_API_KEY}"
            r = requests.get(url, timeout=4)
            if r.status_code == 200:
                items = r.json().get("data", [])
                if items:
                    return float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("name", query)
        except Exception:
            pass
    try:
        url = f"https://nominatim.openstreetmap.org/search?q={quote(query)}&format=json&limit=1"
        r = requests.get(url, headers={"User-Agent": "EVRouteTH/1.0"}, timeout=4)
        if r.status_code == 200 and r.json():
            item = r.json()[0]
            return float(item["lat"]), float(item["lon"]), item.get("display_name", query)
    except Exception:
        pass
    return None

@st.cache_data(ttl=600)
def load_stations_from_db():
    if supabase:
        try:
            res = supabase.table("ev_stations").select("*").limit(2000).execute()
            if res.data:
                df = pd.DataFrame(res.data)
                if "lat" in df.columns and "lon" in df.columns:
                    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
                    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
                    df = df.dropna(subset=["lat", "lon"])
                    if "charger_type" not in df.columns:
                        df["charger_type"] = "DC Fast Charge"
                    if "connector" not in df.columns:
                        df["connector"] = "CCS2"
                    if "provider" not in df.columns:
                        df["provider"] = "อื่นๆ / กำหนดเอง"
                    return df
        except Exception:
            pass
    fallback = [
        {"name": "บ้านชาร์จหัวหิน 52 (iGreen+)", "provider": "iGreen+", "lat": 12.5812, "lon": 99.9515, "charger_type": "DC Fast Charge", "connector": "CCS2"},
        {"name": "PEA VOLTA บางจาก พระโขนง", "provider": "PEA VOLTA", "lat": 13.7055, "lon": 100.6012, "charger_type": "DC Fast Charge", "connector": "CCS2 / Type 2"},
        {"name": "PTT EV Station PluZ พระราม 2 กม.35", "provider": "PTT EV Station PluZ", "lat": 13.5410, "lon": 100.2760, "charger_type": "DC Fast Charge", "connector": "CCS2"},
        {"name": "PTT EV Station PluZ เพชรบุรี", "provider": "PTT EV Station PluZ", "lat": 13.1085, "lon": 99.9412, "charger_type": "DC Fast Charge", "connector": "CCS2"},
        {"name": "PEA VOLTA ชะอำ", "provider": "PEA VOLTA", "lat": 12.7980, "lon": 99.9675, "charger_type": "DC Fast Charge", "connector": "CCS2"},
        {"name": "EleX by EGAT ปราณบุรี", "provider": "EleX by EGAT", "lat": 12.3850, "lon": 99.9120, "charger_type": "DC Fast Charge", "connector": "CCS2"},
        {"name": "PEA VOLTA ประจวบคีรีขันธ์", "provider": "PEA VOLTA", "lat": 11.8125, "lon": 99.7950, "charger_type": "DC Fast Charge", "connector": "CCS2"},
    ]
    return pd.DataFrame(fallback)

if "history" not in st.session_state:
    st.session_state.history = []
if "show_history" not in st.session_state:
    st.session_state.show_history = False
if "locked_ev" not in st.session_state:
    st.session_state.locked_ev = "Chery V23 Play (59.93 kWh)"

st.title("⚡ EV Route & Charging Calculator TH")

dt_now = get_thailand_now()
peak_status = is_on_peak(dt_now)
st.caption(
    f"เวลาประเทศไทย (UTC+7): {dt_now.strftime('%d/%m/%Y %H:%M')} | "
    f"ช่วงอัตราค่าไฟปัจจุบัน: **{'On-Peak' if peak_status else 'Off-Peak'}**"
)

col_ev, col_route = st.columns([1, 1.4])

with col_ev:
    st.subheader("1. ข้อมูลรถยนต์ไฟฟ้า (EV)")
    lock_ev = st.checkbox("ล็อกรุ่นรถประจำ (Default: Chery V23 Play)", value=True)
    model_names = list(EV_MODELS.keys())
    default_idx = model_names.index(st.session_state.locked_ev) if st.session_state.locked_ev in model_names else 0
    selected_ev = st.selectbox(
        "เลือกรุ่นรถยนต์ไฟฟ้า (39 รุ่น)",
        model_names,
        index=default_idx,
        disabled=lock_ev,
    )
    if not lock_ev:
        st.session_state.locked_ev = selected_ev

    ev_spec = EV_MODELS[selected_ev]
    battery_kwh = st.number_input("ความจุแบตเตอรี่ (kWh)", value=float(ev_spec["battery_kwh"]), step=0.1)
    efficiency = st.number_input("อัตราสิ้นเปลืองเฉลี่ย (kWh / 100 km)", value=float(ev_spec["efficiency_kwh_100km"]), step=0.1)

    c1, c2 = st.columns(2)
    with c1:
        start_soc = st.number_input("แบตเริ่มต้นออกเดินทาง (%)", min_value=1, max_value=100, value=100)
    with c2:
        target_soc = st.number_input("เป้าหมายการชาร์จ (%)", min_value=10, max_value=100, value=80)

with col_route:
    st.subheader("2. เส้นทางและการค้นหาจุดชาร์จ")
    r1, r2 = st.columns(2)
    with r1:
        origin_text = st.text_input("จุดเริ่มต้น (ชื่อสถานที่ หรือ lat,lon)", value="สุขุมวิท 85 กรุงเทพ")
    with r2:
        dest_text = st.text_input("จุดหมายปลายทาง (ชื่อสถานที่ หรือ lat,lon)", value="ประจวบคีรีขันธ์")

    swap_route = st.checkbox("สลับเส้นทางไป-กลับ (Reverse Route)", value=False)
    if swap_route:
        origin_text, dest_text = dest_text, origin_text

    radius_km = st.slider("รัศมีค้นหาจุดชาร์จ (กม.)", min_value=1, max_value=50, value=15)

    f1, f2 = st.columns(2)
    with f1:
        charger_filter = st.selectbox("ประเภทหัวชาร์จ", ["ทั้งหมด", "DC Fast Charge", "AC Normal Charge"])
    with f2:
        sort_by = st.selectbox("เรียงลำดับสถานี", ["ใกล้จุดเริ่มต้นที่สุด", "ประเภทหัวชาร์จ (DC ก่อน)"])

stations_df = load_stations_from_db()

origin_geo = geocode_place(origin_text)
dest_geo = geocode_place(dest_text)

if origin_geo:
    o_lat, o_lon, o_name = origin_geo
else:
    o_lat, o_lon, o_name = 13.7055, 100.6012, origin_text

if dest_geo:
    d_lat, d_lon, d_name = dest_geo
else:
    d_lat, d_lon, d_name = 11.8125, 99.7950, dest_text

stations_df["dist_from_origin_km"] = stations_df.apply(
    lambda row: round(haversine_km(o_lat, o_lon, row["lat"], row["lon"]), 2), axis=1
)

filtered_df = stations_df.copy()
if charger_filter != "ทั้งหมด":
    filtered_df = filtered_df[filtered_df["charger_type"].str.contains(charger_filter.split()[0], case=False, na=False)]

nearby_df = filtered_df[filtered_df["dist_from_origin_km"] <= radius_km]
if nearby_df.empty:
    nearby_df = filtered_df.nsmallest(15, "dist_from_origin_km")

if sort_by == "ประเภทหัวชาร์จ (DC ก่อน)":
    nearby_df = nearby_df.sort_values(by=["charger_type", "dist_from_origin_km"], ascending=[False, True])
else:
    nearby_df = nearby_df.sort_values(by="dist_from_origin_km", ascending=True)

st.divider()
st.subheader("3. เลือกสถานีชาร์จและคำนวณค่าใช้จ่ายอัตโนมัติ")

station_options = nearby_df["name"].tolist()
if not station_options:
    station_options = stations_df["name"].tolist()

selected_station_name = st.selectbox("เลือกสถานีชาร์จแวะพัก", station_options)
station_row = stations_df[stations_df["name"] == selected_station_name].iloc[0]

s_lat, s_lon = float(station_row["lat"]), float(station_row["lon"])
s_provider = station_row.get("provider", "อื่นๆ / กำหนดเอง")
if s_provider not in PROVIDERS:
    s_provider = "อื่นๆ / กำหนดเอง"
s_type = station_row.get("charger_type", "DC Fast Charge")
s_conn = station_row.get("connector", "CCS2")

leg1_km, leg1_min = get_osrm_distance(o_lat, o_lon, s_lat, s_lon)
leg2_km, leg2_min = get_osrm_distance(s_lat, s_lon, d_lat, d_lon)
total_route_km = round(leg1_km + leg2_km, 2)

used_kwh_leg1 = (leg1_km / 100.0) * efficiency
est_arrive_soc = max(0.0, round(start_soc - (used_kwh_leg1 / battery_kwh) * 100.0, 1))

col_s1, col_s2, col_s3 = st.columns(3)
with col_s1:
    st.metric("ช่วงที่ 1: ต้นทาง -> จุดชาร์จ", f"{leg1_km} กม.", f"~{leg1_min} นาที")
with col_s2:
    st.metric("ช่วงที่ 2: จุดชาร์จ -> ปลายทาง", f"{leg2_km} กม.", f"~{leg2_min} นาที")
with col_s3:
    st.metric("ระยะทางรวมทั้งหมด", f"{total_route_km} กม.", f"แบตคงเหลือถึงจุดชาร์จ ~{est_arrive_soc}%")

nav_station_url = f"https://www.google.com/maps/dir/?api=1&origin={o_lat},{o_lon}&destination={s_lat},{s_lon}&travelmode=driving"
nav_full_url = f"https://www.google.com/maps/dir/?api=1&origin={o_lat},{o_lon}&destination={d_lat},{d_lon}&waypoints={s_lat},{s_lon}&travelmode=driving"

link_c1, link_c2 = st.columns(2)
with link_c1:
    st.markdown(f"📍 [นำทางไปสถานีชาร์จ ({selected_station_name})]({nav_station_url})")
with link_c2:
    st.markdown(f"🗺️ [นำทางตลอดเส้นทางพร้อมแวะจุดชาร์จ]({nav_full_url})")

st.markdown("#### คำนวณพลังงานและค่าไฟฟ้า")
calc_c1, calc_c2, calc_c3, calc_c4 = st.columns(4)

with calc_c1:
    arrive_soc_input = st.number_input(
        "แบตเตอรี่คงเหลือก่อนชาร์จ (%)",
        min_value=0.0,
        max_value=99.0,
        value=float(min(est_arrive_soc, 99.0)),
        step=1.0,
    )

with calc_c2:
    provider_choice = st.selectbox("ผู้ให้บริการสถานีชาร์จ", list(PROVIDERS.keys()), index=list(PROVIDERS.keys()).index(s_provider))

with calc_c3:
    charge_mode = st.selectbox("ระบบชาร์จที่ใช้", ["DC Fast Charge", "AC Normal Charge"], index=0 if "DC" in str(s_type) else 1)

prov_info = PROVIDERS[provider_choice]
if charge_mode == "AC Normal Charge":
    auto_rate = prov_info["ac_rate"]
    formula_label = "สูตร AC Normal Charge (อัตราค่าไฟ AC)"
    power_kw = ev_spec["max_ac_kw"]
    loss_factor = 1.08
else:
    auto_rate = prov_info["on_peak"] if peak_status else prov_info["off_peak"]
    formula_label = f"สูตร DC Fast Charge ({'On-Peak' if peak_status else 'Off-Peak'})"
    power_kw = ev_spec["max_dc_kw"]
    loss_factor = 1.05

with calc_c4:
    rate_per_kwh = st.number_input("อัตราค่าไฟ (บาท/หน่วย)", value=float(auto_rate), step=0.1)

soc_diff = max(0.0, float(target_soc) - float(arrive_soc_input))
net_kwh_needed = (soc_diff / 100.0) * battery_kwh
billed_kwh = net_kwh_needed * loss_factor
total_cost_thb = billed_kwh * rate_per_kwh
est_charge_minutes = (billed_kwh / power_kw) * 60.0 if power_kw > 0 else 0.0

st.info(
    f"**สูตรที่เลือกใช้อัตโนมัติ:** {formula_label} | ประเภทหัวชาร์จ: {s_conn} | "
    f"Loss Factor: {int((loss_factor - 1)*100)}% ({prov_info['note']})"
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("เปอร์เซ็นต์ที่ชาร์จเพิ่ม", f"+{soc_diff:.1f}%")
m2.metric("พลังงานไฟฟ้ารวมสูญเสีย", f"{billed_kwh:.2f} kWh")
m3.metric("ค่าไฟฟ้าโดยประมาณ", f"{total_cost_thb:.2f} บาท")
m4.metric("เวลาชาร์จโดยประมาณ", f"{est_charge_minutes:.0f} นาที")

if st.button("💾 บันทึกรายการลงประวัติการชาร์จ"):
    st.session_state.history.append({
        "เวลา": dt_now.strftime("%Y-%m-%d %H:%M"),
        "รุ่นรถ": selected_ev,
        "สถานี": selected_station_name,
        "ผู้ให้บริการ": provider_choice,
        "ช่วงเวลา": "On-Peak" if peak_status else "Off-Peak",
        "แบต (%)": f"{arrive_soc_input:.0f}% -> {target_soc}%",
        "หน่วยไฟ (kWh)": round(billed_kwh, 2),
        "ค่าไฟ (บาท)": round(total_cost_thb, 2),
    })
    st.success("บันทึกข้อมูลเรียบร้อยแล้ว")

st.divider()
h_col1, h_col2 = st.columns([1, 4])
with h_col1:
    if st.button("📋 แสดง / ซ่อนประวัติการชาร์จ"):
        st.session_state.show_history = not st.session_state.show_history

if st.session_state.show_history:
    if st.session_state.history:
        st.dataframe(pd.DataFrame(st.session_state.history), use_container_width=True)
        if st.button("🗑️ ล้างประวัติการชาร์จทั้งหมด"):
            st.session_state.history = []
            st.rerun()
    else:
        st.caption("ยังไม่มีประวัติการชาร์จที่บันทึกไว้")
