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


DCC = "datacontract-cli[duckdb]==1.2.12"
EXPLANATION = (
    "breaking chỉ so cấu trúc hai tệp hợp đồng, ci chỉ kiểm dữ liệu trên server có khớp schema candidate hay không. "
    "Cả hai đều không biết version đã tăng đủ mức chưa và consumer nào đã duyệt. Vì vậy hai ca major cho cùng "
    "kết quả DCC nhưng core chặn ca thiếu phê duyệt, còn ca minor_rename có dữ liệu khớp schema mới nên ci vẫn đạt "
    "dù core chặn vì chưa tăng major.")


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    if shutil.which("datacontract"):
        cli = ["datacontract"]
    elif shutil.which("uv"):
        cli = ["uv", "tool", "run", "--python", "3.12", "--from", DCC, "datacontract"]
    else:
        raise RuntimeError("Thiếu datacontract-cli: cài uv hoặc đưa lệnh datacontract vào PATH")
    env = os.environ | {"PYTHONUTF8": "1", "NO_COLOR": "1"}
    base = CONTRACTS / "orders.odcs.yaml"
    rows = read_jsonl(FIXTURES / "cp3/orders_v2.jsonl")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cases = []
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        core = ci_matrix(tmp / "core")
        for case, candidate in (("minor_rename", "minor_rename"), ("major_unapproved", "major"),
                                ("major_approved", "major")):
            proposed = FIXTURES / f"cp3/{candidate}.odcs.yaml"
            breaking = subprocess.run([*cli, "breaking", str(base), str(proposed)],
                                      capture_output=True, text=True, encoding="utf-8", env=env)
            # DCC đọc dữ liệu qua server "lab", nên nạp fixture vào một tệp DuckDB riêng cho từng ca.
            database = tmp / f"{case}.duckdb"
            document = read_yaml(proposed)
            columns = {col["name"]: "BIGINT" if col["logicalType"] == "integer" else "VARCHAR"
                       for col in document["schema"][0]["properties"]}
            with duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0"}) as con:
                con.execute("CREATE TABLE orders (%s)" % ", ".join(
                    f'"{name}" {kind}' for name, kind in columns.items()))
                con.executemany("INSERT INTO orders VALUES (%s)" % ", ".join("?" * len(columns)),
                                [[row.get(name) for name in columns] for row in rows])
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": database.as_posix()}]
            contract = tmp / f"{case}.odcs.yaml"
            contract.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
            junit = out / f"dcc_{case}.xml"
            ci = subprocess.run([*cli, "ci", str(contract), "--server", "lab", "--output", str(junit),
                                 "--output-format", "junit"],
                                capture_output=True, text=True, encoding="utf-8", env=env)
            cases.append({"case": case, "core": core[case].decision, "core_reason": core[case].reason,
                          "breaking_exit": breaking.returncode, "ci_exit": ci.returncode,
                          "junit": junit.name if junit.is_file() else None})
    write_json(out / "dcc_parity.json", {"cases": cases, "explanation": EXPLANATION})
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
