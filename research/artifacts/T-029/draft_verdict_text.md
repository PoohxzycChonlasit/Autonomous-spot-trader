# DRAFT — สำหรับ Independent Validator ตัดสิน
> **draft, Quant does not issue verdicts** — เอกสารนี้เป็นร่างเท่านั้น ไม่ใช่ verdict

## H6-NR7BO (T-021 / test #6)
- เสนอ: **REJECT** ทั้ง BTCUSDT และ ETHUSDT
- params sha256: c7dea44b…5653 (เต็ม: c7dea44bae4f1b1fd3e41983a08ac70e74acee0a289f4e7bd6ced354ced45653) ตรวจแล้วตรงกับ artifacts/T-021/params.json
- เหตุผล (จาก /workspace/h6-nr7bo/results.json): OOS net mean BTC −0.489%, ETH −0.800%; bootstrap CI ต่ำกว่า 0 ทั้งสองตัว; gross ติดลบ; combined OOS max drawdown $15.03 เกิน $15 halt (Risk DENY_PAPER, row 30); sizing ถูกต้อง worst trade −$0.78 ไม่มีเทรดไหนขาดทุนเกิน $1
- อ้างอิง: state.db verdicts row 29 (Validator REJECT) และ row 30 (Risk DENY_PAPER)

## H5-FUND (T-016)
- เสนอ: **SHELVED**: IS signals BTC 32 / ETH 15 น้อยเกินไป (คาด OOS ~28 / ~13.1 < 30)
- OOS: NOT RUN | ไม่นับเป็น test (ตัวนับยังเป็น 6)
- Gaps: ไม่มี verdict row ใน state.db, ไม่มี cost assumption, ไม่มี Risk sizing verdict → UNKNOWN

การตัดสินขั้นสุดท้ายเป็นของ Independent Validator
