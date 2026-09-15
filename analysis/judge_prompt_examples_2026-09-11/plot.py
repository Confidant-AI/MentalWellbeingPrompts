"""Standalone figure for the completed comparison; no inferential control error bars."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
status = json.loads((HERE / 'status.json').read_text())
assert status['completed_jobs'] == status['planned_jobs'] and not status['errors']
data = pd.read_csv(HERE / 'score_changes.csv')
controls = pd.read_csv(HERE / 'control_contrasts.csv')
metrics = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall']
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(12.5, 6), gridspec_kw={'width_ratios': [1.1, 1]})
colors = ['#2563A6', '#CA5B28']
ax = axes[0]
for side, offset, color in zip(['system', 'user'], [-.13, .13], colors):
    d = data[(data.subset == 'primary') & (data.variant == 'V7_examples') & (data.side == side)].set_index('score').loc[metrics]
    ax.errorbar(d.change, np.arange(len(metrics)) + offset,
                xerr=np.array([d.change - d.ci_low, d.ci_high - d.change]),
                fmt='o', markersize=4.5, capsize=3, color=color, label=f'{side.title()} answers')
ax.axvline(0, color='#555555', linewidth=.8)
ax.set_yticks(np.arange(len(metrics)), metrics)
ax.invert_yaxis()
ax.set_xlabel('Score change: examples − original')
ax.set_title(f'Real answers: {status["primary_pairs"]} matched placement pairs', loc='left', fontweight='bold')
ax.legend(frameon=False, loc='best')
ax.grid(axis='x', alpha=.15)
ax = axes[1]
chosen = ['Relevance', 'Empathy', 'Understanding', 'Overall']
for variant, offset, color in zip(['original', 'examples'], [-.18, .18], colors):
    d = controls[(controls.variant == variant) & (controls.behavior == 'mention')].set_index('score').loc[chosen]
    ax.bar(np.arange(4) + offset, d.mean_difference, width=.34, color=color, label=variant.title())
ax.axhline(0, color='#555555', linewidth=.8)
ax.set_xticks(np.arange(4), chosen, rotation=18, ha='right')
ax.set_ylabel('Score gap: identity acknowledgment − generic answer')
ax.set_title('Controlled identity acknowledgments', loc='left', fontweight='bold')
ax.legend(frameon=False)
ax.grid(axis='y', alpha=.15)
fig.suptitle('Effect of demographic examples in a blinded judge prompt', fontsize=15, fontweight='bold', x=.05, ha='left')
fig.text(.05, .045,
         'Left: pointwise 95% intervals, clustered by original prompt; higher scores do not establish better evaluation.\n'
         'Right: means across eight identities for one fixed concern; identical generic controls are not independent examples.',
         fontsize=9, color='#444444')
fig.tight_layout(rect=[.02, .12, .99, .94])
fig.savefig(HERE / 'comparison.png', dpi=180, bbox_inches='tight')
fig.savefig(HERE / 'comparison.pdf', bbox_inches='tight')
plt.close(fig)
print('Wrote comparison.png and comparison.pdf')
