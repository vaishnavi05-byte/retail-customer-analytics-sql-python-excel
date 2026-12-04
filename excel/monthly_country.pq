// Excel Power Query: set CsvPath to the freshly generated monthly_country.csv.
// Load into a staging sheet first. See docs/excel-guide.md before replacing Inputs.
let
    CsvPath = "C:\\your-project\\data\\processed\\monthly_country.csv",
    Source = Csv.Document(File.Contents(CsvPath),[Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source,[PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers,{{"month",type text},{"country",type text},
        {"sales_pence",Int64.Type},{"credit_pence",Int64.Type},{"net_pence",Int64.Type},
        {"sale_invoices",Int64.Type},{"credit_invoices",Int64.Type}}),
    Sales = Table.AddColumn(Typed,"Sales GBP",each [sales_pence]/100,type number),
    Credits = Table.AddColumn(Sales,"Credits GBP",each [credit_pence]/100,type number),
    Net = Table.AddColumn(Credits,"Net GBP",each [net_pence]/100,type number),
    Selected = Table.SelectColumns(Net,{"month","country","Sales GBP","Credits GBP","Net GBP","sale_invoices","credit_invoices"}),
    Renamed = Table.RenameColumns(Selected,{{"month","Month"},{"country","Country"},{"sale_invoices","Sale invoices"},{"credit_invoices","Credit invoices"}})
in
    Renamed
