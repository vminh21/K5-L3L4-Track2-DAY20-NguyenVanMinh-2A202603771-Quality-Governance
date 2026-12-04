from lib.types import BatchAction, RuleResult, RuleSpec


def summarize_rule(rule: RuleSpec, eligible_count: int, bad_ids: list[str]) -> RuleResult:
    """Nhận đặc tả rule, số đơn vị đủ điều kiện và danh sách ID lỗi có thể lặp.
    Trả RuleResult có ID chuẩn hóa, tỷ lệ đạt, outcome, severity và action.
    Mẫu số 0 cho NO_DATA và tỷ lệ None. Báo lỗi nếu số ID lỗi phân biệt vượt mẫu số.
    Q01 có 2/3 đơn vị lỗi, tỷ lệ đạt là 1/3. Q06 có 1/20 đơn vị lỗi vẫn đạt 0,95.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch2 s9–s19 và Ch3 s20–s31.
    """
    ids = sorted(set(bad_ids))
    if eligible_count < 0 or len(ids) > eligible_count:
        raise ValueError("Số đơn vị lỗi không được vượt số đơn vị đủ điều kiện")
    if eligible_count == 0:
        outcome, rate = "NO_DATA", None
        action = "WARN" if rule.severity == "WARN" else "HOLD"
    else:
        good = eligible_count - len(ids)
        rate = good / eligible_count
        outcome = "PASS" if good * 100 >= rule.threshold * eligible_count else "FAIL"
        action = "PASS" if outcome == "PASS" else rule.action
    return RuleResult(rule.rule_id, eligible_count, ids, rate, outcome, rule.severity, action)


def decide_action(results: list[RuleResult]) -> BatchAction:
    """Nhận danh sách RuleResult của cùng lô.
    Trả BatchAction nghiêm trọng nhất theo thứ tự của rule.
    Danh sách rỗng trả PASS.
    Một kết quả WARN và một kết quả QUARANTINE cho action QUARANTINE.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch2 s9–s19 và Ch3 s20–s31.
    """
    levels = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}
    return max((result.action for result in results), key=levels.__getitem__, default="PASS")
