import re
import math
import urllib.parse
import requests
import folium
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(page_title="EV Thailand Route & Charger", page_icon="⚡", layout="wide")

LONGDO_KEY = st.secrets.get("LONGDO_API_KEY", "")
OCM_KEY = st.secrets.get("OCM_API_KEY", "")

if not LONGDO_KEY:
    st.error("⚠️ กรุณาใส่ LONGDO_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

st.subheader("⚡ EV Thailand Route & Charger")

def extract_from_gmaps_link(url):
    url = url.strip()
    if "goo.gl" in url:
        try:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            resp = requests.get(url, headers=headers, allow_redirects=True, timeout=10)
            url = resp.url
        except Exception:
            pass

    items = []
    data_coords = re.findall(r'!1d(-?\d+\.\d+)!2d(-?\d+\.\d+)', url)
    if data_coords:
        for lng, lat in data_coords:
            items.append(f"{lat}, {lng}")

    if not items and "/dir/" in url:
        dir_part = url.split("/dir/")[1].split("/@")[0].split("/data=")[0]
        for part in dir_part.split("/"):
            decoded = urllib.parse.unquote(part).replace("+", " ").strip()
            if decoded and len(decoded) > 1:
                items.append(decoded)

    if len(items) < 2:
        at_coords = re.findall(r'@(-?\d+\.\d+),(-?\d+\.\d+)', url)
        for lat, lng in at_coords:
            items.append(f"{lat}, {lng}")

    return items

def parse_user_input(raw_text):
    raw_text = raw_text.strip()
    if raw_text.startswith("http") and ("google." in raw_text or "goo.gl" in raw_text):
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
