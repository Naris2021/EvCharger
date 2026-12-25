import os
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

LONGDO_API_KEY = os.environ.get("LONGDO_API_KEY", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

PROVINCE_CENTERS = [
    ("กรุงเทพฯ", 13.7563, 100.5018), ("นนทบุรี", 13.8591, 100.5217), ("ปทุมธานี", 14.0208, 100.5250),
    ("สมุทรปราการ", 13.5991, 100.5998), ("สมุทรสาคร", 13.5475, 100.2744), ("สมุทรสงคราม", 13.4098, 100.0023),
    ("นครปฐม", 13.8140, 100.0373), ("พระนครศรีอยุธยา", 14.3532, 100.5684), ("อ่างทอง", 14.5896, 100.4550),
    ("ลพบุรี", 14.7995, 100.6534), ("สิงห์บุรี", 14.8936, 100.3967), ("ชัยนาท", 15.1852, 100.1251),
    ("สระบุรี", 14.5289, 100.9101), ("ชลบุรี", 13.3611, 100.9847), ("ระยอง", 12.6814, 101.2816),
    ("จันทบุรี", 12.6113, 102.1039), ("ตราด", 12.2428, 102.5175), ("ฉะเชิงเทรา", 13.6904, 101.0779),
    ("ปราจีนบุรี", 14.0509, 101.3727), ("นครนายก", 14.2069, 101.2131), ("สระแก้ว", 13.8240, 102.0646),
    ("นครราชสีมา", 14.9799, 102.0978), ("บุรีรัมย์", 14.9930, 103.1029), ("สุรินทร์", 14.8829, 103.4937),
    ("ศรีสะเกษ", 15.1186, 104.3220), ("อุบลราชธานี", 15.2287, 104.8564), ("ยโสธร", 15.7926, 104.1453),
    ("ชัยภูมิ", 15.8068, 102.0315), ("อำนาจเจริญ", 15.8657, 104.6258), ("บึงกาฬ", 18.3609, 103.6464),
    ("หนองบัวลำภู", 17.2218, 102.4260), ("ขอนแก่น", 16.4322, 102.8236), ("อุดรธานี", 17.4138, 102.7872),
    ("เลย", 17.4860, 101.7223), ("หนองคาย", 17.8783, 102.7420), ("มหาสารคาม", 16.1851, 103.3026),
    ("ร้อยเอ็ด", 16.0538, 103.6520), ("กาฬสินธุ์", 16.4314, 103.5059), ("สกลนคร", 17.1546, 104.1348),
    ("นครพนม", 17.3920, 104.7696), ("มุกดาหาร", 16.5425, 104.7209), ("เชียงใหม่", 18.7883, 98.9853),
    ("ลำพูน", 18.5745, 99.0087), ("ลำปาง", 18.2888, 99.4909), ("อุตรดิตถ์", 17.6201, 100.0993),
    ("แพร่", 18.1446, 100.1403), ("น่าน", 18.7756, 100.7730), ("พะเยา", 19.1665, 99.9019),
    ("เชียงราย", 19.9105, 99.8406), ("แม่ฮ่องสอน", 19.3020, 97.9654), ("นครสวรรค์", 15.6930, 100.1226),
    ("อุทัยธานี", 15.3835, 100.0246), ("กำแพงเพชร", 16.4828, 99.5227), ("ตาก", 16.8840, 99.1258),
    ("สุโขทัย", 17.0056, 99.8264), ("พิษณุโลก", 16.8211, 100.2659), ("พิจิตร", 16.4429, 100.3488),
    ("เพชรบูรณ์", 16.4190, 101.1591), ("ราชบุรี", 13.5283, 99.8134), ("กาญจนบุรี", 14.0228, 99.5328),
    ("สุพรรณบุรี", 14.4745, 100.1177), ("เพชรบุรี", 13.1112, 99.9391), ("ประจวบคีรีขันธ์", 11.8124, 99.7956),
    ("นครศรีธรรมราช", 8.4304, 99.9631), ("กระบี่", 8.0863, 98.9063), ("พังงา", 8.4501, 98.5255),
    ("ภูเก็ต", 7.8804, 98.3923), ("สุราษฎร์ธานี", 9.1382, 99.3217), ("ระนอง", 9.9529, 98.6085),
    ("ชุมพร", 10.4930, 99.1800), ("สงขลา", 7.1898, 100.5954), ("สตูล", 6.6238, 100.0674),
    ("ตรัง", 7.5563, 99.6114), ("พัทลุง", 7.6167, 100.0740), ("ปัตตานี", 6.8695, 101.2505),
    ("ยะลา", 6.5411, 101.2804), ("นราธิวาส", 6.4255, 101.8253)
]

KEYWORDS = [
    "สถานีอัดประจุไฟฟ้า",
    "สถานีชาร์จประจุ",
    "สถานีชาร์จรถไฟฟ้า",
    "EV Station",
    "PEA VOLTA",
    "PluZ",
    "EleX",
    "EA Anywhere"
]

def detect_provider(name):
    n = name.upper()
    if "PTT" in n or "PLUZ" in n:
        return "PTT EV Station PluZ"
    if "PEA" in n or "VOLTA" in n:
        return "PEA VOLTA"
    if "ELEX" in n or "EGAT" in n:
        return "EleX by EGAT"
    if "EA " in n or "ANYWHERE" in n:
        return "EA Anywhere"
    if "IGREEN" in n:
        return "iGreen+"
    if "TESLA" in n:
        return "Tesla Supercharger"
    return "Other / General"

def fetch_single_keyword(prov, lat, lon, kw):
    url = "https://search.longdo.com/mapsearch/json/search"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Referer": "https://map.longdo.com/"
    }
    results = {}
    try:
        r = requests.get(
            url,
            params={
                "keyword": kw,
                "lat": lat,
                "lon": lon,
                "span": "0.6,0.6",
                "limit": 100,
                "key": LONGDO_API_KEY
            },
            headers=headers,
            timeout=10
        )
        if r.status_code == 200 and r.text and r.text.strip():
            data = r.json()
            for item in data.get("data", []):
                name = str(item.get("name", "")).strip()
                ilat, ilon = item.get("lat"), item.get("lon")
                eid = str(item.get("id", ""))
                if not name or ilat is None or ilon is None:
                    continue
                uid = f"ld_{eid}" if eid else f"ld_{float(ilat):.5f}_{float(ilon):.5f}"
                results[uid] = {
                    "external_id": uid,
                    "name": name,
                    "provider": detect_provider(name),
                    "lat": float(ilat),
                    "lon": float(ilon)
                }
    except Exception:
        pass
    return results

def upload_province_batch(prov_stations):
    if not prov_stations:
        return True
    endpoint = f"{SUPABASE_URL.rstrip('/')}/rest/v1/ev_stations?on_conflict=external_id"
    sb_headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }
    try:
        resp = requests.post(endpoint, headers=sb_headers, json=prov_stations, timeout=15)
        return resp.status_code in (200, 201)
    except Exception:
        return False

def sync_all_fast():
    if not LONGDO_API_KEY or not SUPABASE_URL or not SUPABASE_KEY:
        raise ValueError("กรุณาตั้งค่า Secrets: LONGDO_API_KEY, SUPABASE_URL, SUPABASE_KEY ใน GitHub ก่อนรัน")

    seen_ids = set()
    total_saved = 0

    for idx, (prov, lat, lon) in enumerate(PROVINCE_CENTERS, 1):
        prov_map = {}
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(fetch_single_keyword, prov, lat, lon, kw) for kw in KEYWORDS]
            for fut in as_completed(futures):
                res = fut.result()
                for uid, st_obj in res.items():
                    if uid not in seen_ids:
                        prov_map[uid] = st_obj

        new_rows = list(prov_map.values())
        if new_rows:
            ok = upload_province_batch(new_rows)
            if ok:
                seen_ids.update(prov_map.keys())
                total_saved += len(new_rows)
                print(f"[{idx}/77] {prov}: บันทึกเพิ่ม {len(new_rows)} แห่ง (สะสม {total_saved})")
            else:
                print(f"[{idx}/77] {prov}: พบ {len(new_rows)} แห่ง แต่บันทึกไม่สำเร็จ")
        else:
            print(f"[{idx}/77] {prov}: ไม่มีข้อมูลใหม่ (สะสม {total_saved})")

    print(f"เสร็จสิ้นทั้งหมด 77 จังหวัด | บันทึกรวม {total_saved} สถานี")

if __name__ == "__main__":
    sync_all_fast()
