"""S11: lineage cấp orchestrator. Mô phỏng sự kiện mà provider OpenLineage của Airflow 3 phát ra.

Một DAG run có job tên dag_id, jobType DAG. Mỗi task có job tên "{dag_id}.{task_id}", jobType TASK,
và facet parent trỏ về DAG run (root cũng là DAG run). Nhờ đó Marquez/DataHub nối task với DAG.
Hằng số và hàm kiểm nằm ở stretch/ol_facets.py; runId dùng lib.clock.run_id(batch, job).
"""


from datetime import timedelta

from lib.clock import parse_utc, run_id
from lib.runevent import to_wire
from lib.types import RunContext
from stretch.ol_facets import JOB_TYPE_SCHEMA, NAMESPACE, PARENT_SCHEMA, PRODUCER


def _dataset(name):
    return {"namespace": NAMESPACE, "name": name, "facets": {}}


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
    batch = f"{dag_id}/{logical_date}"
    start = parse_utc(logical_date)
    dag_run = run_id(batch, dag_id)
    dag_ref = {"run": {"runId": dag_run}, "job": {"namespace": NAMESPACE, "name": dag_id}}
    parent = {"_producer": PRODUCER, "_schemaURL": PARENT_SCHEMA, **dag_ref, "root": dag_ref}
    events = []

    def emit(job, event_type, kind, inputs=(), outputs=()):
        event = to_wire(RunContext(run_id(batch, job), job, start + timedelta(seconds=len(events))),
                        event_type, [_dataset(name) for name in inputs],
                        [_dataset(name) for name in outputs])
        event["job"]["facets"]["jobType"] = {
            "_producer": PRODUCER, "_schemaURL": JOB_TYPE_SCHEMA,
            "processingType": "BATCH", "integration": "AIRFLOW", "jobType": kind}
        if kind == "TASK":
            event["run"]["facets"]["parent"] = parent
        events.append(event)

    emit(dag_id, "START", "DAG")
    failed = False
    for task in tasks:
        job = f"{dag_id}.{task['task_id']}"
        emit(job, "START", "TASK", task["inputs"])
        failed = task["task_id"] == failed_task
        # Chỉ COMPLETE mới công bố output, giống quy tắc của CP4.
        emit(job, "FAIL" if failed else "COMPLETE", "TASK", task["inputs"],
             () if failed else task["outputs"])
        if failed:
            break
    emit(dag_id, "FAIL" if failed else "COMPLETE", "DAG")
    return events


def derive_task_graph(events: list) -> list:
    """Nhận danh sách sự kiện do dag_run_events tạo.
    Chỉ xét sự kiện COMPLETE của task (có facet parent). Một cạnh nối task A → task B khi một output
    của A là input của B và cả hai cùng DAG run. Trả [{"upstream", "downstream", "dataset"}]
    với upstream/downstream là tên job, sắp theo (upstream, downstream, dataset).
    """
    done = [(event["run"]["facets"]["parent"]["run"]["runId"], event["job"]["name"], event)
            for event in events
            if event["eventType"] == "COMPLETE" and "parent" in event["run"]["facets"]]
    edges = {(up_job, down_job, out["name"])
             for up_run, up_job, up in done for down_run, down_job, down in done
             if up_run == down_run and up_job != down_job
             for out in up["outputs"]
             if any((out["namespace"], out["name"]) == (item["namespace"], item["name"])
                    for item in down["inputs"])}
    return [{"upstream": up, "downstream": down, "dataset": name} for up, down, name in sorted(edges)]
