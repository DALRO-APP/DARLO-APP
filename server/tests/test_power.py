from dataclasses import replace

import pytest
from sqlalchemy import select

from conftest import ORIGIN, loop_request
from dalro_api import pace, power
from dalro_api.db import make_engine, session_factory
from dalro_api.graph import Overlay, RoadGraph
from dalro_api.models import RoadEdge
from dalro_api.routing import measure


def test_power_reproduces_team_attachment_costs_and_does_not_reward_unknown_slope():
    # power_cost.zip의 신흥로7길과 부착대가 있는 130.32m 도로.
    assert pace.cost(375.17, power.penalty(0, 0.28523)) == pytest.approx(1018.755, abs=0.001)
    assert pace.cost(130.32, power.penalty(0.1, 0.189121)) == pytest.approx(391.756, abs=0.001)
    assert pace.cost(130.32, power.penalty(0.1, 0.189121), 5) == pytest.approx(566.047, abs=0.002)
    assert power.penalty(0, None) == 1
    assert power.penalty(0, 0) == 0.8
    assert power.penalty(0, 1) == 0


def test_power_builds_separate_snap_and_components_without_changing_pace(client):
    graph = client.app.state.service.graph
    before = [(e.penalty, e.allowed) for e in graph.edges]
    # 측정된 평지는 유지하고, 미측정 구간·이미 통행 제외된 구간을 재허용하지 않는다.
    graph.edges[0] = replace(graph.edges[0], slope_pct=None, slope_norm=None)
    graph.edges[1] = replace(graph.edges[1], slope_pct=0, slope_norm=0)
    graph.edges[2] = replace(graph.edges[2], allowed=False)
    derived = graph.for_purpose("POWER")
    assert derived.edges[0].allowed is False
    assert derived.edges[1].allowed is True
    assert derived.edges[2].allowed is False
    assert all(0 not in [e for _, e in neighbors] for neighbors in derived.adj)
    assert 0 not in derived._line_ref
    assert [(e.penalty, e.allowed) for e in graph.edges][3:] == before[3:]
    assert graph.edges[0].penalty == before[0][0]


def test_power_route_prefers_measured_hilly_alternative_and_astar_matches_dijkstra(database_url):
    engine = make_engine(database_url)
    sessions = session_factory(engine)
    with sessions() as session:
        for edge in session.scalars(select(RoadEdge)):
            if edge.edge_id.endswith('_9_h'):
                edge.slope_norm, edge.slope_deg = 0.8, 20
        session.commit()
        graph = RoadGraph.load(session)
    start, end = (ORIGIN[0] - 0.004, ORIGIN[1]), (ORIGIN[0] + 0.004, ORIGIN[1])
    slopes = []
    for current in (graph, graph.for_purpose("POWER")):
        overlay = Overlay(current)
        a, b = current.snap(start, overlay), current.snap(end, overlay)
        for alpha in (0, 3, 5):
            dist, parent = overlay.search(a.node, b.node, alpha=alpha)
            dijkstra, _ = overlay.search(a.node, None, alpha=alpha)
            assert dist[b.node] == pytest.approx(dijkstra[b.node])
        _, parent = overlay.search(a.node, b.node)
        steps = overlay.path(parent, a.node, b.node)
        candidate = measure(overlay, steps, None)
        slopes.append(sum(overlay.edge(e).slope_pct * overlay.edge(e).length for e, _ in steps) / candidate.length)
        if current.purpose == "POWER":
            assert any(overlay.edge(e).edge_id.endswith('_9_h') for e, _ in steps)
            assert candidate.cost >= candidate.length
    assert slopes[1] > slopes[0]
    engine.dispose()


@pytest.mark.parametrize("route_type", ["loop", "straight"])
def test_power_api_metadata_persistence_and_missing_metrics(client, route_type):
    request = loop_request(purpose="POWER", route_type=route_type)
    if route_type == "straight":
        request.update(end=[ORIGIN[0] + 0.004, ORIGIN[1] + 0.003], target_distance_m=None)
    response = client.post('/v1/courses/recommendations', json=request)
    assert response.status_code == 200
    courses = response.json()['courses']
    assert courses
    penalties = [course['summary']['environment_penalty'] for course in courses]
    assert penalties == sorted(penalties)
    assert penalties[-1] <= client.app.state.service.graphs['POWER'].stats['mean_penalty']
    for course in courses:
        assert course['purpose'] == 'POWER' and course['is_mock'] is False
        assert course['id'].startswith(f'power-{route_type}-')
        assert course['algorithm_version'] == power.ALGORITHM_VERSION
        assert course['summary']['elevation_gain_m'] is None
        assert any(r['code'] == 'hill' and '실제 오르막' in r['description'] for r in course['reasons'])
        assert not any(r['code'] == 'flat' for r in course['reasons'])
        saved = client.get('/v1/courses/' + course['id'])
        assert saved.status_code == 200 and saved.json() == course


@pytest.mark.parametrize('route_type', ['loop', 'straight'])
def test_power_returns_best_route_when_all_candidates_exceed_mean(client, route_type):
    graph = client.app.state.service.graphs['POWER']
    request = loop_request(purpose='POWER', route_type=route_type)
    if route_type == 'straight':
        request.update(end=[ORIGIN[0] + 0.004, ORIGIN[1] + 0.003], target_distance_m=None)
    graph.stats['mean_penalty'] = 1.0
    preferred = client.post('/v1/courses/recommendations', json=request)
    assert preferred.status_code == 200
    best = preferred.json()['courses'][0]
    assert best['summary']['environment_penalty'] > 0.5

    graph.stats['mean_penalty'] = 0.5
    fallback = client.post('/v1/courses/recommendations', json=request)
    assert fallback.status_code == 200
    assert fallback.json()['courses'] == [best]


def test_power_returns_empty_when_no_loop_fits_distance(client):
    response = client.post('/v1/courses/recommendations', json=loop_request(
        purpose='POWER', target_distance_m=20000,
    ))
    assert response.status_code == 200
    assert response.json()['courses'] == []


def test_power_has_no_snap_target_when_all_slopes_are_unknown(client):
    service = client.app.state.service
    source = service.graph
    source.edges = [replace(e, slope_pct=None, slope_norm=None) for e in source.edges]
    service.graphs['POWER'] = source.for_purpose('POWER')
    response = client.post('/v1/courses/recommendations', json=loop_request(purpose='POWER'))
    assert response.status_code == 422


@pytest.mark.parametrize('purpose', ['GREEN'])
def test_unimplemented_modes_remain_explicit_errors(client, purpose):
    assert client.post('/v1/courses/recommendations', json=loop_request(purpose=purpose)).status_code == 501
