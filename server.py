"""서울시 전기차 충전소 찾기 서버 (Python 표준 라이브러리만 사용).

API
  GET /api/options                                시 목록, 충전기 타입, 충전속도
  GET /api/districts?city=                        구 목록
  GET /api/roads?city=&district=                  도로명(로) 목록
  GET /api/details?city=&district=&road=          세부주소 목록
  GET /api/nearest?city=&district=&detail=&types=T04,T01&speed=
                                                  내 위치에서 가까운 충전소 (내 차가 쓸 수 있는 곳만)
  GET /api/stations/<station_id>?types=&speed=    충전소 세부 정보 + 충전기 목록

'가까운' 은 데이터에 좌표가 없어서 주소로 판단한다.
  0 같은 주소 > 1 같은 도로(번지 차이 순) > 2 같은 도로명 계열(OO로 / OO로N길) > 3 같은 구 > 4 다른 구
"""
import json
import re
import sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).parent
DB_PATH = ROOT / "seoul_ev.db"
STATIC_DIR = ROOT / "static"
PORT = 8000
RESULT_LIMIT = 10
# 위치 선택의 '로' 단계: 도로명 앞부분 (월드컵로42길 → 월드컵로). 도로명 없는 주소는 동 이름 또는 '기타'
ROAD_SQL = "COALESCE(road_base, '기타')"


def query(sql, params=()):
    with sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params)]


def column(sql, params=()):
    return [next(iter(r.values())) for r in query(sql, params)]


def get_options():
    return {
        "cities": column("SELECT DISTINCT city FROM station_location ORDER BY city"),
        "types": query("SELECT type_id, type_name FROM charger_type ORDER BY type_id"),
        "speeds": column("SELECT DISTINCT charging_speed FROM charger "
                         "WHERE charging_speed IS NOT NULL ORDER BY charging_speed"),
    }


def compatible_filter(type_ids, speed, alias="c"):
    """'내 차가 쓸 수 있는 충전기' 조건: 고른 타입 중 하나를 지원 (+ 충전속도 일치)."""
    marks = ", ".join("?" * len(type_ids))
    sql = (f"EXISTS (SELECT 1 FROM charger_support_type m "
           f"WHERE m.charger_id = {alias}.charger_id AND m.type_id IN ({marks}))")
    params = list(type_ids)
    if speed:
        sql += f" AND {alias}.charging_speed = ?"
        params.append(speed)
    return sql, params


def nearest(city, district, detail, type_ids, speed):
    me = query("SELECT road, road_base, road_no, bldg_no FROM station_location "
               "WHERE city = ? AND district = ? AND detail = ? LIMIT 1", (city, district, detail))
    if not me:
        return None
    me = me[0]
    cond, cond_params = compatible_filter(type_ids, speed)

    sql = f"""
    WITH ranked AS (
        SELECT l.*,
               CASE WHEN l.district = :district AND l.detail = :detail THEN 0
                    WHEN l.district = :district AND l.road = :road      THEN 1
                    WHEN l.district = :district AND l.road_base = :base THEN 2
                    WHEN l.district = :district                         THEN 3
                    ELSE 4 END AS closeness
        FROM station_location AS l
        WHERE l.city = :city
    )
    SELECT s.station_id, s.station_name, s.address, s.available_hours,
           o.operator_name, k.closeness,
           (SELECT COUNT(*) FROM charger c WHERE c.station_id = s.station_id) AS charger_count,
           (SELECT COUNT(*) FROM charger c WHERE c.station_id = s.station_id AND {cond}) AS usable_count
    FROM ranked AS k
    JOIN charging_station AS s  ON s.station_id = k.station_id
    JOIN charging_operator AS o ON o.operator_id = s.operator_id
    WHERE usable_count > 0
    ORDER BY k.closeness,
             CASE k.closeness
                  WHEN 1 THEN ABS(k.bldg_no - :bldg)
                  WHEN 2 THEN ABS(k.road_no - :road_no) * 10000 + ABS(k.bldg_no - :bldg)
             END NULLS LAST,
             s.station_name, s.station_id
    LIMIT {RESULT_LIMIT}
    """
    # 이름 붙은 파라미터와 ? 를 섞을 수 없어서, 조건의 ? 를 :t0, :t1 ... 로 바꾼다
    named = {f"t{i}": v for i, v in enumerate(cond_params)}
    for key in named:
        sql = sql.replace("?", f":{key}", 1)
    named.update(city=city, district=district, detail=detail, road=me["road"],
                 base=me["road_base"], road_no=me["road_no"], bldg=me["bldg_no"])
    return query(sql, named)


def station_detail(station_id, type_ids, speed):
    station = query("""
        SELECT s.station_id, s.station_name, s.address, s.available_hours,
               f.major_category, f.minor_category, o.operator_name
        FROM charging_station AS s
        JOIN facility_category AS f ON f.facility_id = s.facility_id
        JOIN charging_operator AS o ON o.operator_id = s.operator_id
        WHERE s.station_id = ?
    """, (station_id,))
    if not station:
        return None
    cond, cond_params = compatible_filter(type_ids, speed)
    chargers = query(f"""
        SELECT c.charger_number, c.charging_speed, c.charging_power_kw, c.charging_mode,
               (SELECT GROUP_CONCAT(t.type_name, ', ')
                FROM charger_support_type m JOIN charger_type t ON t.type_id = m.type_id
                WHERE m.charger_id = c.charger_id) AS types,
               CASE WHEN {cond} THEN 1 ELSE 0 END AS usable
        FROM charger AS c
        WHERE c.station_id = ?
        ORDER BY usable DESC, c.charger_number, c.charger_id
    """, cond_params + [station_id])
    return {**station[0], "chargers": chargers}


def parse_types(value):
    types = [t for t in value.split(",") if t]
    if not types or not all(re.fullmatch(r"T\d{2}", t) for t in types):
        raise ValueError("충전기 타입을 하나 이상 골라주세요")
    return types


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            return super().do_GET()

        qs = {k: v[0].strip() for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/api/options":
                return self.send_json(get_options())
            if url.path == "/api/districts":
                return self.send_json(column(
                    "SELECT DISTINCT district FROM station_location WHERE city = ? ORDER BY district",
                    (qs.get("city", ""),)))
            if url.path == "/api/roads":
                return self.send_json(column(
                    f"SELECT DISTINCT {ROAD_SQL} AS road FROM station_location "
                    "WHERE city = ? AND district = ? ORDER BY road = '기타', road",
                    (qs.get("city", ""), qs.get("district", ""))))
            if url.path == "/api/details":
                return self.send_json(column(
                    "SELECT DISTINCT detail FROM station_location "
                    f"WHERE city = ? AND district = ? AND {ROAD_SQL} = ? ORDER BY detail",
                    (qs.get("city", ""), qs.get("district", ""), qs.get("road", ""))))
            if url.path == "/api/nearest":
                result = nearest(qs.get("city", ""), qs.get("district", ""), qs.get("detail", ""),
                                 parse_types(qs.get("types", "")), qs.get("speed", ""))
                if result is None:
                    return self.send_json({"error": "선택한 주소를 찾을 수 없습니다"}, 404)
                return self.send_json(result)
            m = re.fullmatch(r"/api/stations/(S\d+)", url.path)
            if m:
                data = station_detail(m.group(1), parse_types(qs.get("types", "")), qs.get("speed", ""))
                if data is None:
                    return self.send_json({"error": "충전소를 찾을 수 없습니다"}, 404)
                return self.send_json(data)
        except ValueError as e:
            return self.send_json({"error": str(e) or "잘못된 요청입니다"}, 400)
        self.send_json({"error": "없는 경로입니다"}, 404)


if __name__ == "__main__":
    if not DB_PATH.exists():
        raise SystemExit("seoul_ev.db 가 없습니다. 먼저 python build_db.py 를 실행하세요.")
    print(f"서버 실행 중: http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
