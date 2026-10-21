# T-029 Gaps v1.1
- H5-FUND (T-016): ไม่มี verdict row ใน state.db → UNKNOWN
- H5-FUND: ไม่มี cost assumption ในไฟล์ใด → UNKNOWN
- H5-FUND: Risk sizing verdict → NOT REVIEWED (ไม่ถึงขั้นตรวจของ Risk). Risk Officer ยืนยัน 2026-10-15 ~16:31 ICT ว่า H5-FUND ถูก shelve ตั้งแต่ IS และไม่เคยถูกส่งตรวจ
- H5-FUND: OOS ไม่ได้รัน → OOS n / gross / net / CI / baseline percentile = UNKNOWN (NOT RUN)
- H6-NR7BO: ก่อน T-029 ไม่มีโฟลเดอร์ artifacts/T-021 (แก้แล้วด้วยการ copy; source ยังอยู่ที่ /workspace/h6-nr7bo/)
- H6-NR7BO data/ raw zip: hash ไว้แล้วแต่ไม่ได้ copy และไม่ได้เปิดอ่าน → ความถูกต้องของเนื้อหาข้อมูลไม่ได้ตรวจซ้ำใน T-029 (UNKNOWN)
- state.db verdict row 29/30 อ้าง task_id "T-H6" ไม่ใช่ "T-021"/"T-022" → → REPORTED (CIO audit): CIO ยืนยันในห้อง ~16:31 ICT ว่า T-021 คือ H6-NR7BO และ "T-H6" เป็น label ที่ใช้ และบันทึก mapping ไว้ใน audit แล้ว

## Amendment v1.1 (2026-10-15 ~16:31 ICT)
- (1) H5-FUND Risk sizing verdict: UNKNOWN → NOT REVIEWED ตามที่ Risk Officer ยืนยัน
- (2) mapping row 29/30 → T-021: INFERENCE → REPORTED (CIO audit)
- เวอร์ชันก่อนหน้า: artifacts/T-029/gaps.v1.0.md
