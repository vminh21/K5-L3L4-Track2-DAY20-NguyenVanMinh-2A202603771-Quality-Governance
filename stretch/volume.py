from datetime import datetime
from fractions import Fraction
from math import isfinite
from numbers import Real
from statistics import mean, stdev


def _nonnegative(value):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value) or value < 0:
        raise ValueError("Giá trị phải là số không âm, hữu hạn")
    return value


def volume_check(baseline: int, observed: int, minimum: float = 0.75) -> dict:
    """Nhận số hàng nền, số quan sát cùng cửa sổ và ngưỡng tối thiểu.
    Trả {"volume_ratio": float hoặc None, "action": "WARN" hoặc "PASS"}.
    Mẫu số 0 cho tỷ lệ None. Báo lỗi với số hàng âm hoặc ngưỡng ngoài đoạn từ 0 đến 1.
    260/1.000 = 0,26, thấp hơn 0,75 nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    _nonnegative(baseline)
    _nonnegative(observed)
    if not 0 <= minimum <= 1:
        raise ValueError("Ngưỡng ngoài [0, 1]")
    ratio = observed / baseline if baseline else None
    return {"volume_ratio": ratio, "action": "WARN" if ratio is not None and ratio < minimum else "PASS"}


def freshness_check(checked_at: str, latest_published_at: str, max_minutes: float = 15) -> dict:
    """Nhận thời điểm kiểm và mốc công bố mới nhất dạng ISO-8601 có múi giờ (chấp nhận hậu tố Z).
    Trả {"age_minutes": float, "action": "WARN" hoặc "PASS"}.
    WARN khi tuổi dữ liệu lớn hơn ngưỡng; đúng bằng ngưỡng vẫn PASS.
    Báo lỗi khi thiếu múi giờ, khi mốc công bố nằm sau thời điểm kiểm, hoặc ngưỡng không dương hay không hữu hạn.
    Kiểm 08:20, mốc mới nhất 08:01 cho 19 phút, lớn hơn 15 nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    if not isinstance(max_minutes, Real) or not isfinite(max_minutes) or max_minutes <= 0:
        raise ValueError("Ngưỡng freshness phải dương và hữu hạn")
    checked, latest = [datetime.fromisoformat(value.replace("Z", "+00:00"))
                       for value in (checked_at, latest_published_at)]
    if checked.utcoffset() is None or latest.utcoffset() is None:
        raise ValueError("Mốc thời gian cần múi giờ")
    age = (checked - latest).total_seconds() / 60
    if age < 0:
        raise ValueError("Không chấp nhận mốc công bố trong tương lai")
    return {"age_minutes": age, "action": "WARN" if age > max_minutes else "PASS"}


def baseline_band(history: list, observed, sensitivity: float = 3, direction: str = "drop") -> dict:
    """Nhận lịch sử cùng khung giờ, giá trị quan sát, hệ số nhạy và hướng theo dõi.
    Kỳ vọng là trung bình lịch sử, độ lệch chuẩn mẫu (n−1), dải là kỳ vọng ± sensitivity·std.
    Trả {"expected", "lower", "upper", "z_score", "action"} với các số làm tròn 2 chữ số.
    direction nhận "drop", "spike" hoặc "both"; WARN khi quan sát ra ngoài dải về phía theo dõi.
    Độ lệch chuẩn 0 cho z_score None và vẫn WARN nếu quan sát khác kỳ vọng theo hướng theo dõi.
    Báo lỗi khi lịch sử dưới 2 điểm, có giá trị âm, không phải số hoặc không hữu hạn (NaN, vô cực),
    sensitivity ≤ 0 hoặc không hữu hạn, direction lạ.
    Lịch sử 940, 984, 1.020 cho dải 861,13–1.101,53; hôm nay 260 nên z ≈ −18,0 và WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    if len(history) < 2 or direction not in {"drop", "spike", "both"}:
        raise ValueError("Cần ít nhất hai mẫu lịch sử và hướng hợp lệ")
    values = [_nonnegative(value) for value in history]
    _nonnegative(observed)
    _nonnegative(sensitivity)
    if sensitivity == 0:
        raise ValueError("Độ nhạy cần lớn hơn 0")
    expected, std = mean(values), stdev(values)
    lower, upper = expected - sensitivity * std, expected + sensitivity * std
    warn = (direction in {"drop", "both"} and observed < lower
            or direction in {"spike", "both"} and observed > upper)
    return {"expected": round(expected, 2), "lower": round(lower, 2), "upper": round(upper, 2),
            "z_score": round((observed - expected) / std, 2) if std else None,
            "action": "WARN" if warn else "PASS"}


def distribution_check(history: list, observed: dict, value: str = "paid", sensitivity: float = 3) -> dict:
    """Nhận lịch sử số hàng theo trạng thái của từng lô (kết quả GROUP BY status) và lô quan sát.
    Tính tỷ trọng của trạng thái value trong mỗi lô rồi so bằng baseline_band(direction="both").
    Trả {"share", "expected", "lower", "upper", "z_score", "action"}.
    Báo lỗi khi một lô có tổng 0, khi số hàng âm hoặc không phải số.
    Ba lô trước có paid 22 %, 23 %, 21 %; lô thứ tư còn 4 % nên WARN.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    def share(batch):
        counts = {key: _nonnegative(count) for key, count in batch.items()}
        total = sum(counts.values())
        if total == 0:
            raise ValueError("Lô rỗng không có tỷ trọng")
        return counts.get(value, 0) / total
    observed_share = share(observed)
    band = baseline_band([share(batch) for batch in history], observed_share, sensitivity, "both")
    return {"share": observed_share, **band}


def slo_check(good: int, total: int, target: float = 0.99) -> dict:
    """Nhận số lượt tốt, tổng số lượt và mục tiêu SLO trong khoảng (0, 1).
    Trả {"sli": float hoặc None, "budget_remaining": float hoặc None, "action": "PASS" hoặc "WARN"}.
    budget_remaining = 1 − bad/((1 − target)·total), có thể âm. Tổng 0 cho None và PASS.
    So tại đúng biên bằng Fraction. Báo lỗi khi good > total, khi số âm, khi target ngoài (0, 1).
    199/200 = 0,995 ≥ 0,99 nên PASS với budget_remaining 0,5.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch5 s45–s58.
    """
    if type(good) is not int or type(total) is not int or not 0 <= good <= total:
        raise ValueError("Số lượt tốt và tổng phải là số nguyên không âm, good ≤ total")
    if not 0 < target < 1:
        raise ValueError("Mục tiêu phải nằm trong (0, 1)")
    if total == 0:
        return {"sli": None, "budget_remaining": None, "action": "PASS"}
    goal = Fraction(str(target))
    sli = Fraction(good, total)
    budget = 1 - Fraction(total - good, total) / (1 - goal)
    return {"sli": float(sli), "budget_remaining": float(budget),
            "action": "PASS" if sli >= goal else "WARN"}
