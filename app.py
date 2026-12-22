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

# --- โปรไฟล์รถยนต์ไฟฟ้า (EV) ในประเทศไทย ---
EV_PRESETS = {
    "Chery V23 Play (ค่าเริ่มต้น)": (59.93, 85.0, 0.165),
    "BYD Dolphin Standard": (44.90, 60.0, 0.140),
    "BYD Dolphin Extended": (60.48, 88.0, 0.145),
    "BYD ATTO 3 Standard": (49.92, 70.0, 0.155),
    "BYD ATTO 3 Extended": (60.48, 80.0, 0.160),
    "BYD Seal Dynamic": (61.44, 110.0, 0.150),
    "BYD Seal Premium / Performance": (82.56, 150.0, 0.165),
    "BYD M6": (71.80, 115.0, 0.170),
    "NETA V / NETA V-II": (36.10, 60.0, 0.135),
    "NETA X": (62.00, 100.0, 0.160),
    "MG4 Electric Standard": (51.00, 88.0, 0.150),
    "MG4 Electric Long Range": (64.00, 140.0, 0.155),
    "MG EP / MG ES": (50.30, 87.0, 0.160),
    "MG ZS EV": (50.30, 92.0, 0.165),
    "MG Maxus 9": (90.00, 120.0, 0.210),
    "ORA Good Cat 400 Pro": (47.80, 60.0, 0.145),
    "ORA Good Cat 500 Ultra": (63.10, 60.0, 0.150),
    "ORA 07": (83.50, 88.0, 0.160),
    "Deepal S07": (66.80, 92.0, 0.165),
    "Deepal L07": (66.80, 92.0, 0.155),
    "Deepal S05": (56.10, 150.0, 0.155),
    "Changan Lumin": (28.08, 35.0, 0.115),
    "AION Y Plus": (63.20, 80.0, 0.155),
    "AION ES": (55.20, 75.0, 0.150),
    "AION V": (75.30, 180.0, 0.165),
    "Jaecoo 6 EV": (69.80, 80.0, 0.180),
    "Omoda C5 EV": (61.00, 80.0, 0.160),
    "Geely EX5": (60.22, 100.0, 0.155),
    "Tesla Model 3 RWD": (60.00, 170.0, 0.140),
    "Tesla Model 3 Long Range": (75.00, 250.0, 0.145),
    "Tesla Model Y RWD": (60.00, 170.0, 0.155),
    "Tesla Model Y Long Range": (75.00, 250.0, 0.160),
    "ZEEKR X": (66.00, 150.0, 0.165),
    "ZEEKR 009": (116.00, 310.0, 0.220),
    "XPENG G6 Standard": (66.00, 215.0, 0.155),
    "XPENG G6 Long Range": (87.50, 280.0, 0.160),
    "Hyundai IONIQ 5": (72.60, 235.0, 0.170),
    "KIA EV6": (77.40, 235.0, 0.170),
    "Volvo EX30": (69.00, 153.0, 0.160),
    "กำหนดค่าเอง (Custom)": (59.93, 85.0, 0.165),
}

DEFAULT_CHARGING_LOSS = 0.05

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
    {"name": "EA Anywhere สุขุมวิท 62", "provider": "EA Anywhere", "lat": 13.6968, "lon": 100.6054, "kw": 22, "address": "พระโขนง กรุงเทพมหานคร"},
]

VALID_EV_TERMS = (
    "ชาร์จ", "EV", "VOLTA", "PLUZ", "ELEX", "ANYWHERE",
    "CHARGE", "SUPERCHARGER", "EVOLT", "SHARGE", "IGREEN", "MG SUPER", "ALTERVIM", "REVERSHARGER"
)

def get_secret(key: str, default: str = "") -> str:
    try:
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return str(os.environ.get(key, default)).strip()

def get_ev_provider_app_links(station_name: str, provider_name: str = "") -> tuple[str, str, str]:
    """คืนค่า (ชื่อแอป, ลิงก์ iOS App Store, ลิงก์ Android Google Play) สำหรับเปิดแอปค่ายชาร์จโดยตรง"""
    combined = f"{provider_name} {station_name}".upper()

    if "PEA" in combined or "VOLTA" in combined:
        return (
            "PEA VOLTA",
            "https://apps.apple.com/th/app/pea-volta/id1503297093",
            "https://play.google.com/store/apps/details?id=com.pea.peavolta",
        )
    elif "PTT" in combined or "PLUZ" in combined or "ปตท" in combined:
        return (
            "EV Station PluZ",
            "https://apps.apple.com/th/app/ev-station-pluz-pluz-happiness/id6535679105",
            "https://play.google.com/store/apps/details?id=com.pttor.evstationpluz",
        )
    elif "ELEX" in combined or "EGAT" in combined or "กฟผ" in combined:
        return (
            "EleXA",
            "https://apps.apple.com/th/app/elexa/id1557651291",
            "https://play.google.com/store/apps/details?id=egat.smd.ev",
        )
    elif "EA " in combined or "ANYWHERE" in combined:
        return (
            "EA Anywhere",
            "https://apps.apple.com/th/app/e-anywhere/id6480576942",
            "https://play.google.com/store/apps/details?id=evapp.eaanywhere",
        )
    elif "IGREEN" in combined:
        return (
            "iGreen+",
            "https://apps.apple.com/th/app/igreen/id6459449843",
            "https://play.google.com/store/apps/details?id=uni.UNIBB6F75A",
        )
    elif "EVOLT" in combined:
        return (
            "EVolt",
            "https://apps.apple.com/th/app/evolt/id1471528625",
            "https://play.google.com/store/apps/details?id=th.evolt.echarge",
        )
    elif "REVER" in combined or "SHARGE" in combined:
        return (
            "RÊVERSHARGER",
            "https://apps.apple.com/th/app/reversharger/id1492566430",
            "https://play.google.com/store/apps/details?id=com.sharge.shargeapp",
        )
    elif "TESLA" in combined or "SUPERCHARGER" in combined:
        return (
            "Tesla",
            "https://apps.apple.com/th/app/tesla/id582007913",
            "https://play.google.com/store/apps/details?id=com.teslamotors.tesla",
        )
    else:
        query = requests.utils.quote(f"{station_name} สถานีชาร์จ EV")
        search_url = f"https://www.google.com/search?q={query}"
        return f"ค้นหา '{station_name}'", search_url, search_url

def is_valid_ev_name(name: str) -> bool:
    n = str(name).upper()
    return any(term in n for term in VALID_EV_TERMS)

def infer_charger_info(row: pd.Series) -> tuple[str, str]:
    kw = int(row.get("kw", 120))
    name = str(row.get("name", "")).upper()
    provider = str(row.get("provider", ""))

    if kw >= 25 or any(tag in name for tag in ("DC", "FAST", "SUPERCHARGER", "VOLTA", "PLUZ", "ELEX", "120", "150", "160", "180", "250", "50", "60")):
        charge_cat = "DC Fast Charge"
        if "TESLA" in name or provider == "Tesla Supercharger":
            connector = "CCS2 / NACS (DC)"
        elif "CHADEMO" in name:
            connector = "CCS2 + CHAdeMO"
        else:
            connector = "CCS2 (DC)"
    else:
        charge_cat = "AC Normal Charge"
        connector = "Type 2 (AC)"

    return charge_cat, connector

@st.cache_data(ttl=1800)
def load_stations_from_supabase(url: str, key: str) -> pd.DataFrame:
    if not HAS_SUPABASE or not url or not key:
        df = pd.DataFrame(FALLBACK_STATIONS)
    else:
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

            df = pd.DataFrame(all_rows) if all_rows else pd.DataFrame(FALLBACK_STATIONS)
        except Exception as e:
            st.sidebar.warning(f"เชื่อมต่อ Supabase ไม่สำเร็จ ใช้ข้อมูลสำรองแทน ({e})")
            df = pd.DataFrame(FALLBACK_STATIONS)

    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df["kw"] = pd.to_numeric(df["kw"], errors="coerce").fillna(120).astype(int)
    df["provider"] = df["provider"].fillna("อื่นๆ")
    df["address"] = df["address"].fillna("")
    df = df.dropna(subset=["name", "lat", "lon"])

    df = df[(df["lat"].between(5.5, 20.6)) & (df["lon"].between(97.3, 105.7))]
    df = df[df["name"].apply(is_valid_ev_name)].reset_index(drop=True)

    if df.empty:
        df = pd.DataFrame(FALLBACK_STATIONS)

    parsed = df.apply(infer_charger_info, axis=1)
    df["charge_type"] = [p[0] for p in parsed]
    df["connector"] = [p[1] for p in parsed]
    return df

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def normalize_thai_query(text: str) -> str:
    t = text.strip()
    typos = {
        "สุขุวิท": "สุขุมวิท",
        "ประจวบคีรีขัน": "ประจวบคีรีขันธ์",
        "เพชรบุร": "เพชรบุรี",
        "กรุงเทพฯ": "กรุงเทพมหานคร",
    }
    for wrong, right in typos.items():
        if wrong in t and right not in t:
            t = t.replace(wrong, right)
    return t

def _search_longdo(keyword: str, longdo_key: str):
    if not longdo_key:
        return None
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://map.longdo.com/"}
    for endpoint in (
        "https://search.longdo.com/mapsearch/json/search",
        "https://search.longdo.com/smartsearch/json/search",
    ):
        try:
            resp = requests.get(
                endpoint,
                params={"keyword": keyword, "limit": 1, "key": longdo_key},
                headers=headers,
                timeout=8,
            )
            if resp.status_code == 200 and resp.text.strip().startswith("{"):
                data = resp.json().get("data", [])
                if data and data[0].get("lat") is not None and data[0].get("lon") is not None:
                    return float(data[0]["lat"]), float(data[0]["lon"]), data[0].get("name", keyword)
        except Exception:
            pass
    return None

def _search_nominatim(keyword: str):
    headers = {"User-Agent": "EVPlannerTH/2.0 (contact: admin@evplanner.local)"}
    for query_str in (keyword, f"{keyword} ประเทศไทย"):
        try:
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query_str, "format": "json", "limit": 1, "countrycodes": "th"},
                headers=headers,
                timeout=8,
            )
            if resp.status_code == 200:
                data = resp.json()
                if data:
                    return float(data[0]["lat"]), float(data[0]["lon"]), data[0].get("display_name", keyword).split(",")[0]
        except Exception:
            pass
    return None

def _search_photon(keyword: str):
    try:
        resp = requests.get(
            "https://photon.komoot.io/api/",
            params={"q": f"{keyword} Thailand", "limit": 1},
            headers={"User-Agent": "EVPlannerTH/2.0"},
            timeout=8,
        )
        if resp.status_code == 200:
            feats = resp.json().get("features", [])
            if feats:
                coords = feats[0]["geometry"]["coordinates"]
                props = feats[0].get("properties", {})
                name = props.get("name") or props.get("street") or props.get("city") or keyword
                return float(coords[1]), float(coords[0]), name
    except Exception:
        pass
    return None

@st.cache_data(ttl=3600, show_spinner=False)
def geocode_place(query: str, longdo_key: str):
    raw_q = query.strip()
    if not raw_q:
        return None

    if raw_q.startswith(("http://", "https://")):
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        final_url = raw_q
        html_body = ""
        try:
            resp = requests.get(raw_q, headers=headers, allow_redirects=True, timeout=10)
            final_url = resp.url
            html_body = resp.text[:25000]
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
            r"[?&]q=(-?\d+\.\d+),(-?\d+\.\d+)",
            r"[?&]ll=(-?\d+\.\d+),(-?\d+\.\d+)",
            r"center=(-?\d+\.\d+)%2C(-?\d+\.\d+)",
            r"center=(-?\d+\.\d+),(-?\d+\.\d+)",
            r"@(-?\d+\.\d+),(-?\d+\.\d+)",
        ]
        for source_str in (final_url, html_body):
            for pat in patterns:
                m = re.search(pat, source_str)
                if m:
                    lat, lon = float(m.group(1)), float(m.group(2))
                    if -90 <= lat <= 90 and -180 <= lon <= 180:
                        return lat, lon, place_name

    if "," in raw_q:
        parts = [p.strip() for p in raw_q.split(",")]
        if len(parts) == 2:
            try:
                lat, lon = float(parts[0]), float(parts[1])
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    return lat, lon, f"{lat:.5f}, {lon:.5f}"
            except ValueError:
                pass

    clean_q = normalize_thai_query(raw_q)
    candidates = [clean_q]
    if clean_q != raw_q:
        candidates.append(raw_q)
    first_token = clean_q.split()[0] if len(clean_q.split()) > 1 else ""
    if first_token and len(first_token) >= 3 and first_token not in candidates:
        candidates.append(first_token)

    for cand in candidates:
        res = _search_longdo(cand, longdo_key)
        if res:
            return res

    for cand in candidates:
        res = _search_photon(cand)
        if res:
            return res

    for cand in candidates:
        res = _search_nominatim(cand)
        if res:
            return res

    return None

@st.cache_data(ttl=1800, show_spinner=False)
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
        fast_df = df_tmp[df_tmp["charge_type"] == "DC Fast Charge"].sort_values("dist_mid")
        cand = fast_df.iloc[0] if not fast_df.empty else df_tmp.sort_values("dist_mid").iloc[0]
        recommendations.append((step, frac * total_km, cand))
    return recommendations

# --- Callback: อัปเดตพิกัดจากลิงก์/ชื่อสถานที่ และรีเซ็ตตัวเลือกสถานี ---
def on_quick_place_change():
    q = st.session_state.get("quick_place_input", "").strip()
    if not q:
        return
    lk = get_secret("LONGDO_API_KEY")
    geo = geocode_place(q, lk)
    if geo:
        st.session_state["gps_lat_val"] = float(geo[0])
        st.session_state["gps_lon_val"] = float(geo[1])
        st.session_state["gps_coord_ver"] = st.session_state.get("gps_coord_ver", 0) + 1
        st.session_state["quick_place_status"] = ("ok", f"พิกัดจุดอ้างอิง: **{geo[2]}** (`{geo[0]:.6f}, {geo[1]:.6f}`)")
        st.session_state["target_station_selector"] = 0
    else:
        st.session_state["quick_place_status"] = ("err", f"ไม่พบพิกัดของ '{q}' กรุณาลองพิมพ์ชื่อให้ชัดเจนขึ้นหรือวางลิงก์ Google Maps")

def reset_selected_station():
    st.session_state["target_station_selector"] = 0

# --- Initialize Session State Keys ---
if "gps_lat_val" not in st.session_state:
    st.session_state.gps_lat_val = 13.7020
if "gps_lon_val" not in st.session_state:
    st.session_state.gps_lon_val = 100.6015
if "gps_coord_ver" not in st.session_state:
    st.session_state.gps_coord_ver = 0
if "quick_place_status" not in st.session_state:
    st.session_state.quick_place_status = None
if "origin_input" not in st.session_state:
    st.session_state.origin_input = "สุขุมวิท 85 กรุงเทพ"
if "dest_input" not in st.session_state:
    st.session_state.dest_input = "หัวหิน ประจวบคีรีขันธ์"
if "charge_logs" not in st.session_state:
    st.session_state.charge_logs = []
if "show_history_panel" not in st.session_state:
    st.session_state.show_history_panel = False

# --- Sidebar: ตั้งค่ารถยนต์ EV (เลือกรุ่น + ปุ่มล็อก) และฐานข้อมูล ---
st.sidebar.header("ตั้งค่ารถยนต์ EV & ฐานข้อมูล")
supabase_url = get_secret("SUPABASE_URL")
supabase_key = get_secret("SUPABASE_KEY")
longdo_key = get_secret("LONGDO_API_KEY")

df_stations = load_stations_from_supabase(supabase_url, supabase_key)
st.sidebar.success(f"ฐานข้อมูล Supabase: พร้อมใช้งาน {len(df_stations):,} สถานี")

st.sidebar.divider()
lock_car = st.sidebar.checkbox("ล็อกรุ่นรถและสเปกที่ใช้งาน", value=True, key="lock_car_spec")
selected_car = st.sidebar.selectbox(
    "เลือกรุ่นรถ EV",
    list(EV_PRESETS.keys()),
    index=0,
    disabled=lock_car,
    key="selected_car_model",
)
preset_bat, preset_dc, preset_cons = EV_PRESETS[selected_car]

battery_kwh = st.sidebar.number_input(
    "ความจุแบตเตอรี่ (kWh)",
    value=float(preset_bat),
    min_value=10.0,
    step=0.5,
    disabled=lock_car,
)
max_dc_kw = st.sidebar.number_input(
    "กำลังชาร์จ DC สูงสุดของรถ (kW)",
    value=float(preset_dc),
    min_value=7.0,
    step=5.0,
    disabled=lock_car,
)
charging_loss = st.sidebar.slider(
    "Charging Loss (%)",
    0,
    15,
    int(DEFAULT_CHARGING_LOSS * 100),
    disabled=lock_car,
) / 100.0
consumption_rate = st.sidebar.number_input(
    "อัตราสิ้นเปลืองเฉลี่ย (kWh/กม.)",
    value=float(preset_cons),
    min_value=0.08,
    max_value=0.40,
    step=0.005,
    format="%.3f",
    disabled=lock_car,
)

# --- Main UI ---
st.title("EV Route & Charging Calculator (Thailand)")

mode = st.radio(
    "เลือกโหมดค้นหาและการเดินทาง",
    ["ค้นหาใกล้พิกัดปัจจุบัน (GPS / ลิงก์ Google Maps)", "วางแผนเส้นทาง (ต้นทาง → ปลายทาง)"],
    horizontal=True,
    key="nav_mode_radio",
    on_change=reset_selected_station,
)

search_lat, search_lon = float(st.session_state.gps_lat_val), float(st.session_state.gps_lon_val)
start_lat, start_lon = float(st.session_state.gps_lat_val), float(st.session_state.gps_lon_val)
dest_lat, dest_lon = None, None
route_km, route_min = 0.0, 0.0
has_route = False

if mode == "ค้นหาใกล้พิกัดปัจจุบัน (GPS / ลิงก์ Google Maps)":
    st.text_input(
        "วางลิงก์ Google Maps (เช่น https://maps.app.goo.gl/...) หรือพิมพ์ชื่อสถานที่ (ทำงานทันทีเมื่อกรอกเสร็จ)",
        key="quick_place_input",
        on_change=on_quick_place_change,
        placeholder="เช่น https://maps.app.goo.gl/S5pLBFAn92cufYBU9 หรือ เซ็นทรัลบางนา",
    )
    if st.session_state.quick_place_status:
        st_type, st_msg = st.session_state.quick_place_status
        if st_type == "ok":
            st.success(st_msg)
        else:
            st.error(st_msg)

    ver = st.session_state.gps_coord_ver
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        lat_val = st.number_input(
            "ละติจูด (Latitude)",
            value=float(st.session_state.gps_lat_val),
            format="%.6f",
            key=f"gps_lat_widget_{ver}",
            on_change=reset_selected_station,
        )
    with c2:
        lon_val = st.number_input(
            "ลองจิจูด (Longitude)",
            value=float(st.session_state.gps_lon_val),
            format="%.6f",
            key=f"gps_lon_widget_{ver}",
            on_change=reset_selected_station,
        )
    with c3:
        radius_km = st.slider(
            "รัศมีค้นหา (กม.)",
            min_value=1,
            max_value=200,
            value=25,
            key="gps_radius_slider",
            on_change=reset_selected_station,
        )

    st.session_state.gps_lat_val = float(lat_val)
    st.session_state.gps_lon_val = float(lon_val)
    search_lat, search_lon = float(lat_val), float(lon_val)
    start_lat, start_lon = float(lat_val), float(lon_val)

else:
    col_o, col_d = st.columns(2)
    with col_o:
        origin_val = st.text_input(
            "ต้นทาง (ชื่อสถานที่ / พิกัด / ลิงก์ Google Maps)",
            key="origin_input",
            on_change=reset_selected_station,
        )
    with col_d:
        dest_val = st.text_input(
            "ปลายทาง (ชื่อสถานที่ / พิกัด / ลิงก์ Google Maps)",
            key="dest_input",
            on_change=reset_selected_station,
        )

    radius_km = st.slider("รัศมีค้นหาสถานีรอบปลายทาง (กม.)", 5, 200, 30, key="route_radius_slider", on_change=reset_selected_station)

    geo_o = geocode_place(origin_val, longdo_key)
    geo_d = geocode_place(dest_val, longdo_key)

    if geo_o and geo_d:
        olat, olon, oname = geo_o
        dlat, dlon, dname = geo_d
        route_km, route_min = get_osrm_route(olat, olon, dlat, dlon)
        has_route = True
        search_lat, search_lon = float(dlat), float(dlon)
        start_lat, start_lon = float(olat), float(olon)
        dest_lat, dest_lon = float(dlat), float(dlon)
        st.info(f"เส้นทางตรง: **{oname}** → **{dname}** | ระยะทางขับขี่ประมาณ **{route_km:.1f} กม.** (~{int(route_min)} นาที)")

        full_range_km = battery_kwh / consumption_rate
        if route_km > full_range_km * 0.8:
            waypoints = find_waypoints_along_route(df_stations, olat, olon, dlat, dlon, route_km, full_range_km)
            if waypoints:
                with st.expander(f"แนะนำจุดแวะชาร์จระหว่างทางอัตโนมัติ ({len(waypoints)} จุดสำหรับระยะทาง {route_km:.0f} กม.)", expanded=True):
                    for step_no, km_mark, wp in waypoints:
                        wp_nav = f"https://www.google.com/maps/dir/?api=1&destination={wp['lat']},{wp['lon']}"
                        st.markdown(f"- **จุดแวะที่ {step_no} (ช่วง กม.ที่ ~{km_mark:.0f}):** {wp['name']} (`{wp['provider']}` | **{wp['charge_type']}** {wp['connector']} {wp['kw']} kW) — [นำทาง Google Maps]({wp_nav})")
    else:
        missing_parts = []
        if not geo_o:
            missing_parts.append(f"ต้นทาง (`{origin_val}`)")
        if not geo_d:
            missing_parts.append(f"ปลายทาง (`{dest_val}`)")
        st.warning(f"ไม่พบพิกัดของ {' และ '.join(missing_parts)} กรุณาตรวจสอบชื่อสถานที่หรือลิงก์อีกครั้ง")

# --- กรองตามผู้ให้บริการ และตัวเลือก Sort Type Charger ---
col_f1, col_f2 = st.columns(2)
with col_f1:
    provider_options = ["ทั้งหมด"] + sorted(df_stations["provider"].unique().tolist())
    selected_provider_filter = st.selectbox("กรองตามผู้ให้บริการ", provider_options, key="provider_filter_box", on_change=reset_selected_station)
with col_f2:
    sort_option = st.selectbox(
        "Sort Type Charger (เรียงลำดับตามประเภทหัวชาร์จ)",
        [
            "ระยะทาง (ใกล้ → ไกล)",
            "DC Fast Charge ก่อน (ใกล้ → ไกล)",
            "AC Normal Charge ก่อน (ใกล้ → ไกล)",
            "กำลังไฟ kW (สูง → ต่ำ)",
        ],
        key="sort_charger_box",
        on_change=reset_selected_station,
    )

df_calc = df_stations.copy()
if selected_provider_filter != "ทั้งหมด":
    df_calc = df_calc[df_calc["provider"] == selected_provider_filter]

df_calc["distance_straight_km"] = df_calc.apply(
    lambda r: haversine_km(search_lat, search_lon, r["lat"], r["lon"]), axis=1
)

def apply_charger_sort(df_in: pd.DataFrame) -> pd.DataFrame:
    df_s = df_in.copy()
    if sort_option == "DC Fast Charge ก่อน (ใกล้ → ไกล)":
        df_s["type_rank"] = df_s["charge_type"].map({"DC Fast Charge": 0, "AC Normal Charge": 1}).fillna(2)
        return df_s.sort_values(["type_rank", "distance_straight_km"]).drop(columns=["type_rank"])
    elif sort_option == "AC Normal Charge ก่อน (ใกล้ → ไกล)":
        df_s["type_rank"] = df_s["charge_type"].map({"AC Normal Charge": 0, "DC Fast Charge": 1}).fillna(2)
        return df_s.sort_values(["type_rank", "distance_straight_km"]).drop(columns=["type_rank"])
    elif sort_option == "กำลังไฟ kW (สูง → ต่ำ)":
        return df_s.sort_values(["kw", "distance_straight_km"], ascending=[False, True])
    return df_s.sort_values("distance_straight_km")

df_in_radius = df_calc[df_calc["distance_straight_km"] <= radius_km]
if df_in_radius.empty:
    st.warning(f"ไม่พบสถานีในรัศมี {radius_km} กม. ระบบแสดง 15 สถานีที่ใกล้ที่สุดแทน")
    df_nearby = apply_charger_sort(df_calc.sort_values("distance_straight_km").head(15)).reset_index(drop=True)
else:
    df_nearby = apply_charger_sort(df_in_radius).reset_index(drop=True)

st.subheader(f"สถานีชาร์จที่พบในรัศมี {radius_km} กม. ({len(df_nearby)} แห่งใกล้พิกัด `{search_lat:.4f}, {search_lon:.4f}`)")
st.map(df_nearby[["lat", "lon"]])

# --- ดูรายชื่อสถานีและประเภทหัวชาร์จทั้งหมดที่พบ (เลือก Type หัวชาร์จได้) ---
with st.expander("ดูรายชื่อสถานีและประเภทหัวชาร์จทั้งหมดที่พบ", expanded=True):
    col_t1, col_t2 = st.columns([2, 2])
    with col_t1:
        table_charge_filter = st.radio(
            "เลือก Type หัวชาร์จ",
            ["ทั้งหมด", "DC Fast Charge", "AC Normal Charge"],
            horizontal=True,
            key="table_charger_type_filter",
            on_change=reset_selected_station,
        )
    with col_t2:
        available_connectors = ["ทุกหัวต่อ"] + sorted(df_nearby["connector"].unique().tolist())
        table_connector_filter = st.selectbox(
            "เลือกชนิดหัวต่อ (Connector)",
            available_connectors,
            key="table_connector_filter",
            on_change=reset_selected_station,
        )

    df_table_view = df_nearby.copy()
    if table_charge_filter != "ทั้งหมด":
        df_table_view = df_table_view[df_table_view["charge_type"] == table_charge_filter]
    if table_connector_filter != "ทุกหัวต่อ":
        df_table_view = df_table_view[df_table_view["connector"] == table_connector_filter]

    if df_table_view.empty:
        st.info(f"ไม่พบสถานีประเภท {table_charge_filter} ในระยะ {radius_km} กม.")
    else:
        display_df = df_table_view[["name", "provider", "charge_type", "connector", "kw", "distance_straight_km", "address"]].copy()
        display_df.columns = ["ชื่อสถานี", "ผู้ให้บริการ", "ประเภทชาร์จ", "หัวชาร์จ", "กำลังไฟ (kW)", "ระยะห่าง (กม.)", "ที่อยู่"]
        display_df["ระยะห่าง (กม.)"] = display_df["ระยะห่าง (กม.)"].round(1)
        st.dataframe(display_df, use_container_width=True, hide_index=True)

# --- เลือกสถานีและคำนวณพลังงาน เวลา และเรตค่าไฟอัตโนมัติ ---
st.divider()
col_head_calc, col_btn_refresh = st.columns([3, 1])
with col_head_calc:
    st.subheader("คำนวณพลังงาน เวลา และค่าไฟอัตโนมัติ")
with col_btn_refresh:
    if st.button("🔄 อัปเดตเวลาปัจจุบัน", use_container_width=True):
        st.rerun()

df_selectable = df_table_view.reset_index(drop=True) if not df_table_view.empty else df_nearby.reset_index(drop=True)

station_labels = [
    f"{row['name']} ({row['provider']} | {row['charge_type']} - {row['connector']} | {row['kw']} kW | ห่างจุดค้นหา ~{row['distance_straight_km']:.1f} กม.)"
    for _, row in df_selectable.iterrows()
]

if st.session_state.get("target_station_selector", 0) >= len(station_labels):
    st.session_state["target_station_selector"] = 0

chosen_idx = st.selectbox(
    "เลือกสถานีเป้าหมาย",
    range(len(station_labels)),
    format_func=lambda i: station_labels[i],
    key="target_station_selector",
)
chosen_idx = int(chosen_idx) if chosen_idx is not None else 0
chosen_station = df_selectable.iloc[chosen_idx]

# ลิงก์นำทาง Google Maps + ปุ่มลัดเปิดแอปค่ายชาร์จ (รองรับทั้ง iOS และ Android)
gmaps_nav_url = f"https://www.google.com/maps/dir/?api=1&destination={chosen_station['lat']},{chosen_station['lon']}"
gmaps_place_url = f"https://www.google.com/maps/search/?api=1&query={chosen_station['lat']},{chosen_station['lon']}"
app_name, ios_store_url, android_store_url = get_ev_provider_app_links(chosen_station["name"], chosen_station["provider"])

st.markdown(f"🔌 **ประเภทหัวชาร์จ:** `{chosen_station['charge_type']}` — **{chosen_station['connector']}** (กำลังไฟสูงสุด `{chosen_station['kw']} kW`)")

col_act1, col_act2, col_act3, col_act4 = st.columns([1.1, 1.1, 1.4, 1.4])
with col_act1:
    st.link_button("🗺️ นำทาง Google Maps", url=gmaps_nav_url, use_container_width=True, type="primary")
with col_act2:
    st.link_button("📍 ดูหมุดบนแผนที่", url=gmaps_place_url, use_container_width=True)
with col_act3:
    st.link_button(f"🍎 เปิดแอป {app_name} (iOS)", url=ios_store_url, use_container_width=True)
with col_act4:
    st.link_button(f"🤖 เปิดแอป {app_name} (Android)", url=android_store_url, use_container_width=True)

# ช่วงที่ 1: จุดเริ่มต้น -> สถานีชาร์จที่เลือก
drive_km, drive_min = get_osrm_route(start_lat, start_lon, chosen_station["lat"], chosen_station["lon"])

# ช่วงที่ 2 (เฉพาะโหมดวางแผนเส้นทาง): สถานีชาร์จที่เลือก -> จุดหมายปลายทาง
leg2_km, leg2_min = 0.0, 0.0
if has_route and dest_lat is not None and dest_lon is not None:
    leg2_km, leg2_min = get_osrm_route(chosen_station["lat"], chosen_station["lon"], dest_lat, dest_lon)

# คำนวณพลังงานที่ใช้เดินทางช่วงที่ 1 และแบตคงเหลือเมื่อถึงตู้ชาร์จอัตโนมัติ
used_kwh_drive = drive_km * consumption_rate
soc_drop_drive = (used_kwh_drive / battery_kwh) * 100.0

col_s1, col_s2, col_s3 = st.columns(3)
with col_s1:
    soc_start_now = st.number_input(
        "แบตเตอรี่ปัจจุบันในรถ (%)",
        min_value=1.0,
        max_value=100.0,
        value=50.0,
        step=1.0,
        format="%.1f",
        key="soc_start_now_input",
    )

est_soc_at_station = soc_start_now - soc_drop_drive
soc_before_charge_default = max(0.0, round(est_soc_at_station, 1))

with col_s2:
    soc_before_charge = st.number_input(
        "แบตคงเหลือเมื่อถึงตู้ชาร์จ (%)",
        min_value=0.0,
        max_value=100.0,
        value=soc_before_charge_default,
        step=1.0,
        format="%.1f",
        help="ระบบคำนวณให้อัตโนมัติจากแบตปัจจุบันลบระยะทางขับขี่ (สามารถปรับแก้เองได้)",
    )
with col_s3:
    soc_target = st.number_input(
        "เป้าหมายการชาร์จ (%)",
        min_value=1.0,
        max_value=100.0,
        value=80.0,
        step=1.0,
        format="%.1f",
        key="soc_target_input",
    )

# --- ระบบแจ้งเตือนแบตเตอรี่วิกฤต (Critical Battery Alert) ---
if est_soc_at_station <= 0.0:
    st.error(
        f"🚨 **เตือนภัยฉุกเฉิน: แบตเตอรี่ไม่พอเดินทางถึงสถานีนี้!** "
        f"(ต้องใช้ไฟ `{soc_drop_drive:.1f}%` แต่มีแบต `{soc_start_now:.1f}%` ขาดอีก `{abs(est_soc_at_station):.1f}%`) "
        f"— **กรุณาเลือกสถานีชาร์จที่ใกล้กว่านี้ทันที!**"
    )
elif est_soc_at_station < 15.0:
    st.warning(
        f"⚠️ **แจ้งเตือนแบตเตอรี่ต่ำ (Low Battery Alert):** คาดว่าเมื่อขับไปถึงสถานีนี้แบตจะเหลือเพียง **{est_soc_at_station:.1f}%** (ต่ำกว่าเกณฑ์ปลอดภัย 15%) "
        f"แนะนำให้ขับด้วยความเร็วไม่เกิน 80–90 กม./ชม. เพื่อประหยัดไฟ หรือแวะสถานีที่ใกล้กว่า"
    )

# คำนวณเวลาปัจจุบันตามเวลาไทย (UTC+7) และตรวจสอบวันหยุด/ช่วงเวลาอัตโนมัติ
depart_dt = datetime.now(TH_TZ)
arrival_dt = depart_dt + timedelta(minutes=drive_min)

effective_target = max(soc_target, soc_before_charge)
net_kwh_needed = battery_kwh * (effective_target - soc_before_charge) / 100.0
billed_kwh = net_kwh_needed * (1.0 + charging_loss)

# จำกัดกำลังไฟสูงสุดตามประเภทหัวชาร์จ
station_max_kw = float(chosen_station["kw"])
effective_vehicle_kw = max_dc_kw if chosen_station["charge_type"] == "DC Fast Charge" else min(7.0, station_max_kw)
actual_charge_kw = min(station_max_kw, effective_vehicle_kw)
charge_minutes = (billed_kwh / actual_charge_kw) * 60.0 if actual_charge_kw > 0 else 0.0

period, rate_baht, rule_reason, provider_info = determine_tariff_auto(chosen_station["provider"], arrival_dt)
total_cost = billed_kwh * rate_baht

m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางขับถึงสถานี (ช่วงที่ 1)", f"{drive_km:.1f} กม.", f"~{int(drive_min)} นาที (ใช้ไฟ ~{soc_drop_drive:.1f}%)")
m2.metric("ชาร์จจาก → เป้าหมาย", f"{soc_before_charge:.1f}% → {effective_target:.1f}%", f"+{effective_target - soc_before_charge:.1f}%")
m3.metric("พลังงานที่ชาร์จ (รวม Loss)", f"{billed_kwh:.2f} kWh", f"ใช้เวลา ~{int(charge_minutes)} นาที ({chosen_station['charge_type']})")
m4.metric(f"ค่าไฟอัตโนมัติ ({period})", f"{total_cost:.2f} บาท", f"{rate_baht:.2f} บ./kWh")

if has_route:
    used_kwh_leg2 = leg2_km * consumption_rate
    soc_drop_leg2 = (used_kwh_leg2 / battery_kwh) * 100.0
    soc_at_dest = max(0.0, effective_target - soc_drop_leg2)
    total_trip_via_station = drive_km + leg2_km
    if soc_at_dest < 15.0:
        st.warning(
            f"⚠️ **ช่วงที่ 2 (สถานี → ปลายทาง):** ขับต่ออีก **{leg2_km:.1f} กม.** (ใช้ไฟ ~{soc_drop_leg2:.1f}%) "
            f"แบตเมื่อถึงปลายทางจะเหลือเพียง **{soc_at_dest:.1f}%** แนะนำให้เพิ่มเป้าหมายการชาร์จเป็น **{min(100.0, soc_drop_leg2 + 20.0):.0f}%**"
        )
    else:
        st.info(
            f"**สรุประยะทางช่วงที่ 2 (สถานีที่เลือก → จุดหมายปลายทาง):** ขับต่ออีก **{leg2_km:.1f} กม.** (~{int(leg2_min)} นาที | ใช้ไฟ ~{soc_drop_leg2:.1f}%) "
            f"| คาดว่าแบตคงเหลือเมื่อถึงจุดหมาย **{soc_at_dest:.1f}%** (ระยะทางรวมผ่านสถานี **{total_trip_via_station:.1f} กม.**)"
        )

with st.expander("รายละเอียดการตรวจสอบวันหยุด ช่วงเวลา On-Peak / Off-Peak และสูตรคำนวณ", expanded=True):
    leg2_detail = (
        f"\n    * **ระยะทางช่วงที่ 2 (สถานี → ปลายทาง):** `{leg2_km:.1f} กม.` (~{int(leg2_min)} นาที | ใช้ไฟ `{leg2_km * consumption_rate:.2f} kWh` ≈ `{(leg2_km * consumption_rate / battery_kwh) * 100:.1f}%`)"
        if has_route
        else ""
    )
    st.markdown(f"""
    * **รุ่นรถที่ใช้งาน:** `{selected_car}` ({'ล็อกค่าสเปกไว้' if lock_car else 'ปลดล็อกแก้ไขได้'}) | แบต `{battery_kwh} kWh` | ชาร์จ DC สูงสุด `{max_dc_kw} kW`
    * **สถานีที่เลือก:** {chosen_station['name']} | **ผู้ให้บริการ:** {chosen_station['provider']} (แอปสั่งชาร์จ: `{provider_info['app']}`)
    * **ประเภทและหัวชาร์จ:** **{chosen_station['charge_type']}** (`{chosen_station['connector']}` | ตู้จ่ายสูงสุด `{chosen_station['kw']} kW` / รถรับจริง `{actual_charge_kw:.1f} kW`)
    * **ลิงก์นำทาง Google Maps:** [เปิดเส้นทางนำทางไปยังตู้ชาร์จ]({gmaps_nav_url})
    * **ระยะทางช่วงที่ 1 (จุดเริ่มต้น → สถานี):** `{drive_km:.1f} กม.` (~{int(drive_min)} นาที | ใช้ไฟ `{used_kwh_drive:.2f} kWh` ≈ `{soc_drop_drive:.1f}%` จากแบตตั้งต้น `{soc_start_now:.1f}%`){leg2_detail}
    * **อัตราค่าไฟมาตรฐานของค่าย {chosen_station['provider']}:** On-Peak `{provider_info['on_peak']:.2f} บาท/kWh` | Off-Peak `{provider_info['off_peak']:.2f} บาท/kWh`
    * **การตรวจสอบวันหยุดนักขัตฤกษ์ วันเสาร์-อาทิตย์ และช่วงเวลาอัตโนมัติ:**
      * เวลาออกเดินทางปัจจุบัน `{depart_dt.strftime('%H:%M น.')}` + เวลาขับขี่ `{int(drive_min)} นาที` = คาดว่าถึงตู้ชาร์จเวลา `{arrival_dt.strftime('%H:%M น.')}`
      * **ผลการตรวจสอบ:** {rule_reason} → ระบบเลือกใช้เรต **{period} ({rate_baht:.2f} บาท/kWh)** อัตโนมัติ
    * **สูตรคำนวณพลังงานรวม Loss:** `({battery_kwh} kWh × ({effective_target:.1f}% - {soc_before_charge:.1f}%) / 100) × (1 + {charging_loss*100:.0f}% Loss) = {billed_kwh:.2f} kWh`
    * **สูตรคำนวณค่าใช้จ่ายสุทธิ:** `{billed_kwh:.2f} kWh × {rate_baht:.2f} บาท/kWh = {total_cost:.2f} บาท`
    """)

# --- เก็บประวัติไว้ใน Session และแสดงเฉพาะเมื่อกดปุ่มแสดงประวัติการชาร์จเท่านั้น ---
current_entry = {
    "เวลาถึงตู้": arrival_dt.strftime("%Y-%m-%d %H:%M"),
    "รุ่นรถ": selected_car,
    "สถานี": chosen_station["name"],
    "ค่าย": chosen_station["provider"],
    "หัวชาร์จ": f"{chosen_station['charge_type']} ({chosen_station['connector']})",
    "แบต (%)": f"{soc_before_charge:.0f}% → {effective_target:.0f}%",
    "เรตที่ใช้": f"{period} ({rate_baht:.2f} บ.)",
    "พลังงาน (kWh)": round(billed_kwh, 2),
    "ค่าไฟ (บาท)": round(total_cost, 2),
}

if not st.session_state.charge_logs or (
    st.session_state.charge_logs[-1]["สถานี"] != current_entry["สถานี"]
    or st.session_state.charge_logs[-1]["ค่าไฟ (บาท)"] != current_entry["ค่าไฟ (บาท)"]
    or st.session_state.charge_logs[-1]["แบต (%)"] != current_entry["แบต (%)"]
):
    st.session_state.charge_logs.append(current_entry)

st.divider()
col_h1, col_h2 = st.columns([3, 1])
with col_h1:
    btn_label = (
        "ซ่อนประวัติการชาร์จ"
        if st.session_state.show_history_panel
        else f"แสดงประวัติการชาร์จ ({len(st.session_state.charge_logs)} รายการ)"
    )
    if st.button(btn_label):
        st.session_state.show_history_panel = not st.session_state.show_history_panel
        st.rerun()

if st.session_state.show_history_panel:
    with col_h2:
        if st.button("ล้างประวัติทั้งหมด"):
            st.session_state.charge_logs = []
            st.rerun()
    st.subheader("ประวัติการคำนวณ/ชาร์จในเซสชันนี้")
    if st.session_state.charge_logs:
        st.dataframe(pd.DataFrame(st.session_state.charge_logs[::-1]), use_container_width=True)
    else:
        st.info("ยังไม่มีประวัติการคำนวณในเซสชันนี้")
