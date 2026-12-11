"""data/SQL 3안.ipynb 의 스키마와 데이터로 seoul_ev.db 를 만든다.

노트북 코드는 실행하지 않고, schema_sql 문자열과 *_rows 리스트만
ast.literal_eval 로 읽어서 그대로 넣는다. (노트북 3장의 입력 순서와 같음)
"""
import ast
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).parent
NOTEBOOK = ROOT / "data" / "SQL 3안.ipynb"
DB_PATH = ROOT / "seoul_ev.db"

# 테이블, 노트북 변수, 컬럼, 노트북에 적힌 예상 건수
TABLES = [
    ("region", "region_rows", "region_id, district_name", 25),
    ("facility_category", "facility_category_rows", "facility_id, major_category, minor_category", 54),
    ("charging_operator", "charging_operator_rows", "operator_id, operator_name", 97),
    ("charging_station", "charging_station_rows",
     "station_id, station_name, region_id, facility_id, address, operator_id, available_hours", 12858),
    ("charger", "charger_rows",
     "charger_id, station_id, charger_number, charging_speed, charging_power_kw, charging_mode", 74988),
    ("charger_type", "charger_type_rows", "type_id, type_name", 7),
    ("charger_support_type", "charger_support_type_rows", "charger_id, type_id", 76561),
]


def read_notebook_values(path):
    """노트북 코드 셀에서 `이름 = 리터럴`, `이름 += 리터럴` 만 골라 값을 모은다."""
    wanted = {"schema_sql"} | {var for _, var, _, _ in TABLES}
    nb = json.loads(path.read_text(encoding="utf-8"))
    values = {}
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        tree = ast.parse("".join(cell["source"]))
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in wanted:
                    values[node.targets[0].id] = ast.literal_eval(node.value)
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and isinstance(node.op, ast.Add):
                if node.target.id in wanted:
                    values[node.target.id] += ast.literal_eval(node.value)
    return values


# 세부주소 맨 앞의 도로명(또는 동) + 번지. 예) 광평로47길 28 → (광평로, 47길, 28)
# 숫자가 들어간 이름: OO로N길(가지길) / 가산디지털1로, 신정4동, 을지로3가 (이름 자체)
ROAD_RE = re.compile(r"^([^\d\s,]+)((\d+)[가-힣]?(길|로|동|가))?\s*(\d+)?")
CITY_ALIASES = {"서울": "서울특별시", "서울시": "서울특별시"}


def build_station_location(conn):
    """charging_station.address 를 시 / 구 / 세부주소로 나눈 파생 테이블.

    원본 주소에서 잘라낸 값만 담는다 (새 정보 없음).
    도로명·번지는 '가까운 충전소'를 주소 기준으로 정렬할 때 쓴다.
    """
    conn.executescript("""
        CREATE TABLE station_location (
            station_id  TEXT PRIMARY KEY REFERENCES charging_station (station_id),
            city        TEXT NOT NULL,   -- 서울특별시 (서울, 서울시 표기 통일)
            district    TEXT NOT NULL,   -- region.district_name
            detail      TEXT NOT NULL,   -- 구 뒤의 나머지 주소
            road        TEXT,            -- 예) 광평로47길
            road_base   TEXT,            -- 예) 광평로
            road_no     INTEGER,         -- 예) 47 (OO길 번호)
            bldg_no     INTEGER          -- 예) 28 (건물번호/번지)
        );
    """)
    rows = conn.execute("""
        SELECT s.station_id, s.address, r.district_name
        FROM charging_station s JOIN region r ON r.region_id = s.region_id
    """).fetchall()
    out = []
    for station_id, address, district in rows:
        parts = address.split(maxsplit=2)
        city = CITY_ALIASES.get(parts[0], parts[0])
        detail = parts[2].strip() if len(parts) > 2 else ""
        m = ROAD_RE.match(detail)
        if m:
            base, suffix, road_no, kind, bldg_no = m.groups()
            road = base + (suffix or "")  # 예) 성내천로 + 33가길
            if kind == "길":
                if not base.endswith(("로", "길")):
                    base += "길"  # 도화4길 → 도화길, 숭문16다길 → 숭문길
            elif kind:
                base, road_no = road, None  # 가산디지털1로, 신정4동 은 그 자체가 이름
            out.append((station_id, city, district, detail, road, base,
                        int(road_no) if road_no else None, int(bldg_no) if bldg_no else None))
        else:
            out.append((station_id, city, district, detail, None, None, None, None))
    with conn:
        conn.executemany("INSERT INTO station_location VALUES (?, ?, ?, ?, ?, ?, ?, ?)", out)
    conn.execute("CREATE INDEX idx_location_district ON station_location (district, road)")
    print(f"station_location        {len(out):>7}")


def build():
    values = read_notebook_values(NOTEBOOK)
    tmp = DB_PATH.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)

    conn = sqlite3.connect(tmp)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(values["schema_sql"])
    with conn:
        for table, var, cols, _ in TABLES:
            marks = ", ".join("?" * len(cols.split(",")))
            conn.executemany(f"INSERT INTO {table} ({cols}) VALUES ({marks})", values[var])

    # 노트북과 같은 검증: 건수 일치, 지원 타입 없는 충전기 없음
    for table, _, _, expected in TABLES:
        actual = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table:22} {actual:>7}")
        if actual != expected:
            sys.exit(f"{table} 건수가 예상({expected})과 다릅니다.")
    missing = conn.execute(
        "SELECT COUNT(*) FROM charger c WHERE NOT EXISTS "
        "(SELECT 1 FROM charger_support_type m WHERE m.charger_id = c.charger_id)"
    ).fetchone()[0]
    if missing:
        sys.exit(f"지원 타입이 없는 충전기가 {missing}대 있습니다.")

    # 검색 속도용 인덱스 (데이터는 바꾸지 않음)
    conn.executescript("""
        CREATE INDEX idx_station_region ON charging_station(region_id);
        CREATE INDEX idx_charger_station ON charger(station_id);
    """)
    build_station_location(conn)
    conn.close()
    tmp.replace(DB_PATH)
    print(f"완료: {DB_PATH.name}")


if __name__ == "__main__":
    build()
