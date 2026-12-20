import html
import math
import re
import urllib.parse
from datetime import datetime, timezone, timedelta
import pandas as pd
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

if "saved_gps" not in st.session_state:
    st.session_state.saved_gps = None

if "active_route_text" not in st.session_state:
    st.session_state.active_route_text = ""

if "active_mode" not in st.session_state:
    st.session_state.active_mode = "route"

if "reverse_route" not in st.session_state:
    st.session_state.reverse_route = False

if "last_gps_raw" not in st.session_state:
    st.session_state.last_gps_raw = None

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

h_col1, h_col2, h_col3 = st.columns([1, 1, 1.5])
with h_col1:
    st.markdown('<h3 class="ev-inline-header" style="margin:0; padding:0; font-size: 1.25rem; white-space:nowrap;">⚡ EV Thailand Route & Charger</h3>', unsafe_allow_html=True)
with h_col2:
    loc = streamlit_geolocation() if HAS_GEO else None

if loc and loc.get("latitude") is not None and loc.get("longitude") is not None:
    new_gps = (round(float(loc["latitude"]), 6), round(float(loc["longitude"]), 6))
    st.session_state.saved_gps = new_gps
    if st.session_state.last_gps_raw != new_gps:
        st.session_state.last_gps_raw = new_gps
        st.session_state.active_mode = "route" if st.session_state.active_route_text else "gps"

user_gps = st.session_state.saved_gps

with h_col3:
    if user_gps:
        st.caption(f"🟢 พิกัด GPS ล่าสุด: {user_gps[0]:.5f}, {user_gps[1]:.5f}")
    else:
        st.caption("⚪ ยังไม่ได้กดรับพิกัด GPS")

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def resolve_gmaps_short_url(url):
    session = requests.Session()
    headers = {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.google.com/",
    }
    clean_url = url.split("?")[0] if "maps.app.goo.gl" in url else url
    candidates = [url] if clean_url == url else [url, clean_url]

    for target in candidates:
        try:
            resp = session.get(target, headers=headers, allow_redirects=True, timeout=12)
            final_url = resp.url
            text = resp.text or ""
            if "google." in final_url and ("/dir/" in final_url or "/place/" in final_url or "!1d" in final_url or "!3d" in final_url or "@" in final_url):
                return final_url, text

            for pat in [
                r'https://www\.google\.[^/]+/maps/[^"\'<>\s]+',
                r'https://maps\.google\.[^/]+/[^"\'<>\s]+',
                r'window\.location(?:\.href)?\s*=\s*["\'](https?://[^"\']+)["\']',
                r'content="\d+;\s*url=([^"]+)"',
                r'<meta[^>]+property="og:url"[^>]+content="([^"]+)"',
            ]:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    found = html.unescape(m.group(1) if m.lastindex else m.group(0))
                    if "google." in found and "goo.gl" not in found:
                        return found, text
            if text:
                return final_url, text
        except Exception:
            pass
    return url, ""

def extract_from_gmaps_link(url):
    url = url.strip()
    html_body = ""
    if "goo.gl" in url or "g.co" in url:
        url, html_body = resolve_gmaps_short_url(url)

    items = []
    for source_str in [url, html_body]:
        if not source_str:
            continue
        for lng, lat in re.findall(r'!1d(-?\d+\.\d+)!2d(-?\d+\.\d+)', source_str):
            pt = f"{lat}, {lng}"
            if pt not in items:
                items.append(pt)
        if items:
            break

    if not items:
        for source_str in [url, html_body]:
            if not source_str:
                continue
            for lat, lng in re.findall(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', source_str):
                pt = f"{lat}, {lng}"
                if pt not in items:
                    items.append(pt)
            if items:
                break

    if "/dir/" in url:
        dir_part = url.split("/dir/")[1].split("/@")[0].split("/data=")[0].split("?")[0]
        dir_items = []
        for part in dir_part.split("/"):
            decoded = urllib.parse.unquote(part).replace("+", " ").strip()
            if len(decoded) > 1 and not decoded.startswith("@"):
                dir_items.append(decoded)
        if len(dir_items) >= 2 and len(items) < 2:
            items = dir_items

    if len(items) < 2:
        place_names = []
        if "/place/" in url:
            p_part = url.split("/place/")[1].split("/")[0].split("?")[0]
            decoded_p = urllib.parse.unquote(p_part).replace("+", " ").strip()
            if len(decoded_p) > 1:
                place_names.append(decoded_p)

        parsed_q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        for q_key in ["q", "query", "destination", "daddr"]:
            if q_key in parsed_q and parsed_q[q_key][0].strip():
                place_names.append(parsed_q[q_key][0].strip())

        for lat, lng in re.findall(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url):
            pt = f"{lat}, {lng}"
            if pt not in items:
                items.append(pt)

        if not items and html_body:
            for lat, lng in re.findall(r'll=(-?\d+\.\d+),(-?\d+\.\d+)', html_body):
                pt = f"{lat}, {lng}"
                if pt not in items:
                    items.append(pt)
                    break

        if not items and html_body:
            og_title = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html_body, re.IGNORECASE)
            if og_title:
                title_txt = html.unescape(og_title.group(1)).replace(" - Google Maps", "").replace(" · Google Maps", "").strip()
                if title_txt and title_txt.lower() != "google maps":
                    place_names.append(title_txt)

        if not items and place_names:
            items.extend(place_names)

    return items

def parse_user_input(raw_text):
    raw_text = raw_text.strip()
    url_match = re.search(r'https?://[^\s]+', raw_text)
    if url_match and ("google." in url_match.group(0) or "goo.gl" in url_match.group(0) or "g.co" in url_match.group(0)):
        extracted = extract_from_gmaps_link(url_match.group(0))
        other_lines = [
            re.sub(r'[\ue000-\uf8ff]', '', line).strip()
            for line in raw_text.splitlines()
            if url_match.group(0) not in line and len(re.sub(r'[\ue000-\uf8ff]', '', line).strip()) > 1
        ]
        if other_lines and len(extracted) == 1:
            return [other_lines[0], extracted[0]]
        return extracted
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
        return "⚡ DC Fast Charge: CCS2 / AC Type 2 (40-180 kW)"
    if any(k in t for k in ["volta", "pea", "บางจาก"]):
        return "⚡ DC Fast Charge: CCS2 / CHAdeMO / Type 2 (50 kW)"
    if any(k in t for k in ["igreen", "บ้านชาร์จ"]):
        return "⚡ DC Fast Charge: CCS2 (60-120 kW)"
    if any(k in t for k in ["ea anywhere", "supercharger", "tesla", "byd", "rever", "mg", "gwm", "neta"]):
        return "⚡ DC Fast Charge: CCS2 / AC Type 2"
    if any(k in t for k in ["mea", "evolt", "sharge", "on-ion", "โรงแรม", "resort", "hotel", "คอนโด"]):
        return "🔌 AC Normal Charge: Type 2 (7.4 - 22 kW)"
    return "🔌 CCS2 Fast Charge / Type 2 (ตรวจสอบกำลังไฟหน้าตู้)"

def get_provider_app_info(station_name):
    t = station_name.lower()
    if any(k in t for k in ["volta", "pea", "บางจาก"]):
        return "PEA VOLTA", "เติมเงินเข้า Wallet ผ่าน QR PromptPay / Mobile Banking"
    if any(k in t for k in ["pluz", "ptt", "ปตท"]):
        return "EV Station PluZ", "ตัดบัตรเครดิต/เดบิต, QR PromptPay หรือ Blue+ Wallet (จองคิวได้)"
    if any(k in t for k in ["elex", "egat"]):
        return "EleXA / Max Me", "ตัดบัตรเครดิต/เดบิต, QR PromptPay หรือ Max Me Wallet"
    if any(k in t for k in ["igreen", "บ้านชาร์จ"]):
        return "iGreen+", "เติมเงินเข้าแอปผ่าน QR PromptPay (Walk-in ได้เลย)"
    if any(k in t for k in ["ea anywhere", "ea "]):
        return "EA Anywhere (โลโก้สีเทา) / SHARGE / MEA EV", "เติมเงินเข้าแอปขั้นต่ำ 100 บ. ขึ้นไปเพื่อเริ่มชาร์จ"
    return "ตรวจสอบป้าย QR Code หน้าตู้ชาร์จ", "สแกน QR หน้าตู้เพื่อเปิดแอปหรือชำระเงิน"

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
                        app_name, _ = get_provider_app_info(title)
                        results.append({
                            "title": title,
                            "lat": clat,
                            "lng": clng,
                            "connector": infer_connector_info(title, matched),
                            "app_name": app_name,
                            "address": item.get("address", "")
                        })
            except Exception:
                pass
    return results

with st.form("longdo_ev_form"):
    pasted_route = st.text_input(
        "วางลิงก์แชร์เส้นทาง (maps.app.goo.gl) หรือพิมพ์ชื่อสถานที่/พิกัดปลายทาง:",
        value=st.session_state.active_route_text,
        placeholder="วางลิงก์ Google Maps หรือพิมพ์ชื่อปลายทาง (เช่น หัวหิน, พัทยา, 12.568, 99.957)"
    )
    c1, c2, c3, c4 = st.columns(4)
    battery_kwh = c1.number_input("แบตเตอรี่ (kWh)", value=59.93, step=1.0)
    start_soc = c2.number_input("แบตเริ่มต้น (%)", min_value=10, max_value=100, value=80, step=5)
    wh_per_km = c3.number_input("กินไฟ (Wh/กม.)", value=165, step=5)
    search_radius = c4.selectbox("รัศมีค้นหาจุดชาร์จ (กม.)", [3, 5, 10, 15], index=1)
    submitted_route = st.form_submit_button("🔍 คำนวณตามลิงก์เส้นทาง / ปลายทาง", use_container_width=True)

if submitted_route:
    st.session_state.active_route_text = pasted_route.strip()
    if st.session_state.active_route_text:
        st.session_state.active_mode = "route"
    elif user_gps:
        st.session_state.active_mode = "gps"

has_route_input = bool(st.session_state.active_route_text)

ctrl_cols = st.columns(4)
with ctrl_cols[0]:
    if st.button("📍 ใช้โหมด GPS รอบตัว", type="primary" if st.session_state.active_mode == "gps" else "secondary", use_container_width=True, disabled=(user_gps is None)):
        st.session_state.active_mode = "gps"
        st.rerun()
with ctrl_cols[1]:
    if st.button("🛣️ ใช้โหมดเส้นทางที่วาง", type="primary" if st.session_state.active_mode == "route" and has_route_input else "secondary", use_container_width=True, disabled=(not has_route_input)):
        st.session_state.active_mode = "route"
        st.rerun()
with ctrl_cols[2]:
    if st.button("🔄 สลับเส้นทางไป-กลับ", use_container_width=True, disabled=(not has_route_input)):
        st.session_state.reverse_route = not st.session_state.reverse_route
        st.session_state.active_mode = "route"
        st.rerun()
with ctrl_cols[3]:
    if st.button("🗑️ ล้างเส้นทาง / รีเซ็ต", use_container_width=True):
        st.session_state.active_route_text = ""
        st.session_state.reverse_route = False
        if user_gps:
            st.session_state.active_mode = "gps"
        st.rerun()

if not has_route_input and not user_gps:
    st.info("👆 **กดปุ่มไอคอนเป้าเล็ง (GPS)** ข้างหัวข้อด้านบนเพื่อค้นหาสถานีชาร์จรอบตัวทันที หรือ **วางลิงก์เส้นทางจาก Google Maps** แล้วกดปุ่มคำนวณ")
    st.stop()

is_gps_only_mode = (st.session_state.active_mode == "gps" and bool(user_gps)) or (not has_route_input and bool(user_gps))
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

    st.success(f"📍 **โหมดค้นหารอบ GPS ปัจจุบัน ({user_gps[0]:.5f}, {user_gps[1]:.5f}):** พบสถานีชาร์จ **{len(chargers)} แห่ง** ในรัศมี {search_radius} กม.")
    m = folium.Map(location=user_gps, zoom_start=13)
    folium.Marker(location=user_gps, tooltip="📍 ตำแหน่งปัจจุบันของคุณ", icon=folium.Icon(color="green", icon="user")).add_to(m)
    folium.Circle(location=user_gps, radius=search_radius * 1000, color="#10b981", weight=1, fill=True, fill_opacity=0.08).add_to(m)

else:
    stops_list = parse_user_input(st.session_state.active_route_text)

    if len(stops_list) == 1:
        if user_gps:
            stops_list = [f"{user_gps[0]}, {user_gps[1]}", stops_list[0]]
            st.caption("🧭 ตรวจพบจุดหมายปลายทางเดียว ระบบใช้ **ตำแหน่ง GPS ปัจจุบันของคุณ** เป็นจุดเริ่มต้นให้อัตโนมัติ")
        else:
            st.warning("⚠️ ลิงก์นี้มีเพียงจุดหมายปลายทางเดียว กรุณากดปุ่ม **เป้าเล็ง GPS** ด้านบนเพื่อใช้ตำแหน่งปัจจุบันของคุณเป็นจุดเริ่มต้น หรือระบุจุดเริ่มต้นด้านล่าง:")
            with st.form("fallback_origin_form"):
                manual_origin = st.text_input("พิมพ์ชื่อจุดเริ่มต้น (เช่น สุขุมวิท 85, บางจาก):", placeholder="ระบุจุดเริ่มต้นการเดินทาง...")
                if st.form_submit_button("🚗 คำนวณเส้นทางจากจุดเริ่มต้นนี้", use_container_width=True) and manual_origin.strip():
                    st.session_state.active_route_text = f"{manual_origin.strip()}\n{stops_list[0]}"
                    st.rerun()
            st.stop()
    elif len(stops_list) < 1:
        st.warning(
            "⚠️ **ลิงก์สั้นรูปแบบ `?g_st=im` จาก iPhone ถูก Google บล็อกการดึงพิกัดอัตโนมัติบนเซิร์ฟเวอร์**\n\n"
            f"{'🟢 **ระบบมีพิกัด GPS ปัจจุบันของคุณพร้อมเป็นจุดเริ่มต้นแล้ว** — เพียงพิมพ์ชื่อสถานที่หรือพิกัดปลายทางด้านล่างแล้วกดคำนวณได้เลยครับ:' if user_gps else 'กรุณากดปุ่ม **เป้าเล็ง GPS** ด้านบน (หรือพิมพ์จุดเริ่มต้นเอง) คู่กับชื่อ/พิกัดปลายทางด้านล่าง:'}"
        )
        with st.form("manual_dest_form"):
            if user_gps:
                m_orig = ""
                m_dest = st.text_input(
                    f"พิมพ์ชื่อสถานที่ หรือ พิกัดปลายทาง (เริ่มจาก GPS ปัจจุบัน {user_gps[0]:.5f}, {user_gps[1]:.5f} อัตโนมัติ):",
                    placeholder="เช่น บ้านชาร์จหัวหิน 52, โกลเด้นบีช ประจวบฯ หรือ 12.5701, 99.9582"
                )
            else:
                col_d1, col_d2 = st.columns(2)
                m_orig = col_d1.text_input(
                    "จุดเริ่มต้น:",
                    placeholder="เช่น สุขุมวิท 85, บางจาก"
                )
                m_dest = col_d2.text_input(
                    "ชื่อสถานที่ หรือ พิกัดปลายทาง:",
                    placeholder="เช่น บ้านชาร์จหัวหิน 52 หรือ 12.5701, 99.9582"
                )
            if st.form_submit_button("🚀 คำนวณเส้นทางทันที", use_container_width=True) and m_dest.strip():
                if user_gps:
                    st.session_state.active_route_text = f"{user_gps[0]}, {user_gps[1]}\n{m_dest.strip()}"
                elif m_orig.strip():
                    st.session_state.active_route_text = f"{m_orig.strip()}\n{m_dest.strip()}"
                else:
                    st.session_state.active_route_text = m_dest.strip()
                st.rerun()
        st.stop()

    if st.session_state.reverse_route:
        stops_list = list(reversed(stops_list))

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

    dir_badge = "🔙 **โหมดเส้นทางขากลับ:**" if st.session_state.reverse_route else "🔜 **โหมดเส้นทางขาไป:**"
    st.info(f"{dir_badge} {resolved[0][3]} ➡️ {resolved[-1][3]}")

    used_kwh = (dist_km * wh_per_km) / 1000.0
    remain_pct = max(0.0, start_soc - (used_kwh / battery_kwh) * 100.0)
    hrs, mins = int(dur_sec // 3600), int((dur_sec % 3600) // 60)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("ระยะทางรวม", f"{dist_km:.1f} กม.")
    m2.metric("เวลาเดินทาง", f"{hrs} ชม. {mins} นาที" if hrs > 0 else f"{mins} นาที")
    m3.metric("แบตคงเหลือ", f"{remain_pct:.0f}%", f"-{used_kwh:.1f} kWh")
    m4.metric("จุดชาร์จที่พบ", f"{len(chargers)} แห่ง")

    m = folium.Map(location=path[len(path)//2], zoom_start=10)
    folium.PolyLine(path, color="#7c3aed" if st.session_state.reverse_route else "#2563eb", weight=5, opacity=0.85).add_to(m)

    if user_gps:
        folium.Marker(location=user_gps, tooltip="📍 ตำแหน่งปัจจุบันของคุณ", icon=folium.Icon(color="green", icon="user")).add_to(m)

    for idx, name, pt, matched in resolved:
        color = "blue" if idx == 1 else ("red" if idx == len(resolved) else "cadetblue")
        folium.Marker(location=pt, popup=f"จุดที่ {idx}: {matched}", tooltip=f"จุดที่ {idx}: {matched}", icon=folium.Icon(color=color)).add_to(m)

rows = []
nav_prefix = "https://" + "www.google" + ".com/maps/dir/?api=1&destination="

for c in chargers:
    lat, lng, title, conn_info, app_name = c["lat"], c["lng"], c["title"], c["connector"], c["app_name"]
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
        popup=f"{title}{dist_txt} | แอป: {app_name} | {conn_info}",
        tooltip=f"{title}{dist_txt} (📱 {app_name})"
    ).add_to(m)

    row_item = {"สถานีชาร์จ": title}
    if "dist_from_gps" in c:
        row_item["ระยะห่าง (กม.)"] = f"{c['dist_from_gps']:.1f}"
    row_item["แอปสั่งชาร์จ / จ่ายเงิน"] = app_name
    row_item["ประเภทหัวชาร์จ / กำลังไฟ"] = conn_info
    row_item["ที่อยู่"] = c["address"]
    row_item["นำทาง"] = nav_url
    rows.append(row_item)

st_folium(m, use_container_width=True, height=480)

if rows:
    st.subheader("⚡ รายชื่อสถานีชาร์จ ประเภทหัวชาร์จ และแอปที่ใช้จ่ายเงิน" + (" (เรียงจากใกล้คุณที่สุด)" if user_gps else ""))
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

default_kw = 85.0
station_conn_display = "🔌 กำหนดค่าหัวชาร์จและกำลังไฟด้วยตนเอง"
t_low = selected_station.lower()
provider_app_name, provider_pay_method = get_provider_app_info(selected_station)

if st_data:
    station_conn_display = st_data["connector"]
    kw_match = re.search(r'(\d+(?:\.\d+)?)\s*kW', station_conn_display, re.IGNORECASE)
    if kw_match:
        default_kw = float(kw_match.group(1))
    elif "AC" in station_conn_display:
        default_kw = 7.4

if any(k in t_low for k in ["volta", "pea", "บางจาก"]):
    provider_rule = f"เรตปี 2569 ค่าย PEA VOLTA (50-180 kW) แยกตาม TOU ({'Off-Peak 5.90' if is_off_peak else 'On-Peak 6.90'} บาท/หน่วย)"
    default_rate = 5.90 if is_off_peak else 6.90
elif any(k in t_low for k in ["pluz", "ptt", "ปตท"]):
    provider_rule = f"เรตปี 2569 ค่าย PTT EV Station PluZ (40-180 kW) แยกตาม TOU ({'Off-Peak 6.10' if is_off_peak else 'On-Peak 7.40'} บาท/หน่วย)"
    default_rate = 6.10 if is_off_peak else 7.40
elif any(k in t_low for k in ["elex", "egat"]):
    provider_rule = "เรตปี 2569 ค่าย EleX by EGAT (คิดเรตคงที่มาตรฐานทุกช่วงเวลา 7.50 บาท/หน่วย)"
    default_rate = 7.50
elif any(k in t_low for k in ["igreen", "บ้านชาร์จ"]):
    provider_rule = f"เรตปี 2569 เครือข่าย iGreen+ (DC Fast Charge) แยกตาม TOU ({'Off-Peak 5.90' if is_off_peak else 'On-Peak 7.50'} บาท/หน่วย)"
    default_rate = 5.90 if is_off_peak else 7.50
elif any(k in t_low for k in ["ea anywhere", "ea "]):
    provider_rule = "เรตปี 2569 ค่าย EA Anywhere (DC Fast Charge เริ่มต้น 7.50 บาท/หน่วย)"
    default_rate = 7.50
else:
    provider_rule = f"สูตรมาตรฐาน TOU ทั่วไป ({'Off-Peak 5.90' if is_off_peak else 'On-Peak 7.50'} บาท/หน่วย)"
    default_rate = 5.90 if is_off_peak else 7.50

st.info(
    f"**ข้อมูลหัวชาร์จ:** {station_conn_display}\n\n"
    f"📱 **โปรแกรม/แอปที่ใช้สั่งชาร์จและจ่ายเงิน:** **{provider_app_name}** ({provider_pay_method})\n\n"
    f"🤖 **ระบบเลือกสูตรคำนวณอัตโนมัติ (อัปเดตเรตปี 2569):**\n"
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
r3.metric("ประมาณการค่าไฟสุทธิ", f"{est_cost:,.0f} บาท", f"เรต {rate_thb:.2f} บ./kWh")

if selected_nav_url:
    st.link_button(f"🚗 กดนำทางไปยัง {selected_station} ใน Google Maps", selected_nav_url, use_container_width=True)

st.divider()
st.subheader("🖥️ หน้าจอจำลองตู้ชาร์จ EV & สรุปค่าใช้จ่าย")

st.markdown(f"""
<div style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #f8fafc; padding: 20px; border-radius: 16px; border: 2px solid #38bdf8; box-shadow: 0 4px 15px rgba(0,0,0,0.2);">
    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; border-bottom: 1px solid #334155; padding-bottom: 10px; margin-bottom: 15px;">
        <div>
            <div style="font-weight: bold; color: #38bdf8; font-size: 1.1rem;">⚡ {selected_station}</div>
            <div style="color: #94a3b8; font-size: 0.85rem;">📱 แอปที่ใช้จ่ายเงิน: <b style="color: #e2e8f0;">{provider_app_name}</b></div>
        </div>
        <span style="background: #0284c7; padding: 4px 12px; border-radius: 20px; font-size: 0.85rem;">{period_label}</span>
    </div>
    <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; text-align: center;">
        <div style="background: #1e293b; padding: 12px; border-radius: 10px; border: 1px solid #334155;">
            <div style="color: #94a3b8; font-size: 0.85rem;">แบตเตอรี่ (SOC)</div>
            <div style="font-size: 1.4rem; font-weight: bold; color: #4ade80;">{current_soc_input}% → {target_soc}%</div>
            <div style="color: #cbd5e1; font-size: 0.8rem;">+{need_pct:.0f}% ({net_kwh:.1f} kWh)</div>
        </div>
        <div style="background: #1e293b; padding: 12px; border-radius: 10px; border: 1px solid #334155;">
            <div style="color: #94a3b8; font-size: 0.85rem;">หน่วยตัดมิเตอร์ / กำลังไฟ</div>
            <div style="font-size: 1.4rem; font-weight: bold; color: #38bdf8;">{billed_kwh:.1f} kWh</div>
            <div style="color: #cbd5e1; font-size: 0.8rem;">เฉลี่ย ~{actual_kw:.0f} kW (~{charge_mins} นาที)</div>
        </div>
        <div style="background: #1e293b; padding: 12px; border-radius: 10px; border: 1px solid #334155;">
            <div style="color: #94a3b8; font-size: 0.85rem;">ยอดชำระสุทธิ</div>
            <div style="font-size: 1.5rem; font-weight: bold; color: #facc15;">฿ {est_cost:,.2f}</div>
            <div style="color: #cbd5e1; font-size: 0.8rem;">เรต {rate_thb:.2f} บ./หน่วย</div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

st.write("")

with st.expander("📊 เปรียบเทียบค่าไฟ & แอปที่ใช้จ่ายเงินของทั้ง 5 ค่าย (เทียบที่ " + f"{billed_kwh:.1f} kWh)"):
    tariffs = [
        {"ค่ายผู้ให้บริการ": "PEA VOLTA (50-180 kW)", "แอปพลิเคชัน": "PEA VOLTA", "เรต On-Peak": 6.90, "เรต Off-Peak": 5.90},
        {"ค่ายผู้ให้บริการ": "PTT EV Station PluZ (40-180 kW)", "แอปพลิเคชัน": "EV Station PluZ", "เรต On-Peak": 7.40, "เรต Off-Peak": 6.10},
        {"ค่ายผู้ให้บริการ": "EleX by EGAT", "แอปพลิเคชัน": "EleXA / Max Me", "เรต On-Peak": 7.50, "เรต Off-Peak": 7.50},
        {"ค่ายผู้ให้บริการ": "iGreen+ (DC Fast)", "แอปพลิเคชัน": "iGreen+", "เรต On-Peak": 7.50, "เรต Off-Peak": 5.90},
        {"ค่ายผู้ให้บริการ": "EA Anywhere (DC)", "แอปพลิเคชัน": "EA Anywhere / SHARGE", "เรต On-Peak": 7.50, "เรต Off-Peak": 7.50},
    ]
    comp_rows = []
    for t in tariffs:
        active_r = t["เรต Off-Peak"] if is_off_peak else t["เรต On-Peak"]
        comp_rows.append({
            "ค่ายผู้ให้บริการ": t["ค่ายผู้ให้บริการ"],
            "แอปสั่งชาร์จ / จ่ายเงิน": t["แอปพลิเคชัน"],
            "เรตช่วงเวลาที่ถึง (บ./หน่วย)": f"{active_r:.2f}",
            "ยอดชำระรวม (บาท)": f"{billed_kwh * active_r:,.2f}",
            "ส่วนต่างจากตู้ที่เลือก (บาท)": f"{(billed_kwh * active_r) - est_cost:+,.2f}"
        })
    st.dataframe(comp_rows, use_container_width=True, hide_index=True)

if "charge_logs" not in st.session_state:
    st.session_state.charge_logs = []

col_slip, col_log = st.columns([1, 1.3])

with col_slip:
    st.markdown(f"""
    <div style="background: #ffffff; color: #1e293b; padding: 16px; border-radius: 8px; border: 1px dashed #94a3b8; font-family: monospace;">
        <div style="text-align: center; font-weight: bold; font-size: 1rem;">🧾 ใบเสร็จจำลองหน้าตู้ชาร์จ EV</div>
        <div style="text-align: center; font-size: 0.8rem; color: #64748b;">{arrival_dt.strftime('%d/%m/%Y %H:%M')} น.</div>
        <hr style="border-top: 1px dashed #cbd5e1;">
        <div><b>สถานี:</b> {selected_station}</div>
        <div><b>แอปชำระเงิน:</b> {provider_app_name}</div>
        <div><b>ช่วงเวลา:</b> {'Off-Peak' if is_off_peak else 'On-Peak'}</div>
        <div><b>แบตเตอรี่:</b> {current_soc_input}% → {target_soc}% (+{need_pct:.0f}%)</div>
        <div><b>พลังงานเข้าแบต:</b> {net_kwh:.2f} kWh</div>
        <div><b>หน่วยตัดมิเตอร์:</b> {billed_kwh:.2f} kWh {'(รวม Loss 5%)' if include_loss else ''}</div>
        <div><b>อัตราค่าบริการ:</b> {rate_thb:.2f} บาท/kWh</div>
        <hr style="border-top: 1px dashed #cbd5e1;">
        <div style="display: flex; justify-content: space-between; font-size: 1.1rem; font-weight: bold;">
            <span>ยอดรวมสุทธิ:</span>
            <span>{est_cost:,.2f} บาท</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if st.button("💾 บันทึกรายการชาร์จนี้ลงประวัติ", use_container_width=True):
        st.session_state.charge_logs.append({
            "วัน-เวลา": arrival_dt.strftime("%d/%m/%Y %H:%M"),
            "สถานีชาร์จ": selected_station,
            "แอปที่ใช้จ่าย": provider_app_name,
            "ช่วงเวลา": "Off-Peak" if is_off_peak else "On-Peak",
            "แบต (%)": f"{current_soc_input}%→{target_soc}%",
            "หน่วย (kWh)": round(billed_kwh, 2),
            "เรต (บ.)": rate_thb,
            "ยอดเงิน (บาท)": round(est_cost, 2)
        })
        st.toast("✅ บันทึกรายการชาร์จเรียบร้อย!")

with col_log:
    st.markdown("**📒 ประวัติบันทึกค่าใช้จ่ายการชาร์จในทริปนี้**")
    if st.session_state.charge_logs:
        df_logs = pd.DataFrame(st.session_state.charge_logs)
        st.dataframe(df_logs, use_container_width=True, hide_index=True)
        total_spent = df_logs["ยอดเงิน (บาท)"].sum()
        total_kwh_logged = df_logs["หน่วย (kWh)"].sum()
        st.info(f"💰 **รวมค่าชาร์จทั้งหมด:** **{total_spent:,.2f} บาท** ({total_kwh_logged:.1f} kWh จาก {len(df_logs)} ครั้ง)")

        csv_data = df_logs.to_csv(index=False).encode("utf-8-sig")
        c_dl, c_clr = st.columns(2)
        c_dl.download_button("📥 ดาวน์โหลดประวัติ (.CSV)", data=csv_data, file_name="ev_charging_expenses.csv", mime="text/csv", use_container_width=True)
        if c_clr.button("🗑️ ล้างประวัติทั้งหมด", use_container_width=True):
            st.session_state.charge_logs = []
            st.rerun()
    else:
        st.caption("ยังไม่มีรายการที่บันทึก กดปุ่ม **'💾 บันทึกรายการชาร์จนี้ลงประวัติ'** ทางซ้ายเพื่อเริ่มจดบันทึกค่าไฟ")
