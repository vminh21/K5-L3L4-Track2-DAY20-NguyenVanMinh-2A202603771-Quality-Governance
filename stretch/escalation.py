def validate_raci(change_raci: dict) -> dict:
    """Nhận {vai_trò: "A"|"R"|"C"|"I"}. Trả {"valid": bool, "accountable": tên vai trò A hoặc None}.
    Hợp lệ khi có đúng một A và ít nhất một R.
    """
    accountable = [role for role, value in change_raci.items() if value == "A"]
    valid = (len(accountable) == 1 and "R" in change_raci.values()
             and set(change_raci.values()) <= {"A", "R", "C", "I"})
    return {"valid": valid, "accountable": accountable[0] if valid else None}


def escalation_decision(incident: dict, charter: dict) -> dict:
    """Áp charter cho một sự cố. Trả dict gồm:
    incident_id; decider và exception_approver theo severity; respond_by = detected_at + respond_minutes
    (ISO UTC, hậu tố Z); notify = id consumer đọc ít nhất một cột bị ảnh hưởng, sắp theo id;
    consulted = các vai trò "C" trong change_raci, sắp theo tên;
    evidence = ["results/gate.json", "results/ci/summary.json", "results/lineage/full/events.jsonl"].
    Severity không có trong charter thì báo ValueError.

    Khi bị kẹt, xem Track 5 Ngày 2 (charter) và Ngày 5 (leo thang).
    """
    from datetime import timedelta
    from lib.clock import parse_utc, utc
    rule = next((rule for rule in charter["escalation"] if rule["severity"] == incident["severity"]), None)
    if rule is None:
        raise ValueError("Severity chưa có quy tắc escalation")
    affected = set(incident["columns"])
    return {"incident_id": incident["id"], "decider": rule["decider"],
            "exception_approver": rule["exception_approver"],
            "respond_by": utc(parse_utc(incident["detected_at"]) + timedelta(minutes=rule["respond_minutes"])),
            "notify": sorted(consumer["id"] for consumer in charter["consumers"]
                             if affected.intersection(consumer["columns"])),
            "consulted": sorted(role for role, value in charter["change_raci"].items() if value == "C"),
            "evidence": ["results/gate.json", "results/ci/summary.json", "results/lineage/full/events.jsonl"]}
