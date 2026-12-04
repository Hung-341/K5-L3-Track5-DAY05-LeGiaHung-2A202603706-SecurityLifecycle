from lib.contracts import contract_columns, contract_primary_key, enum
from lib.types import Contract


def review(document: dict, orders: Contract, customers: Contract) -> list[str]:
    """Nhận document ODCS dự thảo (dict đọc từ YAML) và hai đối tượng Contract chuẩn
    (lib.contracts.load_contract), không phải dict.
    Trả danh sách mã sai lệch, mỗi mã tối đa một lần: PHONE_CLASSIFICATION (nhãn phone khác
    customers), AMOUNT_REQUIRED (required của amount_vnd khác orders), STATUS_ENUM (miền status
    khác orders), PRIMARY_KEY (khóa chính khác orders). Bản nháp không đọc được thành hợp đồng
    được ghi nhận ở run() bằng mã INVALID_DRAFT.
    So cả thuộc tính thiếu và miền enum thiếu giá trị.
    Bản nháp mock có 4 sai lệch, trong đó enum status thiếu 1 giá trị.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    columns = {}
    for item in document["schema"][0]["properties"]:
        columns[item["name"]] = item
    truth, draft_doc = contract_columns(orders), Contract(document, "")

    def domain(column):
        values = enum(column) if column else None
        return None if values is None else set(values)

    checks = [
        ("PHONE_CLASSIFICATION", columns.get("phone", {}).get("classification")
         != contract_columns(customers)["phone"].get("classification")),
        ("AMOUNT_REQUIRED", bool(columns.get("amount_vnd", {}).get("required"))
         != bool(truth["amount_vnd"].get("required"))),
        ("STATUS_ENUM", domain(columns.get("status")) != domain(truth["status"])),
        ("PRIMARY_KEY", contract_primary_key(draft_doc) != contract_primary_key(orders)),
    ]
    return [code for code, wrong in checks if wrong]
