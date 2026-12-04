// Authoring runtime: @oai/artifact-tool. This is not required to use the workbook.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const root = process.env.RETAIL_PROJECT_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const output = process.env.RETAIL_OUTPUT_DIR || path.join(root,'excel');
await fs.mkdir(output,{recursive:true});
const d=JSON.parse(await fs.readFile(path.join(root,'data/processed/workbook_input.json'),'utf8'));
const wb=Workbook.create();
const sheets=Object.fromEntries(['Overview','Monthly','Customers','Cohorts','Inputs'].map(n=>[n,wb.worksheets.add(n)]));
const navy='#213454', blue='#3264A8', amber='#FFF0C2', muted='#65748A';
for(const s of Object.values(sheets)){
  s.showGridLines=false;
  s.getRange('A1:N35').format.font={name:'Arial',size:10,color:'#22324A'};
  s.getRange('A1:N35').format.rowHeight=23;
  s.getRange('A1:N35').format.columnWidth=16;
  s.getRange('A1:N35').format.verticalAlignment='center';
}
function title(s,text){s.getRange('A2').values=[[text]];s.getRange('A2').format.font={name:'Arial',size:16,bold:true,color:navy};}
function header(s,r){s.getRange(r).format={fill:navy,font:{name:'Arial',size:10,bold:true,color:'#FFFFFF'},rowHeight:30,horizontalAlignment:'center',verticalAlignment:'center',wrapText:true};}
const o=sheets.Overview,m=sheets.Monthly,c=sheets.Customers,h=sheets.Cohorts,i=sheets.Inputs;
o.tabColor=navy;
title(o,'Retail customer and credit analysis');
o.getRange('A3').values=[['December 2010 to November 2011. GBP. Merchandise only.']];
o.getRange('A3').format.font={italic:true,color:muted};
o.getRange('A4').values=[['Country']];
o.getRange('B4').values=[['All countries']];
o.getRange('B4').format.fill=amber;
o.getRange('B4:C4').format.columnWidth=19;
const countries=[...new Set(d.monthly_country.map(r=>r.country))].sort();
// A range-backed validation avoids Excel's 255-character inline list limit.
i.getRange('J5').values=[['Country choices']];
i.getRangeByIndexes(5,9,countries.length+1,1).values=[['All countries'],...countries.map(x=>[x])];
o.getRange('B4').dataValidation={rule:{type:'list',formula1:`Inputs!$J$6:$J$${6+countries.length}`}};
i.getRange('J5:J45').format.columnWidth=25;
i.getRange('A2').values=[['Monthly country aggregates']];
i.getRange('A3').values=[['Source: Chen (2015), UCI Online Retail, CC BY 4.0. https://doi.org/10.24432/C5BW33']];
i.getRange('A4').values=[['Derived by SQL 02. GBP values equal canonical integer pence divided by 100.']];
i.getRange('A5:G5').values=[['Month','Country','Sales GBP','Credits GBP','Net GBP','Sale invoices','Credit invoices']];
const inputRows=d.monthly_country.map(r=>[r.month,r.country,r.sales_pence/100,r.credit_pence/100,r.net_pence/100,r.sale_invoices,r.credit_invoices]);
i.getRangeByIndexes(5,0,inputRows.length,7).values=inputRows;
const inputEnd=inputRows.length+5;
i.tables.add(`A5:G${inputEnd}`,true,'MonthlyCountry');
header(i,'A5:G5');
i.getRange(`C6:E${inputEnd}`).setNumberFormat('#,##0.00');
i.getRange(`A6:G${inputEnd}`).format.font={name:'Arial',size:10};
i.getRange(`A6:G${inputEnd}`).format.rowHeight=20;
i.getRange(`B5:B${inputEnd}`).format.columnWidth=23;
i.freezePanes.freezeRows(5);
title(m,'Monthly sales and credits');
m.getRange('A3').values=[['Selected country']];m.getRange('B3').formulas=[["=Overview!B4"]];
m.getRange('A5:H5').values=[['Month','Sales GBP','Credits GBP','Net GBP','Sale invoices','Avg sale invoice GBP','Credit / sales','Net growth MoM']];
header(m,'A5:H5');m.getRange('A5:H17').format.columnWidth=19;
for(let n=0;n<12;n++){
  const row=6+n, month=`${n===0?2010:2011}-${String(n===0?12:n).padStart(2,'0')}`;
  m.getRange(`A${row}`).values=[[month]];
  // Bounded spare capacity supports replacing/expanding the source up to row 5,000.
  for(const [dest,src] of [['B','C'],['C','D'],['E','F']]){
    m.getRange(`${dest}${row}`).formulas=[[`=IF(Overview!$B$4="All countries",SUMIFS(Inputs!$${src}$6:$${src}$5000,Inputs!$A$6:$A$5000,$A${row}),SUMIFS(Inputs!$${src}$6:$${src}$5000,Inputs!$A$6:$A$5000,$A${row},Inputs!$B$6:$B$5000,Overview!$B$4))`]];
  }
  m.getRange(`D${row}`).formulas=[[`=B${row}-C${row}`]];
  m.getRange(`F${row}`).formulas=[[`=IF(E${row}=0,"",B${row}/E${row})`]];
  m.getRange(`G${row}`).formulas=[[`=IF(B${row}=0,"",C${row}/B${row})`]];
  if(n>0)m.getRange(`H${row}`).formulas=[[`=IF(D${row-1}=0,"",(D${row}-D${row-1})/D${row-1})`]];
}
m.getRange('B6:D17').setNumberFormat('#,##0.00');m.getRange('F6:F17').setNumberFormat('#,##0.00');
m.getRange('E6:E17').setNumberFormat('#,##0');m.getRange('G6:H17').setNumberFormat('0.0%');
m.getRange('G6:G17').conditionalFormats.add('colorScale',{colors:['#EDF3FA','#D8A453'],thresholds:['min','max']});
m.getRange('A20').values=[['Credit / sales is credit value in the period divided by positive sales value.']];
m.getRange('A21').values=[['It does not match credits to the original purchase or measure unit return probability.']];
o.getRange('A6').values=[['Positive sales GBP']];o.getRange('C6').values=[['Credit value GBP']];o.getRange('E6').values=[['Net sales GBP']];o.getRange('G6').values=[['Credit / sales']];
o.getRange('A7').formulas=[['=SUM(Monthly!B6:B17)']];
o.getRange('C7').formulas=[['=SUM(Monthly!C6:C17)']];
o.getRange('E7').formulas=[['=SUM(Monthly!D6:D17)']];
o.getRange('G7').formulas=[['=IF(A7=0,"",C7/A7)']];
for(const a of ['A7','C7','E7','G7'])o.getRange(a).format.font={name:'Arial',size:15,bold:true,color:navy};
for(const a of ['A7','C7','E7'])o.getRange(a).setNumberFormat('#,##0');
o.getRange('G7').setNumberFormat('0.0%');
const line=o.charts.add('line',[m.getRange('A5:A17'),m.getRange('D5:D17')]);
line.title='Net merchandise sales by month (GBP)';line.setPosition('A10','H24');line.hasLegend=false;
line.titleTextStyle.typeface='Arial';line.titleTextStyle.fontSize=14;
line.xAxis={axisType:'textAxis',textStyle:{typeface:'Arial',fontSize:10}};
line.yAxis={numberFormatCode:'#,##0',numberFormatSourceLinked:false,textStyle:{typeface:'Arial',fontSize:10}};
line.series.items[0].line={fill:blue,style:'solid',width:2};
o.getRange('A26').values=[['Credit totals include credit-note events, which may relate to earlier purchases.']];
o.getRange('A27').values=[['Use the country control above. Customer segments and cohorts are global views on their own tabs.']];

title(c,'Customer value and inactivity');
c.getRange('A3').values=[['Global view. Positive sales only. Snapshot: 1 December 2011.']];
c.getRange('A4').values=[['Customer ID']];c.getRange('B4').values=[[d.customers[0].customer_id]];c.getRange('B4').format.fill=amber;
c.getRange('D4').values=[['Recency days']];c.getRange('F4').values=[['Sales GBP']];
const customerEnd=d.customers.length+8;
c.getRange('E4').formulas=[[`=IF(COUNTIF(A9:A${customerEnd},B4)=0,"Unknown ID",INDEX(D9:D${customerEnd},MATCH(B4,A9:A${customerEnd},0)))`]];
c.getRange('G4').formulas=[[`=IF(COUNTIF(A9:A${customerEnd},B4)=0,"Unknown ID",INDEX(F9:F${customerEnd},MATCH(B4,A9:A${customerEnd},0)))`]];
c.getRange('G4').setNumberFormat('#,##0.00');
c.getRange('E4').format.horizontalAlignment='center';
c.getRange('A6').values=[['Inactivity rule: recency >= 90 days and spend >= the customer 75th percentile.']];
c.getRange('A7').values=[['Observed inactivity is not confirmed churn. Sales are historical, not recoverable revenue.']];
c.getRange('A8:J8').values=[['Customer ID','First observed purchase','Last purchase','Recency days','Sale invoices','Sales GBP','R score','F score','M score','Segment']];
const customerRows=d.customers.map(r=>[r.customer_id,new Date(r.first_purchase.replace(' ','T')+'Z'),new Date(r.last_purchase.replace(' ','T')+'Z'),r.recency_days,r.frequency,r.monetary_pence/100,r.r_score,r.f_score,r.m_score,r.segment]);
c.getRangeByIndexes(8,0,customerRows.length,10).values=customerRows;
c.tables.add(`A8:J${customerEnd}`,true,'CustomerValue');header(c,'A8:J8');
c.getRange(`A9:J${customerEnd}`).format.font={name:'Arial',size:10};
c.getRange(`A9:J${customerEnd}`).format.rowHeight=20;
c.getRange(`B8:C${customerEnd}`).format.columnWidth=24;
c.getRange(`B9:C${customerEnd}`).setNumberFormat('dd-mmm-yyyy');
c.getRange(`F9:F${customerEnd}`).setNumberFormat('#,##0.00');
c.getRange(`J8:J${customerEnd}`).format.columnWidth=25;
c.getRange(`J9:J${customerEnd}`).conditionalFormats.add('containsText',{text:'High value inactive',format:{fill:'#FFF0C2',font:{color:'#7D4B00'}}});
c.freezePanes.freezeRows(8);

title(h,'First observed purchase cohorts');
h.getRange('A3').values=[['Global identified customers. A blank future month has not yet been observed.']];
h.getRange('A4').values=[['Monthly retention = active positive-purchase customers / original observed cohort size.']];
h.getRange('A6:N6').values=[['First month','Customers',...Array.from({length:12},(_,x)=>`Month ${x}`)]];
header(h,'A6:N6');h.getRange('A6:A34').format.columnWidth=19;
const cohortMonths=[...new Set(d.cohorts.map(x=>x.cohort_month))];
h.getRange('A21').values=[['Active-customer counts used above']];
h.getRange('A22:N22').values=[['First month','Customers',...Array.from({length:12},(_,x)=>`Month ${x}`)]];header(h,'A22:N22');
for(let n=0;n<cohortMonths.length;n++){
 const cm=cohortMonths[n],rows=d.cohorts.filter(x=>x.cohort_month===cm),r=7+n,src=23+n;
 h.getRange(`A${src}:B${src}`).values=[[cm,rows[0].cohort_size]];
 h.getRange(`A${r}:B${r}`).formulas=[[`=A${src}`,`=B${src}`]];
 for(const cell of rows){const col=String.fromCharCode(67+cell.month_age);h.getRange(`${col}${src}`).values=[[cell.active_customers]];h.getRange(`${col}${r}`).formulas=[[`=${col}${src}/$B${r}`]];}
}
h.getRange('C7:N18').setNumberFormat('0.0%');
h.getRange('C7:N18').conditionalFormats.add('colorScale',{colors:['#F0F4F9','#A6BFDF'],thresholds:['min','max']});
h.getRange('A20').values=[['First observed month is not proof of acquisition. December 2010 contains pre-existing customers.']];

// Verify calculations, live controls and the documented spare-row refresh behavior.
wb.recalculate();
function value(s,cell){return s.getRange(cell).values[0][0];}
function close(actual,expected,label){if(typeof actual!=='number'||Math.abs(actual-expected)>0.011)throw Error(`${label}: ${actual} != ${expected}`);}
close(value(o,'A7'),d.metrics.gross_sales_pence/100,'All-country sales');
close(value(o,'E7'),d.metrics.net_sales_pence/100,'All-country net');
o.getRange('B4').values=[['United Kingdom']];wb.recalculate();
close(value(o,'A7'),d.monthly_country.filter(x=>x.country==='United Kingdom').reduce((a,r)=>a+r.sales_pence/100,0),'UK filter');
o.getRange('B4').values=[['Country not in source']];wb.recalculate();
close(value(o,'A7'),0,'Empty selection sales');
if(value(o,'G7')!=='')throw Error('Zero denominator should remain blank');
o.getRange('B4').values=[['All countries']];
const extra=inputEnd+1;
i.getRange(`A${extra}:G${extra}`).values=[['2011-11','United Kingdom',1,0,1,1,0]];wb.recalculate();
close(value(o,'E7'),d.metrics.net_sales_pence/100+1,'Next input record');
i.getRange(`A${extra}:G${extra}`).clear({applyTo:'contents'});
const originalID=value(c,'B4');c.getRange('B4').values=[['Unknown']];wb.recalculate();
if(value(c,'E4')!=='Unknown ID')throw Error('Missing customer guard');
c.getRange('B4').values=[[originalID]];
wb.recalculate();
close(value(o,'E7'),d.metrics.net_sales_pence/100,'Restored total');
const errors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!',options:{useRegex:true,maxResults:30},maxChars:2500});
await fs.writeFile(path.join(output,'formula-scan.ndjson'),errors.ndjson);
const inspected=await wb.inspect({kind:'table',range:'Overview!A4:H7',include:'values,formulas',tableMaxRows:4,tableMaxCols:8,maxChars:3000});
await fs.writeFile(path.join(output,'key-values.ndjson'),inspected.ndjson);
const ranges={Overview:'A1:H28',Monthly:'A1:H22',Customers:'A1:J16',Cohorts:'A1:N34',Inputs:'A1:K15'};
for(const [name,range]of Object.entries(ranges)){
 const preview=await wb.render({sheetName:name,range,scale:1.5,format:'png'});
 await fs.writeFile(path.join(output,`${name.toLowerCase()}.png`),new Uint8Array(await preview.arrayBuffer()));
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);
await xlsx.save(path.join(output,'Retail_Customer_Analytics.xlsx'));
await fs.writeFile(path.join(output,'excel_validation.json'),JSON.stringify({
 engine:'artifact-tool',all_country_reconciliation:true,country_selector_test:true,
 zero_denominator_test:true,next_input_row_test:true,customer_missing_key_test:true,
 sheets_rendered:Object.keys(ranges),native_excel_application_test:false,
 limitations:'Native Excel desktop interaction was not tested. No PivotTables or slicers are claimed.'
},null,2));
console.log('Workbook exported and verified:',output);
