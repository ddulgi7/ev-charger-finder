"""seoul_ev.db 의 테이블을 web/data/*.json 으로 내보낸다 (서버 없이 도는 공개용 버전).

web/index.html 이 이 JSON 들을 받아 브라우저 안의 SQLite(sql.js)에 넣고
server.py 와 같은 SQL 로 검색한다. 각 파일은 배열 하나, 한 줄에 한 행.
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = ROOT / "seoul_ev.db"
OUT_DIR = ROOT / "web" / "data"

# 파일 이름: SELECT (화면에 필요한 컬럼만)
EXPORTS = {
    "facility_category": "SELECT facility_id, major_category, minor_category FROM facility_category",
    "charging_operator": "SELECT operator_id, operator_name FROM charging_operator",
    "charging_station": "SELECT station_id, station_name, facility_id, address, operator_id, available_hours "
                        "FROM charging_station",
    "charger": "SELECT charger_id, station_id, charger_number, charging_speed, charging_power_kw, charging_mode "
               "FROM charger",
    "charger_type": "SELECT type_id, type_name FROM charger_type",
    "charger_support_type": "SELECT charger_id, type_id FROM charger_support_type",
    "station_location": "SELECT station_id, city, district, detail, road, road_base, road_no, bldg_no "
                        "FROM station_location",
}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    for name, sql in EXPORTS.items():
        rows = conn.execute(sql).fetchall()
        lines = ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows)
        path = OUT_DIR / f"{name}.json"
        path.write_text(f"[\n{lines}\n]\n", encoding="utf-8")
        print(f"{path.name:28} {len(rows):>7}행 {path.stat().st_size / 1e6:6.2f} MB")
    conn.close()


if __name__ == "__main__":
    main()
