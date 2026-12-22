import os
import math
from datetime import datetime, timedelta
import requests
import pandas as pd
import streamlit as st

try:
    from supabase import create_client, Client
    HAS_SUPABASE = True
except ImportError:
    HAS_SUPABASE = False

st.set_page_config(page_title="EV Route & Charging Planner TH", layout="wide")

# --- ค่าเริ่มต้นโปรไฟล์รถ EV (Chery V23 Play) ---
DEFAULT_BATTERY_KWH = 59.93
DEFAULT_MAX_DC_KW = 85.0
DEFAULT_CHARGING_LOSS = 0.05
DEFAULT_CONSUMPTION_KWH_PER_KM = 0.165

# --- อัตราค่าไฟผู้ให้บริการหลักในไทย (บาท/kWh) ---
PROVIDERS = {
    "PEA VOLTA": {
        "on_peak": 7.90,
        "off_peak": 4.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "PEA VOLTA",
    },
    "PTT EV Station PluZ": {
        "on_peak": 7.70,
        "off_peak": 4.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "EV Station PluZ",
    },
    "EleX by EGAT": {
        "on_peak": 7.50,
        "off_peak": 4.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "EleXA",
    },
    "EA Anywhere": {
        "on_peak": 7.70,
        "off_peak": 4.90,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "EA Anywhere",
    },
    "iGreen+": {
        "on_peak": 7.50,
        "off_peak": 4.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "iGreen+",
    },
    "EVolt": {
        "on_peak": 7.80,
        "off_peak": 4.80,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "EVolt",
    },
    "SHARGE": {
        "on_peak": 7.90,
        "off_peak": 4.90,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "SHARGE",
    },
    "Tesla Supercharger": {
        "on_peak": 8.50,
        "off_peak": 6.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": False,
        "app": "Tesla App",
    },
    "อื่นๆ": {
        "on_peak": 7.50,
        "off_peak": 4.50,
        "peak_hours": [(9, 22)],
        "weekend_off_peak": True,
        "app": "แอปประจำสถานี",
    },
}

FALLBACK_STATIONS = [
    {"name": "PEA VOLTA หัวหิน", "provider": "PEA VOLTA", "lat": 12.5684, "lon": 99.9577, "kw": 120, "address": "อ.หัวหิน จ.ประจวบคีรีขันธ์"},
    {"name": "PTT EV Station PluZ พระราม 2 กม.35", "provider": "PTT EV Station PluZ", "lat": 13.5532, "lon": 100.2741, "kw": 120, "address": "ถ.พระราม 2 จ.สมุทรสาคร"},
    {"name": "EleX by EGAT วังน้อย", "provider": "EleX by EGAT", "lat": 14.2256, "lon": 100.7189, "kw": 120, "address": "อ.วังน้อย จ.พระนครศรีอยุธยา"},
    {"name": "บ้านชาร์จหัวหิน 52 (iGreen+)", "provider": "iGreen+", "lat": 12.5812, "lon": 99.9515, "kw": 120, "address": "ซอยหัวหิน 52 จ.ประจวบคีรีขันธ์"},
    {"name": "EA Anywhere สุขุมวิท 62", "provider": "EA Anywhere", "lat": 13.6968, "lon": 100.6054, "kw": 120, "address": "พระโขนง กรุงเทพมหานคร"},
]

def get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return str(os.environ.get(key, default)).strip()

@st.cache_data(ttl=1800)
def load_stations_from_supabase(url: str, key: str) -> pd.DataFrame:
    if not HAS_SUPABASE or not url or not key:
        return pd.DataFrame(FALLBACK_STATIONS)
    try:
        client: Client = create_client(url, key)
        all_rows = []
        page_size = 1000
        start = 0
        while True:
            res = (
                client.table("ev_stations")
                .select("name, provider, lat, lon, kw, address")
                .range(start, start + page_size - 1)
                .execute()
            )
            data = res.data or []
            all_rows.extend(data)
            if len(data) < page_size:
                break
            start += page_size

        if not all_rows:
            return pd.DataFrame(FALLBACK_STATIONS)

        df = pd.DataFrame(all_rows)
        df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
        df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
        df["kw"] = pd.to_numeric(df["kw"], errors="coerce").fillna(120).astype(int)
        df["provider"] = df["provider"].fillna("อื่นๆ")
        df["address"] = df["address"].fillna("")
        df = df.dropna(subset=["name", "lat", "lon"]).reset_index(drop=True)
        return df if not df.empty else pd.DataFrame(FALLBACK_STATIONS)
    except Exception as e:
        st.sidebar.warning(f"เชื่อมต่อ Supabase ไม่สำเร็จ ใช้ข้อมูลสำรองแทน ({e})")
        return pd.DataFrame(FALLBACK_STATIONS)

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def geocode_place(query: str, longdo_key: str):
    q = query.strip()
    if "," in q:
        parts = [p.strip() for p in q.split(",")]
        if len(parts) == 2:
            try:
                return float(parts[0]), float(parts[1]), q
            except ValueError:
                pass

    if longdo_key:
        try:
            resp = requests.get(
                "https://search.longdo.com/mapsearch/json/search",
                params={"keyword": q, "limit": 1, "key": longdo_key},
                headers={"User-Agent": "Mozilla/5.0", "Referer": "https://map.longdo.com/"},
                timeout=10,
            )
            if resp.status_code == 200 and resp.text.strip().startswith("{"):
                data = resp.json().get("data", [])
                if data:
                    return float(data[0]["lat"]), float(data[0]["lon"]), data[0].get("name", q)
        except Exception:
            pass

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": f"{q} Thailand", "format": "json", "limit": 1},
            headers={"User-Agent": "EVPlannerTH/1.0"},
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"]), data[0].get("display_name", q)
    except Exception:
        pass
    return None

def get_osrm_route(lat1: float, lon1: float, lat2: float, lon2: float):
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
        resp = requests.get(url, params={"overview": "false"}, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("routes"):
                route = data["routes"][0]
                return route["distance"] / 1000.0, route["duration"] / 60.0
    except Exception:
        pass
    straight = haversine_km(lat1, lon1, lat2, lon2)
    est_km = straight * 1.25
    return est_km, (est_km / 70.0) * 60.0

def determine_tariff(provider: str, arrival_dt: datetime, is_holiday: bool):
    info = PROVIDERS.get(provider, PROVIDERS["อื่นๆ"])
    is_weekend = arrival_dt.weekday() >= 5
    hour = arrival_dt.hour

    if is_holiday or (info["weekend_off_peak"] and is_weekend):
        period = "Off-Peak"
        rate = info["off_peak"]
        reason = "วันหยุดนักขัตฤกษ์" if is_holiday else "วันเสาร์-อาทิตย์ (Off-Peak ทั้งวัน)"
    else:
        in_peak = any(start <= hour < end for start, end in info["peak_hours"])
        if in_peak:
            period = "On-Peak"
            rate = info["on_peak"]
            reason = f"วันธรรมดา ช่วงเวลา {hour:02d}:{arrival_dt.minute:02d} น. (09:00–22:00 น.)"
        else:
            period = "Off-Peak"
            rate = info["off_peak"]
            reason = f"วันธรรมดา ช่วงเวลา {hour:02d}:{arrival_dt.minute:02d} น. (22:00–09:00 น.)"

    return period, rate, reason, info["app"]

# --- Session State ---
if "gps_lat" not in st.session_state:
    st.session_state.gps_lat = 13.7020
if "gps_lon" not in st.session_state:
    st.session_state.gps_lon = 100.6015
if "origin_text" not in st.session_state:
    st.session_state.origin_text = "สุขุมวิท 85 กรุงเทพ"
if "dest_text" not in st.session_state:
    st.session_state.dest_text = "หัวหิน ประจวบคีรีขันธ์"
if "charge_logs" not in st.session_state:
    st.session_state.charge_logs = []

# --- Sidebar: การตั้งค่ารถยนต์และฐานข้อมูล ---
st.sidebar.header("ตั้งค่ารถยนต์ EV & ฐานข้อมูล")
supabase_url = get_secret("SUPABASE_URL")
supabase_key = get_secret("SUPABASE_KEY")
longdo_key = get_secret("LONGDO_API_KEY")

df_stations = load_stations_from_supabase(supabase_url, supabase_key)
st.sidebar.success(f"ฐานข้อมูล Supabase: พร้อมใช้งาน {len(df_stations):,} สถานี")
if st.sidebar.button("รีเฟรชข้อมูลสถานีล่าสุด"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.divider()
battery_kwh = st.sidebar.number_input("ความจุแบตเตอรี่ (kWh)", value=DEFAULT_BATTERY_KWH, min_value=10.0, step=0.5)
max_dc_kw = st.sidebar.number_input("กำลังชาร์จ DC สูงสุดของรถ (kW)", value=DEFAULT_MAX_DC_KW, min_value=7.0, step=5.0)
charging_loss = st.sidebar.slider("Charging Loss (%)", 0, 15, int(DEFAULT_CHARGING_LOSS * 100)) / 100.0
consumption_rate = st.sidebar.number_input("อัตราสิ้นเปลืองเฉลี่ย (kWh/กม.)", value=DEFAULT_CONSUMPTION_KWH_PER_KM, min_value=0.08, max_value=0.40, step=0.005, format="%.3f")

# --- Main UI ---
st.title("EV Route & Charging Calculator (Thailand)")

mode = st.radio(
    "เลือกโหมดค้นหาสถานีชาร์จ",
    ["ค้นหาใกล้พิกัดปัจจุบัน (GPS / จุดอ้างอิง)", "วางแผนเส้นทาง (ต้นทาง → ปลายทาง)"],
    horizontal=True,
)

search_lat, search_lon = st.session_state.gps_lat, st.session_state.gps_lon
route_km, route_min = 0.0, 0.0

if mode == "ค้นหาใกล้พิกัดปัจจุบัน (GPS / จุดอ้างอิง)":
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        st.session_state.gps_lat = st.number_input("ละติจูด (Latitude)", value=st.session_state.gps_lat, format="%.6f")
    with c2:
        st.session_state.gps_lon = st.number_input("ลองจิจูด (Longitude)", value=st.session_state.gps_lon, format="%.6f")
    with c3:
        radius_km = st.number_input("รัศมีค้นหา (กม.)", value=25, min_value=1, max_value=200)

    quick_place = st.text_input("หรือพิมพ์ชื่อสถานที่เพื่อย้ายจุดค้นหา (เช่น เซ็นทรัลบางนา, หัวหิน)", "")
    if st.button("ค้นหาจากชื่อสถานที่") and quick_place.strip():
        geo = geocode_place(quick_place, longdo_key)
        if geo:
            st.session_state.gps_lat, st.session_state.gps_lon, found_name = geo
            st.success(f"ย้ายพิกัดไปที่: {found_name} ({st.session_state.gps_lat:.5f}, {st.session_state.gps_lon:.5f})")
            st.rerun()
        else:
            st.error("ไม่พบพิกัดสถานที่ดังกล่าว กรุณาลองพิมพ์ชื่อให้ชัดเจนขึ้น")

    search_lat, search_lon = st.session_state.gps_lat, st.session_state.gps_lon

else:
    col_o, col_swap, col_d = st.columns([5, 1, 5])
    with col_o:
        st.session_state.origin_text = st.text_input("ต้นทาง", value=st.session_state.origin_text)
    with col_swap:
        st.write("")
        st.write("")
        if st.button("สลับไป-กลับ"):
            st.session_state.origin_text, st.session_state.dest_text = st.session_state.dest_text, st.session_state.origin_text
            st.rerun()
    with col_d:
        st.session_state.dest_text = st.text_input("ปลายทาง", value=st.session_state.dest_text)

    radius_km = st.slider("รัศมีค้นหาสถานีรอบปลายทาง / แนวเส้นทาง (กม.)", 5, 100, 30)

    geo_o = geocode_place(st.session_state.origin_text, longdo_key)
    geo_d = geocode_place(st.session_state.dest_text, longdo_key)

    if geo_o and geo_d:
        olat, olon, oname = geo_o
        dlat, dlon, dname = geo_d
        route_km, route_min = get_osrm_route(olat, olon, dlat, dlon)
        st.info(f"เส้นทาง: **{oname}** → **{dname}** | ระยะทางขับขี่ประมาณ **{route_km:.1f} กม.** (~{int(route_min)} นาที)")
        search_lat, search_lon = dlat, dlon
    else:
        st.warning("ไม่พบพิกัดต้นทางหรือปลายทาง ระบบจะแสดงสถานีใกล้พิกัดเริ่มต้นแทน")

# --- กรองและเรียงลำดับสถานี ---
provider_options = ["ทั้งหมด"] + sorted(df_stations["provider"].unique().tolist())
selected_provider_filter = st.selectbox("กรองตามผู้ให้บริการ", provider_options)

df_calc = df_stations.copy()
if selected_provider_filter != "ทั้งหมด":
    df_calc = df_calc[df_calc["provider"] == selected_provider_filter]

df_calc["distance_straight_km"] = df_calc.apply(
    lambda r: haversine_km(search_lat, search_lon, r["lat"], r["lon"]), axis=1
)
df_nearby = df_calc[df_calc["distance_straight_km"] <= radius_km].sort_values("distance_straight_km").head(50)

if df_nearby.empty:
    st.warning(f"ไม่พบสถานีในรัศมี {radius_km} กม. ระบบแสดง 15 สถานีที่ใกล้ที่สุดแทน")
    df_nearby = df_calc.sort_values("distance_straight_km").head(15)

st.subheader(f"สถานีชาร์จที่พบ ({len(df_nearby)} แห่งใกล้จุดค้นหา)")
st.map(df_nearby[["lat", "lon"]])

# --- เลือกสถานีและคำนวณค่าชาร์จอัตโนมัติ ---
st.divider()
st.subheader("คำนวณพลังงาน เวลา และค่าไฟอัตโนมัติ")

station_labels = [
    f"{row['name']} ({row['provider']} | {row['kw']} kW | ห่าง ~{row['distance_straight_km']:.1f} กม.)"
    for _, row in df_nearby.iterrows()
]
chosen_idx = st.selectbox("เลือกสถานีเป้าหมาย", range(len(station_labels)), format_func=lambda i: station_labels[i])
chosen_station = df_nearby.iloc[chosen_idx]

# คำนวณระยะขับขี่จริงไปยังสถานีที่เลือก
if mode == "ค้นหาใกล้พิกัดปัจจุบัน (GPS / จุดอ้างอิง)":
    drive_km, drive_min = get_osrm_route(search_lat, search_lon, chosen_station["lat"], chosen_station["lon"])
else:
    drive_km, drive_min = route_km, route_min

col_s1, col_s2, col_s3, col_s4 = st.columns(4)
with col_s1:
    soc_start = st.slider("แบตเตอรี่ก่อนออกเดินทาง (%)", 5, 100, 55)
with col_s2:
    soc_target = st.slider("เป้าหมายการชาร์จ (%)", 10, 100, 80)
with col_s3:
    depart_time = st.time_input("เวลาออกเดินทาง", value=datetime.now().time())
with col_s4:
    is_holiday = st.checkbox("วันหยุดนักขัตฤกษ์", value=False)

depart_dt = datetime.combine(datetime.today(), depart_time)
arrival_dt = depart_dt + timedelta(minutes=drive_min)

used_kwh_drive = drive_km * consumption_rate
soc_drop_drive = (used_kwh_drive / battery_kwh) * 100.0
soc_arrival = max(0.0, soc_start - soc_drop_drive)

effective_target = max(soc_target, soc_arrival)
net_kwh_needed = battery_kwh * (effective_target - soc_arrival) / 100.0
billed_kwh = net_kwh_needed * (1.0 + charging_loss)

actual_charge_kw = min(float(chosen_station["kw"]), max_dc_kw)
charge_minutes = (billed_kwh / actual_charge_kw) * 60.0 if actual_charge_kw > 0 else 0.0

period, rate_baht, rule_reason, app_name = determine_tariff(chosen_station["provider"], arrival_dt, is_holiday)
total_cost = billed_kwh * rate_baht

m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางขับถึงสถานี", f"{drive_km:.1f} กม.", f"~{int(drive_min)} นาที")
m2.metric("แบตคงเหลือเมื่อถึงตู้", f"{soc_arrival:.1f}%", f"-{soc_drop_drive:.1f}%")
m3.metric("พลังงานที่ชาร์จ (รวม Loss)", f"{billed_kwh:.2f} kWh", f"ใช้เวลา ~{int(charge_minutes)} นาที")
m4.metric(f"ค่าไฟประมาณการ ({period})", f"{total_cost:.2f} บาท", f"{rate_baht:.2f} บ./kWh")

with st.expander("ดูรายละเอียดสูตรคำนวณและกฎอัตราค่าไฟที่ใช้", expanded=True):
    st.markdown(f"""
    * **สถานีที่เลือก:** {chosen_station['name']} | **ผู้ให้บริการ:** {chosen_station['provider']} (แอป: `{app_name}`)
    * **ที่อยู่:** {chosen_station['address'] if chosen_station['address'] else 'ไม่มีข้อมูลที่อยู่'}
    * **เวลาคาดว่าจะถึงตู้ชาร์จ:** `{arrival_dt.strftime('%H:%M น.')}` → เลือกเรต **{period}** อัตโนมัติ ({rule_reason})
    * **สูตรคำนวณพลังงาน:** `({battery_kwh} kWh × ({effective_target:.1f}% - {soc_arrival:.1f}%) / 100) × (1 + {charging_loss*100:.0f}% Loss) = {billed_kwh:.2f} kWh`
    * **สูตรคำนวณค่าใช้จ่าย:** `{billed_kwh:.2f} kWh × {rate_baht:.2f} บาท/kWh = {total_cost:.2f} บาท`
    """)

# --- บันทึกประวัติการชาร์จในหน้าเว็บ ---
if st.button("บันทึกประวัติการชาร์จรายการนี้"):
    st.session_state.charge_logs.append({
        "เวลา": arrival_dt.strftime("%Y-%m-%d %H:%M"),
        "สถานี": chosen_station["name"],
        "ค่าย": chosen_station["provider"],
        "ช่วงเวลา": period,
        "พลังงาน (kWh)": round(billed_kwh, 2),
        "ค่าไฟ (บาท)": round(total_cost, 2),
    })
    st.success("บันทึกรายการเรียบร้อยแล้ว")

if st.session_state.charge_logs:
    st.subheader("ประวัติการคำนวณ/ชาร์จในเซสชันนี้")
    st.dataframe(pd.DataFrame(st.session_state.charge_logs), use_container_width=True)
