"""POWER 첨부 대조·고정 seed 경로 비교. 원본 DB·코스·추천 로그를 변경하지 않는다.

cd server && .venv/bin/python -m dalro_api.power_experiment --output ../artifacts/DALRO-POWER-2026-11-29
"""

import argparse
import csv
import hashlib
import io
import json
import tempfile
import zipfile
from pathlib import Path

import shapefile
from sqlalchemy import create_engine

from . import pace, power
from .config import SERVER_DIR
from .courses import PLACES, _geometry, build_course
from .db import session_factory
from .demo_seed import SEED_PATH, restore_seed
from .experiment import route_metrics
from .graph import Overlay, RoadGraph
from .routing import loop_candidates


def audit_attachment(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        member = next(n for n in archive.namelist() if n.endswith('.dbf'))
        reader = shapefile.Reader(dbf=io.BytesIO(archive.read(member)), encoding='cp949')
        fields = [f[0] for f in reader.fields[1:]]
        rows = [dict(zip(fields, row)) for row in reader.iterRecords()]
        reader.close()
    variants = {}
    for metric, weight in [('signal_nor', 0.2), ('stop_norm', 0.2), ('stop_norm', 0.17)]:
        for alpha in (3, 5):
            errors = [abs(r[f'po_co_a{alpha}'] - pace.cost(
                r['length_m'], 0.8 * (1 - r['slope_norm']) + weight * r[metric], alpha
            )) for r in rows]
            variants[f'{metric}:{weight}:a{alpha}'] = {
                'max_error': max(errors), 'mean_error': sum(errors) / len(errors),
                'matches_within_0_001': sum(e <= 0.001 for e in errors),
            }
    assert len(rows) == 4408
    for alpha in (3, 5):
        assert variants[f'signal_nor:0.2:a{alpha}']['matches_within_0_001'] == len(rows)
    assert max(abs(r['signal_nor'] - r['signal_cnt'] / 40) for r in rows) == 0
    return {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'rows': len(rows),
            'normalization': 'signal_nor = 원본 feature_signal_cnt / 40', 'variants': variants}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--attachment', type=Path, default=SERVER_DIR / 'data/raw/power_cost.zip')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    attachment = audit_attachment(args.attachment)
    with tempfile.TemporaryDirectory(prefix='dalro-power-experiment-') as tmp:
        database = restore_seed(SEED_PATH, Path(tmp))
        engine = create_engine(f'sqlite:///file:{database}?mode=ro&uri=true')
        with session_factory(engine)() as session:
            pace_graph = RoadGraph.load(session)
        graphs = {'PACE': pace_graph, 'POWER': pace_graph.for_purpose('POWER')}
        pairs = [
            ('이촌 한강공원 → 용산가족공원', PLACES[0][1], PLACES[2][1]),
            ('용산가족공원 → 남산 둘레길', PLACES[2][1], PLACES[1][1]),
            ('이촌 한강공원 → 남산 둘레길', PLACES[0][1], PLACES[1][1]),
        ]
        results, loops = [], []
        for label, start, end in pairs:
            runs = []
            for purpose, graph in graphs.items():
                overlay = Overlay(graph)
                a, b = graph.snap(start, overlay), graph.snap(end, overlay)
                assert a is not None and b is not None
                for alpha in ((3,) if purpose == 'PACE' else (0, 3, 5)):
                    run = route_metrics(overlay, a.node, b.node, alpha)
                    # A*와 Dijkstra 최소 비용을 같은 그래프·같은 α로 대조한다.
                    tree, _ = overlay.search(a.node, None, alpha=alpha)
                    assert abs(tree[b.node] - run['cost']) < 1e-6
                    runs.append({'purpose': purpose, **run})
            results.append({'label': label, 'runs': runs})
        for label, start in PLACES:
            for purpose, graph in graphs.items():
                overlay = Overlay(graph)
                snap = graph.snap(start, overlay)
                candidates = loop_candidates(overlay, snap.node, 5000, 0.1)
                loops.append({'start': label, 'purpose': purpose, 'target_distance_m': 5000,
                              'courses': [dict(course=build_course(
                                  overlay, c, route_type='loop', time_of_day='day', start_label=label
                              ), xy=_geometry(overlay, c)[1], cost=c.cost,
                                  selection_cost=c.selection_cost, overlap=c.overlap, error=c.error)
                                  for c in candidates]})
        graph = graphs['POWER']
        result = {
            'date': '2026-11-29', 'algorithm_version': power.ALGORITHM_VERSION,
            'network_version': graph.version, 'seed_sha256': hashlib.sha256(SEED_PATH.read_bytes()).hexdigest(),
            'attachment': attachment, 'pairs': results, 'loops': loops,
            'network': {'edges': len(graph.edges), 'nodes': len(graph.nodes_xy),
                        'pace_allowed_edges': sum(e.allowed for e in pace_graph.edges),
                        'power_allowed_edges': sum(e.allowed for e in graph.edges),
                        'additional_slope_excluded_edges': sum(a.allowed and not b.allowed for a, b in zip(pace_graph.edges, graph.edges)),
                        'power_stats': graph.stats},
            'edges': [{'xy': e.xy, 'allowed': e.allowed, 'penalty': e.penalty,
                       'slope_pct': e.slope_pct} for e in graph.edges],
            'method': '고정 3 OD 전체 결과. 실제 주행이 아닌 서버 계산. POWER α 비교는 같은 경사 유효 그래프. PACE는 기존 통행 정책.',
        }
        engine.dispose()
    (args.output / 'experiments.json').write_text(json.dumps(result, ensure_ascii=False) + '\n')
    fields = ['pair', 'purpose', 'alpha', 'distance_m', 'avg_slope_pct', 'signal_count',
              'crossing_count', 'environment_penalty', 'cost']
    with (args.output / 'comparison.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for pair in results:
            for run in pair['runs']:
                writer.writerow({'pair': pair['label'], **{k: run[k] for k in fields[1:]}})
    # 앱 계약 검사 대상은 앱 기본 α=3 코스. α=0/5는 별도 실험 결과다.
    batches = [{
        'request': {'schema_version': '1.0', 'purpose': loop['purpose'],
                    'start': dict(PLACES)[loop['start']], 'target_distance_m': 5000,
                    'route_type': 'loop', 'time_of_day': 'day', 'distance_tolerance_ratio': 0.1},
        'response': {'schema_version': '1.0', 'request_id': f'power-local-verification-{i}',
                     'courses': [entry['course'] for entry in loop['courses']]},
    } for i, loop in enumerate(loops)]
    (args.output / 'recommendation-batches.json').write_text(json.dumps(batches, ensure_ascii=False))
    print(json.dumps({'attachment': attachment, 'network': result['network'],
                      'pairs': [{'label': p['label'], 'runs': [{k: r[k] for k in fields[1:]} for r in p['runs']]} for p in results],
                      'loop_counts': [{'start': p['start'], 'purpose': p['purpose'], 'count': len(p['courses'])} for p in loops]}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
