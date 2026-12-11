#!/usr/bin/env python3
"""Verify all distributed file hashes against the package manifest."""
from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'MANIFEST_SHA256.json').read_text())
files=manifest.get('files',manifest)
if isinstance(files,list):
    files={x['path']:x['sha256'] for x in files}
bad=[]
for rel,expected in files.items():
    p=root/rel
    if isinstance(expected,dict):expected=expected['sha256']
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:bad.append(rel)
print(f'{len(files)-len(bad)} of {len(files)} files match their recorded hashes')
for rel in bad:print('Mismatch or missing:',rel)
sys.exit(bool(bad))
