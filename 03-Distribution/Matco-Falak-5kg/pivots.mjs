import fs from 'node:fs/promises';import path from 'node:path';import {fileURLToPath} from 'node:url';import {createRequire} from 'node:module';
const req=createRequire(path.resolve(path.dirname(process.execPath),'..','package.json'));
const {Workbook,SpreadsheetFile}=req('@oai/artifact-tool'),root=path.dirname(fileURLToPath(import.meta.url)),wb=Workbook.create();
for(const [role,file,row,col,measure,slicer] of [['Distribution Manager','dashboard_fact','month','zone','freight','zone'],['COO','network_comparison','scenario','policy','unserved','scenario'],['CEO','network_comparison','scenario','policy','total','scenario']]){
const content=await fs.readFile(path.join(root,'data',file+'.csv'),'utf8');
const lines=content.trim().split(/\r?\n/).map(s=>s.split(','));const h=lines.shift();const data=[[row,col,measure],...lines.filter(x=>x[h.indexOf(measure)]!=='').map(x=>[x[h.indexOf(row)],x[h.indexOf(col)],Number(x[h.indexOf(measure)])])];
const source=wb.worksheets.add('Data'+role.split(' ')[0]);const range=source.getRangeByIndexes(0,0,data.length,3);range.values=data;
const ws=wb.worksheets.add(role),name=role.split(' ')[0]+'Pivot';ws.getRange('A1').values=[[role+' | '+measure+(measure==='unserved'?' packs':' PKR')]];ws.getRange('A2').values=[['Illustrative model built from public information and synthetic data. Not company internal data.']];
const pt=ws.pivotTables.add(name,range,ws.getRange('A5'));pt.rowHierarchies.add(pt.hierarchies.getItem(row));pt.columnHierarchies.add(pt.hierarchies.getItem(col));const v=pt.dataHierarchies.add(pt.hierarchies.getItem(measure));v.name='Total '+measure;v.summarizeBy='Sum';v.numberFormat='#,##0';pt.layout.showRowGrandTotals=false;pt.layout.showColumnGrandTotals=false;ws.slicers.add(name,slicer);ws.getRange('A:A').format.columnWidth=25;
}await(await SpreadsheetFile.exportXlsx(wb)).save(path.join(root,'Network_Pivots.xlsx'));

