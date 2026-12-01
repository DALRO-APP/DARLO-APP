"""고정 seed에서 계산한 POWER 실험 결과를 발표용 투명 통계 차트·지도 자산으로 만든다.

시각화 전용 환경: python -m pip install matplotlib Pillow
python scripts/power-assets.py artifacts/DALRO-POWER-2026-11-29
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties

ROOT = Path(sys.argv[1])
OUT = ROOT / 'assets'
OUT.mkdir(parents=True, exist_ok=True)
D = json.loads((ROOT / 'experiments.json').read_text())
GREEN, OLIVE, DARK = '#208044', '#849E20', '#124B35'
ROAD, INK, GRID = '#CCD4CC', '#182C22', '#DFE6DE'
FONT = Path.home() / 'Library/Fonts/SCDream4.otf'


def font(size=14):
    return FontProperties(fname=FONT, size=size)


def save(fig, name):
    fig.savefig(OUT / f'{name}.png', dpi=180, transparent=True, bbox_inches='tight', pad_inches=.12)
    fig.savefig(OUT / f'{name}.svg', transparent=True, bbox_inches='tight', pad_inches=.12)
    plt.close(fig)


def style(ax):
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color(GRID)
    ax.tick_params(length=0, colors=INK)
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontproperties(font(12))
    ax.set_axisbelow(True)
    ax.grid(axis='y', color=GRID)


def map_base(ax, coords=None):
    lines = [e['xy'] for e in D['edges'] if e['allowed']]
    ax.add_collection(LineCollection(lines, colors=ROAD, linewidths=.45))
    points = np.array([p for line in (coords or lines) for p in line])
    lo, hi = points.min(axis=0), points.max(axis=0)
    span = hi - lo
    ax.set_xlim(lo[0] - max(180, span[0] * .12), hi[0] + max(180, span[0] * .12))
    ax.set_ylim(lo[1] - max(180, span[1] * .12), hi[1] + max(180, span[1] * .12))
    ax.set_aspect('equal'); ax.axis('off')


def draw_route(ax, run, color, label, width=3):
    a = np.array(run['xy'])
    ax.plot(a[:, 0], a[:, 1], color='white', lw=width + 2, solid_capstyle='round')
    ax.plot(a[:, 0], a[:, 1], color=color, lw=width, label=label, solid_capstyle='round')


def main():
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh([1, 0], [.8, .2], color=[GREEN, OLIVE], height=.44)
    ax.set_yticks([1, 0], ['경사 선호', '신호 부착대'])
    ax.set_xlim(0, 1)
    ax.set_xticks([0, .2, .4, .6, .8, 1], ['0%', '20%', '40%', '60%', '80%', '100%'])
    style(ax)
    for y, v in [(1, .8), (0, .2)]: ax.text(v + .025, y, f'{int(v*100)}%', va='center', color=DARK, fontproperties=font(24))
    save(fig, '01_weights')

    x = np.linspace(0, 1, 101)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(x, .17*x, color=OLIVE, lw=3, label='PACE')
    ax.plot(x, .8*(1-x), color=GREEN, lw=3, label='POWER')
    ax.set_xlabel('지형 경사 정규화값', fontproperties=font(14), color=INK)
    ax.set_ylabel('경사 항의 패널티', fontproperties=font(14), color=INK)
    ax.set_ylim(0, 1); style(ax)
    ax.legend(frameon=False, prop=font(14))
    save(fig, '02_slope_penalty_curve')

    fig, ax = plt.subplots(figsize=(9, 7))
    map_base(ax)
    edges = [e for e in D['edges'] if e['allowed']]
    collection = LineCollection([e['xy'] for e in edges], array=np.array([e['penalty'] for e in edges]),
                                cmap='YlGn', linewidths=.7, clim=(0, 1))
    ax.add_collection(collection)
    bar = fig.colorbar(collection, ax=ax, shrink=.62, pad=.02)
    bar.set_label('POWER 패널티 (낮을수록 선호)', fontproperties=font(12))
    save(fig, '03_power_cost_map')

    pair = D['pairs'][1]
    runs = [r for r in pair['runs'] if r['alpha'] == 3]
    fig, ax = plt.subplots(figsize=(8, 6))
    map_base(ax, [r['xy'] for r in runs])
    for run, color in zip(runs, [OLIVE, GREEN]):
        draw_route(ax, run, color, f"{run['purpose']}  {run['distance_m']/1000:.2f} km  /  {run['avg_slope_pct']:.1f}%")
    ax.legend(loc='lower left', frameon=False, prop=font(12))
    save(fig, '04_pace_power_routes')

    runs = [r for r in pair['runs'] if r['purpose'] == 'POWER']
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for ax, run, color in zip(axes, runs, ['#849E20', GREEN, DARK]):
        map_base(ax, [r['xy'] for r in runs]); draw_route(ax, run, color, '')
        ax.set_title(f"α={run['alpha']}\n{run['distance_m']/1000:.2f} km / 지형 경사 {run['avg_slope_pct']:.1f}%", fontproperties=font(14), color=DARK)
    save(fig, '05_alpha_routes')

    fig, ax = plt.subplots(figsize=(9, 4.6))
    names = ['이촌→가족공원', '가족공원→남산', '이촌→남산']
    xs = np.arange(3)
    for index, (purpose, color) in enumerate([('PACE', OLIVE), ('POWER', GREEN)]):
        vals = [next(r['avg_slope_pct'] for r in pair['runs'] if r['purpose'] == purpose and r['alpha'] == 3) for pair in D['pairs']]
        bars = ax.bar(xs + (index-.5)*.3, vals, width=.28, label=purpose, color=color)
        ax.bar_label(bars, fmt='%.1f%%', padding=5, fontproperties=font(13), color=INK)
    ax.set_xticks(xs, names); ax.set_ylim(0, 20)
    ax.set_ylabel('평균 지형 경사 (%)', fontproperties=font(13))
    style(ax); ax.legend(frameon=False, prop=font(13), loc='upper left')
    save(fig, '06_od_comparison')

    loop = next(p for p in D['loops'] if p['start'] == '남산 둘레길' and p['purpose'] == 'POWER')
    fig, axes = plt.subplots(1, 3, figsize=(14, 5))
    for index, (ax, entry, color) in enumerate(zip(axes, loop['courses'], [GREEN, OLIVE, DARK]), 1):
        map_base(ax, [c['xy'] for c in loop['courses']]); draw_route(ax, entry, color, '')
        s = entry['course']['summary']
        ax.set_title(f"추천 {index}   {s['distance_m']/1000:.2f} km\n지형 경사 {s['avg_slope_pct']:.1f}% / 패널티 {s['environment_penalty']:.3f}", fontproperties=font(14), color=DARK)
    save(fig, '07_power_loops')
    print('7개 통계/지도 자산 PNG·SVG 생성 완료')


if __name__ == '__main__':
    main()
