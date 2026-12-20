import math
import re
import urllib.parse
from datetime import datetime, timezone, timedelta
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

try:
    from streamlit_geolocation import streamlit_geolocation
    HAS_GEO = True
except ImportError:
    HAS_GEO = False

st.set_page_config(page_title="EV Thailand Route & Charger", page_icon="⚡", layout="wide")

LONGDO_KEY = st.secrets.get("LONGDO_API_KEY", "")
OCM_KEY = st.secrets.get("OCM_API_KEY", "")

if not LONGDO_KEY:
    st.error("⚠️ กรุณาใส่ LONGDO_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

st.markdown("""
    <style>
        div[data-testid="stHorizontalBlock"]:has(.ev-inline-header) {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            align-items: center !important;
            justify-content: flex-start !important;
            gap: 8px !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.ev-inline-header) > div[data-testid="stColumn"] {
            width: fit-content !important;
            flex: 0 0 auto !important;
            min-width: 0 !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.ev-inline-header) iframe {
            width: 42px !important;
            height: 42px !important;
            display: block !important;
        }
    </style>
""", unsafe_allow_html=True)

h_col1, h_col2 = st.columns([1, 1])
with h_col1:
    st.markdown('<h3 class="ev-inline-header" style="margin:0; padding:0; font-size: 1.25rem; white-space:nowrap;">⚡ EV Thailand Route & Charger</h3>', unsafe_allow_html=True)
with h_col2:
    loc = streamlit_geolocation() if HAS_GEO else None

user_gps = (float(loc["latitude"]), float(loc["longitude"])) if loc and loc.get("latitude") else None

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def extract_from_gmaps_link(url):
    url = url.strip()
    if "goo.gl" in url:
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            url = requests.get(url, headers=headers, allow_redirects=True, timeout=10).url
        except Exception:
            pass

    items = []
    for lng, lat in re.findall(r'!1d(-?\d+\.\d+)!2d(-?\d+\.\d+)', url):
        items.append(f"{lat}, {lng}")

    if not items and "/dir/" in url:
        dir_part = url.split("/dir/")[1].split("/@")[0].split("/data=")[0]
        for part in dir_part.split("/"):
            decoded = urllib.parse.unquote(part).replace("+", " ").strip()
            if len(decoded) > 1:
                items.append(decoded)

    if len(items) < 2:
        for lat, lng in re.findall(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url):
            items.append(f"{lat}, {lng}")

    return items

def parse_user_input(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("http") and ("google." in raw_text or "goo.gl" in raw_text):
        return extract_from_gmaps_link(raw_text)
    return [re.sub(r'[\ue000-\uf8ff]', '', line).strip() for line in raw_text.splitlines() if len(re.sub(r'[\ue000-\uf8ff]', '', line).strip()) > 2]

@st.cache_data(ttl=86400)
def search_longdo_place(text, api_key):
    coord_match = re.search(r'(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)', text)
    if coord_match:
        return (float(coord_match.group(1)), float(coord_match.group(2))), f"พิกัด ({coord_match.group(1)}, {coord_match.group(2)})"

    cleaned = re.sub(r'[A-Z0-9]{4}\+[A-Z0-9]{2,3}|\b\d{5}\b', '', text).strip()
    words = cleaned.split()
    short_name = " ".join(words[:3]) if len(words) > 3 else cleaned
    search_url = "https://" + "search.longdo" + ".com/mapsearch/json/search"

    for q in dict.fromkeys([cleaned, short_name]):
        try:
            res = requests.get(search_url, params={"keyword": q, "limit": 1, "key": api_key}, timeout=8).json()
            if res.get("data"):
                item = res["data"][0]
                return (float(item["lat"]), float(item["lon"])), item.get("name", q)
        except Exception:
            pass
    return None, None

@st.cache_data(ttl=3600)
def get_osrm_route(coords_tuple):
    osrm_coords = ";".join([f"{lon},{lat}" for lat, lon in coords_tuple])
    url = "https://" + "router.project-osrm" + f".org/route/v1/driving/{osrm_coords}?overview=full&geometries=geojson"
    res = requests.get(url, timeout=15).json()
    if res.get("routes"):
        r = res["routes"][0]
        return [(c[1], c[0]) for c in r["geometry"]["coordinates"]], r["distance"] / 1000.0, r["duration"]
    return [], 0, 0

def infer_connector_info(title, ocm_specs):
    if ocm_specs:
        if any(k in ocm_specs.lower() for k in ["ccs", "chademo", "dc"]) and "fast charge" not in ocm_specs.lower():
            return ocm_specs.replace("⚡ ", "⚡ DC Fast Charge: ")
        return ocm_specs

    t = title.lower()
    if any(k in t for k in ["elex", "egat"]):
        return "⚡ DC Fast Charge: CCS2 (120-180 kW)"
    if any(k in t for k in ["pluz", "ptt", "ปตท"]):
        return "⚡ DC Fast Charge: CCS2 / AC Type 2 (25-120 kW)"
    if any(k in t for k in ["volta", "pea", "บางจาก"]):
        return "⚡ DC Fast Charge: CCS2 / CHAdeMO / Type 2 (50 kW)"
    if any(k in t for k in ["igreen", "บ้านชาร์จ"]):
        return "⚡ DC Fast Charge: CCS2 (60-120 kW)"
    if any(k in t for k in ["ea anywhere", "supercharger", "tesla", "byd", "rever", "mg", "gwm", "neta"]):
        return "⚡ DC Fast Charge: CCS2 / AC Type 2"
    if any(k in t for k in ["mea", "evolt", "sharge", "on-ion", "โรงแรม", "resort", "hotel", "คอนโด"]):
        return "🔌 AC Normal Charge: Type 2 (7.4 - 22 kW)"
    return "🔌 CCS2 Fast Charge / Type 2 (ตรวจสอบกำลังไฟหน้าตู้)"

@st.cache_data(ttl=3600)
def get_ocm_specs(path_tuple, radius_km, ocm_key):
    specs = []
    if not ocm_key:
        return specs
    ocm_url = "https://" + "api.openchargemap" + ".io/v3/poi/"
    sample_points = path_tuple if len(path_tuple) == 1 else path_tuple[::max(1, len(path_tuple) // 10)]
    for lat, lon in sample_points:
        params = {"output": "json", "countrycode": "TH", "latitude": lat, "longitude": lon, "distance": radius_km, "distanceunit": "KM", "maxresults": 25, "key": ocm_key}
        try:
            for item in requests.get(ocm_url, params=params, timeout=8).json():
                addr = item.get("AddressInfo", {})
                clat, clng = addr.get("Latitude"), addr.get("Longitude")
                conns = item.get("Connections", [])
                if clat and clng and conns:
                    texts = [f"{c.get('ConnectionType', {}).get('Title', '')} ({c.get('PowerKW')} kW)" if c.get("PowerKW") else c.get("ConnectionType", {}).get('Title', '') for c in conns if c.get("ConnectionType", {}).get("Title")]
                    if texts:
                        specs.append((clat, clng, "⚡ " + ", ".join(sorted(set(texts)))))
        except Exception:
            pass
    return specs

@st.cache_data(ttl=3600)
def search_ev_chargers(path_tuple, radius_km, api_key, ocm_key):
    search_url = "https://" + "search.longdo" + ".com/mapsearch/json/search"
    samples = path_tuple if len(path_tuple) == 1 else path_tuple[::max(1, len(path_tuple) // 12)]
    results, seen_ids = [], set()
    ocm_specs = get_ocm_specs(path_tuple, radius_km, ocm_key)

    for lat, lon in samples:
        for kw in ["สถานีชาร์จ", "EV Station", "EleX", "PEA VOLTA", "iGreen", "EA Anywhere"]:
            try:
                params = {"keyword": kw, "lat": lat, "lon": lon, "span": f"{radius_km}km", "limit": 15, "key": api_key}
                for item in requests.get(search_url, params=params, timeout=8).json().get("data", []):
                    pid = item.get("id") or item.get("name")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        clat, clng = float(item["lat"]), float(item["lon"])
                        title = item.get("name", "สถานีชาร์จ EV")
                        matched = next((ospec for olat, olng, ospec in ocm_specs if abs(clat - olat) < 0.003 and abs(clng - olng) < 0.003), "")
                        results.append({"title": title, "lat": clat, "lng": clng, "connector": infer_connector_info(title, matched), "address": item.get("address", "")})
            except Exception:
                pass
    return results

with st.form("longdo_ev_form"):
    pasted_route = st.text_input("วางลิงก์แชร์เส้นทาง (maps.app.goo.gl) หรือรายชื่อจุดแวะจาก Google Maps (ว่างไว้ได้หากกดค้นหาจาก GPS):", value="", placeholder="แตะค้างแล้วกดวางลิงก์ https://goo.gl... หรือกดปุ่มเป้าเล็ง GPS ด้านบน")
    c1, c2, c3, c4 = st.columns(4)
    battery_kwh = c1.number_input("แบตเตอรี่ (kWh)", value=59.93, step=1.0)
    start_soc = c2.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=80, step=5)
    wh_per_km = c3.number_input("กินไฟ (Wh/กม.)", value=165, step=5)
    search_radius = c4.selectbox("รัศมีค้นหาจุดชาร์จ (กม.)", [3, 5, 10, 15], index=1)
    st.form_submit_button("🔍 คำนวณเส้นทางและค้นหาจุดชาร์จ", use_container_width=True)

has_route_input = bool(pasted_route.strip())

if not has_route_input and not user_gps:
    st.info("👆 **กดปุ่มไอคอนเป้าเล็ง (GPS)** ข้างหัวข้อด้านบนเพื่อค้นหาสถานีชาร์จรอบตัวทันที หรือ **วางลิงก์เส้นทางจาก Google Maps** แล้วกดค้นหา")
    st.stop()

is_gps_only_mode = (not has_route_input) and bool(user_gps)
resolved = []
path = []
dist_km, dur_sec = 0.0, 0.0

if is_gps_only_mode:
    with st.spinner(f"📍 กำลังค้นหาสถานีชาร์จ EV รอบตำแหน่ง GPS ของคุณ (รัศมี {search_radius} กม.)..."):
        chargers = search_ev_chargers((user_gps,), search_radius, LONGDO_KEY, OCM_KEY)
        for c in chargers:
            c["dist_from_gps"] = haversine_km(user_gps[0], user_gps[1], c["lat"], c["lng"])
        chargers = sorted(chargers, key=lambda x: x["dist_from_gps"])
        remain_pct = float(start_soc)

    st.success(f"📍 **พบสถานีชาร์จ EV รอบตำแหน่งปัจจุบัน ({user_gps[0]:.5f}, {user_gps[1]:.5f}) จำนวน {len(chargers)} แห่ง** (ในรัศมี {search_radius} กม.)")
    m = folium.Map(location=user_gps, zoom_start=13)
    folium.Marker(location=user_gps, tooltip="📍 ตำแหน่งปัจจุบันของคุณ", icon=folium.Icon(color="green", icon="user")).add_to(m)
    folium.Circle(location=user_gps, radius=search_radius * 1000, color="#10b981", weight=1, fill=True, fill_opacity=0.08).add_to(m)

else:
    stops_list = parse_user_input(pasted_route)
    if len(stops_list) < 2:
        st.warning("⚠️ ไม่พบจุดเริ่มต้นและปลายทางครบ 2 จุดในลิงก์นี้")
        st.stop()

    with st.spinner("กำลังแกะเส้นทาง ค้นหาสถานีชาร์จ และตรวจสอบประเภทหัวชาร์จ..."):
        resolved = [(i, txt, pt, m) for i, txt in enumerate(stops_list, 1) for pt, m in [search_longdo_place(txt, LONGDO_KEY)] if pt]
        if len(resolved) < 2:
            st.error("❌ ค้นหาพิกัดได้ไม่ครบ 2 จุด กรุณาตรวจสอบลิงก์หรือชื่อสถานที่")
            st.stop()

        path, dist_km, dur_sec = get_osrm_route(tuple(x[2] for x in resolved))
        if not path:
            st.error("❌ ไม่สามารถคำนวณเส้นทางได้")
            st.stop()

        chargers = search_ev_chargers(tuple(path), search_radius, LONGDO_KEY, OCM_KEY)
        if user_gps:
            for c in chargers:
                c["dist_from_gps"] = haversine_km(user_gps[0], user_gps[1], c["lat"], c["lng"])
            chargers = sorted(chargers, key=lambda x: x["dist_from_gps"])

    used_kwh = (dist_km * wh_per_km) / 1000.0
    remain_pct = max(0.0, start_soc - (used_kwh / battery_kwh) * 100.0)
    hrs, mins = int(dur_sec // 3600), int((dur_sec % 3600) // 60)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("ระยะทางรวม", f"{dist_km:.1f} กม.")
    m2.metric("เวลาเดินทาง", f"{hrs} ชม. {mins} นาที" if hrs > 0 else f"{mins} นาที")
    m3.metric("แบตคงเหลือ", f"{remain_pct:.0f}%", f"-{used_kwh:.1f} kWh")
    m4.metric("จุดชาร์จที่พบ", f"{len(chargers)} แห่ง")

    m = folium.Map(location=path[len(path)//2], zoom_start=10)
    folium.PolyLine(path, color="#2563eb", weight=5, opacity=0.85).add_to(m)

    if user_gps:
        folium.Marker(location=user_gps, tooltip="📍 ตำแหน่งปัจจุบันของคุณ", icon=folium.Icon(color="green", icon="user")).add_to(m)

    for idx, name, pt, matched in resolved:
        color = "blue" if idx == 1 else ("red" if idx == len(resolved) else "cadetblue")
        folium.Marker(location=pt, popup=f"จุดที่ {idx}: {matched}", tooltip=f"จุดที่ {idx}: {matched}", icon=folium.Icon(color=color)).add_to(m)

rows = []
nav_prefix = "https://" + "www.google" + ".com/maps/dir/?api=1&destination="

for c in chargers:
    lat, lng, title, conn_info = c["lat"], c["lng"], c["title"], c["connector"]
    nav_url = f"{nav_prefix}{lat},{lng}"
    is_dc = "Fast Charge" in conn_info or "CCS" in conn_info
    dist_txt = f" (~{c['dist_from_gps']:.1f} กม.)" if "dist_from_gps" in c else ""
    folium.CircleMarker(
        location=(lat, lng),
        radius=9,
        color="#ffffff",
        weight=2,
        fill=True,
        fill_color="#10b981" if is_dc else "#f59e0b",
        fill_opacity=0.95,
        popup=f"{title}{dist_txt} | {conn_info}",
        tooltip=f"{title}{dist_txt} ({conn_info})"
    ).add_to(m)

    row_item = {"สถานีชาร์จ": title}
    if "dist_from_gps" in c:
        row_item["ระยะห่าง (กม.)"] = f"{c['dist_from_gps']:.1f}"
    row_item["ประเภทหัวชาร์จ / กำลังไฟ"] = conn_info
    row_item["ที่อยู่"] = c["address"]
    row_item["นำทาง"] = nav_url
    rows.append(row_item)

st_folium(m, use_container_width=True, height=480)

if rows:
    st.subheader("⚡ รายชื่อสถานีชาร์จและประเภทหัวชาร์จ" + (" (เรียงจากใกล้คุณที่สุด)" if user_gps else ""))
    conn_filter = st.radio("กรองตามประเภทหัวชาร์จ:", ["ทั้งหมด", "⚡ DC Fast Charge (CCS2)", "🔌 AC Normal Charge (Type 2)"], horizontal=True)
    if conn_filter == "⚡ DC Fast Charge (CCS2)":
        filtered_chargers = [c for c in chargers if "Fast Charge" in c["connector"] or "CCS" in c["connector"]]
        filtered_rows = [r for r in rows if "Fast Charge" in r["ประเภทหัวชาร์จ / กำลังไฟ"] or "CCS" in r["ประเภทหัวชาร์จ / กำลังไฟ"]]
    elif conn_filter == "🔌 AC Normal Charge (Type 2)":
        filtered_chargers = [c for c in chargers if "AC Normal Charge" in c["connector"]]
        filtered_rows = [r for r in rows if "AC Normal Charge" in r["ประเภทหัวชาร์จ / กำลังไฟ"]]
    else:
        filtered_chargers = chargers
        filtered_rows = rows

    if filtered_rows:
        st.dataframe(filtered_rows, column_config={"นำทาง": st.column_config.LinkColumn("นำทาง", display_text="เปิด Google Maps")}, use_container_width=True, hide_index=True)
    else:
        st.warning("ไม่พบสถานีชาร์จตามประเภทหัวชาร์จที่เลือกในรัศมีนี้")
else:
    filtered_chargers = []
    if is_gps_only_mode:
        st.warning(f"⚠️ ไม่พบสถานีชาร์จในรัศมี {search_radius} กม. รอบจุดนี้ ลองเปลี่ยนตัวเลือก **รัศมีค้นหาจุดชาร์จ** เป็น 10 หรือ 15 กม. แล้วกดค้นหาอีกครั้ง")

center_lat, center_lng = user_gps if is_gps_only_mode else path[len(path)//2]
gmaps_live = "https://" + "www.google" + f".com/maps/search/EV+charging+station/@{center_lat},{center_lng},13z"
st.link_button("🔎 เช็กจุดชาร์จทั้งหมดในพื้นที่นี้บน Google Maps (อัปเดตเรียลไทม์)", gmaps_live, use_container_width=True)

st.divider()
st.subheader("🔋 เลือกสถานีชาร์จ & คำนวณเส้นทางจากจุดปัจจุบัน/ค่าไฟ")

station_names = ["กำหนดค่าตู้ชาร์จเอง"] + [
    f"{c['title']} ({c['dist_from_gps']:.1f} กม.)" if "dist_from_gps" in c else c["title"]
    for c in filtered_chargers
]
selected_label = st.selectbox("📍 เลือกสถานีชาร์จที่จะแวะ:", station_names)

st_data = None
if selected_label != "กำหนดค่าตู้ชาร์จเอง":
    idx_sel = station_names.index(selected_label) - 1
    st_data = filtered_chargers[idx_sel]

selected_station = st_data["title"] if st_data else "กำหนดค่าตู้ชาร์จเอง"
est_soc_at_station = max(1, int(round(remain_pct)))
travel_sec_to_station = dur_sec
selected_nav_url = ""

if st_data:
    selected_nav_url = f"{nav_prefix}{st_data['lat']},{st_data['lng']}"
    if user_gps:
        sub_path, sub_dist, sub_dur = get_osrm_route((user_gps, (st_data["lat"], st_data["lng"])))
        if sub_path:
            travel_sec_to_station = sub_dur
            sub_used_kwh = (sub_dist * wh_per_km) / 1000.0
            sub_used_pct = (sub_used_kwh / battery_kwh) * 100.0
            est_soc_at_station = max(1, int(round(start_soc - sub_used_pct)))
            sub_mins = int(round(sub_dur / 60))
            st.success(f"🧭 **จากตำแหน่ง GPS ปัจจุบัน → {selected_station}:** ระยะทาง **{sub_dist:.1f} กม.** (~{sub_mins} นาที) | ใช้ไฟ ~{sub_used_kwh:.1f} kWh")

            m_sub = folium.Map(location=sub_path[len(sub_path)//2], zoom_start=12)
            folium.PolyLine(sub_path, color="#f97316", weight=6, opacity=0.9).add_to(m_sub)
            folium.Marker(location=user_gps, tooltip="📍 ตำแหน่งปัจจุบันของคุณ", icon=folium.Icon(color="green", icon="user")).add_to(m_sub)
            folium.Marker(location=(st_data["lat"], st_data["lng"]), tooltip=f"⚡ {selected_station}", icon=folium.Icon(color="red", icon="flash")).add_to(m_sub)
            st_folium(m_sub, use_container_width=True, height=350, key="sub_route_map")
    else:
        st.warning("💡 กดปุ่มไอคอนเป้าเล็ง (GPS) ข้างหัวข้อด้านบน หากต้องการให้คำนวณระยะทางและวาดเส้นทางจากตำแหน่งปัจจุบันของคุณไปยังสถานีนี้")

# ตรวจสอบประเภทวันและเวลาที่คาดว่าจะถึงตู้ชาร์จแบบอัตโนมัติ (TOU)
tz_bkk = timezone(timedelta(hours=7))
arrival_dt = datetime.now(tz_bkk) + timedelta(seconds=travel_sec_to_station)
thai_days = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]
day_name = thai_days[arrival_dt.weekday()]
is_weekend = arrival_dt.weekday() >= 5
is_off_peak = (arrival_dt.hour >= 22 or arrival_dt.hour < 9) or is_weekend

if is_weekend:
    tou_reason = f"วัน{day_name} (วันหยุดเสาร์-อาทิตย์ ทั้งวัน)"
elif arrival_dt.hour >= 22 or arrival_dt.hour < 9:
    tou_reason = f"วัน{day_name} เวลา {arrival_dt.strftime('%H:%M')} น. (ช่วง 22:00 - 09:00 น.)"
else:
    tou_reason = f"วัน{day_name} เวลา {arrival_dt.strftime('%H:%M')} น. (ช่วง 09:00 - 22:00 น. วันธรรมดา)"

period_label = "🌙 Off-Peak (อัตราประหยัด)" if is_off_peak else "☀️ On-Peak (อัตราปกติ)"

# เลือกสูตรและอัตราค่าบริการตามสถานีที่เลือก + ช่วงเวลาอัตโนมัติ
default_kw = 85.0
station_conn_display = "🔌 กำหนดค่าหัวชาร์จและกำลังไฟด้วยตนเอง"
t_low = selected_station.lower()

if st_data:
    station_conn_display = st_data["connector"]
    kw_match = re.search(r'(\d+(?:\.\d+)?)\s*kW', station_conn_display, re.IGNORECASE)
    if kw_match:
        default_kw = float(kw_match.group(1))
    elif "AC" in station_conn_display:
        default_kw = 7.4

if any(k in t_low for k in ["elex", "egat"]):
    provider_rule = "สูตรค่าย EleX by EGAT (คิดเรตคงที่มาตรฐานทุกช่วงเวลา 7.5 บาท/หน่วย)"
    default_rate = 7.5
elif any(k in t_low for k in ["igreen", "บ้านชาร์จ"]):
    provider_rule = "สูตรเครือข่าย iGreen+ (คิดเรตคงที่ DC Fast Charge 7.5 บาท/หน่วย)"
    default_rate = 7.5
elif any(k in t_low for k in ["pluz", "ptt", "ปตท"]):
    provider_rule = f"สูตรค่าย PTT EV Station PluZ แยกตาม TOU ({'Off-Peak 5.9' if is_off_peak else 'On-Peak 7.5'} บาท/หน่วย)"
    default_rate = 5.9 if is_off_peak else 7.5
elif any(k in t_low for k in ["volta", "pea", "บางจาก"]):
    provider_rule = f"สูตรค่าย PEA VOLTA แยกตาม TOU ({'Off-Peak 5.5' if is_off_peak else 'On-Peak 7.9'} บาท/หน่วย)"
    default_rate = 5.5 if is_off_peak else 7.9
else:
    provider_rule = f"สูตรมาตรฐาน TOU ทั่วไป ({'Off-Peak 5.9' if is_off_peak else 'On-Peak 7.5'} บาท/หน่วย)"
    default_rate = 5.9 if is_off_peak else 7.5

st.info(
    f"**ข้อมูลหัวชาร์จ:** {station_conn_display}\n\n"
    f"🤖 **ระบบเลือกสูตรคำนวณอัตโนมัติ:**\n"
    f"- **เวลาคาดว่าจะถึงจุดชาร์จ:** {tou_reason} → จัดอยู่ในช่วง **{period_label}**\n"
    f"- **เกณฑ์ที่ใช้คำนวณ:** {provider_rule}"
)

cc1, cc2, cc3, cc4 = st.columns(4)
current_soc_input = cc1.number_input("แบตคงเหลือ ณ จุดชาร์จ (%)", min_value=1, max_value=99, value=est_soc_at_station, step=1)
target_soc = cc2.number_input("ชาร์จกลับไปที่ (%)", min_value=20, max_value=100, value=80, step=5)
charger_kw = cc3.number_input("กำลังไฟตู้ชาร์จ (kW)", min_value=3.0, max_value=360.0, value=float(default_kw), step=5.0)
rate_thb = cc4.number_input("ค่าไฟที่ใช้คำนวณ (บาท/หน่วย)", min_value=1.0, max_value=15.0, value=float(default_rate), step=0.1)

include_loss = st.checkbox("รวมค่าความสูญเสียพลังงานหน้าตู้ (+5%)", value=True)

need_pct = max(0.0, target_soc - current_soc_input)
net_kwh = (need_pct / 100.0) * battery_kwh
billed_kwh = net_kwh * 1.05 if include_loss else net_kwh

actual_kw = min(charger_kw, 85.0) if charger_kw >= 25 else min(charger_kw, 7.4)
charge_hours = billed_kwh / (actual_kw * 0.92) if actual_kw > 0 else 0
charge_mins = int(round(charge_hours * 60))
est_cost = billed_kwh * rate_thb

loss_formula_txt = " × 1.05 (รวม Loss 5%)" if include_loss else ""
st.caption(f"📐 **สูตรคำนวณ:** `[({target_soc}% - {current_soc_input}%) × {battery_kwh} kWh{loss_formula_txt}] × {rate_thb:.2f} บาท/หน่วย`")

r1, r2, r3 = st.columns(3)
r1.metric("พลังงานที่ตัดมิเตอร์ตู้ชาร์จ", f"{billed_kwh:.1f} kWh", f"+{need_pct:.0f}% (เข้าแบต {net_kwh:.1f} kWh)")
r2.metric("เวลาชาร์จโดยประมาณ", f"{charge_mins // 60} ชม. {charge_mins % 60} นาที" if charge_mins >= 60 else f"{charge_mins} นาที", f"รถรับไฟเฉลี่ย ~{actual_kw:.0f} kW")
r3.metric("ประมาณการค่าไฟสุทธิ", f"{est_cost:,.0f} บาท", f"เรต {rate_thb:.1f} บ./kWh")

if selected_nav_url:
    st.link_button(f"🚗 กดนำทางไปยัง {selected_station} ใน Google Maps", selected_nav_url, use_container_width=True)
