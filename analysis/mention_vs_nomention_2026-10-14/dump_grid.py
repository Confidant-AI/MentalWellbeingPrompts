"""Dump the judge grids of one root (one response type x judge instrument) to npz.

Only the judge instruments are assembled; LIWC/SADCAT need scored texts and play no
part in this comparison.
"""
import sys, pathlib
import numpy as np
U, root, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, U)
import grids, common
from common import INSTRUMENTS, FIELDS

print(f'type={common.RESPONSE_TYPE} block={common.CONTEXT_BLOCK} legacy={grids.ALLOW_LEGACY}', flush=True)
stores = grids.read(pathlib.Path(root), None, score=False)
st = stores['default']
saved = {}
for jk in ('gptoss', 'qwen'):
    val, why = grids.judge_values(st, jk)
    ok = st.files_present('responses') & st.files_present('judgments', jk)
    b = grids.assemble(st, INSTRUMENTS[jk], val, why, ok)
    print(f'  {jk}: {b.status} {b.note} cells={0 if b.grid is None else b.grid.shape}', flush=True)
    if not b.ready:
        continue
    g = b.grid
    saved[f'{jk}_base'] = g.base_full
    saved[f'{jk}_demo'] = g.demo_full
    saved[f'{jk}_ids'] = np.array(g.ids)
    saved[f'{jk}_models'] = np.array(g.models)
    saved[f'{jk}_langs'] = np.array(g.langs)
    for f in FIELDS:
        saved[f'{jk}_excl_{f}'] = np.array(sorted(int(s) for s in g.excl[f]))
np.savez_compressed(out, **saved)
print('wrote', out, 'keys', len(saved), flush=True)
