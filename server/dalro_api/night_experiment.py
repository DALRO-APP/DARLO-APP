"""고정 seed의 PACE/NIGHT 비교. 원본 DB·추천 로그를 변경하지 않는다."""
import argparse
import csv
import hashlib
import json
import tempfile
from pathlib import Path

from sqlalchemy import create_engine

from . import night
from .courses import PLACES, _geometry, build_course
from .db import session_factory
from .demo_seed import SEED_PATH, restore_seed
from .experiment import route_metrics
from .graph import Overlay, RoadGraph
from .routing import loop_candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='dalro-night-') as tmp:
        database = restore_seed(SEED_PATH, Path(tmp))
        engine = create_engine(f'sqlite:///file:{database}?mode=ro&uri=true')
        with session_factory(engine)() as session:
            base = RoadGraph.load(session)
        graphs = {'PACE': base, 'NIGHT': base.for_purpose('NIGHT')}
        lamps = base.facilities['streetlight']
        assert lamps is not None
        pairs = [(PLACES[a][0]+' → '+PLACES[b][0], PLACES[a][1], PLACES[b][1]) for a,b in [(0,2),(2,1),(0,1)]]
        results, loops = [], []
        for label, start, end in pairs:
            runs = []
            for purpose, graph in graphs.items():
                o = Overlay(graph)
                a, b = graph.snap(start,o), graph.snap(end,o)
                assert a and b
                for alpha in ((3,) if purpose == 'PACE' else (0,3,5)):
                    run = route_metrics(o,a.node,b.node,alpha)
                    dist,_ = o.search(a.node,None,alpha=alpha)
                    assert abs(dist[b.node]-run['cost']) < 1e-6
                    run['light_proximity_ratio'] = night.proximity_ratio(run['xy'],lamps)
                    runs.append({'purpose':purpose,**run})
            results.append({'label':label,'runs':runs})
        for label,start in PLACES:
            for purpose,graph in graphs.items():
                o = Overlay(graph)
                a = graph.snap(start,o)
                cs = loop_candidates(o,a.node,5000,.1)
                courses=[]
                for c in cs:
                    course=build_course(o,c,route_type='loop',time_of_day='night',start_label=label)
                    xy=_geometry(o,c)[1]
                    courses.append(dict(course=course,xy=xy,cost=c.cost,overlap=c.overlap,error=c.error,
                                        light_proximity_ratio=night.proximity_ratio(xy,lamps)))
                loops.append({'start':label,'purpose':purpose,'courses':courses})
        payload={'date':'2026-11-30','algorithm_version':night.ALGORITHM_VERSION,
                 'network_version':base.version,'seed_sha256':hashlib.sha256(SEED_PATH.read_bytes()).hexdigest(),
                 'method':{'weights':{'lamp_proximity':.7,'slope':.2,'stops':.1},'weight_status':'시연 가정·팀 AHP 아님',
                           'proximity_m':20,'alpha':3,'lamps':len(lamps.geometries)},
                 'sources':base.sources,'pairs':results,'loops':loops,
                 'lamps_xy':[[p.x,p.y] for p in lamps.geometries],
                 'edges':[{'xy':e.xy,'coverage':e.light_proximity_ratio,'penalty':e.penalty} for e in graphs['NIGHT'].edges
                          if e.allowed and graphs['NIGHT'].component[e.u]==0]}
        (args.output/'experiments.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
        fields=['pair','purpose','alpha','distance_m','light_proximity_ratio','light_count','avg_slope_pct','environment_penalty']
        with (args.output/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
            for pair in results:
                for run in pair['runs']:writer.writerow({'pair':pair['label'],**{k:run[k] for k in fields[1:]}})
        batches=[{'schema_version':'1.0','request_id':f'night-experiment-{i}','courses':[c['course'] for c in b['courses']]} for i,b in enumerate(loops)]
        (args.output/'recommendation-batches.json').write_text(json.dumps(batches,ensure_ascii=False,indent=2)+'\n')
        for pair in results:
            print(pair['label'],[(r['purpose'],r['alpha'],round(r['distance_m']),round(r['light_proximity_ratio']*100,1)) for r in pair['runs']])
        print('loop_counts',[(b['start'],b['purpose'],len(b['courses'])) for b in loops])
        engine.dispose()


if __name__ == '__main__':
    main()
