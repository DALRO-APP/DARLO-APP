"""5m 지형 표고로 진행 방향의 높이 변화를 표시한다. 추천 비용과는 별개다."""

import hashlib
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from pyproj import Transformer

from .geo import Position

DEM_PATH = Path(__file__).resolve().parents[1] / "seed/yongsan-terrain-dem.npz"
NODATA = -32768


@dataclass(frozen=True)
class TerrainDem:
    heights_dm: np.ndarray
    transform: Transformer
    xll: float
    yll: float
    dx: float
    dy: float

    def elevations(self, x, y) -> np.ndarray:
        x, y = self.transform.transform(x, y)
        rows, cols = self.heights_dm.shape
        col = (x - self.xll) / self.dx - 0.5
        row = rows - 0.5 - (y - self.yll) / self.dy
        inside = (row >= 0) & (row < rows - 1) & (col >= 0) & (col < cols - 1)
        result = np.full(row.shape, np.nan)
        r, c = np.floor(row[inside]).astype(int), np.floor(col[inside]).astype(int)
        dr, dc = row[inside] - r, col[inside] - c
        a, b = self.heights_dm[r, c], self.heights_dm[r, c + 1]
        d, e = self.heights_dm[r + 1, c], self.heights_dm[r + 1, c + 1]
        measured = (a != NODATA) & (b != NODATA) & (d != NODATA) & (e != NODATA)
        z = ((a * (1 - dc) + b * dc) * (1 - dr) + (d * (1 - dc) + e * dc) * dr) / 10
        result[inside] = np.where(measured, z, np.nan)
        return result


@lru_cache(maxsize=1)
def load_dem() -> TerrainDem | None:
    try:
        with np.load(DEM_PATH, allow_pickle=False) as data:
            transform = Transformer.from_crs(5186, data["crs"].item(), always_xy=True)
            return TerrainDem(data["heights_dm"], transform, *map(float, data["grid"]))
    except FileNotFoundError:
        return None


def terrain_directions(xy: list[Position], dem: TerrainDem) -> list[str | None]:
    """좌표 사이마다 진행 방향을 분류한다. 짧은 구간은 앞뒤 약 10m씩 비교한다."""
    points = np.asarray(xy)
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    distances = np.r_[0, np.cumsum(lengths)]
    midpoint = (distances[:-1] + distances[1:]) / 2
    window = np.maximum(10, lengths / 2)
    start = np.maximum(0, midpoint - window)
    end = np.minimum(distances[-1], midpoint + window)

    def elevation_at(distance):
        return dem.elevations(*(np.interp(distance, distances, points[:, axis]) for axis in range(2)))

    changes = elevation_at(end) - elevation_at(start)
    minimum_change = np.maximum(0.3, (end - start) * 0.015)
    directions: list[str | None] = []
    for change, limit, length in zip(changes, minimum_change, lengths):
        if not np.isfinite(change) or length == 0:
            directions.append(None)
        elif change > limit:
            directions.append("up")
        elif change < -limit:
            directions.append("down")
        else:
            directions.append("level")
    return directions


def build_dem():
    """server/에서 python -m dalro_api.terrain_profile로 배포용 표고를 생성한다."""
    from .config import SERVER_DIR
    from .importer import extract
    from .map_assets import DEM_ZIP, read_ascii_dem

    source = SERVER_DIR / "data/raw" / DEM_ZIP
    with tempfile.TemporaryDirectory() as directory:
        files = extract(source, {"보간.tif", "보간.prj"}, Path(directory))
        grid, header = read_ascii_dem(files["보간.tif"])
        valid = np.isfinite(grid) & (grid != header["nodata_value"])
        heights = np.where(valid, np.rint(grid * 10), NODATA).astype(np.int16)
        np.savez_compressed(
            DEM_PATH, heights_dm=heights, crs=files["보간.prj"].read_text().strip(),
            grid=[header[k] for k in ("xllcorner", "yllcorner", "dx", "dy")],
            source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        )
    print(f"표고 자료 생성: {DEM_PATH.stat().st_size:,} bytes")


if __name__ == "__main__":
    build_dem()
