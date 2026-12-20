import re
import urllib.parse
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(page_title="EV Thailand Route & Charger", page_icon="⚡", layout="wide")

LONGDO_KEY = st.secrets.get("LONGDO_API_KEY", "")
if not LONGDO_KEY:
    st.error("⚠️ กรุณาใส่ LONGDO_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

st.subheader("⚡ EV Thailand Route & Charger")

def extract_from_gmaps_link(url):
    """ขยายลิงก์สั้น maps.app.goo.gl และดึงพิกัด/ชื่อจุดแวะทั้งหมดจากลิงก์ Google Maps"""
    url = url.strip()
    if "goo.gl" in url:
        try:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            resp = requests.get(url, headers=headers, allow_redirects=True, timeout=10)
            url = resp.url
        except Exception:
            pass

    items = []
    # 1. ดึงพิกัดจากพารามิเตอร์ !1d(lng)!2d(lat) ที่ฝังในเส้นทาง
    data_coords = re.findall(r'!1d(-?\d+\.\d+)!2d(-?\d+\.\d+)', url)
    if data_coords:
        for lng, lat in data_coords:
            items.append(f"{lat}, {lng}")

    # 2. ดึงพิกัดหรือชื่อสถานที่ที่อยู่หลัง /dir/
    if not items and "/dir/" in url:
        dir_part = url.split("/dir/")[1].split("/@")[0].split("/data=")[0]
        for part in dir_part.split("/"):
            decoded = urllib.parse.unquote(part).replace("+", " ").strip()
            if decoded and len(decoded) > 1:
                items.append(decoded)

    # 3. สำรอง: ดึงพิกัด @lat,lng กรณีลิงก์มีจุดเดียว
    if len(items) < 2:
        at_coords = re.findall(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url)
        for lat, lng in at_coords:
            items.append(f"{lat}, {lng}")

    return items

def parse_user_input(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("http") and ("https://google.com" in raw_text or "goo.gl" in raw_text):
        return extract_from_gmaps_link(raw_text)
    
    stops = []
    for line in raw_text.splitlines():
        cleaned = re.sub(r'[\ue000-\uf8ff]', '', line).strip()
        if cleaned and len(cleaned) > 2:
            stops.append(cleaned)
    return stops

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

@st.cache_data(ttl=3600)
def search_ev_chargers_longdo(path_tuple, radius_km, api_key):
    search_url = "https://" + "search.longdo" + ".com/mapsearch/json/search"
    samples = path_tuple[::max(1, len(path_tuple) // 12)]
    results, seen_ids = [], set()

    for lat, lon in samples:
        for kw in ["สถานีชาร์จ", "EV Station", "EleX", "PEA VOLTA", "iGreen", "EA Anywhere"]:
            try:
                params = {"keyword": kw, "lat": lat, "lon": lon, "span": f"{radius_km}km", "limit": 10, "key": api_key}
                for item in requests.get(search_url, params=params, timeout=8).json().get("data", []):
                    pid = item.get("id") or item.get("name")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        results.append({"title": item.get("name", "สถานีชาร์จ EV"), "lat": float(item["lat"]), "lng": float(item["lon"]), "address": item.get("address", "")})
            except Exception:
                pass
    return results

with st.form("longdo_ev_form"):
    pasted_route = st.text_area(
        "วางลิงก์แชร์ (maps.app.goo.gl) หรือ ก๊อปปี้รายชื่อจุดแวะจาก Google Maps:",
        value="",
        placeholder="วางลิงก์ https://maps.app.goo.gl/... หรือรายชื่อจุดแวะบรรทัดละ 1 จุด...",
        height=130
    )
    c1, c2, c3, c4 = st.columns(4)
    battery_kwh = c1.number_input("แบตเตอรี่ (kWh)", value=59.93, step=1.0)
    start_soc = c2.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=80, step=5)
    wh_per_km = c3.number_input("กินไฟ (Wh/กม.)", value=165, step=5)
    search_radius = c4.selectbox("รัศมีค้นหาจุดชาร์จ (กม.)", [3, 5, 10, 15], index=1)
    st.form_submit_button("🔍 คำนวณเส้นทางและค้นหาจุดชาร์จ", use_container_width=True)

if not pasted_route.strip():
    st.info("👆 วางลิงก์จาก Google Maps หรือรายชื่อจุดแวะด้านบน แล้วกดปุ่ม **คำนวณเส้นทางและค้นหาจุดชาร์จ**")
    st.stop()

stops_list = parse_user_input(pasted_route)
if len(stops_list) < 2:
    st.warning("⚠️ ไม่พบจุดเริ่มต้นและปลายทางครบ 2 จุดในลิงก์นี้ (แนะนำให้กดปักจุดเริ่มต้นและปลายทางใน Google Maps ก่อนกดแชร์ลิงก์)")
    st.stop()

with st.spinner("กำลังแกะเส้นทาง ค้นหาพิกัดผ่าน Longdo Map และดึงข้อมูลจุดชาร์จ..."):
    resolved = [(i, txt, pt, m) for i, txt in enumerate(stops_list, 1) for pt, m in [search_longdo_place(txt, LONGDO_KEY)] if pt]
    if len(resolved) < 2:
        st.error("❌ ค้นหาพิกัดได้ไม่ครบ 2 จุด กรุณาตรวจสอบลิงก์หรือชื่อสถานที่")
        st.stop()

    path, dist_km, dur_sec = get_osrm_route(tuple(x[2] for x in resolved))
    if not path:
        st.error("❌ ไม่สามารถคำนวณเส้นทางได้")
        st.stop()

    chargers = search_ev_chargers_longdo(tuple(path), search_radius, LONGDO_KEY)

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

for idx, name, pt, matched in resolved:
    color = "blue" if idx == 1 else ("red" if idx == len(resolved) else "cadetblue")
    folium.Marker(location=pt, popup=f"จุดที่ {idx}: {matched}", tooltip=f"จุดที่ {idx}: {matched}", icon=folium.Icon(color=color)).add_to(m)

rows = []
nav_prefix = "https://" + "www.google" + ".com/maps/dir/?api=1&destination="

for c in chargers:
    lat, lng, title = c["lat"], c["lng"], c["title"]
    nav_url = f"{nav_prefix}{lat},{lng}"
    folium.CircleMarker(location=(lat, lng), radius=9, color="#ffffff", weight=2, fill=True, fill_color="#10b981", fill_opacity=0.95, popup=title, tooltip=title).add_to(m)
    rows.append({"สถานีชาร์จ": title, "ที่อยู่": c["address"], "นำทาง": nav_url})

st_folium(m, use_container_width=True, height=500)

if rows:
    st.subheader("⚡ รายชื่อสถานีชาร์จที่พบตามแนวเส้นทาง")
    st.dataframe(rows, column_config={"นำทาง": st.column_config.LinkColumn("นำทาง", display_text="เปิด Google Maps")}, use_container_width=True, hide_index=True)

mid_lat, mid_lng = path[len(path)//2]
gmaps_live = "https://" + "www.google" + f".com/maps/search/EV+charging+station/@{mid_lat},{mid_lng},11z"
st.link_button("🔎 เช็กจุดชาร์จทั้งหมดในพื้นที่นี้บน Google Maps (อัปเดตเรียลไทม์)", gmaps_live, use_container_width=True)
