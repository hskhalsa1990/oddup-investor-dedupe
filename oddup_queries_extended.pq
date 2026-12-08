// Extended Power Query (M) for Oddup. Each block is a separate query: Home > Transform data >
// New source > Blank query > Advanced Editor. "Investors" is the query from oddup_investors.pq.
// Inside Table.Group, "_" is the sub-table of each group, so columns are read as _[column].

// ---- Query "GroupSummary": one row per duplicate group ----
let
    Source = Investors,
    Multi = Table.SelectRows(Source, each [cluster_size] > 1),
    Grouped = Table.Group(Multi, {"cluster_id"}, {
        {"Members", each Table.RowCount(_), Int64.Type},
        {"Canonical", each try Table.SelectRows(_, each [root] = "")[name]{0} otherwise "", type text},
        {"Confidence", each List.Max(_[confidence]), type number},
        {"Names", each Text.Combine(List.Sort(_[name]), " | "), type text}
    })
in
    Grouped

// ---- Query "InvestorsWithBand": adds a confidence band column ----
let
    Source = Investors,
    Banded = Table.AddColumn(Source, "Confidence Band", each
        if [cluster_size] <= 1 then "single"
        else if [confidence] = null then "unknown"
        else if [confidence] >= 0.95 then "high"
        else if [confidence] >= 0.9 then "medium"
        else "low", type text),
    Trimmed = Table.TransformColumns(Banded, {{"name", Text.Trim, type text}})
in
    Trimmed

// ---- Query "TypeCounts": names and duplicate rows per source type ----
let
    Source = Investors,
    ByType = Table.Group(Source, {"type"}, {
        {"Names", each Table.RowCount(_), Int64.Type},
        {"Duplicates", each Table.RowCount(Table.SelectRows(_, each [cluster_size] > 1)), Int64.Type}
    }),
    Sorted = Table.Sort(ByType, {{"Names", Order.Descending}})
in
    Sorted
