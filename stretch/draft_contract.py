import argparse
import re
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
    sample = [{key: row["after"].get(key) for key in ("order_id", "status", "amount_vnd", "currency")}
              for row in read_jsonl(DATA / "integration/order_events.jsonl")[:50]]
    messages = [
        {"role": "system", "content": "Bạn viết hợp đồng dữ liệu ODCS 3.2.0 dạng YAML. Chỉ trả YAML."},
        {"role": "user", "content": (
            "Từ mẫu các lần nhận sau, viết bản nháp hợp đồng bảng orders với apiVersion, kind, id, "
            "version, schema[0].properties (mỗi cột có name, logicalType, required, primaryKey, enum "
            "nếu có).\n" + canonical(sample))},
    ]
    reply = draft(messages, out)
    match = re.search(r"```(?:ya?ml)?\s*\n(.*?)```", reply, re.DOTALL)
    text = (match.group(1) if match else reply).strip() + "\n"
    write_text(out / "draft.odcs.yaml", text)
    try:
        issues = review(yaml.safe_load(text), load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        issues = ["INVALID_DRAFT"]
    write_json(out / "draft_review.json", {"issues": issues})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
