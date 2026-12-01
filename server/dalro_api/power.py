"""팀 power_cost.zip의 실제 계산식을 재현하는 지형 경사 선호형 POWER.

첨부의 4,408행은 0.8*(1-slope_norm) + 0.2*signal_nor와 일치한다.
본문의 0.17 또는 stop_norm과는 다르다. signal_nor는 원본 피처의
부착대 수를 전체 원본 피처의 최댓값(현재 40)으로 나눈 값이다.
지형 경사는 진행 방향이 없으며 실제 오르막/상승고도를 뜻하지 않는다.
"""

from .config import POWER_SIGNAL_WEIGHT, POWER_SLOPE_WEIGHT

ALGORITHM_VERSION = "power-terrain-signal-a3-v1"


def penalty(signal_norm: float, slope_norm: float | None) -> float:
    # 미측정은 선호하지 않는다. POWER 그래프에서는 해당 간선을 아예 제외한다.
    if slope_norm is None:
        return 1.0
    return POWER_SLOPE_WEIGHT * (1.0 - slope_norm) + POWER_SIGNAL_WEIGHT * signal_norm
