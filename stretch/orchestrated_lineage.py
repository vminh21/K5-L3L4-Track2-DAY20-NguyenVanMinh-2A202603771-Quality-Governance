"""S11: lineage cấp orchestrator. Mô phỏng sự kiện mà provider OpenLineage của Airflow 3 phát ra.

Một DAG run có job tên dag_id, jobType DAG. Mỗi task có job tên "{dag_id}.{task_id}", jobType TASK,
và facet parent trỏ về DAG run (root cũng là DAG run). Nhờ đó Marquez/DataHub nối task với DAG.
Hằng số và hàm kiểm nằm ở stretch/ol_facets.py; runId dùng lib.clock.run_id(batch, job).
"""


def dag_run_events(dag_id: str, logical_date: str, tasks: list, failed_task: str | None = None) -> list:
    """Nhận dag_id, logical_date UTC dạng "...Z", danh sách task theo thứ tự chạy
    [{"task_id", "inputs": [tên dataset], "outputs": [tên dataset]}] và task lỗi (nếu có).
    Trả danh sách RunEvent 2-0-2 theo thứ tự thời gian:
    DAG START, rồi mỗi task START và COMPLETE (task lỗi phát FAIL, các task sau không chạy),
    cuối cùng DAG COMPLETE hoặc FAIL.

    Quy ước:
    - batch = "{dag_id}/{logical_date}"; runId = run_id(batch, tên job).
    - eventTime = logical_date + i giây, i là chỉ số sự kiện trong danh sách (0, 1, 2, ...).
    - job.facets.jobType: processingType "BATCH", integration "AIRFLOW", jobType "DAG" hoặc "TASK".
    - Sự kiện task có run.facets.parent: run.runId và job của DAG, root cũng trỏ về DAG run.
    - Dataset dùng namespace NAMESPACE, facets rỗng. Sự kiện DAG không có inputs/outputs.
    Mọi facet có _producer = PRODUCER và _schemaURL đúng phiên bản. validate_full phải qua.

    Khi bị kẹt, xem docs/STRETCH.md mục S11 và tài liệu Airflow OpenLineage "Job hierarchy".
    """
    from datetime import timedelta
    from lib.clock import parse_utc, run_id
    from lib.runevent import to_wire
    from lib.types import RunContext
    from stretch.ol_facets import NAMESPACE, PRODUCER, PARENT_SCHEMA, JOB_TYPE_SCHEMA
    batch = f"{dag_id}/{logical_date}"
    start, events = parse_utc(logical_date), []
    if failed_task is not None and failed_task not in {task["task_id"] for task in tasks}:
        raise ValueError("Task lỗi không thuộc DAG")
    parent = {"run": {"runId": run_id(batch, dag_id)}, "job": {"namespace": NAMESPACE, "name": dag_id}}
    def emit(job, kind, state, inputs=(), outputs=()):
        context = RunContext(run_id(batch, job), job, start + timedelta(seconds=len(events)))
        refs = lambda names: [{"namespace": NAMESPACE, "name": name, "facets": {}} for name in names]
        event = to_wire(context, state, refs(inputs), refs(outputs) if state == "COMPLETE" else [])
        event["job"]["facets"]["jobType"] = {
            "_producer": PRODUCER, "_schemaURL": JOB_TYPE_SCHEMA,
            "processingType": "BATCH", "integration": "AIRFLOW", "jobType": kind}
        if kind == "TASK":
            event["run"]["facets"]["parent"] = {
                "_producer": PRODUCER, "_schemaURL": PARENT_SCHEMA, **parent, "root": parent}
        events.append(event)
    emit(dag_id, "DAG", "START")
    for task in tasks:
        name = f"{dag_id}.{task['task_id']}"
        emit(name, "TASK", "START", task["inputs"])
        failed = task["task_id"] == failed_task
        emit(name, "TASK", "FAIL" if failed else "COMPLETE", task["inputs"], task["outputs"])
        if failed:
            break
    emit(dag_id, "DAG", "FAIL" if failed_task is not None else "COMPLETE")
    return events


def derive_task_graph(events: list) -> list:
    """Nhận danh sách sự kiện do dag_run_events tạo.
    Chỉ xét sự kiện COMPLETE của task (có facet parent). Một cạnh nối task A → task B khi một output
    của A là input của B và cả hai cùng DAG run. Trả [{"upstream", "downstream", "dataset"}]
    với upstream/downstream là tên job, sắp theo (upstream, downstream, dataset).
    """
    groups = {}
    for event in events:
        parent = event["run"].get("facets", {}).get("parent")
        if event["eventType"] == "COMPLETE" and parent:
            key = (parent["job"]["namespace"], parent["job"]["name"], parent["run"]["runId"])
            groups.setdefault(key, []).append(event)
    edges = set()
    for tasks in groups.values():
        for upstream in tasks:
            outputs = {(ref["namespace"], ref["name"]) for ref in upstream["outputs"]}
            for downstream in tasks:
                if upstream["run"]["runId"] == downstream["run"]["runId"]:
                    continue
                inputs = {(ref["namespace"], ref["name"]) for ref in downstream["inputs"]}
                for _, name in outputs & inputs:
                    edges.add((upstream["job"]["name"], downstream["job"]["name"], name))
    return [dict(zip(("upstream", "downstream", "dataset"), edge)) for edge in sorted(edges)]
