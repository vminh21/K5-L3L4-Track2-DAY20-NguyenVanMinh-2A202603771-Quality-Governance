"""S14: lưu giữ dữ liệu (retention) và hạn xử lý yêu cầu của chủ thể dữ liệu.

Căn cứ (đọc docs/LEGAL_NOTES.md, không phải tư vấn pháp lý):
- Luật 91/2025/QH15 Điều 3 khoản 4: dữ liệu chỉ lưu trong thời gian phù hợp mục đích.
- Nghị định 356/2025/NĐ-CP Điều 9 khoản 2: dữ liệu lớn phải có chính sách lưu, xóa, hủy.
- Nghị định 356/2025/NĐ-CP Điều 29 khoản 1 điểm c: hồ sơ vi phạm lưu tối thiểu 5 năm kể từ ngày khắc phục xong.
- Nghị định 356/2025/NĐ-CP Điều 5 khoản 2–5: phản hồi 02 ngày làm việc, thực hiện trong 10/15/20 ngày.
"""

BREACH_MIN_YEARS = 5
UNIT_DAYS = {"d": 1, "day": 1, "days": 1, "y": 365, "year": 365, "years": 365}
# (thời hạn thực hiện, gia hạn tối đa) theo ngày, Điều 5 Nghị định 356/2025/NĐ-CP.
DSAR_RULES = {
    "withdraw": (15, 15), "restrict": (15, 15), "object": (15, 15),
    "access": (10, 10), "rectify": (10, 10),
    "delete": (20, 20),
    "protect": (15, 15),
}


def contract_retention_days(contract: dict) -> dict:
    """Nhận hợp đồng ODCS 3.2.0 đã nạp thành dict. Đọc slaProperties có property "retention".
    Trả {element: số ngày}; element thiếu thì dùng khóa "*". Đơn vị theo UNIT_DAYS
    (1 năm = 365 ngày, ghi rõ giả định). Đơn vị lạ thì ném ValueError.
    """
    result = {}
    for prop in contract.get("slaProperties", []):
        if prop.get("property") != "retention":
            continue
        if prop.get("unit") not in UNIT_DAYS:
            raise ValueError("Đơn vị retention không được hỗ trợ")
        days = prop["value"] * UNIT_DAYS[prop["unit"]]
        if days < 0:
            raise ValueError("Retention không được âm")
        result[prop.get("element", "*")] = days
    return result


def retention_plan(assets: list, now: str) -> list:
    """Nhận tài sản [{"id", "kind": "personal" | "breach_record" | "aggregate",
    "created_at", "retention_days" (hoặc None), "legal_hold", "remediated_at" (chỉ breach_record)}]
    và thời điểm now UTC. Trả [{"id", "action", "expires_at"}] sắp theo id, action là:
    - "policy_violation" (expires_at None): personal thiếu retention_days; breach_record thiếu
      retention_days, có retention_days ngắn hơn 5 năm, hoặc chưa có remediated_at.
    - "keep": chưa hết hạn.
    - "retain_legal_hold": đã hết hạn nhưng legal_hold true.
    - "purge": đã hết hạn và không bị giữ.
    Mốc hết hạn = created_at + retention_days, riêng breach_record tính từ remediated_at và
    không sớm hơn remediated_at cùng ngày tháng của 5 năm sau. aggregate thiếu retention thì "keep"
    với expires_at None. expires_at dạng "...Z" hoặc None.
    """
    from datetime import timedelta
    from lib.clock import parse_utc, utc
    current, result = parse_utc(now), []
    for asset in sorted(assets, key=lambda asset: asset["id"]):
        kind, days = asset["kind"], asset.get("retention_days")
        expiry = None
        violation = (kind == "personal" and days is None or kind == "breach_record"
                     and (days is None or days < BREACH_MIN_YEARS * 365 or not asset.get("remediated_at")))
        if days is not None and days < 0:
            violation = True
        if violation:
            action = "policy_violation"
        elif days is None:
            action = "keep"
        else:
            start = parse_utc(asset["remediated_at"] if kind == "breach_record" else asset["created_at"])
            expiry = start + timedelta(days=days)
            if kind == "breach_record":
                try:
                    anniversary = start.replace(year=start.year + BREACH_MIN_YEARS)
                except ValueError:
                    anniversary = start.replace(year=start.year + BREACH_MIN_YEARS, day=28)
                expiry = max(expiry, anniversary)
            action = "keep" if current < expiry else "retain_legal_hold" if asset.get("legal_hold") else "purge"
        result.append({"id": asset["id"], "action": action, "expires_at": utc(expiry) if expiry else None})
    return result


def dsar_deadlines(request_type: str, received_at: str, holidays: list | None = None,
                   extended: bool = False) -> dict:
    """Nhận loại yêu cầu (khóa của DSAR_RULES), mốc nhận UTC, danh sách ngày nghỉ "YYYY-MM-DD"
    và cờ đã gia hạn. Trả {"respond_by", "complete_by"} dạng "...Z":
    - respond_by: cộng 02 ngày làm việc (bỏ thứ Bảy, Chủ nhật và ngày nghỉ), giữ giờ nhận.
    - complete_by: cộng số ngày theo lịch của DSAR_RULES, cộng thêm phần gia hạn nếu extended.
    Loại yêu cầu lạ thì ném ValueError. Ngày tính theo UTC để bài kiểm ổn định.
    """
    from datetime import date, timedelta
    from lib.clock import parse_utc, utc
    if request_type not in DSAR_RULES:
        raise ValueError("Loại yêu cầu không được hỗ trợ")
    received = parse_utc(received_at)
    excluded = {date.fromisoformat(day) for day in holidays or []}
    response, count = received, 0
    while count < 2:
        response += timedelta(days=1)
        if response.weekday() < 5 and response.date() not in excluded:
            count += 1
    days, extension = DSAR_RULES[request_type]
    return {"respond_by": utc(response),
            "complete_by": utc(received + timedelta(days=days + (extension if extended else 0)))}
