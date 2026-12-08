// Power Query (M) for the table "Decisions" (the CSV from "ਫ਼ੈਸਲੇ CSV ਵਜੋਂ ਡਾਊਨਲੋਡ ਕਰੋ").
// Create it the same way as Investors, with the DecisionsPath parameter.
let
    Source = Csv.Document(File.Contents(DecisionsPath),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"id_a", type text},
        {"id_b", type text},
        {"decision", type text}
    })
in
    Typed
