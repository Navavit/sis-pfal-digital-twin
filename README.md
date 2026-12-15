<p align="center"><img src="app/assets/logo_ku.png" height="56" alt="มหาวิทยาลัยเกษตรศาสตร์ (Kasetsart University)"> &nbsp; <img src="app/assets/logo_sis.png" height="56" alt="วิทยาลัยบูรณาการศาสตร์ (School of Integrated Science)"></p>

# SIS PFAL Digital Twin

**โครงการโรงประลอง (Fab Lab) · วิทยาลัยบูรณาการศาสตร์ มหาวิทยาลัยเกษตรศาสตร์**
*Fab Lab project · School of Integrated Science, Kasetsart University*

🌐 **Web app:** https://sis-pfal-digital-twin.streamlit.app

<p align="center"><img src="app/assets/photos/IMG_2518.jpg" width="640" alt="SIS PFAL"></p>

## For reviewers (English)
This repository holds the code, room model and data store of the paper *A low-cost digital twin of a small plant factory built from smartphone LiDAR and commercial IoT* (Engineering Journal, under review). The tag [`paper-ej-submission`](../../tree/paper-ej-submission) is the state when the paper was submitted (Oct 2026); `main` is the running system, extended since then (electricity meter, planting log, 3-D plants).

| Paper | Where |
|---|---|
| Scan to model: floor plane, alignment, tier levels, rack footprint, wall tilts | [`pfal_twin/geometry.py`](pfal_twin/geometry.py) |
| Parametric room model, two-scan comparison, tape checks | [`data/model/`](data/model) (`room_model.json`, `scan_comparison.csv`, `tape_measurements.json`, `zones.json`) |
| Sensor and equipment positions | [`data/sensors/`](data/sensors), [`pfal_twin/layout.py`](pfal_twin/layout.py) |
| IoT ingestion (ThingsBoard read-only API), 10-min binning, QC ranges | [`pfal_twin/thingsboard.py`](pfal_twin/thingsboard.py) |
| `DigitalTwin`: `state(t)`, `live()`, `history()`, `kpi()`, `events()`, `figure_3d()` | [`pfal_twin/twin.py`](pfal_twin/twin.py) |
| What-if layer (light, energy, heat balance, crop mix) | [`pfal_twin/models.py`](pfal_twin/models.py), [`pfal_twin/twin.py`](pfal_twin/twin.py) |
| Water and nutrient network | [`pfal_twin/hydraulics.py`](pfal_twin/hydraulics.py), [`data/model/pipe_network.json`](data/model/pipe_network.json) |
| Web application | [`app/streamlit_app.py`](app/streamlit_app.py), live at https://sis-pfal-digital-twin.streamlit.app |
| Data store (10-min table and raw samples, updated every 10 min) | branch [`data`](../../tree/data); columns in [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md) |

Run it: `python -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/streamlit run app/streamlit_app.py` (the app downloads the data store from branch `data` on start). A down-sampled point cloud of the second scan is in [`app/assets/pointcloud_scan2.npz`](app/assets/pointcloud_scan2.npz); the full iPhone LiDAR scans (`.ply`, 76 MB and 40 MB) are not in the repository and are available from the authors on request.

## ทำไมต้องมี web app นี้
**SIS PFAL** คือห้องปลูกพืชระบบปิดด้วยแสงเทียม (plant factory with artificial lighting) ของวิทยาลัยฯ — ห้องขนาด 7.1 × 3.0 ม. มีชั้นปลูก 5 ชั้น (720 หลุมปลูกบนชั้น 2–5 — ชั้นละ 6 × 30 หลุม; ชั้นอนุบาล 2 อีก 126 หลุม — 6 × 21) ควบคุมด้วยระบบ IoT ที่ส่งค่าอุณหภูมิ ความชื้น CO₂ EC/pH และสถานะปั๊ม/ไฟ ขึ้น dashboard ตลอดเวลา

dashboard เดิมบอกได้ว่า *ตัวเลขตอนนี้เป็นเท่าไร* แต่ไม่บอกว่า *ค่านั้นอยู่ตรงไหนของห้อง*, *เมื่อวานหรือเดือนก่อนเป็นอย่างไร* และ *ถ้าเปลี่ยนวิธีปลูกจะเกิดอะไร* — แอปนี้จึงสร้าง **digital twin**: แบบจำลอง 3 มิติของห้องจริง (สแกนด้วย LiDAR) ที่ผูกกับข้อมูลเซ็นเซอร์จริง เพื่อให้ทีมงาน นิสิต และผู้เยี่ยมชมเข้าใจห้องได้จากหน้าจอเดียว

| หน้า | ใช้ทำอะไร |
|---|---|
| **Overview** | ภาพห้องและคำอธิบายสั้น ๆ ว่าแอปทำอะไรได้ |
| **Dashboard (TV)** | หน้าจอเดียวสำหรับขึ้น TV ที่ [`/dashboard`](https://sis-pfal-digital-twin.streamlit.app/dashboard) (เข้าจากปุ่มบนหน้า **Live**): ชื่อโครงการ + นาฬิกา + โลโก้, ห้อง 3 มิติพร้อมต้นพืชอยู่กลางจอ + ผังถาด, ซ้าย = อากาศในห้อง, ขวา = น้ำ ปุ๋ย และ**ไฟฟ้า** (kW ตอนนี้, kWh และค่าไฟวันนี้; ตัวเลขใหญ่ + ป้าย ปกติ/ควรตรวจ), กราฟ 24 ชม., **ป้ายเตือนแดงใต้นาฬิกา** เมื่อค่าใดเกินเกณฑ์นานกว่า 1 ชม. — วางที่ 1920 × 1080 แล้วย่อ/ขยายพอดีทุกจอ (4K, Full HD, โน้ตบุ๊ก; มือถือเรียงลงล่าง), ปุ่ม **เต็มจอ**, รีเฟรชเอง (ตัวเลข 1 นาที, 3 มิติ 10 นาที) |
| **Live** | **ผังชั้นปลูกวันนี้** (ชั้น 2–5 × ถาด 1–10: ปลูกอะไร อีกกี่วันเก็บ) → **ห้อง 3 มิติพร้อมต้นพืชทุกหลุม** ระบายสีตามค่าที่วัดได้จริง + **สถานะแอร์แต่ละตัว** (เขียว = ทำงาน + kW, เทา = ปิด; จากมิเตอร์ไฟฟ้า) → ค่าเกินเกณฑ์นานกว่า 1 ชม. (กล่องแดง) → **ไฟฟ้า** (kW รวม + L1/L2/L3, kWh และค่าไฟวันนี้) → กราฟค่าปัจจุบัน (T/RH 5 จุด, CO₂, EC/pH + set-point, การจ่ายปุ๋ย, **กำลังไฟแยกเฟส**) รีเฟรชทุกนาที |
| **History** | เลื่อนดูสภาพห้อง ณ เวลาใดก็ได้ตั้งแต่ ธ.ค. 2025, กราฟย้อนหลัง, สรุปตัวชี้วัด, เหตุการณ์ผิดปกติ, ดาวน์โหลด CSV, **ไฟฟ้า**: พลังงานรายวันแยกประเภท (สลับ kWh ↔ บาท) + กำลังไฟแยกเฟสตามช่วงวันที่ |
| **Layout & water** | ผังห้องตามที่สร้างจริง ระบบท่อน้ำ/สารอาหาร และแอนิเมชันการไหล — **ปิดไว้ก่อน** (คนนอกไม่จำเป็นต้องดู; เปิดได้ที่ `HIDDEN_PAGES` ใน `app/streamlit_app.py`) |
| **What-if** | ทดลองสัดส่วนผักบน 720 หลุม (ต้นผัก 3 มิติทุกหลุมตามชนิดและระยะเติบโต + ผลผลิต/รายได้/แสงที่ต้องการ) และสถานการณ์ชั่วโมงเปิดไฟ × หรี่ไฟ → พลังงาน |

## ผังชั้นปลูกและต้นพืช 3 มิติ
หน้า **Live** อ่าน **บันทึกรอบปลูก** ของทีม แล้ววาดว่าตอนนี้ชั้น 2–5 ปลูกอะไรอยู่ (ชั้น 1 = เพาะกล้า ไม่แสดง)
- **แหล่งข้อมูล**: แท็บ `รอบปลูก` ใน Google Sheet *PFAL Management* (ไฟล์ส่วนตัวของทีม) → ชีตสาธารณะ [PFAL รอบปลูก (สาธารณะ)](https://docs.google.com/spreadsheets/d/16jLM95w9yY-YoV-N34A4ql0Lp6y3Y0ZoJPc454Ck68w/edit) ดึงด้วย `IMPORTRANGE` เฉพาะชั้น 2–5 และเฉพาะคอลัมน์ที่เว็บใช้ (ไม่มีข้อมูลการเงิน/ล็อตเมล็ด) → แอปอ่านเป็น CSV ทุก 10 นาที ([`pfal_twin/planting.py`](pfal_twin/planting.py))
- **ผังถาด**: 1 ถาด = 18 หลุม (6 × 3), ชั้นละ 10 ถาด, ถาด 1 = ฝั่งประตู; ถ้าบันทึกให้พืชสองรายการอยู่ถาดเดียวกัน ช่องนั้นเป็นกรอบแดง (ในชีต คอลัมน์ `ตรวจสอบ` บอกว่าแถวไหนชนกับแถวไหน)
- **ต้นพืช 3 มิติ** ([`pfal_twin/plants3d.py`](pfal_twin/plants3d.py)): หนึ่งต้นต่อหลุม ทรงตามชนิดผัก ขนาดตามจำนวนวันบนชั้นปลูกเทียบกับวันที่วางแผน — มีทรงครบทั้ง **30 ชนิด** ในแท็บ `ข้อมูลพืช` (สร้างภาพใหม่: `scripts/make_plant_gallery.py`)

<p align="center"><img src="docs/img/dashboard_tv.png" width="820" alt="TV dashboard: 3-D twin with plants and AC status, readings, tray map"></p>
<p align="center"><img src="docs/img/live_twin_plants.png" width="820" alt="3-D twin with plants on tiers 2–5 and the AC units coloured by the electricity meter"></p>
<p align="center"><img src="docs/img/plant_gallery.png" width="820" alt="3-D plant forms of the 30 crops"></p>

## ข้อมูลมาจากไหน / เก็บไว้ที่ไหน
- **ค่าสด**: ดึงตรงจาก ThingsBoard (dashboard *Vertical Smart Farming* ของ Civic Agrotech) ทุก 60 วินาที
- **ประวัติ**: GitHub Actions อ่านมิเตอร์ไฟฟ้าและดึงข้อมูลใหม่จาก ThingsBoard **ทุก 10 นาที** แล้วเก็บลง **ฐานข้อมูล SIS PFAL** (MariaDB `pfal` ผ่าน PFAL SQL API ของวิทยาลัยฯ — ตาราง `iot_10min`, `iot_long`, `store_meta`) และสำรองไว้ที่ branch [`data`](../../tree/data) ของ repo นี้ (ตาราง 10 นาที + ข้อมูลดิบ ตั้งแต่ 26 ธ.ค. 2025; แอปแสดงตั้งแต่ **13 มิ.ย. 2026** ซึ่งเป็นวันเริ่มเดินระบบต่อเนื่อง) — แอปอ่านจากฐานข้อมูลทุก 10 นาที ถ้าต่อไม่ได้จะใช้ branch `data` แทน
- **การเรียก PFAL SQL API**: ขอ token ครั้งเดียวแล้วใช้ซ้ำจนหมดอายุ (24 ชม.); รอบบันทึกจาก GitHub Actions = login 1 + query 2 (อ่านสถานะ แล้วเขียนทุกอย่างในคำสั่งเดียวคั่นด้วย `;`), เว็บเช็กทุก 10 นาทีครั้งละ 1 query (+1 เมื่อมีข้อมูลใหม่)
- **รอบปลูก**: ชีตสาธารณะ *PFAL รอบปลูก* (ดูหัวข้อด้านบน)
- **ไฟฟ้า**: มิเตอร์ไฟฟ้าอัจฉริยะ 3 เฟส 4 สาย (Tuya, 100 A, วัดกระแสด้วย CT ที่สายเมนของตู้ → วัดทั้งห้อง; L1 = ปลั๊ก + แอร์ตัวขวา, L2 = LED ชั้นปลูก, L3 = ไฟห้อง + แอร์ตัวซ้าย) อ่านผ่าน Tuya device-sharing API (แบบเดียวกับ Home Assistant) ด้วยบัญชีแอปของทีม ทุก 10 นาที — **เก็บรวมกับข้อมูลเซ็นเซอร์ชุดเดียวกัน**: อุปกรณ์ `pm` ในข้อมูลดิบ และคอลัมน์ `pm.*` ในตาราง 10 นาที → เข้าฐานข้อมูลและ branch `data` พร้อมกันทุกชั่วโมง (token ของ Tuya อายุ 2 ชม. ต่ออายุล่วงหน้าโดยตัวเก็บข้อมูล; ถ้าขาดเกินนั้นต้องสแกน QR ใหม่ด้วย `scripts/tuya_login.py`)
- **ตัวเก็บข้อมูล = GitHub Actions** (`.github/workflows/update_data.yml` → `scripts/actions_collector.py`, ตั้งแต่ 27 พ.ย. 2026; ไม่ต้องเปิดเครื่องใดทิ้งไว้): แต่ละรอบทำงาน ~5.5 ชั่วโมง ทุก 10 นาทีอ่านมิเตอร์ (Tuya) → รวมกับข้อมูลเซนเซอร์ → push branch `data` → ส่งเข้าฐานข้อมูล แล้วเปิดรอบถัดไปเอง (GitHub เลื่อน/ข้ามรอบตามเวลาบ่อย ตารางทุก 2 ชั่วโมงใช้แค่ต่อสายใหม่ถ้าขาด) · token ของ Tuya เก็บเข้ารหัสใน cache ของ Actions (secret `TUYA_BOX_KEY`) · ถ้า login หลุด: `.venv/bin/python scripts/tuya_login.py --github` (สแกน QR จากเครื่องใดก็ได้) · sis.ku.ac.th ส่ง intermediate certificate ผิดใบ (ธ.ค. 2026) จึงแนบใบที่ถูกไว้ที่ `pfal_twin/sectigo_dv_r36.pem`; ช่วงที่ฐานข้อมูลเชื่อมไม่ได้ ข้อมูลยังอยู่ใน branch `data` และส่งเข้าฐานข้อมูลย้อนหลังให้ครบเมื่อเชื่อมได้
- **กราฟไฟฟ้า**: หน้า Live = กำลังไฟแยกเฟสตามช่วงเวลาที่เลือก; หน้า History = กำลังไฟแยกเฟสตามช่วงวันที่ + ค่าไฟของช่วงนั้น และ **พลังงานรายวันแยกตามประเภท** (สลับ kWh ↔ บาท): kWh รวมต่อวันจากตัวนับของมิเตอร์ แบ่งตามสัดส่วนกำลังไฟของแต่ละเฟส — L1 ปลั๊ก + แอร์ตัวขวา, L2 LED ชั้นปลูก, L3 ไฟห้อง + แอร์ตัวซ้าย (หันหน้าเข้าหาแอร์)
- **รหัสฐานข้อมูล**: `.streamlit/secrets.toml` ในเครื่อง (ส่วน `[pfal_db]`, ไม่ถูก commit), GitHub secrets `PFAL_DB_USER` / `PFAL_DB_PASS` และ Secrets ของแอปบน Streamlit Cloud — ตรวจการเชื่อมต่อด้วย `scripts/check_db.py`
- **รูปทรงห้อง**: จากการสแกน LiDAR หน้างาน 13 ก.ย. 2026 (ไฟล์สแกนและภาพถ่ายไม่อยู่ใน repo)

## ดาวน์โหลดข้อมูล
หน้า **History** ของแอป → "download the whole store" — ตั้งแต่ **26 ธ.ค. 2025** ถึงปัจจุบัน (อัปเดตทุก 10 นาที)
| ปุ่ม | เนื้อหา |
|---|---|
| 10-min table — CSV / Parquet | ตาราง 10 นาที ทุกตัวแปร |
| raw samples | ข้อมูลดิบทุกตัวอย่างตามที่อุปกรณ์ส่ง (≈11 MB, อ่านจากฐานข้อมูลเมื่อกด) |
| data dictionary | ความหมายของทุกคอลัมน์ ([docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md)) |

## ขอบเขตของ repo นี้
เก็บเฉพาะสิ่งที่ web app ต้องใช้: โค้ด (`app/`, `pfal_twin/`), โมเดลห้องและแผนที่เซ็นเซอร์ (`data/model`, `data/sensors`), ตารางข้อมูล 10 นาที (`data/processed`) และสคริปต์อัปเดต (`scripts/`, `.github/workflows`) — ไฟล์สแกน LiDAR, ภาพถ่ายหน้างาน, แบบแปลน, สคริปต์ประมวลผลและรูปวิเคราะห์ อยู่นอก GitHub (ขอได้จากผู้ดูแลโครงการ)

## Checkpoint / ย้อนเวอร์ชัน
เวอร์ชันที่ตรวจแล้วว่าใช้งานได้ถูก tag ไว้ (ล่าสุด: `v1.0` = 16 ก.ย. 2026) และ branch `stable` ชี้ที่เวอร์ชันเดียวกัน
ถ้าเวอร์ชันบน `main` มีปัญหา: (ก) ใน Streamlit Cloud เปลี่ยน branch ของแอปเป็น `stable` ได้ทันที หรือ (ข) ในเครื่อง `git checkout main && git reset --hard v1.0 && git push --force origin main`

## รันเองในเครื่อง
```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

## ข้อจำกัดที่ควรรู้
- ส่วน *What-if* ใช้พารามิเตอร์เชิงสมมติ (ยังไม่สอบเทียบกับ PPFD และน้ำหนักเก็บเกี่ยวจริง; LED ชั้น 2–5 ชั้นละ 30 หลอด × 42 W, nursery 2 มี 21 หลอด, nursery 1 มี 6 หลอด T8 ECO 18 W) — ใช้เปรียบเทียบทางเลือก ไม่ใช่ตัวเลขอ้างอิง
- Gateway ของเซ็นเซอร์อุณหภูมิ/ความชื้นส่งค่าไม่สม่ำเสมอในบางช่วง กราฟจึงมีช่องว่างได้ตามสภาพจริง
- ต้นพืช 3 มิติเป็น **ภาพประกอบ** ขนาดคำนวณจากจำนวนวัน ไม่ใช่ขนาดที่วัดจริง; ความถูกต้องของผังขึ้นกับบันทึกในแท็บ `รอบปลูก`
- น้ำท่วมห้อง PFAL ก.ย. 2026 ทำให้อุปกรณ์หยุดส่งข้อมูล 16–26 ก.ย. ถึง 26 ต.ค. 2026 (CO₂ กลับมาต้น พ.ย.) — ช่วงนั้นข้อมูลว่างตามจริง

---
ความหมายของทุกตัวแปรอยู่ใน [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md); API ของ twin ดูที่ docstring ของ [`pfal_twin/twin.py`](pfal_twin/twin.py)
