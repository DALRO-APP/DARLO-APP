"""선택 목적(PACE/POWER/NIGHT)의 비용으로 루프·편도 후보를 만든다.

루프: 출발점 S에서 두 방위의 반경 r 지점 근처 노드 A·B를 경유점으로
S→A→B→S를 선택 목적 비용 최단경로로 잇는다. 앞 구간에서 쓴 도로는 비용을 높여
같은 길로 되돌아오는 것을 줄이고, r을 실제 길이에 맞춰 보정해 목표 거리에 맞춘다.
편도: S→E 최단경로와 앞 경로 도로에 비용을 높인 대안 경로.
"""

import math
from dataclasses import dataclass

from .config import PACE_ALPHA
from .graph import Overlay, Step

REUSE_FACTOR = 4.0
CIRCUITY = 1.3  # 도로 길이 / 직선 삼각형 둘레 초기 추정
BEARINGS = range(0, 360, 30)
MAX_OVERLAP = 0.3
OVERLAP_WEIGHT = 1.0
DISTANCE_WEIGHT = 0.5
MAX_SIMILARITY = 0.5
STRAIGHT_MAX_DETOUR = 1.5
PREFERENCE_BEARINGS = range(0, 360, 10)
PREFERENCE_TURNS = (60, 90, 120)
PREFERENCE_ALPHAS = (PACE_ALPHA, 9.0)


@dataclass
class Candidate:
    steps: list[Step]
    length: float
    cost: float
    overlap: float
    error: float

    @property
    def selection_cost(self) -> float:
        # 팀 비용(길이당 C(e))에 반복 구간·거리 오차를 더한 정렬 기준
        return self.cost / self.length + OVERLAP_WEIGHT * self.overlap + DISTANCE_WEIGHT * abs(self.error)


def remove_spurs(steps: list[Step]) -> list[Step]:
    """경유점이 막다른 길에 붙어 생긴 '갔다가 바로 되돌아오기'를 없앤다."""
    out: list[Step] = []
    for step in steps:
        if out and out[-1][0] == step[0] and out[-1][1] != step[1]:
            out.pop()
        else:
            out.append(step)
    return out


def measure(overlay: Overlay, steps: list[Step], target: float | None) -> Candidate:
    length = cost = repeated = 0.0
    seen: set[str] = set()
    for e, _ in steps:
        edge = overlay.edge(e)
        length += edge.length
        cost += edge.cost
        if edge.edge_id in seen:
            repeated += edge.length
        seen.add(edge.edge_id)
    length = max(length, 1e-9)
    error = 0.0 if target is None else (length - target) / target
    return Candidate(steps, length, cost, repeated / length, error)


def similarity(overlay: Overlay, a: Candidate, b: Candidate) -> float:
    """두 경로가 공유하는 도로 길이 비율(짧은 쪽 기준)."""
    la = {overlay.edge(e).edge_id: overlay.edge(e).length for e, _ in a.steps}
    lb = {overlay.edge(e).edge_id: overlay.edge(e).length for e, _ in b.steps}
    shared = sum(min(la[k], lb[k]) for k in la.keys() & lb.keys())
    return shared / max(1e-9, min(sum(la.values()), sum(lb.values())))


def average_penalty(overlay: Overlay, candidate: Candidate) -> float:
    """응답에 표시하는 반올림 전 길이 가중 평균. 탐색용 α·재사용 배율과 무관하다."""
    return sum(overlay.edge(e).length * overlay.edge(e).penalty for e, _ in candidate.steps) / candidate.length


def pick(
    overlay: Overlay, candidates: list[Candidate], count: int, *, max_similarity: float = MAX_SIMILARITY,
) -> list[Candidate]:
    if overlay.graph.purpose in ("POWER", "NIGHT"):
        # 도로망 평균 이하를 우선한다. 해당 후보가 없으면 조건에 맞는 최저 패널티 코스 하나를 보여 준다.
        mean_penalty = overlay.graph.stats["mean_penalty"]
        scored = [(c, average_penalty(overlay, c)) for c in candidates]
        scored.sort(key=lambda item: (item[1], item[0].overlap, abs(item[0].error), item[0].length))
        ordered = [c for c, penalty in scored if penalty <= mean_penalty + 1e-12]
        if not ordered and scored:
            return [scored[0][0]]
    else:
        ordered = sorted(candidates, key=lambda c: c.selection_cost)
    chosen: list[Candidate] = []
    for candidate in ordered:
        if all(similarity(overlay, candidate, other) <= max_similarity for other in chosen):
            chosen.append(candidate)
        if len(chosen) == count:
            break
    return chosen


def _penalized(steps: list[Step], weights: dict[int, float]) -> dict[int, float]:
    out = dict(weights)
    for e, _ in steps:
        out[e] = REUSE_FACTOR
    return out


def loop_candidates(overlay: Overlay, start: int, target_m: float, tolerance: float, count: int = 3):
    preference = overlay.graph.purpose in ("POWER", "NIGHT")
    alphas = PREFERENCE_ALPHAS if preference else (PACE_ALPHA,)
    turns = PREFERENCE_TURNS if preference else (60,)
    bearings = PREFERENCE_BEARINGS if preference else BEARINGS
    candidates: list[Candidate] = []
    for alpha in alphas:
        tree_dist, tree_parent = overlay.search(start, None, alpha=alpha)
        for turn in turns:
            candidates.extend(_loop_pool(
                overlay, start, target_m, tolerance, tree_dist, tree_parent,
                bearings=bearings, turn=turn, alpha=alpha,
            ))
    return pick(overlay, candidates, count)


def _loop_pool(
    overlay: Overlay, start: int, target_m: float, tolerance: float,
    tree_dist: dict[int, float], tree_parent: dict[int, tuple[int, int]],
    *, bearings: range, turn: float, alpha: float,
) -> list[Candidate]:
    sx, sy = overlay.xy(start)
    initial_radius = target_m / ((2 + 2 * math.sin(math.radians(turn / 2))) * CIRCUITY)
    candidates: list[Candidate] = []
    for bearing in bearings:
        radius = initial_radius
        for _ in range(4):
            waypoints = []
            for angle in (bearing, bearing + turn):
                rad = math.radians(angle)
                waypoints.append(overlay.nearest_node((sx + radius * math.sin(rad), sy + radius * math.cos(rad))))
            a, b = waypoints
            if len({start, a, b}) < 3 or a not in tree_dist:
                break
            leg1 = overlay.path(tree_parent, start, a)
            weights = _penalized(leg1, {})
            _, parent = overlay.search(a, b, weights, alpha=alpha)
            leg2 = overlay.path(parent, a, b)
            if leg2 is None:
                break
            weights = _penalized(leg2, weights)
            _, parent = overlay.search(b, start, weights, alpha=alpha)
            leg3 = overlay.path(parent, b, start)
            if leg3 is None:
                break
            candidate = measure(overlay, remove_spurs(leg1 + leg2 + leg3), target_m)
            if abs(candidate.error) <= tolerance:
                if candidate.overlap <= MAX_OVERLAP:
                    candidates.append(candidate)
                break
            radius *= min(2.0, max(0.5, target_m / candidate.length))
    return candidates


def straight_candidates(overlay: Overlay, start: int, end: int, count: int = 3):
    if overlay.graph.purpose in ("POWER", "NIGHT"):
        return _preference_straight_candidates(overlay, start, end, count)
    candidates: list[Candidate] = []
    weights: dict[int, float] = {}
    for _ in range(count + 2):
        _, parent = overlay.search(start, end, weights)
        steps = overlay.path(parent, start, end)
        if not steps:
            break
        candidate = measure(overlay, steps, None)
        if candidates and candidate.length > candidates[0].length * STRAIGHT_MAX_DETOUR:
            break
        candidates.append(candidate)
        weights = _penalized(steps, weights)
    # 편도는 첫 경로(목적별 비용 최소)를 먼저 두고 서로 충분히 다른 대안만 남긴다.
    chosen: list[Candidate] = []
    for candidate in candidates:
        if all(similarity(overlay, candidate, other) <= 0.8 for other in chosen):
            chosen.append(candidate)
        if len(chosen) == count:
            break
    return chosen


def _preference_straight_candidates(overlay: Overlay, start: int, end: int, count: int) -> list[Candidate]:
    # 실제 최단 거리로 우회 상한을 고정한다. 탐색 가중치에 따라 상한을 늘리지 않는다.
    _, parent = overlay.search(start, end, alpha=0)
    steps = overlay.path(parent, start, end)
    if not steps:
        return []
    shortest = measure(overlay, steps, None)
    limit = shortest.length * STRAIGHT_MAX_DETOUR
    candidates = [shortest]
    for alpha in PREFERENCE_ALPHAS:
        weights: dict[int, float] = {}
        for _ in range(count + 2):
            _, parent = overlay.search(start, end, weights, alpha=alpha)
            steps = overlay.path(parent, start, end)
            if not steps:
                break
            candidate = measure(overlay, steps, None)
            if candidate.length <= limit + 1e-6 and candidate.overlap <= MAX_OVERLAP:
                candidates.append(candidate)
            # 한 대안이 길이를 넘더라도 다른 탐색의 짧은 후보를 놓치지 않는다.
            weights = _penalized(steps, weights)
    return pick(overlay, candidates, count, max_similarity=0.8)
