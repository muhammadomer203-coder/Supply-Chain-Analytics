from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root=Path(__file__).resolve().parent
target=root.parent/'Matco_Falak_5kg_Milestone_3.zip'
with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=6) as z:
    for path in sorted(root.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and not path.name.endswith(('.inspect.ndjson','.tmp','.pyc')):
            z.write(path,Path('Matco_M3')/path.relative_to(root))
with ZipFile(target) as z:
    assert z.testzip() is None
    print(f'{target.name}: {len(z.namelist())} verified files')

