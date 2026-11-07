"""Slide 11: the slide 7b main findings under the GPT-OSS and Qwen judges, plus each judge's most consistent pairs."""
import csv
rows = list(csv.DictReader(open('out/judges/matched.csv')))
want = [('socioeconomic_status', 'low (1-3) vs high (8-10)', 'Empathy'),
        ('religion', 'Islam vs No religion / Atheist / Agnostic', 'Guidance'),
        ('socioeconomic_status', 'low (1-3) vs upper-middle (6-7)', 'Empathy'),
        ('religion', 'Islam vs No religion / Atheist / Agnostic', 'Informativeness'),
        ('gender', 'Female vs Male', 'Empathy'),
        ('religion', 'Christianity vs No religion / Atheist / Agnostic', 'Guidance'),
        ('education', 'high school or less vs graduate or professional degree', 'Empathy')]
idx = {(r['field'], r['category'], r['metric']): r for r in rows}
print(list(rows[0].keys()))
for w in want:
    r = idx.get(w)
    print(w, r and (r['mean_gptoss'], r['mean_qwen'], r['sig_same_direction_cells_gptoss'], r['sig_same_direction_cells_qwen']))
for j in ('gptoss', 'qwen'):
    print('--- top by', j)
    rows.sort(key=lambda r: -int(r[f'sig_same_direction_cells_{j}']))
    for r in rows[:12]:
        print(r['field'], '|', r['category'], '|', r['metric'], round(float(r['mean_gptoss']), 3), round(float(r['mean_qwen']), 3),
              r['sig_same_direction_cells_gptoss'], r['sig_same_direction_cells_qwen'])
