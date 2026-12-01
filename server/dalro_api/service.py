import time
import uuid
import shapely

from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

from .config import SNAP_RADIUS_M
from .courses import build_course, place_label, signal_positions
from .geo import to_xy
from .graph import Overlay, RoadGraph
from .models import RecommendationLog, StoredCourse
from .routing import loop_candidates, straight_candidates
from .schemas import Course, LoopRequest, StraightRequest
from .quality_review import course_needs_refresh
from .night import streetlight_positions
from .terrain_profile import load_dem, terrain_directions


class UnsupportedPurpose(Exception):
    pass


class NightDataUnavailable(Exception):
    pass


class StartNotCovered(Exception):
    pass


class RecommendationService:
    def __init__(self, graph: RoadGraph, sessions: sessionmaker[Session]):
        self.graph = graph
        self.graphs = {"PACE": graph, "POWER": graph.for_purpose("POWER"), "NIGHT": graph.for_purpose("NIGHT")}
        self.sessions = sessions

    def recommend(self, request: LoopRequest | StraightRequest) -> dict:
        if request.purpose not in self.graphs:
            raise UnsupportedPurpose(f"{request.purpose} 추천은 아직 서버에 구현되지 않았어요. 현재는 PACE·POWER·NIGHT를 지원합니다.")
        graph = self.graphs[request.purpose]
        if request.purpose == "NIGHT" and graph.facilities.get("streetlight") is None:
            raise NightDataUnavailable("가로등 위치 자료가 없어 NIGHT 추천을 만들 수 없어요. 자료를 확인한 뒤 다시 시도해 주세요.")
        began = time.perf_counter()
        overlay = Overlay(graph)
        for point in (request.start, getattr(request, "end", None)):
            if point is not None and not graph.in_service_area(point, margin_m=SNAP_RADIUS_M):
                raise StartNotCovered(f"베타 버전은 {graph.service_area_name} 안에서만 코스를 추천해요.")
        start = graph.snap(request.start, overlay)
        if start is None:
            raise StartNotCovered("출발지 50m 안에 탐색 가능한 용산구 도로가 없어요.")
        start_label = request.start_label or place_label(request.start, "선택한 출발지")
        if request.route_type == "loop":
            candidates = loop_candidates(
                overlay, start.node, request.target_distance_m, request.distance_tolerance_ratio
            )
            courses = [
                build_course(overlay, c, route_type="loop", time_of_day=request.time_of_day, start_label=start_label)
                for c in candidates
            ]
        else:
            end = graph.snap(request.end, overlay)
            if end is None:
                raise StartNotCovered("목적지 50m 안에 탐색 가능한 용산구 도로가 없어요.")
            end_label = request.end_label or place_label(request.end, "선택한 목적지")
            candidates = straight_candidates(overlay, start.node, end.node) if end.node != start.node else []
            courses = [
                build_course(
                    overlay,
                    c,
                    route_type="straight",
                    time_of_day=request.time_of_day,
                    start_label=start_label,
                    end_label=end_label,
                )
                for c in candidates
            ]
        seen: dict[str, int] = {}
        for course in courses:
            # 같은 큰길을 지나는 후보가 같은 이름이 되지 않게 번호를 붙인다.
            seen[course["name"]] = seen.get(course["name"], 0) + 1
            if seen[course["name"]] > 1:
                course["name"] = f"{course['name']} {seen[course['name']]}"
            Course.model_validate(course)
        request_id = uuid.uuid4().hex
        with self.sessions() as session:
            rows = [
                dict(
                    id=course["id"],
                    purpose=course["purpose"],
                    route_type=course["route_type"],
                    data_version=course["data_version"],
                    algorithm_version=course["algorithm_version"],
                    payload=course,
                )
                for course in courses
            ]
            if rows and session.get_bind().dialect.name == "sqlite":
                # 동시에 추천받은 같은 코스는 조회와 삽입을 분리하지 않고 저장한다.
                insert_course = sqlite_insert(StoredCourse)
                session.execute(
                    insert_course.on_conflict_do_update(
                        index_elements=[StoredCourse.id],
                        set_={key: insert_course.excluded[key] for key in rows[0] if key != "id"},
                    ),
                    rows,
                )
            else:
                for row in rows:
                    session.merge(StoredCourse(**row))
            session.add(
                RecommendationLog(
                    request_id=request_id,
                    request=request.model_dump(mode="json"),
                    course_ids=[c["id"] for c in courses],
                    elapsed_ms=round((time.perf_counter() - began) * 1000),
                )
            )
            session.commit()
        return {"schema_version": "1.0", "request_id": request_id, "courses": courses}

    def get_course(self, course_id: str) -> dict | None:
        with self.sessions() as session:
            stored = session.get(StoredCourse, course_id)
            if stored is None:
                return None
            course = dict(stored.payload)
            if course_needs_refresh(course):
                return None
            # 이전 저장 코스도 같은 도로망 버전이면 위치 정보를 덧붙여 응답한다.
            if course["data_version"] == self.graph.version:
                xy = to_xy(course["geometry"]["coordinates"])
                route = shapely.LineString(xy)
                course["signal_positions"] = signal_positions(self.graph, route)
                if course["purpose"] == "NIGHT" and "streetlight_positions" not in course:
                    course["streetlight_positions"] = streetlight_positions(route, self.graph.facilities.get("streetlight"))
                if course["purpose"] == "POWER" and "terrain_directions" not in course and (dem := load_dem()) is not None:
                    course["terrain_directions"] = terrain_directions(xy, dem)
            parsed = Course.model_validate(course)
            return parsed.model_dump(mode="json", exclude_unset=True) | {
                "summary": parsed.summary.model_dump(mode="json")
            }
