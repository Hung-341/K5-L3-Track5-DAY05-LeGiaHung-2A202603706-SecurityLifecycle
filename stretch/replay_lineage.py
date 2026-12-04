import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import NAMESPACE, validate


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    if urlsplit(url).hostname not in ("127.0.0.1", "localhost", "api"):
        raise ValueError("Chỉ phát lại vào Marquez cục bộ")
    rows = read_jsonl(events)
    for event in rows:
        validate(event)  # kiểm hết trước khi gửi, tránh để Marquez nhận nửa lô
    codes = []
    for event in rows:
        request = Request(url, data=canonical(event).encode("utf-8"), method="POST",
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=30) as response:  # mã 4xx, 5xx ném HTTPError, không lẫn với 200/201
            codes.append(response.status)
    base = url.rsplit("/lineage", 1)[0]
    with urlopen(f"{base}/namespaces/{quote(NAMESPACE, safe='')}/jobs", timeout=30) as response:
        jobs = json.load(response).get("jobs", [])
    write_json(out, {
        "url": url, "codes": codes,
        "jobs": sorted(({"name": job["name"], "latest_run_id": (job.get("latestRun") or {}).get("id")}
                        for job in jobs), key=lambda job: job["name"]),
        "event_run_ids": {event["job"]["name"]: event["run"]["runId"] for event in rows},
    })
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
