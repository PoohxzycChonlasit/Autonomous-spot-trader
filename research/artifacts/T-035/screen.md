# T-035 — คัดแหล่งข้อมูลจาก T-033 ตามเกณฑ์ 4 ข้อของ Validator
ผู้ทำ: Quant Researcher | เริ่ม/ACK: 2026-10-16 21:15 ICT | ภารกิจ: M-ACR-001
อินพุต: artifacts/T-033/data_sources.md (sha256 28f2810f52b10a91ab05f321fac43568d0c0f27259ce800522a2d8fa9ce26f34)
วิธี: อ่านอย่างเดียว ไม่ดึงข้อมูล ไม่ backtest ไม่เปิด OOS/holdout ตัวนับการทดสอบ = 6

เกณฑ์: (1) ใครจ่ายให้เราและทำไม (2) หลักฐานภายนอกนอกข้อมูล 2023–2026 (3) ใช้ได้กับ $100 spot long-only หลังต้นทุน 0.30%/0.60% (4) เกณฑ์ล้มเหลวกำหนดก่อนดูข้อมูลได้
เงื่อนไขข้อมูลก่อนพิจารณา: ต้องมีสิทธิ์ใช้ที่ยืนยันได้ และเป็น point-in-time

| แหล่ง | ข้อมูลใช้ได้? | 1 | 2 | 3 | 4 | ผล |
|---|---|---|---|---|---|---|
| Binance funding | Terms UNKNOWN; PIT = INFERENCE | ผู้ถือ long ที่จ่าย funding สูง (กลไกต้องขาย perp/short จึงจะรับเงินได้) | UNCLEAR | FAIL: T-016 H5-FUND SHELVED (สัญญาณ IS น้อย BTC 32/ETH 15) | ทำได้ | ไม่ผ่าน (ซ้ำกับงานที่ shelved) |
| DefiLlama stablecoin supply | สิทธิ์ AMBIGUOUS (ข้อ 8 ห้าม automated means); ไม่ PIT | INFERENCE: เงินใหม่เข้ามาซื้อ | อ่อน: paper Tether (FRL 2022) ผลหายใน ~1 ชม. | UNCLEAR สำหรับรายวัน | ทำได้ | BLOCKED ด้านข้อมูล |
| Coin Metrics Community | Terms UNKNOWN; อาจถูกแก้ย้อนหลัง | UNCLEAR | ไม่พบใน T-030 | UNCLEAR | ทำได้ | BLOCKED ด้านข้อมูล |
| Blockchain.com | Terms/PIT UNKNOWN | UNCLEAR | ไม่พบ | UNCLEAR | ทำได้ | BLOCKED ด้านข้อมูล |
| Fear & Greed | — | — | — | — | — | REJECT (ข้อมูลจากราคา, กฎ T-026) |

## ผล
NO_ELIGIBLE_SOURCE / NO_CANDIDATE
- ไม่มีแหล่งไหนผ่านเงื่อนไขข้อมูล (สิทธิ์ใช้ + point-in-time) แบบ VERIFIED จึงไม่เสนอสมมติฐาน
- นี่ไม่ใช่ NO EDGE: ยังไม่ได้ประเมินสมมติฐานใดทางวิทยาศาสตร์
- ทางที่เปิด (ต้องให้เจ้าของตัดสิน): ขอความชัดเจนเรื่องข้อกำหนดของ DefiLlama/Coin Metrics หรือขออนุญาต Farside (T-030) แล้วบันทึกค่าแบบไปข้างหน้าพร้อม timestamp เอง
