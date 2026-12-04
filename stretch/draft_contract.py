import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    import re
    out = Path(out)
    fields = ("status", "amount_vnd", "currency")
    receipts = read_jsonl(DATA / "integration/order_events.jsonl")[:50]
    samples = [{key: row.get("after", {}).get(key) for key in fields} for row in receipts]
    messages = [{"role": "system", "content": "Draft an ODCS 3.2.0 YAML contract. Return YAML only. "
                 "Mark phone restricted; require integer amount_vnd; include all order statuses and the order_id primary key."},
                {"role": "user", "content": "Use these synthetic business fields; do not invent personal data: " + canonical(samples)}]
    reply = draft(messages, out)
    fenced = re.fullmatch(r"\s*```(?:yaml|yml)?\s*\n(.*?)\n```\s*", reply, re.DOTALL | re.IGNORECASE)
    text = fenced.group(1) if fenced else reply
    write_text(out / "stretch/draft.odcs.yaml", text)
    try:
        document = yaml.safe_load(text)
        if not isinstance(document, dict) or document.get("kind") != "DataContract":
            raise ValueError("Bản nháp không phải hợp đồng")
        issues = review(document, load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, KeyError, TypeError, ValueError, IndexError, AttributeError):
        issues = ["INVALID_DRAFT"]
    write_json(out / "stretch/draft_review.json", {"issues": issues})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
