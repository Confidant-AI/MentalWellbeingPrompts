"""Coverage tables: what exists per condition x instrument x model x language, and what entered each grid.

00_inventory/grids.csv       one row per condition x instrument: ready / pending / absent, scope
00_inventory/cells.csv       one row per model x language cell: records with a value, holes by reason,
                             included or why not
00_inventory/exclusions.csv  per field: prompts dropped by the census, by holes, by baseline holes
00_inventory/judgments.csv   per judge x cell: judgment status counts, judgments with no response record
00_inventory/files.csv       every expected file and its record count (blank: absent)
"""
from __future__ import annotations

from collections import Counter

import pandas as pd

from common import CONDITIONS, FIELDS, INSTRUMENTS, JUDGES, LANGS
from grids import HOLES
from stages import save

JUDGMENT_CODES = {1: 'valid', 5: 'stale', 6: 'judge failed', 7: 'off-run', 8: 'invalid ratings', 9: 'duplicate'}


def design_cells(cond, inst):
    return len(cond.models) * len([l for l in LANGS if l in inst.languages])


def grid_rows(built):
    rows = []
    for (ck, ik), b in built.items():
        g = b.grid
        rows.append({'condition': ck, 'instrument': ik, 'status': b.status, 'note': b.note,
                     'design_cells': design_cells(CONDITIONS[ck], INSTRUMENTS[ik]),
                     'included_cells': 0 if g is None else g.shape[0] * g.shape[1],
                     'models': '' if g is None else ', '.join(g.models),
                     'languages': '' if g is None else ', '.join(g.langs),
                     'prompts': 0 if g is None else len(g.ids),
                     'prompts_common': 0 if g is None else g.n_common,
                     **{f'prompts_{f}': (0 if g is None else g.n_field(f)) for f in FIELDS}})
    order = {k: i for i, k in enumerate(CONDITIONS)}
    iorder = {k: i for i, k in enumerate(INSTRUMENTS)}
    return pd.DataFrame(rows).sort_values(['condition', 'instrument'], key=lambda s: s.map(order if s.name == 'condition' else iorder))


def judgment_rows(stores):
    rows = []
    for ck, st in stores.items():
        for jk in JUDGES:
            code = st.jcode[jk]
            for mi, m in enumerate(st.models):
                for li, l in enumerate(LANGS):
                    c = Counter(code[mi, li].ravel().tolist())
                    rows.append({'condition': ck, 'judge': jk, 'model': m, 'language': l,
                                 'responses_completed': int((st.rcode[mi, li] == 1).sum()),
                                 **{name: c.get(k, 0) for k, name in JUDGMENT_CODES.items()},
                                 'no judgment': int(((code[mi, li] == 0) & (st.rcode[mi, li] == 1)).sum()),
                                 'orphan judgments': st.orphans.get((jk, m, l), 0)})
    return pd.DataFrame(rows)


def file_rows(stores):
    rows = []
    for ck, st in stores.items():
        for (stage, jk, m, l, part), n in st.files.items():
            rows.append({'condition': ck, 'stage': stage, 'judge': jk or '', 'model': m, 'language': l,
                         'part': part or 'baseline', 'records': n})
    return pd.DataFrame(rows)


def write(stores, built, out):
    grids = save(grid_rows(built), out, 'grids')
    cells = [b.cells for b in built.values() if b.cells is not None]
    if cells:
        save(pd.concat(cells, ignore_index=True), out, 'cells')
    ex = [b.exclusions for b in built.values() if b.exclusions is not None]
    if ex:
        save(pd.concat(ex, ignore_index=True), out, 'exclusions')
    if stores:
        save(judgment_rows(stores), out, 'judgments')
        save(file_rows(stores), out, 'files')
    return grids


__all__ = ['write', 'HOLES']
