from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
import shapely

from conftest import ORIGIN, loop_request
from dalro_api import night, security_lights
from dalro_api.graph import Overlay
from dalro_api.routing import measure


def lit_graph(client):
    graph = client.app.state.service.graph
    # 합성 격자에서 북쪽 행 전체를 20m 간격 등록 가로등으로 구성한다.
    row = sorted({tuple(e.xy[0]) for e in graph.edges if e.edge_id.endswith('_9_h')})
    y = row[0][1]
    x0, x1 = min(p[0] for p in graph.nodes_xy), max(p[0] for p in graph.nodes_xy)
    lamps = [shapely.Point(x0 + i * 20, y) for i in range(int((x1-x0)/20)+1)]
    graph.facilities['streetlight'] = shapely.STRtree(lamps)
    derived = graph.for_purpose('NIGHT')
    client.app.state.service.graphs['NIGHT'] = derived
    return graph, derived


def test_proximity_is_union_length_not_lamp_count_or_real_brightness():
    lamps = shapely.STRtree([shapely.Point(0, 0), shapely.Point(0, 0)])
    assert night.proximity_ratio([(0, 0), (100, 0)], lamps) == pytest.approx(.2)
    assert night.proximity_ratio([(0, 0), (100, 0), (0, 0)], lamps) == pytest.approx(.2)
    assert night.proximity_ratio([(100, 100), (200, 100)], lamps) == 0
    assert night.proximity_ratio([(0, 0), (100, 0)], None) is None
    path = shapely.LineString([(0, 0), (100, 0)])
    assert len(night.streetlight_positions(path, lamps)) == 1  # 중복 관리점은 하나로 그림
    assert night.streetlight_positions(path, shapely.STRtree([shapely.Point(0, 21)])) == []
    assert night.streetlight_positions(path, None) is None
    assert night.penalty(1, 0, 0) == 0
    assert night.penalty(0, 0, 0) == .7
    assert night.penalty(0, None, 1) == pytest.approx(1)
    assert night.penalty(.5, .4, .2) == pytest.approx(.45)


def test_split_recomputes_coverage_and_preserves_additive_cost(client):
    graph = client.app.state.service.graph
    e = graph.edges[0]
    graph.facilities['streetlight'] = shapely.STRtree([shapely.Point(e.xy[0])])
    derived = graph.for_purpose('NIGHT')
    source = derived.edges[0]
    overlay = Overlay(derived)
    overlay.split(0, 25)
    halves = list(overlay.edges.values())
    assert halves[0].light_proximity_ratio == pytest.approx(.8)
    assert halves[1].light_proximity_ratio == 0
    assert sum(h.cost for h in halves) == pytest.approx(source.cost)
    assert sum(h.length*h.light_proximity_ratio for h in halves) == pytest.approx(source.length*.2)
    assert graph.edges[0].light_proximity_ratio is None


def test_yongsan_security_lights_enrich_only_night(client, monkeypatch):
    base = client.app.state.service.graph
    base.base_version = security_lights.BASE_NETWORK_VERSION
    start, end = base.edges[0].xy[0], base.edges[0].xy[-1]
    base.facilities["streetlight"] = shapely.STRtree(shapely.points([start]))
    outside = (base.service_area.bounds[2] + 1, end[1])
    monkeypatch.setattr(security_lights, "load_points", lambda: shapely.points([start, end, outside]))

    night_graph = base.for_purpose("NIGHT")
    assert len(night_graph.facilities["streetlight"].geometries) == 2
    assert night_graph.edges[0].light_proximity_ratio > night.proximity_ratio(
        base.edges[0].xy, base.facilities["streetlight"]
    )
    assert security_lights.SOURCE in night_graph.sources
    assert security_lights.SOURCE not in base.sources
    assert base.for_purpose("POWER").facilities is base.facilities
    assert len(base.facilities["streetlight"].geometries) == 1


def test_night_prefers_registered_lamp_corridor_preserves_exclusions_and_astar(client):
    base, graph = lit_graph(client)
    base.edges[0] = replace(base.edges[0], allowed=False)
    assert base.for_purpose('NIGHT').edges[0].allowed is False
    a, b = (ORIGIN[0]-.004, ORIGIN[1]), (ORIGIN[0]+.004, ORIGIN[1])
    coverages = []
    for current in (base, graph):
        o = Overlay(current)
        start, end = current.snap(a, o), current.snap(b, o)
        dist, parent = o.search(start.node, end.node)
        tree, _ = o.search(start.node, None)
        assert dist[end.node] == pytest.approx(tree[end.node])
        candidate = measure(o, o.path(parent, start.node, end.node), None)
        edges = [o.edge(e) for e, _ in candidate.steps]
        coverages.append(sum(night.proximity_ratio(e.xy, base.facilities['streetlight'])*e.length for e in edges)/candidate.length)
        assert candidate.cost >= candidate.length
    assert coverages[1] > coverages[0]


@pytest.mark.parametrize('route_type', ['loop', 'straight'])
def test_night_api_real_metadata_coverage_and_saved_detail(client, route_type):
    lit_graph(client)
    request = loop_request(purpose='NIGHT', time_of_day='night', route_type=route_type)
    if route_type == 'straight':
        request.update(end=[ORIGIN[0]+.004, ORIGIN[1]+.003], target_distance_m=None)
    response = client.post('/v1/courses/recommendations', json=request)
    assert response.status_code == 200
    courses = response.json()['courses']
    assert courses
    penalties = [course['summary']['environment_penalty'] for course in courses]
    assert penalties == sorted(penalties)
    assert penalties[-1] <= client.app.state.service.graphs['NIGHT'].stats['mean_penalty']
    for c in courses:
        assert c['purpose'] == 'NIGHT' and c['is_mock'] is False
        assert c['id'].startswith('night-'+route_type+'-')
        assert c['algorithm_version'] == night.ALGORITHM_VERSION
        assert 0 <= c['summary']['light_proximity_ratio'] <= 1
        assert c['summary']['elevation_gain_m'] is None
        assert any(r['code'] == 'lighting' and '실제 밝기' in r['description'] for r in c['reasons'])
        assert client.get('/v1/courses/'+c['id']).json() == c


def test_night_missing_lamp_dataset_is_503_and_day_is_422(client):
    assert client.post('/v1/courses/recommendations', json=loop_request(purpose='NIGHT')).status_code == 422
    response = client.post('/v1/courses/recommendations', json=loop_request(purpose='NIGHT', time_of_day='night'))
    assert response.status_code == 503
    assert '가로등 위치 자료가 없어' in response.json()['detail']
    assert client.post('/v1/courses/recommendations', json=loop_request()).status_code == 200


def test_simultaneous_night_recommendations_can_store_the_same_course(client):
    lit_graph(client)
    request = loop_request(purpose="NIGHT", time_of_day="night")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(client.post, "/v1/courses/recommendations", json=request) for _ in range(3)]
        responses = [future.result() for future in futures]
    assert all(response.status_code == 200 for response in responses)
    bodies = [response.json() for response in responses]
    assert len({body["request_id"] for body in bodies}) == 3
    assert bodies[0]["courses"]
    assert all(body["courses"] == bodies[0]["courses"] for body in bodies)
    assert client.get("/v1/courses/" + bodies[0]["courses"][0]["id"]).json() == bodies[0]["courses"][0]
