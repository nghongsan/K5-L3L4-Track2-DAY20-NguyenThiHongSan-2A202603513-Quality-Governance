from datetime import timedelta

from lib.clock import parse_utc, utc


def validate_raci(change_raci: dict) -> dict:
    """Nhận {vai_trò: "A"|"R"|"C"|"I"}. Trả {"valid": bool, "accountable": tên vai trò A hoặc None}.
    Hợp lệ khi có đúng một A và ít nhất một R.
    """
    owners = [role for role, letter in change_raci.items() if letter == "A"]
    responsible = [role for role, letter in change_raci.items() if letter == "R"]
    valid = len(owners) == 1 and bool(responsible)
    return {"valid": valid, "accountable": owners[0] if len(owners) == 1 else None}


def escalation_decision(incident: dict, charter: dict) -> dict:
    """Áp charter cho một sự cố. Trả dict gồm:
    incident_id; decider và exception_approver theo severity; respond_by = detected_at + respond_minutes
    (ISO UTC, hậu tố Z); notify = id consumer đọc ít nhất một cột bị ảnh hưởng, sắp theo id;
    consulted = các vai trò "C" trong change_raci, sắp theo tên;
    evidence = ["results/gate.json", "results/ci/summary.json", "results/lineage/full/events.jsonl"].
    Severity không có trong charter thì báo ValueError.

    Khi bị kẹt, xem Track 5 Ngày 2 (charter) và Ngày 5 (leo thang).
    """
    level = next((row for row in charter["escalation"] if row["severity"] == incident["severity"]), None)
    if level is None:
        raise ValueError(f"Severity không có trong charter: {incident['severity']!r}")
    affected = set(incident["columns"])
    return {
        "incident_id": incident["id"],
        "decider": level["decider"],
        "exception_approver": level["exception_approver"],
        "respond_by": utc(parse_utc(incident["detected_at"]) + timedelta(minutes=level["respond_minutes"])),
        "notify": sorted(row["id"] for row in charter["consumers"] if affected & set(row["columns"])),
        "consulted": sorted(role for role, letter in charter["change_raci"].items() if letter == "C"),
        "evidence": ["results/gate.json", "results/ci/summary.json",
                     "results/lineage/full/events.jsonl"],
    }
