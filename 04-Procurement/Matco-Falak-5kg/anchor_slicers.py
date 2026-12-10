"""Anchor each exported Excel slicer next to its PivotTable."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as E
import re

def anchor(path):
    with ZipFile(path) as z: parts={n:z.read(n) for n in z.namelist()}
    if any(n.startswith('xl/drawings/') for n in parts):return
    ns='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    for rel in list(parts):
        match=re.fullmatch(r'xl/worksheets/_rels/sheet(\d+)\.xml.rels',rel)
        if not match:continue
        sheet=match[1];links=E.fromstring(parts[rel]);targets=[x.get('Target') for x in links if x.get('Type').endswith('/slicer')]
        if not targets:continue
        name=list(E.fromstring(parts[targets[0].lstrip('/')]))[0].get('name')
        def marker(tag,c,r):
            return f'<xdr:{tag}><xdr:col>{c}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:{tag}>'
        drawing=f'<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><xdr:twoCellAnchor editAs="oneCell">'+marker('from',12,4)+marker('to',15,18)+f'<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="{name}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr><xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/drawing/2010/slicer"><sle:slicer xmlns:sle="http://schemas.microsoft.com/office/drawing/2010/slicer" name="{name}"/></a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor></xdr:wsDr>'
        dst=f'xl/drawings/drawing{sheet}.xml'
        parts[dst]=drawing.encode()
        parts[rel]=parts[rel].replace(b'</Relationships>',f'<Relationship Type="{ns}/drawing" Target="../drawings/drawing{sheet}.xml" Id="rIdSlicerDrawing"/></Relationships>'.encode())
        ws=f'xl/worksheets/sheet{sheet}.xml'
        parts[ws]=parts[ws].replace(b'<x:extLst>',f'<x:drawing xmlns:r="{ns}" r:id="rIdSlicerDrawing"/><x:extLst>'.encode(),1)
        parts['[Content_Types].xml']=parts['[Content_Types].xml'].replace(b'</Types>',f'<Override PartName="/{dst}" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/></Types>'.encode())
    temp=path.with_suffix('.tmp')
    with ZipFile(temp,'w',ZIP_DEFLATED) as z:
        for n,b in parts.items():z.writestr(n,b)
    temp.replace(path)
if __name__=='__main__':anchor(Path(__file__).with_name('Procurement_Pivots.xlsx'))

