"""Embed portable, workbook-table Power Query definitions. No personal file paths."""
import base64, struct, io, uuid
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET

def embed(root):
    qdir=root/'Power_Query';qdir.mkdir(exist_ok=True)
    names={}
    for name in ['Shipments','Lanes','Rates','Demand','Supply','DCs']:
        names['Q_'+name]='Excel.CurrentWorkbook(){[Name="T_'+name+'"]}[Content]'
    names['Q_ShipmentLane']='let Typed=Table.TransformColumnTypes(Q_Shipments,{{"dispatch",type date},{"packs",Int64.Type},{"freight_PKR",type number}}), Joined=Table.NestedJoin(Typed,{"lane"},Q_Lanes,{"lane"},"L",JoinKind.LeftOuter), Lanes=Table.ExpandTableColumn(Joined,"L",{"origin","destination","road_km"}), Rates=Table.NestedJoin(Lanes,{"lane"},Q_Rates,{"lane"},"R",JoinKind.LeftOuter), Output=Table.ExpandTableColumn(Rates,"R",{"PKR_pack","truck_packs"}) in Output'
    names['Q_ZoneReconcile']='let Totals=Table.Group(Q_Shipments,{"month","zone"},{{"actual_packs", each List.Sum([packs]), type number}}), Merge=Table.NestedJoin(Q_Demand,{"month","zone"},Totals,{"month","zone"},"S",JoinKind.LeftOuter), Output=Table.ExpandTableColumn(Merge,"S",{"actual_packs"}) in Output'
    for name,body in names.items(): (qdir/(name+'.pq')).write_text(body,encoding='utf8')
    code='section Section1;\n'+'\n'.join('shared '+n+' = '+b+';' for n,b in names.items())
    inner=io.BytesIO()
    with ZipFile(inner,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="text/xml"/><Default Extension="m" ContentType="text/plain"/></Types>')
        z.writestr('Config/Package.xml','<Package><Version>2.120.0.0</Version><MinVersion>2.21.0.0</MinVersion><Culture>en-US</Culture></Package>')
        z.writestr('Formulas/Section1.m',code.encode('utf-8-sig'))
    meta=('<LocalPackageMetadataFile><Items>'+''.join('<Item><ItemLocation><ItemType>Formula</ItemType><ItemPath>Section1/'+n+'</ItemPath></ItemLocation><StableEntries/></Item>' for n in names)+'</Items></LocalPackageMetadataFile>').encode()
    prefix=lambda b:struct.pack('<I',len(b))+b
    zero=bytes(4)
    perms=b'<PermissionList xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><CanEvaluateFuturePackages>false</CanEvaluateFuturePackages><FirewallEnabled>true</FirewallEnabled><WorkbookGroupType xsi:nil="true"/></PermissionList>'
    blob=zero+prefix(inner.getvalue())+prefix(perms)+prefix(zero+prefix(meta)+zero)+zero
    data='<DataMashup xmlns="http://schemas.microsoft.com/DataMashup">'+base64.b64encode(blob).decode()+'</DataMashup>'
    f=root/'Distribution.xlsx';tmp=f.with_suffix('.tmp')
    with ZipFile(f) as old,ZipFile(tmp,'w',ZIP_DEFLATED) as new:
        for info in old.infolist():
            b=old.read(info.filename)
            if info.filename=='xl/_rels/workbook.xml.rels':
                b=b.replace(b'</Relationships>',b'<Relationship Id="rIdPQ" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/customXml" Target="../customXml/item1.xml"/></Relationships>')
            if info.filename=='[Content_Types].xml':
                b=b.replace(b'</Types>',b'<Override PartName="/customXml/itemProps1.xml" ContentType="application/vnd.openxmlformats-officedocument.customXmlProperties+xml"/></Types>')
            new.writestr(info,b)
        new.writestr('customXml/item1.xml',data.encode('utf-16'))
        new.writestr('customXml/_rels/item1.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/customXmlProps" Target="itemProps1.xml"/></Relationships>')
        new.writestr('customXml/itemProps1.xml','<ds:datastoreItem ds:itemID="{7993332E-3549-4D2E-8704-8382C75C6546}" xmlns:ds="http://schemas.openxmlformats.org/officeDocument/2006/customXml"><ds:schemaRefs><ds:schemaRef ds:uri="http://schemas.microsoft.com/DataMashup"/></ds:schemaRefs></ds:datastoreItem>')
    tmp.replace(f)
    with ZipFile(f) as check:
        data=base64.b64decode(ET.fromstring(check.read('customXml/item1.xml')).text)
        length=struct.unpack_from('<I',data,4)[0]
        with ZipFile(io.BytesIO(data[8:8+length])) as sub:
            assert sub.read('Formulas/Section1.m').decode('utf-8-sig')==code

