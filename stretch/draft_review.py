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
    def columns(doc):
        props = doc["schema"][0]["properties"]
        if not isinstance(props, list) or not all(isinstance(p, dict) and "name" in p for p in props):
            raise ValueError("properties không đúng cấu trúc ODCS")
        return {p["name"]: p for p in props}

    def key(cols):
        return tuple(name for name, col in sorted(
            cols.items(), key=lambda item: item[1].get("primaryKeyPosition", 0)) if col.get("primaryKey"))

    def domain(col):
        values = enum(col)
        return None if values is None else sorted(
            item["value"] if isinstance(item, dict) else item for item in values)

    if not isinstance(document, dict):
        raise ValueError("Bản nháp không phải object")
    draft = columns(document)
    standard, people = contract_columns(orders), contract_columns(customers)
    issues = []
    if draft.get("phone", {}).get("classification") != people["phone"].get("classification"):
        issues.append("PHONE_CLASSIFICATION")
    if bool(draft.get("amount_vnd", {}).get("required")) != bool(standard["amount_vnd"].get("required")):
        issues.append("AMOUNT_REQUIRED")
    if domain(draft.get("status", {})) != domain(standard["status"]):
        issues.append("STATUS_ENUM")
    if key(draft) != contract_primary_key(orders):
        issues.append("PRIMARY_KEY")
    return issues
