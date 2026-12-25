let
    Source = Csv.Document(
        File.Contents("C:\REPLACE_ME\bank_reporting\output\bank_quarters.csv"),
        [Delimiter=",", Columns=5, Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"bank_id", type text}, {"report_date", type date},
        {"report_year", Int64.Type}, {"report_quarter", Int64.Type},
        {"failure_365", Int64.Type}
    }, "en-US")
in
    Typed
