import re
import time
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="EV Coastal Route & Charger",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

try:
    OCM_API_KEY = st.secrets["OCM_API_KEY"]
except KeyError:
    st.error("⚠️ กรุณาตั้งค่า OCM_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

st.subheader("⚡ EV Coastal Route & Charger Planner")

DEFAULT_STOPS = """โกลเด้นบีช บูทีค รีสอร์ท 113 Suanson Road ตำบล เกาะหลัก อำเภอเมืองประจวบคีรีขันธ์ ประจวบคีรีขันธ์ 77000
โรงพยาบาลกองบิน กองบิน 5 กองบิน 5 ที่ 135 หมู่ 5 เกาะหลัก เมือง ประจวบคีรีขันธ์ 77000
ข้าวต้มปลา ป้าน้อย 36 3167 ตำบลคลองวาฬ อำเภอเมืองประจวบคีรีขันธ์ ประจวบคีรีขันธ์ 77000
หาดคลองวาฬ ประจวบคีรีขันธ์
สถานีบริการน้ำมัน PT สาขาทับสะแก2 36, 2 หมู่ที่5, ตำบลทับสะแก อำเภอทับสะแก ประจวบคีรีขันธ์ 77130"""

def clean_gmaps_lines(raw_text):
    stops = []
    for line in raw_text.splitlines():
        cleaned = re.sub(r'[\ue000-\uf8ff]', '', line).strip()
        if cleaned and len(cleaned) > 2:
            stops.append(cleaned)
    return stops

@st.cache_data(ttl=86400)
def geocode_stop(text):
    # 1. ตรวจจับพิกัดตัวเลขตรงๆ (เช่น 11.8123, 99.7956)
    coord_match = re.search(r'(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)', text)
    if coord_match:
        return (float(coord_match.group(1)), float(coord_match.group(2))), "พิกัดตรง"

    # ลบ Plus Code, รหัสไปรษณีย์ 5 หลัก, และเลขที่บ้าน
    cleaned = re.sub(r'[A-Z0-9]{4}\+[A-Z0-9]{2,3}', '', text)
    cleaned = re.sub(r'\b\d{5}\b', '', cleaned)
    cleaned = re.sub(r'เลขที่\s*\d+\/\d+|เลขที่\s*\d+|\d+\/\d+|หมู่ที่?\s*\d+', '', cleaned).strip()

    # สร้างลำดับคำค้นหาจากละเอียดไปหยาบ เพื่อให้ Nominatim หาเจอแน่นอน
    candidates = [cleaned]
    
    # ดึงระดับ ตำบล + อำเภอ + จังหวัด
    tam_match = re.search(r'(แขวง|ตำบล|ต\.)\s*([^\s]+).*?(เขต|อำเภอ|อ\.|เมือง)\s*([^\s]+).*?(กรุงเทพมหานคร|ประจวบคีรีขันธ์|เพชรบุรี|สมุทรสงคราม|สมุทรสาคร)', cleaned)
    if tam_match:
        candidates.append(f"{tam_match.group(2)} {tam_match.group(4)} {tam_match.group(5)}")
        candidates.append(f"{tam_match.group(4)} {tam_match.group(5)}")

    # ดึงเฉพาะชื่ออำเภอ/ตำบลสำคัญที่รู้จักในประจวบฯ
    for keyword in ["เกาะหลัก ประจวบคีรีขันธ์", "คลองวาฬ ประจวบคีรีขันธ์", "ทับสะแก ประจวบคีรีขันธ์", "หัวหิน ประจวบคีรีขันธ์", "ปราณบุรี ประจวบคีรีขันธ์", "สามร้อยยอด ประจวบคีรีขันธ์", "กุยบุรี ประจวบคีรีขันธ์", "บางสะพาน ประจวบคีรีขันธ์"]:
        if keyword.split()[0] in cleaned:
            candidates.append(keyword)

    headers = {"User-Agent": "EvChargerRoutePlanner/2.0"}
    base_url = "https://" + "nominatim.openstreetmap.org/search"

    seen = set()
    for query in candidates:
        q = query.strip()
        if not q or q in seen:
            continue
        seen.add(q)
        try:
            res = requests.get(
                base_url,
                params={"q": q, "format": "json", "countrycodes": "th", "limit": 1},
                headers=headers,
                timeout=8
            )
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
    res = requests.get(url, timeout=15)
    data = res.json()
    if data.get("routes"):
        route = data["routes"][0]
        path = [(c[1], c[0]) for c in route["geometry"]["coordinates"]]
        return path, route["distance"] / 1000.0, route["duration"]
    return [], 0, 0

@st.cache_data(ttl=3600)
def fetch_chargers(path_tuple, radius_km, dc_only, api_key):
    ocm_url = "https://" + "api.openchargemap.io/v3/poi/"
    step = max(1, len(path_tuple) // 18)
    samples = path_tuple[::step]
    chargers_dict = {}

    for lat, lon in samples:
        params = {
            "output": "json",
            "countrycode": "TH",
            "latitude": lat,
            "longitude": lon,
            "distance": radius_km,
            "distanceunit": "KM",
            "maxresults": 15,
            "key": api_key
        }
        if dc_only:
            params["levelid"] = 3
        try:
            res = requests.get(ocm_url, params=params, timeout=10)
            for item in res.json():
                cid = item.get("ID")
                if cid and cid not in chargers_dict:
                    chargers_dict[cid] = item
        except Exception:
            pass
    return list(chargers_dict.values())

with st.expander("🗺️ รายการจุดแวะในเส้นทาง & ตั้งค่ารถ EV", expanded=True):
    pasted_route = st.text_area("วางข้อความที่ก๊อปปี้จาก Google Maps ได้เลย:", value=DEFAULT_STOPS, height=160)
    col1, col2, col3 = st.columns(3)
    with col1:
        battery_kwh = st.number_input("ขนาดแบตเตอรี่ (kWh)", value=59.93, step=1.0)
    with col2:
        start_soc = st.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=80, step=5)
    with col3:
        wh_per_km = st.number_input("อัตราสิ้นเปลือง (Wh/กม.)", value=165, step=5)

    col4, col5 = st.columns(2)
    with col4:
        dc_only = st.checkbox("แสดงเฉพาะ DC Fast Charge", value=True)
    with col5:
        search_radius = st.selectbox("รัศมีค้นหาจุดชาร์จ (กม.)", [2, 3, 5, 10], index=2)

stops_list = clean_gmaps_lines(pasted_route)

if len(stops_list) < 2:
    st.warning("⚠️ กรุณาระบุจุดเริ่มต้นและปลายทางอย่างน้อย 2 บรรทัด")
    st.stop()

with st.spinner("กำลังแปลงพิกัดและคำนวณเส้นทาง..."):
    resolved = []
    failed_stops = []
    for idx, stop_text in enumerate(stops_list, 1):
        pt, matched_q = geocode_stop(stop_text)
        if pt:
            resolved.append((idx, stop_text, pt, matched_q))
        else:
            failed_stops.append(f"จุดที่ {idx}: {stop_text}")

    if failed_stops:
        st.info("ℹ️ จุดที่ไม่พบพิกัดชัดเจน (ข้ามอัตโนมัติ): " + " | ".join(failed_stops))

    if len(resolved) < 2:
        st.error("❌ แปลงพิกัดได้ไม่ครบ 2 จุด แนะนำให้คลิกขวาบน Google Maps เพื่อก๊อปปี้ตัวเลขพิกัด (เช่น 11.8123, 99.7956) มาวางแทนชื่อสถานที่ครับ")
        st.stop()

    coords_tuple = tuple(item[2] for item in resolved)
    path, dist_km, duration_sec = get_osrm_route(coords_tuple)

    if not path:
        st.error("❌ ไม่สามารถคำนวณเส้นทางได้")
        st.stop()

    chargers = fetch_chargers(tuple(path), search_radius, dc_only, OCM_API_KEY)

# คำนวณพลังงานที่ใช้และแบตเตอรี่คงเหลือ
used_kwh = (dist_km * wh_per_km) / 1000.0
used_pct = (used_kwh / battery_kwh) * 100.0
remain_pct = max(0.0, start_soc - used_pct)
hrs = int(duration_sec // 3600)
mins = int((duration_sec % 3600) // 60)
time_str = f"{hrs} ชม. {mins} นาที" if hrs > 0 else f"{mins} นาที"

# แสดงแถบสรุปผล
m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางรวม", f"{dist_km:.1f} กม.")
m2.metric("เวลาเดินทาง", time_str)
m3.metric("แบตคงเหลือปลายทาง", f"{remain_pct:.0f}%", f"-{used_kwh:.1f} kWh")
m4.metric("จุดชาร์จตามเส้นทาง", f"{len(chargers)} แห่ง")

# สร้างแผนที่ Folium
m = folium.Map(location=path[len(path)//2], zoom_start=10)
folium.PolyLine(path, color="#2563eb", weight=5, opacity=0.85).add_to(m)

# ปักหมุดจุดแวะตามเส้นทาง
for idx, name, pt, matched_q in resolved:
    color = "blue" if idx == 1 else ("red" if idx == len(resolved) else "cadetblue")
    folium.Marker(
        location=pt,
        popup=f"<b>จุดที่ {idx}:</b> {name}<br><small>(พิกัดอ้างอิง: {matched_q})</small>",
        tooltip=f"จุดที่ {idx}",
        icon=folium.Icon(color=color, icon="info-sign")
    ).add_to(m)

# ปักหมุดสถานีชาร์จ EV
gmaps_base = "https://" + "https://google.com"
charger_rows = []

for c in chargers:
    addr = c.get("AddressInfo", {})
    lat, lng = addr.get("Latitude"), addr.get("Longitude")
    title = addr.get("Title", "ไม่ระบุชื่อสถานี")
    
    max_kw = 0
    conns = []
    for conn in c.get("Connections", []):
        kw = conn.get("PowerKW") or 0
        if kw > max_kw:
            max_kw = kw
        ctype = conn.get("ConnectionType", {}).get("Title")
        if ctype:
            conns.append(ctype)
            
    power_str = f"{max_kw} kW" if max_kw > 0 else "ไม่ระบุ kW"
    conn_str = ", ".join(sorted(set(conns))) or "ไม่ระบุหัวชาร์จ"
    nav_url = f"{gmaps_base}{lat},{lng}"
    
    popup_html = f"<b>{title}</b><br>กำลังไฟ: {power_str}<br>หัวชาร์จ: {conn_str}<br><a href='{nav_url}' target='_blank'>เปิดนำทาง Google Maps</a>"
    
    folium.CircleMarker(
        location=(lat, lng),
        radius=8,
        color="#ffffff",
        weight=2,
        fill=True,
        fill_color="#10b981" if max_kw >= 50 else "#f59e0b",
        fill_opacity=0.9,
        popup=folium.Popup(popup_html, max_width=250),
        tooltip=f"{title} ({power_str})"
    ).add_to(m)
    
    charger_rows.append({
        "ชื่อสถานีชาร์จ": title,
        "กำลังไฟสูงสุด": power_str,
        "ประเภทหัวชาร์จ": conn_str,
        "ลิงก์นำทาง": nav_url
    })

st_folium(m, use_container_width=True, height=520)

if charger_rows:
    st.subheader("⚡ รายชื่อสถานีชาร์จตามแนวเส้นทาง")
    st.dataframe(
        charger_rows,
        column_config={"ลิงก์นำทาง": st.column_config.LinkColumn("นำทาง", display_text="เปิด Google Maps")},
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("ℹ️ ไม่พบสถานีชาร์จในฐานข้อมูล Open Charge Map ในรัศมีที่เลือก (ลองขยายรัศมีค้นหาเป็น 5–10 กม. หรือติ๊ก 'แสดงเฉพาะ DC Fast Charge' ออกเพื่อดูตู้ AC เพิ่มเติม)")
