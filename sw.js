/* 하루픽 셀렉트샵 Service Worker — v26.2.1 (0원 · 외부 라이브러리 0)
 * 전략: Network-First — HTML(document·/ 네비게이션)와 /data/*.json · /manifest.json 은 항상
 *       cache:'no-cache' 로 네트워크 최신본을 먼저 받고(브라우저 HTTP 캐시의 구 index.html 차단),
 *       성공한 응답만 캐시에 복사해 둔다. 네트워크가 끊겼을 때만 캐시 → 오프라인 안내 순으로 폴백한다.
 *       (구버전 캐시가 최신 페이지·상품 데이터를 가리는 일 0)
 * 캐시 키: harupick-pwa-v26.2.1 — 버전을 올리면 activate 단계에서 구버전 harupick-pwa-* 캐시 자동 삭제.
 * 그 밖의 요청(이미지 · CDN 폰트 · 외부 도메인 등)은 가로채지 않고 브라우저 기본 처리에 맡긴다.
 */
const CACHE_NAME = 'harupick-pwa-v26.2.1';
const PRECACHE_URLS = ['/', '/manifest.json'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys
          .filter((key) => key.indexOf('harupick-pwa-') === 0 && key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

function offlinePage() {
  const html = '<!doctype html><html lang="ko"><head><meta charset="utf-8">'
    + '<meta name="viewport" content="width=device-width,initial-scale=1">'
    + '<meta name="theme-color" content="#141414">'
    + '<title>하루픽 · 오프라인</title><style>'
    + 'html,body{margin:0;height:100%}body{display:flex;align-items:center;justify-content:center;padding:24px;'
    + 'box-sizing:border-box;background:#FFFFFF;color:#141414;font-family:Pretendard,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;text-align:center}'
    + 'main{max-width:340px}h1{margin:0 0 10px;font-size:20px;letter-spacing:-.03em}'
    + 'p{margin:0 0 20px;color:#6B6B66;font-size:13.5px;line-height:1.6;font-weight:500}'
    + 'a,button{display:inline-block;margin:0 4px;padding:11px 18px;border-radius:999px;font:inherit;font-size:13px;font-weight:700;cursor:pointer;text-decoration:none}'
    + 'a{background:#141414;color:#FFFFFF;border:1px solid #141414}button{background:#FFFFFF;color:#141414;border:1px solid #D9D9D4}'
    + '</style></head><body><main>'
    + '<h1>지금은 오프라인 상태예요</h1>'
    + '<p>인터넷에 연결되면 하루픽의 최신 가격과 비교 노트를 바로 볼 수 있어요.</p>'
    + '<button type="button" onclick="location.reload()">다시 시도</button>'
    + '<a href="/">홈으로</a>'
    + '</main></body></html>';
  return new Response(html, {
    status: 200,
    headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const isDocument = req.mode === 'navigate' || req.destination === 'document';
  const isData = url.pathname.indexOf('/data/') === 0 || url.pathname === '/manifest.json';
  const isAsset = url.pathname.indexOf('/assets/') === 0;
  // v24: 해시 자산 assets/app.<sha8>.css|js — 파일명이 내용 해시라 캐시 우선(없으면 네트워크 후 캐시)
  // v25.5: 구 index.html 이 참조하는 구 해시 자산도 assets/.asset-history.json 보존 정책으로 계속 200 OK
  if (isAsset && !isDocument) {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) => cache.match(req)).then((hit) => {
        if (hit) return hit;
        return fetch(req).then((res) => {
          if (res && res.ok && res.type === 'basic') {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return res;
        });
      })
    );
    return;
  }
  if (!isDocument && !isData) return;

  // v25.5 P0: HTML(document·/ 네비게이션)은 무조건 network-first + cache:'no-cache'
  //   (브라우저 HTTP 캐시의 구 index.html → 구 해시 자산 404 붕괴를 영구 차단). 오프라인일 때만 캐시 폴백.
  //   navigate 요청은 new Request(req, {...}) 생성이 불가하므로 URL 로 직접 요청한다.
  const netPromise = isDocument
    ? fetch(req.url, { cache: 'no-cache', credentials: 'same-origin', redirect: 'follow' })
    : fetch(req, { cache: 'no-cache' });
  event.respondWith(
    netPromise
      .then((res) => {
        if (res && res.ok && res.type === 'basic') {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => (isDocument ? caches.match(req, { ignoreSearch: true }) : caches.match(req)).then((hit) => {
        if (hit) return hit;
        if (isDocument) return caches.match('/').then((root) => root || offlinePage());
        return new Response('{"offline":true}', {
          status: 503,
          headers: { 'Content-Type': 'application/json; charset=utf-8' }
        });
      }))
  );
});
