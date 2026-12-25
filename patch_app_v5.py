import os
import re

target_file = "app.py"
if not os.path.exists(target_file):
    raise FileNotFoundError(f"ไม่พบไฟล์ {target_file} ในโฟลเดอร์ปัจจุบัน")

with open(target_file, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Replace fetch_supabase_stations (remove order=id.asc, support >1000 rows, add Longdo Live Search)
old_fetch_pattern = re.compile(
    r'@st\.cache_data\(ttl=600, show_spinner=False\)\s*def fetch_supabase_stations\(sb_url, sb_key\):.*?return \[\], f"เชื่อมต่อ Supabase ไม่สำเร็จ: \{e\}"',
    re.DOTALL
)

new_fetch_and_longdo = """@st.cache_data(ttl=600, show_spinner=False)
def fetch_supabase_stations(sb_url, sb_key):
    if not sb_url or not sb_key:
        return [], "ยังไม่ได้ระบุ URL หรือ Key ของ Supabase"
    try:
        endpoint = f"{sb_url.rstrip('/')}/rest/v1/ev_stations?select=*"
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
                return [], f"Supabase ตอบกลับสถานะ {resp.status_code}: {resp.text[:100]}"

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
                "id": str(r.get("external_id") or r.get("id") or f"sb_{idx}"),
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
        return [], f"เชื่อมต่อ Supabase ไม่สำเร็จ: {e}"

def detect_provider_from_name(name_str):
    n = name_str.upper()
    if "PTT" in n or "PLUZ" in n:
        return "PTT EV Station PluZ"
    if "PEA" in n or "VOLTA" in n:
        return "PEA VOLTA"
    if "ELEX" in n or "EGAT" in n:
        return "EleX by EGAT"
    if "EA ANYWHERE" in n or "EA " in n:
        return "EA Anywhere"
    if "IGREEN" in n:
        return "iGreen+"
    if "EVOLT" in n:
        return "Evolt"
    if "REVER" in n:
        return "ReverSharger"
    if "TESLA" in n or "SUPERCHARGER" in n:
        return "Tesla Supercharger"
    return "Other / General"

@st.cache_data(ttl=900, show_spinner=False)
def search_longdo_live(lat, lon, radius_km, api_key):
    if not api_key:
        return []
    keywords = ["สถานีชาร์จ", "EV Station", "PEA VOLTA", "PluZ", "EleX"]
    found_map = {}
    span_deg = max(0.05, min(0.8, (radius_km / 111.0) * 1.3))
    url = "https://search.longdo.com/mapsearch/json/search"

    for kw in keywords:
        try:
            params = {
                "keyword": kw,
                "lat": lat,
                "lon": lon,
                "span": f"{span_deg:.4f},{span_deg:.4f}",
                "limit": 50,
                "key": api_key.strip()
            }
            resp = requests.get(url, params=params, timeout=6)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                for item in items:
                    st_id = str(item.get("id") or "")
                    st_name = str(item.get("name") or "").strip()
                    st_lat = item.get("lat")
                    st_lon = item.get("lon")
                    if not st_name or st_lat is None or st_lon is None:
                        continue
                    key_id = st_id if st_id else f"{st_lat:.5f}_{st_lon:.5f}"
                    if key_id not in found_map:
                        is_ac = "AC" in st_name.upper() or "TYPE 2" in st_name.upper()
                        st_type = "AC Normal Charge" if is_ac else "DC Fast Charge"
                        found_map[key_id] = {
                            "id": f"ld_{key_id}",
                            "name": f"{st_name} [Longdo Live]",
                            "provider": detect_provider_from_name(st_name),
                            "lat": float(st_lat),
                            "lon": float(st_lon),
                            "type": st_type,
                            "power_kw": 22.0 if is_ac else 120.0,
                            "connectors": "Type 2" if is_ac else "CCS2",
                            "amenities": [],
                            "province": "-"
                        }
        except Exception:
            continue
    return list(found_map.values())
"""

if old_fetch_pattern.search(code):
    code = old_fetch_pattern.sub(new_fetch_and_longdo.strip(), code, count=1)

# 2. Add LONGDO_API_KEY input in Sidebar right after Supabase section
sb_anchor = '    else:\n        st.caption(f"กำลังใช้ฐานข้อมูลในตัว ({len(DEFAULT_STATIONS)} สถานีหลัก)")'
longdo_sb_block = """    else:
        st.caption(f"กำลังใช้ฐานข้อมูลในตัว ({len(DEFAULT_STATIONS)} สถานีหลัก)")

    default_ld_key = st.secrets.get("LONGDO_API_KEY", "") if hasattr(st, "secrets") else ""
    use_longdo_live = st.checkbox("ค้นหาสดจาก Longdo Map API (Live)", value=bool(default_ld_key))
    ld_key_input = st.text_input("LONGDO_API_KEY", value=default_ld_key, type="password")"""

if sb_anchor in code and "use_longdo_live" not in code:
    code = code.replace(sb_anchor, longdo_sb_block, 1)

# 3. Unlock default sidebar filters
code = code.replace('default=["ห้องน้ำสะอาด (Restroom)"]', "default=[]")
code = code.replace('min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 22, step=10)', 'min_power_kw = st.slider("กำลังไฟขั้นต่ำ (kW)", 0, 150, 0, step=10)')

# 4. Merge Longdo Live Search results before filtering stations
filter_anchor = "# ==========================================\n# 7. FILTER STATIONS BY MODE, CONNECTORS & AMENITIES\n# =========================================="
merge_block = """# ==========================================
# 6.5 MERGE LONGDO LIVE SEARCH RESULTS
# ==========================================
if use_longdo_live and ld_key_input:
    live_pts = [origin_geo]
    if dest_geo and search_mode != "ค้นหาสถานีรอบพิกัด GPS / จุดเดียว":
        live_pts.append(dest_geo)
        if len(route_geom) > 10:
            mid_pt = route_geom[len(route_geom) // 2]
            live_pts.append({"lat": mid_pt[0], "lon": mid_pt[1]})

    longdo_fetched = []
    for pt in live_pts:
        longdo_fetched.extend(search_longdo_live(pt["lat"], pt["lon"], corridor_radius_km, ld_key_input))

    merged_list = list(active_stations)
    for ld_st in longdo_fetched:
        is_dup = any(
            haversine_km(ld_st["lat"], ld_st["lon"], ex["lat"], ex["lon"]) < 0.12
            for ex in merged_list
        )
        if not is_dup:
            merged_list.append(ld_st)
    active_stations = merged_list

# ==========================================
# 7. FILTER STATIONS BY MODE, CONNECTORS & AMENITIES
# =========================================="""

if filter_anchor in code and "MERGE LONGDO LIVE SEARCH RESULTS" not in code:
    code = code.replace(filter_anchor, merge_block, 1)

# 5. Clean up duplicate lines & fix Google Maps URL
dup_state = 'if "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15\nif "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15'
single_state = 'if "search_radius_km" not in st.session_state:\n    st.session_state.search_radius_km = 15'
code = code.replace(dup_state, single_state)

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

code = code.replace("https://google.com{origin_geo['lat']}", "https://www.google.com/maps/dir/?api=1&origin={origin_geo['lat']}")

with open(target_file, "w", encoding="utf-8") as f:
    f.write(code)

print("อัปเดตไฟล์ app.py (ระบบ Hybrid Supabase + Longdo Live Search) สำเร็จเรียบร้อยแล้ว!")
