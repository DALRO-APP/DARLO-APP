import type { Course, Position } from "../domain/contracts";
import data from "../data/terrain-map.json";

export const terrain = data;
const radius = 6378137;
export function terrainPoint([lon, lat]: Position): Position {
  const safeLat = Math.max(-85, Math.min(85, lat));
  return [
    (radius * lon * Math.PI) / 180 - terrain.origin[0]!,
    terrain.origin[1]! -
      radius * Math.log(Math.tan(Math.PI / 4 + (safeLat * Math.PI) / 360)),
  ];
}

export function powerTerrainPaths(course: Course | undefined) {
  const directions = course?.terrain_directions;
  if (
    course?.purpose !== "POWER" ||
    !directions?.some((value) => value !== null)
  )
    return null;

  const projected = course.geometry.coordinates.map(terrainPoint);
  const paths = { up: "", down: "", base: "" };
  let previous: keyof typeof paths | undefined;
  directions.forEach((direction, i) => {
    const key = direction === "up" || direction === "down" ? direction : "base";
    if (key !== previous) paths[key] += `M${projected[i]!.join(",")}`;
    paths[key] += `L${projected[i + 1]!.join(",")}`;
    previous = key;
  });
  return paths;
}

export function nightLightingPath(
  route: readonly Position[],
  streetlights: readonly Position[] | null | undefined,
) {
  if (!streetlights?.length) return "";
  const lamps = streetlights.map((position) => {
    const [x, y] = terrainPoint(position);
    const radius = 20 / Math.cos((position[1] * Math.PI) / 180);
    return { x, y, radiusSquared: radius * radius };
  });
  const projected = route.map(terrainPoint);
  let path = "";
  let reachesVertex = false;
  for (let i = 1; i < projected.length; i++) {
    const [x, y] = projected[i - 1]!;
    const [nextX, nextY] = projected[i]!;
    const dx = nextX - x;
    const dy = nextY - y;
    const lengthSquared = dx * dx + dy * dy;
    if (!lengthSquared) continue;

    const intervals: [number, number][] = [];
    for (const lamp of lamps) {
      const offsetX = lamp.x - x;
      const offsetY = lamp.y - y;
      const cross = offsetX * dy - offsetY * dx;
      const radiusAlongLine =
        lamp.radiusSquared - (cross * cross) / lengthSquared;
      if (radiusAlongLine <= 0) continue;
      const center = (offsetX * dx + offsetY * dy) / lengthSquared;
      const half = Math.sqrt(radiusAlongLine / lengthSquared);
      const start = Math.max(0, center - half);
      const end = Math.min(1, center + half);
      if (start < end) intervals.push([start, end]);
    }

    // 같은 경로 구간에서 겹치는 범위를 합치고, 다음 꼭짓점까지 이어지면 한 선으로 그린다.
    intervals.sort((a, b) => a[0] - b[0]);
    const merged: [number, number][] = [];
    for (const interval of intervals) {
      const previous = merged.at(-1);
      if (previous && interval[0] <= previous[1]) {
        previous[1] = Math.max(previous[1], interval[1]);
      } else {
        merged.push(interval);
      }
    }
    const pointAt = (fraction: number) =>
      `${x + dx * fraction},${y + dy * fraction}`;
    for (const [start, end] of merged) {
      if (start !== 0 || !reachesVertex) path += `M${pointAt(start)}`;
      path += `L${pointAt(end)}`;
      reachesVertex = end === 1;
    }
    if (!merged.length) reachesVertex = false;
  }
  return path;
}

export type Camera = { x: number; y: number; width: number; height: number };
export function fitTerrain(points: Position[], aspect: number): Camera {
  const projected = points.length
    ? points.map(terrainPoint)
    : [[terrain.width / 2, terrain.height / 2]];
  const xs = projected.map((p) => p[0]!);
  const ys = projected.map((p) => p[1]!);
  const left = Math.min(...xs),
    right = Math.max(...xs);
  const top = Math.min(...ys),
    bottom = Math.max(...ys);
  const height = Math.max(
    ((right - left) * 1.45) / aspect,
    (bottom - top) * 1.65,
    2100,
  );
  const width = height * aspect;
  return {
    x: (left + right - width) / 2,
    y: (top + bottom - height) / 2,
    width,
    height,
  };
}
export function zoomTerrain(camera: Camera, factor: number): Camera {
  const width = Math.min(24000, Math.max(450, camera.width * factor));
  const height = (camera.height * width) / camera.width;
  return {
    x: camera.x + (camera.width - width) / 2,
    y: camera.y + (camera.height - height) / 2,
    width,
    height,
  };
}

// 손가락 중심의 지도 좌표를 고정한 채 핀치 확대와 이동을 함께 반영한다.
export function transformTerrain(
  camera: Camera,
  factor: number,
  anchor: Position,
  nextAnchor: Position = anchor,
): Camera {
  const frame = zoomTerrain(camera, factor);
  return {
    ...frame,
    x: camera.x + anchor[0] * camera.width - nextAnchor[0] * frame.width,
    y: camera.y + anchor[1] * camera.height - nextAnchor[1] * frame.height,
  };
}
