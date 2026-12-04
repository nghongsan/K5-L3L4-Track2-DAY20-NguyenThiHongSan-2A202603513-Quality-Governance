from itertools import count

from lib.db import STATUSES

_ids = count(1)


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import great_expectations.expectations as gxe
    import pandas as pd

    columns = ["order_id", "source_seq", "customer_id", "status", "amount_vnd"]
    frame = pd.DataFrame([{name: row.get(name) for name in columns} for row in rows], columns=columns,
                         dtype=object)
    suffix = next(_ids)
    context = gx.get_context(mode="ephemeral")
    asset = context.data_sources.add_pandas(f"rows-{suffix}").add_dataframe_asset("orders")
    batch = asset.add_batch_definition_whole_dataframe("whole")
    suite = context.suites.add(gx.ExpectationSuite(name=f"q03_q05-{suffix}"))
    for expectation in (
        # Q03: customer_id không NULL và không chỉ gồm ký tự trắng.
        gxe.ExpectColumnValuesToNotBeNull(column="customer_id"),
        gxe.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"),
        # Q04: số tiền nguyên không âm (đúng kiểu gốc) và status trong miền hợp đồng.
        gxe.ExpectColumnValuesToNotBeNull(column="amount_vnd"),
        gxe.ExpectColumnValuesToMatchRegex(column="amount_vnd", regex=r"^[0-9]+$"),
        gxe.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)),
        gxe.ExpectColumnValuesToNotBeNull(column="status"),
        # Q05: khóa ghép (order_id, source_seq) là duy nhất.
        gxe.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),
    ):
        suite.add_expectation(expectation)
    definition = context.validation_definitions.add(
        gx.ValidationDefinition(name=f"validation-{suffix}", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(
        gx.Checkpoint(name=f"checkpoint-{suffix}", validation_definitions=[definition]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
