"""등록 가로등·보안등 위치 근접 선호 시제품. 조도·점등·안전 판정이 아니다.

팀 NIGHT 가중치가 없어 70/20/10을 시연 가정으로 둔다. 20m도 공간분석
거리 가정이며 가로등의 실제 광도달 거리나 법정 기준을 뜻하지 않는다.
"""

import shapely

from .geo import to_lonlat

ALGORITHM_VERSION = "night-lamp20-slope-stop-a3-v4"
PROXIMITY_M = 20.0
LIGHT_WEIGHT, SLOPE_WEIGHT, STOP_WEIGHT = 0.7, 0.2, 0.1


def streetlight_positions(line, lights):
    if lights is None:
        return None
    hits = lights.query(line, predicate="dwithin", distance=PROXIMITY_M)
    return sorted(set(to_lonlat(shapely.get_coordinates(lights.geometries[hits]).tolist())))


def proximity_ratio(xy, lights) -> float | None:
    if lights is None:
        return None
    line = shapely.LineString(xy)
    if line.length == 0:
        return 0.0
    indices = lights.query(line, predicate="dwithin", distance=PROXIMITY_M)
    if not len(indices):
        return 0.0
    buffers = shapely.buffer(lights.geometries[indices], PROXIMITY_M, quad_segs=16)
    # 같은 구간을 왕복한 길이도 분모·분자에서 같은 횟수로 센다.
    # LineString 전체 intersection은 중복 부분을 합쳐 버릴 수 있다.
    segments = shapely.linestrings([[a, b] for a, b in zip(xy, xy[1:])])
    covered = float(shapely.length(shapely.intersection(segments, shapely.union_all(buffers))).sum())
    return min(1.0, max(0.0, float(covered / line.length)))


def penalty(coverage: float | None, slope_norm: float | None, stop_norm: float) -> float:
    if coverage is None:
        return 1.0  # 데이터 부재 시 서비스가 추천을 503으로 차단한다.
    slope = 1.0 if slope_norm is None else slope_norm
    return LIGHT_WEIGHT * (1 - coverage) + SLOPE_WEIGHT * slope + STOP_WEIGHT * stop_norm
