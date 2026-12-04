import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    from copy import deepcopy
    from lib.contracts import contract_columns, load_contract, logical_type
    from lib.io import canonical
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    binary = shutil.which("datacontract")
    if binary:
        cli = [binary]
    elif shutil.which("uv"):
        cli = ["uv", "tool", "run", "--from", "datacontract-cli[duckdb]==1.2.12", "datacontract"]
    else:
        raise RuntimeError("Cần datacontract-cli 1.2.12 hoặc uv trong PATH")
    core = ci_matrix(out / "core")
    rows = read_jsonl(FIXTURES / "cp3/orders_v2.jsonl")
    cases = []
    with TemporaryDirectory(prefix="dcc-", dir=out) as temporary:
        scratch = Path(temporary)
        for name, result in core.items():
            candidate = FIXTURES / ("cp3/minor_rename.odcs.yaml" if name == "minor_rename" else "cp3/major.odcs.yaml")
            contract = load_contract(candidate)
            database = scratch / f"{name}.duckdb"
            columns = contract_columns(contract)
            projection = ", ".join(
                f"try_cast(json_extract_string(value, '$.{field}') AS {logical_type(column)}) AS \"{field}\""
                for field, column in columns.items())
            con = duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0"})
            try:
                con.execute(f"CREATE TABLE orders AS SELECT {projection} FROM json_each(?::JSON)", [canonical(rows)])
            finally:
                con.close()
            document = deepcopy(contract.document)
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": str(database)}]
            path = scratch / f"{name}.yaml"
            path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            breaking = subprocess.run(cli + ["breaking", str(CONTRACTS / "orders.odcs.yaml"), str(candidate)],
                                      capture_output=True, text=True, timeout=120)
            junit = out / f"{name}.xml"
            schema = SCHEMAS / "odcs-3.2.0.json"
            tested = subprocess.run(cli + ["ci", str(path), "--server", "lab", "--json-schema", str(schema),
                                            "--output-format", "junit", "--output", str(junit)],
                                    capture_output=True, text=True, timeout=120)
            if not junit.is_file():
                raise RuntimeError(f"DCC không tạo JUnit cho {name}: {tested.stderr[-1000:]}")
            cases.append({"case": name, "core": result.decision, "core_reason": result.reason,
                          "breaking_exit": breaking.returncode, "ci_exit": tested.returncode,
                          "junit": junit.name})
    write_json(out / "dcc_parity.json", {"cases": cases, "explanation":
        "DCC checks schema compatibility and fixture data; the core gate additionally requires trusted "
        "consumer approvals bound to the candidate SHA-256 and a verified migration. "
        "Thus a schema-valid major without approvals still BLOCKs in core."})
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
