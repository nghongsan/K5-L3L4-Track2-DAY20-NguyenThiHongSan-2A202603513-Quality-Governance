"""S13: xuất kết quả chất lượng thành metric Prometheus (Track 5 / Module 6: Prometheus + Grafana).

Job batch không sống đủ lâu để Prometheus scrape, nên mẫu chuẩn là đẩy lên Pushgateway
rồi Prometheus scrape Pushgateway với honor_labels: true. Bài này viết định dạng text exposition
bằng tay để hiểu nó; khi làm thật có thể dùng prometheus-client (CollectorRegistry + push_to_gateway).
"""

from urllib import request as _request
from urllib.parse import urlparse

from lib.clock import parse_utc

ACTION_LEVEL = {"PASS": 0, "WARN": 1, "QUARANTINE": 2, "HOLD": 3}


def render_metrics(rules: list, batch_action: str, finished_at: str) -> str:
    """Nhận kết quả luật [{"rule_id", "dimension", "pass_rate" (0–100 hoặc None), "eligible_count"}],
    hành động của batch (PASS/WARN/QUARANTINE/HOLD) và mốc kết thúc UTC "...Z".
    Trả văn bản text exposition 0.0.4, mỗi họ metric có dòng # HELP và # TYPE gauge:
    - n20_quality_rule_pass_ratio{dimension,rule_id}: pass_rate / 100, làm tròn 4 chữ số.
      Luật có pass_rate None (không có hàng đủ điều kiện) thì bỏ qua, không phát NaN.
    - n20_quality_rule_eligible_rows{dimension,rule_id}: eligible_count (mọi luật).
    - n20_quality_batch_action_level: theo ACTION_LEVEL.
    - n20_quality_last_success_timestamp_seconds: epoch giây của finished_at, chỉ khi batch PASS hoặc WARN.
    Nhãn sắp theo tên; giá trị nhãn thoát \\ thành \\\\, " thành \\" và xuống dòng thành \\n.
    Mẫu trong cùng họ sắp theo rule_id. Văn bản kết thúc bằng một ký tự xuống dòng.
    """
    def escape(value):
        return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")

    def number(value):
        return str(int(value)) if float(value).is_integer() else repr(float(value))

    def sample(name, labels, value):
        text = ",".join(f'{key}="{escape(labels[key])}"' for key in sorted(labels))
        return f"{name}{{{text}}} {number(value)}" if labels else f"{name} {number(value)}"

    def family(name, help_text, samples):
        return [f"# HELP {name} {help_text}", f"# TYPE {name} gauge", *samples]

    if batch_action not in ACTION_LEVEL:
        raise ValueError("Hành động batch lạ")
    ordered = sorted(rules, key=lambda rule: rule["rule_id"])
    labels = lambda rule: {"dimension": rule["dimension"], "rule_id": rule["rule_id"]}
    lines = family("n20_quality_rule_pass_ratio", "Tỷ lệ đạt của luật chất lượng (0 đến 1).",
                   [sample("n20_quality_rule_pass_ratio", labels(rule), round(rule["pass_rate"] / 100, 4))
                    for rule in ordered if rule["pass_rate"] is not None])
    lines += family("n20_quality_rule_eligible_rows", "Số hàng đủ điều kiện của luật.",
                    [sample("n20_quality_rule_eligible_rows", labels(rule), rule["eligible_count"])
                     for rule in ordered])
    lines += family("n20_quality_batch_action_level", "Mức hành động của batch (0 PASS đến 3 HOLD).",
                    [sample("n20_quality_batch_action_level", {}, ACTION_LEVEL[batch_action])])
    if batch_action in ("PASS", "WARN"):
        lines += family("n20_quality_last_success_timestamp_seconds",
                        "Mốc epoch giây của batch thành công gần nhất.",
                        [sample("n20_quality_last_success_timestamp_seconds", {},
                                parse_utc(finished_at).timestamp())])
    return "\n".join(lines) + "\n"


def push_metrics(text: str, gateway_url: str, job: str = "n20_quality") -> int:
    """Tùy chọn, cần Pushgateway (compose profile obs). Gửi PUT {gateway_url}/metrics/job/{job}
    với Content-Type "text/plain; version=0.0.4". Trả mã HTTP. Chỉ chạy với địa chỉ 127.0.0.1.
    """
    if urlparse(gateway_url).hostname != "127.0.0.1":
        raise ValueError("Chỉ đẩy tới địa chỉ 127.0.0.1")
    req = _request.Request(f"{gateway_url.rstrip('/')}/metrics/job/{job}", data=text.encode("utf-8"),
                           method="PUT", headers={"Content-Type": "text/plain; version=0.0.4"})
    with _request.urlopen(req, timeout=10) as response:
        return response.status
