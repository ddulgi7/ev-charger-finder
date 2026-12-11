# 전기차 충전소 찾기

`data/SQL 3안.ipynb` 의 데이터(7개 테이블)만으로 만든 충전소 찾기 사이트입니다.
Python 표준 라이브러리만 사용합니다 (Python 3.10+).

## 실행

```powershell
python build_db.py   # 노트북 데이터로 seoul_ev.db 생성 (건수 검증 포함)
python server.py     # http://localhost:8000
```

## 웹앱(PWA) 버전: `web/`

서버 없이 파일만으로 도는 버전입니다. 브라우저 안의 SQLite(sql.js)에 데이터를 넣고 위와 같은 SQL 로 검색합니다.

- 아무 정적 호스팅(GitHub Pages, Netlify 등)에 `web/` 폴더를 그대로 올리면 됩니다 (HTTPS 필요).
- 폰에서 열고 "홈 화면에 추가"(안드로이드: 앱 설치)하면 앱처럼 아이콘으로 열립니다.
- 한 번 열면 화면·데이터·sql.js 를 저장해 두어 다음부터는 인터넷 없이도 열립니다 (`web/sw.js`).
- 데이터를 바꾸면: `python build_db.py` → `python build_web.py` → `web/sw.js` 의 `CACHE` 숫자 올리기
- 아이콘은 `python make_icons.py` 로 다시 그립니다.

## 사용 방법

1. **내 위치**: 시 → 구 → 로 → 세부주소를 차례로 선택 (데이터에 있는 충전소 주소들이 보기로 나옴)
   - '로'는 도로명 큰 이름입니다. 월드컵로 아래에 월드컵로 212, 월드컵로42길 9-1 등이 함께 나옵니다.
   - 도로명 대신 동 이름으로 적힌 주소는 동 이름(예: 공덕동)으로, 둘 다 없는 8곳은 '기타'로 묶입니다.
2. **내 전기차 충전 타입**: AC3상, AC완속, DC차데모, DC콤보, DC콤보(완속), DC콤보2(버스전용), NACS 중 선택 (여러 개 가능) + 충전 속도(선택)
3. **가까운 충전소 찾기** → 가장 가까운 충전소 1곳과 다른 후보 9곳
   - 세부 정보: 운영기관, 주소, 이용시간, 시설, 충전기 목록 (내 차로 충전 가능/불가 표시)

### '가까운' 의 기준

데이터에 좌표가 없어서 **주소로** 판단합니다.

1. 같은 주소
2. 같은 도로 (예: 월드컵로) — 건물번호 차이가 작은 순
3. 인근 도로 (같은 도로명 계열, 예: 광평로47길 ↔ 광평로51길)
4. 같은 구
5. 다른 구 (주소만으로는 구끼리 거리 비교가 안 됨)

## 파일

```
data/SQL 3안.ipynb   원본 데이터 (스키마 + 데이터)
build_db.py          노트북의 schema_sql 과 *_rows 를 읽어 DB 생성 (노트북 코드는 실행하지 않음)
                     + station_location: 주소를 시/구/세부주소/도로명/번지로 나눈 파생 테이블
server.py            API + 화면 제공
static/index.html    화면
```

## API

| 경로 | 설명 |
| --- | --- |
| `GET /api/options` | 시 목록, 충전기 타입, 충전속도 |
| `GET /api/districts?city=` | 구 목록 |
| `GET /api/roads?city=&district=` | 로(도로명) 목록 |
| `GET /api/details?city=&district=&road=` | 세부주소 목록 |
| `GET /api/nearest?city=&district=&detail=&types=T04,T01&speed=` | 가까운 충전소 10곳 (내 차가 쓸 수 있는 충전기가 있는 곳만) |
| `GET /api/stations/<station_id>?types=&speed=` | 충전소 세부 정보 + 충전기 목록 |
