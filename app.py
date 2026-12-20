import streamlit as st
import streamlit.components.v1 as components

# ตั้งค่าหน้าเว็บให้รองรับมือถือและเต็มจอ
st.set_page_config(
    page_title="EV Route & Charger Finder",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ดึง API Key จาก Streamlit Secrets (ปลอดภัย ไม่โชว์ในโค้ดสาธารณะ)
try:
    GOOGLE_MAPS_API_KEY = st.secrets["GOOGLE_MAPS_API_KEY"]
    OCM_API_KEY = st.secrets["OCM_API_KEY"]
except KeyError:
    st.error("⚠️ กรุณาตั้งค่า GOOGLE_MAPS_API_KEY และ OCM_API_KEY ใน Streamlit Secrets ก่อนใช้งาน")
    st.stop()

# ซ่อนเมนูส่วนเกินของ Streamlit เพื่อให้ดูเหมือนแอปบนมือถือ
st.markdown("""
    <style>
        .block-container { padding-top: 1rem; padding-bottom: 0rem; padding-left: 0.5rem; padding-right: 0.5rem; }
        header { visibility: hidden; }
        footer { visibility: hidden; }
    </style>
""", unsafe_allow_html=True)

st.subheader("⚡ EV Route & Charger Planner")

# ส่วนกรอกข้อมูลเส้นทาง (จัดเรียงให้กดง่ายบนมือถือ)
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

# โค้ด HTML/JS สำหรับแสดง Google Maps และดึงข้อมูล Open Charge Map
map_html = f"""
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <style>
    body {{ margin: 0; padding: 0; font-family: sans-serif; }}
    #status {{ background: #0f172a; color: #f8fafc; padding: 10px 14px; font-size: 13px; border-radius: 8px 8px 0 0; }}
    #map {{ height: 68vh; width: 100%; border-radius: 0 0 8px 8px; }}
    .info-box {{ color: #0f172a; font-size: 13px; line-height: 1.5; max-width: 230px; }}
    .nav-btn {{ display: block; text-align: center; margin-top: 8px; padding: 8px; background: #2563eb; color: white; text-decoration: none; border-radius: 6px; font-weight: bold; }}
  </style>
</head>
<body>

<div id="status">กำลังโหลดแผนที่และคำนวณเส้นทาง...</div>
<div id="map"></div>

<script>
  const OCM_API_KEY = "{OCM_API_KEY}";
  const ORIGIN = "{origin}";
  const DESTINATION = "{destination}";
  const DC_ONLY = {"true" if dc_only else "false"};
  const RADIUS_KM = {search_radius};

  let map, directionsService, directionsRenderer;

  function initMap() {{
    map = new google.maps.Map(document.getElementById("map"), {{
      center: {{ lat: 13.7563, lng: 100.5018 }},
      zoom: 8,
      mapTypeControl: false,
      fullscreenControl: true
    }});
    directionsService = new google.maps.DirectionsService();
    directionsRenderer = new google.maps.DirectionsRenderer({{ map: map }});

    calculateRoute();
  }}

  function calculateRoute() {{
    const statusEl = document.getElementById("status");
    if (!ORIGIN || !DESTINATION) {{
      statusEl.innerText = "กรุณากรอกจุดเริ่มต้นและจุดหมายปลายทาง";
      return;
    }}

    directionsService.route(
      {{ origin: ORIGIN, destination: DESTINATION, travelMode: google.maps.TravelMode.DRIVING }},
      (response, status) => {{
        if (status === "OK") {{
          directionsRenderer.setDirections(response);
          const route = response.routes[0];
          const distanceKm = (route.legs[0].distance.value / 1000).toFixed(1);
          const durationText = route.legs[0].duration.text;
          statusEl.innerText = `🛣️ ระยะทาง: ${{distanceKm}} กม. (${{durationText}}) | กำลังค้นหาจุดชาร์จ...`;
          
          findChargers(route.overview_path, distanceKm, durationText);
        }} else {{
          statusEl.innerText = "❌ ไม่พบเส้นทาง: " + status;
        }}
      }}
    );
  }}

  async function findChargers(path, distanceKm, durationText) {{
    const levelParam = DC_ONLY ? "&levelid=3" : "";
    const step = Math.max(1, Math.floor(path.length / 15));
    const samplePoints = path.filter((_, index) => index % step === 0);
    const addedIds = new Set();

    for (const point of samplePoints) {{
      const url = `https://openchargemap.io{{point.lat()}}&longitude=${{point.lng()}}&distance=${{RADIUS_KM}}&distanceunit=KM&maxresults=15${{levelParam}}&key=${{OCM_API_KEY}}`;
      
      try {{
        const res = await fetch(url);
        const chargers = await res.json();

        chargers.forEach(c => {{
          if (!addedIds.has(c.ID)) {{
            addedIds.add(c.ID);
            addMarker(c);
          }}
        }});
      }} catch (err) {{
        console.error("OCM Error:", err);
      }}
    }}
    document.getElementById("status").innerText = `🛣️ ${{distanceKm}} กม. (${{durationText}}) | ⚡ พบ ${{addedIds.size}} สถานีชาร์จ`;
  }}

  function addMarker(charger) {{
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
    const gmapsUrl = `https://google.com{{lat}},${{lng}}`;

    const marker = new google.maps.Marker({{
      position: {{ lat, lng }},
      map: map,
      title: `${{title}} (${{powerText}})`,
      icon: maxKw >= 50 
        ? "https://google.com" 
        : "https://google.com"
    }});

    const infoWindow = new google.maps.InfoWindow({{
      content: `
        <div class="info-box">
          <strong>${{title}}</strong><br>
          ⚡ กำลังไฟ: <b>${{powerText}}</b><br>
          🔌 หัวชาร์จ: ${{uniqueConns}}<br>
          📡 สถานะ: ${{charger.StatusType?.Title || "เปิดใช้งาน"}}<br>
          <a href="${{gmapsUrl}}" target="_blank" class="nav-btn">เปิดนำทางใน Google Maps</a>
        </div>
      `
    }});

    marker.addListener("click", () => infoWindow.open(map, marker));
  }}
</script>

<script async defer src="https://googleapis.com{GOOGLE_MAPS_API_KEY}&callback=initMap"></script>
</body>
</html>
"""

# แสดงผลแผนที่ใน Streamlit
components.html(map_html, height=620)
