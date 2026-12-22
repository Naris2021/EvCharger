import os
import math
from datetime import datetime, date
import requests
import pandas as pd
import streamlit as st
from supabase import create_client

st.set_page_config(page_title="EV Route & Charging Calculator (TH)", layout="wide")

SUPABASE_URL = os.environ.get("SUPABASE_URL") or st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY") or st.secrets.get("SUPABASE_KEY", "")
DEFAULT_LONGDO_KEY = os.environ.get("LONGDO_API_KEY") or st.secrets.get("LONGDO_API_KEY", "")

PROVIDERS = {
    "PEA VOLTA": {"on_peak": 7.90, "off_peak": 4.50, "app": "PEA VOLTA"},
    "PTT EV Station PluZ": {"on_peak": 7.50, "off_peak": 4.50, "app": "EV Station PluZ"},
    "EleX by EGAT": {"on_peak": 7.50, "off_peak": 5.50, "app": "EleX by EGAT"},
    "iGreen+": {"on_peak": 7.50, "off_peak": 5.20, "app": "iGreen+"},
    "EA Anywhere": {"on_peak": 7.70, "off_peak": 5.30, "app": "EA Anywhere"},
    "EVolt": {"on_peak": 7.50, "off_peak": 5.00, "app": "EVolt"},
    "SHARGE": {"on_peak": 7.50, "off_peak": 5.00, "app": "SHARGE"},
    "Tesla Supercharger": {"on_peak": 8.00, "off_peak": 5.00, "app": "Tesla"},
    "อื่นๆ": {"on_peak": 7.50, "off_peak": 5.00, "app": "แอปผู้ให้บริการ"},
}

TH_HOLIDAYS_2026 = {
    date(2026, 1, 1), date(2026, 3, 3), date(2026, 4, 6),
    date(2026, 4, 13), date(2026, 4, 14), date(2026, 4, 15),
    date(2026, 5, 1), date(2026, 5, 4), date(2026, 6, 1),
    date(2026, 6, 3), date(2026, 7, 28), date(2026, 7, 29),
    date(2026, 8, 12), date(2026, 10, 13), date(2026, 10, 23),
    date(2026, 12, 5), date(2026, 12, 10), date(2026, 12, 31),
}

FALLBACK_STATIONS = [
    {"name": "PTT EV Station PluZ บางนา กม.12", "provider": "PTT EV Station PluZ", "lat": 13.6512, "lon": 100.6805, "kw": 120},
    {"name": "PEA VOLTA หัวหิน", "provider": "PEA VOLTA", "lat": 12.5684, "lon": 99.9577, "kw": 120},
    {"name": "PTT EV Station PluZ ทับสะแก", "provider": "PTT EV Station PluZ", "lat": 11.4985, "lon": 99.6192, "kw": 120},
    {"name": "PEA VOLTA บางสะพาน", "provider": "PEA VOLTA", "lat": 11.2118, "lon": 99.4955, "kw": 120},
    {"name": "PTT EV Station PluZ ปะทิว ชุมพร", "provider": "PTT EV Station PluZ", "lat": 10.7105, "lon": 99.3182, "kw": 120},
    {"name": "EleX by EGAT วังน้อย", "provider": "EleX by EGAT", "lat": 14.2251, "lon": 100.7165, "kw": 125},
    {"name": "PEA VOLTA ปากช่อง", "provider": "PEA VOLTA", "lat": 14.6961, "lon": 101.4162, "kw": 120},
    {"name": "EA Anywhere สยามพารากอน", "provider": "EA Anywhere", "lat": 13.7466, "lon": 100.5347, "kw": 150},
]

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def is_on_peak(dt: datetime) -> bool:
    if dt.weekday() >= 5 or dt.date() in TH_HOLIDAYS_2026:
        return False
    return 9 <= dt.hour < 22

@st.cache_data(ttl=600)
def load_stations_from_supabase(url: str, key: str):
    if not url or not key:
        return pd.DataFrame(FALLBACK_STATIONS), "โหมดสำรอง (ยังไม่ได้ตั้งค่า Supabase)"
    try:
        client = create_client(url, key)
        res = client.table("ev_stations").select("*").limit(5000).execute()
        if res.data:
            df = pd.DataFrame(res.data)
            return df, f"Supabase ({len(df)} สถานี)"
        return pd.DataFrame(FALLBACK_STATIONS), "Supabase ว่าง (ใช้ข้อมูลสำรอง)"
    except Exception as e:
        return pd.DataFrame(FALLBACK_STATIONS), f"เชื่อมต่อ Supabase ไม่สำเร็จ: {e}"

def geocode_place(query: str, longdo_key: str):
    if longdo_key:
        try:
            r = requests.get(
                "https://search.longdo.com/mapsearch/json/search",
                params={"keyword": query, "limit": 1, "key": longdo_key},
                timeout=8,
            )
            items = r.json().get("data", [])
            if items:
                return float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("name", query)
        except Exception:
            pass
    try:
        r = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "json", "limit": 1},
            headers={"User-Agent": "EVPlannerTH/1.0"},
            timeout=8,
        )
        items = r.json()
        if items:
            return float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("display_name", query)
    except Exception:
        pass
    return None

def get_osrm_route(lat1, lon1, lat2, lon2):
    try:
        url = f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
        r = requests.get(url, timeout=8).json()
        if r.get("code") == "Ok" and r.get("routes"):
            route = r["routes"][0]
            return round(route["distance"] / 1000, 1), round(route["duration"] / 60)
    except Exception:
        pass
    dist = round(haversine_km(lat1, lon1, lat2, lon2) * 1.25, 1)
    return dist, round(dist * 1.1)

if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.header("ตั้งค่ารถ EV & ฐานข้อมูล")
    sb_url = st.text_input("SUPABASE_URL", value=SUPABASE_URL, type="password")
    sb_key = st.text_input("SUPABASE_KEY", value=SUPABASE_KEY, type="password")
    longdo_key = st.text_input("LONGDO_API_KEY", value=DEFAULT_LONGDO_KEY, type="password")

    df_stations, db_status = load_stations_from_supabase(sb_url, sb_key)
    st.info(f"สถานะฐานข้อมูล: {db_status}")
    if st.button("รีเฟรชข้อมูลจาก Supabase"):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    battery_kwh = st.number_input("ความจุแบตเตอรี่ (kWh)", value=59.93, min_value=10.0)
    consumption = st.number_input("อัตราสิ้นเปลือง (Wh/กม.)", value=155, min_value=80)
    loss_pct = st.slider("Charging Loss (%)", 0, 15, 5)

st.title("EV Route & Charging Calculator (Thailand)")

tab1, tab2, tab3 = st.tabs(["ค้นหาสถานี & คำนวณค่าไฟ", "วางแผนเส้นทาง", "ประวัติการชาร์จ"])

with tab1:
    c1, c2, c3 = st.columns(3)
    with c1:
        cur_lat = st.number_input("ละติจูดปัจจุบัน (Lat)", value=13.7055, format="%.5f")
    with c2:
        cur_lon = st.number_input("ลองจิจูดปัจจุบัน (Lon)", value=100.6019, format="%.5f")
    with c3:
        provider_filter = st.selectbox("กรองผู้ให้บริการ", ["ทั้งหมด"] + list(PROVIDERS.keys()))

    df_view = df_stations.copy()
    if provider_filter != "ทั้งหมด" and "provider" in df_view.columns:
        df_view = df_view[df_view["provider"] == provider_filter]

    df_view["ระยะทางตรง (กม.)"] = df_view.apply(
        lambda r: round(haversine_km(cur_lat, cur_lon, float(r["lat"]), float(r["lon"])), 1), axis=1
    )
    df_view = df_view.sort_values("ระยะทางตรง (กม.)").reset_index(drop=True)

    st.subheader("สถานีชาร์จเรียงจากใกล้ที่สุด")
    cols_show = [c for c in ["name", "provider", "kw", "ระยะทางตรง (กม.)", "address"] if c in df_view.columns]
    st.dataframe(df_view[cols_show].head(30), use_container_width=True)

    if not df_view.empty:
        selected_name = st.selectbox("เลือกสถานีเพื่อคำนวณค่าชาร์จ", df_view["name"].head(30).tolist())
        st_row = df_view[df_view["name"] == selected_name].iloc[0]
        prov = st_row.get("provider", "อื่นๆ")
        if prov not in PROVIDERS:
            prov = "อื่นๆ"

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            soc_start = st.slider("แบตเมื่อถึงสถานี (%)", 0, 95, 25)
        with col_b:
            soc_target = st.slider("เป้าหมายการชาร์จ (%)", soc_start + 1, 100, 80)
        with col_c:
            charge_time = st.time_input("เวลาเริ่มชาร์จ", value=datetime.now().time())

        check_dt = datetime.combine(date.today(), charge_time)
        peak = is_on_peak(check_dt)
        rate = PROVIDERS[prov]["on_peak"] if peak else PROVIDERS[prov]["off_peak"]
        period_label = "On-Peak (09:00-22:00 จ.-ศ.)" if peak else "Off-Peak (นอกเวลา/วันหยุด)"

        net_kwh = battery_kwh * (soc_target - soc_start) / 100.0
        billed_kwh = net_kwh * (1 + loss_pct / 100.0)
        total_cost = billed_kwh * rate
        kw_power = float(st_row.get("kw") or 120)
        est_mins = round((billed_kwh / kw_power) * 60)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("ช่วงเวลา & เรตค่าไฟ", f"{rate:.2f} บ./kWh", period_label)
        m2.metric("พลังงานที่จ่าย (รวม Loss)", f"{billed_kwh:.2f} kWh")
        m3.metric("ค่าชาร์จโดยประมาณ", f"{total_cost:.2f} บาท")
        m4.metric("เวลาชาร์จโดยประมาณ", f"{est_mins} นาที ({int(kw_power)} kW)")

        if st.button("บันทึกประวัติการชาร์จนี้"):
            st.session_state.history.append({
                "วันที่/เวลา": check_dt.strftime("%Y-%m-%d %H:%M"),
                "สถานี": selected_name,
                "ผู้ให้บริการ": prov,
                "ช่วงเวลา": "On-Peak" if peak else "Off-Peak",
                "พลังงาน (kWh)": round(billed_kwh, 2),
                "ค่าใช้จ่าย (บาท)": round(total_cost, 2),
            })
            st.success("บันทึกเรียบร้อย!")

with tab2:
    r1, r2 = st.columns(2)
    with r1:
        origin_txt = st.text_input("ต้นทาง", value="สุขุมวิท 85 กรุงเทพ")
    with r2:
        dest_txt = st.text_input("ปลายทาง", value="หัวหิน ประจวบคีรีขันธ์")

    if st.button("คำนวณเส้นทางและแบตเตอรี่"):
        o_geo = geocode_place(origin_txt, longdo_key)
        d_geo = geocode_place(dest_txt, longdo_key)
        if o_geo and d_geo:
            dist_km, dur_min = get_osrm_route(o_geo[0], o_geo[1], d_geo[0], d_geo[1])
            used_kwh = (dist_km * consumption) / 1000.0
            used_pct = (used_kwh / battery_kwh) * 100.0
            st.success(f"เส้นทาง: {o_geo[2]} → {d_geo[2]}")
            c_r1, c_r2, c_r3 = st.columns(3)
            c_r1.metric("ระยะทางขับขี่", f"{dist_km} กม.")
            c_r2.metric("เวลาเดินทางโดยประมาณ", f"{dur_min // 60} ชม. {dur_min % 60} นาที")
            c_r3.metric("แบตเตอรี่ที่ใช้ไป", f"{used_pct:.1f}% ({used_kwh:.2f} kWh)")
        else:
            st.error("ไม่พบพิกัดต้นทางหรือปลายทาง กรุณาระบุชื่อสถานที่ให้ชัดเจนขึ้น")

with tab3:
    if st.session_state.history:
        hist_df = pd.DataFrame(st.session_state.history)
        st.dataframe(hist_df, use_container_width=True)
        csv_data = hist_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("ดาวน์โหลดประวัติ (.CSV)", csv_data, "ev_charging_history.csv", "text/csv")
    else:
        st.info("ยังไม่มีประวัติการชาร์จในเซสชันนี้")
