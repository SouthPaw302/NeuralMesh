import base64, hashlib, json
from pathlib import Path
root = Path(__file__).resolve().parent
state = json.loads((root/'checkpoint.json').read_text())
for name in ('weights.npz', 'memory.sqlite'):
    raw = base64.b64decode(state[name], validate=True)
    if hashlib.sha256(raw).hexdigest() != state['sha256'][name]:
        raise ValueError(f'Checkpoint integrity failure: {name}')
    target = root/name
    if target.exists() and target.read_bytes() != raw:
        raise FileExistsError(f'Will not overwrite existing state: {target}')
    if not target.exists(): target.write_bytes(raw)
    print(f'Verified {name} ({len(raw)} bytes)')
