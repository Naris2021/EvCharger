import os
import re
import math
from datetime import datetime, timedelta, timezone
import requests
import pandas as pd
import streamlit as st

try:
    from supabase import create_client, Client
    HAS_SUPABASE = True
except ImportError:
    HAS_SUPABASE = False

st.set_page_config(page_title="EV Route & Charging Planner TH", layout="wide")

# --- โซนเวลาประเทศไทย (UTC+7) ---
TH_TZ = timezone(timedelta(hours=7))

# --- ค่าเริ่มต้นโปรไฟล์รถ EV (Chery V23 Play) ---
DEFAULT_BATTERY_KWH = 59.93
DEFAULT_MAX_DC_KW = 85.0
DEFAULT_CHARGING_LOSS = 0.05
DEFAULT_CONSUMPTION_KWH_PER_KM = 0.165

# --- วันหยุดนักขัตฤกษ์ไทย (สำหรับตรวจสอบ Off-Peak อัตโนมัติ) ---
THAI_HOLIDAYS = {
    "01-01", "04-06", "04-13", "04-14", "04-15", "05-01", "05-04",
    "06-03", "07-28", "08-12", "10-13", "10-23", "12-05", "12-10", "12-31",
}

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

@st.cache_data(ttl=3600)
def geocode_place(query: str, longdo_key: str):
    """รองรับทั้งลิงก์ Google Maps (ย่อ/เต็ม), พิกัด lat,lon และชื่อสถานที่ ทำงานทันทีเมื่อพิมพ์"""
    q = query.strip()
    if not q:
        return None

    # 1. ลิงก์ Google Maps (maps.app.goo.gl / goo.gl / google.com/maps)
    if q.startswith(("http://", "https://")):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        final_url = q
        html_body = ""
        try:
            resp = requests.get(q, headers=headers, allow_redirects=True, timeout=10)
            final_url = resp.url
            html_body = resp.text[:15000]
        except Exception:
            pass

        place_name = "พิกัดจาก Google Maps"
        m_name = re.search(r"/maps/place/([^/@]+)", final_url)
        if m_name:
            try:
                place_name = requests.utils.unquote(m_name.group(1)).replace("+", " ")
            except Exception:
                pass

        patterns = [
            r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)",
            r"@(-?\d+\.\d+),(-?\d+\.\d+)",
            r"[?&]q=(-?\d+\.\d+),(-?\d+\.\d+)",
            r"[?&]ll=(-?\d+\.\d+),(-?\d+\.\d+)",
            r"center=(-?\d+\.\d+)%2C(-?\d+\.\d+)",
            r"center=(-?\d+\.\d+),(-?\d+\.\d+)",
        ]
        for source_str in (final_url, html_body):
            for pat in patterns:
                m = re.search(pat, source_str)
                if m:
                    lat, lon = float(m.group(1)), float(m.group(2))
                    if -90 <= lat <= 90 and -180 <= lon <= 180:
                        return lat, lon, place_name

    # 2. พิกัด lat, lon ตรงๆ
    if "," in q:
        parts = [p.strip() for p in q.split(",")]
        if len(parts) == 2:
            try:
                lat, lon = float(parts[0]), float(parts[1])
                return lat, lon, f"{lat:.5f}, {lon:.5f}"
            except ValueError:
                pass

    # 3. ค้นหาจาก Longdo Map Search API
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

    # 4. สำรองด้วย OpenStreetMap Nominatim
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

@st.cache_data(ttl=1800)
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

def determine_tariff_auto(provider: str, arrival_dt: datetime):
    """ตรวจสอบวันหยุดนักขัตฤกษ์ วันเสาร์-อาทิตย์ และเวลาถึงตู้ เพื่อเลือกเรต On-Peak / Off-Peak อัตโนมัติ"""
    info = PROVIDERS.get(provider, PROVIDERS["อื่นๆ"])
    weekday_th = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"][arrival_dt.weekday()]
    is_weekend = arrival_dt.weekday() >= 5
    is_holiday = arrival_dt.strftime("%m-%d") in THAI_HOLIDAYS
    hour = arrival_dt.hour

    if is_holiday:
        period = "Off-Peak"
        rate = info["off_peak"]
        reason = f"วัน{weekday_th}ที่ {arrival_dt.strftime('%d/%m/%Y')} ตรงกับวันหยุดนักขัตฤกษ์ (ใช้เรต Off-Peak ทั้งวัน)"
    elif info["weekend_off_peak"] and is_weekend:
        period = "Off-Peak"
        rate = info["off_peak"]
        reason = f"วัน{weekday_th} (วันหยุดสุดสัปดาห์ของค่าย {provider} ใช้เรต Off-Peak ทั้งวัน)"
    else:
        in_peak = any(start <= hour < end for start, end in info["peak_hours"])
        if in_peak:
            period = "On-Peak"
            rate = info["on_peak"]
            reason = f"วัน{weekday_th} เวลาถึงตู้ {arrival_dt.strftime('%H:%M')} น. อยู่ในช่วง On-Peak (09:00–22:00 น.)"
        else:
            period = "Off-Peak"
            rate = info["off_peak"]
            reason = f"วัน{weekday_th} เวลาถึงตู้ {arrival_dt.strftime('%H:%M')} น. อยู่ในช่วง Off-Peak (22:00–09:00 น.)"

    return period, rate, reason, info

def find_waypoints_along_route(df_all: pd.DataFrame, olat: float, olon: float, dlat: float, dlon: float, total_km: float, max_range_km: float):
    stops_needed = max(1, int(total_km // (max_range_km * 0.75)))
    recommendations = []
    for step in range(1, stops_needed + 1):
        frac = step / (stops_needed + 1)
        mid_lat = olat + (dlat - olat) * frac
        mid_lon = olon + (dlon - olon) * frac
        df_tmp = df_all.copy()
        df_tmp["dist_mid"] = df_tmp.apply(lambda r: haversine_km(mid_lat, mid_lon, r["lat"], r["lon"]), axis=1)
        fast_df = df_tmp[df_tmp["kw"] >= 50].sort_values("dist_mid")
        cand = fast_df.iloc[0] if not fast_df.empty else df_tmp.sort_values("dist_mid").iloc[0]
        recommendations.append((step, frac * total_km, cand))
    return recommendations

# --- Session State ---
if "origin_text" not in st.session_state:
    st.session_state.origin_text = "สุขุมวิท 85 กรุงเทพ"
if "dest_text" not in st.session_state:
    st.session_state.dest_text = ""
if "charge_logs" not in st.session_state:
    st.session_state.charge_logs = []

# --- Sidebar: การตั้งค่ารถยนต์และฐานข้อมูล ---
st.sidebar.header("ตั้งค่ารถยนต์ EV & ฐานข้อมูล")
supabase_url = get_secret("SUPABASE_URL")
supabase_key = get_secret("SUPABASE_KEY")
longdo_key = get_secret("LONGDO_API_KEY")

df_stations = load_stations_from_supabase(supabase_url, supabase_key)
st.sidebar.success(f"ฐานข้อมูล Supabase: พร้อมใช้งาน {len(df_stations):,} สถานี")

st.sidebar.divider()
battery_kwh = st.sidebar.number_input("ความจุแบตเตอรี่ (kWh)", value=DEFAULT_BATTERY_KWH, min_value=10.0, step=0.5)
max_dc_kw = st.sidebar.number_input("กำลังชาร์จ DC สูงสุดของรถ (kW)", value=DEFAULT_MAX_DC_KW, min_value=7.0, step=5.0)
charging_loss = st.sidebar.slider("Charging Loss (%)", 0, 15, int(DEFAULT_CHARGING_LOSS * 100)) / 100.0
consumption_rate = st.sidebar.number_input("อัตราสิ้นเปลืองเฉลี่ย (kWh/กม.)", value=DEFAULT_CONSUMPTION_KWH_PER_KM, min_value=0.08, max_value=0.40, step=0.005, format="%.3f")

# --- Main UI (ทำงานอัตโนมัติทันทีที่พิมพ์ข้อมูลเสร็จ ไม่ต้องกดปุ่ม) ---
st.title("EV Route & Charging Calculator (Thailand)")
st.caption("พิมพ์ชื่อสถานที่ พิกัด หรือวางลิงก์ Google Maps แล้วกด Enter ระบบจะคำนวณเส้นทาง ค้นหาจุดชาร์จ และคิดเรตค่าไฟอัตโนมัติทันที")

col_o, col_d = st.columns(2)
with col_o:
    origin_input = st.text_input(
        "ต้นทาง (ชื่อสถานที่ / พิกัด / ลิงก์ Google Maps)",
        value=st.session_state.origin_text,
        placeholder="เช่น สุขุมวิท 85 กรุงเทพ หรือ https://maps.app.goo.gl/...",
    )
    st.session_state.origin_text = origin_input

with col_d:
    dest_input = st.text_input(
        "ปลายทาง (เว้นว่างไว้หากต้องการหาสถานีรอบต้นทางอย่างเดียว)",
        value=st.session_state.dest_text,
        placeholder="เช่น หัวหิน หรือ https://maps.app.goo.gl/...",
    )
    st.session_state.dest_text = dest_input

col_f1, col_f2 = st.columns([1, 1])
with col_f1:
    radius_km = st.slider("รัศมีค้นหาสถานีรอบจุดหมาย (กม.)", 5, 100, 25)
with col_f2:
    provider_options = ["ทั้งหมด"] + sorted(df_stations["provider"].unique().tolist())
    selected_provider_filter = st.selectbox("กรองตามผู้ให้บริการ", provider_options)

# --- ประมวลผลพิกัดและเส้นทางอัตโนมัติทันที ---
geo_o = geocode_place(origin_input, longdo_key) if origin_input.strip() else None
geo_d = geocode_place(dest_input, longdo_key) if dest_input.strip() else None

has_route = False
route_km, route_min = 0.0, 0.0

if geo_o and geo_d:
    olat, olon, oname = geo_o
    dlat, dlon, dname = geo_d
    route_km, route_min = get_osrm_route(olat, olon, dlat, dlon)
    has_route = True
    search_lat, search_lon = dlat, dlon
    st.info(f"เส้นทาง: **{oname}** → **{dname}** | ระยะทางขับขี่ประมาณ **{route_km:.1f} กม.** (~{int(route_min)} นาที)")

    full_range_km = battery_kwh / consumption_rate
    if route_km > full_range_km * 0.8:
        waypoints = find_waypoints_along_route(df_stations, olat, olon, dlat, dlon, route_km, full_range_km)
        if waypoints:
            with st.expander(f"แนะนำจุดแวะชาร์จระหว่างทางอัตโนมัติ ({len(waypoints)} จุดสำหรับระยะทาง {route_km:.0f} กม.)", expanded=True):
                for step_no, km_mark, wp in waypoints:
                    st.markdown(f"- **จุดแวะที่ {step_no} (ช่วง กม.ที่ ~{km_mark:.0f}):** {wp['name']} (`{wp['provider']}` | {wp['kw']} kW)")
elif geo_o:
    search_lat, search_lon, oname = geo_o
    st.info(f"จุดอ้างอิงปัจจุบัน: **{oname}** (`{search_lat:.5f}, {search_lon:.5f}`)")
elif geo_d:
    search_lat, search_lon, dname = geo_d
    st.info(f"จุดอ้างอิงปลายทาง: **{dname}** (`{search_lat:.5f}, {search_lon:.5f}`)")
else:
    search_lat, search_lon = 13.7020, 100.6015
    st.warning("ไม่พบพิกัดที่พิมพ์ ระบบแสดงสถานีรอบพื้นที่เริ่มต้น (สุขุมวิท 85) แทน")

# --- ค้นหาและจัดเรียงสถานีใกล้จุดหมาย ---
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

st.subheader(f"สถานีชาร์จที่พบ ({len(df_nearby)} แห่งใกล้จุดหมาย)")
st.map(df_nearby[["lat", "lon"]])

# --- คำนวณพลังงาน เวลา และเรตค่าไฟอัตโนมัติ ---
st.divider()
st.subheader("คำนวณพลังงาน เวลา และค่าไฟอัตโนมัติ")

station_labels = [
    f"{row['name']} ({row['provider']} | {row['kw']} kW | ห่าง ~{row['distance_straight_km']:.1f} กม.)"
    for _, row in df_nearby.iterrows()
]
chosen_idx = st.selectbox("เลือกสถานีเป้าหมาย", range(len(station_labels)), format_func=lambda i: station_labels[i])
chosen_station = df_nearby.iloc[chosen_idx]

if has_route:
    drive_km, drive_min = route_km, route_min
else:
    drive_km, drive_min = get_osrm_route(search_lat, search_lon, chosen_station["lat"], chosen_station["lon"])

col_s1, col_s2 = st.columns(2)
with col_s1:
    soc_start = st.slider("แบตเตอรี่ก่อนออกเดินทาง (%)", 5, 100, 55)
with col_s2:
    soc_target = st.slider("เป้าหมายการชาร์จ (%)", 10, 100, 80)

# คำนวณเวลาปัจจุบันตามเวลาไทย (UTC+7) และตรวจสอบวันหยุด/ช่วงเวลาอัตโนมัติ
depart_dt = datetime.now(TH_TZ)
arrival_dt = depart_dt + timedelta(minutes=drive_min)

used_kwh_drive = drive_km * consumption_rate
soc_drop_drive = (used_kwh_drive / battery_kwh) * 100.0
soc_arrival = max(0.0, soc_start - soc_drop_drive)

effective_target = max(soc_target, soc_arrival)
net_kwh_needed = battery_kwh * (effective_target - soc_arrival) / 100.0
billed_kwh = net_kwh_needed * (1.0 + charging_loss)

actual_charge_kw = min(float(chosen_station["kw"]), max_dc_kw)
charge_minutes = (billed_kwh / actual_charge_kw) * 60.0 if actual_charge_kw > 0 else 0.0

period, rate_baht, rule_reason, provider_info = determine_tariff_auto(chosen_station["provider"], arrival_dt)
total_cost = billed_kwh * rate_baht

m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางขับถึงสถานี", f"{drive_km:.1f} กม.", f"~{int(drive_min)} นาที")
m2.metric("แบตคงเหลือเมื่อถึงตู้", f"{soc_arrival:.1f}%", f"-{soc_drop_drive:.1f}%")
m3.metric("พลังงานที่ชาร์จ (รวม Loss)", f"{billed_kwh:.2f} kWh", f"ใช้เวลา ~{int(charge_minutes)} นาที")
m4.metric(f"ค่าไฟอัตโนมัติ ({period})", f"{total_cost:.2f} บาท", f"{rate_baht:.2f} บ./kWh")

with st.expander("รายละเอียดการตรวจสอบวันหยุด ช่วงเวลา On-Peak / Off-Peak และสูตรคำนวณ", expanded=True):
    st.markdown(f"""
    * **สถานีที่เลือก:** {chosen_station['name']} | **ผู้ให้บริการ:** {chosen_station['provider']} (แอปสั่งชาร์จ: `{provider_info['app']}`)
    * **อัตราค่าไฟมาตรฐานของค่าย {chosen_station['provider']}:** On-Peak `{provider_info['on_peak']:.2f} บาท/kWh` | Off-Peak `{provider_info['off_peak']:.2f} บาท/kWh`
    * **การตรวจสอบวันและเวลาอัตโนมัติ:** ออกเดินทางเวลา `{depart_dt.strftime('%H:%M น.')}` → คาดว่าถึงตู้ชาร์จเวลา `{arrival_dt.strftime('%H:%M น.')}`
      * **ผลการตรวจสอบ:** {rule_reason} → ระบบเลือกใช้เรต **{period} ({rate_baht:.2f} บาท/kWh)** อัตโนมัติ
    * **สูตรคำนวณพลังงานรวม Loss:** `({battery_kwh} kWh × ({effective_target:.1f}% - {soc_arrival:.1f}%) / 100) × (1 + {charging_loss*100:.0f}% Loss) = {billed_kwh:.2f} kWh`
    * **สูตรคำนวณค่าใช้จ่ายสุทธิ:** `{billed_kwh:.2f} kWh × {rate_baht:.2f} บาท/kWh = {total_cost:.2f} บาท`
    """)

# --- บันทึกประวัติอัตโนมัติในหน้าเว็บเมื่อเลือกสถานีหรือเปลี่ยนค่า ---
current_entry = {
    "เวลาถึงตู้": arrival_dt.strftime("%Y-%m-%d %H:%M"),
    "สถานี": chosen_station["name"],
    "ค่าย": chosen_station["provider"],
    "เรตที่ใช้": f"{period} ({rate_baht:.2f} บ.)",
    "พลังงาน (kWh)": round(billed_kwh, 2),
    "ค่าไฟ (บาท)": round(total_cost, 2),
}

if not st.session_state.charge_logs or (
    st.session_state.charge_logs[-1]["สถานี"] != current_entry["สถานี"]
    or st.session_state.charge_logs[-1]["ค่าไฟ (บาท)"] != current_entry["ค่าไฟ (บาท)"]
):
    st.session_state.charge_logs.append(current_entry)

st.subheader("ประวัติการคำนวณล่าสุดในเซสชันนี้")
st.dataframe(pd.DataFrame(st.session_state.charge_logs[::-1]), use_container_width=True)
