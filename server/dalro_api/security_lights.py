"""용산구 보안등 위치를 고정 도로망의 NIGHT 조명 자료에 더한다."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely

from .geo import to_xy

BASE_NETWORK_VERSION = "yongsan-verified-988cb48a"
SEED_PATH = Path(__file__).resolve().parents[1] / "seed" / "yongsan-security-lights.json.gz"
SOURCE = {
    "layer": "security_light",
    "source": "공공데이터포털 전국보안등정보표준데이터 · 서울특별시 용산구",
    "license": "이용허락범위 제한 없음",
    "url": "https://www.data.go.kr/data/15017320/standard.do",
    "reference_date": "2026-11-02",
}


@lru_cache(maxsize=1)
def load_points():
    with gzip.open(SEED_PATH, "rt", encoding="utf-8") as file:
        data = json.load(file)
    return shapely.points(to_xy(data["coordinates"]))


def combine_lights(streetlights, area):
    """같은 위치는 하나로 보고 구 경계 안의 보안등만 사용한다."""
    points = load_points()
    points = points[shapely.covers(area, points)]
    if not len(points):
        return streetlights
    coordinates = shapely.get_coordinates(points)
    if streetlights is not None:
        coordinates = np.concatenate((shapely.get_coordinates(streetlights.geometries), coordinates))
    return shapely.STRtree(shapely.points(np.unique(coordinates, axis=0)))


def export_points(csv_path: Path, output: Path):
    raw = csv_path.read_bytes()
    records = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    coordinates = set()
    for row in records:
        if row["관리기관명"] != "서울특별시 용산구청" or row["데이터기준일자"] != SOURCE["reference_date"]:
            raise ValueError("검증한 용산구 보안등 파일의 관리기관 또는 기준일과 다릅니다.")
        lon, lat = float(row["경도"]), float(row["위도"])
        if not (126 < lon < 128 and 37 < lat < 38):
            raise ValueError(f"서울 위경도 범위를 벗어난 보안등 좌표: {(lon, lat)}")
        coordinates.add((lon, lat))
    if not coordinates:
        raise ValueError("보안등 좌표가 비어 있습니다.")
    data = {
        "source": SOURCE,
        "source_rows": len(records),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "coordinates": sorted(coordinates),
    }
    output.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))
    return len(records), len(coordinates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path, default=SEED_PATH)
    args = parser.parse_args()
    rows, unique = export_points(args.csv, args.output)
    print(f"용산구 보안등 {rows:,}행 → 고유 좌표 {unique:,}개")
