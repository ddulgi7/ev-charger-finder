// 웹앱 오프라인 지원: 화면, 데이터, sql.js 를 저장해 두고 저장본을 먼저 쓴다.
// 데이터나 화면을 바꾸면 CACHE 이름의 숫자를 올려야 폰에 새 버전이 들어간다.
const CACHE = "ev-charger-v1";
const FILES = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "icons/icon-192.png",
  "icons/icon-512.png",
  "icons/maskable-512.png",
  "icons/apple-touch-icon.png",
  "data/facility_category.json",
  "data/charging_operator.json",
  "data/charging_station.json",
  "data/charger.json",
  "data/charger_type.json",
  "data/charger_support_type.json",
  "data/station_location.json",
  "https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.13.0/sql-asm.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(FILES.map((url) => new Request(url, { mode: "cors" }))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((hit) => hit || fetch(event.request)),
  );
});
