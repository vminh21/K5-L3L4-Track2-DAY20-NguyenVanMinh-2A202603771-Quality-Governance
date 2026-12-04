# Phần mở rộng

Đã triển khai các điểm vào S1–S14 dưới đây. Cách kiểm và tính điểm ở [STRETCH](../docs/STRETCH.md).
Chạy ở chế độ `LLM_MODE=mock`; mọi ví dụ dùng fixture tổng hợp, không cần API key.
Bonus do giảng viên xác nhận, tối đa +10; `evaluate.py` chỉ tính D tối đa 85.

| Mã | Lệnh hoặc điểm vào | Bằng chứng |
|---|---|---|
| S1 | `uv sync --locked --extra gx`, sau đó `python -m pytest tests/stretch/test_s1_gx.py` | GX Checkpoint so với Q03–Q05 |
| S2 | `python stretch/dcc_parity.py` | `results/stretch/dcc_parity.json` và ba tệp JUnit |
| S3 | `opa test policy/`, sau đó `python -m pytest tests/stretch/test_s3_opa_parity.py` | Quyết định Rego khớp PDP Python |
| S4 | `python run.py up`, `python stretch/replay_lineage.py`, `python run.py down` | `results/stretch/marquez_jobs.json` |
| S5 | `python stretch/draft_contract.py` | Báo cáo bốn lỗi và log chi phí chế độ mock |
| S6 | `volume.volume_check`, `freshness_check`, `baseline_band`, `distribution_check`, `slo_check` | Năm tín hiệu quan sát Ch5: volume, freshness, dải nền, phân phối và SLO |
| S7 | `training_gate.check_training` | ID feature đến sau giờ dự báo và đơn trùng split |
| S8 | `python stretch/erasure.py` | Kế hoạch xoá theo tài sản dẫn xuất |
| S9 | `unit_drift.classify_unit_change`, `unit_drift.unit_drift_check` | Đổi đơn vị major và tỷ lệ trung vị |
| S10 | `escalation.validate_raci`, `escalation.escalation_decision` | Một A, người quyết định và hạn phản hồi |
| S11 | `orchestrated_lineage.dag_run_events`, `derive_task_graph` | Sự kiện DAG/task có ParentRunFacet và đồ thị task |
| S12 | `training_lineage.training_run_record`, `training_event`, `log_to_mlflow` | Tag `lineage.*`, dataset input và facet `mlflow` |
| S13 | `quality_metrics.render_metrics`, `push_metrics` | Text exposition Prometheus, tùy chọn Pushgateway |
| S14 | `retention.contract_retention_days`, `retention_plan`, `dsar_deadlines` | Kế hoạch retention và hạn DSAR |

`ol_facets.py` là helper có sẵn để kiểm facet parent và jobType theo schema đã vendor.

## Tái tạo bằng chứng

Core: `docker compose run --rm lab python run.py all`.
Các test offline: `docker compose run --rm lab python -m pytest tests/stretch -q -rs -m 'not docker and not live'`.
S2 chạy bằng `docker compose run --rm lab python stretch/dcc_parity.py`; lưu ba JUnit riêng cạnh `dcc_parity.json`.
S3: `docker compose run --rm lab opa test policy/` và test parity 20 input trong pytest.
S5: `docker compose run --rm -e LLM_MODE=mock lab python stretch/draft_contract.py`.
S8: `docker compose run --rm lab python stretch/erasure.py`.

S4 cần Marquez: `.venv/bin/python run.py up`, rồi
`docker compose run --rm lab python stretch/replay_lineage.py --url http://api:5000/api/v1/lineage`.
Sau đó chạy toàn bộ test, gồm cả S2 và S4:
`docker compose run --rm lab python -m pytest tests -q -rs --junitxml=results/stretch/public-tests.xml`.
Khi xong dọn đúng project của lab bằng `.venv/bin/python run.py down`.

Khối sau sinh các bằng chứng mô phỏng bổ sung từ fixture, không sửa kết quả bằng tay:

```sh
docker compose run --rm -T lab python - <<'PY'
from lib.fixtures import cp2
from lib.io import read_json, write_json, write_text
from lib.paths import FIXTURES, RESULTS
from stretch.gx_suite import check
from stretch.volume import volume_check, freshness_check, baseline_band, distribution_check, slo_check
from stretch.training_gate import check_training
from stretch.unit_drift import classify_unit_change, unit_drift_check
from stretch.escalation import validate_raci, escalation_decision
from stretch.orchestrated_lineage import dag_run_events, derive_task_graph
from stretch.training_lineage import training_run_record, training_event
from stretch.quality_metrics import render_metrics
from stretch.retention import contract_retention_days, retention_plan, dsar_deadlines

out = RESULTS / "stretch"
raw, _ = cp2("replay")
row = raw[0]["after"] | {"source_seq": raw[0]["source"]["source_seq"]}
write_json(out / "gx_parity.json", {"valid": check([row]), "duplicate": check([row, row]),
    "invalid": check([row | {"customer_id": " ", "amount_vnd": -1, "status": "invalid"}])})
signals = read_json(FIXTURES / "s6/signals.json")
fresh, band, distribution, slo = [signals[k] for k in ("freshness", "volume", "distribution", "slo")]
write_json(out / "volume.json", {
    "volume": volume_check(1000, band["observed"]),
    "freshness": freshness_check(fresh["checked_at"], fresh["latest_published_at"]),
    "baseline": baseline_band(band["history"], band["observed"]),
    "distribution": distribution_check(distribution["history"], distribution["observed"]),
    "slo": slo_check(slo["good"], slo["total"], slo["target"])})
training = [{"order_id": event["after"]["order_id"], "feature_id": event["ingest_id"],
    "prediction_at": event["after"]["event_at"], "available_at": event["ingest_ts"],
    "split": split} for event, split in zip(raw, ("train", "test"))]
write_json(out / "training_gate.json", check_training(training))
units = read_json(FIXTURES / "s9/contracts.json")
write_json(out / "unit_drift.json", {"contract": classify_unit_change(units["base"], units["candidate"]),
    "runtime": unit_drift_check(units["baseline_values"], units["observed_values"])})
charter = read_json(FIXTURES / "s10/charter.json")
write_json(out / "escalation.json", {"raci": validate_raci(charter["change_raci"]),
    "incident": escalation_decision(charter["incident"], charter)})
dag = read_json(FIXTURES / "s11/dag.json")
events = dag_run_events(dag["dag_id"], dag["logical_date"], dag["tasks"])
write_json(out / "orchestrated_lineage.json", {"events": events, "graph": derive_task_graph(events),
    "failed_events": dag_run_events(dag["dag_id"], dag["logical_date"], dag["tasks"], "publish_gold")})
model = read_json(FIXTURES / "s12/training.json")
record = training_run_record(model["gate_publish"], model["snapshot"], model["params"])
write_json(out / "training_lineage.json", {"record": record,
    "hold": training_run_record(model["gate_hold"], model["snapshot"], model["params"]),
    "event": training_event(record, "fixture-run", "n20_cancel", "2026-12-04T02:00:00Z")})
quality = read_json(FIXTURES / "s13/quality.json")
write_text(out / "quality.prom", render_metrics(quality["rules"], "WARN", quality["finished_at"]))
retention = read_json(FIXTURES / "s14/retention.json")
write_json(out / "retention.json", {"days": contract_retention_days(retention["contract"]),
    "plan": retention_plan(retention["assets"], retention["now"]),
    "delete_request": dsar_deadlines("delete", "2026-12-30T09:00:00Z", retention["holidays"])})
PY
```

S11 mô phỏng DAG/task bằng schema OpenLineage; S12 có test round-trip MLflow sqlite thật;
S13 được parser Prometheus đọc lại. Airflow server và Pushgateway là các tích hợp tùy chọn,
không được coi là đã chạy chỉ vì các phép kiểm offline đạt.
S14 dùng đơn vị năm=365 ngày trong ODCS, nhưng bảo vệ mốc tròn 5 năm của hồ sơ sự cố;
hạn thực hiện DSAR theo ngày lịch, phản hồi bỏ cuối tuần và ngày nghỉ theo đầu vào.
