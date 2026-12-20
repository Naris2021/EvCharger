import re
import time
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(page_title="EV Auto Route & Charger", page_icon="⚡", layout="wide")

try:
    OCM_API_KEY = st.secrets["OCM_API_KEY"]
except KeyError:
    OCM_API_KEY = ""

st.subheader("⚡ EV Auto Route & Charger Finder")

def clean_gmaps_lines(raw_text):
    stops = []
    for line in raw_text.splitlines():
        cleaned = re.sub(r'[\ue000-\uf8ff]', '', line).strip()
        if cleaned and len(cleaned) > 2:
            stops.append(cleaned)
    return stops

@st.cache_data(ttl=86400)
def geocode_stop(text):
    coord_match = re.search(r'(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)', text)
    if coord_match:
        return (float(coord_match.group(1)), float(coord_match.group(2))), "พิกัดตรง"

    cleaned = re.sub(r'[A-Z0-9]{4}\+[A-Z0-9]{2,3}', '', text)
    cleaned = re.sub(r'\b\d{5}\b', '', cleaned)
    cleaned = re.sub(r'เลขที่\s*\d+\/\d+|เลขที่\s*\d+|\d+\/\d+|หมู่ที่?\s*\d+', '', cleaned).strip()

    candidates = [cleaned]
    tam_match = re.search(r'(แขวง|ตำบล|ต\.)\s*([^\s]+).*?(เขต|อำเภอ|อ\.|เมือง)\s*([^\s]+)', cleaned)
    if tam_match:
        candidates.append(f"{tam_match.group(2)} {tam_match.group(4)}")
        candidates.append(f"{tam_match.group(4)}")

    headers = {"User-Agent": "EvAutoCharger/7.0"}
    base_url = "https://" + "nominatim.openstreetmap.org/search"

    for q in dict.fromkeys(candidates):
        q = q.strip()
        if not q:
            continue
        try:
            res = requests.get(base_url, params={"q": q, "format": "json", "countrycodes": "th", "limit": 1}, headers=headers, timeout=8)
            data = res.json()
            if data:
                return (float(data[0]["lat"]), float(data[0]["lon"])), q
            time.sleep(0.8)
        except Exception:
            pass
    return None, None

@st.cache_data(ttl=3600)
def get_osrm_route(coords_tuple):
    osrm_coords = ";".join([f"{lon},{lat}" for lat, lon in coords_tuple])
    url = "https://" + f"router.project-osrm.org/route/v1/driving/{osrm_coords}?overview=full&geometries=geojson"
    res = requests.get(url, timeout=15).json()
    if res.get("routes"):
        r = res["routes"][0]
        return [(c[1], c[0]) for c in r["geometry"]["coordinates"]], r["distance"] / 1000.0, r["duration"]
    return [], 0, 0

@st.cache_data(ttl=3600)
def auto_discover_chargers(path_tuple, radius_km, dc_only, ocm_key):
    results = []
    seen_coords = []

    def is_duplicate(lat, lng):
        for slat, slng in seen_coords:
            if abs(lat - slat) < 0.002 and abs(lng - slng) < 0.002:
                return True
        return False

    # 1. ดึงอัตโนมัติจาก OpenStreetMap (Overpass API) ครอบคลุม EleX, PEA, PTT, EA ในไทย
    lats = [p[0] for p in path_tuple]
    lons = [p[1] for p in path_tuple]
    pad = radius_km / 111.0
    bbox = f"{min(lats)-pad},{min(lons)-pad},{max(lats)+pad},{max(lons)+pad}"
    
    overpass_url = "https://" + "overpass-api.de/api/interpreter"
    query = f'[out:json][timeout:15];(node["amenity"="charging_station"]({bbox});way["amenity"="charging_station"]({bbox}););out center;'
    
    samples = path_tuple[::max(1, len(path_tuple) // 35)]
    max_deg = radius_km / 111.0

    try:
        res = requests.post(overpass_url, data={"data": query}, timeout=15).json()
        for el in res.get("elements", []):
            lat = el.get("lat") or el.get("center", {}).get("lat")
            lng = el.get("lon") or el.get("center", {}).get("lon")
            if not lat or not lng:
                continue
            if not any(abs(lat - p[0]) <= max_deg and abs(lng - p[1]) <= max_deg for p in samples):
                continue
            if is_duplicate(lat, lng):
                continue

            tags = el.get("tags", {})
            title = tags.get("name:th") or tags.get("name") or tags.get("operator") or "สถานีชาร์จ EV (OSM)"
            operator = tags.get("operator") or tags.get("brand") or ""
            if operator and operator.lower() not in title.lower():
                title = f"{title} ({operator})"
            
            kw_str = tags.get("socket:type2_combo:output") or tags.get("capacity") or ""
            is_dc = "combo" in str(tags) or "chademo" in str(tags) or any(k in title.lower() for k in ["elex", "volta", "pluz", "ea", "dc", "supercharger"])
            if dc_only and not is_dc and "ac" in title.lower():
                continue

            seen_coords.append((lat, lng))
            results.append({
                "title": title,
                "lat": lat,
                "lng": lng,
                "power": kw_str if kw_str else ("DC Fast Charge" if is_dc else "ไม่ระบุกำลังไฟ"),
                "source": "OpenStreetMap"
            })
    except Exception:
        pass

    # 2. ดึงเสริมอัตโนมัติจาก Open Charge Map API
    if ocm_key:
        ocm_url = "https://" + "api.openchargemap.io/v3/poi/"
        for lat, lon in path_tuple[::max(1, len(path_tuple) // 12)]:
            params = {"output": "json", "countrycode": "TH", "latitude": lat, "longitude": lon, "distance": radius_km, "distanceunit": "KM", "maxresults": 15, "key": ocm_key}
            if dc_only:
                params["levelid"] = 3
            try:
                for item in requests.get(ocm_url, params=params, timeout=8).json():
                    addr = item.get("AddressInfo", {})
                    clat, clng = addr.get("Latitude"), addr.get("Longitude")
                    if not clat or not clng or is_duplicate(clat, clng):
                        continue
                    seen_coords.append((clat, clng))
                    kw_list = [c.get("PowerKW") or 0 for c in item.get("Connections", [])]
                    max_kw = max(kw_list, default=0)
                    results.append({
                        "title": addr.get("Title", "สถานีชาร์จ EV"),
                        "lat": clat,
                        "lng": clng,
                        "power": f"{max_kw} kW" if max_kw > 0 else "DC/AC",
                        "source": "Open Charge Map"
                    })
            except Exception:
                pass

    return results

with st.form("route_form"):
    pasted_route = st.text_area(
        "วางข้อความจุดแวะที่ก๊อปปี้จาก Google Maps:",
        value="",
        placeholder="วางรายชื่อจุดเริ่มต้น จุดแวะ และปลายทางจาก Google Maps ที่นี่ (บรรทัดละ 1 จุด)...",
        height=150
    )
    c1, c2, c3 = st.columns(3)
    battery_kwh = c1.number_input("แบตเตอรี่ (kWh)", value=59.93, step=1.0)
    start_soc = c2.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=100, step=5)
    wh_per_km = c3.number_input("กินไฟ (Wh/กม.)", value=165, step=5)
    
    c4, c5 = st.columns(2)
    dc_only = c4.checkbox("กรองเฉพาะ DC Fast Charge", value=True)
    search_radius = c5.selectbox("รัศมีค้นหาจากถนน (กม.)", [3, 5, 10, 15], index=1)
    
    submitted = st.form_submit_button("🔍 คำนวณเส้นทางและค้นหาจุดชาร์จ", use_container_width=True)

if not pasted_route.strip():
    st.info("👆 วางรายชื่อจุดแวะจาก Google Maps ด้านบน แล้วกดปุ่ม **คำนวณเส้นทางและค้นหาจุดชาร์จ**")
    st.stop()

stops_list = clean_gmaps_lines(pasted_route)
if len(stops_list) < 2:
    st.warning("⚠️ กรุณาระบุจุดเริ่มต้นและปลายทางอย่างน้อย 2 บรรทัด")
    st.stop()

with st.spinner("กำลังคำนวณเส้นทางและกวาดหาสถานีชาร์จอัตโนมัติ..."):
    resolved = [(i, txt, pt, q) for i, txt in enumerate(stops_list, 1) for pt, q in [geocode_stop(txt)] if pt]
    if len(resolved) < 2:
        st.error("❌ แปลงพิกัดได้ไม่ครบ 2 จุด ลองใส่ชื่ออำเภอ/จังหวัด หรือวางตัวเลขพิกัด (lat, lng) เพิ่มเติม")
        st.stop()

    path, dist_km, dur_sec = get_osrm_route(tuple(x[2] for x in resolved))
    if not path:
        st.error("❌ ไม่สามารถคำนวณเส้นทางได้")
        st.stop()

    chargers = auto_discover_chargers(tuple(path), search_radius, dc_only, OCM_API_KEY)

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

for idx, name, pt, q in resolved:
    color = "blue" if idx == 1 else ("red" if idx == len(resolved) else "cadetblue")
    folium.Marker(location=pt, popup=f"จุดที่ {idx}: {name}", tooltip=f"จุดที่ {idx}", icon=folium.Icon(color=color)).add_to(m)

rows = []
nav_prefix = "https://" + "https://google.com"

for c in chargers:
    lat, lng, title, pwr = c["lat"], c["lng"], c["title"], c["power"]
    nav_url = f"{nav_prefix}{lat},{lng}"
    
    folium.CircleMarker(
        location=(lat, lng), radius=9, color="#ffffff", weight=2, fill=True,
        fill_color="#10b981", fill_opacity=0.95,
        popup=f"{title} ({pwr})", tooltip=f"{title} ({pwr})"
    ).add_to(m)
    rows.append({"สถานีชาร์จ": title, "กำลังไฟ / ประเภท": pwr, "แหล่งข้อมูล": c["source"], "นำทาง": nav_url})

st_folium(m, use_container_width=True, height=500)

if rows:
    st.subheader("⚡ รายชื่อสถานีชาร์จตามแนวเส้นทาง")
    st.dataframe(rows, column_config={"นำทาง": st.column_config.LinkColumn("นำทาง", display_text="เปิด Google Maps")}, use_container_width=True, hide_index=True)
else:
    st.info("ℹ️ ไม่พบสถานีชาร์จในรัศมีที่เลือก ลองขยายรัศมีค้นหาเป็น 10–15 กม.")
