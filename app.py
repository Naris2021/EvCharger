import os
import math
import io
from datetime import datetime, timedelta, time
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="EV Route & Charging Planner Thailand", page_icon="⚡", layout="wide")
LOCAL_DB_FILE = "ev_stations_th.csv"

if "expense_log" not in st.session_state:
    st.session_state.expense_log = []
if "origin_text" not in st.session_state:
    st.session_state.origin_text = "Sukhumvit 85, Bangkok"
if "dest_text" not in st.session_state:
    st.session_state.dest_text = "Mueang Prachuap Khiri Khan"

PROVIDERS = {
    "PEA VOLTA": {"on_peak": 7.90, "off_peak": 4.50, "app_name": "PEA VOLTA", "peak_rule": "จ.-ศ. 09:00-22:00 (On-Peak) / นอกเวลาและ ส.-อา. (Off-Peak)", "has_tou": True},
    "PTT EV Station PluZ": {"on_peak": 7.70, "off_peak": 6.00, "app_name": "EV Station PluZ", "peak_rule": "จ.-ศ. 09:00-22:00 (On-Peak) / นอกเวลาและ ส.-อา. (Off-Peak)", "has_tou": True},
    "EleX by EGAT": {"on_peak": 7.50, "off_peak": 7.50, "app_name": "EleXA", "peak_rule": "อัตราเดียวตลอด 24 ชม.", "has_tou": False},
    "iGreen+ (เช่น บ้านชาร์จหัวหิน 52)": {"on_peak": 7.50, "off_peak": 5.50, "app_name": "iGreen+", "peak_rule": "จ.-ศ. 09:00-22:00 (On-Peak) / นอกเวลาและ ส.-อา. (Off-Peak)", "has_tou": True},
    "EA Anywhere": {"on_peak": 7.70, "off_peak": 6.20, "app_name": "EA Anywhere", "peak_rule": "จ.-ศ. 09:00-22:00 (On-Peak) / นอกเวลาและ ส.-อา. (Off-Peak)", "has_tou": True},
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

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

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

def load_local_stations() -> list:
    records = [s.copy() for s in DEFAULT_STATIONS]
    if os.path.exists(LOCAL_DB_FILE):
        try:
            df = pd.read_csv(LOCAL_DB_FILE)
            for _, row in df.iterrows():
                lat_val, lon_val = float(row["lat"]), float(row["lon"])
                if not any(haversine_km(lat_val, lon_val, r["lat"], r["lon"]) < 0.2 for r in records):
                    p_val = str(row.get("provider", ""))
                    if p_val not in PROVIDERS:
                        p_val = detect_provider(str(row.get("name", "")))
                    records.append({
                        "name": str(row["name"]),
                        "provider": p_val,
                        "lat": lat_val,
                        "lon": lon_val,
                        "kw": float(row.get("kw", 50)),
                    })
        except Exception:
            pass
    return records

@st.cache_data(ttl=3600, show_spinner=False)
def geocode_place(query: str, longdo_key: str = ""):
    if not query.strip():
        return None
    if longdo_key.strip():
        try:
            resp = requests.get("https://search.longdo.com/mapsearch/json/search", params={"keyword": query, "limit": 1, "key": longdo_key.strip()}, timeout=8)
            data = resp.json().get("data", [])
            if data:
                return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]), "name": data[0].get("name", query)}
        except Exception:
            pass
    try:
        resp = requests.get("https://nominatim.openstreetmap.org/search", params={"q": query, "format": "json", "limit": 1, "countrycodes": "th"}, headers={"User-Agent": "EVRoutePlannerThailand/1.0"}, timeout=8)
        data = resp.json()
        if data:
            return {"lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]), "name": data[0].get("display_name", query)}
    except Exception:
        pass
    return None

@st.cache_data(ttl=1800, show_spinner=False)
def get_osrm_route(lat1: float, lon1: float, lat2: float, lon2: float):
    try:
        resp = requests.get(f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}", params={"overview": "full", "geometries": "geojson"}, timeout=10)
        data = resp.json()
        if data.get("code") == "Ok" and data.get("routes"):
            route = data["routes"][0]
            return {"distance_km": route["distance"] / 1000.0, "duration_min": route["duration"] / 60.0, "coords": [(pt[1], pt[0]) for pt in route["geometry"]["coordinates"]]}
    except Exception:
        pass
    est_km = haversine_km(lat1, lon1, lat2, lon2) * 1.25
    return {"distance_km": est_km, "duration_min": (est_km / 75.0) * 60.0, "coords": [(lat1, lon1), (lat2, lon2)]}

def get_stations_near(lat: float, lon: float, radius_km: float, all_stations: list, live_online: bool = False, ocm_key: str = ""):
    results = []
    for s in all_stations:
        dist = haversine_km(lat, lon, s["lat"], s["lon"])
        if dist <= radius_km:
            item = s.copy()
            item["straight_km"] = dist
            results.append(item)
    if live_online:
        try:
            headers = {"User-Agent": "EVRoutePlannerThailand/1.0"}
            if ocm_key.strip():
                headers["X-API-Key"] = ocm_key.strip()
            resp = requests.get("https://api.openchargemap.io/v3/poi/", params={"output": "json", "latitude": lat, "longitude": lon, "distance": radius_km, "distanceunit": "KM", "maxresults": 25, "compact": True, "verbose": False}, headers=headers, timeout=8)
            if resp.status_code == 200:
                for item in resp.json():
                    addr = item.get("AddressInfo", {})
                    s_lat, s_lon = addr.get("Latitude"), addr.get("Longitude")
                    if s_lat is not None and s_lon is not None and not any(haversine_km(s_lat, s_lon, r["lat"], r["lon"]) < 0.2 for r in results):
                        title = addr.get("Title", "EV Charger")
                        conns = item.get("Connections", [])
                        max_kw = max([c.get("PowerKW") or 50 for c in conns]) if conns else 50
                        results.append({"name": title, "provider": detect_provider(title), "lat": float(s_lat), "lon": float(s_lon), "kw": float(max_kw), "straight_km": haversine_km(lat, lon, float(s_lat), float(s_lon))})
        except Exception:
            pass
    results.sort(key=lambda x: x["straight_km"])
    return results

def determine_tariff_period(arrival_dt: datetime, is_holiday: bool, provider_key: str):
    p_info = PROVIDERS[provider_key]
    if not p_info["has_tou"]:
        return {"period": "Flat Rate (อัตราเดียว)", "rate": p_info["on_peak"], "reason": f"{provider_key} คิดอัตราคงที่ตลอด 24 ชม."}
    if is_holiday:
        return {"period": "Off-Peak (วันหยุดนักขัตฤกษ์)", "rate": p_info["off_peak"], "reason": "ตรงกับวันหยุดนักขัตฤกษ์ -> ได้อัตรา Off-Peak"}
    if arrival_dt.weekday() >= 5:
        return {"period": "Off-Peak (เสาร์-อาทิตย์)", "rate": p_info["off_peak"], "reason": "วันสุดสัปดาห์ -> ได้อัตรา Off-Peak"}
    if time(9, 0) <= arrival_dt.time() < time(22, 0):
        return {"period": "On-Peak (จ.-ศ. 09:00-22:00)", "rate": p_info["on_peak"], "reason": f"ถึงเวลา {arrival_dt.strftime('%H:%M')} น. ช่วง On-Peak"}
    return {"period": "Off-Peak (จ.-ศ. 22:00-09:00)", "rate": p_info["off_peak"], "reason": f"ถึงเวลา {arrival_dt.strftime('%H:%M')} น. นอกช่วง On-Peak"}

all_cached_stations = load_local_stations()

with st.sidebar:
    st.header("🗄️ ฐานข้อมูลสถานีในเครื่อง")
    st.metric("สถานีพร้อมใช้งานทันที (Offline DB)", f"{len(all_cached_stations)} แห่ง")
    if os.path.exists(LOCAL_DB_FILE):
        st.success(f"พบไฟล์ `{LOCAL_DB_FILE}` ในเครื่องแล้ว")
    else:
        st.info(f"ยังไม่พบ `{LOCAL_DB_FILE}` (รัน `python update_db.py` เพื่อทยอยดูดข้อมูลเก็บไว้)")
    use_live_fallback = st.checkbox("ดึงเสริมจากเน็ตอัตโนมัติ (กรณีจุดที่ยังไม่เคยซิงก์)", value=True)

    st.divider()
    st.header("🚘 ข้อมูลรถ EV & ตั้งค่า")
    car_model = st.text_input("รุ่นรถยนต์", value="Chery V23 Play")
    battery_kwh = st.number_input("ความจุแบตเตอรี่ (kWh)", value=59.93, min_value=10.0, max_value=150.0, step=0.01)
    efficiency_km_per_kwh = st.number_input("อัตราสิ้นเปลืองเฉลี่ย (km/kWh)", value=6.20, min_value=2.0, max_value=12.0, step=0.1)
    avg_dc_kw = st.number_input("กำลังไฟชาร์จ DC เฉลี่ย (kW)", value=85.0, min_value=10.0, max_value=350.0, step=5.0)
    charging_loss_pct = st.number_input("Charging Loss (%)", value=5.0, min_value=0.0, max_value=25.0, step=0.5)

    st.divider()
    longdo_api_key = st.text_input("Longdo Map API Key (ไม่บังคับ)", type="password")
    ocm_api_key = st.text_input("Open Charge Map API Key (ไม่บังคับ)", type="password")

st.title("⚡ ระบบวางแผนเส้นทาง ค้นหาจุดชาร์จ และคำนวณค่าไฟ EV")
st.caption(f"รถ: **{car_model}** | แบต **{battery_kwh} kWh** | วิ่งได้สูงสุด ~**{battery_kwh * efficiency_km_per_kwh:.0f} km**")

mode = st.radio("เลือกโหมด:", ["📍 โหมด GPS ค้นหาจุดชาร์จใกล้ฉันทันที", "🛣️ โหมดวางแผนเส้นทาง (ต้นทาง → ปลายทาง)"], horizontal=True)

col_time1, col_time2, col_time3 = st.columns([1.2, 1.2, 1])
with col_time1:
    depart_date = st.date_input("วันที่ออกเดินทาง", value=datetime.now().date())
with col_time2:
    depart_time = st.time_input("เวลาออกเดินทาง", value=datetime.now().time().replace(second=0, microsecond=0))
with col_time3:
    is_public_holiday = st.checkbox("วันหยุดนักขัตฤกษ์ (Off-Peak)", value=False)

depart_dt = datetime.combine(depart_date, depart_time)
start_soc = st.slider("🔋 แบตเตอรี่เริ่มต้น (%)", 5, 100, 100)

selected_station = None
travel_distance_km = 0.0
travel_duration_min = 0.0

if mode == "📍 โหมด GPS ค้นหาจุดชาร์จใกล้ฉันทันที":
    g1, g2, g3 = st.columns(3)
    gps_lat = g1.number_input("Latitude", value=13.7025, format="%.6f")
    gps_lon = g2.number_input("Longitude", value=100.6015, format="%.6f")
    search_radius = g3.slider("รัศมีค้นหา (กม.)", 5, 250, 150)

    nearby_list = get_stations_near(gps_lat, gps_lon, search_radius, all_cached_stations, use_live_fallback, ocm_api_key)
    if nearby_list:
        labels = [f"{i+1}. {s['name']} (~{s['straight_km']:.1f} กม. | {s['provider']})" for i, s in enumerate(nearby_list)]
        idx = st.selectbox("เลือกสถานีชาร์จ:", range(len(nearby_list)), format_func=lambda i: labels[i])
        selected_station = nearby_list[idx]
        r_info = get_osrm_route(gps_lat, gps_lon, selected_station["lat"], selected_station["lon"])
        travel_distance_km, travel_duration_min = r_info["distance_km"], r_info["duration_min"]
        st.map(pd.DataFrame([{"lat": gps_lat, "lon": gps_lon}] + [{"lat": s["lat"], "lon": s["lon"]} for s in nearby_list]), latitude="lat", longitude="lon", size=20)
else:
    r1, r2, r3 = st.columns([2, 2, 1])
    origin_input = r1.text_input("จุดเริ่มต้น (Origin)", key="origin_text")
    dest_input = r2.text_input("จุดหมายปลายทาง (Destination)", key="dest_text")
    r3.write("")
    r3.write("")
    if r3.button("🔄 สลับไป-กลับ"):
        st.session_state.origin_text, st.session_state.dest_text = st.session_state.dest_text, st.session_state.origin_text
        st.rerun()

    orig_geo = geocode_place(origin_input, longdo_api_key)
    dest_geo = geocode_place(dest_input, longdo_api_key)
    if orig_geo and dest_geo:
        r_info = get_osrm_route(orig_geo["lat"], orig_geo["lon"], dest_geo["lat"], dest_geo["lon"])
        total_km, total_min, coords = r_info["distance_km"], r_info["duration_min"], r_info["coords"]
        m1, m2, m3 = st.columns(3)
        m1.metric("ระยะทางรวม", f"{total_km:.1f} กม.")
        m2.metric("เวลาขับขี่", f"{int(total_min // 60)} ชม. {int(total_min % 60)} นาที")
        m3.metric("แบตที่ใช้ทั้งเส้นทาง", f"{(total_km / efficiency_km_per_kwh) / battery_kwh * 100.0:.1f}%")

        mid_lat, mid_lon = (orig_geo["lat"] + dest_geo["lat"]) / 2, (orig_geo["lon"] + dest_geo["lon"]) / 2
        route_stations = get_stations_near(mid_lat, mid_lon, max(40.0, total_km * 0.6), all_cached_stations, use_live_fallback, ocm_api_key)
        if route_stations:
            for s in route_stations:
                s["from_origin_km"] = haversine_km(orig_geo["lat"], orig_geo["lon"], s["lat"], s["lon"])
            route_stations.sort(key=lambda x: x["from_origin_km"])
            labels = [f"{s['name']} (ห่างจุดเริ่มต้น ~{s['from_origin_km']:.1f} กม. | {s['provider']})" for s in route_stations]
            idx = st.selectbox("เลือกสถานีแวะชาร์จ:", range(len(route_stations)), format_func=lambda i: labels[i])
            selected_station = route_stations[idx]
            leg = get_osrm_route(orig_geo["lat"], orig_geo["lon"], selected_station["lat"], selected_station["lon"])
            travel_distance_km, travel_duration_min = leg["distance_km"], leg["duration_min"]
        if coords:
            st.map(pd.DataFrame(coords[::max(1, len(coords) // 100)], columns=["lat", "lon"]), latitude="lat", longitude="lon", size=10)

st.divider()
st.subheader("🧮 คำนวณแบตเตอรี่คงเหลือและค่าชาร์จอัตโนมัติ")

if selected_station:
    provider_override = st.selectbox("ผู้ให้บริการ:", list(PROVIDERS.keys()), index=list(PROVIDERS.keys()).index(selected_station["provider"]))
    soc_used = ((travel_distance_km / efficiency_km_per_kwh) / battery_kwh) * 100.0
    arrival_soc = max(0.0, start_soc - soc_used)
    arrival_dt = depart_dt + timedelta(minutes=travel_duration_min)
    tariff = determine_tariff_period(arrival_dt, is_public_holiday, provider_override)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("ระยะทางถึงจุดชาร์จ", f"{travel_distance_km:.1f} กม.")
    c2.metric("เวลาถึงสถานี", arrival_dt.strftime("%H:%M น."))
    c3.metric("แบตเมื่อถึงสถานี", f"{arrival_soc:.1f}%", delta=f"-{soc_used:.1f}%", delta_color="inverse")
    c4.metric("เรตค่าไฟอัตโนมัติ", f"{tariff['rate']:.2f} บ./kWh", delta=tariff["period"])

    target_soc = st.slider("🎯 เป้าหมายการชาร์จ (%)", min(95, int(math.ceil(arrival_soc)) + 1), 100, max(80, min(95, int(math.ceil(arrival_soc)) + 5)))
    net_kwh = battery_kwh * max(0.0, (target_soc - arrival_soc)) / 100.0
    loss_factor = 1.0 + (charging_loss_pct / 100.0)
    billed_kwh = net_kwh * loss_factor
    total_cost = billed_kwh * tariff["rate"]
    est_min = (billed_kwh / max(1.0, min(avg_dc_kw, selected_station.get("kw", avg_dc_kw)))) * 60.0

    r1, r2, r3 = st.columns(3)
    r1.metric("พลังงานรวม Loss", f"{billed_kwh:.2f} kWh")
    r2.metric("ค่าชาร์จโดยประมาณ", f"{total_cost:.2f} บาท")
    r3.metric("เวลาชาร์จโดยประมาณ", f"{int(est_min)} นาที")

    with st.expander("📐 สูตรที่ระบบเลือกใช้", expanded=True):
        st.markdown(f"- **เงื่อนไข:** {tariff['reason']}\n- **สูตร:** `{net_kwh:.2f} kWh × {loss_factor:.2f} (Loss) × {tariff['rate']:.2f} บาท = {total_cost:.2f} บาท`")

    sim_col, log_col = st.columns([1.2, 1])
    with sim_col:
        st.subheader("🖥️ จำลองหน้าจอตู้ชาร์จ")
        prog = st.slider("ความคืบหน้า (%)", 0, 100, 100)
        st.progress(prog / 100.0)
        sc1, sc2, sc3 = st.columns(3)
        sc1.metric("SOC", f"{arrival_soc + (target_soc - arrival_soc) * (prog / 100.0):.1f}%")
        sc2.metric("จ่ายไฟ", f"{billed_kwh * (prog / 100.0):.2f} kWh")
        sc3.metric("ยอดเงิน", f"{total_cost * (prog / 100.0):.2f} ฿")
    with log_col:
        st.subheader("🧾 บันทึกประวัติ")
        if st.button("➕ บันทึกรายการ", use_container_width=True):
            st.session_state.expense_log.append({
                "วันที่/เวลา": arrival_dt.strftime("%Y-%m-%d %H:%M"),
                "สถานี": selected_station["name"],
                "ผู้ให้บริการ": provider_override,
                "ช่วงเวลา": tariff["period"],
                "SOC": f"{arrival_soc:.0f}% -> {target_soc}%",
                "kWh": round(billed_kwh, 2),
                "ยอดชำระ (บาท)": round(total_cost, 2),
            })
            st.success("บันทึกแล้ว")

if st.session_state.expense_log:
    log_df = pd.DataFrame(st.session_state.expense_log)
    st.dataframe(log_df, use_container_width=True)
    buf = io.StringIO()
    log_df.to_csv(buf, index=False, encoding="utf-8-sig")
    st.download_button("⬇️ ดาวน์โหลดประวัติ (.CSV)", buf.getvalue(), f"ev_log_{datetime.now().strftime('%Y%m%d')}.csv", "text/csv")
