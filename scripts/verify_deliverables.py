"""Read-only verification of the saved workbook, notebook and source evidence."""
import json
from pathlib import Path
import re
import zipfile
from xml.etree import ElementTree as ET
import openpyxl
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
m=json.loads((ROOT/'reports/metrics.json').read_text())
file=ROOT/'excel/Retail_Customer_Analytics.xlsx'
wb=openpyxl.load_workbook(file,data_only=True)
formula=openpyxl.load_workbook(file,data_only=False)
assert wb.sheetnames==['Overview','Monthly','Customers','Cohorts','Inputs']
for address,expected in [('A7',m['gross_sales_pence']/100),('C7',m['credit_value_pence']/100),('E7',m['net_sales_pence']/100)]:
    assert abs(wb['Overview'][address].value-expected)<.011, address
assert formula['Overview']['A7'].value=='=SUM(Monthly!B6:B17)'
assert len(formula['Overview']._charts)==1
assert len(formula['Overview'].data_validations.dataValidation)==1
assert formula['Inputs'].freeze_panes=='A6'
assert formula['Customers'].freeze_panes=='A9'
assert 'CustomerValue' in formula['Customers'].tables
assert 'MonthlyCountry' in formula['Inputs'].tables
assert wb['Cohorts']['D18'].value is None  # November cohort future month
assert wb['Cohorts']['C18'].value==1
for sheet in wb:
    for row in sheet:
        for cell in row:
            assert cell.data_type!='e', f'{sheet.title}!{cell.coordinate}: {cell.value}'
    assert sheet.sheet_view.showGridLines is False
sql=pd.read_csv(ROOT/'data/processed/monthly_growth.csv')
for n,row in enumerate(sql.itertuples(),6):
    assert abs(wb['Monthly'][f'D{n}'].value-row.net_pence/100)<.011
nb=json.loads((ROOT/'notebooks/retail_analysis.ipynb').read_text(encoding='utf-8'))
code=[c for c in nb['cells'] if c['cell_type']=='code']
assert len(code)==8
assert all(c['execution_count'] and c['outputs'] for c in code)
assert all(o['output_type']!='error' for c in code for o in c['outputs'])
# Chart references and line styling must survive XLSX export.
with zipfile.ZipFile(file) as z:
    names=[n for n in z.namelist() if re.fullmatch(r'xl/(?:drawings/)?charts/chart\d+\.xml',n)]
    assert len(names)==1
    chart=z.read(names[0]).decode()
    assert 'Monthly' in chart and '$D$6:$D$17' in chart
    assert '3264A8' in chart.upper()
validation=json.loads((ROOT/'reports/validation.json').read_text())
assert validation['successful'] and validation['skipped']==0
suite=json.loads((ROOT/'reports/sql_suite_validation.json').read_text())
assert suite['successful']
report={'saved_xlsx_values_match_sql':True,'saved_xlsx_formula_errors':0,
    'native_chart_and_control_export':True,'executed_notebook_cells':len(code),
    'business_rule_tests':validation['tests_run'],
    'sql_reports_executed':len(suite['queries']),'source_data_contracts':suite['data_contracts'],
    'sql_fixture_assertions':suite['sql_fixture_assertions'],
    'native_desktop_excel_test':False}
(ROOT/'reports/deliverable_validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
