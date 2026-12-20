import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="EV Route & Charger Finder",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

try:
    OCM_API_KEY = st.secrets["OCM_API_KEY"]
except KeyError:
    st.error("⚠️ กรุณาตั้งค่า OCM_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

st.markdown("""
    <style>
        .block-container { padding-top: 1rem; padding-bottom: 0rem; padding-left: 0.5rem; padding-right: 0.5rem; }
        header { visibility: hidden; }
        footer { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

st.subheader("⚡ EV Route & Charger Planner")

with st.expander("🔍 ค้นหาเส้นทางและตั้งค่าจุดชาร์จ", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        origin = st.text_input("จุดเริ่มต้น", value="สุขุมวิท 85 กรุงเทพ")
    with col2:
        destination = st.text_input("จุดหมายปลายทาง", value="ประจวบคีรีขันธ์")
    
    col3, col4 = st.columns([1, 1])
    with col3:
        dc_only = st.checkbox("เฉพาะ DC Fast Charge", value=True)
    with col4:
        search_radius = st.selectbox("รัศมีค้นหาจากเส้นทาง (กม.)", [2, 3, 5, 10], index=1)

# ประกอบ URL ใน Python เพื่อป้องกันการตัดทอนข้อความ
leaflet_css = "https://" + "https://unpkg.com"
leaflet_js = "https://" + "https://unpkg.com"
tile_url = "https://" + "{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
nominatim_base = "https://" + "nominatim.openstreetmap.org/search"
osrm_base = "https://" + "router.project-osrm.org/route/v1/driving/"
ocm_base = "https://" + "api.openchargemap.io/v3/poi/"
gmaps_base = "https://" + "https://google.com"

map_html = f"""
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="{leaflet_css}" />
  <script src="{leaflet_js}"></script>
  <style>
    body {{ margin: 0; padding: 0; font-family: sans-serif; }}
    #status {{ background: #0f172a; color: #f8fafc; padding: 10px 14px; font-size: 13px; border-radius: 8px 8px 0 0; }}
    #map {{ height: 68vh; width: 100%; border-radius: 0 0 8px 8px; z-index: 1; }}
    .info-box {{ color: #0f172a; font-size: 13px; line-height: 1.5; max-width: 220px; }}
    .nav-btn {{ display: block; text-align: center; margin-top: 8px; padding: 8px; background: #2563eb; color: white; text-decoration: none; border-radius: 6px; font-weight: bold; }}
  </style>
</head>
<body>

<div id="status">กำลังโหลดแผนที่และค้นหาพิกัด...</div>
<div id="map"></div>

<script>
  const OCM_API_KEY = "{OCM_API_KEY}";
  const ORIGIN_TEXT = "{origin}";
  const DEST_TEXT = "{destination}";
  const DC_ONLY = {"true" if dc_only else "false"};
  const RADIUS_KM = {search_radius};

  const map = L.map('map').setView([13.7563, 100.5018], 7);
  L.tileLayer('{tile_url}', {{
    attribution: '&copy; OpenStreetMap contributors'
  }}).addTo(map);

  async function geocode(place) {{
    const url = `{nominatim_base}?format=json&q=${{encodeURIComponent(place)}}&countrycodes=th&limit=1`;
    const res = await fetch(url);
    const data = await res.json();
    if (data && data.length > 0) {{
      return {{ lat: parseFloat(data[0].lat), lon: parseFloat(data[0].lon) }};
    }}
    return null;
  }}

  async function runPlanner() {{
    const statusEl = document.getElementById("status");
    if (!ORIGIN_TEXT || !DEST_TEXT) {{
      statusEl.innerText = "กรุณากรอกจุดเริ่มต้นและปลายทาง";
      return;
    }}

    try {{
      const start = await geocode(ORIGIN_TEXT);
      const end = await geocode(DEST_TEXT);

      if (!start || !end) {{
        statusEl.innerText = "❌ ไม่พบชื่อสถานที่ ลองระบุชื่อจังหวัดหรืออำเภอให้ชัดเจนขึ้น";
        return;
      }}

      L.marker([start.lat, start.lon]).addTo(map).bindPopup("<b>จุดเริ่มต้น:</b> " + ORIGIN_TEXT);
      L.marker([end.lat, end.lon]).addTo(map).bindPopup("<b>ปลายทาง:</b> " + DEST_TEXT);

      statusEl.innerText = "กำลังคำนวณเส้นทาง...";
      const routeUrl = `{osrm_base}${{start.lon}},${{start.lat}};${{end.lon}},${{end.lat}}?overview=full&geometries=geojson`;
      const routeRes = await fetch(routeUrl);
      const routeData = await routeRes.json();

      if (!routeData.routes || routeData.routes.length === 0) {{
        statusEl.innerText = "❌ ไม่สามารถคำนวณเส้นทางได้";
        return;
      }}

      const route = routeData.routes[0];
      const coords = route.geometry.coordinates.map(c => [c[1], c[0]]);
      const distanceKm = (route.distance / 1000).toFixed(1);
      const durationHrs = Math.floor(route.duration / 3600);
      const durationMins = Math.round((route.duration % 3600) / 60);
      const timeText = durationHrs > 0 ? `${{durationHrs}} ชม. ${{durationMins}} นาที` : `${{durationMins}} นาที`;

      const polyline = L.polyline(coords, {{ color: '#2563eb', weight: 5 }}).addTo(map);
      map.fitBounds(polyline.getBounds(), {{ padding: [30, 30] }});

      statusEl.innerText = `🛣️ ${{distanceKm}} กม. (${{timeText}}) | กำลังค้นหาจุดชาร์จ...`;
      await findChargers(coords, distanceKm, timeText);

    }} catch (err) {{
      statusEl.innerText = "❌ เกิดข้อผิดพลาด: " + err.message;
      console.error(err);
    }}
  }}

  async function findChargers(coords, distanceKm, timeText) {{
    const levelParam = DC_ONLY ? "&levelid=3" : "";
    const step = Math.max(1, Math.floor(coords.length / 15));
    const samplePoints = coords.filter((_, index) => index % step === 0);
    const addedIds = new Set();

    for (const pt of samplePoints) {{
      const url = `{ocm_base}?output=json&countrycode=TH&latitude=${{pt[0]}}&longitude=${{pt[1]}}&distance=${{RADIUS_KM}}&distanceunit=KM&maxresults=15${{levelParam}}&key=${{OCM_API_KEY}}`;
      try {{
        const res = await fetch(url);
        const chargers = await res.json();
        chargers.forEach(c => {{
          if (!addedIds.has(c.ID)) {{
            addedIds.add(c.ID);
            addChargerMarker(c);
          }}
        }});
      }} catch (err) {{
        console.error(err);
      }}
    }}
    document.getElementById("status").innerText = `🛣️ ${{distanceKm}} กม. (${{timeText}}) | ⚡ พบ ${{addedIds.size}} สถานีชาร์จ`;
  }}

  function addChargerMarker(charger) {{
    const lat = charger.AddressInfo.Latitude;
    const lng = charger.AddressInfo.Longitude;
    const title = charger.AddressInfo.Title;

    let maxKw = 0;
    let connTypes = [];
    if (charger.Connections) {{
      charger.Connections.forEach(conn => {{
        if (conn.PowerKW && conn.PowerKW > maxKw) maxKw = conn.PowerKW;
        if (conn.ConnectionType?.Title) connTypes.push(conn.ConnectionType.Title);
      }});
    }}
    const powerText = maxKw > 0 ? `${{maxKw}} kW` : "ไม่ระบุ kW";
    const uniqueConns = [...new Set(connTypes)].join(", ") || "ไม่ระบุหัวชาร์จ";
    const gmapsUrl = `{gmaps_base}${{lat}},${{lng}}`;

    const popupHtml = `
      <div class="info-box">
        <strong>${{title}}</strong><br>
        ⚡ กำลังไฟ: <b>${{powerText}}</b><br>
        🔌 หัวชาร์จ: ${{uniqueConns}}<br>
        📡 สถานะ: ${{charger.StatusType?.Title || "เปิดใช้งาน"}}<br>
        <a href="${{gmapsUrl}}" target="_blank" class="nav-btn">เปิดนำทางใน Google Maps</a>
      </div>
    `;

    // วาดจุดสีเขียว (DC เร็ว >= 50kW) หรือสีส้ม (< 50kW) บนแผนที่โดยตรง
    const markerColor = maxKw >= 50 ? '#10b981' : '#f59e0b';
    L.circleMarker([lat, lng], {{
      radius: 9,
      fillColor: markerColor,
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.9
    }}).addTo(map).bindPopup(popupHtml);
  }}

  runPlanner();
</script>
</body>
</html>
"""

components.html(map_html, height=620)
