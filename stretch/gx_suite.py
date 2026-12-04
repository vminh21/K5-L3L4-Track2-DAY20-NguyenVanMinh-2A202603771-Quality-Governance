from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import os
    os.environ.setdefault("GX_ANALYTICS_ENABLED", "false")
    import great_expectations as gx
    import pandas as pd

    # Preserve original Python types before pandas can coerce nullable integers.
    records = [dict(row, amount_is_integer=type(row.get("amount_vnd")) is int,
                    numeric_amount=row.get("amount_vnd") if type(row.get("amount_vnd")) is int else None)
               for row in rows]
    columns = ["order_id", "source_seq", "customer_id", "status", "numeric_amount", "amount_is_integer"]
    frame = pd.DataFrame(records, columns=columns)
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas(name="orders")
    asset = source.add_dataframe_asset(name="quality_scope")
    batch = asset.add_batch_definition_whole_dataframe(name="whole_scope")
    suite = context.suites.add(gx.ExpectationSuite(name="q03_q05"))
    expectations = [
        gx.expectations.ExpectColumnValuesToNotBeNull(column="customer_id"),
        gx.expectations.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"),
        gx.expectations.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]),
        gx.expectations.ExpectColumnValuesToNotBeNull(column="numeric_amount"),
        gx.expectations.ExpectColumnValuesToBeBetween(column="numeric_amount", min_value=0),
        gx.expectations.ExpectColumnValuesToNotBeNull(column="status"),
        gx.expectations.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)),
        gx.expectations.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),
    ]
    for expectation in expectations:
        suite.add_expectation(expectation)
    validation = context.validation_definitions.add(gx.ValidationDefinition(name="orders_validation", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(gx.Checkpoint(name="orders_checkpoint", validation_definitions=[validation]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
