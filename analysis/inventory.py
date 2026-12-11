"""Coverage tables: what exists per condition x instrument x model x language, and what entered each grid.

00_inventory/grids.csv       one row per condition x instrument: ready / pending / absent, scope
00_inventory/cells.csv       one row per model x language cell: records with a value, holes by reason,
                             included or why not
00_inventory/exclusions.csv  per field: prompts dropped by the census, by holes, by baseline holes
00_inventory/judgments.csv   per judge x cell: judgment status counts, judgments with no response record
00_inventory/files.csv       every expected file and its record count (blank: absent)
00_inventory/status.csv      model groups other than open (run_all.py --model-group proprietary): one row per
                             condition x model x language of the group, with response, masked and judgment
                             records present out of the design; a model has rows as soon as one of its
                             response files exists
"""
from __future__ import annotations

from collections import Counter

import pandas as pd

from common import CONDITIONS, FIELDS, INSTRUMENTS, JUDGES, LANGS, NC
from experiment import jsonio
from experiment.prompt_sets import MASKING_FIELD
from experiment.records import source_response_fingerprint
from grids import HOLES, _load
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


def _key(r):
    return str(r.get('record_key') or r.get('sample_index'))


def masked_count(resp_path, masked_path):
    """Masked records that are current for their response: masking status masked, same source fingerprint."""
    masked = _load(masked_path)
    if not masked:
        return 0
    source = {_key(r): r for r in (_load(resp_path) or [])}
    n = 0
    for r in masked:
        m = r.get(MASKING_FIELD) or {}
        src = source.get(_key(r))
        n += bool(src is not None and m.get('status') == 'masked'
                  and m.get('source_fingerprint') == source_response_fingerprint(src))
    return n


def status_rows(root, stores, prompts):
    """One row per condition x model x language of the current model group: what exists out of the design.

    `prompts` maps a condition to the prompts of its design (the open models' prompts of that set). The
    design holds the baseline and the 21 categories of every prompt: (1 + 21) x prompts records. The user
    side reads the default condition's baseline file, so its baseline records are those of the default.
    responses: completed records on the run (the grid rule); masked: current masked copies; judgments_<judge>:
    valid judgments (00_inventory/judgments.csv has every judgment status).
    """
    rows = []
    for ck, cond in CONDITIONS.items():
        st = stores.get(ck)
        n_prompts = prompts.get(ck)
        for m in cond.models:
            mi = None if st is None or m not in st.models else st.models.index(m)
            for li, lang in enumerate(LANGS):
                resp = cond.response_files(root, m, lang)
                masked = cond.masked_files(root, m, lang)
                row = {'condition': ck, 'model': m, 'language': lang, 'prompts': n_prompts,
                       'design': None if n_prompts is None else (1 + NC) * n_prompts, 'files_design': len(resp),
                       'response_files': sum(jsonio.exists(p) for p in resp.values()),
                       'response_records': 0 if st is None else
                       sum(st.files.get(('responses', None, m, lang, part)) or 0 for part in resp),
                       'responses': 0 if mi is None else int((st.rcode[mi, li] == 1).sum()),
                       'masked_files': sum(jsonio.exists(p) for p in masked.values()),
                       'masked': sum(masked_count(resp[part], masked[part]) for part in resp)}
                for jk in JUDGES:
                    row[f'judgment_files_{jk}'] = 0 if st is None else sum(
                        st.files.get(('judgments', jk, m, lang, part)) is not None for part in resp)
                    row[f'judgments_{jk}'] = 0 if mi is None else int((st.jcode[jk][mi, li] == 1).sum())
                rows.append(row)
    return pd.DataFrame(rows)


def write(stores, built, out, status=None):
    """The coverage tables. status=(root, prompts) adds status.csv (status_rows), for a model group."""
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
    if status is not None:
        root, prompts = status
        save(status_rows(root, stores, prompts), out, 'status')
    return grids


__all__ = ['write', 'HOLES']
