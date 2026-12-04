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
    receipts = read_jsonl(DATA / "integration/order_events.jsonl")[:50]
    # Chỉ gửi tên trường và kiểu giá trị: mô hình không cần thấy khách hàng hay ghi chú giao hàng.
    shapes = sorted({canonical({key: type(value).__name__ for key, value in row["after"].items()})
                     for row in receipts if isinstance(row, dict) and isinstance(row.get("after"), dict)})
    messages = [
        {"role": "system", "content": "Bạn soạn hợp đồng dữ liệu ODCS v3.2.0. Chỉ trả YAML, không giải thích."},
        {"role": "user", "content": (
            "Soạn hợp đồng cho bảng orders. Cấu trúc: apiVersion, kind: DataContract, id, version, "
            "schema là danh sách một object có name và properties; mỗi property có name, logicalType, "
            "required, primaryKey, enum dạng [{value: ...}] và classification khi cần.\n"
            "Các dạng bản ghi quan sát được (tên trường và kiểu):\n" + "\n".join(shapes))},
    ]
    reply = draft(messages, out)
    text = reply.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        document = yaml.safe_load(text)
        issues = review(document, load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, KeyError, IndexError, TypeError, AttributeError):
        issues = ["INVALID_DRAFT"]  # bản nháp hỏng là một phát hiện, không phải lý do để dừng chương trình
    write_text(out / "stretch/orders_draft.odcs.yaml", reply)
    write_json(out / "stretch/draft_review.json", {"sampled_receipts": len(receipts), "issues": issues})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
