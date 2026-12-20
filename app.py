import re
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(page_title="EV Smart Route Planner (Free)", page_icon="⚡", layout="wide")
st.subheader("⚡ EV Smart Route & Battery Planner")

def extract_coordinates(raw_text):
    """ดึงตัวเลขพิกัด Lat, Lng ทั้งหมดจากข้อความที่วาง"""
    coords = []
    for line in raw_text.splitlines():
        match = re.search(r'(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)', line)
        if match:
            coords.append((float(match.group(1)), float(match.group(2))))
    return coords

@st.cache_data(ttl=3600)
def get_osrm_route(coords_tuple):
    osrm_coords = ";".join([f"{lon},{lat}" for lat, lon in coords_tuple])
    url = "https://" + "router.project-osrm" + f".org/route/v1/driving/{osrm_coords}?overview=full&geometries=geojson&steps=true"
    res = requests.get(url, timeout=15).json()
    if res.get("routes"):
        r = res["routes"][0]
        path = [(c[1], c[0]) for c in r["geometry"]["coordinates"]]
        return path, r["distance"] / 1000.0, r["duration"]
    return [], 0, 0

def find_charging_checkpoints(path, total_dist_km, battery_kwh, start_soc, wh_per_km, target_min_soc=25):
    """คำนวณพิกัดบนเส้นทางที่แบตเตอรี่จะลดลงถึงจุดที่ต้องแวะชาร์จ"""
    if not path or total_dist_km <= 0:
        return []
    
    checkpoints = []
    current_soc = start_soc
    km_per_pct = (battery_kwh * 1000.0 / wh_per_km) / 100.0
    
    total_points = len(path)
    step_km = total_dist_km / total_points
    accumulated_km = 0.0
    
    for i in range(1, total_points):
        accumulated_km += step_km
        current_soc = start_soc - (accumulated_km / km_per_pct)
        
        if current_soc <= target_min_soc:
            checkpoints.append({
                "stop_num": len(checkpoints) + 1,
                "km_from_start": accumulated_km,
                "est_soc": max(0, current_soc),
                "lat": path[i][0],
                "lng": path[i][1]
            })
            # สมมติชาร์จกลับไปที่ 80% เพื่อคำนวณจุดแวะถัดไป
            start_soc = 80.0
            accumulated_km = 0.0
            
    return checkpoints
with st.form("smart_ev_form"):
    st.markdown("**วิธีใส่เส้นทางที่แม่นยำ 100%:** กดค้างบนจุดแวะในแอป Google Maps แล้วก๊อปปี้ตัวเลขพิกัด (เช่น `13.7021, 100.6054`) มาวางบรรทัดละ 1 จุด")
    coord_input = st.text_area(
        "วางพิกัดจุดเริ่มต้น จุดแวะ และปลายทาง (Lat, Lng):",
        value="",
        placeholder="ตัวอย่าง:\n11.8123, 99.7956\n11.7512, 99.7945\n11.4938, 99.6085",
        height=130
    )
    
    c1, c2, c3, c4 = st.columns(4)
    battery_kwh = c1.number_input("แบตเตอรี่ (kWh)", value=59.93, step=1.0)
    start_soc = c2.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=80, step=5)
    wh_per_km = c3.number_input("กินไฟ (Wh/กม.)", value=165, step=5)
    min_soc = c4.number_input("เตือนแวะชาร์จเมื่อต่ำกว่า (%)", min_value=10, max_value=50, value=25, step=5)
    
    st.form_submit_button("⚡ คำนวณเส้นทางและจุดแวะชาร์จ", use_container_width=True)

points = extract_coordinates(coord_input)

if len(points) < 2:
    st.info("👆 กรุณาวางตัวเลขพิกัด (Lat, Lng) อย่างน้อย 2 จุด (จุดเริ่มต้น และ ปลายทาง) แล้วกดปุ่มคำนวณ")
    st.stop()

with st.spinner("กำลังคำนวณเส้นทางและวางแผนจุดแวะชาร์จ..."):
    path, dist_km, dur_sec = get_osrm_route(tuple(points))
    if not path:
        st.error("❌ ไม่สามารถคำนวณเส้นทางได้ กรุณาตรวจสอบตัวเลขพิกัดอีกครั้ง")
        st.stop()

    checkpoints = find_charging_checkpoints(path, dist_km, battery_kwh, start_soc, wh_per_km, min_soc)

used_kwh = (dist_km * wh_per_km) / 1000.0
final_soc = max(0.0, start_soc - (used_kwh / battery_kwh) * 100.0)
hrs, mins = int(dur_sec // 3600), int((dur_sec % 3600) // 60)

m1, m2, m3, m4 = st.columns(4)
m1.metric("ระยะทางรวม", f"{dist_km:.1f} กม.")
m2.metric("เวลาเดินทาง", f"{hrs} ชม. {mins} นาที" if hrs > 0 else f"{mins} นาที")
m3.metric("แบตเมื่อถึงปลายทาง (ถ้าไม่แวะ)", f"{final_soc:.0f}%", f"-{used_kwh:.1f} kWh")
m4.metric("จุดที่ต้องแวะชาร์จ", f"{len(checkpoints)} ครั้ง")

m = folium.Map(location=path[len(path)//2], zoom_start=10)
folium.PolyLine(path, color="#2563eb", weight=5, opacity=0.85).add_to(m)

# ปักหมุดจุดแวะตามเส้นทาง
for idx, pt in enumerate(points, 1):
    color = "blue" if idx == 1 else ("red" if idx == len(points) else "cadetblue")
    label = "จุดเริ่มต้น" if idx == 1 else ("ปลายทาง" if idx == len(points) else f"จุดแวะที่ {idx}")
    folium.Marker(location=pt, tooltip=label, icon=folium.Icon(color=color)).add_to(m)

# ปักหมุดแจ้งเตือนจุดที่แบตต่ำกว่าเกณฑ์
for cp in checkpoints:
    folium.CircleMarker(
        location=(cp["lat"], cp["lng"]),
        radius=11,
        color="#ffffff",
        weight=2,
        fill=True,
        fill_color="#ef4444",
        fill_opacity=0.95,
        tooltip=f"จุดควรแวะชาร์จที่ {cp['stop_num']} (แบตเหลือ ~{cp['est_soc']:.0f}%)"
    ).add_to(m)

st_folium(m, use_container_width=True, height=480)

# สร้างปุ่มลัดเปิด Google Maps ค้นหาตู้ชาร์จตรงจุดที่ต้องแวะ และจุดปลายทาง
st.subheader("🔌 ค้นหาสถานีชาร์จจริงผ่าน Google Maps (อัปเดตเรียลไทม์)")

gmaps_search_prefix = "https://" + "www.google" + ".com/maps/search/EV+charging+station/@"

if checkpoints:
    for cp in checkpoints:
        url = f"{gmaps_search_prefix}{cp['lat']},{cp['lng']},13z"
        st.link_button(
            f"🚨 จุดแวะชาร์จที่ {cp['stop_num']} (กม.ที่ {cp['km_from_start']:.0f} | แบตเหลือ ~{cp['est_soc']:.0f}%) — กดดูตู้ชาร์จใกล้จุดนี้ใน Google Maps",
            url,
            use_container_width=True
        )

end_lat, end_lng = points[-1]
st.link_button(
    f"🏁 กดดูสถานีชาร์จรอบจุดหมายปลายทางใน Google Maps ({end_lat:.4f}, {end_lng:.4f})",
    f"{gmaps_search_prefix}{end_lat},{end_lng},13z",
    use_container_width=True
)
