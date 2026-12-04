from lib.db import STATUSES


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import pandas as pd

    frame = pd.DataFrame(rows)
    # Giữ kiểu gốc ở một cột riêng trước khi ép số, nếu không "240000" dạng chuỗi sẽ lọt.
    frame["amount_is_integer"] = [type(value) is int for value in frame["amount_vnd"]]
    frame["amount_vnd"] = pd.to_numeric(frame["amount_vnd"], errors="coerce")
    expect = gx.expectations
    context = gx.get_context(mode="ephemeral")
    batch = (context.data_sources.add_pandas("orders").add_dataframe_asset("scope")
             .add_batch_definition_whole_dataframe("batch"))
    suite = context.suites.add(gx.ExpectationSuite(name="q03_q05", expectations=[
        expect.ExpectColumnValuesToNotBeNull(column="customer_id"),                      # Q03
        expect.ExpectColumnValuesToMatchRegex(column="customer_id", regex=r"\S"),         # Q03: không chỉ khoảng trắng
        expect.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]),  # Q04
        expect.ExpectColumnValuesToNotBeNull(column="amount_vnd"),
        expect.ExpectColumnValuesToBeBetween(column="amount_vnd", min_value=0),
        expect.ExpectColumnValuesToNotBeNull(column="status"),
        expect.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)),
        expect.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]),   # Q05
    ]))
    definition = context.validation_definitions.add(
        gx.ValidationDefinition(name="q03_q05", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(gx.Checkpoint(name="q03_q05", validation_definitions=[definition]))
    return bool(checkpoint.run(batch_parameters={"dataframe": frame}).success)
