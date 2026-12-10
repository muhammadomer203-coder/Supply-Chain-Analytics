"""Reproduce reviewed master CSVs from the immutable approved v1.0 snapshot."""
from pathlib import Path
import json,csv,random
folder=Path(__file__).resolve().parent
random.seed(42)  # No stochastic ingredient or cost is introduced in the approved BOM.
snapshot=json.loads((folder/'approved_inputs.json').read_text(encoding='utf8'))
for name,records in snapshot.items():
    if Path(name).name!=name or not name.endswith('.csv'):raise ValueError(name)
    with (folder/name).open('w',newline='',encoding='utf8') as f:
        csv.writer(f,quoting=csv.QUOTE_ALL,lineterminator='\n').writerows(records)

