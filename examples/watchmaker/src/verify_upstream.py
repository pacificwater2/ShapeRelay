"""Fail closed if any external upstream source byte differs from the pinned manifest."""
from pathlib import Path
import hashlib,json

def verify_upstream(project:Path):
    project=project.resolve();root=(project/'upstream').resolve();m=json.loads((project/'upstream-manifest.json').read_text(encoding='utf8'))
    for q in m['files']:
        p=(root/q['path']).resolve(strict=True)
        assert p.is_relative_to(root) and p.is_file() and p.stat().st_size==q['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==q['sha256'],('unpinned upstream input',q['path'])
    return m['revision']