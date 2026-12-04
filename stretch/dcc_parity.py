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
    def find_cli():
        configured = os.environ.get("LAB_DCC_BIN")
        found = configured if configured and Path(configured).is_file() else shutil.which("datacontract")
        if found:
            return [found]
        if shutil.which("uv"):
            return ["uv", "tool", "run", "--python", "3.12", "--from",
                    "datacontract-cli[duckdb]==1.2.12", "datacontract"]
        raise RuntimeError("Thiếu datacontract-cli: đặt LAB_DCC_BIN hoặc cài uv (xem docs/STRETCH.md, S2)")

    cli = find_cli()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    fixture = FIXTURES / "cp3"
    rows = read_jsonl(fixture / "orders_v2.jsonl")
    base = CONTRACTS / "orders.odcs.yaml"
    core = {name: result for name, result in ci_matrix(out / "core").items()}
    candidates = {"minor_rename": "minor_rename", "major_unapproved": "major", "major_approved": "major"}
    report = []
    with TemporaryDirectory() as tmp:
        for case, candidate in candidates.items():
            work = Path(tmp) / case
            work.mkdir()
            document = read_yaml(fixture / f"{candidate}.odcs.yaml")
            names = [column["name"] for column in document["schema"][0]["properties"]]
            database = work / "lab.duckdb"
            con = duckdb.connect()
            con.execute(f"ATTACH '{database}' AS lab (STORAGE_VERSION 'v1.4.0')")
            con.execute("CREATE TABLE lab.main.orders (order_id VARCHAR, customer_id VARCHAR, "
                        "order_status VARCHAR, status VARCHAR, amount_vnd BIGINT, currency VARCHAR)")
            for row in rows:
                con.execute("INSERT INTO lab.main.orders (order_id, customer_id, order_status, status, "
                            "amount_vnd, currency) VALUES (?, ?, ?, ?, ?, ?)",
                            [row["order_id"], row["customer_id"], row.get("order_status"),
                             row.get("status"), row["amount_vnd"], row["currency"]])
            con.close()
            document["servers"] = [{"server": "lab", "type": "duckdb", "database": str(database)}]
            proposed = work / "candidate.odcs.yaml"
            proposed.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
                                encoding="utf-8")
            breaking = subprocess.run([*cli, "breaking", str(base), str(proposed)],
                                      capture_output=True, text=True)
            junit = out / f"dcc_{case}.xml"
            ci = subprocess.run([*cli, "ci", "--server", "lab", "--output-format", "junit",
                                 "--output", str(junit), str(proposed)], capture_output=True, text=True)
            report.append({
                "case": case, "core": core[case].decision, "core_reason": core[case].reason,
                "breaking_exit": breaking.returncode, "ci_exit": ci.returncode,
                "breaking_output": breaking.stdout.strip()[-400:], "junit": junit.name,
            })
    explanation = (
        "datacontract-cli so cấu trúc và schema của hợp đồng (breaking) rồi kiểm dữ liệu theo schema (ci). "
        "Nó không biết registry phê duyệt, SHA-256 của candidate, ownership hay migration, nên hai ca "
        "major đều bị `breaking` báo phá tương thích (mã 1) và `ci` đạt (mã 0) vì dữ liệu khớp schema, trong khi "
        "cổng core chặn ca thiếu phê duyệt (MISSING_CONSUMER_APPROVAL) và cho qua ca đủ phê duyệt, "
        "migration và fixture (MIGRATION_VERIFIED). "
        "Vì vậy kết quả CLI là tín hiệu bổ sung, còn quyết định công bố vẫn thuộc cổng phê duyệt."
    )
    write_json(out / "dcc_parity.json", {"cases": report, "explanation": explanation})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
