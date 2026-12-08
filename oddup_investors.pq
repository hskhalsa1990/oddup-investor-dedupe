// Power Query (M) for the table "Investors".
// Paste into Power BI Desktop: Home > Transform data > New Source > Blank Query >
// Advanced Editor, then rename the query to Investors.
// Needs two parameters (Home > Manage Parameters): ResultPath and DecisionsPath (text).
let
    Source = Csv.Document(File.Contents(ResultPath),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"id", type text},
        {"name", type text},
        {"type", type text},
        {"root", type text},
        {"cluster_id", type text},
        {"cluster_size", Int64.Type},
        {"confidence", type number},
        {"reason", type text}
    })
in
    Typed
