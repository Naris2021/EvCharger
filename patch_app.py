with open("app.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. เพิ่มตัวแปรจำค่ารัศมี
old_state = 'st.session_state.dest_text = "ประจวบคีรีขันธ์"'
new_state = '''st.session_state.dest_text = "ประจวบคีรีขันธ์"
if "search_radius_km" not in st.session_state:
    st.session_state.search_radius_km = 15'''
code = code.replace(old_state, new_state, 1)

# 2. ย้ายแถบปรับระยะจาก Sidebar มาหน้าหลัก (โหมด GPS)
code = code.replace('    corridor_radius_km = st.slider("รัศมีค้นหา (กม.)", 1, 50, 10)\n', '', 1)

old_gps = '''    gps_query = st.text_input(
        "วางลิงก์ Google Maps (เช่น https://maps.app.goo.gl/...) หรือใส่พิกัด Lat, Lon / ชื่อสถานที่",
        value="13.7058, 100.6012",
        placeholder="วางลิงก์ Google Maps ย่อ หรือ 12.5835, 99.9482"
    )'''

new_gps = '''    col_g1, col_g2 = st.columns([2.5, 1.5])
    with col_g1:
        gps_query = st.text_input(
            "วางลิงก์ Google Maps (เช่น https://maps.app.goo.gl/...) หรือใส่พิกัด Lat, Lon / ชื่อสถานที่",
            value="13.7058, 100.6012",
            placeholder="วางลิงก์ Google Maps ย่อ หรือ 12.5835, 99.9482"
        )
    with col_g2:
        corridor_radius_km = st.slider(
            "📏 ปรับระยะการค้นหารอบจุด (กม.)",
            min_value=1,
            max_value=100,
            value=st.session_state.search_radius_km,
            step=1,
            key="gps_radius_slider"
        )
        st.session_state.search_radius_km = corridor_radius_km'''
code = code.replace(old_gps, new_gps, 1)

# 3. เพิ่มแถบปรับระยะในโหมดวางแผนเส้นทาง
old_route = '    # Custom Waypoint Adder'
new_route = '''    corridor_radius_km = st.slider(
        "📏 ปรับระยะการค้นหาสถานีชาร์จห่างจากแนวเส้นทางไม่เกิน (กม.)",
        min_value=1,
        max_value=50,
        value=min(st.session_state.search_radius_km, 50),
        step=1,
        key="route_radius_slider"
    )
    st.session_state.search_radius_km = corridor_radius_km

    # Custom Waypoint Adder'''
code = code.replace(old_route, new_route, 1)

# 4. แก้ลิงก์ปุ่มนำทาง Google Maps
old_url = 'st_nav_url = f"https://google.com{origin_geo[\'lat\']},{origin_geo[\'lon\']}&destination={chosen_st[\'lat\']},{chosen_st[\'lon\']}&travelmode=driving"'
new_url = 'st_nav_url = f"https://google.com{origin_geo[\'lat\']},{origin_geo[\'lon\']}&destination={chosen_st[\'lat\']},{chosen_st[\'lon\']}&travelmode=driving"'
code = code.replace(old_url, new_url, 1)

with open("app.py", "w", encoding="utf-8") as f:
    f.write(code)

print("อัปเดตไฟล์ app.py สำเร็จเรียบร้อยแล้ว!")
