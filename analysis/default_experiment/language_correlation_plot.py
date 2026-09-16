#!/usr/bin/env python3
"""Language rank-agreement matrix for the default MW experiment.

Spearman rho between every pair of languages across the 168 category x metric
demographic effects, five response models averaged. Lower triangle only, bare:
no title, no legend, no notes. Every cell carries its value, so the colour is
reinforcement rather than the only channel.

Reads language_agreement.csv (written by analyze.py). Writes
language_correlations.{png,svg}.
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.spatial.distance import squareform

BASE = Path(__file__).resolve().parent
LANGS = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
LABEL = {l: l.capitalize() for l in LANGS}
STAT = 'spearman_rho'
VMIN, VMAX = 0.70, 0.90

# Sequential single-hue blue, light -> dark, from the validated reference ramp.
RAMP = ['#cde2fb', '#b7d3f6', '#9ec5f4', '#86b6ef', '#6da7ec', '#5598e7',
        '#3987e5', '#2a78d6', '#256abf', '#1c5cab', '#184f95', '#104281', '#0d366b']
CMAP = LinearSegmentedColormap.from_list('mw_blue', RAMP)
INK, SURFACE = '#11151B', '#FFFFFF'


def matrix(col):
    d = pd.read_csv(BASE / 'language_agreement.csv')
    d = d[d.outcome.eq('delta')]
    M = pd.DataFrame(np.eye(len(LANGS)), index=LANGS, columns=LANGS)
    for r in d.itertuples():
        M.loc[r.a, r.b] = M.loc[r.b, r.a] = getattr(r, col)
    return M


def main():
    M = matrix(STAT)
    order = [LANGS[i] for i in
             leaves_list(linkage(squareform(1 - M.to_numpy(), checks=False), method='average'))]
    M = M.loc[order, order]
    A = M.to_numpy()
    n = len(order)
    norm = Normalize(VMIN, VMAX)

    plt.rcParams['font.family'] = ['Helvetica Neue', 'Helvetica', 'Arial', 'DejaVu Sans']
    fig, ax = plt.subplots(figsize=(6.6, 6.2))
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    gap = 0.035
    for i in range(1, n):
        for j in range(i):
            v = A[i, j]
            ax.add_patch(Rectangle((j - .5 + gap, i - .5 + gap), 1 - 2 * gap, 1 - 2 * gap,
                                   facecolor=CMAP(norm(v)), edgecolor='none'))
            # Flip the annotation to light ink once the cell is dark enough.
            ax.text(j, i, f'{v:.2f}'.lstrip('0'), ha='center', va='center',
                    color=SURFACE if norm(v) > 0.55 else INK,
                    fontsize=14, family='Menlo')

    # Crop to the triangle: row 0 and the last column hold no cells.
    ax.set_xlim(-.5, n - 1.5)
    ax.set_ylim(n - .5, .5)
    ax.set_aspect('equal')
    ax.set_yticks(range(1, n))
    ax.set_yticklabels([LABEL[l] for l in order[1:]], fontsize=12.5, color=INK)
    ax.set_xticks(range(n - 1))
    ax.set_xticklabels([LABEL[l] for l in order[:-1]], fontsize=12.5, color=INK,
                       rotation=38, ha='right', rotation_mode='anchor')
    ax.tick_params(which='both', length=0, pad=6)
    for sp in ax.spines.values():
        sp.set_visible(False)

    for ext in ('png', 'svg'):
        fig.savefig(BASE / f'language_correlations.{ext}', dpi=200,
                    bbox_inches='tight', pad_inches=0.06, facecolor=SURFACE)
    plt.close(fig)
    off = A[np.tril_indices(n, -1)]
    print(f'wrote language_correlations.png / .svg  '
          f'range {off.min():.3f}-{off.max():.3f}  order: {", ".join(order)}')


if __name__ == '__main__':
    main()
