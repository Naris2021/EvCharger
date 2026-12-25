import os
import re

target_file = "app.py"
if not os.path.exists(target_file):
    raise FileNotFoundError(f"ไม่พบไฟล์ {target_file} ในโฟลเดอร์ปัจจุบัน")

with open(target_file, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Replace fetch_supabase_stations to loop and fetch ALL rows (> 1000 limit)
old_fetch_pattern = re.compile(
    r'@st\.cache_data\(ttl=600, show_spinner=False\)\s*def fetch_supabase_stations\(sb_url, sb_key\):.*?return \[\], f"เชื่อมต่อ Supabase ไม่สำเร็จ: \{e\}"',
    re.DOTALL
)

new_fetch_func = """@st.cache_data(ttl=600, show_spinner=False)
def fetch_supabase_stations(sb_url, sb_key):
    if not sb_url or not sb_key:
        return [], "ยังไม่ได้ระบุ URL หรือ Key ของ Supabase"
    try:
        endpoint = f"{sb_url.rstrip('/')}/rest/v1/ev_stations?select=*&order=id.asc"
        all_rows = []
        batch_size = 1000
        start = 0

        while True:
            end = start + batch_size - 1
            headers = {
                "apikey": sb_key.strip(),
                "Authorization": f"Bearer {sb_key.strip()}",
                "Content-Type": "application/json",
                "Range": f"{start}-{end}"
            }
            resp = requests.get(endpoint, headers=headers, timeout=12)
            if resp.status_code in (200, 206):
                batch = resp.json()
                all_rows.extend(batch)
                if len(batch) < batch_size:
                    break
                start += batch_size
            else:
                if all_rows:
                    break
                return [], f"Supabase ตอบกลับสถานะ {resp.status_code}"

        normalized = []
        for idx, r in enumerate(all_rows):
            lat = r.get("lat") or r.get("latitude")
            lon = r.get("lon") or r.get("lng") or r.get("longitude")
            if lat is None or lon is None:
                continue
            raw_type = str(r.get("charger_type") or r.get("type") or "DC Fast Charge")
            st_type = "DC Fast Charge" if "DC" in raw_type.upper() else "AC Normal Charge"
            power_val = float(r.get("power_kw") or r.get("max_power") or (120 if st_type == "DC Fast Charge" else 22))
            raw_amen = r.get("amenities")
            if isinstance(raw_amen, list):
                amen_list = raw_amen
            elif isinstance(raw_amen, str) and raw_amen.strip():
                amen_list = [x.strip() for x in raw_amen.split(",") if x.strip()]
            else:
                amen_list = []

            normalized.append({
                "id": str(r.get("id") or r.get("external_id") or f"sb_{idx}"),
                "name": str(r.get("name") or r.get("station_name") or "สถานีชาร์จ EV"),
                "provider": str(r.get("provider") or r.get("operator") or "Other / General"),
                "lat": float(lat),
                "lon": float(lon),
                "type": st_type,
                "power_kw": power_val,
                "connectors": str(r.get("connectors") or r.get("connector_type") or ("CCS2" if st_type == "DC Fast Charge" else "Type 2")),
                "amenities": amen_list,
                "province": str(r.get("province") or "-")
            })
        return normalized, f"เชื่อมต่อ Supabase สำเร็จ ({len(normalized):,} สถานีทั้งหมด)"
    except Exception as e:
        return [], f"เชื่อมต่อ Supabase ไม่สำเร็จ: {e}""""

if old_fetch_pattern.search(code):
    code = old_fetch_pattern.sub(new_fetch_func, code, count=1)

# 2. Unlock default sidebar filters
code = code.replace('default=["ห้องน้ำสะอาด (Restroom)"]', 'default=[]')
code = code.replace('min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 22, step=10)', 'min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 0, step=10)')

# 3. Clean up duplicate lines from previous patch
code = code.replace('if "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15\nif "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15', 'if "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15')

dup_slider_block = """    corridor_radius_km = st.slider(
        "📏 ปรับระยะการค้นหาสถานีชาร์จห่างจากแนวเส้นทางไม่เกิน (กม.)",
        min_value=1,
        max_value=50,
        value=min(st.session_state.search_radius_km, 50),
        step=1,
        key="route_radius_slider"
    )
    st.session_state.search_radius_km = corridor_radius_km"""

double_slider = dup_slider_block + "\n\n" + dup_slider_block
code = code.replace(double_slider, dup_slider_block)

# 4. Fix Google Maps navigation link
old_url = 'st_nav_url = f"https://google.com{origin_geo[\'lat\']},{origin_geo[\'lon\']}&destination={chosen_st[\'lat\']},{chosen_st[\'lon\']}&travelmode=driving"'
new_url = 'st_nav_url = f"https://www.google.com/maps/dir/?api=1&origin={origin_geo[\'lat\']},{origin_geo[\'lon\']}&destination={chosen_st[\'lat\']},{chosen_st[\'lon\']}&travelmode=driving"'
code = code.replace(old_url, new_url)

with open(target_file, "w", encoding="utf-8") as f:
    f.write(code)

print("อัปเดตไฟล์ app.py สำเร็จเรียบร้อยแล้ว!")
