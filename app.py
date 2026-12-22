import math
import io
from datetime import datetime, timedelta, time
import requests
import pandas as pd
import streamlit as st

# ==========================================
# 1. PAGE CONFIG & INITIAL SESSION STATE
# ==========================================
st.set_page_config(
    page_title="EV Route & Charging Planner Thailand",
    page_icon="⚡",
    layout="wide",
)

if "expense_log" not in st.session_state:
    st.session_state.expense_log = []

if "origin_text" not in st.session_state:
    st.session_state.origin_text = "Sukhumvit 85, Bangkok"

if "dest_text" not in st.session_state:
    st.session_state.dest_text = "Mueang Prachuap Khiri Khan"

# ==========================================
# 2. PROVIDER TARIFFS & RULES (THAILAND)
# ==========================================
PROVIDERS = {
    "PEA VOLTA": {
        "on_peak": 7.90,
        "off_peak": 4.50,
        "app_name": "PEA VOLTA",
        "peak_rule": "จันทร์–ศุกร์ 09:00–22:00 (On-Peak) / นอกเวลาและเสาร์–อาทิตย์ (Off-Peak)",
        "has_tou": True,
    },
    "PTT EV Station PluZ": {
        "on_peak": 7.70,
        "off_peak": 6.00,
        "app_name": "EV Station PluZ",
        "peak_rule": "จันทร์–ศุกร์ 09:00–22:00 (On-Peak) / นอกเวลาและเสาร์–อาทิตย์ (Off-Peak)",
        "has_tou": True,
    },
    "EleX by EGAT": {
        "on_peak": 7.50,
        "off_peak": 7.50,
        "app_name": "EleXA",
        "peak_rule": "อัตราเดียวตลอด 24 ชั่วโมง (Flat Rate DC)",
        "has_tou": False,
    },
    "iGreen+ (เช่น บ้านชาร์จหัวหิน 52)": {
        "on_peak": 7.50,
        "off_peak": 5.50,
        "app_name": "iGreen+",
        "peak_rule": "จันทร์–ศุกร์ 09:00–22:00 (On-Peak) / นอกเวลาและเสาร์–อาทิตย์ (Off-Peak)",
        "has_tou": True,
    },
    "EA Anywhere": {
        "on_peak": 7.70,
        "off_peak": 6.20,
        "app_name": "EA Anywhere",
        "peak_rule": "จันทร์–ศุกร์ 09:00–22:00 (On-Peak) / นอกเวลาและเสาร์–อาทิตย์ (Off-Peak)",
        "has_tou": True,
    },
}

DEFAULT_STATIONS = [
    {"name": "บ้านชาร์จรถไฟฟ้าหัวหิน 52 (iGreen+)", "provider": "iGreen+ (เช่น บ้านชาร์จหัวหิน 52)", "lat": 12.5762, "lon": 99.9565, "kw": 120},
    {"name": "PEA VOLTA บางจาก พระราม 2 กม.12", "provider": "PEA VOLTA", "lat": 13.6534, "lon": 100.4215, "kw": 50},
    {"name": "PTT EV Station PluZ คลองโคน", "provider": "PTT EV Station PluZ", "lat": 13.3328, "lon": 99.9721, "kw": 120},
    {"name": "PTT EV Station PluZ ชะอำ", "provider": "PTT EV Station PluZ", "lat": 12.7985, "lon": 99.9632, "kw": 120},
    {"name": "EleX by EGAT ปราณบุรี", "provider": "EleX by EGAT", "lat": 12.3851, "lon": 99.9142, "kw": 125},
    {"name": "PEA VOLTA กุยบุรี", "provider": "PEA VOLTA", "lat": 12.0672, "lon": 99.8541, "kw": 50},
    {"name": "PTT EV Station PluZ เมืองประจวบคีรีขันธ์", "provider": "PTT EV Station PluZ", "lat": 11.8124, "lon": 99.7958, "kw": 120},
    {"name": "PEA VOLTA บางสะพาน", "provider": "PEA VOLTA", "lat": 11.2125, "lon": 99.5112, "kw": 50},
]

# ==========================================
# 3. HELPER FUNCTIONS (GEO, ROUTING, TARIFF)
# ==========================================
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

@st.cache_data(ttl=3600, show_spinner=False)
def geocode_place(query: str, longdo_key: str = ""):
    if not query.strip():
        return None
    if longdo_key.strip():
        try:
            url = "https://search.longdo.com/mapsearch/json/search"
            resp = requests.get(url, params={"keyword": query, "limit": 1, "key": longdo_key.strip()}, timeout=8)
            data = resp.json().get("data", [])
            if data:
                return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]), "name": data[0].get("name", query)}
        except Exception:
            pass

    try:
        url = "https://nominatim.openstreetmap.org/search"
        headers = {"User-Agent": "EVRoutePlannerThailand/1.0"}
        resp = requests.get(url, params={"q": query, "format": "json", "limit": 1, "countrycodes": "th"}, headers=headers, timeout=8)
        data = resp.json()
        if data:
            return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]), "name": data[0].get("display_name", query)}
    except Exception:
        pass
    return None

@st.cache_data(ttl=1800, show_spinner=False)
def get_osrm_route(lat1: float, lon1: float, lat2: float, lon2: float):
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
        resp = requests.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=10)
        data = resp.json()
        if data.get("code") == "Ok" and data.get("routes"):
            route = data["routes"][0]
            dist_km = route["distance"] / 1000.0
            dur_min = route["duration"] / 60.0
            coords = [(pt[1], pt[0]) for pt in route["geometry"]["coordinates"]]
            return {"distance_km": dist_km, "duration_min": dur_min, "coords": coords}
    except Exception:
        pass
    straight_km = haversine_km(lat1, lon1, lat2, lon2)
    est_km = straight_km * 1.25
    est_min = (est_km / 75.0) * 60.0
    return {"distance_km": est_km, "duration_min": est_min, "coords": [(lat1, lon1), (lat2, lon2)]}

def detect_provider(station_name: str) -> str:
    lower = station_name.lower()
    if "pea" in lower or "volta" in lower:
        return "PEA VOLTA"
    if "ptt" in lower or "pluz" in lower:
        return "PTT EV Station PluZ"
    if "egat" in lower or "elex" in lower:
        return "EleX by EGAT"
    if "igreen" in lower or "หัวหิน 52" in lower:
        return "iGreen+ (เช่น บ้านชาร์จหัวหิน 52)"
    if "ea" in lower or "anywhere" in lower:
        return "EA Anywhere"
    return "PEA VOLTA"

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_nearby_ocm(lat: float, lon: float, radius_km: float = 30.0, ocm_key: str = ""):
    stations = []
    try:
        url = "https://api.openchargemap.io/v3/poi/"
        params = {
            "output": "json",
            "latitude": lat,
            "longitude": lon,
            "distance": radius_km,
            "distanceunit": "KM",
            "maxresults": 25,
            "compact": True,
            "verbose": False,
        }
        headers = {"User-Agent": "EVRoutePlannerThailand/1.0"}
        if ocm_key.strip():
            headers["X-API-Key"] = ocm_key.strip()
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        if resp.status_code == 200:
            for item in resp.json():
                addr = item.get("AddressInfo", {})
                s_lat = addr.get("Latitude")
                s_lon = addr.get("Longitude")
                if s_lat is None or s_lon is None:
                    continue
                title = addr.get("Title", "EV Charger")
                conns = item.get("Connections", [])
                max_kw = max([c.get("PowerKW") or 50 for c in conns]) if conns else 50
                provider = detect_provider(title)
                stations.append({
                    "name": title,
                    "provider": provider,
                    "lat": float(s_lat),
                    "lon": float(s_lon),
                    "kw": float(max_kw),
                })
    except Exception:
        pass

    for st_item in DEFAULT_STATIONS:
        dist = haversine_km(lat, lon, st_item["lat"], st_item["lon"])
        if dist <= radius_km:
            stations.append(st_item.copy())

    unique = []
    for s in stations:
        s["straight_km"] = haversine_km(lat, lon, s["lat"], s["lon"])
        if not any(haversine_km(s["lat"], s["lon"], u["lat"], u["lon"]) < 0.25 for u in unique):
            unique.append(s)

    unique.sort(key=lambda x: x["straight_km"])
    return unique

def determine_tariff_period(arrival_dt: datetime, is_holiday: bool, provider_key: str):
    p_info = PROVIDERS[provider_key]
    if not p_info["has_tou"]:
        return {
            "period": "Flat Rate (อัตราเดียว)",
            "rate": p_info["on_peak"],
            "reason": f"{provider_key} คิดอัตราคงที่ตลอด 24 ชม.",
        }

    is_weekend = arrival_dt.weekday() >= 5
    arr_t = arrival_dt.time()
    on_peak_start = time(9, 0)
    on_peak_end = time(22, 0)

    if is_holiday:
        return {
            "period": "Off-Peak (วันหยุดนักขัตฤกษ์)",
            "rate": p_info["off_peak"],
            "reason": "ตรงกับวันหยุดนักขัตฤกษ์ → ได้อัตรา Off-Peak ตลอดทั้งวัน",
        }
    if is_weekend:
        return {
            "period": "Off-Peak (เสาร์–อาทิตย์)",
            "rate": p_info["off_peak"],
            "reason": f"วัน{arrival_dt.strftime('%A')} (สุดสัปดาห์) → ได้อัตรา Off-Peak ตลอดทั้งวัน",
        }
    if on_peak_start <= arr_t < on_peak_end:
        return {
            "period": "On-Peak (จันทร์–ศุกร์ 09:00–22:00)",
            "rate": p_info["on_peak"],
            "reason": f"ถึงสถานีเวลา {arrival_dt.strftime('%H:%M')} น. ในวันธรรมดา (ช่วง 09:00–22:00 น.)",
        }
    return {
        "period": "Off-Peak (จันทร์–ศุกร์ 22:00–09:00)",
        "rate": p_info["off_peak"],
        "reason": f"ถึงสถานีเวลา {arrival_dt.strftime('%H:%M')} น. นอกช่วง On-Peak",
    }

# ==========================================
# 4. SIDEBAR: VEHICLE & API SETTINGS
# ==========================================
with st.sidebar:
    st.header("🚘 ข้อมูลรถ EV & ตั้งค่า")
    car_model = st.text_input("รุ่นรถยนต์", value="Chery V23 Play")
    battery_kwh = st.number_input("ความจุแบตเตอรี่ (kWh)", value=59.93, min_value=10.0, max_value=150.0, step=0.01)
    efficiency_km_per_kwh = st.number_input("อัตราสิ้นเปลืองเฉลี่ย (km/kWh)", value=6.20, min_value=2.0, max_value=12.0, step=0.1)
    avg_dc_kw = st.number_input("กำลังไฟชาร์จ DC เฉลี่ย (kW)", value=85.0, min_value=10.0, max_value=350.0, step=5.0)
    charging_loss_pct = st.number_input("Charging Loss (%)", value=5.0, min_value=0.0, max_value=25.0, step=0.5)

    st.divider()
    st.subheader("🔑 API Keys (ไม่บังคับ)")
    longdo_api_key = st.text_input("Longdo Map API Key", type="password", help="เว้นว่างได้ ระบบจะใช้ OpenStreetMap/OSRM อัตโนมัติ")
    ocm_api_key = st.text_input("Open Charge Map API Key", type="password", help="เว้นว่างได้")

# ==========================================
# 5. MAIN HEADER & MODE SELECTION
# ==========================================
st.title("⚡ ระบบวางแผนเส้นทาง ค้นหาจุดชาร์จ และคำนวณค่าไฟ EV")
st.caption(f"โปรไฟล์รถปัจจุบัน: **{car_model}** | แบต **{battery_kwh} kWh** | ระยะทางสูงสุด ~**{battery_kwh * efficiency_km_per_kwh:.0f} km** (100%)")

mode = st.radio(
    "เลือกโหมดการทำงาน:",
    ["📍 โหมด GPS ค้นหาจุดชาร์จใกล้ฉันทันที", "🛣️ โหมดวางแผนเส้นทาง (ต้นทาง → ปลายทาง)"],
    horizontal=True,
)

col_time1, col_time2, col_time3 = st.columns([1.2, 1.2, 1])
with col_time1:
    depart_date = st.date_input("วันที่ออกเดินทาง", value=datetime.now().date())
with col_time2:
    depart_time = st.time_input("เวลาออกเดินทาง", value=datetime.now().time().replace(second=0, microsecond=0))
with col_time3:
    is_public_holiday = st.checkbox("วันหยุดนักขัตฤกษ์ (Off-Peak)", value=False)

depart_dt = datetime.combine(depart_date, depart_time)
start_soc = st.slider("🔋 แบตเตอรี่เริ่มต้นก่อนออกเดินทาง (%)", min_value=5, max_value=100, value=100)

selected_station = None
travel_distance_km = 0.0
travel_duration_min = 0.0
route_coords = []

# ==========================================
# 6A. GPS MODE
# ==========================================
if mode == "📍 โหมด GPS ค้นหาจุดชาร์จใกล้ฉันทันที":
    st.subheader("📍 ค้นหาสถานีชาร์จรอบพิกัดปัจจุบัน")
    gcol1, gcol2, gcol3 = st.columns([1, 1, 1])
    with gcol1:
        gps_lat = st.number_input("Latitude (ละติจูด)", value=13.7025, format="%.6f")
    with gcol2:
        gps_lon = st.number_input("Longitude (ลองจิจูด)", value=100.6015, format="%.6f")
    with gcol3:
        search_radius = st.slider("รัศมีค้นหา (กม.)", min_value=5, max_value=250, value=150)

    nearby_list = fetch_nearby_ocm(gps_lat, gps_lon, search_radius, ocm_api_key)

    if nearby_list:
        station_labels = [
            f"{i+1}. {s['name']} (~{s['straight_km']:.1f} กม. | {s['provider']})"
            for i, s in enumerate(nearby_list)
        ]
        chosen_idx = st.selectbox("เลือกสถานีชาร์จ (เรียงจากใกล้ → ไกล):", range(len(nearby_list)), format_func=lambda i: station_labels[i])
        selected_station = nearby_list[chosen_idx]

        route_info = get_osrm_route(gps_lat, gps_lon, selected_station["lat"], selected_station["lon"])
        travel_distance_km = route_info["distance_km"]
        travel_duration_min = route_info["duration_min"]
        route_coords = route_info["coords"]

        map_df = pd.DataFrame(
            [{"lat": gps_lat, "lon": gps_lon, "type": "Origin"}]
            + [{"lat": s["lat"], "lon": s["lon"], "type": "Charger"} for s in nearby_list]
        )
        st.map(map_df, latitude="lat", longitude="lon", size=20)
    else:
        st.warning("ไม่พบสถานีชาร์จในรัศมีที่เลือก กรุณาขยายรัศมีค้นหา")

# ==========================================
# 6B. ROUTE MODE (ORIGIN -> DESTINATION)
# ==========================================
else:
    st.subheader("🛣️ คำนวณเส้นทาง ต้นทาง → ปลายทาง")
    rcol1, rcol2, rcol3 = st.columns([2, 2, 1])
    with rcol1:
        origin_input = st.text_input("จุดเริ่มต้น (Origin)", key="origin_text")
    with rcol2:
        dest_input = st.text_input("จุดหมายปลายทาง (Destination)", key="dest_text")
    with rcol3:
        st.write("")
        st.write("")
        if st.button("🔄 สลับไป-กลับ"):
            st.session_state.origin_text, st.session_state.dest_text = (
                st.session_state.dest_text,
                st.session_state.origin_text,
            )
            st.rerun()

    orig_geo = geocode_place(origin_input, longdo_api_key)
    dest_geo = geocode_place(dest_input, longdo_api_key)

    if orig_geo and dest_geo:
        route_info = get_osrm_route(orig_geo["lat"], orig_geo["lon"], dest_geo["lat"], dest_geo["lon"])
        total_route_km = route_info["distance_km"]
        total_route_min = route_info["duration_min"]
        route_coords = route_info["coords"]

        m1, m2, m3 = st.columns(3)
        m1.metric("ระยะทางรวม", f"{total_route_km:.1f} กม.")
        m2.metric("เวลาขับขี่โดยประมาณ", f"{int(total_route_min // 60)} ชม. {int(total_route_min % 60)} นาที")
        used_soc_total = (total_route_km / efficiency_km_per_kwh) / battery_kwh * 100.0
        m3.metric("แบตที่ต้องใช้ทั้งเส้นทาง", f"{used_soc_total:.1f}%")

        mid_lat = (orig_geo["lat"] + dest_geo["lat"]) / 2
        mid_lon = (orig_geo["lon"] + dest_geo["lon"]) / 2
        corridor_radius = max(40.0, total_route_km * 0.6)
        route_stations = fetch_nearby_ocm(mid_lat, mid_lon, corridor_radius, ocm_api_key)

        if route_stations:
            for s in route_stations:
                s["from_origin_km"] = haversine_km(orig_geo["lat"], orig_geo["lon"], s["lat"], s["lon"])
            route_stations.sort(key=lambda x: x["from_origin_km"])

            st.write("**เลือกสถานีแวะชาร์จระหว่างทาง:**")
            st_labels = [
                f"{s['name']} (ห่างจุดเริ่มต้น ~{s['from_origin_km']:.1f} กม. | {s['provider']})"
                for s in route_stations
            ]
            chosen_idx = st.selectbox("สถานีชาร์จ:", range(len(route_stations)), format_func=lambda i: st_labels[i])
            selected_station = route_stations[chosen_idx]

            leg_info = get_osrm_route(orig_geo["lat"], orig_geo["lon"], selected_station["lat"], selected_station["lon"])
            travel_distance_km = leg_info["distance_km"]
            travel_duration_min = leg_info["duration_min"]

        if route_coords:
            sampled = route_coords[:: max(1, len(route_coords) // 100)]
            st.map(pd.DataFrame(sampled, columns=["lat", "lon"]), latitude="lat", longitude="lon", size=10)
    else:
        st.info("กรุณาระบุชื่อสถานที่ต้นทางและปลายทางให้ชัดเจน เช่น 'Sukhumvit 85, Bangkok' และ 'Hua Hin'")

# ==========================================
# 7. AUTOMATIC FORMULA & COST CALCULATOR
# ==========================================
st.divider()
st.subheader("🧮 ระบบคำนวณแบตเตอรี่คงเหลือและค่าชาร์จอัตโนมัติ")

if selected_station:
    provider_override = st.selectbox(
        "ผู้ให้บริการสถานีชาร์จ (ตรวจจับอัตโนมัติ / ปรับเปลี่ยนได้):",
        list(PROVIDERS.keys()),
        index=list(PROVIDERS.keys()).index(selected_station["provider"]),
    )

    kwh_used_to_station = travel_distance_km / efficiency_km_per_kwh
    soc_used_to_station = (kwh_used_to_station / battery_kwh) * 100.0
    arrival_soc = max(0.0, start_soc - soc_used_to_station)
    arrival_dt = depart_dt + timedelta(minutes=travel_duration_min)

    tariff = determine_tariff_period(arrival_dt, is_public_holiday, provider_override)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("ระยะทางถึงจุดชาร์จ", f"{travel_distance_km:.1f} กม.")
    c2.metric("เวลาถึงสถานีโดยประมาณ", arrival_dt.strftime("%H:%M น."))
    c3.metric("แบตคงเหลือเมื่อถึงสถานี", f"{arrival_soc:.1f}%", delta=f"-{soc_used_to_station:.1f}%", delta_color="inverse")
    c4.metric("เรตค่าไฟที่เลือกอัตโนมัติ", f"{tariff['rate']:.2f} บ./kWh", delta=tariff["period"])

    if arrival_soc <= 10.0:
        st.error("⚠️ คำเตือน: แบตเตอรี่คงเหลือเมื่อถึงสถานีต่ำกว่า 10% ควรเลือกสถานีที่ใกล้กว่านี้")

    target_soc = st.slider(
        "🎯 เป้าหมายการชาร์จ (Target SOC %)",
        min_value=min(95, int(math.ceil(arrival_soc)) + 1),
        max_value=100,
        value=max(80, min(95, int(math.ceil(arrival_soc)) + 5)),
    )

    net_kwh_needed = battery_kwh * max(0.0, (target_soc - arrival_soc)) / 100.0
    loss_factor = 1.0 + (charging_loss_pct / 100.0)
    billed_kwh = net_kwh_needed * loss_factor
    total_cost_thb = billed_kwh * tariff["rate"]

    effective_kw = min(avg_dc_kw, selected_station.get("kw", avg_dc_kw))
    est_charge_minutes = (billed_kwh / max(1.0, effective_kw)) * 60.0

    r1, r2, r3 = st.columns(3)
    r1.metric("พลังงานที่จ่ายเข้าตู้ (รวม Loss)", f"{billed_kwh:.2f} kWh")
    r2.metric("ค่าชาร์จโดยประมาณ", f"{total_cost_thb:.2f} บาท")
    r3.metric("เวลาชาร์จโดยประมาณ", f"{int(est_charge_minutes)} นาที")

    with st.expander("📐 รายละเอียดสูตรและเงื่อนไขที่ระบบเลือกใช้", expanded=True):
        st.markdown(f"""
        - **สถานีที่เลือก:** {selected_station['name']} (แอป: `{PROVIDERS[provider_override]['app_name']}`)
        - **เงื่อนไขช่วงเวลา:** {tariff['reason']}
        - **กฎผู้ให้บริการ:** {PROVIDERS[provider_override]['peak_rule']}
        - **สูตรคำนวณพลังงานสุทธิ:** `({battery_kwh} kWh × ({target_soc}% - {arrival_soc:.1f}%)) / 100 = {net_kwh_needed:.2f} kWh`
        - **สูตรรวม Charging Loss ({charging_loss_pct}%):** `{net_kwh_needed:.2f} kWh × {loss_factor:.2f} = {billed_kwh:.2f} kWh`
        - **สูตรคำนวณค่าไฟฟ้า ({tariff['period']}):** `{billed_kwh:.2f} kWh × {tariff['rate']:.2f} บาท = {total_cost_thb:.2f} บาท`
        """)

    # ==========================================
    # 8. CHARGER DISPLAY SIMULATOR & LOGGING
    # ==========================================
    st.divider()
    sim_col, log_col = st.columns([1.2, 1])

    with sim_col:
        st.subheader("🖥️ จำลองหน้าจอตู้ชาร์จ (Charger Simulator)")
        sim_progress = st.slider("จำลองความคืบหน้าการชาร์จ (%)", 0, 100, 100)
        sim_soc = arrival_soc + (target_soc - arrival_soc) * (sim_progress / 100.0)
        sim_kwh = billed_kwh * (sim_progress / 100.0)
        sim_cost = total_cost_thb * (sim_progress / 100.0)
        sim_min = est_charge_minutes * (sim_progress / 100.0)

        st.progress(sim_progress / 100.0)
        sc1, sc2, sc3 = st.columns(3)
        sc1.metric("SOC ปัจจุบัน", f"{sim_soc:.1f}%")
        sc2.metric("จ่ายไฟแล้ว", f"{sim_kwh:.2f} kWh")
        sc3.metric("ยอดเงินสะสม", f"{sim_cost:.2f} ฿ ({int(sim_min)} นาที)")

    with log_col:
        st.subheader("🧾 บันทึกประวัติค่าชาร์จ")
        if st.button("➕ บันทึกรายการนี้ลงประวัติ", use_container_width=True):
            st.session_state.expense_log.append({
                "วันที่/เวลา": arrival_dt.strftime("%Y-%m-%d %H:%M"),
                "สถานี": selected_station["name"],
                "ผู้ให้บริการ": provider_override,
                "ช่วงเวลา": tariff["period"],
                "SOC (%)": f"{arrival_soc:.0f}% -> {target_soc}%",
                "พลังงาน (kWh)": round(billed_kwh, 2),
                "เรต (บาท/kWh)": tariff["rate"],
                "ยอดชำระ (บาท)": round(total_cost_thb, 2),
            })
            st.success("บันทึกรายการสำเร็จ!")

if st.session_state.expense_log:
    st.subheader("📊 ประวัติการชาร์จและส่งออกไฟล์")
    log_df = pd.DataFrame(st.session_state.expense_log)
    st.dataframe(log_df, use_container_width=True)

    csv_buffer = io.StringIO()
    log_df.to_csv(csv_buffer, index=False, encoding="utf-8-sig")
    st.download_button(
        label="⬇️ ดาวน์โหลดประวัติค่าชาร์จ (.CSV)",
        data=csv_buffer.getvalue(),
        file_name=f"ev_charging_log_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )

