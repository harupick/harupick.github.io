(function(){
  "use strict";
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
  const store = {
    get(k){ try { return localStorage.getItem(k); } catch(e){ return null; } },
    set(k, v){ try { localStorage.setItem(k, v); } catch(e){} },
    del(k){ try { localStorage.removeItem(k); } catch(e){} }
  };

  /* ---------- Category menu board config (v26.5 · 새 13개 쇼핑 카테고리 — 사계절·중복 0) ---------- */
  const CATS = [
    { key:"living_interior", name:"욕실·수납·인테리어", short:"욕실·수납·인테리어", group:"living", img:"img/shower.jpg" },
    { key:"daily_clean", name:"생필품·청소·세탁", short:"생필품·청소·세탁", group:"daily", img:"img/detergent-touch.jpg" },
    { key:"food", name:"식품·생수·간편식", short:"식품·간편식", group:"daily", img:"img/water-suksu.jpg" },
    { key:"kitchen", name:"주방·조리·식기", short:"주방·조리·식기", group:"appliance", img:"img/ricecooker.jpg" },
    { key:"desk_office", name:"사무·문구·책상템", short:"사무·문구·책상", group:"appliance", img:"img/monitorstand-hp.jpg" },
    { key:"appliance", name:"생활·계절가전", short:"생활·계절가전", group:"appliance", img:"img/heater.jpg" },
    { key:"beauty", name:"뷰티·헤어·바디", short:"뷰티·헤어·바디", group:"living", img:"img/hairdye-miseenscene-hellobubble-4.jpg" },
    { key:"digital", name:"디지털·PC·주변기기", short:"디지털·PC", group:"appliance", img:"img/keyboard.jpg" },
    { key:"pet", name:"반려동물", short:"반려동물", group:"living", img:"img/puppypad-tamsa-50x2.jpg" },
    { key:"outdoor", name:"차량·캠핑·아웃도어", short:"차량·캠핑", group:"living", img:"img/lantern-kometh.jpg" },
    { key:"fashion", name:"패션·잡화", short:"패션·잡화", group:"living", img:"img/socks-duballo.jpg" },
    { key:"sports", name:"스포츠·홈트", short:"스포츠·홈트", group:"health", img:"img/yogamat-arif-nbr.jpg" },
    { key:"health", name:"건강·영양제·마사지", short:"건강·영양", group:"health", img:"img/lactofit-plus.jpg" }
  ];
  /* v26.5: 구 카테고리 키 → 새 카테고리 키 호환 alias — 외부 링크(?cat=·#cat-·data-goto-cat)가 깨지지 않게 */
  const CAT_ALIAS = {
    cleaning:"daily_clean", daily:"daily_clean",
    winter:"appliance", appliance:"appliance",
    living:"living_interior", interior:"living_interior",
    desk:"desk_office", stationery:"desk_office",
    fashion:"fashion", sports:"sports", health:"health", food:"food", kitchen:"kitchen",
    digital:"digital", beauty:"beauty", pet:"pet", outdoor:"outdoor", info:"info"
  };
  function resolveCat(key){ const k = String(key || "").trim(); return CAT_ALIAS[k] || k; }
  const GROUPS = [
    { key:"appliance", name:"가전·디지털", desc:"생활·계절가전·주방·PC·책상" },
    { key:"living", name:"리빙·패션", desc:"욕실·수납·인테리어·차량·캠핑·패션" },
    { key:"daily", name:"먹거리·생필품", desc:"생필품·청소·세탁·식품·간편식" },
    { key:"health", name:"건강·취미", desc:"건강·영양·스포츠·홈트" }
  ];
  const CAT_NAME = {}, CAT_GROUP = {};
  CATS.forEach(c => { CAT_NAME[c.key] = c.name; CAT_GROUP[c.key] = c.group; });
  CAT_NAME.info = "절약·경제 정보";   /* v26.5: info 4편은 쇼핑 카테고리 칩에서 빠지지만 alias(#info) 호환용 이름은 유지 */

  /* ---------- Canonical cards & elements ---------- */
  const cards = $$("#shelvesView .p-card");
  const shelves = $$("#shelvesView [data-shelf]");
  const cardById = new Map(cards.map(c => [c.dataset.id, c]));
  const origOrder = new Map(cards.map((c, i) => [c, i]));

  const headEl = $(".site-head");
  const hero = $("#heroSection");
  const homeView = $("#homeView");
  const shelvesView = $("#shelvesView");
  const bestView = $("#bestView");
  const emptyBox = $("#emptyBox");
  const filterBar = $("#filterBar");
  const q = $("#q");
  const qClear = $("#qClear");
  const searchSuggest = $("#searchSuggest");
  const sortSel = $("#sortSel");
  const chips = $$(".chip");
  const sitChips = $$(".fchip[data-sit]");
  const passChips = $$(".fchip[data-pass]");
  const fastReset = $("#fastReset");
  const sitSel = new Set();
  const passSel = new Set();
  const SIT_LABEL = { studio: "원룸·자취", parents: "부모님 선물", desk: "책상·사무실", camping: "휴대·캠핑" };
  const PASS_LABEL = { noise: "소음 싫음", consumables: "소모품비 싫음", app: "앱 설정 싫음", space: "자리 차지 싫음", clean: "세척·관리 싫음" };
  const navBtns = $$(".nav-tab");
  const menuBtn = $("#menuBtn");
  const navBest = $("#navBest");
  const savedCnt = $("#savedCnt");
  const savedNavBtn = $("#savedNavBtn");
  const brandHome = $("#brandHome");
  const resultCount = $("#resultCount");
  const activeSummary = $("#activeSummary");
  const resetFilter = $("#resetFilter");

  const compareBar = $("#compareBar");
  const cbThumbs = $("#cbThumbs");
  const cbCount = $("#cbCount");
  const cbHint = $("#cbHint");
  const cbCompare = $("#cbCompare");
  const cbClear = $("#cbClear");

  const detailModal = $("#detailModal");
  const compareModal = $("#compareModal");
  const calcModal = $("#calcModal");
  const menuModal = $("#menuModal");
  const catSheet = $("#catSheet");
  const searchSheet = $("#searchSheet");
  const qsInput = $("#qsInput");
  const compareTable = $("#cmpTable");
  const cmpMore = $("#cmpMore");
  const cmpPreview = $("#cmpPreview");
  const cmpTotal = $("#cmpTotal");
  const cmpCopy = $("#cmpCopy");
  const cmpTitle = $("#cmpTitle");
  const toTop = $("#toTop");

  const TAB_LABEL = Object.assign({ home: "홈", all: "전체 상품", saved: "찜한 상품" }, CAT_NAME);
  const CHIP_LABEL = { all: "전체", low: "2만 원 이하 꿀템", mid: "2~5만 원 실속템", midhigh: "5~10만 원 실속템", high: "10만 원+ 가전·IT", info: "무링크 순수정보" };
  const SORT_LABEL = { recommended: "추천순", "price-asc": "낮은가격순", "price-desc": "높은가격순", reviews: "리뷰많은순", discount: "할인 큰 순" };

  let activeTab = "home";
  let activeChip = "all";
  let budgetSel = null;   // v17: 3초 맞춤 픽 → 같은 조건으로 전체 보기 (low3 | mid10 | high10 | null)
  let activeGroup = null;
  let bestMode = false;
  let currentDetailId = null;
  let compareOpen = false;
  let sharedCompareIds = null;
  let compareHeroMode = false;   // v20: 맞대결 비교표(일반 비교 모드 · ?cmp= URL/공유 배지 없음)
  let currentCompareIds = [];
  let lastFocus = null;
  /* v26.5: 딱 맞게 고르기(#smartFilterSheet) 적용 상태 — 제외 필터는 기존 passSel 재사용 */
  let sfPros = [];            // 원하는 장점(FTY_CAT_TAGS id · 모두 만족 AND)
  let sfPrice = "all";        // all | p1 | p3 | p5 | p10 | p10p
  let sfToss = false;         // 쿠팡+토스 비교
  let sfDeal = false;         // 할인 확인(price-history 실제 하락)
  let sfRev = false;          // 리뷰 1만+
  const SF_PRICE_LABEL = { all: "가격 전체", p1: "~1만 원", p3: "1~3만 원", p5: "3~5만 원", p10: "5~10만 원", p10p: "10만 원+" };
  const SF_PRICE_OPTS = [["all", "전체"], ["p1", "~1만원"], ["p3", "1~3만원"], ["p5", "3~5만원"], ["p10", "5~10만원"], ["p10p", "10만원+"]];
  const SF_SORT_OPTS = [["recommended", "추천순"], ["reviews", "리뷰 많은 순"], ["price-asc", "가격 낮은 순"], ["discount", "할인 큰 순"]];
  function sfPriceOk(price, key){
    if(!key || key === "all") return true;
    if(price === null) return false;
    if(key === "p1") return price <= 10000;
    if(key === "p3") return price > 10000 && price <= 30000;
    if(key === "p5") return price > 30000 && price <= 50000;
    if(key === "p10") return price > 50000 && price <= 100000;
    if(key === "p10p") return price > 100000;
    return true;
  }
  function sfHasAny(){ return sfPros.length > 0 || passSel.size > 0 || sfPrice !== "all" || sfToss || sfDeal || sfRev; }

  function esc(s){ return String(s).replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m])); }
  const ICON = {
    heart: '<svg class="ico ico-heart" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.6l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/></svg>',
    heartFill: '<svg class="ico ico-heart" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.6l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/></svg>',
    check: '<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    minus: '<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/></svg>',
    link: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.5-1.5"/></svg>'
  };
  const CAT_ICON = {
    cleaning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.7 7.7a2.5 2.5 0 1 1 1.8 4.3H2"/><path d="M9.6 4.6A2 2 0 1 1 11 8H2"/><path d="M12.6 19.4A2 2 0 1 0 14 16H2"/></svg>',
    winter: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>',
    kitchen: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/><path d="M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3zm0 0v7"/></svg>',
    digital: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/></svg>',
    desk: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2h8l4 10H4z"/><path d="M12 12v10"/><path d="M8 22h8"/></svg>',
    living: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6 6.5 3.5a1.5 1.5 0 0 0-1-.5C4.683 3 4 3.683 4 4.5V17a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/><path d="M10 5 8 7"/><path d="M2 12h20"/><path d="M7 19v2M17 19v2"/></svg>',
    interior: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 4v16"/><path d="M2 8h18a2 2 0 0 1 2 2v10"/><path d="M2 17h20"/><path d="M6 8v9"/></svg>',
    outdoor: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 21 14 3"/><path d="M20.5 21 10 3"/><path d="M15.5 21 12 15l-3.5 6"/><path d="M2 21h20"/></svg>',
    fashion: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.38 3.46 16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z"/></svg>',
    daily: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>',
    food: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 11-1 9"/><path d="m19 11-4-7"/><path d="M2 11h20"/><path d="m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4"/><path d="m5 11 4-7"/><path d="m9 11 1 9"/></svg>',
    health: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/><path d="M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8M15 18h-5M10 6h8v4h-8V6Z"/></svg>',
    appliance: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/></svg>',
    beauty: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z"/><path d="M5 3v4"/><path d="M3 5h4"/></svg>',
    pet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="4" r="2"/><circle cx="18" cy="8" r="2"/><circle cx="20" cy="16" r="2"/><path d="M9 10a5 5 0 0 1 5 5v3.5a3.5 3.5 0 0 1-6.84 1.045Q6.52 17.48 4.46 16.84A3.5 3.5 0 0 1 5.5 10Z"/></svg>',
    stationery: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>',
    sports: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6.5 6.5 11 11"/><path d="m21 21-1-1"/><path d="m3 3 1 1"/><path d="m18 22 4-4"/><path d="m2 6 4-4"/><path d="m3 10 7-7"/><path d="m14 21 7-7"/></svg>',
  };
  CAT_ICON.living_interior = CAT_ICON.interior;   /* v26.5 통합 카테고리 아이콘 */
  CAT_ICON.daily_clean = CAT_ICON.cleaning;
  CAT_ICON.desk_office = CAT_ICON.desk;
  function isSaved(id){ return store.get("save:" + id) === "1"; }
  function numAttr(v){ if(v === null || v === undefined) return null; const s = String(v).replace(/,/g, "").trim(); if(!s) return null; const n = parseFloat(s); return Number.isFinite(n) ? n : null; }
  function countByCat(key){ return cards.filter(c => c.dataset.cat === key).length; }

  /* ---------- Home curation: clone the canonical cards ---------- */
  const COMPARE_EXAMPLE_IDS = ["mc607b", "wl05"];

  /* ---------- v25.4: 베스트 상품 TOP 10 — 실데이터(리뷰 규모·확인된 가격 변동) 기반 참고 랭킹 엔진 (인위적 시간 회전 없음) ---------- */
  const TOP10_MIN_REVIEWS = 3000;   // 후보 풀: products.json 실수치(data-reviews) 3,000+ 검증 상품 (가짜 수치 없음)
  const TOP10_COUNT = 10;           // 카테고리당 최대 1종 → 서로 다른 10개 분야 대표
  const TOP10_SLOT_MIN = 10;        // v19: KST 10분 단위 슬롯(이전 슬롯 대비 내부 계산용 · v25.4 화면 갱신에는 사용 안 함)
  const TOP10_JITTER = 0;           // v25.4: 실제 데이터가 바뀔 때만 순위가 달라지도록 인위적 회전 제거
  let hpTop10Ids = [];
  let hpTop10Slot = null;
  let dealDrops = new Map();        // id → { was, now, diff, rate, reviews } (price-history 최신 vs 직전 스냅샷 실수치)
  let dealReviewUp = new Map();     // id → { up } (직전 스냅샷 대비 실제 리뷰 증가)

  function commaNum(n){ return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function wonComma(n){ return commaNum(n) + "원"; }
  function kstNow(){
    const now = new Date();
    let y, mo, d, h, mi;
    try{
      const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(now);
      const g = t => { const f = parts.find(x => x.type === t); return f ? Number(f.value) : 0; };
      y = g("year"); mo = g("month"); d = g("day"); h = g("hour") % 24; mi = g("minute");
    } catch(e){
      const t = new Date(now.getTime() + (now.getTimezoneOffset() + 540) * 60000);
      y = t.getFullYear(); mo = t.getMonth() + 1; d = t.getDate(); h = t.getHours(); mi = t.getMinutes();
    }
    return { y: y, mo: mo, d: d, h: h, mi: mi, slot: Math.floor(Date.UTC(y, mo - 1, d, h, mi) / 600000) };
  }
  function top10SlotNow(){ return kstNow().slot; }
  function top10BaseScore(rev, id, hasToss){
    let score = Math.log10(Math.max(rev, 1)) * 10;              // ① 실측 리뷰 규모 점수 (3,000건 ≈ 34.8 ~ 170만 건 ≈ 62.3)
    const drop = dealDrops.get(id);
    if(drop) score += 4 + (Number(drop.rate) || 0) * 0.6;        // ② price-history 실제 하락 확인분(할인율 %) 가산
    // 제휴처 연결 여부는 순위 점수에 반영하지 않음: 추천 순위의 이해상충 방지
    return score;
  }
  /* v19: 카드에 표시할 실제 근거 한 줄 — 리뷰 N개 · 할인 확인(실제 하락) · 쿠팡+토스(토스 비교 가능) */
  function top10Evidence(rev, hasDrop, hasToss){
    const ev = [];
    if(rev !== null && rev !== undefined) ev.push({ cls: "rev", text: "리뷰 " + commaNum(rev) + "개" });
    if(hasDrop) ev.push({ cls: "deal", text: "할인 확인" });
    if(hasToss) ev.push({ cls: "toss", text: "쿠팡+토스" });
    return ev;
  }
  function top10RankAt(slot){
    const s = (typeof slot === "number") ? slot : top10SlotNow();
    const byCat = new Map();
    cards.forEach(c => {
      if(c.dataset.kind !== "ad") return;
      const rev = numAttr(c.dataset.reviews);
      if(rev === null || rev < TOP10_MIN_REVIEWS) return;
      const cat = c.dataset.cat || "";
      if(!cat || cat === "info") return;
      const hasToss = !!c.querySelector("a.store-btn.toss");
      const base = top10BaseScore(rev, c.dataset.id, hasToss);
      const cur = byCat.get(cat);
      if(!cur || base > cur.base + 1e-9 || (Math.abs(base - cur.base) <= 1e-9 && (rev > cur.reviews || (rev === cur.reviews && c.dataset.id < cur.id)))){
        byCat.set(cat, { id: c.dataset.id, cat: cat, reviews: rev, base: base, toss: hasToss });
      }
    });
    const ranked = Array.from(byCat.values()).map(l => {
      const bonus = 0;                                               // 인위적인 순위 회전 없음
      return { id: l.id, cat: l.cat, reviews: l.reviews, base: l.base, score: l.base + bonus,
               evidence: top10Evidence(l.reviews, !!dealDrops.get(l.id), l.toss) };
    });
    ranked.sort((a, b) => (b.score - a.score) || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
    return ranked;
  }
  function top10BoardAt(slot){
    const s = (typeof slot === "number") ? slot : top10SlotNow();
    const cur = top10RankAt(s).slice(0, TOP10_COUNT);
    const prevIds = top10RankAt(s - 1).slice(0, TOP10_COUNT).map(x => x.id);
    return cur.map((it, i) => {
      const was = prevIds.indexOf(it.id);
      let delta;
      if(was === -1) delta = { cls: "is-new", text: "NEW", aria: "새로 진입" };
      else if(was > i) delta = { cls: "is-up", text: "▲" + (was - i), aria: (was - i) + "계단 상승" };
      else if(was < i) delta = { cls: "is-down", text: "▼" + (i - was), aria: (i - was) + "계단 하강" };
      else delta = { cls: "is-same", text: "—", aria: "변동 없음" };
      return { id: it.id, rank: i + 1, cat: it.cat, reviews: it.reviews, score: it.score, delta: delta, evidence: it.evidence };
    });
  }
  function computeTop10Ids(slot){
    return top10BoardAt(slot).map(it => it.id);
  }
  /* v26.4(표기 정리): 카드마다 실제 확인일(12/22·12/24·12/25·12/26)이 달라서 생기는 혼동 방지 — 실제 관측일 범위를 정직하게 병기 */
  function top10DateRange(){
    let mn = null, mx = null;
    cards.forEach(c => {
      const t = c.querySelector(".p-checked");
      if(!t) return;
      const m = t.textContent.match(/(\d{1,2})\/(\d{1,2})/);
      if(!m) return;
      const v = Number(m[1]) * 100 + Number(m[2]);
      if(mn === null || v < mn) mn = v;
      if(mx === null || v > mx) mx = v;
    });
    if(mn === null || mn === mx) return "";
    const f = v => Math.floor(v / 100) + "/" + (v % 100);
    return " (실제 관측일 " + f(mn) + "~" + f(mx) + ")";
  }
  function top10MetaAt(slot){
    return "상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준" + top10DateRange();
  }
  function setTop10Meta(el, text){
    if(!el) return;
    el.textContent = text;
  }
  const HOME_TOP_N = 10;   // v26.2: 홈 메인 '오늘의 추천 상품 TOP 10' (2줄×5칸) — 베스트 탭 #homeBest 와 같은 10종
  function renderTop10(slot){
    const s = (typeof slot === "number") ? slot : top10SlotNow();
    const board = top10BoardAt(s);
    const ids = board.map(it => it.id);
    const metaText = top10MetaAt(s);
    hpTop10Ids = ids.slice();
    hpTop10Slot = s;
    window.hpTop10 = hpTop10Ids.slice();
    window.hpBestToday = hpTop10Ids.slice();
    const grid = $("#v12Top10Grid"), meta = $("#v12Top10Meta");
    setTop10Meta(meta, metaText);
    const tdn = $("#toolbarDateNote"); if(tdn) tdn.textContent = "가격·리뷰는 카드별 실제 확인일 기준" + top10DateRange();
    if(grid){
      grid.innerHTML = "";
      board.slice(0, HOME_TOP_N).forEach((it, i) => {
        const id = it.id;
        const src = cardById.get(id);
        if(!src) return;
        const img = src.querySelector(".p-thumb img");
        const titleEl = src.querySelector(".p-title");
        const priceEl = src.querySelector(".p-price");
        const chkEl = src.querySelector(".p-checked");
        const detail = src.querySelector("a.p-detail");
        const title = titleEl ? titleEl.textContent.trim() : "";
        const code = src.dataset.code || "";
        const a = document.createElement("a");
        a.className = "v12-rank" + (i < 3 ? " is-top" : "");
        a.dataset.rank = String(i + 1);
        a.dataset.topId = id;
        if(code) a.dataset.code = code;
        if(detail){ a.setAttribute("href", detail.getAttribute("href")); }
        else { a.setAttribute("href", "#"); a.dataset.open = id; a.setAttribute("role", "button"); }
        a.setAttribute("aria-label", "오늘의 추천 " + (i + 1) + "위 " + title + " · " + (priceEl ? priceEl.textContent.trim() : "") + (code ? " · 상품번호 " + code : ""));
        const no = document.createElement("span");
        no.className = "v12-rank-no";
        no.textContent = String(i + 1);
        const th = document.createElement("span");
        th.className = "v12-rank-thumb";
        const im = document.createElement("img");
        im.src = img ? img.getAttribute("src") : "";
        im.alt = title;
        im.width = 720; im.height = 450; im.loading = "lazy";
        th.appendChild(im);
        if(code){
          const cs = document.createElement("span");
          cs.className = "v12-rank-code";
          cs.textContent = "#" + code;
          cs.setAttribute("aria-label", "상품번호 " + code);
          th.appendChild(cs);
        }
        const body = document.createElement("span");
        body.className = "v12-rank-body";
        const topRow = document.createElement("span");
        topRow.className = "v12-rank-top";
        const name = document.createElement("span");
        name.className = "v12-rank-name";
        name.textContent = title;
        topRow.appendChild(name);
        const metaRow = document.createElement("span");
        metaRow.className = "v12-rank-meta";
        const price = document.createElement("strong");
        price.className = "v12-rank-price";
        price.textContent = priceEl ? priceEl.textContent.trim() : "";
        metaRow.appendChild(price);
        (it.evidence || []).forEach(ev => {
          const sp = document.createElement("span");
          sp.className = "v12-rank-rev v12-rank-ev is-" + ev.cls;
          sp.textContent = ev.text;
          metaRow.appendChild(sp);
        });
        if(chkEl){
          const ds = document.createElement("span");
          ds.className = "v12-rank-date";
          ds.textContent = chkEl.textContent.trim();
          metaRow.appendChild(ds);
        }
        /* v26.2.1: TOP 10 장점 1줄 먼저 → 아쉬운 점 1줄 (카드와 같은 균형 · 실데이터 fit/con 만 사용) */
        const pcRow = document.createElement("span");
        pcRow.className = "v12-rank-pc";
        const fitSrc = src.querySelector(".p-fit");
        const fitTxt = fitSrc ? fitSrc.textContent.trim() : "";
        if(fitTxt){
          const pr = document.createElement("span"); pr.className = "v12-rank-pro";
          const pb = document.createElement("b"); pb.textContent = "장점"; pr.appendChild(pb);
          pr.appendChild(document.createTextNode(" " + fitTxt));
          pcRow.appendChild(pr);
        }
        const weakTxt = (src.dataset.con || "").replace(/^단점:\s*/, "").split(" · 패스:")[0].trim();
        if(weakTxt){
          const cn = document.createElement("span"); cn.className = "v12-rank-con";
          const cb = document.createElement("b"); cb.textContent = "아쉬운 점"; cn.appendChild(cb);
          cn.appendChild(document.createTextNode(" " + weakTxt));
          pcRow.appendChild(cn);
        }
        body.appendChild(topRow); body.appendChild(metaRow);
        if(pcRow.children.length) body.appendChild(pcRow);
        a.appendChild(no); a.appendChild(th); a.appendChild(body);
        grid.appendChild(a);
      });
    }
    const box = $("#homeBest"), bestMeta = $("#homeBestMeta");
    setTop10Meta(bestMeta, metaText);
    if(box){
      box.innerHTML = "";
      board.forEach((it, i) => { const c = cloneCard(it.id, { rank: i + 1, evidence: it.evidence }); if(c) box.appendChild(c); });
    }
    return ids.length;
  }
  window.hpTop10Engine = { slotNow: top10SlotNow, rankAt: top10RankAt, boardAt: top10BoardAt, metaAt: top10MetaAt, render: renderTop10 };

  function cloneCard(id, opts){
    const src = cardById.get(id);
    if(!src) return null;
    const c = src.cloneNode(true);
    c.removeAttribute("id");
    c.classList.remove("hidden");
    c.setAttribute("data-clone", "1");
    opts = opts || {};
    if(opts.rank){
      const th = c.querySelector(".p-thumb");
      const r = document.createElement("span");
      r.className = "rank-badge" + (opts.rank === 1 ? " top1" : "");
      r.textContent = opts.rank;
      r.setAttribute("aria-label", "베스트 순위 " + opts.rank + "위");
      th.appendChild(r);
    }
    if(opts.pill){
      const boxes = c.querySelector(".p-badges");
      if(boxes){
        const p = document.createElement("span");
        p.className = "p-pill pick";
        p.textContent = opts.pill;
        boxes.insertBefore(p, boxes.firstChild);
      }
    }
    if(opts.delta){
      const boxes = c.querySelector(".p-badges");
      if(boxes){
        const d = document.createElement("span");
        d.className = "p-pill q-rank-delta " + opts.delta.cls;
        d.textContent = opts.delta.text;
        d.setAttribute("aria-label", opts.delta.aria);
        boxes.appendChild(d);
      }
    }
    if(opts.evidence && opts.evidence.length){
      const title = c.querySelector(".p-title");
      if(title && !c.querySelector(".p-ev-row")){
        const row = document.createElement("div");
        row.className = "p-ev-row";
        opts.evidence.forEach(ev => {
          const sp = document.createElement("span");
          sp.className = "p-ev is-" + ev.cls;
          sp.textContent = ev.text;
          row.appendChild(sp);
        });
        title.insertAdjacentElement("afterend", row);
      }
    }
    return c;
  }
  /* ---------- KST 오늘 날짜 (히어로 맞대결 날짜 시드) ---------- */
  const KST_WEEKDAY = ["일", "월", "화", "수", "목", "금", "토"];
  function kstToday(){
    let iso;
    try {
      iso = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
    } catch(e){
      const t = new Date(Date.now() + (new Date().getTimezoneOffset() + 540) * 60000);
      iso = t.getFullYear() + "-" + String(t.getMonth() + 1).padStart(2, "0") + "-" + String(t.getDate()).padStart(2, "0");
    }
    const p = iso.split("-").map(Number);
    const utc = Date.UTC(p[0], p[1] - 1, p[2]);
    return {
      iso: iso,
      dayNum: Math.floor(utc / 86400000),
      label: p[1] + "월 " + p[2] + "일 (" + KST_WEEKDAY[new Date(utc).getUTCDay()] + ")"
    };
  }

  renderTop10();

  /* ---------- 메인 히어로: KST 날짜 시드 일일 A vs B 비교 ---------- */
  /* v23: 오늘의 맞대결 자동 매칭 풀 — build.py 가 products.json 에서 생성해 심은 JSON (카테고리 대표 17쌍 + 품목별 상위 2종 + 크로스 테마 → 30쌍+ 풀) */
  const HERO_PAIRS = (function(){
    try {
      const el = document.getElementById("heroPairsData");
      const d = el ? JSON.parse(el.textContent) : null;
      return (d && Array.isArray(d.pairs)) ? d.pairs : [];
    } catch(e){ return []; }
  })();
  let heroIso = null;
  let heroTodayIdx = 0;
  let heroActiveIdx = 0;
  /* v25 CLS: 첫 화면에서는 build.py 정적 슬라이드 1장만 두고, 사용자가 캐러셀을 조작하거나
     히어로가 화면 밖으로 나간 뒤에만 66장 전체를 렌더한다(슬라이드 높이 차이로 인한 CLS 0). */
  let heroExpanded = false;
  /* v25.5: 단위가격 문자열에서 '10g당 702원' 부분만 짧게 추출(총액 우세와 단위당 역전을 함께 보이게) */
  const HERO_UNIT_RE = /(\d+(?:\.\d+)?\s?(?:g|kg|ml|L|m|매|개|켤레|장|세트|롤|캡슐)당[^·(]*?원)/;
  function heroUnitShort(c){
    const raw = (c && c.dataset && c.dataset.unit) || (c && c.querySelector(".p-unit") ? c.querySelector(".p-unit").textContent : "");
    const m = HERO_UNIT_RE.exec(String(raw || ""));
    return m ? m[1].replace(/\s+/g, " ").replace("약 ", "").trim() : "";
  }
  /* v26.9: 퀴즈 정답 스포일러 방지 — 정답 전에는 가격·결론을 .hq-hide 칩('정답 후 공개')으로 가린다.
     build.py hero_hide_text / hero_hide_verdict / hero_spec_html 과 같은 규칙(원문은 DOM에 그대로 두고 CSS로만 가림). */
  const HERO_HIDE_COMP_RE = /(?:배|비쌈|비싸|저렴|높음|낮음|우세)/;
  function heroHideSeg(seg){
    if(seg.indexOf("원") === -1) return false;
    if(seg.indexOf("당") !== -1 && /[\d,.]\s*원/.test(seg)) return true;
    return /[\d,]+\s*원/.test(seg) && HERO_HIDE_COMP_RE.test(seg);
  }
  function heroHideText(text){
    return String(text || "").split(" · ").map(seg => (seg.trim() && heroHideSeg(seg)) ? '<span class="hq-hide">' + esc(seg) + '</span>' : esc(seg)).join(" · ");
  }
  const HERO_VERDICT_TRAIT_RE = /(?:가격|가성비|리뷰)/;
  const HERO_VERDICT_WIN_RE = /([AB](?:\s*우세)?)$/;
  function heroHideVerdict(text){
    /* 승자 토큰(A/B·A 우세/B 우세)만 가린다 — build.py hero_hide_verdict 와 동일 규칙 */
    return String(text || "").split(", ").map(seg => {
      const m = HERO_VERDICT_TRAIT_RE.test(seg) ? HERO_VERDICT_WIN_RE.exec(seg) : null;
      if(!m) return esc(seg);
      return esc(seg.slice(0, m.index)) + '<span class="hq-hide">' + esc(m[1]) + '</span>';
    }).join(", ");
  }
  function heroSpecMaskHtml(c){
    return String(heroSpecLine(c)).split(" · ").map(seg => (seg.indexOf("당") !== -1 && seg.indexOf("원") !== -1) ? '<span class="hq-hide">' + esc(seg) + '</span>' : esc(seg)).join(" · ");
  }
  function heroPriceText(c){
    const el = c.querySelector(".p-price");
    let t = el ? el.textContent.trim() : "";
    if(/^\d[\d,]*$/.test(t)) t += "원";
    return t;
  }
  function heroRevText(c){
    const r = numAttr(c.dataset.reviews);
    return r !== null ? ("리뷰 " + commaNum(r) + "개") : "";
  }
  function heroConText(c){
    const raw = c.dataset.con || (c.querySelector(".p-con") ? c.querySelector(".p-con").textContent : "");
    const con = String(raw).replace(/^단점:\s*/, "").split(/\s*·\s*패스:/)[0].trim();
    return con || "단점 정보 없음";
  }
  /* v25.2 핵심 강점: 모델코드(ZL-23AF·K560)·색상·개수만 있는 토큰 제거 + 단가/태그로 보충 — build.py hero_spec_text 와 동일 규칙 */
  const HERO_SPEC_COLOR_RE = /^(?:블랙|화이트|블루|네이비|그린|민트|핑크|레드|그레이|진그레이|쿨그레이|세이지그린|해링본그레이|딥블랙|아이보리|옐로우|베이지|트로피칼 레드|오션틸|화이트\+블루|샌드베이지|멜론민트|펄핑크|혼합색상)$/;
  const HERO_SPEC_UNIT_OK_RE = /^\d+(?:\.\d+)?(?:L|ml|g|kg|W|cm|mm|m|V|인치)$/;
  const HERO_SPEC_MODEL_RE = /^[A-Za-z0-9][A-Za-z0-9\-/+]*$/;
  function heroSpecTokenOk(tok){
    if(!tok) return false;
    if(tok.indexOf("당") !== -1) return false;
    if(/^리뷰\s/.test(tok) || /^\d+\/\d+\s*기준$/.test(tok)) return false;
    if(tok.indexOf("가격 변동") !== -1 || tok.indexOf("로켓배송") !== -1) return false;
    if(/^\d+(?:\.\d+)?\s*(?:개|세트|개입|입|켤레|롤|매|회분|팩|묶음)$/.test(tok)) return false;
    if(tok.length === 1 && tok >= "가" && tok <= "힣") return false;
    if(HERO_SPEC_COLOR_RE.test(tok)) return false;
    if(HERO_SPEC_MODEL_RE.test(tok) && /[A-Za-z]/.test(tok) && /\d/.test(tok) && !HERO_SPEC_UNIT_OK_RE.test(tok) && tok !== "A4") return false;
    return true;
  }
  function heroSpecNorm(tok){ return tok.replace(/[^0-9A-Za-z가-힣]/g, "").toLowerCase(); }
  function heroSpecLine(c){
    const specs = [], units = [];
    const push = (tok) => {
      const nt = heroSpecNorm(tok);
      if(!nt) return;
      for(const e of specs){
        const ne = heroSpecNorm(e);
        if(nt === ne || nt.indexOf(ne) === 0 || ne.indexOf(nt) === 0) return;
      }
      specs.push(tok);
    };
    const srcs = [];
    const u = c.querySelector(".p-unit");
    const meta = c.querySelector(".p-meta");
    if(u) srcs.push(u.textContent.trim());
    if(meta) srcs.push(meta.textContent.trim());
    srcs.forEach(src => {
      src.split(/\s+·\s+/).forEach(raw => {
        let x = raw.trim();
        if(!x) return;
        if(x.indexOf("당") !== -1 && x.indexOf("원") !== -1){
          x = x.replace(/\s*\([^)]*\)\s*$/, "").trim();
          if(units.indexOf(x) === -1) units.push(x);
          return;
        }
        x = x.replace(/\s*\(([^)]*)\)\s*$/, " $1").trim();
        if(heroSpecTokenOk(x)) push(x);
      });
    });
    const titleEl = c.querySelector(".p-title");
    const title = titleEl ? titleEl.textContent.trim() : "";
    if(specs.length < 3){
      const tagEls = c.querySelectorAll(".p-tags span");
      for(let i = 0; i < tagEls.length && specs.length < 3; i++){
        let t = tagEls[i].textContent.trim();
        if(!t || t.indexOf("로켓배송") !== -1) continue;
        if(title && title.indexOf(t) === 0) continue;
        t = t.replace(/\s*\(([^)]*)\)\s*$/, " $1").trim();
        if(!heroSpecTokenOk(t)) continue;
        push(t);
      }
    }
    for(let i = 0; i < units.length && specs.length < 3; i++){
      if(specs.indexOf(units[i]) === -1) specs.push(units[i]);
    }
    return specs.slice(0, 3).join(" · ") || "—";
  }
  /* 품절·삭제·판매종료 상품은 맞대결에서 자동 건너뛰기 (DOM 카드 실시간 확인) */
  function heroCardOk(c){
    if(!c) return false;
    if(c.dataset.soldout === "1" || c.classList.contains("soldout")) return false;
    const b = c.querySelector(".p-badges");
    if(b && /품절|판매\s*종료|삭제/.test(b.textContent)) return false;
    if(!c.querySelector(".p-price")) return false;
    return true;
  }
  function heroPairOk(pair){ return heroCardOk(cardById.get(pair.a)) && heroCardOk(cardById.get(pair.b)); }
  function heroSpec(c){
    return heroSpecLine(c);
  }
  function heroSpecHtml(c){
    const s = heroSpec(c);
    const i = s.indexOf(" (");
    if(i > 0) return esc(s.slice(0, i)) + "<br>" + esc(s.slice(i + 1));
    return esc(s);
  }
  function heroCmpVal(pair){ return pair.a + "," + pair.b; }
  function heroPriceVal(c){
    const v = numAttr(c.dataset.price);
    if(v !== null) return v;
    const el = c.querySelector(".p-price");
    const n = el ? parseInt(el.textContent.replace(/[^\d]/g, ""), 10) : NaN;
    return isNaN(n) ? null : n;
  }
  function heroRevVal(c){ return numAttr(c.dataset.reviews); }
  /* v26.4(전환율): A/B 메인 강조 버튼 = '가격 확인 →' — 상품 상세(/p/) 있으면 상세 직결, 없으면 쿠팡 제휴 링크 직결(금지어 0) */
  function heroBuyHtml(c, label){
    const cid = c.dataset.id || "";
    const detail = c.querySelector(".btn-row a.p-detail[href]");
    if(detail){
      return '<a class="btn primary hero-buy" href="' + esc(detail.getAttribute("href")) + '" data-hero-buy="' + esc(cid) + '" data-id="' + esc(cid) + '">' + label + '</a>';
    }
    const buy = c.querySelector('.btn-row a[data-store="coupang"][href], .btn-row a.primary[href], .btn-row a[href*="coupang.com"]');
    if(buy && buy.getAttribute("href")){
      return '<a class="btn primary hero-buy" href="' + esc(buy.getAttribute("href")) + '" target="_blank" rel="sponsored noopener noreferrer" data-hero-buy="' + esc(cid) + '" data-id="' + esc(cid) + '">' + label + '</a>';
    }
    return '<button class="btn primary hero-buy" type="button" data-open="' + esc(cid) + '">' + label + '</button>';
  }
  function heroSlideMarkup(pair, idx, todayIdx, info){
    const a = cardById.get(pair.a), b = cardById.get(pair.b);
    if(!heroCardOk(a) || !heroCardOk(b)) return "";
    const n = HERO_PAIRS.length;
    const isToday = idx === todayIdx;
    const cmpVal = heroCmpVal(pair);
    const ia = a.querySelector(".p-thumb img"), ib = b.querySelector(".p-thumb img");
    const codeA = a.dataset.code || "", codeB = b.dataset.code || "";
    const codeAHtml = codeA ? '<span class="vs-code" aria-label="상품번호 ' + esc(codeA) + '">#' + esc(codeA) + '</span>' : '';
    const codeBHtml = codeB ? '<span class="vs-code" aria-label="상품번호 ' + esc(codeB) + '">#' + esc(codeB) + '</span>' : '';
    const kicker = isToday ? esc(info.iso.replace(/-/g, ".")) : "지난 맞대결";
    const pa = heroPriceVal(a), pb = heroPriceVal(b), ra = heroRevVal(a), rb = heroRevVal(b);
    const revA = ra !== null ? commaNum(ra) + "개" : "—";
    const revB = rb !== null ? commaNum(rb) + "개" : "—";
    /* v26.9: 가격·리뷰 행은 승자 표시('총액 낮음'·'리뷰 많음'·hd-win)를 뺀 중립 표기 — 퀴즈 정답 스포일러 방지
       (퀴즈 4유형: 단위당/총액·리뷰 많은 쪽·더 비싼 쪽·가격 차이 — 어느 유형이든 정답을 바로 알려 주지 않게) */
    const unitA = heroUnitShort(a), unitB = heroUnitShort(b);
    const unitAHtml = unitA ? '<em class="hd-unit"><span class="hq-hide">' + esc(unitA) + '</span></em>' : '';
    const unitBHtml = unitB ? '<em class="hd-unit"><span class="hq-hide">' + esc(unitB) + '</span></em>' : '';
    const conA = pair.conA || heroConText(a), conB = pair.conB || heroConText(b);   /* v25.5: 쌍별 교정 아쉬운 점 우선 */
    const t0 = pair.brandA || (pair.tags && pair.tags[0]) || pair.shortA, t1 = pair.brandB || (pair.tags && pair.tags[1]) || pair.shortB;
    return '<article class="hero-slide' + (isToday ? ' is-today' : '') + '" data-hero-slide="' + idx + '" data-hero-pair="' + esc(cmpVal) + '" aria-roledescription="slide" aria-label="' + (isToday ? '오늘의 맞대결' : '지난 맞대결 ' + (idx + 1) + ' / ' + n) + '">'
      + '<div class="hero-copy">'
      + '<span class="hero-kicker">' + kicker + '</span>'
      + '<h2>' + esc(pair.head) + '<br> <span class="hl">' + esc(pair.shortA) + '</span> vs <span class="hl">' + esc(pair.shortB) + '</span></h2>'
      + '<p class="hero-verdict"><span class="hv-k">한눈에 결론</span> <span class="hv-t">' + heroHideVerdict(pair.verdict || "") + '</span></p>'
      + '<div class="hero-pros" role="group" aria-label="이런 분께 딱!">'
      + '<span class="hero-pros-badge">이런 분께 딱!</span>'
      + '<div class="hero-pros-row"><span class="hp-side" aria-label="A · ' + esc(pair.shortA) + '">A</span> <span class="hp-fit">' + esc(pair.fitA || '') + '</span></div>'
      + '<div class="hero-pros-row"><span class="hp-side" aria-label="B · ' + esc(pair.shortB) + '">B</span> <span class="hp-fit">' + esc(pair.fitB || '') + '</span></div>'
      + '</div>'
      + '<div class="hero-compare hero-diff" role="table" aria-label="핵심 차이 3줄 비교">'
      + '<div class="hero-diff-row hd-head" role="row"><span class="hd-k" role="columnheader"></span><span class="hd-cell hd-a" role="columnheader">A · ' + esc(t0) + '</span><span class="hd-cell hd-b" role="columnheader">B · ' + esc(t1) + '</span></div>'
      + '<div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">가격</span><span class="hd-cell hd-a" role="cell"><strong>' + esc(heroPriceText(a)) + '</strong>' + unitAHtml + '</span><span class="hd-cell hd-b" role="cell"><strong>' + esc(heroPriceText(b)) + '</strong>' + unitBHtml + '</span></div>'
      + '<div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">리뷰</span><span class="hd-cell hd-a" role="cell"><strong>' + revA + '</strong></span><span class="hd-cell hd-b" role="cell"><strong>' + revB + '</strong></span></div>'
      + '<div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">핵심 강점</span><span class="hd-cell hd-a" role="cell">' + heroSpecMaskHtml(a) + '</span><span class="hd-cell hd-b" role="cell">' + heroSpecMaskHtml(b) + '</span></div>'
      + '</div>'
      + '<div class="hero-cons" role="note" aria-label="아쉬운 점">'
      + '<span class="hc-k">아쉬운 점</span>'
      + '<span class="hero-cons-rows">'
      + '<span class="hd-con"><span class="hc-side">A</span> ' + heroHideText(conA) + '</span>'
      + '<span class="hd-con"><span class="hc-side">B</span> ' + heroHideText(conB) + '</span>'
      + '</span>'
      + '</div>'
      + '<div class="btn-row hero-btns">'
      + heroBuyHtml(a, 'A 현재가 보기 →')
      + heroBuyHtml(b, 'B 현재가 보기 →')
      + '<button class="btn hero-save-all" type="button" data-hero-save="' + esc(cmpVal) + '">둘 다 찜</button>'
      + '<button class="btn" type="button" data-hero-cmp="' + esc(cmpVal) + '" aria-label="오늘의 맞대결 상세 비교 열기">상세 비교</button>'
      + '</div>'
      + heroQuizHtml(pair)
      + '</div>'
      + '<div class="hero-media hero-vs" role="group" aria-label="A와 B 상품 사진 나란히 비교">'
      + '<div class="hero-vs-pane hero-vs-a">'
      + '<div class="hero-vs-img"><img src="' + esc(ia ? ia.getAttribute("src") : "") + '" alt="' + esc(ia ? ia.alt : "") + '"' + (isToday ? ' loading="eager" fetchpriority="high"' : ' loading="lazy"') + '></div>'
      + '<span class="hero-vs-cap"><span class="vs-side">A</span><span class="vs-name">' + esc(pair.shortA) + '</span>' + codeAHtml + '</span>'
      + '</div>'
      + '<span class="hero-vs-badge" aria-hidden="true">VS</span>'
      + '<div class="hero-vs-pane hero-vs-b">'
      + '<div class="hero-vs-img"><img src="' + esc(ib ? ib.getAttribute("src") : "") + '" alt="' + esc(ib ? ib.alt : "") + '"' + (isToday ? ' loading="eager" fetchpriority="high"' : ' loading="lazy"') + '></div>'
      + '<span class="hero-vs-cap"><span class="vs-side">B</span><span class="vs-name">' + esc(pair.shortB) + '</span>' + codeBHtml + '</span>'
      + '</div>'
      + (isToday ? '<span class="hero-badge">오늘의 맞대결</span>' : '')
      + '<span class="ad-badge">광고 포함</span>'
      + '</div></article>';
  }
  function setHeroActive(i){
    const track0 = $("#heroTrack");
    const heroN = (track0 && track0.children.length) ? track0.children.length : HERO_PAIRS.length;
    const idx = Math.max(0, Math.min(Math.max(0, heroN - 1), i));
    heroActiveIdx = idx;
    const dots = $("#heroDots");
    if(dots){
      for(let k = 0; k < dots.children.length; k++){
        const d = dots.children[k];
        const on = k === idx;
        d.classList.toggle("active", on);
        if(on){ d.setAttribute("aria-current", "true"); }
        else { d.removeAttribute("aria-current"); }
      }
    }
    const heroEl = $("#heroSection");
    if(heroEl){
      heroEl.setAttribute("data-hero-active", String(idx));
      const track = $("#heroTrack");
      const slide = track && track.children[idx];
      if(slide && slide.dataset.heroPair) heroEl.setAttribute("data-hero-pair", slide.dataset.heroPair);
    }
    heroQuizSyncId();
  }
  function heroScrollTo(i, smooth){
    const track = $("#heroTrack");
    if(!track) return;
    const n = track.children.length || HERO_PAIRS.length;
    if(!n) return;
    const idx = ((i % n) + n) % n;
    const slide = track.children[idx];
    const left = slide ? track.scrollLeft + (slide.getBoundingClientRect().left - track.getBoundingClientRect().left) : idx * track.clientWidth;
    if(smooth && track.scrollTo) track.scrollTo({ left: left, behavior: "smooth" });
    else track.scrollLeft = left;
    setHeroActive(idx);
  }
  function heroUpdateFromScroll(){
    const track = $("#heroTrack");
    if(!track || !track.clientWidth) return;
    const idx = Math.max(0, Math.min(Math.max(0, track.children.length - 1), Math.round(track.scrollLeft / track.clientWidth)));
    if(idx !== heroActiveIdx) setHeroActive(idx);
  }
  function renderHero(){
    const heroEl = $("#heroSection");
    if(!heroEl) return null;
    const info = kstToday();
    heroIso = info.iso;
    const kicker = $("#v12Today");
    if(kicker) kicker.textContent = info.label + " · 하루픽 셀렉션";
    const n = HERO_PAIRS.length;
    if(!n){ heroEl.classList.add("hidden"); return null; }
    if(!heroExpanded){
      /* 정적 오늘 슬라이드가 있으면 그대로 유지 — 첫 진입 화면 떨림 방지 */
      const trk0 = $("#heroTrack");
      if(trk0 && trk0.querySelector(".hero-slide.is-today")){
        heroEl.classList.remove("hidden");
        return null;
      }
    }
    const todayIdx = ((info.dayNum % n) + n) % n;
    /* 오늘의 맞대결이 항상 슬라이드 0(맨앞) — 오늘 → 어제 → 그제 → … 순, 품절/삭제 상품 쌍은 자동 건너뛰기 */
    const order = HERO_PAIRS.map((p, i) => HERO_PAIRS[(todayIdx - i + n) % n]).filter(heroPairOk);
    const track = $("#heroTrack");
    if(!order.length && track && track.querySelector(".hero-slide")){
      /* v24: 카테고리 샤드 로드 전(정적 TOP 10 카드만 있는 순간)에는 build.py 가 심은 오늘의 정적 슬라이드를 그대로 둔다 */
      heroEl.classList.remove("hidden");
      return null;
    }
    heroTodayIdx = 0;
    const prevIdx = heroActiveIdx;
    const prevSlideCount = track ? track.querySelectorAll(".hero-slide").length : 0;
    const keepIdx = (heroExpanded && prevIdx > 0 && prevIdx < order.length && order.length === prevSlideCount) ? prevIdx : 0;
    if(track){
      track.innerHTML = order.map((p, i) => heroSlideMarkup(p, i, 0, info)).join("");
      track.scrollLeft = 0;
    }
    const hint = $("#heroHint");
    if(hint) hint.textContent = order.length + "쌍 순환";
    const dots = $("#heroDots");
    if(dots){
      const dotMax = Math.min(order.length, 7);
      dots.innerHTML = order.slice(0, dotMax).map((p, i) => '<button class="c-dot' + (i === keepIdx ? ' active' : '') + '" type="button" data-hero-go="' + i + '" aria-label="' + (i === 0 ? '오늘의 맞대결 보기' : '지난 맞대결 ' + (i + 1) + ' / ' + order.length + ' 보기') + '"' + (i === keepIdx ? ' aria-current="true"' : '') + '></button>').join("")
        + (order.length > dotMax ? '<span class="hero-dots-more" aria-hidden="true">+' + (order.length - dotMax) + '</span>' : '');
    }
    const pair = order[0] || null;
    if(!pair){
      heroEl.classList.add("hidden");
      return null;
    }
    heroEl.classList.remove("hidden");
    heroEl.setAttribute("data-hero-pair", heroCmpVal(pair));
    heroEl.setAttribute("data-hero-date", info.iso);
    heroActiveIdx = keepIdx;
    heroScrollTo(keepIdx, false);
    quizRestoreAll();
    return pair;
  }
  function heroExpand(){
    if(heroExpanded) return false;
    const trk = $("#heroTrack");
    if(!trk) return false;
    heroExpanded = true;
    renderHero();
    return true;
  }
  (function initHeroCarousel(){
    const track = $("#heroTrack");
    if(!track) return;
    let raf = 0;
    track.addEventListener("scroll", () => {
      if(raf) return;
      raf = requestAnimationFrame(() => { raf = 0; heroUpdateFromScroll(); });
    }, { passive: true });
    const dots = $("#heroDots");
    if(dots) dots.addEventListener("click", e => {
      const b = e.target.closest("[data-hero-go]");
      if(!b) return;
      heroExpand();
      heroScrollTo(Number(b.dataset.heroGo), true);
      heroAutoKick();
    });
    const prev = $("#heroPrev"), next = $("#heroNext");
    if(prev) prev.addEventListener("click", () => { heroExpand(); heroScrollTo(heroActiveIdx - 1, true); heroAutoKick(); });
    if(next) next.addEventListener("click", () => { heroExpand(); heroScrollTo(heroActiveIdx + 1, true); heroAutoKick(); });
    track.addEventListener("keydown", e => {
      if(e.key === "ArrowRight"){ e.preventDefault(); heroExpand(); heroScrollTo(heroActiveIdx + 1, true); heroAutoKick(); }
      else if(e.key === "ArrowLeft"){ e.preventDefault(); heroExpand(); heroScrollTo(heroActiveIdx - 1, true); heroAutoKick(); }
    });
    /* 스와이프 시작 시 66장 확장(사용자 입력 직후 레이아웃 변화는 CLS 집계 제외)
       v26.7: 퀴즈 박스(#matchQuizBox) A/B·공유 터치는 확장(재렌더)으로 클릭이 유실되지 않게 제외 */
    const notQuiz = e => !!(e.target && e.target.closest && e.target.closest(".hqz"));
    track.addEventListener("pointerdown", (e) => { if(!heroExpanded && !notQuiz(e)) heroExpand(); }, { passive: true });
    track.addEventListener("touchstart", (e) => { if(!heroExpanded && !notQuiz(e)) heroExpand(); }, { passive: true });
    /* 히어로가 화면 위로 완전히 지나가면(스크롤 후) 조용히 66장 확장 — 보이는 영역 레이아웃 변화 0 */
    const heroSec = $("#heroSection");
    if(heroSec){
      const heroOutCheck = () => {
        if(heroExpanded) return;
        const hr = heroSec.getBoundingClientRect();
        if(hr.bottom < 10) heroExpand();
      };
      window.addEventListener("scroll", heroOutCheck, { passive: true });
    }

    /* v25.2: 15초 자동 넘김 — 2px 진행 바(scaleX CSS 애니메이션) + 일시정지/재생 일시정지 버튼
       터치·호버·포커스·탭 비활성 시 일시정지, 모션 줄이기 설정이면 끔. 세션 토글(저장 안 함). */
    const HERO_AUTO_MS = 15000;
    const reduceMotion = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    const progressEl = $("#heroProgress");
    const progressFill = $("#heroProgressFill");
    const pauseBtn = $("#heroPause");
    let autoTimer = 0, autoDeadline = 0, autoRemain = HERO_AUTO_MS;
    let autoHover = false, autoFocus = false, autoTouch = false, autoUserPaused = false;
    function heroBarRunning(){
      if(!progressFill) return;
      progressFill.style.animationDuration = HERO_AUTO_MS + "ms";
      progressFill.classList.remove("is-run");
      void progressFill.offsetWidth;
      progressFill.classList.add("is-run");
    }
    function heroBarPause(paused){ if(progressEl) progressEl.classList.toggle("is-paused", !!paused); }
    function heroPauseBlocked(){ return reduceMotion || document.hidden || autoHover || autoFocus || autoTouch || autoUserPaused; }
    const HPAUSE_SVG = '<svg class="hpause-ico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 5v14M16 5v14" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>';
    const HPLAY_SVG = '<svg class="hpause-ico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 5l11 7-11 7z" fill="currentColor"/></svg>';
    function syncPauseBtn(){
      if(!pauseBtn) return;
      pauseBtn.innerHTML = autoUserPaused ? HPLAY_SVG : HPAUSE_SVG;
      pauseBtn.setAttribute("aria-label", autoUserPaused ? "자동 넘김 다시 시작" : "자동 넘김 일시정지");
      pauseBtn.setAttribute("aria-pressed", autoUserPaused ? "true" : "false");
      pauseBtn.classList.toggle("is-paused", autoUserPaused);
    }
    function heroAutoStop(){ if(autoTimer){ clearTimeout(autoTimer); autoTimer = 0; } }
    function heroAutoArm(){
      heroAutoStop();
      if(heroPauseBlocked()) return;
      autoDeadline = performance.now() + autoRemain;
      autoTimer = setTimeout(() => {
        autoTimer = 0;
        if(heroPauseBlocked()) return;
        if(!heroExpanded) heroExpand();
        const t = $("#heroTrack");
        const n = t ? t.children.length : 0;
        if(n > 1) heroScrollTo(heroActiveIdx + 1, true);
        heroAutoReset();
      }, autoRemain);
    }
    function heroAutoReset(){
      autoRemain = HERO_AUTO_MS;
      heroAutoStop();
      if(heroPauseBlocked()){ heroBarPause(true); return; }
      heroBarRunning();
      heroBarPause(false);
      heroAutoArm();
    }
    function heroAutoPause(){
      if(autoTimer){
        autoRemain = Math.max(0, autoDeadline - performance.now());
        heroAutoStop();
      }
      heroBarPause(true);
    }
    function heroAutoResume(){
      if(heroPauseBlocked()){ heroBarPause(true); return; }
      heroBarPause(false);
      if(!autoTimer) heroAutoArm();
    }
    function heroAutoKick(){ if(!reduceMotion) heroAutoReset(); }
    if(pauseBtn){
      syncPauseBtn();
      pauseBtn.addEventListener("click", () => {
        autoUserPaused = !autoUserPaused;
        syncPauseBtn();
        if(autoUserPaused) heroAutoPause();
        else heroAutoReset();
      });
    }
    window.hpHeroAuto = { start: heroAutoReset, stop: heroAutoPause, resume: heroAutoResume, ms: HERO_AUTO_MS,
      reduceMotion: reduceMotion, paused: () => autoUserPaused, remain: () => autoRemain,
      running: () => !!autoTimer, progress: progressEl };
    if(!reduceMotion){
      track.addEventListener("touchstart", () => { autoTouch = true; heroAutoPause(); }, { passive: true });
      track.addEventListener("touchend", () => { autoTouch = false; heroAutoResume(); }, { passive: true });
      track.addEventListener("touchcancel", () => { autoTouch = false; heroAutoResume(); }, { passive: true });
      track.addEventListener("mouseenter", () => { autoHover = true; heroAutoPause(); });
      track.addEventListener("mouseleave", () => { autoHover = false; heroAutoResume(); });
      track.addEventListener("focusin", () => { autoFocus = true; heroAutoPause(); });
      track.addEventListener("focusout", () => { autoFocus = false; heroAutoResume(); });
      document.addEventListener("visibilitychange", () => { if(document.hidden) heroAutoPause(); else heroAutoResume(); });
      heroAutoReset();
    } else {
      if(pauseBtn) pauseBtn.hidden = true;
      heroBarPause(true);
    }
  })();
  window.hpHero = { pairs: HERO_PAIRS, available: () => HERO_PAIRS.filter(heroPairOk), render: renderHero, expand: heroExpand, expanded: () => heroExpanded, pairForDay: d => HERO_PAIRS[((d % HERO_PAIRS.length) + HERO_PAIRS.length) % HERO_PAIRS.length], goTo: heroScrollTo, todayIdx: () => heroTodayIdx, activeIdx: () => heroActiveIdx };

  /* ---------- v26.7: 오늘의 맞대결 1초 퀴즈 — 단위당/총액 승자 · 연속 기록 · 도전장 공유 ----------
     · 로그인 0 · 가짜 %/포인트 0 — 모든 정답은 build.py hero_quiz()가 단위가격/총액 실데이터로 계산해 slide data-q 에 싣는다.
     · data-q = "mode|winner|basis|diff|lowTot" (u=단위당, t=총액 · winner '=' 은 동점) */
  const QUIZ_STREAK_KEY = "hp_quiz_streak";
  const QUIZ_TODAY_KEY = "hp_quiz_today";
  const QUIZ_SHARE_URL = "https://harupick.github.io/#heroSection";
  function pickDiverseQuiz(pair){
    const base = Array.isArray(pair.quiz) ? pair.quiz : ["t", "=", "", 0, ""];
    const ca = cardById.get(pair.a), cb = cardById.get(pair.b);
    const pa = ca ? numAttr(ca.dataset.price) : null;
    const pb = cb ? numAttr(cb.dataset.price) : null;
    const ra = ca ? numAttr(ca.dataset.reviews) : null;
    const rb = cb ? numAttr(cb.dataset.reviews) : null;
    const key = String(pair.a || "") + ":" + String(pair.b || "");
    let h = 0; for(let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) >>> 0;
    const slot = h % 4;
    if(slot === 1 && ra && rb && ra !== rb){
      return { q: ["r", ra > rb ? "A" : "B", "", Math.abs(ra - rb), ""], text: "사람들이 더 많이 써 본(리뷰 많은) 쪽은?", optA: "A", optB: "B" };
    }
    if(slot === 2 && pa && pb && pa !== pb){
      return { q: ["x", pa > pb ? "A" : "B", "", Math.abs(pa - pb), ""], text: "반전 퀴즈! 둘 중 가격이 더 비싼 쪽은?", optA: "A", optB: "B" };
    }
    if(slot === 3 && pa && pb && Math.abs(pa - pb) >= 1000){
      const diff = Math.abs(pa - pb);
      const mid = diff < 5000 ? 3000 : diff < 15000 ? 10000 : 20000;
      const win = diff > mid ? "B" : "A";
      const midTxt = commaNum(mid) + "원";
      return { q: ["p", win, midTxt, diff, ""], text: "둘의 가격 차이는 약 얼마일까요?", optA: midTxt + " 이하", optB: midTxt + " 초과" };
    }
    return {
      q: base,
      text: base[0] === "u" ? "이 둘 중 단위당 실제로 더 싼 쪽은?" : "이 둘 중 총액이 더 싼 쪽은?",
      optA: "A",
      optB: "B"
    };
  }
  function heroQuizHtml(pair){
    const dq = pickDiverseQuiz(pair);
    const q = dq.q;
    return '<div class="hqz" data-q="' + esc(q.join("|")) + '" role="group" aria-label="오늘의 가성비 퀴즈">'
      + '<p class="hqz-q">' + dq.text + '</p>'
      + '<div class="hqz-opts"><button class="hqz-opt" type="button" data-hqz="A" aria-label="' + esc(dq.optA + " " + (pair.shortA || "")) + ' 고르기">' + esc(dq.optA) + '</button>'
      + '<button class="hqz-opt" type="button" data-hqz="B" aria-label="' + esc(dq.optB + " " + (pair.shortB || "")) + ' 고르기">' + esc(dq.optB) + '</button></div>'
      + '<p class="hqz-res" role="status" aria-live="polite" hidden></p>'
      + '<div class="hqz-foot" hidden><span class="hqz-streak"></span><button class="hqz-share" type="button">친구한테 도전장 보내기</button></div>'
      + '</div><div class="vs-hub-link" style="margin-top:8px;text-align:right"><a href="/vs/" style="font-size:12.5px;font-weight:700;color:var(--sub);text-decoration:none">맞대결 65쌍 모아보기 →</a></div>';
  }
  function quizRead(k){ try { return JSON.parse(store.get(k) || "null"); } catch(e){ return null; } }
  function quizDayNum(iso){ const p = String(iso || "").split("-").map(Number); return (p.length === 3 && p[0] && p[1] && p[2]) ? Math.floor(Date.UTC(p[0], p[1] - 1, p[2]) / 86400000) : null; }
  function quizStreakFor(iso){
    const st = quizRead(QUIZ_STREAK_KEY);
    const prev = (st && typeof st.n === "number" && st.n > 0) ? Math.floor(st.n) : 0;
    if(st && st.last === iso && prev > 0) return prev;    /* 같은 날 재참여 → 유지 */
    const d0 = st ? quizDayNum(st.last) : null, d1 = quizDayNum(iso);
    return (d0 !== null && d1 !== null && d1 - d0 === 1) ? prev + 1 : 1;
  }
  function quizVerdict(q, pick){
    const mode = q[0], winner = (q[1] === "A" || q[1] === "B") ? q[1] : "", basis = q[2] || "", diff = Math.max(0, Number(q[3]) || 0), lowTot = q[4] || "";
    if(!winner) return { ok: true, text: "\uD83C\uDF89 정답! 두 상품 가격이 같아요" };
    const ok = pick === winner;
    if(mode === "r"){
      const tail = "리뷰가 " + commaNum(diff) + "개 더 많아요";
      return ok ? { ok: true, text: "\uD83C\uDF89 정답! " + winner + "가 " + tail } : { ok: false, text: "아쉬워요! " + winner + "가 " + tail };
    }
    if(mode === "x"){
      const tail = "총액이 " + commaNum(diff) + "원 더 비싸요";
      return ok ? { ok: true, text: "\uD83C\uDF89 반전 성공! " + winner + "가 " + tail } : { ok: false, text: "속으셨죠? " + winner + "가 " + tail };
    }
    if(mode === "p"){
      const side = winner === "A" ? basis + " 이하" : basis + " 초과";
      const tail = "실제 차이는 " + commaNum(diff) + "원(" + side + ")이에요";
      return ok ? { ok: true, text: "\uD83C\uDF89 감각 정확! " + tail } : { ok: false, text: "아쉬워요! " + tail };
    }
    const tail = (mode === "u" ? basis + "당 " : "총액 기준 ") + commaNum(diff) + "원 더 저렴해요";
    if(ok) return { ok: true, text: "\uD83C\uDF89 정답! " + winner + "가 " + tail };
    const glued = (mode === "u" && lowTot && lowTot !== winner && pick === lowTot) ? "겉가격은 낮아도 " : "";
    return { ok: false, text: "아쉬워요! " + glued + (mode === "u" ? "단위당 " : "") + winner + "가 " + tail };
  }
  function quizApply(box, pick, streakN, silent){
    const q = String(box.dataset.q || "").split("|");
    const v = quizVerdict(q, pick);
    box.classList.add("is-answered");
    const slideEl = box.closest ? box.closest(".hero-slide") : null;
    if(slideEl) slideEl.classList.add("is-quiz-done");   /* v26.9: 가려둔 가격·결론(.hq-hide) 공개 */
    box.dataset.pick = pick;
    $$(".hqz-opt", box).forEach(b => {
      const val = b.getAttribute("data-hqz");
      b.disabled = true;
      if(val === q[1]) b.classList.add("is-right");
      if(val === pick){ b.classList.add("is-pick"); if(!v.ok) b.classList.add("is-wrong"); }
    });
    const res = $(".hqz-res", box);
    if(res){ res.textContent = v.text; res.className = "hqz-res " + (v.ok ? "is-ok" : "is-no"); res.hidden = false; }
    const foot = $(".hqz-foot", box); if(foot) foot.hidden = false;
    const st = $(".hqz-streak", box); if(st) st.textContent = "\uD83D\uDD25 " + (streakN || 1) + "일 연속 절약 감각 체크";
    if(!silent && window.hpTrack){ try { hpTrack("quiz_answer", { result: v.ok ? "correct" : "wrong" }); } catch(e){} }
  }
  function quizRestoreAll(){
    const iso = kstToday().iso;
    const rec = quizRead(QUIZ_TODAY_KEY), st = quizRead(QUIZ_STREAK_KEY);
    const n = (st && typeof st.n === "number" && st.n > 0) ? Math.floor(st.n) : 0;
    $$(".hqz").forEach(box => {
      if(box.classList.contains("is-answered")) return;
      const slide = box.closest(".hero-slide");
      const pair = slide ? (slide.dataset.heroPair || "") : "";
      if(rec && rec.date === iso && rec.pick && rec.pair && rec.pair === pair) quizApply(box, rec.pick, n || 1, true);
    });
    heroQuizSyncId();
  }
  function heroQuizSyncId(){
    const boxes = $$("#heroTrack .hqz");
    if(!boxes.length) return;
    const trk = $("#heroTrack"), slide = trk ? trk.children[heroActiveIdx] : null;
    const target = slide ? slide.querySelector(".hqz") : null;
    boxes.forEach(b => { if(b.id === "matchQuizBox") b.removeAttribute("id"); });
    if(target) target.id = "matchQuizBox";
  }
  function quizPick(btn){
    const box = btn.closest(".hqz");
    if(!box || box.classList.contains("is-answered")) return;
    const pick = btn.getAttribute("data-hqz");
    const today = kstToday();
    const n = quizStreakFor(today.iso);
    store.set(QUIZ_STREAK_KEY, JSON.stringify({ n: n, last: today.iso }));
    const slide = box.closest(".hero-slide");
    /* 오늘의 맞대결(첫 슬라이드)만 복원 기록 — 지난 맞대결을 눌러도 오늘의 정답 복원은 유지 */
    if(slide && slide.classList.contains("is-today")){
      store.set(QUIZ_TODAY_KEY, JSON.stringify({ date: today.iso, pair: slide.dataset.heroPair || "", pick: pick }));
    }
    quizApply(box, pick, n, false);
  }
  function quizShareText(box){
    const q = String(box.dataset.q || "").split("|");
    const st = quizRead(QUIZ_STREAK_KEY);
    const n = (st && typeof st.n === "number" && st.n > 0) ? Math.floor(st.n) : 1;
    const line = q[0] === "u" ? "A vs B 중 단위당 더 싼 쪽 맞혀 보세요!" : "A vs B 중 총액이 더 싼 쪽 맞혀 보세요!";
    return "하루픽 오늘의 가성비 퀴즈 \u2705 (\uD83D\uDD25 " + n + "일 연속)\n" + line + "\n" + QUIZ_SHARE_URL;
  }
  function quizShare(btn){
    const box = btn.closest(".hqz"); if(!box) return;
    const text = quizShareText(box);
    const done = ok => { showToast(ok ? "도전장 복사 완료! 친구한테 붙여넣어 보세요" : "도전장 문구를 복사하지 못했어요"); if(ok && window.hpTrack){ try { hpTrack("quiz_share", {}); } catch(e){} } };
    if(navigator.clipboard && window.isSecureContext && navigator.clipboard.writeText){
      navigator.clipboard.writeText(text).then(() => done(true), () => done(fallbackCopy(text)));
      return;
    }
    done(fallbackCopy(text));
  }
  function quizLanding(smooth){
    const box = $("#matchQuizBox") || $("#heroTrack .hero-slide.is-today .hqz") || $(".hqz");
    if(!box) return false;
    /* v26.9: 모바일 384px 착지 조정 — #heroSection(섹션 최상단)이 아니라 퀴즈 박스를 화면 안 상단~중앙에 둔다.
       헤더(고정) 높이를 빼고, 퀴즈가 이미 화면 안에 보이면 사용자가 스크롤한 뒤엔 건드리지 않는다. */
    const go = () => {
      const r = box.getBoundingClientRect();
      const vh = window.innerHeight || document.documentElement.clientHeight || 0;
      const header = document.querySelector("header");
      const hh = header ? Math.round(header.getBoundingClientRect().height) : 0;
      if(vh <= 0) return;
      if(r.top >= hh + 4 && r.bottom <= vh - 8) return;   /* 이미 보이면 그대로 */
      const want = Math.max(hh + 10, Math.min(Math.round((vh - r.height) * 0.36), vh - r.height - 12));
      const top = Math.max(0, Math.round(window.scrollY + r.top - want));
      try { window.scrollTo({ top: top, behavior: smooth ? "smooth" : "auto" }); }
      catch(e){ try { window.scrollTo(0, top); } catch(e2){} }
    };
    requestAnimationFrame(() => { setTimeout(go, smooth ? 0 : 60); });
    return true;
  }
  function initHeroQuiz(){
    const sec = $("#heroSection");
    if(!sec) return;
    sec.addEventListener("click", (e) => {
      const opt = e.target.closest ? e.target.closest(".hqz-opt") : null;
      if(opt){ quizPick(opt); return; }
      const share = e.target.closest ? e.target.closest(".hqz-share") : null;
      if(share){ quizShare(share); }
    });
    quizRestoreAll();
    /* 공유 링크 착지 — #heroSection 으로 들어오면 오늘의 맞대결 퀴즈가 바로 보이게 조정
       (모바일 이미지·배너 로드로 레이아웃이 밀릴 수 있어 load·pageshow·지연 재확인까지 한 번 더 맞춘다) */
    const isQuizHash = () => location.hash === "#heroSection" || location.hash === "#matchQuizBox";
    if(isQuizHash()){
      quizLanding(false);
      window.addEventListener("load", () => { if(isQuizHash()) quizLanding(false); });
      window.addEventListener("pageshow", () => { if(isQuizHash()) quizLanding(false); });
      [350, 900].forEach(ms => setTimeout(() => { if(isQuizHash()) quizLanding(false); }, ms));
    }
  }
  window.hpQuiz = { streakFor: quizStreakFor, verdict: quizVerdict, text: quizShareText, landing: quizLanding };

  /* ---------- v15.1: 카테고리 시트(#catSheet) — 상황 4칩 + 분야별 2열 타일 (실카운트 = DOM data-cat/data-sit 실시간 계산) ---------- */
  function countBySit(key){
    return cards.filter(c => (c.dataset.sit || "").split(",").filter(Boolean).indexOf(key) !== -1).length;
  }
  function catSheetTile(cat){
    const n = countByCat(cat.key);
    const ico = CAT_ICON[cat.key] || "";
    return '<button class="cat-item" type="button" data-goto-cat="' + cat.key + '" aria-label="' + esc(cat.name) + " " + n + '종 바로 모아 보기">'
      + '<span class="ci-ico">' + ico + '</span>'
      + '<span class="ci-text"><span class="ci-name">' + esc(cat.name) + '</span><span class="ci-count">' + n + '종</span></span>'
      + '<span class="ci-arrow" aria-hidden="true">→</span>'
      + '</button>';
  }
  function buildCatSheet(){
    const g = $("#catListGrid");
    if(g){
      const live = CATS.filter(c => countByCat(c.key) > 0);
      g.innerHTML = live.map(catSheetTile).join("");
      const note = $("#catListNote");
      if(note) note.textContent = live.length + "개 분야 · 누르면 바로 모아 보여요";
    }
    $$("#catSitGrid [data-sit-count]").forEach(el => {
      const n = countBySit(el.dataset.sitCount);
      el.textContent = commaNum(n) + "종";
      const btn = el.closest(".cat-sit");
      const nameEl = btn ? btn.querySelector(".cs-name") : null;
      if(btn && nameEl) btn.setAttribute("aria-label", nameEl.textContent + " " + commaNum(n) + "종 바로 모아 보기");
    });
  }




  /* ---------- Saved & compare bar ---------- */
  function updateSavedUI(){
    $$(".heart[data-save]").forEach(btn => {
      const id = btn.dataset.save, saved = isSaved(id);
      btn.classList.toggle("saved", saved);
      btn.innerHTML = saved ? ICON.heartFill : ICON.heart;
      btn.setAttribute("aria-pressed", saved ? "true" : "false");
      btn.setAttribute("aria-label", saved ? "찜 해제" : "찜하기");
    });
    $$(".cmp-add[data-save], .cmp-remove[data-unsave]").forEach(b => {
      b.setAttribute("aria-pressed", isSaved(b.dataset.save || b.dataset.unsave) ? "true" : "false");
    });
    const savedCards = cards.filter(c => isSaved(c.dataset.id));
    savedCnt.textContent = savedCards.length;
    savedNavBtn.setAttribute("aria-label", "찜한 상품 " + savedCards.length + "개");
    savedNavBtn.setAttribute("title", "찜한 상품 " + savedCards.length + "개");
    savedNavBtn.classList.toggle("has-saved", savedCards.length > 0);

    if(savedCards.length === 0){
      compareBar.hidden = true;
      document.body.classList.remove("has-compare");
    } else {
      compareBar.hidden = false;
      document.body.classList.add("has-compare");
      cbCount.textContent = savedCards.length;
      cbThumbs.innerHTML = savedCards.slice(0, 4).map(c => {
        const img = c.querySelector(".p-thumb img");
        return '<img src="' + esc(img.getAttribute("src")) + '" alt="">';
      }).join("") + (savedCards.length > 4 ? '<span class="cb-more">+' + (savedCards.length - 4) + "</span>" : "");
      cbCompare.disabled = savedCards.length < 2;
      const savedTotal = computeTotal(savedCards);
      cbHint.textContent = savedCards.length < 2
        ? "1개 더 고르면 나란히 비교할 수 있어요"
        : (savedTotal.priced ? "예상 총액 약 " + savedTotal.sum.toLocaleString("ko-KR") + "원 · 눌러서 나란히 비교하기" : "눌러서 나란히 비교하기");
    }
    if(currentDetailId) syncDetailSave();
    if(compareOpen) renderCompare();
    updateBottomNav();
    if(typeof renderSavedPriceAlerts === "function") renderSavedPriceAlerts();
  }
  function toggleSave(id){
    if(!id) return;
    if(isSaved(id)){ store.del("save:" + id); clearSavedSnapshot(id); }
    else { store.set("save:" + id, "1"); setSavedSnapshot(id); }
    updateSavedUI();
    if(activeTab === "saved") applyFilter();
  }

  /* ---------- Filter / tabs / chips / sort ---------- */
  function isHomeMode(){
    return activeTab === "home" && !activeGroup && !bestMode && activeChip === "all" && !q.value.trim() && sitSel.size === 0 && passSel.size === 0 && !budgetSel && !sfHasAny();
  }
  /* v18: 가격 칩은 data-band 가 아니라 실제 data-price 숫자로 비교 (2만 원 이하 = 20,000원 이하) */
  function chipPriceOk(price, key){
    if(price === null) return false;
    if(key === "low") return price <= 20000;
    if(key === "mid") return price > 20000 && price <= 50000;
    if(key === "midhigh") return price > 50000 && price <= 100000;
    if(key === "high") return price > 100000;
    return true;
  }
  /* v18: 패스 조건 안전 매칭 — data-pass 토큰 + 카드 단점: 텍스트(소음 등)를 함께 봐서 단점 상품이 새지 않게 */
  const PASS_TEXT_RULES = {
    noise: /소음|소리가|소리 ?나|시끄러/,
    consumables: /소모품|소모성|교체비|교체 주기|필터 교체|캡슐|비닐 비용|리필/,
    app: /(^|[^가-힣])앱(?!스)/,
    space: /자리를 차지|자리 차지|공간(이|을) (필요|차지|많|들)|부피|차지함|무게가 (크|무거|있)|크고 무거/,
    clean: /세척|청소(가|를| 필요|해야)|비움|비워|관리(가|를) 필요|물때/
  };
  function passWeakText(c){
    const con = c.dataset.con || "";
    const weak = con.replace(/^단점:\s*/, "").split(/\s*·\s*패스:/)[0];
    return weak.replace(/저소음|무소음|식기세척기/g, "");
  }
  function passTextHit(c, key){
    const rx = PASS_TEXT_RULES[key];
    return !!(rx && rx.test(passWeakText(c)));
  }
  function passCardHit(c, key){
    return (c.dataset.pass || "").split(",").indexOf(key) !== -1 || passTextHit(c, key);
  }
  function adCards(){ return cards.filter(c => c.dataset.kind === "ad"); }
  function cardMatches(c){
    if(activeTab === "saved"){ if(!isSaved(c.dataset.id)) return false; }
    else if(activeTab !== "home" && activeTab !== "all"){ if(c.dataset.cat !== activeTab) return false; }
    if(activeGroup && CAT_GROUP[c.dataset.cat] !== activeGroup) return false;
    if(activeChip !== "all"){
      if(activeChip === "info"){ if(c.dataset.cat !== "info") return false; }
      else if(c.dataset.kind !== "ad" || !chipPriceOk(numAttr(c.dataset.price), activeChip)) return false;
    } else if(activeTab !== "info" && activeTab !== "saved" && c.dataset.kind !== "ad") return false;
    if(sitSel.size || passSel.size || budgetSel || sfHasAny()){
      if(c.dataset.kind !== "ad") return false;
      if(sitSel.size){
        const sits = (c.dataset.sit || "").split(",").filter(Boolean);
        if(!sits.some(s => sitSel.has(s))) return false;
      }
      if(passSel.size){
        const pts = (c.dataset.pass || "").split(",").filter(Boolean);
        if(pts.some(t => passSel.has(t))) return false;
        if(Array.from(passSel).some(k => passTextHit(c, k))) return false;
      }
      if(budgetSel && !ftyBudgetOk(numAttr(c.dataset.price), budgetSel)) return false;
      /* v26.5: 딱 맞게 고르기 — 장점(AND)·가격 구간·쿠팡+토스·할인 확인·리뷰 1만+ */
      if(sfPros.length){
        for(let si = 0; si < sfPros.length; si++){ if(!ftyProHit(c, sfPros[si])) return false; }
      }
      if(!sfPriceOk(numAttr(c.dataset.price), sfPrice)) return false;
      if(sfToss && !qsHasToss(c)) return false;
      if(sfDeal && !dealDrops.has(c.dataset.id)) return false;
      if(sfRev){ const sr = numAttr(c.dataset.reviews); if(sr === null || sr < 10000) return false; }
    }
    const kw = q.value.trim();
    if(kw){
      const codeQ = parseCodeQuery(kw);
      if(codeQ){ if((c.dataset.code || "") !== codeQ) return false; }
      else {
        /* v26.6: 공용 검색 엔진 (오타·띄어쓰기·초성) — 드롭다운·검색 시트와 같은 규칙 */
        const idx = hpCardIndex(c);
        if(!hpMatched(idx.hNorm, idx.hJamo, kw)) return false;
      }
    }
    return true;
  }
  function sfParts(excludeKind){
    const parts = [];
    if(excludeKind !== "pro" && sfPros.length) parts.push("장점: " + sfPros.map(x => ftyProLabel(x)).join("·"));
    if(excludeKind !== "excl" && passSel.size) parts.push("제외: " + Array.from(passSel).map(x => PASS_LABEL[x] || x).join("·"));
    if(excludeKind !== "price" && sfPrice !== "all") parts.push("가격: " + (SF_PRICE_LABEL[sfPrice] || sfPrice));
    if(excludeKind !== "toss" && sfToss) parts.push("쿠팡+토스 비교");
    if(excludeKind !== "deal" && sfDeal) parts.push("할인 확인");
    if(excludeKind !== "rev" && sfRev) parts.push("리뷰 1만+");
    return parts;
  }
  /* v26.5: 상단 활성 조건 칩(#sfActiveChips) — 모든 적용 조건을 × 제거 칩으로 표시 */
  function sfActiveChipList(){
    const list = [];
    if(activeTab !== "home" && activeTab !== "all" && activeTab !== "saved" && activeTab !== "info"){
      list.push({ kind: "cat", val: activeTab, label: CAT_NAME[activeTab] || activeTab });
    }
    if(sitSel.size) Array.from(sitSel).forEach(x => list.push({ kind: "sit", val: x, label: "상황: " + (SIT_LABEL[x] || x) }));
    sfPros.forEach(x => list.push({ kind: "pro", val: x, label: "장점: " + ftyProLabel(x) }));
    Array.from(passSel).forEach(x => list.push({ kind: "excl", val: x, label: "제외: " + (PASS_LABEL[x] || x) }));
    if(sfPrice !== "all") list.push({ kind: "price", val: sfPrice, label: "가격: " + (SF_PRICE_LABEL[sfPrice] || sfPrice) });
    if(sfToss) list.push({ kind: "toss", val: "1", label: "쿠팡+토스 비교" });
    if(sfDeal) list.push({ kind: "deal", val: "1", label: "할인 확인" });
    if(sfRev) list.push({ kind: "rev", val: "1", label: "리뷰 1만+" });
    if(budgetSel) list.push({ kind: "budget", val: budgetSel, label: "예산: " + (FTY_BUDGET_LABEL[budgetSel] || budgetSel) });
    if(q.value.trim()) list.push({ kind: "kw", val: "", label: '"' + q.value.trim() + '" 검색' });
    if(sortSel && sortSel.value !== "recommended" && !bestMode) list.push({ kind: "sort", val: sortSel.value, label: "정렬: " + (SORT_LABEL[sortSel.value] || sortSel.value) });
    return list;
  }
  function renderSfActiveChips(){
    const box = $("#sfActiveChips");
    if(!box) return;
    const list = sfActiveChipList();
    box.innerHTML = list.map(ch => '<button class="sf-chip" type="button" data-sf-remove="' + ch.kind + '" data-sf-val="' + esc(ch.val || "") + '" aria-label="' + esc(ch.label + " 조건 해제") + '">' + esc(ch.label) + ' <span class="sf-chip-x" aria-hidden="true">×</span></button>').join("");
    box.classList.toggle("is-empty", !list.length);
  }
  function removeSfCondition(kind, val){
    if(kind === "cat"){ activeTab = "all"; bestMode = false; activeGroup = null; }
    else if(kind === "sit"){ sitSel.delete(val); }
    else if(kind === "pro"){ sfPros = sfPros.filter(x => x !== val); }
    else if(kind === "excl"){ passSel.delete(val); }
    else if(kind === "price"){ sfPrice = "all"; }
    else if(kind === "toss"){ sfToss = false; }
    else if(kind === "deal"){ sfDeal = false; }
    else if(kind === "rev"){ sfRev = false; }
    else if(kind === "budget"){ budgetSel = null; }
    else if(kind === "kw"){ q.value = ""; }
    else if(kind === "sort"){ sortSel.value = "recommended"; }
    applySort(); setNav(); applyFilter();
    if(!isHomeMode()) scrollToResults();
  }
  function syncFchips(){
    sitChips.forEach(ch => ch.setAttribute("aria-pressed", sitSel.has(ch.dataset.sit) ? "true" : "false"));
    passChips.forEach(ch => ch.setAttribute("aria-pressed", passSel.has(ch.dataset.pass) ? "true" : "false"));
    if(fastReset) fastReset.hidden = isHomeMode();
  }
  function syncQClear(){ if(qClear) qClear.hidden = !q.value.trim(); }
  function applyFilter(){
    syncQClear();
    syncFchips();
    const kw = q.value.trim();
    const homeMode = isHomeMode();
    const showBest = bestMode && !kw && activeChip === "all" && sitSel.size === 0 && passSel.size === 0 && !budgetSel && !sfHasAny();
    document.body.classList.toggle("home-mode", homeMode);
    hero.classList.toggle("hidden", !homeMode);
    homeView.classList.toggle("hidden", !homeMode);
    bestView.classList.toggle("hidden", !showBest);
    filterBar.classList.toggle("hidden", homeMode);
    shelvesView.classList.toggle("hidden", homeMode);

    /* v26: 상품번호(#042) 검색 — 일치 카드 강조 + 결과 하단 '쿠팡에서 더 찾아보기' 1줄 */
    const kwCode = parseCodeQuery(kw);
    if(kwCode){ $$("#shelvesView .p-card").forEach(x => x.classList.toggle("hp-code-hit", x.dataset.code === kwCode)); }
    else { $$(".p-card.hp-code-hit").forEach(x => x.classList.remove("hp-code-hit")); }
    const moreEl = $("#hp26More");
    if(moreEl){
      const showMore = !!kw && !homeMode;
      moreEl.hidden = !showMore;
      if(showMore){
        const ml = $("#hp26MoreLink"), mk = $("#hp26MoreKw");
        if(ml) ml.setAttribute("href", coupangSearchUrl(kw));
        if(mk) mk.textContent = kw;
      }
    }
    if(homeMode){
      emptyBox.classList.add("hidden");
      if(resultCount) resultCount.textContent = "전체 " + commaNum(adCards().length) + "종 이상";
      if(activeSummary) activeSummary.textContent = "홈 큐레이션";
      if(typeof syncSavedPickUI === "function"){ syncSavedPickUI(); applyRoleBadges(); updateLastViewedBar(); }
      return;
    }
    renderSfActiveChips();

    let visible = 0;
    shelves.forEach(sh => {
      let n = 0;
      $$(".p-card", sh).forEach(c => {
        const ok = cardMatches(c);
        c.classList.toggle("hidden", !ok);
        if(ok){ n++; visible++; }
      });
      const shelfOk = activeTab === "home" || activeTab === "all" || activeTab === "saved" || sh.dataset.shelf === activeTab;
      sh.classList.toggle("hidden", !(n > 0 && shelfOk));
    });
    emptyBox.classList.toggle("hidden", visible > 0);
    /* v26.6: 0건 스마트 구출 · 역할 배지(가성비 1위/가장 무난/성능·프리미엄) · 찜 비교 선택 UI */
    syncEmptyRescue(kw, visible);
    applyRoleBadges();
    syncSavedPickUI();
    updateLastViewedBar();

    const parts = [];
    if(activeGroup){ const g = GROUPS.find(x => x.key === activeGroup); if(g) parts.push(g.name); }
    if(activeTab !== "home" && activeTab !== "all") parts.push(TAB_LABEL[activeTab] || activeTab);
    if(activeTab === "all" && !activeGroup) parts.push("전체 상품");
    if(activeChip !== "all") parts.push(CHIP_LABEL[activeChip]);
    if(sitSel.size) parts.push("상황: " + Array.from(sitSel).map(x => SIT_LABEL[x] || x).join("·"));
    sfParts().forEach(x => parts.push(x));
    if(budgetSel) parts.push("예산: " + (FTY_BUDGET_LABEL[budgetSel] || budgetSel));
    if(kw) parts.push('"' + kw + '" 검색');
    if(sortSel.value !== "recommended") parts.push(SORT_LABEL[sortSel.value] || sortSel.value);
    if(resultCount) resultCount.textContent = "총 " + commaNum(visible) + "건";
    if(activeSummary) activeSummary.textContent = parts.length ? parts.join(" · ") : "전체 상품";
  }
  function setNav(){
    const menuActive = !["home", "all", "saved", "info"].includes(activeTab) && !activeGroup && !bestMode;
    navBtns.forEach(b => {
      let on = false;
      if(b === menuBtn) on = menuActive;
      else if(navBest && b === navBest) on = bestMode;
      else if(b.dataset.group) on = activeGroup === b.dataset.group;
      else if(b.dataset.tab) on = !bestMode && !activeGroup && activeTab === b.dataset.tab;
      b.classList.toggle("active", on);
    });
    updateBottomNav();
  }
  function setChipUI(){ chips.forEach(ch => ch.classList.toggle("active", ch.dataset.chip === activeChip)); }
  function scrollToResults(){
    requestAnimationFrame(() => {
      const h = headEl ? headEl.offsetHeight : 0;
      const y = filterBar.getBoundingClientRect().top + window.scrollY - h - 12;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    });
  }
  let filterFlashTimer = 0;
  function scrollToPassFilter(){
    const h = headEl ? headEl.offsetHeight : 0;
    const y = filterBar.getBoundingClientRect().top + window.scrollY - h - 12;
    window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    filterBar.classList.remove("is-flash");
    void filterBar.offsetWidth;
    filterBar.classList.add("is-flash");
    clearTimeout(filterFlashTimer);
    filterFlashTimer = setTimeout(() => filterBar.classList.remove("is-flash"), 1800);
  }
  function clearSfState(){
    sfPros = []; sfPrice = "all"; sfToss = false; sfDeal = false; sfRev = false;
  }
  function setTab(tab){
    bestMode = false; activeGroup = null;
    if(tab === "home"){ activeChip = "all"; sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState(); setChipUI(); q.value = ""; sortSel.value = "recommended"; applySort(); }
    activeTab = tab;
    setNav();
    applyFilter();
    if(tab === "all") scrollToResults();
    else window.scrollTo({ top: 0, behavior: "smooth" });
  }
  function gotoCategory(rawKey){
    const key = resolveCat(rawKey);   /* v26.5: 구 카테고리 키는 alias 로 새 13개 카테고리에 매핑 */
    if(!CAT_NAME[key]) return;
    bestMode = false; activeGroup = null; activeTab = key; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState();
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter(); scrollToResults();
  }
  function scrollToBest(){
    requestAnimationFrame(() => {
      if(!bestView) return;
      const h = headEl ? headEl.offsetHeight : 0;
      const y = bestView.getBoundingClientRect().top + window.scrollY - h - 12;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
    });
  }
  function goBest(){
    bestMode = true; activeGroup = null; activeTab = "all"; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState();
    setChipUI(); q.value = ""; sortSel.value = "reviews";
    applySort(); setNav(); applyFilter(); scrollToBest();
  }
  function setGroup(key){
    if(!GROUPS.some(g => g.key === key)) return;
    bestMode = false; activeGroup = key; activeTab = "all"; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState();
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter(); scrollToResults();
  }
  function setChip(key){
    bestMode = false;
    // Smart UX: if tapping a chip yields 0 results inside the current tab/group (e.g., 'saved' with 0 items or 'food' + 'high'), auto-expand to 'all' so the user never sees a blank screen!
    activeChip = key;
    let matchesHere = 0;
    if(key !== "all"){
      matchesHere = cards.filter(c => cardMatches(c)).length;
      if(matchesHere === 0){ activeTab = "all"; activeGroup = null; }
    }
    setChipUI();
    setNav();
    applyFilter();
    if(!isHomeMode()) scrollToResults();
  }
  function ensureFilterVisible(){
    if(activeTab === "home" || activeTab === "all" || activeTab === "saved") return;
    if(!cards.some(c => cardMatches(c))){ activeTab = "all"; activeGroup = null; }
  }
  function toggleSit(key){
    if(!SIT_LABEL[key]) return;
    if(sitSel.has(key)) sitSel.delete(key); else sitSel.add(key);
    if(sitSel.size || passSel.size) ensureFilterVisible();
    applySort(); setNav(); applyFilter();
    if(!isHomeMode()) scrollToResults();
  }
  /* v13.3 인기 칩 '원룸 필수템' → 상황 필터(studio) 자동 활성 + #shelvesView 결과로 이동 */
  function gotoSitChip(key){
    if(!SIT_LABEL[key]) return;
    bestMode = false; activeGroup = null; activeTab = "home"; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState(); sitSel.add(key);
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter(); scrollToResults();
  }
  /* v13.4 히어로 인기 칩: KST 시각(매시간)마다 알맞은 검증 칩 3개로 자동 전환 (외부 라이브러리 0 · 서버 비용 0 · 검증된 목적지만) */
  const TIME_CHIP_POOL = {
    heat:    { label: "전기세 아끼기", kind: "link", href: "/guide/winter-heating-cost.html" },
    vacuum:  { label: "원룸 청소기",   kind: "link", href: "/guide/vacuum-comparison.html" },
    studio:  { label: "원룸 필수템",   kind: "sit",  sit: "studio" },
    gift:    { label: "가성비 선물",   kind: "link", href: "/guide/seollal-gifts-2027.html" },
    desk:    { label: "책상템 추천",   kind: "sit",  sit: "desk" },
    camping: { label: "캠핑·차박템",   kind: "sit",  sit: "camping" },
    parents: { label: "부모님 선물",   kind: "sit",  sit: "parents" },
    pass:    { label: "조건 설정",     kind: "pass" }
  };
  /* KST 시간대별 5칩 풀 — 첫 3개가 그 시간대의 대표 조합이고, 매시간 한 칸씩 밀려 3개 조합이 자연스럽게 순환 */
  const TIME_CHIP_BANDS = [
    { key: "morning",   from: 6,  to: 10, pool: ["vacuum", "heat", "desk", "studio", "pass"] },
    { key: "afternoon", from: 11, to: 16, pool: ["desk", "studio", "gift", "vacuum", "heat"] },
    { key: "evening",   from: 17, to: 21, pool: ["heat", "studio", "gift", "desk", "pass"] },
    { key: "night",     from: 22, to: 5,  pool: ["heat", "camping", "parents", "gift", "studio"] }
  ];
  function getKstHour(d){
    const now = d || new Date();
    try {
      return Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Seoul", hour: "2-digit", hour12: false }).format(now)) % 24;
    } catch(e){
      return new Date(now.getTime() + (now.getTimezoneOffset() + 540) * 60000).getHours();
    }
  }
  function getTimeChips(hour){
    const h = ((Math.floor(Number(hour) || 0) % 24) + 24) % 24;
    let band = TIME_CHIP_BANDS[3];
    for(const b of TIME_CHIP_BANDS){
      if(b.from <= b.to ? (h >= b.from && h <= b.to) : (h >= b.from || h <= b.to)){ band = b; break; }
    }
    const since = ((h - band.from) % 24 + 24) % 24;
    const offset = since % band.pool.length;
    const ids = [0, 1, 2].map(i => band.pool[(offset + i) % band.pool.length]);
    return { hour: h, band: band.key, offset: offset, ids: ids, chips: ids.map(id => TIME_CHIP_POOL[id]) };
  }
  function timeChipMarkup(c){
    if(c.kind === "link") return '<a class="v12-chip" href="' + c.href + '">' + c.label + '</a>';
    if(c.kind === "sit") return '<button class="v12-chip" type="button" data-sit-chip="' + c.sit + '">' + c.label + '</button>';
    return '<button class="v12-chip" type="button" data-menu-pass>' + c.label + '</button>';
  }
  function renderTimeChips(hourOverride){
    const box = $("#v12Chips") || document.querySelector(".v12-chips");
    if(!box) return null;
    const info = getTimeChips(typeof hourOverride === "number" ? hourOverride : getKstHour());
    box.innerHTML = info.chips.map(timeChipMarkup).join("");
    box.setAttribute("data-time-band", info.band);
    box.setAttribute("data-time-hour", String(info.hour));
    return info;
  }
  window.hpTimeChips = { hour: getKstHour, chips: getTimeChips, render: renderTimeChips };
  function togglePass(key){
    if(!PASS_LABEL[key]) return;
    if(passSel.has(key)) passSel.delete(key); else passSel.add(key);
    if(sitSel.size || passSel.size) ensureFilterVisible();
    applySort(); setNav(); applyFilter();
    if(!isHomeMode()) scrollToResults();
  }
  function goSort(mode){
    bestMode = false;
    activeGroup = null;
    activeTab = "all";
    activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState();
    setChipUI();
    q.value = "";
    sortSel.value = mode;
    setNav();
    applySort();
    applyFilter();
    scrollToResults();
  }
  function resetAll(){
    bestMode = false; activeGroup = null; activeTab = "home"; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    clearSfState();
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  function applySort(){
    const mode = sortSel ? sortSel.value : "recommended";
    shelves.forEach(sh => {
      const grid = sh.querySelector(".p-grid");
      if(!grid) return;
      const list = $$(".p-card", grid);
      list.sort((a, b) => {
        const oa = origOrder.get(a) || 0, ob = origOrder.get(b) || 0;
        if(mode === "recommended") return oa - ob;
        if(mode === "reviews"){
          const ra = numAttr(a.dataset.reviews), rb = numAttr(b.dataset.reviews);
          if(ra === null && rb === null) return oa - ob;
          if(ra === null) return 1;
          if(rb === null) return -1;
          return (rb - ra) || (oa - ob);
        }
        if(mode === "discount"){
          const da = dealDrops.get(a.dataset.id), db = dealDrops.get(b.dataset.id);
          const ra = da ? Number(da.rate) || 0 : -1, rb = db ? Number(db.rate) || 0 : -1;
          return (rb - ra) || (oa - ob);
        }
        const pa = numAttr(a.dataset.price), pb = numAttr(b.dataset.price);
        if(pa === null && pb === null) return oa - ob;
        if(pa === null) return 1;
        if(pb === null) return -1;
        return ((mode === "price-desc" ? pb - pa : pa - pb)) || (oa - ob);
      });
      list.forEach(el => grid.appendChild(el));
    });
  }

  /* ---------- Shared element transition (View Transitions API, 외부 라이브러리 0) ---------- */
  const VT_NAME = "hp-shared-img";
  let vtActive = null;          // 진행 중 ViewTransition (중복 실행 방지)
  let detailSourceImg = null;   // 상세 모달을 연 카드 이미지 (닫을 때 되돌아갈 대상)

  function vtReducedMotion(){
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }
  function vtSupported(){
    return typeof document.startViewTransition === "function" && !vtReducedMotion();
  }
  function vtSetName(el, on){
    if(!el || !el.style) return;
    if(on){
      el.style.setProperty("view-transition-name", VT_NAME);
      el.setAttribute("data-vt", "1");
    } else {
      el.style.removeProperty("view-transition-name");
      el.removeAttribute("data-vt");
      if(!el.getAttribute("style")) el.removeAttribute("style");
    }
  }
  function vtVisible(el){
    if(!el || !el.isConnected) return false;
    const r = el.getBoundingClientRect();
    if(r.width <= 0 || r.height <= 0) return false;
    return r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth;
  }
  function vtClearNames(){
    $$("[data-vt]").forEach(el => vtSetName(el, false));
    const dm = $("#dmImg");
    if(dm) vtSetName(dm, false);
  }
  function vtCleanup(){
    vtActive = null;
    document.documentElement.classList.remove("vt-running");
    vtClearNames();
  }
  function vtPlay(update){
    if(vtActive || !vtSupported()){
      update();
      return false;
    }
    document.documentElement.classList.add("vt-running");
    let vt;
    try {
      vt = document.startViewTransition(update);
    } catch(e){
      update();
      vtCleanup();
      return false;
    }
    vtActive = vt;
    try { if(vt.updateCallbackDone && vt.updateCallbackDone.catch) vt.updateCallbackDone.catch(() => {}); } catch(e){}
    const done = () => { if(vtActive === vt) vtCleanup(); };
    try {
      if(vt.finished && vt.finished.then) vt.finished.then(done, done); else done();
    } catch(e){ done(); }
    setTimeout(done, 900);   // finished가 유실돼도 임시 view-transition-name을 반드시 제거
    return true;
  }

  /* ---------- Modals ---------- */
  /* v26.9 접근성: 열린 모달 외 배경은 inert, Tab/Shift+Tab은 맨 위 모달 안에서 순환 */
  const FOCUSABLE_SEL = 'a[href],area[href],button:not([disabled]),input:not([disabled]):not([type="hidden"]),select:not([disabled]),textarea:not([disabled]),iframe,object,embed,[contenteditable],[tabindex]:not([tabindex="-1"])';
  const MODAL_SKIP_TAGS = { SCRIPT: 1, STYLE: 1, LINK: 1, META: 1, TEMPLATE: 1, NOSCRIPT: 1 };
  function modalFocusables(m){
    return $$(FOCUSABLE_SEL, m).filter(el => !el.hasAttribute("disabled") && !el.hidden && el.getClientRects().length > 0);
  }
  function syncModalBackground(){
    const opens = $$(".modal.open");
    const top = opens.length ? opens[opens.length - 1] : null;
    $$("body > *").forEach(el => {
      if(MODAL_SKIP_TAGS[el.tagName] || el.id === "toast") return;   /* 스크립트·토스트(role=status)는 제외 */
      if(el.classList.contains("modal")){
        if(el === top){ el.removeAttribute("inert"); el.setAttribute("aria-hidden", "false"); }
        else { el.setAttribute("inert", ""); el.setAttribute("aria-hidden", "true"); }
      } else if(top){ el.setAttribute("inert", ""); }
      else { el.removeAttribute("inert"); }
    });
  }
  function openModal(m){
    lastFocus = document.activeElement;
    m.classList.add("open");
    m.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
    syncModalBackground();
    if(typeof updateLastViewedBar === "function") updateLastViewedBar();
    const c = m.querySelector(".modal-close") || modalFocusables(m)[0];
    if(c) setTimeout(() => { try { c.focus(); } catch(e){} }, 40);
  }
  function closeModal(m){
    if(!m) return;
    if(m === detailModal){
      const dmImg = $("#dmImg");
      const originImg = detailSourceImg;
      if(m.classList.contains("open") && !vtActive && dmImg && vtSupported() && vtVisible(originImg)){
        vtClearNames();
        vtSetName(dmImg, true);          // old: 상세 모달 사진
        vtPlay(function(){
          vtSetName(dmImg, false);
          vtSetName(originImg, true);    // new: 원래 카드 자리로 복귀 (이름 중복 없음)
          closeModalNow(m);
        });
        detailSourceImg = null;
        return;
      }
      detailSourceImg = null;
    }
    closeModalNow(m);
  }
  function closeModalNow(m){
    m.classList.remove("open");
    m.setAttribute("aria-hidden", "true");
    if(m === compareModal){ compareOpen = false; compareHeroMode = false; clearCmpParam(); }
    if(m === detailModal){ const wasId = currentDetailId; currentDetailId = null; clearProductHash(wasId); }
    if(m === searchSheet || m === menuModal || m === catSheet) updateBottomNav();
    const stillOpen = $$(".modal.open");
    if(!stillOpen.length) document.body.classList.remove("modal-open");
    syncModalBackground();
    if(typeof updateLastViewedBar === "function") updateLastViewedBar();
    if(!stillOpen.length && lastFocus && lastFocus.focus){ try { lastFocus.focus(); } catch(e){} }
    else if(stillOpen.length){ const tc = stillOpen[stillOpen.length - 1].querySelector(".modal-close"); if(tc){ try { tc.focus(); } catch(e){} } }
  }
  function openMenu(){
    if(!menuModal) return;
    $$(".modal.open").forEach(m => { if(m !== menuModal) closeModalNow(m); });
    openModal(menuModal);
    const body = menuModal.querySelector(".menu-body");
    if(body) body.scrollTop = 0;
    const sheet = menuModal.querySelector(".sheet");
    if(sheet) sheet.scrollTop = 0;
    updateBottomNav();
  }
  function openCompareModal(sharedIds, opts){
    const heroMode = !!(opts && opts.source === "hero");   // v20: 맞대결 → 일반 비교표 모드
    compareHeroMode = heroMode;
    sharedCompareIds = (Array.isArray(sharedIds) && sharedIds.length) ? sharedIds.slice(0, 4) : null;
    if(sharedCompareIds && !heroMode){
      try {
        const u = new URL(location.href);
        u.searchParams.set("cmp", sharedCompareIds.join(","));
        history.replaceState(null, "", u.pathname + u.search.replace(/%2C/gi, ",") + u.hash);
      } catch(e){}
    }
    compareOpen = true;
    hpTrk("open_compare", { product_ids: (sharedCompareIds || []).join(","), location: heroMode ? "hero_compare" : "compare" });
    renderCompare();
    openModal(compareModal);
  }
  /* ---------- 전기세 계산기 모달 (툴 도크에서 열기) ---------- */
  function openCalcModal(){
    if(calcModal) openModal(calcModal);
  }

  /* ---------- v26.2.1: 하루픽이 처음이신가요? — 초간단 3스텝 카드 (#guideStartBtn → #onboardModal) ---------- */
  const OB_ICO = {
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.2-3.2"/></svg>',
    scale: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v18M5 7h14M8 21h8"/><path d="M7 7 4 13a3 3 0 0 0 6 0z"/><path d="M17 7l-3 6a3 3 0 0 0 6 0z"/></svg>',
    palette: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a9 9 0 1 0 0 18c1.2 0 2-.8 2-1.8 0-.6-.3-1-.6-1.4-.3-.4-.5-.8-.5-1.3 0-1 .8-1.8 1.8-1.8H16a5 5 0 0 0 5-5c0-3.9-4-7-9-7z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10.5" cy="7.5" r="1"/><circle cx="15" cy="7.5" r="1"/></svg>'
  };
  const OB_STEPS = [
    { k: "STEP 1", ico: "search", title: "번호·이름 하나로 찾기",
      desc: "SNS에서 본 <b>#042</b>나 상품 이름을 넣으면, 하루픽 상품부터 쿠팡 검색까지 한 번에 찾아 드려요.",
      demo: '<span class="ob-demo-bar"><span class="ob-demo-q">#042</span><span class="ob-demo-go">검색 →</span></span><span class="ob-demo-flow"><span class="ob-demo-chip is-hit">하루픽 상품</span><span class="ob-demo-arrow">→</span><span class="ob-demo-chip">쿠팡 더 찾아보기</span></span>',
      cta: "검색해 보기", act: "search" },
    { k: "STEP 2", ico: "scale", title: "가격부터 단점까지 3초 비교",
      desc: "오늘의 맞대결과 TOP 10에서 <b>장점</b>과 <b>아쉬운 점</b>을 솔직하게 나란히 비교해요.",
      demo: '<span class="ob-demo-row is-pro"><b>장점</b> 2.3L 대용량 · 리뷰 170만</span><span class="ob-demo-row is-con"><b>아쉬운 점</b> 3개 묶음이라 보관 공간 필요</span>',
      cta: "오늘의 맞대결 보기", act: "hero" },
    { k: "STEP 3", ico: "palette", title: "나만의 화면 · 3초 맞춤 픽",
      desc: "전체 메뉴의 <b>화면 취향 설정</b>(18,816 조합)으로 내 눈에 맞게 바꾸고, <b>3초 맞춤 픽</b>으로 바로 추천받아요.",
      demo: '<span class="ob-demo-pal"><i></i><i></i><i></i><i></i><i></i><span>18,816 조합</span></span><span class="ob-demo-flow"><span class="ob-demo-chip is-hit">3초 맞춤 픽</span><span class="ob-demo-arrow">→</span><span class="ob-demo-chip">추천 3종</span></span>',
      cta: "화면 취향 설정 열기", act: "studio" }
  ];
  const onboardModal = $("#onboardModal");
  const onboardBody = $("#onboardBody");
  const onboardCount = $("#onboardCount");
  const onboardBar = $("#onboardBar");
  const onboardProgress = $("#onboardProgress");
  const onboardPrev = $("#onboardPrev");
  const onboardNext = $("#onboardNext");
  const guideStartBtn = $("#guideStartBtn");
  const ONBOARD_KEY = "hp_onboard_done";
  const ONBOARD_TOTAL = OB_STEPS.length;
  let onboardIdx = 0;

  function onboardSlideHtml(s, i){
    return '<section class="ob-step" data-ob-step="' + i + '" aria-label="' + (i + 1) + '단계 ' + esc(s.title) + '">'
      + '<div class="ob-visual" aria-hidden="true"><span class="ob-ico">' + (OB_ICO[s.ico] || OB_ICO.search) + '</span>' + s.demo + '</div>'
      + '<span class="ob-stepno">' + esc(s.k) + ' · ' + (i + 1) + '/' + ONBOARD_TOTAL + '</span>'
      + '<h3 class="ob-title">' + esc(s.title) + '</h3>'
      + '<p class="ob-desc">' + s.desc + '</p>'
      + '<button class="ob-action" type="button" data-ob-action="' + esc(s.act) + '">' + esc(s.cta) + '</button>'
      + '</section>';
  }
  function renderOnboard(i){
    onboardIdx = Math.max(0, Math.min(ONBOARD_TOTAL - 1, i));
    if(onboardBody){
      if(!onboardBody.querySelector(".ob-step")) onboardBody.innerHTML = OB_STEPS.map(onboardSlideHtml).join("");
      $$(".ob-step", onboardBody).forEach((s, n) => s.classList.toggle("active", n === onboardIdx));
    }
    const last = onboardIdx === ONBOARD_TOTAL - 1;
    if(onboardCount) onboardCount.textContent = (onboardIdx + 1) + " / " + ONBOARD_TOTAL;
    if(onboardBar) onboardBar.style.width = (((onboardIdx + 1) / ONBOARD_TOTAL) * 100) + "%";
    if(onboardProgress) onboardProgress.setAttribute("aria-valuenow", String(onboardIdx + 1));
    if(onboardPrev) onboardPrev.hidden = onboardIdx === 0;
    if(onboardNext){
      onboardNext.textContent = last ? "3초 맞춤 픽 바로 하기 →" : "다음 →";
      onboardNext.classList.toggle("is-cta", last);
    }
    const obSkip = $("#onboardSkip");
    if(obSkip) obSkip.textContent = last ? "직접 둘러보기" : "건너뛰기";
  }
  function openOnboard(){
    if(!onboardModal) return;
    renderOnboard(0);
    openModal(onboardModal);
  }
  function finishOnboard(){
    store.set(ONBOARD_KEY, "1");
    if(onboardModal) closeModal(onboardModal);
  }
  function scrollToHero(){
    if(!hero) return;
    const h = headEl ? headEl.offsetHeight : 0;
    const y = hero.getBoundingClientRect().top + window.scrollY - h - 12;
    window.scrollTo({ top: Math.max(0, y), behavior: vtReducedMotion() ? "auto" : "smooth" });
  }
  /* v12: 오늘의 맞대결은 홈 본문에 상시 표시 — 메뉴/튜토리얼의 '맞대결 보기'는 홈 전환 후 해당 섹션으로 스크롤 */
  function openHero(){
    bestMode = false; activeGroup = null; activeTab = "home"; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter();
    requestAnimationFrame(() => scrollToHero());
  }
  function closeHero(){
    setTab("home");
  }
  function showPassFilter(){
    /* v26.5: 예전 #filterBar 스크롤 점프 → 딱 맞게 고르기(#smartFilterSheet) 3탭 스마트 필터 시트로 업그레이드 */
    openSmartFilter();
  }

  /* ---------- Detail sheet ---------- */
  function syncDetailSave(){
    const b = $("#dmSave");
    if(!b) return;
    const saved = isSaved(currentDetailId);
    b.classList.toggle("saved", saved);
    b.innerHTML = (saved ? ICON.heartFill : ICON.heart) + " " + (saved ? "찜한 상품 · 비교함에 있음" : "찜해서 비교하기");
    b.setAttribute("aria-pressed", saved ? "true" : "false");
  }
  function openDetail(id, sourceImg){
    const card = cardById.get(id);
    if(!card) return;
    currentDetailId = id;
    hpTrk("view_item", { product_id: id, location: "detail_modal" });
    const img = card.querySelector(".p-thumb img");
    const dmImg = $("#dmImg");
    dmImg.src = img.getAttribute("src");
    dmImg.alt = img.alt;
    const badges = card.querySelector(".p-badges");
    $("#dmBadges").innerHTML = badges ? badges.innerHTML : "";
    $("#dmCat").textContent = card.querySelector(".p-cat").textContent;
    $("#dmTitle").textContent = card.querySelector(".p-title").textContent;
    const pEl = card.querySelector(".p-price");
    const dmPrice = $("#dmPrice");
    dmPrice.textContent = pEl.textContent;
    dmPrice.className = "dm-price" + (pEl.classList.contains("info-txt") ? " info-txt" : "") + (pEl.classList.contains("var") ? " var" : "");
    const metaEl = card.querySelector(".p-meta");
    $("#dmMeta").textContent = metaEl ? metaEl.textContent : "";
    const tags = card.querySelector(".p-tags");
    const unitEl = card.querySelector(".p-unit");
    const dmTags = $("#dmTags");
    let tagHtml = tags ? tags.innerHTML : "";
    if(unitEl){ tagHtml = '<span class="p-unit">' + esc(unitEl.textContent) + "</span>" + tagHtml; }
    if(tagHtml){ dmTags.innerHTML = tagHtml; dmTags.className = "p-tags"; }
    else { dmTags.innerHTML = ""; dmTags.className = "p-tags hidden"; }
    const fit = card.querySelector(".p-fit");
    const dmFit = $("#dmFit");
    if(fit){
      dmFit.innerHTML = '<span class="dm-pill rec">' + ICON.check + ' 장점 · 이런 분께 추천</span> <span class="dm-pill-txt">' + esc(fit.textContent) + '</span>';
      dmFit.hidden = false;
    }
    else { dmFit.hidden = true; }
    const dmCon = $("#dmCon");
    if(dmCon){
      const con = card.dataset.con || "";
      const cm = con.match(/^단점:\s*(.*?)\s*·\s*패스:\s*(.*)$/);
      if(cm){
        dmCon.innerHTML = '<div class="dm-con-line dm-con-weak"><span class="dm-pill weak">아쉬운 점</span> <span class="dm-pill-txt">' + esc(cm[1]) + '</span></div>'
          + '<div class="dm-con-line"><span class="dm-pill pass">' + ICON.minus + ' 이럴 땐 패스</span> <span class="dm-pill-txt">' + esc(cm[2]) + '</span></div>';
      } else {
        dmCon.textContent = con;
      }
      dmCon.hidden = !con;
    }
    const dmRel = $("#dmRel");
    if(dmRel){
      const rel = card.querySelector(".p-rel");
      if(rel){ dmRel.innerHTML = rel.innerHTML; dmRel.hidden = false; }
      else { dmRel.innerHTML = ""; dmRel.hidden = true; }
    }
    const dmLinks = $("#dmLinks");
    dmLinks.innerHTML = "";
    $$(".btn-row a", card).forEach(a => {
      const na = document.createElement("a");
      na.href = a.getAttribute("href");
      na.textContent = a.textContent.trim();
      na.className = a.classList.contains("primary") ? "btn primary" : "btn";
      if(a.getAttribute("target")) na.target = a.getAttribute("target");
      if(a.getAttribute("rel")) na.rel = a.getAttribute("rel");
      dmLinks.appendChild(na);
    });
    const dmTools = $("#dmTools");
    if(dmTools){
      const isAd = card.dataset.kind === "ad";
      const dmUnit = $("#dmUnitBtn"), dmIcs = $("#dmIcsBtn"), dmChart = $("#dmChartBtn");
      if(dmUnit) dmUnit.hidden = !(isAd && numAttr(card.dataset.price) !== null);
      if(dmIcs) dmIcs.hidden = !(isAd && icsConsumable(card));
      if(dmChart) dmChart.hidden = !isAd;
      dmTools.hidden = !(isAd && numAttr(card.dataset.price) !== null);
    }
    renderDetailSpark(id);
    renderDetailExtras(id);
    syncDetailSave();
    recordRecent(id);
    recordLastViewed(id);   /* v26.6: hp_last_viewed — "방금 보던 #042 이어 보기" 미니 바 */
    setProductHash(id);
    const originImg = (sourceImg && sourceImg.isConnected) ? sourceImg : null;
    if(originImg && !vtActive && vtSupported() && vtVisible(originImg)){
      vtClearNames();
      detailSourceImg = originImg;
      vtSetName(originImg, true);          // old: 목록/베스트 카드 사진
      vtPlay(function(){
        vtSetName(originImg, false);       // new: 상세 모달 사진으로 이름 이동 (동시 중복 방지)
        vtSetName(dmImg, true);
        openModal(detailModal);
      });
    } else {
      detailSourceImg = null;
      openModal(detailModal);
    }
  }

  /* ---------- Compare table ---------- */
  function cardLinks(card){
    return $$(".btn-row a", card).map(a => ({
      href: a.getAttribute("href"),
      text: a.textContent.trim(),
      primary: a.classList.contains("primary"),
      target: a.getAttribute("target") || "",
      rel: a.getAttribute("rel") || ""
    }));
  }
  function computeTotal(list){
    let sum = 0, priced = 0, variable = 0, missing = 0;
    list.forEach(c => {
      const p = numAttr(c.dataset.price);
      if(p === null){ missing++; return; }
      sum += p; priced++;
      const meta = c.querySelector(".p-meta"), priceEl = c.querySelector(".p-price");
      const t = (meta ? meta.textContent : "") + " " + (priceEl ? priceEl.textContent : "");
      if(t.indexOf("가격 변동") !== -1 || t.indexOf("~") !== -1) variable++;
    });
    return { sum: sum, priced: priced, variable: variable, missing: missing };
  }
  function totalMarkup(prefix, list){
    const t = computeTotal(list);
    if(!t.priced){
      return '<div class="cmp-total-main"><span>' + esc(prefix) + ' ' + list.length + '개 · 가격 정보가 없어 총액을 계산할 수 없어요</span></div>';
    }
    const sub = [];
    if(t.variable) sub.push("가격 변동 가능 표시 상품 " + t.variable + "개 포함 — 실제 결제 금액과 다를 수 있어요");
    if(t.missing) sub.push("가격 정보 없는 정보 글 " + t.missing + "개 제외");
    return '<div class="cmp-total-main"><span>' + esc(prefix) + ' ' + list.length + '개 예상 총액</span> <b>약 ' + t.sum.toLocaleString("ko-KR") + '원</b></div>'
      + (sub.length ? '<div class="cmp-total-sub">' + sub.join(" · ") + '</div>' : "");
  }
  function renderCompare(){
    const saved = cards.filter(c => isSaved(c.dataset.id));
    const heroMode = !!(compareHeroMode && sharedCompareIds && sharedCompareIds.length);
    const sharedMode = !heroMode && !!(sharedCompareIds && sharedCompareIds.length);
    let preview = false;
    let list;
    let exampleSet = new Set();
    if(sharedMode || heroMode){
      // 공유받은 비교표 / 맞대결 비교표: 사용자의 찜(localStorage)은 건드리지 않고 전달받은 상품만 나란히 표시
      list = sharedCompareIds.map(id => cardById.get(id)).filter(Boolean).slice(0, 4);
    } else {
      preview = saved.length < 2;
      // Empty-state preview: show 2 helpful example products (labeled 예시 비교) instead of a blank table.
      if(preview){
        const extra = COMPARE_EXAMPLE_IDS.map(id => cardById.get(id)).filter(c => c && saved.indexOf(c) === -1);
        list = saved.concat(extra).slice(0, 2);
      } else {
        list = saved.slice(0, 4);
      }
      exampleSet = new Set(preview ? list.filter(c => saved.indexOf(c) === -1).map(c => c.dataset.id) : []);
    }
    if(!list.length){ closeModal(compareModal); return; }
    currentCompareIds = list.map(c => c.dataset.id);
    const prices = list.map(c => numAttr(c.dataset.price));
    const revs = list.map(c => numAttr(c.dataset.reviews));
    const nPrices = prices.filter(v => v !== null), nRevs = revs.filter(v => v !== null);
    const minPrice = nPrices.length > 1 ? Math.min.apply(null, nPrices) : null;
    const maxRev = nRevs.length > 1 ? Math.max.apply(null, nRevs) : null;
    if(cmpTitle) cmpTitle.textContent = sharedMode ? "공유받은 비교표" : (heroMode ? "오늘의 맞대결 비교" : "찜한 상품 나란히 비교");

    let html = '<thead><tr><th class="cmp-rowhead">상품</th>';
    list.forEach(c => {
      const img = c.querySelector(".p-thumb img");
      const isInfo = c.dataset.kind === "info";
      const isExample = exampleSet.has(c.dataset.id);
      const isSavedItem = isSaved(c.dataset.id);
      const kindBadge = isInfo ? '<span class="cmp-badge">순수 정보</span>' : '<span class="cmp-badge ad">광고</span>';
      const badge = sharedMode
        ? '<span class="cmp-badge shared">공유받은 비교표</span>' + kindBadge
        : (heroMode ? kindBadge : (isExample ? '<span class="cmp-badge example">예시 비교</span>' : kindBadge));
      let actions;
      if(isSavedItem){
        actions = '<button type="button" class="cmp-remove" data-unsave="' + esc(c.dataset.id) + '">' + ICON.minus + ' 빼기</button>';
      } else {
        actions = '<div class="cmp-prev-actions"><button type="button" class="cmp-add" data-save="' + esc(c.dataset.id) + '">' + ICON.heart + ' 찜해서 담기</button>'
          + ((sharedMode || heroMode || isExample) ? '<button type="button" class="cmp-open" data-cmp-open="' + esc(c.dataset.id) + '">상품 보기 →</button>' : '')
          + '</div>';
      }
      html += '<th><div class="cmp-prod"><img src="' + esc(img.getAttribute("src")) + '" alt="' + esc(img.alt) + '">'
        + badge
        + '<strong>' + esc(c.querySelector(".p-title").textContent) + '</strong>'
        + actions
        + '</div></th>';
    });
    html += '</tr></thead><tbody>';

    html += '<tr><th class="cmp-rowhead">가격</th>';
    list.forEach((c, i) => {
      const el = c.querySelector(".p-price");
      const isInfo = c.dataset.kind === "info";
      const p = prices[i];
      let cell;
      if(p !== null){
        cell = (minPrice !== null && p === minPrice ? '<span class="cmp-best">비교 중 최저</span>' : "")
          + '<div class="cmp-price">' + esc(el.textContent) + '</div>';
      } else if(isInfo){
        cell = '<div class="cmp-price cmp-free">무료 정보</div>';
      } else {
        cell = '<div class="cmp-var">' + esc(el.textContent) + '</div>';
      }
      html += '<td>' + cell + '</td>';
    });
    html += '</tr>';

    html += '<tr><th class="cmp-rowhead">리뷰 수</th>';
    list.forEach((c, i) => {
      const r = revs[i];
      let cell;
      if(r !== null){
        cell = (maxRev !== null && r === maxRev ? '<span class="cmp-best">리뷰 최다</span>' : "")
          + '<div class="cmp-rev">' + r.toLocaleString("ko-KR") + '개</div>';
      } else if(c.dataset.kind === "info"){
        cell = '<span class="cmp-none">정보 글</span>';
      } else {
        cell = '<span class="cmp-none">—</span>';
      }
      html += '<td>' + cell + '</td>';
    });
    html += '</tr>';

    html += '<tr><th class="cmp-rowhead">카테고리</th>' + list.map(c => '<td>' + esc(c.querySelector(".p-cat").textContent) + '</td>').join("") + '</tr>';

    html += '<tr><th class="cmp-rowhead">추천 한 줄</th>' + list.map(c => {
      const f = c.querySelector(".p-fit");
      const metaEl = c.querySelector(".p-meta");
      // v20: 정보카드(info-heating·info-standby)에는 .p-fit/.p-meta 가 없어 TypeError → null 가드
      const txt = f ? f.textContent : (metaEl ? metaEl.textContent : (c.dataset.kind === "info" ? "순수 정보 글" : ""));
      return '<td><div class="cmp-fit">' + esc(txt) + '</div></td>';
    }).join("") + '</tr>';

    html += '<tr><th class="cmp-rowhead cmp-conhead">단점·패스</th>' + list.map(c => {
      const con = c.dataset.con || "";
      if(con) return '<td><div class="cmp-con">' + esc(con) + '</div></td>';
      return '<td><span class="cmp-none">' + (c.dataset.kind === "info" ? "정보 글" : "—") + '</span></td>';
    }).join("") + '</tr>';

    html += '<tr><th class="cmp-rowhead">링크</th>' + list.map(c => {
      const btns = cardLinks(c).map(l => {
        const cls = l.primary ? "cmp-link" : "cmp-link ghost";
        return '<a class="' + cls + '" href="' + esc(l.href) + '"'
          + (l.target ? ' target="' + esc(l.target) + '"' : "")
          + (l.rel ? ' rel="' + esc(l.rel) + '"' : "")
          + '>' + esc(l.text) + '</a>';
      }).join("");
      return '<td><div class="cmp-links">' + btns + '</div></td>';
    }).join("") + '</tr>';

    html += '</tbody>';
    compareTable.innerHTML = html;
    if(cmpPreview){
      cmpPreview.hidden = !preview && !sharedMode && !heroMode;
      cmpPreview.textContent = sharedMode
        ? "공유받은 비교표예요. 내 찜 목록은 그대로 유지돼요 — ‘찜해서 담기’를 누르면 내 비교표에 추가할 수 있어요."
        : (heroMode
            ? "오늘의 맞대결 두 상품을 나란히 비교했어요. ‘찜해서 담기’를 누르면 내 비교표에 추가할 수 있어요."
            : (preview
            ? (saved.length === 0
                ? "아직 찜한 상품이 없어요. 아래 예시 비교로 비교표를 미리 보여드려요 — ‘찜해서 담기’를 누르면 내 상품끼리 나란히 비교할 수 있어요."
                : "찜한 상품 1개에 예시 1개를 더해 비교표를 보여드려요. 예시 상품을 찜하면 내 상품끼리 비교할 수 있어요.")
            : ""));
    }
    if(cmpTotal){
      let totalHtml = "";
      if(sharedMode || heroMode){
        totalHtml = totalMarkup(heroMode ? "맞대결" : "비교표", list);
        if(saved.length){
          const st = computeTotal(saved);
          totalHtml += '<div class="cmp-total-sub">내 찜 목록 ' + saved.length + '개 예상 총액' + (st.priced ? " 약 " + st.sum.toLocaleString("ko-KR") + "원" : " — 가격 정보 없음") + '</div>';
        }
      } else if(saved.length){
        totalHtml = totalMarkup("찜한", saved);
      }
      cmpTotal.innerHTML = totalHtml;
      cmpTotal.hidden = !totalHtml;
    }
    cmpMore.hidden = sharedMode || heroMode || preview || saved.length <= 4;
    cmpMore.textContent = (!sharedMode && !heroMode && !preview && saved.length > 4) ? ("찜한 " + saved.length + "개 중 앞의 4개만 비교했어요.") : "";
  }

  /* ============ v26.6: 오타·띄어쓰기·초성 통합 검색 엔진 (히어로·헤더 드롭다운 + 검색 시트 + 전체 검색 공용) ============ */
  const HP_SYN_PAIRS = [
    ["에어프라이기", "에어프라이어"], ["후라이팬", "프라이팬"], ["써큘레이터", "서큘레이터"], ["멀티텝", "멀티탭"],
    ["배게", "베개"], ["썬크림", "선크림"], ["디퓨져", "디퓨저"], ["치솔", "칫솔"], ["씨타입", "c타입"], ["쉐이빙폼", "셰이빙폼"],
    ["로청", "로봇청소기"], ["공청기", "공기청정기"], ["식세기", "식기세척기"], ["음처기", "음식물처리기"], ["보배", "보조배터리"],
    ["블투", "블루투스"], ["드라이기", "헤어드라이어"], ["폼클렌징", "클렌징폼"], ["유산균", "프로바이오틱스"],
    ["전기장판", "전기요", "탄소매트"],
    ["신라면20", "신라면 20개"], ["물티슈100", "물티슈 100매"], ["생수2l", "생수 2L"], ["캡슐세제", "캡슐 세제"],
    ["건조기시트", "건조기 시트"], ["모니터암", "모니터 암"], ["마우스패드", "마우스 패드"], ["배변패드", "배변 패드"],
    ["요가매트", "요가 매트"], ["오메가3", "오메가 3"]
  ];
  function hpNorm(s){
    let t = String(s == null ? "" : s);
    try { t = t.normalize("NFKC"); } catch(e){}
    /* NFKC 가 호환용 자모(ㅅ·ㄹ·ㅁ)를 조합용 자모(U+1100~)로 바꾸므로 호환용으로 되돌린다 */
    t = t.replace(/[\u1100-\u1112]/g, ch => String.fromCharCode(0x3131 + (ch.charCodeAt(0) - 0x1100)));
    return t.toLowerCase().replace(/[\s\u00a0\u3000·,.\-_/\\()\[\]{}'"“”‘’!?~+&:;]+/g, "");
  }
  function hpJamo(s){
    const t = String(s == null ? "" : s); let out = "";
    for(let i = 0; i < t.length; i++){
      const c = t.charCodeAt(i);
      if(c >= 0xAC00 && c <= 0xD7A3){ out += String.fromCharCode(0x3131 + Math.floor((c - 0xAC00) / 588)); }
      else if(c >= 65 && c <= 90){ out += t.charAt(i).toLowerCase(); }
      else if((c >= 97 && c <= 122) || (c >= 48 && c <= 57) || (c >= 0x3131 && c <= 0x314E)){ out += t.charAt(i); }
    }
    return out;
  }
  const HP_SYN_MAP = (function(){
    const m = Object.create(null);
    HP_SYN_PAIRS.forEach(group => {
      const keys = group.map(hpNorm).filter(Boolean);
      keys.forEach(k => { if(!m[k]) m[k] = []; keys.forEach(x => { if(m[k].indexOf(x) === -1) m[k].push(x); }); });
    });
    return m;
  })();
  function hpHasJamo(s){ return /[\u3131-\u314E]/.test(s); }
  function hpVariants(norm){ const g = HP_SYN_MAP[norm]; return g ? g : [norm]; }
  function hpMatched(hayNorm, hayJamo, raw){
    const s = String(raw == null ? "" : raw).trim();
    if(!s) return true;
    const whole = hpNorm(s);
    if(!whole) return true;
    const parts = s.split(/\s+/).map(hpNorm).filter(Boolean);
    const terms = parts.length > 1 ? [whole].concat(parts) : [whole];
    for(let i = 0; i < terms.length; i++){
      const t = terms[i];
      if(hpHasJamo(t)){ if(hayJamo.indexOf(hpJamo(t)) === -1) return false; continue; }
      const vs = hpVariants(t);
      let ok = false;
      for(let j = 0; j < vs.length; j++){ if(hayNorm.indexOf(vs[j]) !== -1){ ok = true; break; } }
      if(!ok) return false;
    }
    return true;
  }
  function hpRank(titleNorm, titleJamo, hayNorm, hayJamo, raw){
    if(!hpMatched(hayNorm, hayJamo, raw)) return -1;
    const s = String(raw || "").trim();
    const whole = hpNorm(s);
    if(hpHasJamo(whole)){
      const j = hpJamo(whole);
      return titleJamo.indexOf(j) !== -1 ? 3 : 4;
    }
    const vs = hpVariants(whole);
    for(let i = 0; i < vs.length; i++){ if(titleNorm.indexOf(vs[i]) === 0) return 0; }
    for(let i = 0; i < vs.length; i++){ if(titleNorm.indexOf(vs[i]) !== -1) return 1; }
    for(let i = 0; i < vs.length; i++){ if(hayNorm.indexOf(vs[i]) !== -1) return 2; }
    return 4;
  }
  const HP_CARD_IDX = new WeakMap();
  function hpCardIndex(c){
    let idx = HP_CARD_IDX.get(c);
    if(idx) return idx;
    const t = c.querySelector(".p-title"), cat = c.querySelector(".p-cat"), fit = c.querySelector(".p-fit");
    const title = t ? t.textContent.trim() : "";
    const hay = ((c.dataset.search || "") + " " + title + " " + (cat ? cat.textContent : "") + " " + (c.dataset.con || "") + " " + (fit ? fit.textContent : ""));
    idx = { title: title, tNorm: hpNorm(title), tJamo: hpJamo(title), hNorm: hpNorm(hay), hJamo: hpJamo(hay) };
    HP_CARD_IDX.set(c, idx);
    return idx;
  }
  /* 0건 구출용 — 카테고리·키워드·초성 부분 매칭으로 가장 비슷한 하루픽 상품 N개 */
  function hpSimilarCards(list, rawKw, max){
    const qn = hpNorm(rawKw);
    if(!qn) return [];
    const qj = hpJamo(rawKw);
    const bigrams = [];
    for(let i = 0; i < qn.length - 1; i++) bigrams.push(qn.slice(i, i + 2));
    const scored = [];
    for(let i = 0; i < list.length; i++){
      const c = list[i];
      if(c.dataset.kind !== "ad" || !c.dataset.id) continue;
      const idx = hpCardIndex(c);
      let sc = 0;
      if(idx.tNorm.indexOf(qn) !== -1) sc += 20; else if(idx.hNorm.indexOf(qn) !== -1) sc += 14;
      if(qj && idx.tJamo.indexOf(qj) !== -1) sc += 12;
      for(let b = 0; b < bigrams.length; b++){ if(idx.tNorm.indexOf(bigrams[b]) !== -1) sc += 3; }
      for(let k = 0; k < qn.length; k++){ if(idx.tNorm.indexOf(qn.charAt(k)) !== -1) sc += 1; }
      if(sc > 0) scored.push({ c: c, sc: sc, rev: numAttr(c.dataset.reviews) || 0 });
    }
    scored.sort((a, b) => (b.sc - a.sc) || (b.rev - a.rev));
    return scored.slice(0, max).map(x => x.c);
  }
  function hpSimItemHtml(c, attr, codeAttr){
    const idx = hpCardIndex(c);
    const img = c.querySelector(".p-thumb img");
    const priceEl = c.querySelector(".p-price");
    const rev = numAttr(c.dataset.reviews);
    const code = c.dataset.code || "";
    return '<button class="hp-sim-item" type="button" ' + attr + '="' + esc(c.dataset.id) + '" aria-label="' + esc(idx.title + ' 상세 보기') + '">'
      + '<img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="" loading="lazy" width="52" height="52">'
      + '<span class="hp-sim-body"><span class="hp-sim-name">' + (code ? '<span class="hp-sim-code">#' + esc(code) + '</span> ' : '') + esc(idx.title) + '</span>'
      + '<span class="hp-sim-meta"><b>' + esc(priceEl ? priceEl.textContent.trim() : "") + '</b>'
      + (rev !== null ? ' · 리뷰 ' + esc(commaNum(rev)) + '개' : '') + '</span></span>'
      + '<span class="hp-sim-go" aria-hidden="true">→</span></button>';
  }
  /* 0건 스마트 구출 HTML — ① 최상단 쿠팡 바로 찾기 강조 버튼 ② 가장 비슷한 하루픽 3개 */
  function hpRescueHtml(rawKw, list, openAttr){
    const kw = String(rawKw || "").trim();
    const attr = openAttr || "data-qs-open";
    const sims = kw ? hpSimilarCards(list, kw, 3) : [];
    let h = '<div class="hp-rescue">';
    if(kw){
      h += '<a class="hp-rescue-go" href="' + esc(coupangSearchUrl(kw)) + '" target="_blank" rel="sponsored noopener noreferrer">'
        + '쿠팡에서 “<span>' + esc(kw) + '</span>” 바로 찾기 <i aria-hidden="true">→</i></a>'
        + '<p class="hp-rescue-note">쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>';
    }
    if(sims.length){
      h += '<div class="hp-rescue-sim"><p class="hp-rescue-h">가장 비슷한 하루픽 상품 ' + sims.length + '개</p>';
      sims.forEach(c => { h += hpSimItemHtml(c, attr); });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  /* ---------- v11: 0.1초 즉시 검색 드롭다운 (#q → #searchSuggest, 최대 6개) ---------- */
  const SS_MAX = 6;
  let SS_INDEX = null;
  /* ---------- v26: 고정 상품번호(#001~#1,000) 검색 도우미 — 042 / 42 / #042 / 번호 42 · 쿠팡 더 찾아보기 ---------- */
  function padCode(n){ const s = String(n); return s.length >= 3 ? s : ("000" + s).slice(-3); }
  function parseCodeQuery(raw){
    const s = String(raw == null ? "" : raw).trim();
    if(!s) return null;
    const m = /^#?\s*(?:번호\s*)?0*(\d{1,4})\s*번?$/.exec(s);
    if(!m) return null;
    const n = Number(m[1]);
    if(!(n >= 1 && n <= 1000)) return null;
    return padCode(n);
  }
  function cardByCode(code){
    if(!code) return null;
    return cards.find(c => c.dataset.code === code) || null;
  }
  function coupangSearchUrl(kw){
    return "https://link.coupang.com/re/AFFSRP?pageKey=" + encodeURIComponent(String(kw || "").trim()) + "&lptag=AF9494671";
  }
  function ssListFor(rawKw){
    const kw = String(rawKw || "").trim();
    if(!kw) return { list: [], code: null, codeHit: false };
    const code = parseCodeQuery(rawKw);
    const rows = ssIndex().map(it => {
      /* v26.6: 오타·띄어쓰기·초성 공용 엔진 (hpRank) — 히어로 드롭다운과 검색 시트가 같은 규칙 */
      const rank = hpRank(it.tNorm, it.tJamo, it.hNorm, it.hJamo, rawKw);
      const rev = parseInt((it.reviews || "0").replace(/,/g, ""), 10) || 0;
      return { it, rank, rev };
    }).filter(x => x.rank !== -1)
      .sort((a, b) => (a.rank - b.rank) || (b.rev - a.rev))
      .map(x => x.it);
    let hit = null;
    if(code){
      hit = ssIndex().find(it => it.code === code) || null;
      if(hit){
        const rest = rows.filter(it => it.id !== hit.id);
        rows.length = 0;
        rest.unshift(hit);
        rest.forEach(it => rows.push(it));
      }
    }
    return { list: rows.slice(0, SS_MAX), code: code, codeHit: !!(code && hit) };
  }
  function ssFill(container, inputEl, items, code, codeHit, rawKw){
    const frag = document.createDocumentFragment();
    items.forEach((it, idx) => {
      const row = document.createElement(it.href ? "a" : "button");
      if(it.href){ row.setAttribute("href", it.href); }
      else { row.setAttribute("type", "button"); row.dataset.open = it.id; }
      row.className = "ss-item" + (codeHit && idx === 0 ? " is-code" : "");
      row.id = container.id + "-opt-" + idx;
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", "false");
      row.tabIndex = -1;
      const img = document.createElement("img");
      img.className = "ss-thumb";
      img.src = it.img; img.alt = ""; img.width = 44; img.height = 44; img.loading = "lazy";
      const body = document.createElement("span"); body.className = "ss-body";
      const name = document.createElement("span"); name.className = "ss-name";
      if(it.code){
        const cb = document.createElement("span");
        cb.className = "ss-code" + (code && it.code === code ? " is-hit" : "");
        cb.textContent = "#" + it.code;
        name.appendChild(cb);
        name.appendChild(document.createTextNode(" "));
      }
      name.appendChild(document.createTextNode(it.title));
      const meta = document.createElement("span"); meta.className = "ss-meta";
      const price = document.createElement("span"); price.className = "ss-price"; price.textContent = it.price;
      meta.appendChild(price);
      if(it.reviews){ const rev = document.createElement("span"); rev.className = "ss-rev"; rev.textContent = "리뷰 " + it.reviews + "개"; meta.appendChild(rev); }
      /* v26.3: 장점(그린) 1줄 → 아쉬운 점(회색) 1줄 (기존 빨간 단점: 단독 라벨 제거) */
      const pro = document.createElement("span"); pro.className = "ss-pro";
      const proB = document.createElement("b"); proB.textContent = "장점"; pro.appendChild(proB);
      pro.appendChild(document.createTextNode(" " + (it.pro || "정보 없음")));
      const con = document.createElement("span"); con.className = "ss-weak";
      const conB = document.createElement("b"); conB.textContent = "아쉬운 점"; con.appendChild(conB);
      con.appendChild(document.createTextNode(" " + (it.con || "정보 없음")));
      body.appendChild(name); body.appendChild(meta); body.appendChild(pro); body.appendChild(con);
      row.appendChild(img); row.appendChild(body);
      frag.appendChild(row);
    });
    const kwTxt = String(rawKw || "").trim();
    const moreNode = (primary) => {
      if(!kwTxt) return null;
      const more = document.createElement("a");
      more.className = "ss-more" + (primary ? " is-primary" : "");
      more.id = container.id + "-more";
      more.setAttribute("role", "option");
      more.setAttribute("aria-selected", "false");
      more.tabIndex = -1;
      more.href = coupangSearchUrl(kwTxt);
      more.target = "_blank";
      more.rel = "sponsored noopener noreferrer";
      more.appendChild(document.createTextNode("쿠팡에서 “"));
      const b = document.createElement("b"); b.textContent = kwTxt; more.appendChild(b);
      more.appendChild(document.createTextNode("” 더 찾아보기 →"));
      return more;
    };
    /* v26.6: 0건이면 쿠팡 바로 찾기 버튼을 최상단에 크게 — 검색 시트 0건 구출과 같은 순서 */
    if(!items.length){
      const mFirst = moreNode(true);
      if(mFirst) frag.appendChild(mFirst);
      const empty = document.createElement("div"); empty.className = "ss-empty";
      empty.setAttribute("role", "option"); empty.setAttribute("aria-disabled", "true");
      empty.textContent = code ? ("#" + code + " 상품번호를 찾지 못했어요 · Enter로 전체 검색") : "일치하는 상품이 없어요 · 검색 시트에서 쿠팡 바로 찾기와 비슷한 상품을 확인하세요";
      frag.appendChild(empty);
    } else {
      const mLast = moreNode(false);
      if(mLast) frag.appendChild(mLast);
    }
    container.innerHTML = "";
    container.appendChild(frag);
    container.hidden = false;
    if(inputEl) inputEl.setAttribute("aria-expanded", "true");
  }

  function ssIndex(){
    if(SS_INDEX) return SS_INDEX;
    SS_INDEX = cards.filter(c => c.dataset.kind === "ad").map(c => {
      const img = c.querySelector(".p-thumb img");
      const titleEl = c.querySelector(".p-title");
      const priceEl = c.querySelector(".p-price");
      const metaEl = c.querySelector(".p-meta");
      const conRaw = (c.dataset.con || "").replace(/^단점:\s*/, "").split(" · ")[0] || "";
      const fitEl = c.querySelector(".p-fit");
      const proRaw = fitEl ? fitEl.textContent.trim() : "";
      const rm = (metaEl ? metaEl.textContent : "").match(/리뷰\s*([\d,]+)/);
      const detail = c.querySelector("a.p-detail");
      const title = titleEl ? titleEl.textContent.trim() : "";
      const hayRaw = (c.dataset.search || "") + " " + title;
      return {
        id: c.dataset.id,
        code: c.dataset.code || "",
        title: title,
        price: priceEl ? priceEl.textContent.trim() : "",
        reviews: rm ? rm[1] : "",
        pro: proRaw,
        con: conRaw,
        img: img ? img.getAttribute("src") : "",
        href: detail ? detail.getAttribute("href") : "",
        hay: hayRaw.toLowerCase(),
        tNorm: hpNorm(title), tJamo: hpJamo(title), hNorm: hpNorm(hayRaw), hJamo: hpJamo(hayRaw)
      };
    });
    return SS_INDEX;
  }
  function closeSuggest(){
    if(!searchSuggest) return;
    if(!searchSuggest.hidden) searchSuggest.hidden = true;
    if(q) q.setAttribute("aria-expanded", "false");
  }
  function updateSuggest(){
    if(!searchSuggest) return;
    const kw = q.value.trim().toLowerCase();
    if(!kw){ closeSuggest(); return; }
    const r = ssListFor(q.value);
    ssFill(searchSuggest, q, r.list, r.code, r.codeHit, q.value);
  }
  /* v26 홈 히어로 통합 검색창(#qHero) 제안 드롭다운 */
  const qHero = $("#qHero");
  const searchSuggestHero = $("#searchSuggestHero");
  function closeHeroSuggest(){
    if(!searchSuggestHero) return;
    if(!searchSuggestHero.hidden) searchSuggestHero.hidden = true;
    if(qHero) qHero.setAttribute("aria-expanded", "false");
  }
  function updateHeroSuggest(){
    if(!searchSuggestHero || !qHero) return;
    const kw = qHero.value.trim();
    if(!kw){ closeHeroSuggest(); return; }
    const r = ssListFor(qHero.value);
    ssFill(searchSuggestHero, qHero, r.list, r.code, r.codeHit, qHero.value);
  }

  /* ---------- v11/v13/v15: price-history.json 실데이터 공유 로더 (fetch 1회 · 할인 카드 + 실시간 TOP 10 + 검색 시트) ---------- */
  const DEAL_MIN_REVIEWS = 1000; /* 리뷰 1,000건 이상 상품 우선 */
  let dealDataPromise = null;
  function loadDealData(){
    if(dealDataPromise) return dealDataPromise;
    dealDataPromise = (async () => {
      const out = { ok: false, drops: [], reviewUp: [], date: "", prevDate: "" };
      try{
        const res = await fetch("data/price-history.json", { cache: "no-store" });
        if(!res.ok) return out;
        const ph = await res.json();
        const hist = ph && ph.history;
        if(!hist) return out;
        const dates = (Array.isArray(ph.dates) && ph.dates.length) ? ph.dates.slice().sort() : Object.keys(hist).sort();
        out.date = dates[dates.length - 1] || "";
        out.prevDate = dates[dates.length - 2] || "";
        out.dates = dates;
        out.history = hist;
        if(dates.length < 2) return out;
        const cur = hist[dates[dates.length - 1]] || {};
        const prev = hist[dates[dates.length - 2]] || {};
        Object.keys(cur).forEach(id => {
          const el = cardById.get(id);
          if(!el || el.dataset.kind !== "ad") return;
          const nowP = cur[id] && Number(cur[id].price);
          const wasP = prev[id] && Number(prev[id].price);
          const nowR = cur[id] && cur[id].reviews;
          const wasR = prev[id] && prev[id].reviews;
          if(isFinite(nowP) && isFinite(wasP) && nowP < wasP){
            const reviews = Number(nowR) || Number(el.dataset.reviews) || Number(wasR) || 0;
            out.drops.push({ id: id, diff: wasP - nowP, was: wasP, now: nowP, rate: (wasP - nowP) / wasP * 100, reviews: reviews });
          }
          if(wasR !== null && wasR !== undefined && nowR !== null && nowR !== undefined && Number(nowR) > Number(wasR)){
            out.reviewUp.push({ id: id, up: Number(nowR) - Number(wasR) });
          }
        });
        /* 할인율 %((이전가 − 현재가) / 이전가 × 100) 가장 큰 검증 상품 — 리뷰 1,000건 이상 우선 · 동률 시 리뷰 많은 순 · 금액 큰 순 */
        out.drops.sort((a, b) => {
          const aHi = a.reviews >= DEAL_MIN_REVIEWS ? 1 : 0;
          const bHi = b.reviews >= DEAL_MIN_REVIEWS ? 1 : 0;
          if(aHi !== bHi) return bHi - aHi;
          if(Math.abs(b.rate - a.rate) > 1e-9) return b.rate - a.rate;
          if(b.reviews !== a.reviews) return b.reviews - a.reviews;
          return b.diff - a.diff;
        });
        out.reviewUp.sort((a, b) => b.up - a.up);
        out.ok = true;
      } catch(e){ /* 데이터 없음 → 정직한 빈 안내 */ }
      return out;
    })();
    return dealDataPromise;
  }

  /* ---------- v11/v13: 오늘 확인된 할인 TOP 3(#v12DealCard · 확인 0건이면 hidden) ---------- */
  async function initV11Deal(){
    const dealBox = $("#v12DealCard");
    if(!dealBox) return;
    /* v25.1: 할인 카드가 없을 때(또는 숨겨졌을 때) 쇼케이스가 1열 풀와이드로 펼쳐지도록 .is-solo 동기화 */
    const showcaseBox = $("#v13Showcase");
    const syncShowcaseSolo = () => { if(showcaseBox) showcaseBox.classList.toggle("is-solo", !!dealBox.hidden); };
    syncShowcaseSolo();
    const DEAL_TOP = 3;            /* 할인율 % 상위 최대 3장 (1건=1장 · 2건=2장 · 3건+=3장 · 가짜 할인 0) */
    const DEAL_TOTAL = cards.filter(c => c.dataset.kind === "ad").length; /* 검증 상품 수(DEAL_TOTAL 실시간) — 1등 카드 '검증 N종 중 할인 1위' */
    const data = await loadDealData();
    /* v24: 샤드 로드 전에는 아직 DOM 에 없는 상품을 건너뛰고, 샤드가 다 올라오면 slim_catalog_inject 가 다시 호출한다 */
    const drops = (data.drops || []).filter(it => cardById.has(it.id));
    if(!drops.length) return;
    const dealCardHtml = (it, idx) => {
      const el = cardById.get(it.id);
      const detail = el.querySelector("a.p-detail");
      const href = detail ? detail.getAttribute("href") : "";
      const titleEl = el.querySelector(".p-title");
      const img = el.querySelector(".p-thumb img");
      const priceEl = el.querySelector(".p-price");
      const catEl = el.querySelector(".p-cat");
      const fitEl = el.querySelector(".p-fit");
      const proRaw = fitEl ? fitEl.textContent.trim() : "";
      const conRaw = (el.dataset.con || "").replace(/^단점:\s*/, "").split(" · 패스:")[0].trim();
      const title = titleEl ? titleEl.textContent.trim() : "";
      const priceTxt = priceEl ? priceEl.textContent.trim() : "";
      const rateText = (Math.round(it.rate * 10) / 10).toFixed(1).replace(/\.0$/, "");
      const badgeTxt = wonComma(it.diff) + " 할인 · " + rateText + "%";
      const nowTxt = /^\d[\d,]*원?$/.test(priceTxt) ? (priceTxt.indexOf("원") === -1 ? priceTxt + "원" : priceTxt) : wonComma(it.now);
      const aria = title + " " + wonComma(it.was) + "에서 " + wonComma(it.now) + " · " + badgeTxt + " 상세 보기";
      /* v13.3: 1등 카드(할인율 % 최대) = '오늘 최대 할인' + '검증 N종 중 할인 1위' · 2~3등 카드 = '오늘 확인된 할인' */
      const dealTag = idx === 0 ? "오늘 최대 할인" : "오늘 확인된 할인";
      const dealRank = idx === 0 ? '<span class="v12-deal-rank">검증 ' + commaNum(DEAL_TOTAL) + '종 중 할인 1위</span>' : "";
      return '<a class="v12-deal-card" href="' + esc(href || "#") + '" data-deal-id="' + esc(it.id) + '"' + (href ? "" : ' role="button"') + ' aria-label="' + esc(aria) + '">'
        + '<span class="v12-deal-media"><img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="' + esc(title) + '" width="720" height="450" loading="lazy"></span>'
        + '<span class="v12-deal-body">'
        + '<span class="v12-deal-eyebrow"><span class="v12-deal-tag">' + dealTag + '</span><span class="v12-deal-cat">' + esc(catEl ? catEl.textContent.trim() : "") + '</span>' + dealRank + '</span>'
        + '<strong class="v12-deal-name">' + esc(title) + '</strong>'
        + '<span class="v12-deal-prices"><s class="v12-deal-was">' + esc(wonComma(it.was)) + '</s><strong class="v12-deal-now">' + esc(nowTxt) + '</strong><span class="v12-deal-badge">' + esc(badgeTxt) + '</span></span>'
        + '<span class="v12-deal-pro"><b>장점</b> ' + esc(proRaw || "정보 없음") + '</span>'
        + '<span class="v12-deal-con"><b>아쉬운 점</b> ' + esc(conRaw || "정보 없음") + '</span>'
        + '<span class="v12-deal-more">상세 보기 →</span>'
        + '</span></a>';
    };
    const picks = drops.slice(0, DEAL_TOP);
    dealBox.innerHTML = picks.map(dealCardHtml).join("");
    dealBox.setAttribute("data-count", String(picks.length));
    /* v26.8: 상단 실측 하락 공지배너(#hpDropBar)가 있으면 같은 하락 품목을 홈 하단에 또 두지 않는다
       — 사용자: "최대할인품목은 공지배너로 … 홈화면 밑에 두지말고" · 0건/배너 없음이면 기존 하단 카드 유지 */
    if(document.querySelector("#hpDropBar .hpd-slide")){ dealBox.hidden = true; syncShowcaseSolo(); return; }
    dealBox.hidden = false;
    syncShowcaseSolo();
  }

  /* ---------- v15: 실데이터 워밍 — price-history 할인·리뷰증가를 실시간 TOP 10 + 검색 시트에 공유 ---------- */
  async function warmDealData(){
    const data = await loadDealData();
    dealDrops = new Map((data.drops || []).map(d => [d.id, d]));
    dealReviewUp = new Map((data.reviewUp || []).map(d => [d.id, d]));
    setSavedPriceHistory(data, "load");
    renderTop10();
    if(searchSheet && searchSheet.classList.contains("open")) qsRender();
    /* v26.5: 할인 큰 순·할인 확인 조건이 이미 적용/시트 열림이면 실데이터 반영 후 다시 계산 */
    if(sortSel.value === "discount" || sfDeal){ applySort(); applyFilter(); }
    if(typeof sfsRefresh === "function") sfsRefresh();
  }

  /* ---------- v15: 검색 시트 (#searchSheet) — 모바일 하단 '검색' 탭 · 상단 검색창보다 강화된 전용 검색 ---------- */
  const QS_RECENT_KEY = "hp_recent_searches";
  const QS_RECENT_MAX = 6;
  const QS_MAX = 20;
  const QS_KEYWORDS = ["원룸", "청소기", "난방비", "브리타", "설날", "가습기", "전자레인지", "캠핑"];
  let qsFilter = "all";
  let qsBound = false;
  const qsHayCache = new Map();
  const qsTossCache = new Map();

  function qsAdCards(){ return cards.filter(c => c.dataset.kind === "ad" && c.dataset.id); }
  function qsCardHay(c){
    if(qsHayCache.has(c)) return qsHayCache.get(c);
    const t = c.querySelector(".p-title"), cat = c.querySelector(".p-cat"), fit = c.querySelector(".p-fit");
    const hay = ((c.dataset.search || "") + " " + (t ? t.textContent : "") + " " + (cat ? cat.textContent : "") + " " + (c.dataset.con || "") + " " + (fit ? fit.textContent : "")).toLowerCase();
    qsHayCache.set(c, hay);
    return hay;
  }
  function qsCardIndex(c){ return hpCardIndex(c); }
  function qsHasToss(c){
    if(qsTossCache.has(c)) return qsTossCache.get(c);
    const has = !!c.querySelector("a.store-btn.toss");
    qsTossCache.set(c, has);
    return has;
  }
  function qsMatches(c, kw, filter){
    if(filter === "toss" && !qsHasToss(c)) return false;
    if(filter === "deal" && !dealDrops.has(c.dataset.id)) return false;
    if(filter === "reviews"){ const r = numAttr(c.dataset.reviews); if(r === null || r < 10000) return false; }
    if(!kw) return true;
    const codeQ = parseCodeQuery(kw);
    if(codeQ) return (c.dataset.code || "") === codeQ;
    /* v26.6: 공용 검색 엔진 — 오타·띄어쓰기·초성(hpMatched) */
    const idx = qsCardIndex(c);
    return hpMatched(idx.hNorm, idx.hJamo, kw);
  }
  function qsFiltered(){
    const kw = qsInput ? qsInput.value.trim().toLowerCase() : "";
    return qsAdCards().filter(c => qsMatches(c, kw, qsFilter))
      .sort((a, b) => ((numAttr(b.dataset.reviews) || -1) - (numAttr(a.dataset.reviews) || -1)) || (a.dataset.id < b.dataset.id ? -1 : a.dataset.id > b.dataset.id ? 1 : 0));
  }
  function qsKeywordList(){
    return QS_KEYWORDS.filter(kw => qsAdCards().some(c => qsMatches(c, kw.toLowerCase(), "all")));
  }
  function qsKeywordChipsHtml(){
    return qsKeywordList().map(kw => '<button class="qs-kw" type="button" data-qs-kw="' + esc(kw) + '">' + esc(kw) + '</button>').join("");
  }
  function renderQsKeywords(){
    const box = $("#qsKeywords");
    if(!box) return;
    box.innerHTML = qsKeywordChipsHtml();
  }
  function qsGetRecent(){
    try{
      const arr = JSON.parse(store.get(QS_RECENT_KEY) || "[]");
      return Array.isArray(arr) ? arr.filter(x => typeof x === "string" && x.trim()).slice(0, QS_RECENT_MAX) : [];
    } catch(e){ return []; }
  }
  function qsSaveRecent(kw){
    kw = String(kw || "").trim();
    if(!kw) return;
    const list = qsGetRecent().filter(x => x !== kw);
    list.unshift(kw);
    store.set(QS_RECENT_KEY, JSON.stringify(list.slice(0, QS_RECENT_MAX)));
    renderQsRecent();
  }
  function qsDeleteRecent(i){
    const list = qsGetRecent();
    if(i < 0 || i >= list.length) return;
    list.splice(i, 1);
    if(list.length) store.set(QS_RECENT_KEY, JSON.stringify(list)); else store.del(QS_RECENT_KEY);
    renderQsRecent();
  }
  function qsClearRecent(){
    store.del(QS_RECENT_KEY);
    renderQsRecent();
  }
  function renderQsRecent(){
    const sec = $("#qsRecentSec"), box = $("#qsRecent");
    if(!sec || !box) return;
    const list = qsGetRecent();
    sec.hidden = !list.length;
    box.innerHTML = list.map((kw, i) =>
      '<span class="qs-recent-chip"><button class="qs-recent-kw" type="button" data-qs-kw="' + esc(kw) + '">' + esc(kw) + '</button>'
      + '<button class="qs-recent-del" type="button" data-qs-recent-del="' + i + '" aria-label="' + esc(kw) + ' 최근 검색어 삭제">×</button></span>'
    ).join("");
  }
  function qsCon(c){
    return (c.dataset.con || "").replace(/^단점:\s*/, "").split(" · 패스:")[0].trim();
  }
  /* v26.2.1: 검색 결과 '장점' 1줄 — 카드가 이미 가진 fit 문장만 사용(허위 생성 0) */
  function qsPro(c){
    const fit = c.querySelector(".p-fit");
    return fit ? fit.textContent.replace(/\s+/g, " ").trim() : "";
  }
  function qsItemHtml(c){
    const id = c.dataset.id;
    const img = c.querySelector(".p-thumb img");
    const titleEl = c.querySelector(".p-title");
    const priceEl = c.querySelector(".p-price");
    const title = titleEl ? titleEl.textContent.trim() : "";
    const priceTxt = priceEl ? priceEl.textContent.trim() : "";
    const rev = numAttr(c.dataset.reviews);
    const con = qsCon(c);
    const pros = qsPro(c);
    const drop = dealDrops.get(id);
    let badges = "";
    if(drop){
      const rateTxt = (Math.round(Number(drop.rate) * 10) / 10).toFixed(1).replace(/\.0$/, "");
      badges += '<span class="qs-badge is-deal">할인 ' + esc(rateTxt) + '%</span>';
    }
    badges += qsHasToss(c)
      ? '<span class="qs-badge is-toss">쿠팡+토스</span>'
      : '<span class="qs-badge">쿠팡</span>';
    const aria = title + " · " + priceTxt + (rev !== null ? " · 리뷰 " + commaNum(rev) + "개" : "") + " · 상세 보기";
    const code = c.dataset.code || "";
    return '<button class="qs-item" type="button" data-qs-open="' + esc(id) + '" aria-label="' + esc(aria) + '">'
      + '<span class="qs-thumb"><img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="" loading="lazy"></span>'
      + '<span class="qs-item-body">'
      + '<span class="qs-item-name">' + (code ? '<span class="qs-code">#' + esc(code) + '</span> ' : '') + esc(title) + '</span>'
      + '<span class="qs-item-meta"><strong class="qs-price">' + esc(priceTxt) + '</strong>'
      + (rev !== null ? '<span class="qs-rev">리뷰 ' + esc(commaNum(rev)) + '개</span>' : '')
      + badges + '</span>'
      + (pros ? '<span class="qs-item-pro"><b>장점</b> ' + esc(pros) + '</span>' : '')
      + '<span class="qs-item-con"><b>아쉬운 점</b> ' + esc(con || "정보 없음") + '</span>'
      + '</span></button>';
  }
  function qsRender(){
    const box = $("#qsResults"), count = $("#qsCount"), empty = $("#qsEmpty");
    if(!box) return;
    const all = qsFiltered();
    const total = all.length;
    const shown = all.slice(0, QS_MAX);
    if(count) count.textContent = commaNum(total) + "건" + (total > QS_MAX ? " · 상위 " + QS_MAX + "건" : "");
    box.innerHTML = shown.map(qsItemHtml).join("");
    box.hidden = total === 0;
    /* v26: 검색 결과 하단 단일 '쿠팡에서 "{검색어}" 더 찾아보기' 블록 — 1순위 하루픽 893종, 2순위 쿠팡 공식 파트너스 검색(0건에도 같은 자리) */
    const kwNow = qsInput ? qsInput.value.trim() : "";
    const coupaLink = $("#qsCoupaLink"), coupaKw = $("#qsCoupaKw"), coupaTitle = $("#qsCoupaTitle");
    if(coupaLink) coupaLink.setAttribute("href", coupangSearchUrl(kwNow || "인기상품"));
    if(coupaKw) coupaKw.textContent = kwNow || "인기상품";
    if(coupaTitle) coupaTitle.textContent = kwNow ? ('쿠팡에서 “' + kwNow + '” 더 찾아보기') : "쿠팡에서 더 찾아보기";
    if(empty){
      empty.hidden = total !== 0;
      if(total === 0){
        const kw = qsInput ? qsInput.value.trim() : "";
        const head = kw ? "‘" + esc(kw) + "’에 맞는 상품이 없어요. 쿠팡에서 바로 찾거나, 가장 비슷한 하루픽 상품을 확인해 보세요." : "조건에 맞는 상품이 없어요. 필터를 바꾸거나 추천 키워드를 눌러보세요.";
        /* v26.6: 0건 스마트 구출 — 최상단 쿠팡 바로 찾기 강조 버튼 + 가장 비슷한 하루픽 상품 3개 */
        empty.innerHTML = '<p class="qs-empty-head">' + head + '</p>' + hpRescueHtml(kw, qsAdCards(), "data-qs-open") + '<span class="qs-chips">' + qsKeywordChipsHtml() + '</span>';
      }
    }
    $$("#qsFilters [data-qs-filter]").forEach(b => { const on = b.dataset.qsFilter === qsFilter; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    const clr = $("#qsClear"); if(clr) clr.hidden = !(qsInput && qsInput.value);
  }
  function openSearchSheet(prefill){
    if(!searchSheet) return;
    qsFilter = "all";   // v20: 시트를 열 때마다 이전 필터 잔존 초기화
    renderQsRecent();
    renderQsKeywords();
    if(typeof prefill === "string" && qsInput) qsInput.value = prefill;
    qsRender();
    if(!searchSheet.classList.contains("open")) openModal(searchSheet);
    updateBottomNav();
    setTimeout(() => { try { if(qsInput) qsInput.focus(); } catch(e){} }, 70);
  }
  function initSearchSheet(){
    if(qsBound || !searchSheet) return;
    qsBound = true;
    renderQsKeywords();
    renderQsRecent();
    qsRender();
    if(qsInput){
      qsInput.addEventListener("input", qsRender);
      qsInput.addEventListener("keydown", e => {
        if(e.key === "Enter"){ e.preventDefault(); const kw = (qsInput.value || "").trim(); if(kw) hpTrk("search", { search_term: kw, location: "search_sheet" }); qsSaveRecent(qsInput.value); qsRender(); }
      });
    }
    searchSheet.addEventListener("click", e => {
      const f = e.target.closest("[data-qs-filter]");
      if(f){ qsFilter = f.dataset.qsFilter || "all"; qsRender(); return; }
      const kw = e.target.closest("[data-qs-kw]");
      if(kw){
        const word = kw.dataset.qsKw || "";
        if(qsInput) qsInput.value = word;
        qsSaveRecent(word);
        qsRender();
        if(qsInput){ try { qsInput.focus({ preventScroll: true }); } catch(err){} }
        return;
      }
      const del = e.target.closest("[data-qs-recent-del]");
      if(del){ qsDeleteRecent(Number(del.dataset.qsRecentDel)); return; }
      if(e.target.closest("#qsRecentClear")){ qsClearRecent(); return; }
      if(e.target.closest("#qsClear")){ if(qsInput) qsInput.value = ""; qsRender(); if(qsInput){ try { qsInput.focus(); } catch(err){} } return; }
      if(e.target.closest("#qsCancel")){ closeModal(searchSheet); return; }
      const open = e.target.closest("[data-qs-open]");
      if(open){
        const oid = open.dataset.qsOpen;
        if(qsInput && qsInput.value.trim()) qsSaveRecent(qsInput.value);
        closeModal(searchSheet);
        if(oid) openDetail(oid);
        return;
      }
    });
  }

  /* ---------- Wiring ---------- */
  chips.forEach(ch => ch.addEventListener("click", () => setChip(ch.dataset.chip)));
  sitChips.forEach(ch => ch.addEventListener("click", () => toggleSit(ch.dataset.sit)));
  passChips.forEach(ch => ch.addEventListener("click", () => togglePass(ch.dataset.pass)));
  if(fastReset) fastReset.addEventListener("click", resetAll);
  navBtns.forEach(b => b.addEventListener("click", () => {
    if(b === menuBtn){ openMenu(); return; }
    if(navBest && b === navBest){ goBest(); return; }
    if(b.dataset.group){ setGroup(b.dataset.group); return; }
    if(b.dataset.tab){ setTab(b.dataset.tab); }
  }));
  $$("[data-more]").forEach(b => b.addEventListener("click", () => setTab(b.dataset.more)));
  savedNavBtn.addEventListener("click", () => setTab("saved"));
  brandHome.addEventListener("click", e => { e.preventDefault(); setTab("home"); window.scrollTo({ top: 0, behavior: "smooth" }); });
  q.addEventListener("input", () => { syncQClear(); updateSuggest(); if(qHero && document.activeElement !== qHero && qHero.value !== q.value) qHero.value = q.value; });
  q.addEventListener("keydown", e => {
    if(e.key === "Enter"){ e.preventDefault(); closeSuggest(); const kw = (q.value || "").trim(); if(kw) hpTrk("search", { search_term: kw, location: "home_search" }); applyFilter(); return; }
    if(e.key === "ArrowDown" && searchSuggest && !searchSuggest.hidden){
      const first = searchSuggest.querySelector(".ss-item, .ss-more");
      if(first){ e.preventDefault(); first.focus(); }
    }
  });
  /* v26.9 접근성: 검색 제안 listbox 키보드 탐색 — 헤더(#q) · 히어로(#qHero) 공용 (더 찾아보기 링크까지 순환) */
  function ssRows(container){ return $$(".ss-item, .ss-more", container); }
  function bindSuggestKeys(container, input, closeFn){
    if(!container) return;
    container.addEventListener("keydown", e => {
      if(e.key === "Escape"){ e.preventDefault(); closeFn(); if(input) input.focus(); return; }
      if(e.key === "ArrowDown" || e.key === "ArrowUp"){
        const items = ssRows(container);
        if(!items.length) return;
        e.preventDefault();
        const i = items.indexOf(document.activeElement);
        const next = e.key === "ArrowDown" ? i + 1 : i - 1;
        if(next < 0 || next >= items.length){ if(input) input.focus(); }
        else items[next].focus();
      }
    });
    container.addEventListener("focusin", e => {
      const row = e.target && e.target.closest ? e.target.closest(".ss-item, .ss-more") : null;
      if(!row) return;
      ssRows(container).forEach(r => r.setAttribute("aria-selected", r === row ? "true" : "false"));
    });
    container.addEventListener("focusout", () => {
      ssRows(container).forEach(r => r.setAttribute("aria-selected", "false"));
    });
  }
  bindSuggestKeys(searchSuggest, q, closeSuggest);
  bindSuggestKeys(searchSuggestHero, qHero, closeHeroSuggest);
  /* ---------- v26: 홈 히어로 통합 검색창(#qHero) — 헤더 #q 와 같은 검색 파이프라인 + 상품번호 즉시 검색 ---------- */
  function submitHeroSearch(){
    if(!qHero) return;
    closeHeroSuggest();
    q.value = (qHero.value || "").trim();
    syncQClear();
    const kw = q.value;
    if(kw) hpTrk("search", { search_term: kw, location: "home_hero_search" });
    applyFilter();
    const cd = parseCodeQuery(kw);
    if(cd){ const hit = cardByCode(cd); if(hit){ try{ hit.scrollIntoView({ behavior: "smooth", block: "center" }); }catch(e){} } }
    else scrollToResults();
  }
  if(qHero){
    qHero.addEventListener("input", () => {
      /* v26.6: 타이핑 중에는 #q(헤더 검색어)를 건드리지 않는다 — 샤드 로드 후 applyFilter 가 홈 모드를 꺼서
         히어로·드롭다운이 사라지는 부작용 방지. #q 반영은 submitHeroSearch() 에서. */
      updateHeroSuggest();
    });
    qHero.addEventListener("keydown", e => {
      if(e.key === "Enter"){ e.preventDefault(); submitHeroSearch(); return; }
      if(e.key === "Escape"){ e.preventDefault(); closeHeroSuggest(); return; }
      if(e.key === "ArrowDown" && searchSuggestHero && !searchSuggestHero.hidden){
        const first = searchSuggestHero.querySelector(".ss-item, .ss-more");
        if(first){ e.preventDefault(); first.focus(); }
      }
    });
    const heroForm = $("#hp26Search");
    if(heroForm) heroForm.addEventListener("submit", e => { e.preventDefault(); submitHeroSearch(); });
  }
  if(qClear) qClear.addEventListener("click", () => { q.value = ""; if(qHero) qHero.value = ""; syncQClear(); closeSuggest(); closeHeroSuggest(); applyFilter(); q.focus(); });
  sortSel.addEventListener("change", () => {
    const wasHome = isHomeMode();
    bestMode = false;
    if(wasHome){ activeTab = "all"; setNav(); }
    applySort();
    applyFilter();
    if(wasHome) scrollToResults();
  });
  if(resetFilter) resetFilter.addEventListener("click", resetAll);
  $("#dmSave").addEventListener("click", () => { if(currentDetailId) toggleSave(currentDetailId); });
  cbCompare.addEventListener("click", () => {
    const saved = cards.filter(c => isSaved(c.dataset.id));
    if(saved.length < 2) return;
    openCompareModal();
  });
  cbClear.addEventListener("click", () => {
    savedIdsFromStore().forEach(id => { store.del("save:" + id); clearSavedSnapshot(id); });
    updateSavedUI();
    if(activeTab === "saved") applyFilter();
  });
  compareTable.addEventListener("click", e => {
    const b = e.target.closest("[data-unsave]");
    if(b){ toggleSave(b.dataset.unsave); return; }
    const op = e.target.closest("[data-cmp-open]");
    if(op){ const id = op.dataset.cmpOpen; closeModal(compareModal); openDetail(id); return; }
  });
  if(cmpCopy) cmpCopy.addEventListener("click", copyCompareLink);
  if(guideStartBtn) guideStartBtn.addEventListener("click", openOnboard);
  const heroCloseBtn = $("#heroClose");
  if(heroCloseBtn) heroCloseBtn.addEventListener("click", closeHero);
  if(onboardPrev) onboardPrev.addEventListener("click", () => renderOnboard(onboardIdx - 1));
  if(onboardNext) onboardNext.addEventListener("click", () => {
    if(onboardIdx >= ONBOARD_TOTAL - 1){ finishOnboard(); openFinderTry(); } else renderOnboard(onboardIdx + 1);
  });
  const onboardSkip = $("#onboardSkip");
  if(onboardSkip) onboardSkip.addEventListener("click", finishOnboard);
  toTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));
  /* v25.2: 맨 위로 버튼은 히어로(맞대결 카드·A/B 버튼)를 완전히 지나갔을 때만 노출 → 버튼 오터치 0 */
  const syncToTop = () => {
    const heroGone = !hero || hero.classList.contains("hidden") || hero.getBoundingClientRect().bottom <= 0;
    toTop.classList.toggle("show", window.scrollY > 700 && heroGone);
  };
  window.addEventListener("scroll", syncToTop, { passive: true });
  syncToTop();

  document.addEventListener("click", e => {
    if(searchSuggest && !searchSuggest.hidden && !e.target.closest(".search-row")) closeSuggest();
    if(searchSuggestHero && !searchSuggestHero.hidden && !e.target.closest(".hp26-search")) closeHeroSuggest();
    const catBtn = e.target.closest("[data-goto-cat]");
    if(catBtn){
      const m = catBtn.closest(".modal");
      if(m) closeModal(m);
      gotoCategory(catBtn.dataset.gotoCat);
      return;
    }
    const sitChip = e.target.closest("[data-sit-chip]");
    if(sitChip){
      e.preventDefault();
      const scm = sitChip.closest(".modal");
      if(scm) closeModal(scm);
      gotoSitChip(sitChip.dataset.sitChip);
      return;
    }
    const goto = e.target.closest("[data-goto-sort],[data-goto-best]");
    if(goto){
      const gm = goto.closest(".modal");
      if(gm) closeModal(gm);
      if(goto.dataset.gotoSort){ goSort(goto.dataset.gotoSort); }
      else if(goto.hasAttribute("data-goto-best")){ goBest(); }
      return;
    }
    const oba = e.target.closest("[data-ob-action]");
    if(oba){
      const act = oba.dataset.obAction;
      if(act === "finder"){ closeModal(onboardModal); openFinderTry(); }
      else if(act === "search"){ closeModal(onboardModal); focusHeroSearch(); }
      else if(act === "hero"){ closeModal(onboardModal); openHero(); }
      else if(act === "studio"){ closeModal(onboardModal); openThemeStudio(); }
      return;
    }
    const mp = e.target.closest("[data-menu-pass]");
    if(mp){ e.preventDefault(); const mm = mp.closest(".modal"); if(mm) closeModal(mm); showPassFilter(); return; }
    const sfrm = e.target.closest("[data-sf-remove]");   /* v26.5: 상단 활성 조건 칩 × 제거 */
    if(sfrm){ e.preventDefault(); removeSfCondition(sfrm.getAttribute("data-sf-remove"), sfrm.getAttribute("data-sf-val")); return; }
    const mh = e.target.closest("[data-menu-hero]");
    if(mh){ e.preventDefault(); const mm = mh.closest(".modal"); if(mm) closeModal(mm); openHero(); return; }
    const mcat = e.target.closest("[data-menu-cat]");
    if(mcat){ e.preventDefault(); const mm = mcat.closest(".modal"); if(mm) closeModal(mm); openCategoryDrawer(); return; }
    const mc = e.target.closest("[data-menu-calc]");
    if(mc){ e.preventDefault(); const mm = mc.closest(".modal"); if(mm) closeModal(mm); openCalcModal(); return; }
    const msearch = e.target.closest("[data-menu-search]");
    if(msearch){ e.preventDefault(); const mm = msearch.closest(".modal"); if(mm) closeModal(mm); openSearchSheet(); return; }
    const muc = e.target.closest("[data-menu-unitcalc]");
    if(muc){ e.preventDefault(); const mm = muc.closest(".modal"); if(mm) closeModal(mm); openUnitCalc(); return; }
    const mics = e.target.closest("[data-menu-ics]");
    if(mics){ e.preventDefault(); const mm = mics.closest(".modal"); if(mm) closeModal(mm); openIcsModal(); return; }
    const tch = e.target.closest(".p-trend");
    if(tch){ const tcard = tch.closest(".p-card"); if(tcard && tcard.dataset.id){ e.preventDefault(); e.stopPropagation(); openPriceChart(tcard.dataset.id); return; } }
    const dmu = e.target.closest("#dmUnitBtn");
    if(dmu){ e.preventDefault(); if(currentDetailId) openUnitCalc(currentDetailId); return; }
    const dmi = e.target.closest("#dmIcsBtn");
    if(dmi){ e.preventDefault(); if(currentDetailId) openIcsModal(currentDetailId); return; }
    const dmc = e.target.closest("#dmChartBtn");
    if(dmc){ e.preventDefault(); if(currentDetailId) openPriceChart(currentDetailId); return; }
    const mcmp = e.target.closest("[data-menu-compare]");
    if(mcmp){ e.preventDefault(); const mm = mcmp.closest(".modal"); if(mm) closeModal(mm); openCompareModal(); return; }
    const mo = e.target.closest("[data-menu-onboard]");
    if(mo){ e.preventDefault(); const mm = mo.closest(".modal"); if(mm) closeModal(mm); openOnboard(); return; }
    const mv = e.target.closest("[data-menu-viewmode]");
    if(mv){ e.preventDefault(); const mm = mv.closest(".modal"); if(mm) closeModal(mm); toggleViewMode(); return; }
    const closer = e.target.closest("[data-close]");
    if(closer){ const m = closer.closest(".modal"); if(m) closeModal(m); return; }
    const heroSaveAll = e.target.closest("[data-hero-save]");
    if(heroSaveAll){
      e.preventDefault();
      const ids = heroSaveAll.dataset.heroSave.split(",").map(s => s.trim()).filter(id => cardById.has(id));
      const add = ids.filter(id => !isSaved(id));
      if(add.length){
        add.forEach(id => { store.set("save:" + id, "1"); setSavedSnapshot(id); });
        updateSavedUI();
        showToast("둘 다 찜했어요 — 비교표에서 나란히 볼 수 있어요");
      } else {
        showToast("이미 둘 다 찜했어요");
      }
      return;
    }
    const heroCmp = e.target.closest("[data-hero-cmp]");
    if(heroCmp){
      e.preventDefault();
      const ids = heroCmp.dataset.heroCmp.split(",").map(s => s.trim()).filter(id => cardById.has(id)).slice(0, 4);
      if(ids.length) openCompareModal(ids, { source: "hero" });
      return;
    }
    const pf = e.target.closest("[data-pass-filter]");
    if(pf){ e.preventDefault(); scrollToPassFilter(); return; }
    const oc = e.target.closest("[data-open-calc]");
    if(oc){ e.preventDefault(); openCalcModal(); return; }
    const ouc = e.target.closest("[data-open-unitcalc]");
    if(ouc){ e.preventDefault(); openUnitCalc(); return; }
    if(e.target.closest(".sv-pick")) return;   /* v26.6: 찜 비교 체크박스 — 카드 상세 열림 방지 */
    const heart = e.target.closest("[data-save]");
    if(heart){ e.preventDefault(); e.stopPropagation(); toggleSave(heart.dataset.save); return; }
    const opener = e.target.closest("[data-open]");
    if(opener){ e.preventDefault(); e.stopPropagation(); closeSuggest(); closeHeroSuggest(); const oc = opener.closest(".p-card"); openDetail(opener.dataset.open, oc ? oc.querySelector(".p-thumb img") : null); return; }
    const dealEl = e.target.closest("[data-deal-id]");
    if(dealEl){
      const did = dealEl.getAttribute("data-deal-id");
      if(did && dealEl.getAttribute("href") === "#"){ e.preventDefault(); openDetail(did); }
      return;
    }
    const buy = e.target.closest("a[href*='link.coupang.com']");
    if(buy){
      const inDetail = buy.closest("#detailModal");
      const pc = buy.closest(".p-card");
      const rid = inDetail ? currentDetailId : (pc ? pc.dataset.id : (buy.dataset.id || null));
      if(rid) recordRecent(rid);
      return;
    }
    if(e.target.closest("a")) return;
    const card = e.target.closest(".p-card");
    if(card && card.dataset.id) openDetail(card.dataset.id, card.querySelector(".p-thumb img"));
  });
  document.addEventListener("keydown", e => {
    if(e.key === "Escape"){
      if(searchSuggest && !searchSuggest.hidden){ closeSuggest(); return; }
      if(searchSuggestHero && !searchSuggestHero.hidden){ closeHeroSuggest(); return; }
      const open = $$(".modal.open");
      if(open.length) closeModal(open[open.length - 1]);
      return;
    }
    if(e.key === "Tab"){
      const open = $$(".modal.open");
      if(!open.length) return;
      const m = open[open.length - 1];
      const f = modalFocusables(m);
      if(!f.length){ e.preventDefault(); return; }
      const first = f[0], last = f[f.length - 1], a = document.activeElement;
      if(!m.contains(a)){ e.preventDefault(); (e.shiftKey ? last : first).focus(); }
      else if(e.shiftKey && a === first){ e.preventDefault(); last.focus(); }
      else if(!e.shiftKey && a === last){ e.preventDefault(); first.focus(); }
    }
  });

  /* ============ v7: deep link / share / recent / finder / calculator / app bar ============ */
  const SITE_BASE = (location.protocol === "file:") ? "https://harupick.github.io/" : (location.origin + location.pathname);
  const RECENT_KEY = "hp_recent";
  let toastTimer = null;

  function slugify(s){
    return String(s || "").toLowerCase().replace(/[^a-z0-9가-힣]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 32);
  }
  cards.forEach(c => {
    if(!c.dataset.id){
      const tt = c.querySelector(".p-title");
      c.dataset.id = slugify(tt ? tt.textContent : "") || ("item-" + Math.random().toString(36).slice(2, 8));
    }
    if(!c.id) c.id = "p-" + c.dataset.id;
  });

  function showToast(msg){
    const t = $("#toast"); if(!t) return;
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove("show"), 2300);
  }
  window.hpToast = showToast;
  function productIdFromHash(){
    let h = (location.hash || "").slice(1);
    try { h = decodeURIComponent(h); } catch(e){}
    if(!h) return null;
    if(cardById.has(h)) return h;
    if(h.indexOf("p-") === 0 && cardById.has(h.slice(2))) return h.slice(2);
    return null;
  }
  function setProductHash(id){
    const target = "#" + encodeURIComponent(id);
    if(location.hash === target) return;
    try { history.replaceState(null, "", location.pathname + location.search + target); }
    catch(e){ try { location.hash = id; } catch(e2){} }
  }
  function clearProductHash(id){
    if(!location.hash) return;
    const cur = productIdFromHash();
    if(id ? cur === id : !!cur){
      try { history.replaceState(null, "", location.pathname + location.search); } catch(e){}
    }
  }
  let deepTimer = null;
  function focusCardFromHash(id){
    const card = cardById.get(id);
    if(!card) return false;
    // Auto-expand: leave home curation / search / filters so the target card is visible on its shelf
    bestMode = false; activeGroup = null; activeChip = "all";
    q.value = ""; sortSel.value = "recommended";
    activeTab = card.dataset.cat || "all";
    setChipUI(); applySort(); setNav(); applyFilter();
    $$(".p-card.deep-target").forEach(c => c.classList.remove("deep-target"));
    requestAnimationFrame(() => {
      const h = headEl ? headEl.offsetHeight : 0;
      const y = card.getBoundingClientRect().top + window.scrollY - h - 14;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
      card.classList.add("deep-target");
      clearTimeout(deepTimer);
      deepTimer = setTimeout(() => card.classList.remove("deep-target"), 3200);
    });
    return true;
  }
  /* v26.2: /#search → 홈 히어로 통합 검색창으로 부드럽게 스크롤 + 자동 포커스 (리틀리 최상단 버튼 대응 · 모바일 바로 입력) */
  function focusHeroSearch(){
    if(!qHero) return false;
    const wasHome = isHomeMode();
    if(!wasHome) setTab("home");
    const focusNow = () => { try { qHero.focus({ preventScroll: true }); } catch(e){ try { qHero.focus(); } catch(e2){} } };
    const scrollNow = () => { try { qHero.scrollIntoView({ behavior: "smooth", block: "center" }); } catch(e){ try { qHero.scrollIntoView(); } catch(e2){} } };
    if(wasHome){ scrollNow(); focusNow(); }
    else setTimeout(() => { scrollNow(); focusNow(); }, 240);
    return true;
  }
  function catFromHash(){
    let h = (location.hash || "").slice(1);
    try { h = decodeURIComponent(h); } catch(e){}
    if(!h) return null;
    const m = h.match(/^cat[-=/](.+)$/);
    return m ? resolveCat(m[1]) : null;
  }
  function onHashChange(){
    if(location.hash === "#calc"){ openCalcModal(); return; }   /* v25.5: /#calc → 전기세 계산기 */
    if(location.hash === "#search"){ focusHeroSearch(); return; }   /* v26.2: /#search → 검색창 포커스 */
    if(location.hash === "#heroSection" || location.hash === "#matchQuizBox"){ quizLanding(true); return; }   /* v26.7: 공유 도전장 착지 */
    if(location.hash === "#finder"){ try{ openFinderTry(); }catch(e){} return; }
    const ck = catFromHash();   /* v26.5: #cat-<key> / #cat=<key> 카테고리 해시 + 구 키 alias */
    if(ck){ if(CAT_NAME[ck]) gotoCategory(ck); return; }
    const id = productIdFromHash();
    if(id){
      if(currentDetailId && detailModal.classList.contains("open")) closeModal(detailModal);
      focusCardFromHash(id);
    }
    else if(currentDetailId && detailModal.classList.contains("open")) closeModal(detailModal);
  }
  function openFromHash(){
    if(location.hash === "#calc"){ openCalcModal(); return true; }   /* v25.5: /#calc → 전기세 계산기 */
    if(location.hash === "#search") return focusHeroSearch();   /* v26.2: /#search → 검색창 포커스 */
    if(location.hash === "#heroSection" || location.hash === "#matchQuizBox") return quizLanding(false);   /* v26.7: 공유 도전장 착지 */
    if(location.hash === "#finder"){ try{ openFinderTry(); }catch(e){} return; }
    const ck = catFromHash();   /* v26.5: #cat-<key> / #cat=<key> 카테고리 해시 + 구 키 alias */
    if(ck){ if(CAT_NAME[ck]){ gotoCategory(ck); return true; } }
    const id = productIdFromHash();
    if(id) return focusCardFromHash(id);
    return false;
  }
  function copyProductLink(id){
    const url = SITE_BASE + "#" + encodeURIComponent(id);
    const done = ok => showToast(ok ? "링크 복사됐어요! " + url : url);
    if(navigator.clipboard && window.isSecureContext && navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(() => done(true), () => done(fallbackCopy(url)));
      return;
    }
    done(fallbackCopy(url));
  }
  function fallbackCopy(text){
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", "");
    ta.style.position = "fixed"; ta.style.top = "-1000px"; ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch(e){}
    document.body.removeChild(ta);
    return ok;
  }
  function copyCompareLink(){
    const ids = currentCompareIds.slice(0, 4);
    if(!ids.length) return;
    const url = SITE_BASE + "?cmp=" + ids.map(encodeURIComponent).join(",");
    const done = ok => showToast(ok ? "비교표 링크를 복사했어요!" : url);
    if(navigator.clipboard && window.isSecureContext && navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(() => done(true), () => done(fallbackCopy(url)));
      return;
    }
    done(fallbackCopy(url));
  }
  function readCmpParam(){
    try {
      const raw = new URLSearchParams(location.search).get("cmp");
      if(!raw) return [];
      const seen = {}, out = [];
      raw.split(",").forEach(part => {
        let id = part.trim();
        try { id = decodeURIComponent(id); } catch(e){}
        if(id && cardById.has(id) && !seen[id]){ seen[id] = true; out.push(id); }
      });
      return out.slice(0, 4);
    } catch(e){ return []; }
  }
  function clearCmpParam(){
    sharedCompareIds = null;
    compareHeroMode = false;
    try {
      const u = new URL(location.href);
      if(u.searchParams.has("cmp")){
        u.searchParams.delete("cmp");
        history.replaceState(null, "", u.pathname + u.search + u.hash);
      }
    } catch(e){}
  }

  /* v25: 최근 본 상품 & 복귀 트레이는 아래 v25 블록에서 구현 (localStorage.hp_recent 최대 10개) */

  /* ---------- v23: 전기세 계산기 — 하루픽 893종 소비전력(W) 자동 추출 + 품목별 평균 31종 · 2026 한전 주택용(저압) 공식 ---------- */
  const CALC_DAYS = 30;
  const CALC_TIERS = [
    { key: "solo", label: "1인 가구 (~200kWh)", base: 150 },
    { key: "two",  label: "2~3인 (~350kWh)",   base: 300 },
    { key: "big",  label: "대가족 (400kWh+)",  base: 450 }
  ];
  /* 2026 한국전력 주택용 전력(저압) 요금표 — 기본 910/1,600/7,300 · 전력량 120.0/214.6/307.3 · 하계 7~8월 300/450 · 슈퍼유저 736.2(하계·동계 >1,000kWh) */
  const KEPCO = {
    basic: [910, 1600, 7300], unit: [120.0, 214.6, 307.3],
    superRate: 736.2, superOver: 1000, climate: 9.0, fuel: 5.0, vat: 0.10, fund: 0.027,
    seasons: [
      { key: "other",  label: "기타 계절",   b1: 200, b2: 400, super: false },
      { key: "summer", label: "하계 7~8월",  b1: 300, b2: 450, super: true },
      { key: "winter", label: "동계 12~2월", b1: 200, b2: 400, super: true }
    ]
  };
  function kepcoSeason(key){ return KEPCO.seasons.find(s => s.key === key) || KEPCO.seasons[0]; }
  function kepcoSeasonNow(){
    const k = kstNow();
    return (k.mo === 7 || k.mo === 8) ? "summer" : ((k.mo === 12 || k.mo <= 2) ? "winter" : "other");
  }
  function kepcoBill(kwh, seasonKey){
    const s = kepcoSeason(seasonKey);
    const k = Math.max(0, Number(kwh) || 0);
    let left = k, energy = 0;
    const t1 = Math.min(left, s.b1); energy += t1 * KEPCO.unit[0]; left -= t1;
    const t2 = Math.min(Math.max(left, 0), s.b2 - s.b1); energy += t2 * KEPCO.unit[1]; left -= t2;
    if(left > 0){
      const over = s.super ? Math.min(left, Math.max(0, KEPCO.superOver - s.b2)) : left;
      energy += over * KEPCO.unit[2];
      if(s.super && left > over) energy += (left - over) * KEPCO.superRate;
    }
    const basic = k <= s.b1 ? KEPCO.basic[0] : (k <= s.b2 ? KEPCO.basic[1] : KEPCO.basic[2]);
    const subtotal = basic + energy + k * KEPCO.climate + k * KEPCO.fuel;
    const vat = Math.round((subtotal * KEPCO.vat) / 10) * 10;
    const fund = Math.floor((subtotal * KEPCO.fund) / 10) * 10;
    return Math.floor((subtotal + vat + fund) / 10) * 10;
  }
  function calcKwh(w, min){ return (w / 1000) * (min / 60) * CALC_DAYS; }
  function calcTierOf(kwh, seasonKey){
    const s = kepcoSeason(seasonKey);
    return kwh <= s.b1 ? 1 : (kwh <= s.b2 ? 2 : 3);
  }
  /* 평소 사용량(base) 대비 가전 추가분 월 요금 = bill(base + 가전 kWh) - bill(base) */
  function calcCost(item, min, tier, seasonKey){
    const kwh = calcKwh(item.w, min);
    const before = kepcoBill(tier.base, seasonKey), after = kepcoBill(tier.base + kwh, seasonKey);
    const cost = after - before;
    return { kwh: kwh, cost: cost, before: before, after: after, unit: kwh > 0 ? cost / kwh : 0,
             tier: calcTierOf(tier.base + kwh, seasonKey), beforeTier: calcTierOf(tier.base, seasonKey),
             superUsed: kepcoSeason(seasonKey).super && (tier.base + kwh) > KEPCO.superOver };
  }
  /* 품목별 평균 소비전력 레퍼런스 31종 (제목·스펙에 W가 없는 상품은 이 평균치로 안내) */
  const CALC_REFS = [
    { key:"mat", name:"전기요", w:150, min:480, rx:"전기요|전기장판|전기매트|탄소매트|온돌마루", tip:"2단계 이하 집은 잠잘 때 저온·타이머 2시간 설정만으로 충분합니다." },
    { key:"seat", name:"전기방석", w:30, min:360, rx:"전기방석", tip:"온풍기 대신 국소 난방으로 쓰면 1,000W급 이상 누진 구간 점프를 막기 좋습니다." },
    { key:"fanheater", name:"온풍기", w:1500, min:240, rx:"온풍기", tip:"하루 4시간이면 월 180kWh라 평소 300kWh 가구는 바로 3단계 진입 구간입니다." },
    { key:"convection", name:"컨벡션히터", w:1500, min:240, rx:"컨벡션", tip:"단열이 약한 곳에서 장시간 가동 시 누진 3단계 진입 위험이 커 보조 난방으로 짧게 쓰는 게 유리합니다." },
    { key:"carbon", name:"카본히터", w:800, min:240, rx:"카본", tip:"복사열 방식이라 가까이 두고 약단·회전 타이머로 가동 시간을 줄여야 전기세가 확 낮아집니다." },
    { key:"radiator", name:"라디에이터", w:1500, min:240, rx:"라디에이터", tip:"예열 시간이 길고 소비전력이 커서, 잦은 ON/OFF보다 온도조절기 설정 후 짧게 유지하는 편이 낫습니다." },
    { key:"hotwatermat", name:"온수매트", w:250, min:480, rx:"온수매트", tip:"가열 후 유지 구간엔 전력이 줄지만, 정격 기준으론 전기요보다 높으니 취침 1시간 전 예열 후 저온 유지하세요." },
    { key:"fan", name:"선풍기", w:40, min:480, rx:"선풍기", tip:"월 사용량이 10kWh 안팎이라 에어컨 설정 온도를 1~2℃ 올리는 보조 용도로 쓰면 절약 효과가 큽니다." },
    { key:"circulator", name:"서큘레이터", w:35, min:480, rx:"서큘레이터", tip:"공기 순환용으로 에어컨·히터와 함께 쓰면 목표 온도 도달 시간이 줄어듭니다." },
    { key:"dehum", name:"제습기", w:300, min:360, rx:"제습기", tip:"하루 6시간이면 월 54kWh라 장마철엔 에어컨과 겹쳐 누진 경계(하계 300/450kWh)를 넘기 쉽습니다." },
    { key:"humid", name:"가습기(초음파)", w:25, min:480, rx:"가습기", tip:"초음파식 25W · 가열식은 400W로 16배 차이 — 가열식·통세척을 고르면 소비전력이 크게 올라가요." },
    { key:"purif", name:"공기청정기", w:35, min:1440, rx:"공기청정기", tip:"상시 가동 기준 월 약 25kWh 수준이며, 자동 모드로 돌리면 밤·외출 시 소비전력이 내려갑니다." },
    { key:"wallac", name:"벽걸이 에어컨", w:600, min:480, rx:"벽걸이.*에어컨|벽걸이에어컨", tip:"잦은 ON/OFF보다 인버터 특성상 적정 온도 유지가 유리하며, 하계 300·450kWh 구간을 함께 체크하세요." },
    { key:"standac", name:"스탠드 에어컨", w:1200, min:480, rx:"스탠드.*에어컨|스탠드에어컨", tip:"하루 8시간이면 월 약 288kWh로 하계에도 450kWh(3단계) 진입 가능성이 높으니 선풍기 병행이 핵심입니다." },
    { key:"vacuumwired", name:"유선청소기", w:1200, min:18, rx:"유선.*청소기|2IN1 유선", tip:"순간 전력은 높지만 사용 시간이 짧아 월 10~11kWh 수준이며, 흡입구·필터 먼지를 비우면 효율이 유지됩니다." },
    { key:"vacuumwireless", name:"무선청소기", w:400, min:15, rx:"무선.*청소기|핸디.*청소기|핸디형", tip:"터보 모드 사용을 줄이고 일반 모드로 돌리면 배터리 수명과 충전 전력을 함께 아낄 수 있습니다." },
    { key:"robotvac", name:"로봇청소기", w:45, min:60, rx:"로봇청소기", tip:"소비전력이 낮아 부담이 적고, 자동 충전 도크 주변 장애물만 정리해도 가동 시간이 줄어듭니다." },
    { key:"dryer", name:"건조기(히트펌프)", w:900, min:90, rx:"건조기", tip:"매일 사용 대신 모아서 돌리고 보풀 필터를 매회 비우면 건조 시간과 전력을 크게 줄일 수 있습니다." },
    { key:"styler", name:"의류관리기", w:1200, min:30, rx:"의류관리기|스타일러", tip:"스팀·열풍 모드를 매일 쓰기보다 외출복 위주로 짧게 돌리고 문을 닫아 열 손실을 막으세요." },
    { key:"microwave", name:"전자레인지", w:1000, min:15, rx:"전자레인지", tip:"순간 전력은 높지만 가동이 짧아 월 약 7.5kWh 수준이며, 냉동식품은 해동 후 데우면 효율적입니다." },
    { key:"airfryer", name:"에어프라이어", w:1500, min:30, rx:"에어프라이어", tip:"예열을 과하게 하지 말고 한 번에 조리량을 묶으면 월 사용량 증가를 막을 수 있습니다." },
    { key:"kettle", name:"전기포트", w:1800, min:6, rx:"전기포트", tip:"필요한 양의 물만 채워 끓이고, 다른 1,500W 이상 전열기구와 멀티탭에 동시 연결하지 마세요." },
    { key:"ricecooker", name:"전기밥솥", w:250, min:180, rx:"밥솥", skip:"전자레인지", tip:"장시간 보온이 전력 소모 주범이라 남는 밥은 소분 냉동 후 전자레인지로 데우는 게 훨씬 경제적입니다." },
    { key:"induction", name:"인덕션", w:1800, min:60, rx:"인덕션", skip:"프라이팬|냄비|궁중팬|그리들|냄비|팬", tip:"정격대로 소비하는 편이라 강불 대신 중불·뚜껑 활용으로 가열 시간을 줄이면 체감 효과가 큽니다." },
    { key:"dishwasher", name:"식기세척기", w:700, min:90, rx:"식기세척기", tip:"하루 1회 모아서 표준·에코 코스를 쓰면 고온 건조·반복 가동을 줄일 수 있습니다." },
    { key:"fridge", name:"냉장고", w:45, min:1440, rx:"냉장고", skip:"김치", tip:"24시간 가동 가전이므로 냉장실은 60~70%만 채우고 뒷면 방열판 먼지만 털어도 효율이 올라갑니다." },
    { key:"kimchifridge", name:"김치냉장고", w:30, min:1440, rx:"김치냉장고", tip:"월 약 20~25kWh 수준이며, 직사광선과 벽면 밀착을 피하고 문 여닫는 횟수를 줄이는 게 좋습니다." },
    { key:"desktop", name:"데스크탑", w:250, min:240, rx:"데스크탑", tip:"고사양 게임·작업 외엔 절전 모드를 켜고, 장시간 자리를 비울 땐 대기전력을 차단하세요." },
    { key:"laptop", name:"노트북", w:45, min:300, rx:"노트북", tip:"데스크탑 대비 소비전력이 크게 낮아 재택근무·영상 시청 비중이 높다면 월 전기세 절감 폭이 큽니다." },
    { key:"monitor", name:"모니터", w:30, min:360, rx:"모니터", skip:"모니터암|받침대|조명|스크린바|거치대", tip:"화면 밝기를 70~80% 수준으로 낮추고 미사용 시 화면 끄기 타이머를 5~10분으로 두세요." },
    { key:"tv", name:"TV", w:120, min:300, rx:"TV|티비|텔레비전", tip:"월 약 18kWh 수준이며, 백라이트 밝기를 낮추고 셋톱박스는 외출 시 전원 차단이 유리합니다." }
  ];
  CALC_REFS.forEach(r => { r._rx = new RegExp(r.rx); r._skip = r.skip ? new RegExp(r.skip) : null; });
  const CALC_W_RE = /(?:^|[^\dA-Za-z.,])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*W(?![A-Za-z0-9])/;
  const CALC_EXCL_RE = /충전기|보조배터리|멀티탭|스마트 에너지|에너지 모니터링|케이블|어댑터|무선충전|거치대/;
  function calcWattPick(s){
    const m = String(s || "").match(CALC_W_RE);
    if(!m) return null;
    const w = Number(m[1].replace(/,/g, ""));
    return (w > 0 && w <= 3500) ? w : null;
  }
  let calcCatalogCache = null;
  function calcCatalogItems(){
    if(calcCatalogCache) return calcCatalogCache;
    const out = [];
    cards.forEach(c => {
      if(c.dataset.kind !== "ad") return;
      const titleEl = c.querySelector(".p-title");
      const name = titleEl ? titleEl.textContent.trim() : (c.dataset.search || c.dataset.id);
      if(CALC_EXCL_RE.test(name + " " + (c.dataset.search || ""))) return;
      const unitEl = c.querySelector(".p-unit"), metaEl = c.querySelector(".p-meta");
      const tagsEl = c.querySelector(".p-tags"), fitEl = c.querySelector(".p-fit");
      const w = calcWattPick(unitEl ? unitEl.textContent : "") || calcWattPick(metaEl ? metaEl.textContent : "")
        || calcWattPick(tagsEl ? tagsEl.textContent : "") || calcWattPick(name)
        || calcWattPick(fitEl ? fitEl.textContent : "") || calcWattPick(c.dataset.search || "");
      if(!w) return;
      let rf = null;
      for(const r of CALC_REFS){
        if(r._skip && r._skip.test(name)) continue;
        if(r._rx.test(name)){ rf = r; break; }
      }
      out.push({ key: "p:" + c.dataset.id, id: c.dataset.id, name: name, w: w, src: "catalog", cat: c.dataset.cat,
                 min: rf ? rf.min : 60, tip: rf ? rf.tip : null, refName: rf ? rf.name : null });
    });
    out.sort((a, b) => (b.w - a.w) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    calcCatalogCache = out;
    return out;
  }
  function calcAllItems(){
    const cat = calcCatalogItems().slice();
    const refs = CALC_REFS.map(r => ({ key: "ref:" + r.key, id: null, name: r.name, w: r.w, src: "ref",
                                       min: r.min, tip: r.tip, refName: r.name, cat: "" }));
    return cat.concat(refs);
  }
  let calcAll = [];
  let calcKey = "", calcCmpKey = "", calcMin = 60, calcTierKey = "two", calcSeasonKey = "other", calcQuery = "";
  function calcTier(key){ return CALC_TIERS.find(x => x.key === key) || CALC_TIERS[1]; }
  function calcItem(key){ return calcAll.find(x => x.key === key) || calcAll[0]; }
  function calcLabel(x){
    if(x.src === "ref") return "평균 " + x.name + " " + x.w + "W";
    const nm = x.name.length > 16 ? x.name.slice(0, 15) + "…" : x.name;
    return nm + " · " + x.w + "W";
  }
  function calcRenderProds(){
    const box = $("#calcProds");
    if(!box) return;
    const q = calcQuery.trim().toLowerCase();
    const list = calcAll.filter(x => !q || x.name.toLowerCase().indexOf(q) !== -1
      || String(x.w) === q || (x.refName && x.refName.toLowerCase().indexOf(q) !== -1));
    const LIMIT = 24;
    const shown = list.slice(0, LIMIT);
    box.innerHTML = shown.map(x => '<button class="f-opt' + (x.src === "ref" ? " is-ref" : "")
      + (x.key === calcKey ? " active" : "") + '" type="button" data-calc-key="' + esc(x.key)
      + '" aria-pressed="' + (x.key === calcKey ? "true" : "false") + '">' + esc(calcLabel(x)) + '</button>').join("");
    const note = $("#calcPickNote");
    if(note){
      if(q) note.textContent = "검색 결과 " + list.length + "개" + (list.length > LIMIT ? " · 상위 " + LIMIT + "개 표시" : (list.length ? " · 모두 표시" : " · 다른 검색어(예: 전기요)를 입력해 보세요"));
      else note.textContent = "하루픽 상품 " + commaNum(calcCatalogItems().length) + "종(소비전력 W 자동 추출) + 품목별 평균 레퍼런스 " + CALC_REFS.length + "종 · 점선 버튼은 평균치예요. 검색으로 좁혀 보세요.";
    }
  }
  function calcFillCompare(){
    const sel = $("#calcCompareSel");
    if(!sel) return;
    const cat = calcAll.filter(x => x.src === "catalog"), refs = calcAll.filter(x => x.src === "ref");
    let html = "";
    if(cat.length) html += '<optgroup label="하루픽 상품 (W 표기 ' + cat.length + '종)">'
      + cat.map(x => '<option value="' + esc(x.key) + '">' + esc(x.name.length > 26 ? x.name.slice(0, 25) + "…" : x.name) + " (" + x.w + "W)</option>").join("") + '</optgroup>';
    html += '<optgroup label="품목별 평균 레퍼런스 (' + refs.length + '종)">'
      + refs.map(x => '<option value="' + esc(x.key) + '">' + esc(x.name) + " (" + x.w + "W)</option>").join("") + '</optgroup>';
    sel.innerHTML = html;
  }
  function renderCalcOpts(){
    const sBox = $("#calcSeasons");
    if(sBox) sBox.innerHTML = KEPCO.seasons.map(s => '<button class="f-opt" type="button" data-calc-season="' + esc(s.key) + '" aria-pressed="false" title="' + esc(s.label) + ' 기준">' + esc(s.label) + '</button>').join("");
    const tBox = $("#calcTiers");
    if(tBox) tBox.innerHTML = CALC_TIERS.map(t => '<button class="f-opt" type="button" data-calc-tier="' + esc(t.key) + '" aria-pressed="false" title="평소 월 ' + t.base + 'kWh 사용 기준">' + esc(t.label) + '</button>').join("");
  }
  function updateCalc(){
    if(!calcAll.length) return;
    const it = calcItem(calcKey), cmp = calcItem(calcCmpKey), tier = calcTier(calcTierKey), season = kepcoSeason(calcSeasonKey);
    const res = calcCost(it, calcMin, tier, calcSeasonKey);
    const resB = calcCost(cmp, calcMin, tier, calcSeasonKey);
    const won = n => "약 " + Math.round(n).toLocaleString("ko-KR") + "원";
    const kwhTxt = String(Math.round(res.kwh * 100) / 100);
    const durTxt = calcMin < 60 ? (calcMin + "분") : ((calcMin / 60) + "시간");
    const totalKwh = Math.round((tier.base + res.kwh) * 10) / 10;
    const totalKwhTxt = String(totalKwh).replace(/\.0$/, "");
    const mEl = $("#calcMonth"), yEl = $("#calcYear"), dEl = $("#calcDetail"), goBtn = $("#calcOpen");
    if(mEl) mEl.textContent = won(res.cost);
    if(yEl) yEl.textContent = won(res.cost * 12);
    if(dEl) dEl.textContent = it.w + "W × 하루 " + durTxt + " × 30일 = 월 " + kwhTxt + "kWh · " + season.label
      + " · 누진 " + res.tier + "구간 · 평소 " + tier.base + "kWh " + res.before.toLocaleString("ko-KR") + "원 → "
      + totalKwhTxt + "kWh " + res.after.toLocaleString("ko-KR") + "원";
    if(goBtn){ goBtn.hidden = !it.id; goBtn.textContent = "이 상품 보기 →"; }
    $$("#calcSeasons [data-calc-season]").forEach(b => { const on = b.dataset.calcSeason === season.key; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("#calcTiers [data-calc-tier]").forEach(b => { const on = b.dataset.calcTier === tier.key; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("#calcDurs [data-min]").forEach(b => { const on = Number(b.dataset.min) === calcMin; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("#calcProds [data-calc-key]").forEach(b => { const on = b.dataset.calcKey === it.key; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    const sel = $("#calcCompareSel");
    if(sel && sel.value !== cmp.key) sel.value = cmp.key;
    /* 두 가전 막대 비교 */
    const maxCost = Math.max(res.cost, resB.cost, 1);
    const pct = c => (c <= 0 ? 0 : Math.max(3, Math.round((c / maxCost) * 100))) + "%";
    const setBar = (suffix, item, r) => {
      const nEl = $("#calcBarName" + suffix), vEl = $("#calcBarVal" + suffix), fEl = $("#calcBarFill" + suffix);
      if(nEl) nEl.textContent = item.name + " " + item.w + "W";
      if(vEl) vEl.textContent = won(r.cost);
      if(fEl) fEl.style.width = pct(r.cost);
    };
    setBar("A", it, res);
    setBar("B", cmp, resB);
    const diffEl = $("#calcDiff");
    if(diffEl){
      const jump = res.tier > res.beforeTier
        ? ' · <span class="calc-warn">이 가전으로 누진 ' + res.tier + '구간 진입</span>'
        : (res.superUsed ? ' · <span class="calc-warn">슈퍼유저(1,000kWh 초과) 구간 포함</span>' : '');
      if(it.key === cmp.key){
        diffEl.innerHTML = "같은 가전을 선택했어요 — 비교할 가전을 바꿔 보세요." + jump;
      } else {
        const diff = Math.abs(res.cost - resB.cost);
        const hi = res.cost >= resB.cost ? it : cmp, lo = res.cost >= resB.cost ? cmp : it;
        diffEl.innerHTML = (diff < 1
          ? "두 가전의 월 전기세 차이가 거의 없어요."
          : "<b>" + esc(hi.name) + " " + hi.w + "W</b>가 <b>" + esc(lo.name) + " " + lo.w + "W</b>보다 월 <b>" + won(diff) + "</b> 더 나와요 · 연 약 " + Math.round(diff * 12).toLocaleString("ko-KR") + "원 차이")
          + jump;
      }
    }
    /* 절약 팁 1줄 + 하루 30분 절약액 */
    const tipEl = $("#calcTip");
    if(tipEl){
      let tipHtml = "";
      if(it.tip) tipHtml += "<b>절약 팁</b> · " + esc(it.tip);
      if(calcMin > 30){
        const save30 = res.cost - calcCost(it, calcMin - 30, tier, calcSeasonKey).cost;
        if(save30 >= 1) tipHtml += (tipHtml ? " " : "") + "<b>하루 30분 덜 쓰면</b> 월 약 " + Math.round(save30).toLocaleString("ko-KR") + "원 절약.";
      }
      if(!tipHtml) tipHtml = "<b>절약 팁</b> · 하루 사용 시간을 30분 줄이면 월 전기세가 바로 줄어요.";
      tipEl.innerHTML = tipHtml;
    }
  }
  function initCalc(){
    const pane = $("#finderCalc");
    if(!pane) return;
    calcAll = calcAllItems();
    calcSeasonKey = kepcoSeasonNow();
    const mat = calcAll.find(x => x.id === "mat-hanil") || calcAll.find(x => x.src === "catalog") || calcAll[0];
    const seat = calcAll.find(x => x.id === "mat-hanil101") || calcAll.find(x => x.key !== (mat && mat.key)) || mat;
    calcKey = mat ? mat.key : "";
    calcCmpKey = seat ? seat.key : calcKey;
    calcMin = (mat && mat.min) || 60;
    renderCalcOpts();
    calcFillCompare();
    calcRenderProds();
    pane.addEventListener("click", e => {
      const sb = e.target.closest("[data-calc-season]");
      if(sb){ calcSeasonKey = sb.dataset.calcSeason || "other"; updateCalc(); return; }
      const tb = e.target.closest("[data-calc-tier]");
      if(tb){ calcTierKey = tb.dataset.calcTier || "two"; updateCalc(); return; }
      const pb = e.target.closest("[data-calc-key]");
      if(pb){
        calcKey = pb.dataset.calcKey || calcKey;
        const it = calcItem(calcKey);
        if(it && it.min) calcMin = it.min;
        if(calcCmpKey === calcKey){
          const other = calcAll.find(x => x.key !== calcKey && (x.id === "mat-hanil101" || x.src === "ref"));
          if(other) calcCmpKey = other.key;
        }
        calcRenderProds();
        updateCalc();
        return;
      }
      const db = e.target.closest("[data-min]");
      if(db){ calcMin = Number(db.dataset.min) || 60; updateCalc(); return; }
      if(e.target.closest("#calcOpen")){ const it = calcItem(calcKey); if(it && it.id){ closeModal(calcModal); openDetail(it.id); } }
    });
    pane.addEventListener("input", e => {
      if(e.target && e.target.id === "calcSearch"){ calcQuery = e.target.value || ""; calcRenderProds(); }
    });
    pane.addEventListener("change", e => {
      if(e.target && e.target.id === "calcCompareSel"){ calcCmpKey = e.target.value || calcCmpKey; updateCalc(); }
    });
    updateCalc();
  }
  /* v24: 카테고리 샤드가 추가로 렌더된 뒤 전기세 계산기의 상품(W 자동 추출) 목록을 다시 만든다 */
  function calcRefreshCatalog(){
    const prevKey = calcKey, prevCmp = calcCmpKey;
    calcCatalogCache = null;
    if(!$("#finderCalc")) return;
    calcAll = calcAllItems();
    if(!calcAll.some(x => x.key === prevKey)) calcKey = calcAll.length ? calcAll[0].key : "";
    if(!calcAll.some(x => x.key === prevCmp)) calcCmpKey = calcAll.length ? calcAll[calcAll.length - 1].key : calcKey;
    calcFillCompare();
    calcRenderProds();
    updateCalc();
  }
  window.hpCalc = { bill: kepcoBill, cost: calcCost, refs: CALC_REFS, seasons: KEPCO.seasons, tiers: CALC_TIERS,
                    items: () => calcAllItems().map(x => ({ key: x.key, id: x.id, name: x.name, w: x.w, src: x.src })),
                    catalogCount: () => calcCatalogItems().length,
                    state: () => ({ key: calcKey, cmp: calcCmpKey, min: calcMin, tier: calcTierKey, season: calcSeasonKey }) };

  /* ---------- v15.1: mobile bottom fixed nav (검색 · 홈 · 카테고리 → #catSheet 전용 카테고리 시트) ---------- */
  function updateBottomNav(){
    const bar = $("#mobileBottomNav");
    if(!bar) return;
    const searchOpen = !!(searchSheet && searchSheet.classList.contains("open"));
    const menuOpen = !!(menuModal && menuModal.classList.contains("open"));
    const catOpen = !!(catSheet && catSheet.classList.contains("open"));
    const home = isHomeMode() && !searchOpen && !menuOpen && !catOpen;
    $$(".mbn-item", bar).forEach(b => {
      const k = b.dataset.mbn;
      b.classList.toggle("active", (k === "home" && home) || (k === "search" && searchOpen) || (k === "categories" && catOpen));
    });
  }
  function openCategoryDrawer(){
    if(!catSheet) return;
    buildCatSheet();
    $$(".modal.open").forEach(m => { if(m !== catSheet) closeModalNow(m); });
    openModal(catSheet);
    const body = catSheet.querySelector(".cat-body");
    if(body) body.scrollTop = 0;
    const sheet = catSheet.querySelector(".sheet");
    if(sheet) sheet.scrollTop = 0;
    updateBottomNav();
  }
  function initBottomNav(){
    const bar = $("#mobileBottomNav");
    if(bar){
      bar.addEventListener("click", e => {
        const b = e.target.closest("[data-mbn]"); if(!b) return;
        const act = b.dataset.mbn;
        e.preventDefault();
        if(act === "search"){ openSearchSheet(); }
        else if(act === "categories"){ openCategoryDrawer(); }
        else if(act === "home"){
          $$(".modal.open").forEach(m => closeModalNow(m));
          setTab("home");
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
      });
    }
    const rc = $("#recentClear");
    if(rc) rc.addEventListener("click", () => { store.del(RECENT_KEY); renderRecent(); showToast("최근 본 상품 기록을 지웠어요"); });
    const sh = $("#dmShare");
    if(sh) sh.addEventListener("click", () => { if(currentDetailId) copyProductLink(currentDetailId); });
    updateBottomNav();
  }

  /* ---------- v13.1: PC 버전으로 보기 (#viewModeBtn · viewport width=1280 ↔ device-width · localStorage.hp_view_mode) ---------- */
  const VIEW_MODE_KEY = "hp_view_mode";
  const VIEWPORT_MOBILE = "width=device-width,initial-scale=1,viewport-fit=cover";
  const VIEWPORT_PC = "width=1280";
  function getViewMode(){ return store.get(VIEW_MODE_KEY) === "pc" ? "pc" : "mobile"; }
  function syncViewModeUI(){
    const mode = getViewMode();
    const vm = $("#viewportMeta");
    if(vm) vm.setAttribute("content", mode === "pc" ? VIEWPORT_PC : VIEWPORT_MOBILE);
    const label = mode === "pc" ? "모바일 버전으로 보기" : "PC 버전으로 보기";
    const btn = $("#viewModeBtn");
    if(btn){
      btn.textContent = label;
      btn.setAttribute("aria-pressed", mode === "pc" ? "true" : "false");
      btn.setAttribute("aria-label", label);
    }
    const mbtn = $("#menuViewModeBtn");
    if(mbtn){
      const nm = mbtn.querySelector(".mr-name");
      if(nm) nm.textContent = label;
      mbtn.setAttribute("aria-pressed", mode === "pc" ? "true" : "false");
      mbtn.setAttribute("aria-label", label);
    }
  }
  function toggleViewMode(){
    const next = getViewMode() === "pc" ? "mobile" : "pc";
    store.set(VIEW_MODE_KEY, next);
    syncViewModeUI();
    showToast(next === "pc" ? "PC 버전으로 전환했어요" : "모바일 버전으로 전환했어요");
  }
  function initViewMode(){
    const btn = $("#viewModeBtn");
    if(btn) btn.addEventListener("click", toggleViewMode);
    syncViewModeUI();
  }

  function updateChipCounts(){
    chips.forEach(ch => {
      const key = ch.dataset.chip, n = ch.querySelector(".chip-n");
      if(!n) return;
      let count;
      if(key === "info") count = cards.filter(c => c.dataset.cat === "info").length;
      else count = cards.filter(c => c.dataset.kind === "ad" && (key === "all" || chipPriceOk(numAttr(c.dataset.price), key))).length;      n.textContent = count;
    });
  }

  /* ============ v17/v25/v26.2: 화면 취향 스튜디오 — 배경 무드 14 × 포인트 컬러 14 × 카드 스타일 4 × 모서리 4 × 글꼴 3 × 보기 밀도 2 = 18,816 조합 ============ */
  const THEME_KEY = "hp_theme";
  const BG_KEY = "hp_bg_theme";
  const ACCENT_KEY = "hp_accent";
  const BG_PREV_KEY = "hp_bg_prev";
  const CARD_KEY = "hp_card_style";
  const RADIUS_KEY = "hp_radius";
  const DENSITY_KEY = "hp_density";
  const DARK_BG = { midnight: 1, charcoal: 1, espresso: 1, navy: 1, forest: 1 };
  const BG_ALIAS = { dark: "charcoal", blue: "sky" };
  const AC_ALIAS = { black: "ink", royal: "cobalt", violet: "plum" };
  const TS_BG = [
    { id: "white",    name: "퓨어 화이트", dot: "#FFFFFF" },
    { id: "paper",    name: "웜 페이퍼",   dot: "#F6F3EE" },
    { id: "ivory",    name: "아이보리",    dot: "#FAF7EF" },
    { id: "sage",     name: "세이지",      dot: "#DCE9DF" },
    { id: "mint",     name: "민트",        dot: "#D5F0E3" },
    { id: "sky",      name: "스카이",      dot: "#DCE9F8" },
    { id: "lavender", name: "라벤더",      dot: "#E4DEFA" },
    { id: "peach",    name: "피치",        dot: "#F9DDD0" },
    { id: "sand",     name: "샌드",        dot: "#EADFC7" },
    { id: "midnight", name: "미드나잇",    dot: "#0E0E10" },
    { id: "charcoal", name: "차콜",        dot: "#1F1F1F" },
    { id: "espresso", name: "에스프레소",  dot: "#2A1E15" },
    { id: "navy",     name: "딥 네이비",   dot: "#0F1B33" },
    { id: "forest",   name: "포레스트",    dot: "#14261F" }
  ];
  const TS_AC = [
    { id: "ink",        name: "잉크",     dot: "#141414", dotDark: "#E4E4E7" },
    { id: "forest",     name: "포레스트", dot: "#15803D", dotDark: "#6FD3A3" },
    { id: "coral",      name: "코랄",     dot: "#E2554A", dotDark: "#FF8E82" },
    { id: "burgundy",   name: "버건디",   dot: "#9B1C31", dotDark: "#F08A9B" },
    { id: "cobalt",     name: "코발트",   dot: "#2457D6", dotDark: "#7FA8FF" },
    { id: "amber",      name: "앰버",     dot: "#B45309", dotDark: "#F2B35C" },
    { id: "plum",       name: "플럼",     dot: "#7343D6", dotDark: "#C39BFF" },
    { id: "teal",       name: "틸",       dot: "#0F766E", dotDark: "#4FD1D9" },
    { id: "rose",       name: "로즈",     dot: "#D6336C", dotDark: "#FF8FB0" },
    { id: "slate",      name: "슬레이트", dot: "#475569", dotDark: "#A5B4C8" },
    { id: "olive",      name: "올리브",   dot: "#65731F", dotDark: "#B5C46A" },
    { id: "indigo",     name: "인디고",   dot: "#4338CA", dotDark: "#9AA5FF" },
    { id: "terracotta", name: "테라코타", dot: "#C2502A", dotDark: "#F09A6B" },
    { id: "emerald",    name: "에메랄드", dot: "#15805A", dotDark: "#4FD1A0" }
  ];
  const TS_CARD = [
    { id: "flat", name: "플랫" }, { id: "soft", name: "소프트" }, { id: "line", name: "라인" }, { id: "glass", name: "글래스" }
  ];
  const TS_RADIUS = [
    { id: "sharp", name: "샤프" }, { id: "default", name: "기본" }, { id: "smooth", name: "부드럽게" }, { id: "round", name: "라운드" }
  ];
  const TS_FONT = [
    { id: "base", name: "기본 글씨" }, { id: "lg", name: "큰 글씨" }, { id: "xl", name: "아주 큰 글씨" }
  ];
  const TS_DENSITY = [
    { id: "cozy", name: "여유롭게" }, { id: "compact", name: "한눈에" }
  ];
  const TS_PRESETS = [
    { id: "editorial", name: "에디토리얼", sub: "기본", bg: "white", ac: "ink", card: "soft", radius: "default", font: "base", density: "cozy" },
    { id: "musinsa",   name: "무신사 다크", sub: "블랙·샤프", bg: "midnight", ac: "ink", card: "flat", radius: "sharp", font: "base", density: "compact" },
    { id: "olive",     name: "올리브 세이지", sub: "차분한 그린", bg: "sage", ac: "olive", card: "soft", radius: "smooth", font: "base", density: "cozy" },
    { id: "study",     name: "따뜻한 서재", sub: "에스프레소·앰버", bg: "espresso", ac: "amber", card: "soft", radius: "smooth", font: "lg", density: "cozy" },
    { id: "ocean",     name: "시원한 오션", sub: "스카이·글래스", bg: "sky", ac: "cobalt", card: "glass", radius: "smooth", font: "base", density: "cozy" },
    { id: "senior",    name: "고대비 어르신", sub: "아주 큰 글씨", bg: "white", ac: "forest", card: "line", radius: "default", font: "xl", density: "cozy" }
  ];
  const BG_LABEL = { auto: "시즌 자동", xmas: "크리스마스", newyear: "새해", seollal: "설날", chuseok: "추석", winter: "겨울", spring: "봄", summer: "여름", autumn: "가을" };
  const ACCENT_LABEL = { auto: "시즌 자동", deepblue: "딥블루", xmas: "베리 레드", newyear: "딥블루", seollal: "딥 버건디", chuseok: "테라코타", winter: "딥블루", spring: "소프트 코랄", summer: "코발트", autumn: "번트 앰버" };
  TS_BG.forEach(b => { BG_LABEL[b.id] = b.name; });
  TS_AC.forEach(a => { ACCENT_LABEL[a.id] = a.name; });
  const BG_PREF_LIST = ["auto"].concat(TS_BG.map(b => b.id));
  const AC_PREF_LIST = ["auto"].concat(TS_AC.map(a => a.id));
  /* v26.4(steering): 시즌 자동 — 기념일 '당일·연휴'만 명절 테마 · 평소 날짜는 실제 사계절(12~2 겨울 · 3~5 봄 · 6~8 여름 · 9~11 가을)
     · 12/20~25 장기 크리스마스 구간 제거(12/25 당일만 xmas) · 1/1 newyear · 설·추석은 음력 공휴일 연휴(2026~2028 확정일) */
  const SEASON_BG = { xmas: "xmas", newyear: "ivory", seollal: "paper", chuseok: "paper", winter: "white", spring: "white", summer: "sky", autumn: "paper", base: "white" };
  const SEASON_AC = { xmas: "xmas", newyear: "deepblue", seollal: "seollal", chuseok: "terracotta", winter: "deepblue", spring: "spring", summer: "summer", autumn: "autumn", base: "deepblue" };
  const KST_HOLIDAYS = [
    { y: 2026, a: 216, b: 218, s: "seollal" }, { y: 2026, a: 924, b: 926, s: "chuseok" },
    { y: 2027, a: 206, b: 209, s: "seollal" }, { y: 2027, a: 914, b: 916, s: "chuseok" },
    { y: 2028, a: 125, b: 127, s: "seollal" }, { y: 2028, a: 1002, b: 1004, s: "chuseok" }
  ];
  function kstSeason(){
    const k = new Date(Date.now() + 9 * 3600 * 1000), y = k.getUTCFullYear(), m = k.getUTCMonth() + 1, d = k.getUTCDate();
    if(m === 12 && d === 25) return "xmas";
    if(m === 1 && d === 1) return "newyear";
    const cur = m * 100 + d;
    for(let i = 0; i < KST_HOLIDAYS.length; i++){
      const h = KST_HOLIDAYS[i];
      if(h.y === y && cur >= h.a && cur <= h.b) return h.s;
    }
    if(m === 12 || m <= 2) return "winter";
    if(m <= 5) return "spring";
    if(m <= 8) return "summer";
    return "autumn";
  }
  function normBgPref(raw){
    if(raw === null || raw === undefined || raw === "") return null;
    const v = BG_ALIAS[raw] || raw;
    return BG_PREF_LIST.indexOf(v) >= 0 ? v : null;
  }
  function normAcPref(raw){
    if(raw === null || raw === undefined || raw === "") return null;
    const v = AC_ALIAS[raw] || raw;
    return AC_PREF_LIST.indexOf(v) >= 0 ? v : null;
  }
  function themePrefs(){
    let bg = normBgPref(store.get(BG_KEY));
    if(bg === null) bg = store.get(THEME_KEY) === "dark" ? "midnight" : "auto";
    const ac = normAcPref(store.get(ACCENT_KEY)) || "auto";
    return { bg: bg, ac: ac };
  }
  function stylePrefs(){
    let card = store.get(CARD_KEY); if(["flat","soft","line","glass"].indexOf(card) < 0) card = "soft";
    let radius = store.get(RADIUS_KEY); if(["sharp","default","smooth","round"].indexOf(radius) < 0) radius = "default";
    let font = store.get(FONT_KEY) || "base";
    if(font === "normal") font = "base";
    if(["base","lg","xl"].indexOf(font) < 0) font = "base";
    let density = store.get(DENSITY_KEY); if(["cozy","compact"].indexOf(density) < 0) density = "cozy";
    return { card: card, radius: radius, font: font, density: density };
  }
  function resolvedTheme(){
    const p = themePrefs(), season = kstSeason();
    const bg = p.bg === "auto" ? SEASON_BG[season] : p.bg;
    const ac = p.ac === "auto" ? SEASON_AC[season] : p.ac;
    return { bg: bg, ac: ac, season: season, bgPref: p.bg, acPref: p.ac, dark: !!DARK_BG[bg] };
  }
  function currentTheme(){ return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light"; }
  function syncThemeUI(){
    const r = resolvedTheme(), dark = r.dark;
    const label = dark ? "라이트모드로 전환" : "다크모드로 전환";
    const btn = $("#headerThemeBtn");
    if(btn){
      btn.setAttribute("aria-label", label);
      btn.setAttribute("aria-pressed", dark ? "true" : "false");
      btn.setAttribute("title", label);
    }
    $$("[data-bg-set]").forEach(b => {
      const on = b.getAttribute("data-bg-set") === r.bgPref;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    $$("[data-accent-set]").forEach(b => {
      const on = b.getAttribute("data-accent-set") === r.acPref;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    const badge = $("#seasonBadge");
    if(badge) badge.hidden = r.bg !== "xmas";
    syncStudioUI();
  }
  function applyThemeAttrs(r){
    const de = document.documentElement;
    const dark = !!DARK_BG[r.bg];
    if(dark) de.setAttribute("data-theme", "dark"); else de.setAttribute("data-theme", "light");
    de.setAttribute("data-bg-theme", r.bg);
    de.setAttribute("data-accent", r.ac);
    de.setAttribute("data-season", r.season);
    const xpTxt = $("#xmasPillTxt");
    if(xpTxt) xpTxt.textContent = (r.season === "xmas") ? "MERRY CHRISTMAS · 연말 시즌" : "";   /* v25.5: 시즌에만 문구 주입 */
    const meta = document.querySelector('meta[name=theme-color]');
    if(meta) meta.setAttribute("content", dark ? "#0E0E10" : "#141414");
  }
  function applyStyleAttrs(s){
    const de = document.documentElement;
    de.setAttribute("data-card-style", s.card);
    de.setAttribute("data-radius", s.radius);
    de.setAttribute("data-density", s.density);
    de.setAttribute("data-font-scale", s.font);
    if(s.font === "lg" || s.font === "xl") de.classList.add("font-lg"); else de.classList.remove("font-lg");
    de.classList.toggle("font-xl", s.font === "xl");
  }
  function setBgTheme(pref, persist){
    const p = normBgPref(pref) || "auto";
    if(DARK_BG[p]){
      const cur = themePrefs().bg;
      if(!DARK_BG[cur]) store.set(BG_PREV_KEY, cur);
    } else if(p !== "auto"){
      store.set(BG_PREV_KEY, p);
    }
    store.set(BG_KEY, p);
    const r = resolvedTheme();
    applyThemeAttrs(r);
    syncThemeUI();
    if(persist !== false){
      const msg = p === "auto" ? "시즌 자동 배경으로 바꿨어요" : (BG_LABEL[r.bg] + " 배경으로 바꿨어요");
      store.set(THEME_KEY, r.dark ? "dark" : "light");
      showToast(msg);
    }
  }
  function setAccentTheme(pref, persist){
    const p = normAcPref(pref) || "auto";
    store.set(ACCENT_KEY, p);
    const r = resolvedTheme();
    applyThemeAttrs(r);
    syncThemeUI();
    if(persist !== false){
      showToast(p === "auto" ? "시즌 자동 포인트로 바꿨어요" : (ACCENT_LABEL[r.ac] + " 포인트로 바꿨어요"));
    }
  }
  function setTheme(mode, persist){
    if(mode === "dark") setBgTheme("midnight", persist !== false);
    else if(mode === "light"){
      const prev = normBgPref(store.get(BG_PREV_KEY));
      setBgTheme((prev && prev !== "auto" && !DARK_BG[prev]) ? prev : "white", persist !== false);
    } else setBgTheme(mode, persist !== false);
  }
  function toggleTheme(){
    if(currentTheme() === "dark"){
      const prev = normBgPref(store.get(BG_PREV_KEY));
      setBgTheme((prev && prev !== "auto" && !DARK_BG[prev]) ? prev : "white", true);
    } else setBgTheme("midnight", true);
  }
  function initTheme(){
    applyThemeAttrs(resolvedTheme());
    applyStyleAttrs(stylePrefs());
    syncThemeUI();
    const btn = $("#headerThemeBtn");
    if(btn) btn.addEventListener("click", toggleTheme);
    $$("[data-bg-set]").forEach(b => b.addEventListener("click", () => {
      const v = b.getAttribute("data-bg-set");
      if(v !== themePrefs().bg) setBgTheme(v, true); else syncThemeUI();
    }));
    $$("[data-accent-set]").forEach(b => b.addEventListener("click", () => {
      const v = b.getAttribute("data-accent-set");
      if(v !== themePrefs().ac) setAccentTheme(v, true); else syncThemeUI();
    }));
  }

  /* ---------- v26.2: 화면 취향 스튜디오 (#themeStudioSheet · 전체 메뉴 1버튼 → 모달) ---------- */
  const themeStudioModal = $("#themeStudioSheet");
  function tsFind(list, id){ for(let i = 0; i < list.length; i++){ if(list[i].id === id) return list[i]; } return null; }
  function presetForState(r, s){
    for(let i = 0; i < TS_PRESETS.length; i++){
      const p = TS_PRESETS[i];
      const bgOk = (r.bgPref === p.bg) || (r.bgPref === "auto" && r.bg === p.bg);
      const acOk = (r.acPref === p.ac) || (r.acPref === "auto" && r.ac === p.ac);
      if(bgOk && acOk && s.card === p.card && s.radius === p.radius && s.font === p.font && s.density === p.density) return p;
    }
    return null;
  }
  function syncStudioUI(){
    const r = resolvedTheme(), s = stylePrefs();
    const preset = presetForState(r, s);
    const bgName = BG_LABEL[r.bg] || r.bg, acName = ACCENT_LABEL[r.ac] || r.ac;
    const cardName = (tsFind(TS_CARD, s.card) || {}).name || s.card;
    const radName = (tsFind(TS_RADIUS, s.radius) || {}).name || s.radius;
    const fontName = (tsFind(TS_FONT, s.font) || {}).name || s.font;
    const densName = (tsFind(TS_DENSITY, s.density) || {}).name || s.density;
    /* 전체 메뉴 1줄 진입 버튼 = 프리셋 이름(또는 조합) + 색상 도트 미리보기 */
    const desc = $("#menuStudioDesc");
    if(desc) desc.textContent = (preset ? preset.name + " · " : "") + bgName + " · " + acName;
    const bgDot = $("#menuStudioBgDot"), acDot = $("#menuStudioAcDot");
    const bgDef = tsFind(TS_BG, r.bg), acDef = tsFind(TS_AC, r.ac);
    if(bgDot) bgDot.style.background = bgDef ? bgDef.dot : (r.bg === "xmas" ? "conic-gradient(from 210deg, #14532D, #B4232E, #F1F5F2, #14532D)" : "#FFFFFF");
    if(acDot) acDot.style.background = acDef ? (r.dark ? acDef.dotDark : acDef.dot) : "var(--accent-solid)";
    if(!themeStudioModal) return;
    $$("[data-tsp-bg]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-bg") === r.bg; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-ac]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-ac") === r.ac; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-card]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-card") === s.card; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-radius]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-radius") === s.radius; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-font]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-font") === s.font; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-density]", themeStudioModal).forEach(b => { const on = b.getAttribute("data-tsp-density") === s.density; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    $$("[data-tsp-preset]", themeStudioModal).forEach(b => { const on = !!preset && b.getAttribute("data-tsp-preset") === preset.id; b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    const autoBtn = $("[data-tsp-auto]", themeStudioModal);
    if(autoBtn) autoBtn.setAttribute("aria-pressed", (r.bgPref === "auto" && r.acPref === "auto") ? "true" : "false");
    const combo = $("#tspCombo");
    if(combo) combo.textContent = (preset ? preset.name + " · " : "") + bgName + " · " + acName + " · " + cardName + " · " + radName + " · " + fontName + " · " + densName;
  }
  function setCardStyle(v, persist){
    if(["flat","soft","line","glass"].indexOf(v) < 0) return;
    store.set(CARD_KEY, v);
    applyStyleAttrs(stylePrefs());
    syncStudioUI();
    if(persist !== false) showToast("카드 스타일 · " + ((tsFind(TS_CARD, v) || {}).name || v));
  }
  function setRadiusStyle(v, persist){
    if(["sharp","default","smooth","round"].indexOf(v) < 0) return;
    store.set(RADIUS_KEY, v);
    applyStyleAttrs(stylePrefs());
    syncStudioUI();
    if(persist !== false) showToast("모서리 둥글기 · " + ((tsFind(TS_RADIUS, v) || {}).name || v));
  }
  function setDensityStyle(v, persist){
    if(["cozy","compact"].indexOf(v) < 0) return;
    store.set(DENSITY_KEY, v);
    applyStyleAttrs(stylePrefs());
    syncStudioUI();
    if(persist !== false) showToast("보기 밀도 · " + ((tsFind(TS_DENSITY, v) || {}).name || v));
  }
  function applyPreset(id, persist){
    const p = tsFind(TS_PRESETS, id);
    if(!p) return;
    store.set(BG_KEY, p.bg);
    store.set(ACCENT_KEY, p.ac);
    store.set(CARD_KEY, p.card);
    store.set(RADIUS_KEY, p.radius);
    store.set(FONT_KEY, p.font);
    store.set(DENSITY_KEY, p.density);
    if(!DARK_BG[p.bg]) store.set(BG_PREV_KEY, p.bg);
    const r = resolvedTheme();
    store.set(THEME_KEY, r.dark ? "dark" : "light");
    applyThemeAttrs(r);
    applyStyleAttrs(stylePrefs());
    syncThemeUI();
    syncFontUI();
    if(persist !== false) showToast("프리셋 · " + p.name + " 적용");
  }
  function resetThemeStudio(){
    applyPreset("editorial", false);
    syncStudioUI();
    showToast("기본 화면(에디토리얼)으로 되돌렸어요");
  }
  function randomThemeStudio(){
    const pick = arr => arr[Math.floor(Math.random() * arr.length)];
    const bg = pick(TS_BG), ac = pick(TS_AC), card = pick(TS_CARD), rad = pick(TS_RADIUS), dens = pick(TS_DENSITY);
    const fr = Math.random();
    const font = fr < 0.6 ? "base" : (fr < 0.88 ? "lg" : "xl");
    store.set(BG_KEY, bg.id); store.set(ACCENT_KEY, ac.id); store.set(CARD_KEY, card.id);
    store.set(RADIUS_KEY, rad.id); store.set(FONT_KEY, font); store.set(DENSITY_KEY, dens.id);
    if(!DARK_BG[bg.id]) store.set(BG_PREV_KEY, bg.id);
    const r = resolvedTheme();
    store.set(THEME_KEY, r.dark ? "dark" : "light");
    applyThemeAttrs(r);
    applyStyleAttrs(stylePrefs());
    syncThemeUI();
    syncFontUI();
    showToast("랜덤 조합 · " + bg.name + " · " + ac.name + " · " + card.name);
  }
  function tsPresetDots(p){
    const bg = tsFind(TS_BG, p.bg), ac = tsFind(TS_AC, p.ac), dark = !!DARK_BG[p.bg];
    return [bg ? bg.dot : "#FFFFFF", ac ? (dark ? ac.dotDark : ac.dot) : "#141414"];
  }
  /* 스와치·프리셋 버튼은 JS 배열(TS_* ) 하나에서 생성 — index.html 슬림 유지 + 데이터 중복 0 */
  function buildStudioOptions(){
    if(!themeStudioModal) return;
    const presetsBox = $("#tspPresets", themeStudioModal);
    if(presetsBox && !presetsBox.children.length){
      presetsBox.innerHTML = TS_PRESETS.map(p => {
        const dd = tsPresetDots(p);
        return '<button class="tsp-preset" type="button" data-tsp-preset="' + p.id + '" aria-pressed="false">'
          + '<span class="tsp-preset-dots" aria-hidden="true"><i style="background:' + dd[0] + '"></i><i style="background:' + dd[1] + '"></i></span>'
          + '<span class="tsp-preset-name">' + p.name + '</span><span class="tsp-preset-sub">' + p.sub + '</span></button>';
      }).join("");
    }
    const bgBox = $("#tspBgGrid", themeStudioModal);
    if(bgBox && !bgBox.children.length){
      bgBox.innerHTML = TS_BG.map(b => '<button class="tsp-sw" type="button" data-tsp-bg="' + b.id + '" aria-pressed="false" aria-label="' + b.name + ' 배경"><i class="tsp-dot tsp-dot-bg" style="--d:' + b.dot + '" aria-hidden="true"></i><span>' + b.name + '</span></button>').join("");
    }
    const acBox = $("#tspAcGrid", themeStudioModal);
    if(acBox && !acBox.children.length){
      acBox.innerHTML = TS_AC.map(a => '<button class="tsp-sw" type="button" data-tsp-ac="' + a.id + '" aria-pressed="false" aria-label="' + a.name + ' 포인트 컬러"><i class="tsp-dot tsp-dot-ac" style="--d:' + a.dot + ';--dd:' + a.dotDark + '" aria-hidden="true"></i><span>' + a.name + '</span></button>').join("");
    }
  }
  function openThemeStudio(){
    if(!themeStudioModal) return;
    buildStudioOptions();
    if(menuModal && menuModal.classList.contains("open")) closeModal(menuModal);
    syncStudioUI();
    openModal(themeStudioModal);
  }
  function initThemeStudio(){
    const entry = $("#menuThemeStudioBtn");
    if(entry) entry.addEventListener("click", openThemeStudio);
    if(!themeStudioModal) return;
    buildStudioOptions();
    themeStudioModal.addEventListener("click", e => {
      const bg = e.target.closest("[data-tsp-bg]");
      if(bg){ setBgTheme(bg.getAttribute("data-tsp-bg"), true); return; }
      const ac = e.target.closest("[data-tsp-ac]");
      if(ac){ setAccentTheme(ac.getAttribute("data-tsp-ac"), true); return; }
      const cd = e.target.closest("[data-tsp-card]");
      if(cd){ setCardStyle(cd.getAttribute("data-tsp-card"), true); return; }
      const rd = e.target.closest("[data-tsp-radius]");
      if(rd){ setRadiusStyle(rd.getAttribute("data-tsp-radius"), true); return; }
      const ft = e.target.closest("[data-tsp-font]");
      if(ft){ setFontScale(ft.getAttribute("data-tsp-font"), true); return; }
      const dn = e.target.closest("[data-tsp-density]");
      if(dn){ setDensityStyle(dn.getAttribute("data-tsp-density"), true); return; }
      const ps = e.target.closest("[data-tsp-preset]");
      if(ps){ applyPreset(ps.getAttribute("data-tsp-preset"), true); return; }
      if(e.target.closest("[data-tsp-auto]")){
        store.set(BG_KEY, "auto"); store.set(ACCENT_KEY, "auto");
        applyThemeAttrs(resolvedTheme());
        syncThemeUI();
        showToast("시즌 자동 화면으로 바꿨어요");
        return;
      }
      if(e.target.closest("#tspRandom")){ randomThemeStudio(); return; }
      if(e.target.closest("#tspReset")){ resetThemeStudio(); return; }
    });
  }

  /* ============ v17: 하루픽 공유하기 (#menuShareBtn · 모바일 navigator.share → 미지원/PC는 링크 복사 + 토스트) ============ */
  function isMobileShare(){
    try {
      if(navigator.maxTouchPoints > 0 && window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return true;
      return /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || "");
    } catch(e){ return false; }
  }
  function shareHarupick(){
    const url = "https://harupick.github.io/";
    const payload = { title: "하루픽 셀렉트샵", text: "매일 발견하는 더 나은 선택. 살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.", url: url };
    const copyFallback = () => {
      const done = ok => showToast(ok ? "링크를 복사했어요!" : url);
      if(navigator.clipboard && window.isSecureContext && navigator.clipboard.writeText){
        navigator.clipboard.writeText(url).then(() => done(true), () => done(fallbackCopy(url)));
        return;
      }
      done(fallbackCopy(url));
    };
    if(navigator.share && isMobileShare()){
      navigator.share(payload).then(() => {}, err => {
        if(err && err.name === "AbortError") return;
        copyFallback();
      });
      return;
    }
    copyFallback();
  }
  function initShare(){
    const b = $("#menuShareBtn");
    if(b) b.addEventListener("click", shareHarupick);
  }

  /* ============ v17/v26.4: 3초 맞춤 픽 (#finderTryModal · 실제 1,000종 이상 실시간 필터 · 3단계 + 결과) ============
     · 1/3 어디에 쓰세요?(새 13개 카테고리 + 전체) → 2/3 어떤 장점이 제일 중요하세요?(카테고리별 맞춤 태그 10~12개 · 여러 개 토글 선택) → 3/3 예산 7구간 → 결과
     · 2/3 태그는 선택한 카테고리의 실제 상품 데이터(제목·장점·단위·태그·리뷰·가격)로만 매칭(허위 생성 0) + 실시간 건수
     · 여러 개 고르면 '모두 만족(AND)' 우선 → 0~2건이면 많이 만족하는 순(overlap desc → 리뷰 desc)으로 정직하게 완화 */
  const finderTryModal = $("#finderTryModal");
  let ftySteps = [];
  const FTY_CAT_SHORT = {
    living_interior: "욕실·수납·인테리어", daily_clean: "생필품·청소·세탁", food: "식품·생수·간편식",
    kitchen: "주방·조리·식기", desk_office: "사무·문구·책상템", appliance: "생활·계절가전",
    beauty: "뷰티·헤어·바디", digital: "디지털·PC", pet: "반려동물", outdoor: "차량·캠핑",
    fashion: "패션·잡화", sports: "스포츠·홈트", health: "건강·영양제"
  };
  const FTY_CAT_TOP = ["food", "kitchen", "living_interior", "appliance", "digital", "daily_clean", "pet", "beauty"];
  const FTY_CAT_MORE = ["desk_office", "outdoor", "fashion", "sports", "health"];
  const FTY_PRO_LABEL = {
    value: "가성비", review: "리뷰 검증(1만+)", bulk: "대용량·오래 씀", quiet: "조용함",
    easy: "관리·세척 편함", portability: "간편·휴대성", lowpower: "저전력·절약", any: "상관없어요"
  };
  const FTY_PRO_OPTS = [
    ["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·오래 씀"], ["quiet", "조용함"],
    ["easy", "관리·세척 편함"], ["portability", "간편·휴대성"], ["lowpower", "저전력·절약"]
  ];
  /* v26.4: 유동 장점 태그 정의 — [보조 설명, 매칭 정규식]. value/review 는 가격·리뷰 실수치로 별도 판정 */
  const FTY_TAG_DEF = {
    value: ["2만 원 이하·실속", null],
    review: ["리뷰 1만개 이상", null],
    bulk: ["묶음·대용량", /대용량|묶음|세트|박스|대량|리필|오래|총\s*\d|\d+\s*(개입|롤|매|팩|병|봉|캡슐|정)|[x×]\s*\d+|\d+\s*[x×]/],
    quiet: ["저소음·정숙", /저소음|무소음|조용|정숙|소음 ?없/],
    easy: ["세척·분리 편함", /간편|쉽게|쉬운|세척|분리|자동|원터치|물세척|통세척|손빨래|탈착|분리형|회전/],
    portability: ["무선·미니·휴대", /휴대|가벼|무선|미니|포켓|핸디|캠핑|차박|접이|슬림|소형|포터블/],
    lowpower: ["전력·절약 문구", /저전력|절약|전기세|소비전력|대기전력|에너지|인버터|절수|전력/],
    sturdy: ["두툼·스틸·내구", /튼튼|내구|고강도|강철|스테인리스|스틸|메탈|알루미늄|내열|가스스프링|두툼|도톰|두께/],
    compact: ["미니·접이·수납", /미니|소형|슬림|접이|컴팩트|수납|틈새|좁은|스택|폴딩|3단|2단|콤팩트/],
    gift: ["세트·패키지·선물", /선물|세트|패키지|기프트|답례/],
    mild: ["무향·저자극·순한", /무향|저자극|순한|민감|약산성|무알코올|논알코올|비향|무첨가|트러블|진정|수딩|아토|장벽/],
    moisture: ["보습·수분·장벽", /보습|촉촉|수분|히알루론|글리세린|세라마이드|장벽|건조|크림|로션/],
    fresh: ["가벼운·산뜻·흡수", /산뜻|흡수|가벼|워터리|쿨링|시원|젤|수딩|진정/],
    tone: ["미백·주름·영양", /미백|톤업|잡티|주름|탄력|재생|브라이트|비타민C/],
    haircare: ["샴푸·두피·염색", /샴푸|트리트먼트|두피|탈모|염색|헤어|컨디셔너|린스|헤어오일|헤어팩/],
    simplefood: ["즉석·간편식", /간편|즉석|바로|레토르트|컵밥|컵라면|삼각김밥|즉시|간식|시리얼|우유|두유|견과|간편식|햇반|비상식량|전자레인지|데우/],
    healthy: ["영양제·유산균", /비타민|유산균|오메가|홍삼|영양제|칼슘|프로바이오틱스|루테인|마그네슘|단백질|콜라겐|아연|철분|혈압|건강|기능성/],
    warm: ["온열·보온·난방", /보온|따뜻|온열|발열|난방|히터|온기|방한|기모|핫팩|전기요|전기매트|전기방석|찜질|난로|온수/],
    waterproof: ["방수·차단·방풍", /방수|생활방수|방풍|발수|차단|차광|자외선|UV|IPX|IP5|IP6|IP7/],
    light: ["경량·초경량", /가벼|경량|초경량/],
    usb: ["USB·C타입·무선", /USB|C타입|호환|PD|QC|블루투스|Wi-?Fi|HDMI|USB-C|마이크로/],
    install: ["무타공·간편 설치", /설치|조립|무타공|접착|자석|흡착/],
    hygiene: ["살균·항균·세정", /살균|항균|위생|소독|세정|제균|탈취|방취|필터/],
    scent: ["향·디퓨저·방향", /향기|디퓨저|향료|아로마|퍼퓸|캔들|방향제/],
    fabric: ["극세사·순면·촉감", /부드러|극세사|순면|촉감|도톰|쿨링|터치|감촉|기모/],
    organizer: ["선반·걸이·거치", /정리|수납|선반|바구니|행거|걸이|후크|트레이|홀더|거치대/],
    study: ["공부·독서·자세", /학습|공부|독서|집중|안티 블루|눈높이|높이조절|모니터암|모니터 받침|받침대|모니터 조명|스크린바|노트북 거치대|책상/],
    office: ["펜·노트·사무용품", /볼펜|샤프|연필|노트(?!북)|A4|파일|바인더|스테이플러|테이프|가위|포스트잇|마카|형광펜|수정테이프|연필깎이/],
    sportsgear: ["운동·등산·야외", /요가|홈트|운동|덤벨|폼롤러|줄넘기|스트레칭|운동복|헬스|자전거|러닝|등산|캠핑|골프|배드민턴|테니스|축구|농구|야구|수영|스키|보호대|미끄럼/],
    petcare: ["강아지·고양이 용품", /강아지|고양이|애견|반려|펫|배변|사료|캣|도그/],
    car: ["시거잭·세차·차박", /차량|시거잭|세차|자동차|카시트|트렁크|차박|캠핑|등산|아웃도어/],
    cozy: ["이불·베개·패드", /이불|베개|침대|방석|커버|패드|담요|쿠션/],
    cleanhome: ["청소·세탁·세제", /청소|세탁|걸레|밀대|세제|표백|빨래|건조대|다리미|탈취|제거기|보풀/],
    heatsave: ["보일러·전기세 절약", /난방비|온도.{0,3}낮추|보일러|전기세|절약|절전|절수/],
    fold: ["접이·보관·케이스", /접이|폴딩|보관|수납|커버|케이스/],
    safe: ["안전·논슬립·무독", /안전|무독|BPA|식품용|스테인리스|미끄럼|논슬립/],
    glow: ["LED·밝기·조명", /밝기|조명|LED|전구|디밍|무드등|스탠드|랜턴|라이트/],
    battery: ["충전·배터리·사용시간", /충전|배터리|mAh|사용 ?시간|가동 ?시간/],
    water: ["생수·우유·음료", /생수|우유|두유|음료|주스|탄산|커피/],
    bath: ["욕실·샤워·배수", /욕실|샤워|수건|타월|욕조|변기|배수/],
    cleaner: ["청소기·세제·표백", /청소기|스팀다리미|로봇청소기|걸레|밀대|세탁|세제|표백|건조대/]
  };
  /* v26.5: 카테고리별 유동 장점 태그 — 새 13개 카테고리 키 · [id, 표시 이름] 10~12개. 매칭 규칙은 FTY_TAG_DEF[id] */
  const FTY_CAT_TAGS = {
    any: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·오래 씀"], ["quiet", "조용함"], ["easy", "관리·세척 편함"], ["portability", "간편·휴대성"], ["lowpower", "저전력·절약"], ["sturdy", "튼튼함·내구성"], ["compact", "컴팩트·수납"], ["gift", "선물·패키지"], ["mild", "무향·저자극"], ["moisture", "보습·촉촉"]],
    living_interior: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["organizer", "정리·수납"], ["cozy", "침구·포근"], ["scent", "향기·디퓨징"], ["glow", "밝기·조명"], ["fabric", "부드러움·촉감"], ["bath", "욕실·샤워"], ["compact", "컴팩트·수납"], ["fold", "접이·보관"], ["sturdy", "튼튼함·내구성"], ["gift", "선물·패키지"]],
    daily_clean: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·쟁여두기"], ["cleaner", "청소·세탁 성능"], ["cleanhome", "세척·세정"], ["hygiene", "위생·살균"], ["fresh", "산뜻·흡수"], ["easy", "관리·세척 편함"], ["lowpower", "저전력·절약"], ["battery", "배터리·충전"], ["bath", "욕실·배수"], ["gift", "선물·패키지"]],
    food: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·쟁여두기"], ["simplefood", "간편·바로 먹기"], ["water", "생수·음료"], ["healthy", "건강·영양"], ["gift", "선물·패키지"], ["easy", "간편·조리"], ["portability", "휴대·간편"], ["compact", "컴팩트·수납"]],
    kitchen: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·오래 씀"], ["gift", "선물·패키지"], ["easy", "관리·세척 편함"], ["organizer", "정리·수납"], ["hygiene", "위생·살균"], ["compact", "컴팩트·수납"], ["simplefood", "간편·바로 먹기"], ["cleanhome", "세척·관리"], ["fold", "밀폐·보관"], ["sturdy", "튼튼함·내구성"]],
    desk_office: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·오래 씀"], ["office", "필기·사무"], ["study", "학습·집중"], ["organizer", "정리·수납"], ["compact", "컴팩트·수납"], ["gift", "선물·패키지"], ["portability", "간편·휴대성"], ["usb", "호환·연결"], ["install", "설치·조립 편함"], ["glow", "밝기·조명"]],
    appliance: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["warm", "보온·따뜻함"], ["heatsave", "난방비 절약"], ["lowpower", "저전력·절약"], ["quiet", "조용함"], ["portability", "간편·휴대성"], ["compact", "컴팩트·수납"], ["battery", "배터리·충전"], ["easy", "관리·세척 편함"], ["hygiene", "위생·살균"], ["moisture", "가습·제습"]],
    beauty: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·가성비"], ["moisture", "보습·촉촉"], ["mild", "저자극·순함"], ["fresh", "산뜻·흡수"], ["tone", "미백·탄력"], ["haircare", "헤어·두피"], ["scent", "향기·퍼퓸"], ["hygiene", "위생·세정"], ["gift", "선물·패키지"], ["easy", "간편·사용"]],
    digital: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["usb", "호환·연결"], ["portability", "간편·휴대성"], ["battery", "배터리·충전"], ["study", "업무·학습"], ["organizer", "정리·거치"], ["compact", "컴팩트·수납"], ["quiet", "조용함"], ["gift", "선물·패키지"], ["sturdy", "튼튼함·내구성"], ["waterproof", "방수·내구"]],
    pet: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·쟁여두기"], ["simplefood", "간식·사료"], ["healthy", "건강·기능성"], ["petcare", "반려동물 전용"], ["compact", "컴팩트·수납"], ["hygiene", "위생·탈취"], ["fabric", "부드러움·촉감"], ["portability", "휴대·간편"], ["cozy", "패드·매트"], ["cleanhome", "탈취·세정"]],
    outdoor: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["car", "차량·캠핑"], ["portability", "간편·휴대성"], ["compact", "컴팩트·수납"], ["waterproof", "방수·방풍"], ["fold", "접이·보관"], ["battery", "배터리·충전"], ["gift", "선물·패키지"], ["bulk", "대용량·오래 씀"], ["easy", "관리·세척 편함"], ["light", "가벼움"]],
    fashion: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["warm", "보온·방한"], ["fabric", "부드러움·촉감"], ["waterproof", "방수·차단"], ["bulk", "대용량·오래 씀"], ["gift", "선물·패키지"], ["portability", "간편·휴대성"], ["compact", "컴팩트·수납"], ["light", "가벼움"], ["easy", "관리·세척 편함"], ["sportsgear", "등산·레저"]],
    sports: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["bulk", "대용량·오래 씀"], ["gift", "선물·패키지"], ["sportsgear", "운동·등산·야외"], ["safe", "그립·보호"], ["car", "차량·야외"], ["organizer", "거치·보관"], ["fresh", "쿨링·흡수"], ["compact", "접이·휴대"], ["light", "경량"], ["portability", "휴대·야외"]],
    health: [["value", "가성비"], ["review", "리뷰 검증(1만+)"], ["healthy", "건강·영양"], ["gift", "선물·패키지"], ["easy", "간편·사용"], ["warm", "온열·찜질"], ["portability", "휴대·간편"], ["bulk", "대용량·오래 씀"], ["hygiene", "위생·살균"], ["sportsgear", "운동·보호"], ["mild", "저자극·순함"], ["tone", "비타민C·눈건강"]]
  };
  function ftyProLabel(id){
    const lists = [FTY_CAT_TAGS.any];
    for(const k in FTY_CAT_TAGS){ if(k !== "any") lists.push(FTY_CAT_TAGS[k]); }
    for(const arr of lists){ for(let i = 0; i < arr.length; i++){ if(arr[i][0] === id) return arr[i][1] || id; } }
    const def = FTY_TAG_DEF[id];
    return def ? def[0] : id;
  }
  const FTY_BUDGET_LABEL = {
    b1: "1만 원 이하", b3: "1~3만 원", b5: "3~5만 원", b10: "5~10만 원", b30: "10~30만 원", b30p: "30만 원 이상", any: "예산 전체",
    low3: "3만 원 이하", mid10: "3~10만 원", high10: "10만 원 이상"
  };
  const FTY_BUDGET_OPTS = [
    ["b1", "1만 원 이하"], ["b3", "1~3만 원"], ["b5", "3~5만 원"], ["b10", "5~10만 원"],
    ["b30", "10~30만 원"], ["b30p", "30만 원 이상"]
  ];
  function ftyBudgetOk(price, key){
    if(key === "any") return true;
    if(price === null) return false;
    if(key === "b1") return price <= 10000;
    if(key === "b3") return price > 10000 && price <= 30000;
    if(key === "b5") return price > 30000 && price <= 50000;
    if(key === "b10") return price > 50000 && price <= 100000;
    if(key === "b30") return price > 100000 && price <= 300000;
    if(key === "b30p") return price > 300000;
    if(key === "low3") return price <= 30000;
    if(key === "mid10") return price > 30000 && price <= 100000;
    if(key === "high10") return price > 100000;
    return true;
  }
  let ftyState = { cat: "any", pros: [], budget: "any" };
  let ftyStep = 1;
  let ftyCatExpanded = false;

  function ftyAdCards(){ return cards.filter(c => c.dataset.kind === "ad" && c.dataset.id); }
  function ftyCatCount(key){
    const list = ftyAdCards();
    if(key === "any") return list.length;
    return list.filter(c => c.dataset.cat === key).length;
  }
  function ftyBudgetCount(key){ return ftyAdCards().filter(c => ftyBudgetOk(numAttr(c.dataset.price), key)).length; }
  /* v26.4: 유동 장점 태그 — 실제 상품 데이터(제목·fit·단위가격·tags·리뷰·가격)만으로 규칙 매칭(허위 생성 0) */
  function ftyProHit(c, key){
    if(key === "any") return true;
    if(key === "value"){
      const price = numAttr(c.dataset.price);
      const tEl = c.querySelector(".p-title"), fEl = c.querySelector(".p-fit");
      const vpos = (tEl ? tEl.textContent : "") + " " + (fEl ? fEl.textContent : "");
      return (price !== null && price <= 20000) || /가성비|실속|알뜰|저렴|1\+1/.test(vpos);
    }
    if(key === "review") return (numAttr(c.dataset.reviews) || 0) >= 10000;
    const def = FTY_TAG_DEF[key];
    if(!def || !def[1]) return true;
    const titleEl = c.querySelector(".p-title"), fitEl = c.querySelector(".p-fit"), tagEl = c.querySelector(".p-tags");
    const pos = (titleEl ? titleEl.textContent : "") + " " + (fitEl ? fitEl.textContent : "") + " " + (c.dataset.unit || "") + " " + (tagEl ? tagEl.textContent : "");
    return def[1].test(pos);
  }
  function ftyProsFor(cat){ return (FTY_CAT_TAGS && FTY_CAT_TAGS[cat]) ? FTY_CAT_TAGS[cat] : FTY_CAT_TAGS.any; }
  function ftyProCount(key, cat){
    const c0 = cat || ftyState.cat || "any";
    const list = ftyAdCards();
    return list.filter(c => (c0 === "any" || c.dataset.cat === c0) && ftyProHit(c, key)).length;
  }
  function ftyFillProCounts(){
    if(!finderTryModal) return;
    $$("[data-fty-pro-count]", finderTryModal).forEach(el => {
      const k = el.getAttribute("data-fty-pro-count");
      const def = FTY_TAG_DEF[k];
      el.textContent = (def ? def[0] + " · " : "") + commaNum(ftyProCount(k)) + "종";
    });
    updateFtyProNext();
  }
  function ftyFillCounts(){
    if(!finderTryModal) return;
    $$("[data-fty-cat-count]", finderTryModal).forEach(el => { el.textContent = commaNum(ftyCatCount(el.getAttribute("data-fty-cat-count"))) + "종"; });
    $$("[data-fty-budget-count]", finderTryModal).forEach(el => { el.textContent = commaNum(ftyBudgetCount(el.getAttribute("data-fty-budget-count"))) + "종"; });
    ftyFillProCounts();
  }
  function updateFtyProNext(){
    const btn = $("#ftyProNext", finderTryModal);
    if(!btn) return;
    const n = ftyState.pros.length;
    btn.textContent = n ? (n + "개 선택 · 다음 →") : "다음 →";
    btn.classList.toggle("is-on", n > 0);
  }
  function syncFtyCatMore(){
    if(!finderTryModal) return;
    $$("[data-fty-cat-more]", finderTryModal).forEach(el => { el.hidden = !ftyCatExpanded; });
    const btn = $("#ftyCatMore", finderTryModal);
    if(btn){
      btn.setAttribute("aria-expanded", ftyCatExpanded ? "true" : "false");
      btn.innerHTML = ftyCatExpanded
        ? '카테고리 접기 <span aria-hidden="true">▴</span>'
        : '다른 카테고리 더 보기 (' + FTY_CAT_MORE.length + '개) <span aria-hidden="true">▾</span>';
    }
  }
  /* v26.4: 2/3 원하는 장점 — 선택한 카테고리에 맞춰 태그가 자동 교체(8~12개) + 토글 멀티 셀렉트 */
  function buildFtyProGrid(){
    const grid = $("#ftyProGrid", finderTryModal);
    if(!grid) return;
    const list = ftyProsFor(ftyState.cat);
    grid.innerHTML = list.map(o => {
      const id = o[0], label = o[1] || (FTY_TAG_DEF[id] ? FTY_TAG_DEF[id][0] : id);
      const on = ftyState.pros.indexOf(id) >= 0;
      return '<button class="fty-opt fty-pro-opt" type="button" data-fty-pro="' + id + '" aria-pressed="' + (on ? "true" : "false") + '">'
        + '<span class="fty-pro-check" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg></span>'
        + '<span class="fty-opt-name">' + esc(label) + '</span>'
        + '<span class="fty-opt-sub" data-fty-pro-count="' + id + '"></span></button>';
    }).join("");
    ftyFillProCounts();
  }
  /* v26.5: 단계 마크업은 JS 생성(index.html 슬림 유지) — 1/3 어디에(새 13개 카테고리) → 2/3 원하는 장점(멀티) → 3/3 예산 7구간 → 결과 */
  function buildFtySteps(){
    const body = $("#ftyBody");
    if(!body) return;
    const catOpt = (key, more) => '<button class="fty-opt fty-cat-opt" type="button" data-fty-cat="' + key + '" aria-pressed="false"' + (more ? ' data-fty-cat-more hidden' : '') + '>'
      + '<span class="fty-opt-ico" aria-hidden="true">' + (CAT_ICON[key] || "") + '</span>'
      + '<span class="fty-cat-txt"><span class="fty-opt-name">' + esc(FTY_CAT_SHORT[key] || key) + '</span><span class="fty-opt-sub" data-fty-cat-count="' + key + '"></span></span></button>';
    body.innerHTML =
      '<section class="fty-step active" data-fty-step="1" aria-label="1단계 어디에 쓰세요?">'
      + '<div class="fty-stephead"><span class="fty-num">1/3</span><h3 class="fty-q">어디에 쓰세요?</h3></div>'
      + '<p class="fty-hint">하나만 누르면 바로 다음으로 넘어가요.</p>'
      + '<div class="fty-opts" role="group" aria-label="어디에 쓰세요?">'
      + '<button class="fty-opt fty-opt-wide fty-any-opt" type="button" data-fty-cat="any" aria-pressed="false"><span class="fty-opt-name">\u2728 전체 상관없어요</span><span class="fty-opt-sub" data-fty-cat-count="any"></span></button>'
      + FTY_CAT_TOP.map(k => catOpt(k, false)).join("")
      + FTY_CAT_MORE.map(k => catOpt(k, true)).join("")
      + '</div>'
      + '<button class="fty-more-btn" id="ftyCatMore" type="button" aria-expanded="false" aria-controls="ftyCatGrid">다른 카테고리 더 보기 (' + FTY_CAT_MORE.length + '개) <span aria-hidden="true">▾</span></button>'
      + '</section>'
      + '<section class="fty-step" data-fty-step="2" aria-label="2단계 어떤 장점이 제일 중요하세요?">'
      + '<div class="fty-stephead"><span class="fty-num">2/3</span><h3 class="fty-q">어떤 장점이 제일 중요하세요?</h3></div>'
      + '<p class="fty-hint">여러 개 골라도 돼요. 고른 장점을 <b>모두</b> 갖춘 상품을 먼저 찾아요.</p>'
      + '<div class="fty-opts" id="ftyProGrid" role="group" aria-label="원하는 장점 (여러 개 선택 가능)"></div>'
      + '<div class="fty-nav fty-pro-nav"><button class="fty-back" type="button" data-fty-back>← 이전</button><button class="fty-next" id="ftyProNext" type="button">다음 →</button></div>'
      + '<button class="fty-skip" id="ftyProSkip" type="button">\u2728 상관없어요 (건너뛰기)</button>'
      + '</section>'
      + '<section class="fty-step" data-fty-step="3" aria-label="3단계 예산은 얼마 정도세요?">'
      + '<div class="fty-stephead"><span class="fty-num">3/3</span><h3 class="fty-q">예산은 얼마 정도세요?</h3></div>'
      + '<p class="fty-hint">하나만 누르면 바로 추천 결과를 보여 드려요.</p>'
      + '<div class="fty-opts" role="group" aria-label="예산">'
      + FTY_BUDGET_OPTS.map(o => '<button class="fty-opt fty-budget-opt" type="button" data-fty-budget="' + o[0] + '" aria-pressed="false"><span class="fty-opt-name">' + o[1] + '</span><span class="fty-opt-sub" data-fty-budget-count="' + o[0] + '"></span></button>').join("")
      + '<button class="fty-opt fty-opt-wide fty-any-opt" type="button" data-fty-budget="any" aria-pressed="false"><span class="fty-opt-name">\u2728 상관없어요</span><span class="fty-opt-sub" data-fty-budget-count="any"></span></button>'
      + '</div>'
      + '<div class="fty-nav"><button class="fty-back" type="button" data-fty-back>← 이전</button></div>'
      + '</section>'
      + '<section class="fty-step" data-fty-step="4" aria-label="3초 맞춤 픽 추천 결과">'
      + '<div class="fty-stephead"><span class="fty-num">결과</span><h3 class="fty-q">딱 맞는 추천 TOP 3</h3><span class="fty-hint">실제 상품 데이터 기준</span></div>'
      + '<p class="fty-result-note" id="ftyResultNote" aria-live="polite"></p>'
      + '<div class="fty-results" id="ftyResults"></div>'
      + '<div class="fty-result-actions"><button class="fty-all-link" id="ftyShowAll" type="button">같은 조건으로 전체 보기 →</button><button class="fty-retry" id="ftyRetry" type="button">다시 고르기</button></div>'
      + '</section>';
    ftySteps = $$(".fty-step", body);
    syncFtyCatMore();
  }
  function syncFtyUI(){
    if(!finderTryModal) return;
    $$("[data-fty-cat]", finderTryModal).forEach(b => b.setAttribute("aria-pressed", (b.getAttribute("data-fty-cat") === ftyState.cat && ftyStep > 1) ? "true" : "false"));
    $$("[data-fty-pro]", finderTryModal).forEach(b => b.setAttribute("aria-pressed", ftyState.pros.indexOf(b.getAttribute("data-fty-pro")) >= 0 ? "true" : "false"));
    $$("[data-fty-budget]", finderTryModal).forEach(b => b.setAttribute("aria-pressed", (b.getAttribute("data-fty-budget") === ftyState.budget && ftyStep > 3) ? "true" : "false"));
    $$(".fty-seg", finderTryModal).forEach((s, i) => {
      s.classList.toggle("is-on", ftyStep === 4 || i < ftyStep);
      s.classList.toggle("is-done", ftyStep === 4 || i < ftyStep - 1);
    });
    const nav = $("#ftyStepsNav");
    if(nav){
      nav.classList.toggle("is-done", ftyStep === 4);
      nav.setAttribute("aria-valuenow", String(Math.min(ftyStep, 3)));
    }
    updateFtyProNext();
  }
  function ftyProHits(c, pros){ let n = 0; for(let i = 0; i < pros.length; i++){ if(ftyProHit(c, pros[i])) n++; } return n; }
  function ftyMatch(c, st, relax){
    const r = relax || [];
    if(r.indexOf("cat") === -1 && st.cat !== "any" && c.dataset.cat !== st.cat) return false;
    if(r.indexOf("pro") === -1 && st.pros.length && ftyProHits(c, st.pros) < st.pros.length) return false;
    if(r.indexOf("budget") === -1 && !ftyBudgetOk(numAttr(c.dataset.price), st.budget)) return false;
    return true;
  }
  function ftyRank(list, st){
    const scored = list.slice().sort((a, b) => {
      const ra = numAttr(a.dataset.reviews) || 0, rb = numAttr(b.dataset.reviews) || 0;
      if(rb !== ra) return rb - ra;
      const pa = numAttr(a.dataset.price), pb = numAttr(b.dataset.price);
      return (pa === null ? Infinity : pa) - (pb === null ? Infinity : pb);
    });
    const out = [], used = new Set();
    for(const c of scored){ if(out.length >= 3) break; if(used.has(c.dataset.cat)) continue; used.add(c.dataset.cat); out.push(c); }
    for(const c of scored){ if(out.length >= 3) break; if(out.indexOf(c) === -1) out.push(c); }
    return out;
  }
  /* v26.4: 선택한 장점을 '많이 만족하는 순' — overlap desc → 리뷰 desc → 가격 asc */
  function ftyRankOverlap(list, pros){
    return list.slice().sort((a, b) => {
      const oa = ftyProHits(a, pros), ob = ftyProHits(b, pros);
      const oa2 = pros.length ? oa : 0, ob2 = pros.length ? ob : 0;
      if(ob2 !== oa2) return ob2 - oa2;
      const ra = numAttr(a.dataset.reviews) || 0, rb = numAttr(b.dataset.reviews) || 0;
      if(rb !== ra) return rb - ra;
      const pa = numAttr(a.dataset.price), pb = numAttr(b.dataset.price);
      return (pa === null ? Infinity : pa) - (pb === null ? Infinity : pb);
    });
  }
  /* v26.2.1: 결과 큐레이션 카드 — #번호 · 실사진 · 가격 · 확인일(M/D 기준) · 장점 1줄(강조) · 아쉬운 점 1줄(보조) + 쿠팡에서 보기 / 자세히 보기 */
  function ftyCardHtml(c, i, relaxed){
    const id = c.dataset.id;
    const img = c.querySelector(".p-thumb img");
    const title = c.querySelector(".p-title");
    const priceEl = c.querySelector(".p-price");
    const chkEl = c.querySelector(".p-checked");
    const rev = numAttr(c.dataset.reviews);
    const code = c.dataset.code || "";
    const con = c.dataset.con || "";
    const cm = con.match(/^단점:\s*(.*?)\s*·\s*패스:\s*(.*)$/);
    const weak = cm ? cm[1] : con.replace(/^단점:\s*/, "");
    const fit = c.querySelector(".p-fit");
    const reason = (fit && fit.textContent.trim()) ? fit.textContent.trim() : ((ftyState.cat !== "any" ? (FTY_CAT_SHORT[ftyState.cat] || ftyState.cat) + " 카테고리 상품" : "리뷰 기준 상위 상품"));
    const dateTxt = chkEl ? chkEl.textContent.replace(/^가격·리뷰\s*/, "").trim() : "";
    const buy = c.querySelector('.btn-row a[data-store="coupang"], .btn-row a.primary, .btn-row a[href*="coupang.com"]');
    const buyHref = buy ? buy.getAttribute("href") : "";
    return '<article class="fty-card' + (relaxed ? " is-relaxed" : "") + '" data-fty-id="' + esc(id) + '">'
      + '<span class="fty-card-thumb"><img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="' + esc(img ? img.alt : "") + '" loading="lazy"><span class="fty-rank">' + (i + 1) + '</span></span>'
      + '<span class="fty-card-body">'
      + '<span class="fty-card-top">' + (code ? '<span class="fty-code">#' + esc(code) + '</span>' : '') + '<span class="fty-card-name">' + esc(title ? title.textContent : id) + '</span>' + (relaxed ? '<span class="fty-card-flag">가까운 상품</span>' : '') + '</span>'
      + '<span class="fty-card-price"><b>' + esc(priceEl ? priceEl.textContent : (c.dataset.price || "") + "원") + '</b>'
      + (rev !== null ? '<span class="fty-card-rev">리뷰 ' + commaNum(rev) + '개</span>' : "")
      + (dateTxt ? '<span class="fty-card-date">' + esc(dateTxt) + '</span>' : "") + '</span>'
      + '<span class="fty-card-line fty-reason"><b>장점</b>' + esc(reason) + '</span>'
      + '<span class="fty-card-line fty-weak"><b>아쉬운 점</b>' + esc(weak) + '</span>'
      + '<span class="fty-card-btns">'
      + (buyHref ? '<a class="fty-buy" href="' + esc(buyHref) + '" target="_blank" rel="sponsored noopener noreferrer" data-fty-buy="' + esc(id) + '">쿠팡에서 보기 →</a>' : "")
      + '<button class="fty-detail" type="button" data-fty-open="' + esc(id) + '">자세히 보기</button>'
      + '</span></span></article>';
  }
  let ftyTrkDone = false;
  function renderFtyResult(){
    if(!finderTryModal) return;
    const all = ftyAdCards();
    const st = ftyState;
    const pros = st.pros;
    const strict = all.filter(c => ftyMatch(c, st, null));
    const strictRanked = ftyRank(strict, st);
    let items = [], note = "";
    if(strict.length >= 3){
      items = strictRanked.map(c => ({ c: c, relaxed: false }));
      note = "고른 조건에 맞는 <b>" + commaNum(strict.length) + "종</b> 중 리뷰·구성 기준으로 <b>TOP 3</b>를 골랐어요.";
    } else if(pros.length){
      /* v26.4: 여러 장점 선택 — 모두 만족(AND)이 3종 미만이면 같은 카테고리·예산 안에서 많이 만족하는 순으로 완화 */
      items = strictRanked.map(c => ({ c: c, relaxed: false }));
      const have = new Set(items.map(it => it.c.dataset.id));
      const catPool = all.filter(c => (st.cat === "any" || c.dataset.cat === st.cat));
      const budPool = catPool.filter(c => ftyBudgetOk(numAttr(c.dataset.price), st.budget));
      let pool = budPool, droppedBudget = false;
      if(!pool.some(c => ftyProHits(c, pros) > 0)){ pool = catPool; droppedBudget = true; }
      const rest = ftyRankOverlap(pool.filter(c => !have.has(c.dataset.id)), pros);
      for(const c of rest){ if(items.length >= 3) break; items.push({ c: c, relaxed: true }); }
      if(!items.length){ const top = ftyRank(catPool.length ? catPool : all, st); items = top.slice(0, 3).map(c => ({ c: c, relaxed: true })); }
      if(strict.length === 0){
        note = "선택한 장점 <b>" + pros.length + "가지</b>를 모두 만족하는 상품이 없어, <b>많이 만족하는 순</b>으로 골랐어요." + (droppedBudget ? " (예산 조건도 함께 풀었어요)" : "");
      } else {
        note = "선택한 장점을 모두 만족하는 상품이 <b>" + commaNum(strict.length) + "종</b>이라, 나머지는 <b>많이 만족하는 순</b>으로 함께 골랐어요.";
      }
    } else if(strict.length === 0){
      /* v26.3(steering): 0건 막다른 길 방지 — 같은 카테고리(선택 시) 리뷰 많은 TOP 3 + 정직한 안내 1줄 */
      const pool = st.cat === "any" ? all : all.filter(c => c.dataset.cat === st.cat);
      const top = ftyRank(pool.length ? pool : all, st);
      items = top.map(c => ({ c: c, relaxed: true }));
      note = st.cat === "any"
        ? "딱 맞는 조건이 없어 리뷰 많은 3종을 보여드려요."
        : "딱 맞는 조건이 없어 같은 카테고리 리뷰 많은 3종을 보여드려요.";
    } else {
      const levels = [
        { relax: ["budget"], label: "예산 조건을 빼고" },
        { relax: ["budget", "pro"], label: "예산·장점 조건을 빼고" },
        { relax: ["budget", "pro", "cat"], label: "조건을 모두 빼고" }
      ];
      let chosen = null, pool = null;
      for(const L of levels){
        const r = all.filter(c => ftyMatch(c, st, L.relax));
        if(r.length >= 3){ chosen = L; pool = r; break; }
      }
      if(!chosen){ chosen = levels[2]; pool = all; }
      items = strictRanked.map(c => ({ c: c, relaxed: false }));
      const have = new Set(items.map(it => it.c.dataset.id));
      const rest = ftyRank(pool.filter(c => !have.has(c.dataset.id)), st);
      for(const c of rest){ if(items.length >= 3) break; items.push({ c: c, relaxed: true }); }
      note = "고른 조건에 딱 맞는 상품이 <b>" + commaNum(strict.length) + "종</b>이라 <b>" + chosen.label + "</b> 가까운 상품도 함께 골랐어요.";
    }
    const noteEl = $("#ftyResultNote");
    if(noteEl) noteEl.innerHTML = note;
    const box = $("#ftyResults");
    if(box) box.innerHTML = items.map((it, i) => ftyCardHtml(it.c, i, it.relaxed)).join("");
    const allBtn = $("#ftyShowAll");
    if(allBtn){
      if(strict.length > 0){
        allBtn.hidden = false;
        allBtn.textContent = "같은 조건으로 전체 " + commaNum(strict.length) + "종 보기 →";
      } else {
        allBtn.hidden = true;
      }
    }
    if(!ftyTrkDone){
      ftyTrkDone = true;
      hpTrk("finder_complete", {
        cat: st.cat, pro: st.pros.join("+") || "any", budget: st.budget,
        result_count: items.length, top_product_id: items[0] ? items[0].c.dataset.id : ""
      });
    }
  }
  function ftyGo(n){
    if(!finderTryModal) return;
    ftyStep = Math.max(1, Math.min(4, n));
    if(ftyStep === 2) buildFtyProGrid();
    ftySteps.forEach(s => s.classList.toggle("active", Number(s.getAttribute("data-fty-step")) === ftyStep));
    $$(".fty-bars i", finderTryModal).forEach((b, i) => b.classList.toggle("on", i < Math.min(ftyStep, 3)));
    if(ftyStep === 4) renderFtyResult();
    syncFtyUI();
    const body = finderTryModal.querySelector(".fty-body");
    if(body) body.scrollTop = 0;
  }
  function ftyReset(){
    ftyState = { cat: "any", pros: [], budget: "any" };
    ftyCatExpanded = false;
    syncFtyCatMore();
    ftyGo(1);
  }
  let ftyCountTimer = 0, ftyCountTicks = 0, ftyCountLast = -1;
  /* v26.3: 샤드 지연 로드 중에도 종수·결과가 실제 1,000종으로 따라오도록 — 열면 prefetchAll + 400ms 폴링(전 선반 로드되면 종료) */
  function ftyWatchCounts(){
    if(ftyCountTimer) return;
    ftyCountLast = ftyAdCards().length;
    ftyCountTicks = 0;
    ftyCountTimer = setInterval(() => {
      ftyCountTicks++;
      const n = ftyAdCards().length;
      const sl = window.__hpSlim;
      if(n !== ftyCountLast){
        ftyCountLast = n;
        ftyFillCounts();
        if(ftyStep === 4) renderFtyResult();
      }
      if((sl && sl.loaded && shelves.length && sl.loaded.size >= shelves.length) || ftyCountTicks > 40){ clearInterval(ftyCountTimer); ftyCountTimer = 0; }
    }, 400);
  }
  function openFinderTry(){
    if(!finderTryModal) return;
    ftyTrkDone = false;
    ftyReset();
    ftyFillCounts();
    try{ if(window.__hpSlim && window.__hpSlim.prefetchAll) window.__hpSlim.prefetchAll(); }catch(e){}
    ftyWatchCounts();
    openModal(finderTryModal);
  }
  function ftyShowAll(){
    const st = ftyState;
    closeModal(finderTryModal);
    bestMode = false; activeGroup = null; activeTab = st.cat === "any" ? "all" : st.cat; activeChip = "all";
    sitSel.clear(); passSel.clear(); budgetSel = null;
    if(st.budget !== "any") budgetSel = st.budget;
    setChipUI(); q.value = ""; sortSel.value = "recommended";
    applySort(); setNav(); applyFilter(); scrollToResults();
  }
  function initFinderTry(){
    if(!finderTryModal) return;
    buildFtySteps();
    ftyFillCounts();
    const btn = $("#tryNowBtn");
    if(btn) btn.addEventListener("click", openFinderTry);
    const heroPick = $("#heroPickBtn");
    if(heroPick) heroPick.addEventListener("click", openFinderTry);
    finderTryModal.addEventListener("click", e => {
      const seg = e.target.closest("[data-fty-seg]");
      if(seg){ const n = Number(seg.getAttribute("data-fty-seg")); if(n && n < ftyStep) ftyGo(n); return; }
      if(e.target.closest("#ftyCatMore")){ ftyCatExpanded = !ftyCatExpanded; syncFtyCatMore(); return; }
      const cat = e.target.closest("[data-fty-cat]");
      if(cat){
        ftyState.cat = cat.getAttribute("data-fty-cat");
        /* 카테고리가 바뀌면 그 카테고리 목록에 없는 장점 선택은 정리 */
        const allowed = ftyProsFor(ftyState.cat).map(o => o[0]);
        ftyState.pros = ftyState.pros.filter(id => allowed.indexOf(id) >= 0);
        ftyGo(2); return;
      }
      const pro = e.target.closest("[data-fty-pro]");
      if(pro){
        const id = pro.getAttribute("data-fty-pro");
        const at = ftyState.pros.indexOf(id);
        if(at >= 0) ftyState.pros.splice(at, 1); else ftyState.pros.push(id);
        pro.setAttribute("aria-pressed", at >= 0 ? "false" : "true");
        updateFtyProNext();
        return;
      }
      if(e.target.closest("#ftyProNext")){ ftyGo(3); return; }
      if(e.target.closest("#ftyProSkip")){ ftyState.pros = []; ftyGo(3); return; }
      const bud = e.target.closest("[data-fty-budget]");
      if(bud){ ftyState.budget = bud.getAttribute("data-fty-budget"); ftyGo(4); return; }
      if(e.target.closest("[data-fty-back]")){ ftyGo(Math.max(1, ftyStep - 1)); return; }
      if(e.target.closest("#ftyRetry")){ ftyReset(); return; }
      if(e.target.closest("#ftyShowAll")){ ftyShowAll(); return; }
      const open = e.target.closest("[data-fty-open]");
      if(open){
        const fid = open.getAttribute("data-fty-open");
        closeModal(finderTryModal);
        openDetail(fid);
        return;
      }
    });
  }

  /* ============ v26.5: 딱 맞게 고르기 (#smartFilterSheet) — 3탭 스마트 필터 시트 ============
     · 3초 맞춤 픽(3단계 추천 TOP 3)과 역할 분리: 직접 조합해 N개 전체 목록을 보는 프로 필터
     · 탭 1 카테고리(새 13개 + 전체 · 실시간 건수) · 탭 2 장점·제외(FTY_CAT_TAGS 공유 · 제외 5종)
       탭 3 가격·혜택(가격 6구간 · 쿠팡+토스 비교 · 할인 확인 · 리뷰 1만+ · 정렬 4종)
     · 상단 선택 요약 바(× 제거 칩) · 하단 고정 바(↺ 초기화 + N개 상품 바로 보기 → · 0건이면 1개 빼고 보기) */
  const smartFilterSheet = $("#smartFilterSheet");
  const SF_EXCL_OPTS = [["consumables", "소모품·유지비"], ["space", "공간 큼"], ["noise", "소음"], ["app", "앱 필수"], ["clean", "세척 번거로움"]];
  const SF_EXCL_LABEL = { consumables: "소모품·유지비", space: "공간 큼", noise: "소음", app: "앱 필수", clean: "세척 번거로움" };
  const SF_FLAG_OPTS = [["toss", "쿠팡+토스 비교", "두 곳 가격을 나란히 비교할 수 있는 상품만"], ["deal", "할인 확인", "가격 기록에서 실제로 내려간 상품만"], ["rev", "리뷰 1만+", "리뷰가 1만 개 이상인 상품만"]];
  let sfsDraft = { cat: "all", pros: [], excl: [], price: "all", toss: false, deal: false, rev: false, sort: "recommended" };
  let sfsTab = "cat";
  let sfsPanelBuilt = false;
  function sfsOpen(){ return !!(smartFilterSheet && smartFilterSheet.classList.contains("open")); }
  function sfsDefaultDraft(){ return { cat: "all", pros: [], excl: [], price: "all", toss: false, deal: false, rev: false, sort: "recommended" }; }
  function sfsLoadFromApplied(){
    const curTab = (activeTab !== "home" && activeTab !== "all" && activeTab !== "saved" && activeTab !== "info") ? activeTab : "all";
    sfsDraft = {
      cat: curTab, pros: sfPros.slice(), excl: Array.from(passSel), price: sfPrice,
      toss: sfToss, deal: sfDeal, rev: sfRev, sort: (sortSel && sortSel.value) || "recommended"
    };
  }
  function sfsMatch(c, d, skip){
    if(c.dataset.kind !== "ad") return false;
    if(skip !== "cat" && d.cat !== "all" && c.dataset.cat !== d.cat) return false;
    if(skip !== "excl" && d.excl.length){
      const pts = (c.dataset.pass || "").split(",").filter(Boolean);
      if(pts.some(t => d.excl.indexOf(t) >= 0)) return false;
      for(let i = 0; i < d.excl.length; i++){ if(passTextHit(c, d.excl[i])) return false; }
    }
    if(skip !== "pros" && d.pros.length){
      for(let i = 0; i < d.pros.length; i++){ if(!ftyProHit(c, d.pros[i])) return false; }
    }
    if(skip !== "price" && !sfPriceOk(numAttr(c.dataset.price), d.price)) return false;
    if(skip !== "toss" && d.toss && !qsHasToss(c)) return false;
    if(skip !== "deal" && d.deal && !dealDrops.has(c.dataset.id)) return false;
    if(skip !== "rev" && d.rev){ const r = numAttr(c.dataset.reviews); if(r === null || r < 10000) return false; }
    return true;
  }
  function sfsCount(d, skip, ads){
    const list = ads || adCards();
    let n = 0;
    for(let i = 0; i < list.length; i++){ if(sfsMatch(list[i], d, skip)) n++; }
    return n;
  }
  function sfsDraftWithout(kind, val){
    const d = Object.assign({}, sfsDraft, { pros: sfsDraft.pros.slice(), excl: sfsDraft.excl.slice() });
    if(kind === "cat") d.cat = "all";
    else if(kind === "pro") d.pros = d.pros.filter(x => x !== val);
    else if(kind === "excl") d.excl = d.excl.filter(x => x !== val);
    else if(kind === "price") d.price = "all";
    else if(kind === "toss") d.toss = false;
    else if(kind === "deal") d.deal = false;
    else if(kind === "rev") d.rev = false;
    else if(kind === "sort") d.sort = "recommended";
    return d;
  }
  function sfsRemoveDraft(kind, val){
    if(kind === "cat") sfsDraft.cat = "all";
    else if(kind === "pro") sfsDraft.pros = sfsDraft.pros.filter(x => x !== val);
    else if(kind === "excl") sfsDraft.excl = sfsDraft.excl.filter(x => x !== val);
    else if(kind === "price") sfsDraft.price = "all";
    else if(kind === "toss") sfsDraft.toss = false;
    else if(kind === "deal") sfsDraft.deal = false;
    else if(kind === "rev") sfsDraft.rev = false;
    else if(kind === "sort") sfsDraft.sort = "recommended";
  }
  function sfsOpt(kind, val, label, count, on, wide){
    return '<button class="sfs-opt' + (wide ? " sfs-opt-wide" : "") + '" type="button" data-sfs-' + kind + '="' + esc(val) + '" aria-pressed="' + (on ? "true" : "false") + '">'
      + '<span class="sfs-opt-name">' + esc(label) + '</span>'
      + (count === null || count === undefined ? '' : '<span class="sfs-opt-count">' + commaNum(count) + '개</span>')
      + '</button>';
  }
  function sfsBuildPanels(){
    if(sfsPanelBuilt || !smartFilterSheet) return;
    const body = $("#sfsBody", smartFilterSheet);
    if(!body) return;
    body.innerHTML =
      '<section class="sfs-panel" data-sfs-panel="cat" id="sfsPanelCat" role="tabpanel" aria-labelledby="sfsTabCat" tabindex="0">'
      + '<p class="sfs-hint">하나만 고르면 그 카테고리만, <b>전체</b>면 모든 카테고리에서 찾아요.</p>'
      + '<div class="sfs-grid sfs-grid-cat" id="sfsCatGrid" role="group" aria-label="카테고리 선택"></div></section>'
      + '<section class="sfs-panel" data-sfs-panel="pro" id="sfsPanelPro" role="tabpanel" aria-labelledby="sfsTabPro" tabindex="0" hidden>'
      + '<div class="sfs-sec"><div class="sfs-sechead"><h3>원하는 장점 <small>여러 개 선택</small></h3><span class="sfs-secnote" id="sfsProNote"></span></div>'
      + '<div class="sfs-grid" id="sfsProGrid" role="group" aria-label="원하는 장점"></div></div>'
      + '<div class="sfs-sec"><div class="sfs-sechead"><h3>싫은 건 빼기 <small>제외 필터</small></h3><span class="sfs-secnote">고르면 그 단점이 있는 상품을 빼요</span></div>'
      + '<div class="sfs-grid" id="sfsExclGrid" role="group" aria-label="싫은 건 빼기"></div></div>'
      + '</section>'
      + '<section class="sfs-panel" data-sfs-panel="price" id="sfsPanelPrice" role="tabpanel" aria-labelledby="sfsTabPrice" tabindex="0" hidden>'
      + '<div class="sfs-sec"><div class="sfs-sechead"><h3>가격대</h3><span class="sfs-secnote">하나만 골라요</span></div>'
      + '<div class="sfs-grid sfs-grid-3" id="sfsPriceGrid" role="group" aria-label="가격대"></div></div>'
      + '<div class="sfs-sec"><div class="sfs-sechead"><h3>혜택·신뢰 <small>여러 개 선택</small></h3><span class="sfs-secnote">원하는 것만 켜요</span></div>'
      + '<div class="sfs-grid" id="sfsFlagGrid" role="group" aria-label="혜택·신뢰"></div></div>'
      + '<div class="sfs-sec"><div class="sfs-sechead"><h3>정렬</h3><span class="sfs-secnote">결과 목록 순서</span></div>'
      + '<div class="sfs-grid" id="sfsSortGrid" role="group" aria-label="정렬"></div></div>'
      + '</section>';
    sfsPanelBuilt = true;
  }
  function sfsSetTab(tab){
    sfsTab = (tab === "pro" || tab === "price") ? tab : "cat";
    if(!smartFilterSheet) return;
    $$("[data-sfs-tab]", smartFilterSheet).forEach(b => {
      const on = b.getAttribute("data-sfs-tab") === sfsTab;
      b.classList.toggle("is-on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.tabIndex = on ? 0 : -1;
    });
    $$("[data-sfs-panel]", smartFilterSheet).forEach(p => { p.hidden = p.getAttribute("data-sfs-panel") !== sfsTab; });
    const body = $(".sfs-body", smartFilterSheet);
    if(body) body.scrollTop = 0;
  }
  function sfsRenderSummary(){
    const box = $("#sfsSumChips", smartFilterSheet);
    const emp = $("#sfsSumEmpty", smartFilterSheet);
    if(!box) return;
    const d = sfsDraft;
    const list = [];
    if(d.cat !== "all") list.push({ kind: "cat", val: d.cat, label: CAT_NAME[d.cat] || d.cat });
    d.pros.forEach(id => list.push({ kind: "pro", val: id, label: ftyProLabel(id) }));
    d.excl.forEach(k => list.push({ kind: "excl", val: k, label: "제외: " + (SF_EXCL_LABEL[k] || k) }));
    if(d.price !== "all") list.push({ kind: "price", val: d.price, label: SF_PRICE_LABEL[d.price] || d.price });
    if(d.toss) list.push({ kind: "toss", val: "1", label: "쿠팡+토스 비교" });
    if(d.deal) list.push({ kind: "deal", val: "1", label: "할인 확인" });
    if(d.rev) list.push({ kind: "rev", val: "1", label: "리뷰 1만+" });
    if(d.sort && d.sort !== "recommended") list.push({ kind: "sort", val: d.sort, label: "정렬: " + (SORT_LABEL[d.sort] || d.sort) });
    box.innerHTML = list.map(ch => '<button class="sfs-sumchip" type="button" data-sfs-rm="' + ch.kind + '" data-sfs-val="' + esc(ch.val || "") + '" aria-label="' + esc(ch.label + " 해제") + '">' + esc(ch.label) + ' <span class="sfs-x" aria-hidden="true">×</span></button>').join("");
    if(emp) emp.hidden = list.length > 0;
  }
  function sfsRenderPanels(){
    if(!sfsPanelBuilt) return;
    const d = sfsDraft;
    const ads = adCards();
    const catBox = $("#sfsCatGrid", smartFilterSheet);
    if(catBox){
      let h = sfsOpt("cat", "all", "전체 카테고리", sfsCount(d, "cat", ads), d.cat === "all", true);
      CATS.forEach(c => {
        const cnt = ads.filter(cd => cd.dataset.cat === c.key && sfsMatch(cd, d, "cat")).length;
        h += sfsOpt("cat", c.key, c.name, cnt, d.cat === c.key);
      });
      catBox.innerHTML = h;
    }
    const proBox = $("#sfsProGrid", smartFilterSheet);
    if(proBox){
      const list = ftyProsFor(d.cat);
      const pn = $("#sfsProNote", smartFilterSheet);
      if(pn) pn.textContent = d.cat === "all" ? "전체 기준" : (CAT_NAME[d.cat] || d.cat) + " 기준";
      proBox.innerHTML = list.map(o => {
        const id = o[0];
        const cnt = ads.filter(cd => sfsMatch(cd, d, "pros") && ftyProHit(cd, id)).length;
        return sfsOpt("pro", id, o[1], cnt, d.pros.indexOf(id) >= 0);
      }).join("");
    }
    const exclBox = $("#sfsExclGrid", smartFilterSheet);
    if(exclBox){
      exclBox.innerHTML = SF_EXCL_OPTS.map(o => {
        const k = o[0];
        const cnt = ads.filter(cd => {
          if(!sfsMatch(cd, d, "excl")) return false;
          return (cd.dataset.pass || "").split(",").indexOf(k) >= 0 || passTextHit(cd, k);
        }).length;
        return sfsOpt("excl", k, o[1], cnt, d.excl.indexOf(k) >= 0);
      }).join("");
    }
    const priceBox = $("#sfsPriceGrid", smartFilterSheet);
    if(priceBox){
      priceBox.innerHTML = SF_PRICE_OPTS.map(o => sfsOpt("price", o[0], o[1], sfsCount(Object.assign({}, d, { price: o[0] }), null, ads), d.price === o[0])).join("");
    }
    const flagBox = $("#sfsFlagGrid", smartFilterSheet);
    if(flagBox){
      flagBox.innerHTML = SF_FLAG_OPTS.map(o => {
        const k = o[0];
        const obj = Object.assign({}, d); obj[k] = true;
        return sfsOpt("flag", k, o[1], sfsCount(obj, null, ads), !!d[k]);
      }).join("");
    }
    const sortBox = $("#sfsSortGrid", smartFilterSheet);
    if(sortBox){
      sortBox.innerHTML = SF_SORT_OPTS.map(o => sfsOpt("sort", o[0], o[1], null, d.sort === o[0])).join("");
    }
  }
  function sfsRelaxCandidates(d){
    const cands = [];
    if(d.cat !== "all") cands.push({ kind: "cat", val: d.cat, label: CAT_NAME[d.cat] || d.cat });
    d.pros.forEach(id => cands.push({ kind: "pro", val: id, label: ftyProLabel(id) }));
    d.excl.forEach(k => cands.push({ kind: "excl", val: k, label: "제외 " + (SF_EXCL_LABEL[k] || k) }));
    if(d.price !== "all") cands.push({ kind: "price", val: d.price, label: SF_PRICE_LABEL[d.price] || d.price });
    if(d.toss) cands.push({ kind: "toss", val: "1", label: "쿠팡+토스 비교" });
    if(d.deal) cands.push({ kind: "deal", val: "1", label: "할인 확인" });
    if(d.rev) cands.push({ kind: "rev", val: "1", label: "리뷰 1만+" });
    return cands;
  }
  function sfsDraftWithoutMany(list){
    const d = Object.assign({}, sfsDraft, { pros: sfsDraft.pros.slice(), excl: sfsDraft.excl.slice() });
    list.forEach(c => {
      if(c.kind === "cat") d.cat = "all";
      else if(c.kind === "pro") d.pros = d.pros.filter(x => x !== c.val);
      else if(c.kind === "excl") d.excl = d.excl.filter(x => x !== c.val);
      else if(c.kind === "price") d.price = "all";
      else if(c.kind === "toss") d.toss = false;
      else if(c.kind === "deal") d.deal = false;
      else if(c.kind === "rev") d.rev = false;
    });
    return d;
  }
  /* v26.5: 0건이면 가장 가까운 완화 — 1개 빼기 → 안 되면 2개 → 3개 조합까지 찾아 결과가 생기는 최소 조합 */
  function sfsBestRelax(){
    const ads = adCards();
    const cands = sfsRelaxCandidates(sfsDraft);
    const n = cands.length;
    if(!n) return null;
    for(let k = 1; k <= Math.min(3, n); k++){
      let best = null;
      const idx = [];
      const walk = (start, depth) => {
        if(depth === k){
          const pick = idx.map(i => cands[i]);
          const cnt = sfsCount(sfsDraftWithoutMany(pick), null, ads);
          if(cnt > 0 && (!best || cnt > best.count)) best = { items: pick, count: cnt };
          return;
        }
        for(let i = start; i < n; i++){ idx.push(i); walk(i + 1, depth + 1); idx.pop(); }
      };
      walk(0, 0);
      if(best) return best;
    }
    return null;
  }
  function sfsFooter(){
    const ads = adCards();
    const n = sfsCount(sfsDraft, null, ads);
    const apply = $("#sfsApply", smartFilterSheet), relax = $("#sfsRelax", smartFilterSheet);
    if(apply){
      if(n > 0){ apply.hidden = false; apply.disabled = false; apply.textContent = commaNum(n) + "개 상품 바로 보기 →"; }
      else { apply.hidden = true; apply.disabled = true; }
    }
    const foot = relax ? relax.parentElement : null;
    if(foot) foot.classList.toggle("is-relax", n === 0);
    if(relax){
      if(n === 0){
        const best = sfsBestRelax();
        if(best){
          relax.hidden = false;
          relax.textContent = best.items.map(it => "「" + it.label + "」").join(", ") + " 빼고 보기 (" + commaNum(best.count) + "개)";
          relax.setAttribute("data-sfs-relax", JSON.stringify(best.items.map(it => it.kind + "|" + it.val)));
        }
        else { relax.hidden = true; }
      } else { relax.hidden = true; }
    }
    const tot = $("#sfsCount", smartFilterSheet);
    if(tot) tot.textContent = commaNum(ads.length);
  }
  function renderSfsAll(){
    if(!smartFilterSheet) return;
    sfsRenderSummary();
    sfsRenderPanels();
    sfsFooter();
  }
  function sfsRefresh(){ if(sfsOpen()) renderSfsAll(); }
  function sfsOnCatalogChange(){ if(sfsOpen()) renderSfsAll(); }
  function openSmartFilter(){
    if(!smartFilterSheet) return;
    sfsBuildPanels();
    sfsLoadFromApplied();
    sfsSetTab(sfsTab);
    renderSfsAll();
    try{ if(window.__hpSlim && window.__hpSlim.prefetchAll) window.__hpSlim.prefetchAll(); }catch(e){}
    if(dealDrops.size === 0) warmDealData();
    openModal(smartFilterSheet);
    const body = $(".sfs-body", smartFilterSheet);
    if(body) body.scrollTop = 0;
  }
  function sfsApply(){
    const d = sfsDraft;
    bestMode = false; activeGroup = null;
    activeTab = d.cat === "all" ? "all" : d.cat;
    activeChip = "all";
    sfPros = d.pros.slice(); sfPrice = d.price; sfToss = d.toss; sfDeal = d.deal; sfRev = d.rev;
    sitSel.clear(); passSel.clear(); budgetSel = null;
    d.excl.forEach(x => passSel.add(x));
    q.value = "";
    sortSel.value = d.sort || "recommended";
    closeModal(smartFilterSheet);
    setChipUI(); applySort(); setNav(); applyFilter(); scrollToResults();
    hpTrk("smart_filter_apply", { cat: d.cat, pros: d.pros.join("+") || "none", excl: d.excl.join("+") || "none",
      price: d.price, toss: d.toss ? 1 : 0, deal: d.deal ? 1 : 0, rev: d.rev ? 1 : 0, sort: d.sort });
  }
  function initSmartFilter(){
    if(!smartFilterSheet) return;
    /* v26.9 접근성: WAI-ARIA 탭 키보드 순환(←/→/Home/End) — 비활성 탭 tabindex=-1이라 키보드로 도달 가능하게 */
    const sfsTablist = $(".sfs-tabs", smartFilterSheet);
    if(sfsTablist) sfsTablist.addEventListener("keydown", e => {
      const cur = e.target.closest("[data-sfs-tab]");
      if(!cur) return;
      const tabs = $$("[data-sfs-tab]", sfsTablist);
      const i = tabs.indexOf(cur);
      let n = -1;
      if(e.key === "ArrowRight") n = (i + 1) % tabs.length;
      else if(e.key === "ArrowLeft") n = (i - 1 + tabs.length) % tabs.length;
      else if(e.key === "Home") n = 0;
      else if(e.key === "End") n = tabs.length - 1;
      if(n < 0) return;
      e.preventDefault();
      sfsSetTab(tabs[n].getAttribute("data-sfs-tab"));
      tabs[n].focus();
    });
    smartFilterSheet.addEventListener("click", e => {
      const tab = e.target.closest("[data-sfs-tab]");
      if(tab){ sfsSetTab(tab.getAttribute("data-sfs-tab")); return; }
      const cat = e.target.closest("[data-sfs-cat]");
      if(cat){
        const key = cat.getAttribute("data-sfs-cat");
        sfsDraft.cat = key;
        /* 카테고리를 바꾸면 그 카테고리 목록에 없는 장점 선택은 정리 */
        const allowed = ftyProsFor(key).map(o => o[0]);
        sfsDraft.pros = sfsDraft.pros.filter(id => allowed.indexOf(id) >= 0);
        renderSfsAll(); return;
      }
      const pro = e.target.closest("[data-sfs-pro]");
      if(pro){
        const id = pro.getAttribute("data-sfs-pro");
        const at = sfsDraft.pros.indexOf(id);
        if(at >= 0) sfsDraft.pros.splice(at, 1); else sfsDraft.pros.push(id);
        renderSfsAll(); return;
      }
      const ex = e.target.closest("[data-sfs-excl]");
      if(ex){
        const k = ex.getAttribute("data-sfs-excl");
        const at = sfsDraft.excl.indexOf(k);
        if(at >= 0) sfsDraft.excl.splice(at, 1); else sfsDraft.excl.push(k);
        renderSfsAll(); return;
      }
      const pr = e.target.closest("[data-sfs-price]");
      if(pr){ sfsDraft.price = pr.getAttribute("data-sfs-price"); renderSfsAll(); return; }
      const fl = e.target.closest("[data-sfs-flag]");
      if(fl){
        const k = fl.getAttribute("data-sfs-flag");
        if(k === "toss" || k === "deal" || k === "rev"){ sfsDraft[k] = !sfsDraft[k]; renderSfsAll(); }
        return;
      }
      const so = e.target.closest("[data-sfs-sort]");
      if(so){ sfsDraft.sort = so.getAttribute("data-sfs-sort") || "recommended"; renderSfsAll(); return; }
      const rm = e.target.closest("[data-sfs-rm]");
      if(rm){ sfsRemoveDraft(rm.getAttribute("data-sfs-rm"), rm.getAttribute("data-sfs-val")); renderSfsAll(); return; }
      if(e.target.closest("#sfsReset")){ sfsDraft = sfsDefaultDraft(); renderSfsAll(); return; }
      if(e.target.closest("#sfsApply")){ if(!e.target.closest("#sfsApply").hidden) sfsApply(); return; }
      const rlx = e.target.closest("#sfsRelax");
      if(rlx){
        let items = [];
        try { items = JSON.parse(rlx.getAttribute("data-sfs-relax") || "[]"); } catch(err){ items = []; }
        if(items.length){
          items.forEach(raw => { const cut = raw.indexOf("|"); if(cut > 0) sfsRemoveDraft(raw.slice(0, cut), raw.slice(cut + 1)); });
          sfsApply();
        }
        return;
      }
    });
  }
  window.hpSmartFilter = { open: openSmartFilter, apply: sfsApply, count: () => sfsCount(sfsDraft, null),
                           state: () => ({ draft: JSON.parse(JSON.stringify(sfsDraft)), tab: sfsTab }),
                           setDraft: (patch) => { Object.assign(sfsDraft, patch || {}); renderSfsAll(); },
                           relax: sfsBestRelax, refresh: sfsRefresh };


  /* ============ v25/v26.2: 글꼴 크기 3단계 — 기본(base) · 크게(lg · html.font-lg) · 아주 크게(xl · html.font-xl) ============ */
  const FONT_KEY = "hp_font_scale";
  const FONT_LABEL = { base: "보통", lg: "크게", xl: "아주 크게" };
  function isFontLg(){ return document.documentElement.classList.contains("font-lg"); }
  function syncFontUI(){
    const fs = stylePrefs().font;
    const lg = fs !== "base";
    const hb = $("#headerFontBtn");
    if(hb){
      hb.setAttribute("aria-pressed", lg ? "true" : "false");
      hb.setAttribute("aria-label", lg ? "화면 글자 크기 기본으로 돌리기" : "화면 글자 크기 크게 보기 켜기");
      hb.setAttribute("title", lg ? "기본 글씨로 돌아가기" : "글씨가 작다면 여기를 한 번만 누르세요");
      const a = hb.querySelector(".hf-a"), l = hb.querySelector(".hf-label");
      if(a) a.textContent = lg ? "가+" : "가";
      if(l) l.textContent = lg ? "크게 보는 중" : "글자 크게";
    }
    $$("[data-font-set]").forEach(b => {
      const on = b.getAttribute("data-font-set") === fs;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    $$("[data-tsp-font]").forEach(b => {
      const on = b.getAttribute("data-tsp-font") === fs;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function setFontScale(mode, persist){
    let v = "base";
    if(mode === true || mode === "lg") v = "lg";
    else if(mode === "xl") v = "xl";
    if(v === "base") document.documentElement.classList.remove("font-lg"); else document.documentElement.classList.add("font-lg");
    document.documentElement.classList.toggle("font-xl", v === "xl");
    document.documentElement.setAttribute("data-font-scale", v);
    if(persist !== false) store.set(FONT_KEY, v);
    syncFontUI();
    if(persist !== false) showToast(v === "xl" ? "아주 큰 글씨로 바꿨어요" : v === "lg" ? "큰 글씨로 바꿨어요" : "기본 글씨로 돌아왔어요");
  }
  function toggleFontScale(){ setFontScale(stylePrefs().font === "base" ? "lg" : "base"); }
  function initFontScale(){
    setFontScale(stylePrefs().font, false);
    const hb = $("#headerFontBtn");
    if(hb) hb.addEventListener("click", toggleFontScale);
    $$("[data-font-set]").forEach(b => b.addEventListener("click", () => {
      const v = b.getAttribute("data-font-set");
      if(v !== stylePrefs().font) setFontScale(v);
    }));
  }

  /* ============ v25: 1개 값 계산기 (#unitCalcModal) — 단위가격 자동 파싱 + 1회/1일 사용량 ============ */
  const ucModal = $("#unitCalcModal");
  const UC_UNITS = ["개", "매", "장", "롤", "g", "ml", "m"];
  let ucBound = false;
  let ucParsedData = null;

  function ucWon(n){ return Math.round(Number(n) || 0).toLocaleString("ko-KR") + "원"; }
  function ucNum(v){ const n = parseFloat(String(v == null ? "" : v).replace(/,/g, "")); return Number.isFinite(n) ? n : null; }
  function ucQtyFmt(qty, unit){
    const n = Number(qty) || 0;
    const s = (Math.abs(n - Math.round(n)) < 0.005 ? Math.round(n) : Math.round(n * 10) / 10).toLocaleString("ko-KR");
    return s + (unit === "g" || unit === "ml" || unit === "m" ? " " + unit : unit);
  }
  /* 상품 이름에서 총량·개수·단위 자동 파싱: "2kg, 5개" → 10,000g / 5개 · "111g × 96개" → 10,656g / 96개 · "150ml×24" → 3,600ml / 24개 */
  function ucParseName(name){
    const text = String(name || "").replace(/,/g, " ");
    const measures = [];
    const counts = [];
    let mm;
    const mre = /(\d+(?:\.\d+)?)\s*(kg|g|ml|mL|L|l|m)(?![a-zA-Z가-힣])/g;
    while((mm = mre.exec(text))){
      const low = mm[2].toLowerCase();
      const baseU = low === "kg" ? "g" : (low === "l" ? "ml" : low);
      const factor = (low === "kg" || low === "l") ? 1000 : 1;
      measures.push({ v: parseFloat(mm[1]) * factor, u: baseU });
    }
    let cm;
    const cre = /(\d+(?:\.\d+)?)\s*(개입|개|매|장|롤|입|정|포|병|캔|팩|봉|통|켤레|세트|박스)(?![가-힣a-zA-Z])/g;
    while((cm = cre.exec(text))){
      counts.push({ v: parseFloat(cm[1]), u: cm[2] === "개입" ? "개" : cm[2] });
    }
    if(!counts.length){
      const xre = /[×xX]\s*(\d+(?:\.\d+)?)(?![가-힣a-zA-Z%])/g;
      let xm;
      while((xm = xre.exec(text))) counts.push({ v: parseFloat(xm[1]), u: "개" });
    }
    const countN = counts.length ? counts.reduce((a, b) => a * b.v, 1) : null;
    if(measures.length){
      const msum = measures.reduce((a, b) => a + b.v, 0);
      const unit = measures[0].u;
      if(countN && countN > 0) return { qty: msum * countN, unit: unit, count: countN, hasMeasure: true };
      return { qty: msum, unit: unit, count: null, hasMeasure: true };
    }
    if(counts.length){
      const unit = counts[0].u;
      return { qty: countN, unit: unit, count: countN, hasMeasure: false };
    }
    return { qty: null, unit: "개", count: null, hasMeasure: false };
  }
  /* 단위가격 문구 자동 파싱: "100g당 약 288원 · 1매당 약 334원" */
  function ucParseUnitPrice(text){
    const out = [];
    const re = /(\d+(?:\.\d+)?)\s*(kg|g|ml|mL|L|l|m|매|개|장|롤|정|입)\s*당\s*(?:약\s*)?([\d,]+)\s*원/g;
    let m;
    while((m = re.exec(String(text || "")))) out.push({ raw: m[0].trim(), basis: parseFloat(m[1]), unit: m[2], price: ucNum(m[3]) });
    return out;
  }
  function ucAdList(){ return cards.filter(c => c.dataset.kind === "ad" && c.dataset.id); }
  function ucFillSelect(filter, keep){
    const sel = $("#ucProductSel");
    if(!sel) return;
    const q = String(filter || "").trim().toLowerCase();
    const cur = (keep !== undefined && keep !== null) ? keep : sel.value;
    const list = ucAdList().filter(c => {
      if(!q) return true;
      const t = c.querySelector(".p-title");
      return ((t ? t.textContent : "") + " " + (c.dataset.search || "")).toLowerCase().indexOf(q) !== -1;
    });
    let html = '<option value="">직접 입력하기</option>';
    list.slice(0, 400).forEach(c => {
      const t = c.querySelector(".p-title");
      const title = t ? t.textContent.trim() : c.dataset.id;
      const pr = numAttr(c.dataset.price);
      html += '<option value="' + esc(c.dataset.id) + '">' + esc(title) + (pr !== null ? " · " + ucWon(pr) : "") + '</option>';
    });
    sel.innerHTML = html;
    if(cur && cardById.has(cur)){
      if(!Array.prototype.some.call(sel.options, o => o.value === cur)){
        const cc = cardById.get(cur), tt = cc.querySelector(".p-title");
        const o = document.createElement("option");
        o.value = cur; o.textContent = tt ? tt.textContent.trim() : cur;
        sel.appendChild(o);
      }
      sel.value = cur;
    }
  }
  function ucRefreshCatalog(){
    const sel = $("#ucProductSel");
    if(!sel) return;
    const ads = ucAdList().length;
    if(sel.options.length < Math.min(ads, 400) + 1){
      const f = $("#ucProdSearch");
      ucFillSelect(f ? f.value : "", sel.value);
    }
  }
  function ucSetUnitOption(unit){
    const sel = $("#ucUnit");
    if(!sel) return;
    if(UC_UNITS.indexOf(unit) === -1){
      const o = document.createElement("option"); o.value = unit; o.textContent = unit; sel.appendChild(o);
    }
    sel.value = unit;
  }
  function ucApplyProduct(id){
    const c = cardById.get(id);
    if(!c){ ucParsedData = null; return; }
    const t = c.querySelector(".p-title");
    const title = t ? t.textContent.trim() : "";
    const uEl = c.querySelector(".p-unit");
    const unitTxt = uEl ? uEl.textContent.trim() : "";
    const price = numAttr(c.dataset.price);
    const parsed = ucParseName(title + " " + unitTxt.split("·")[0]);
    const totalEl = $("#ucTotal"), qtyEl = $("#ucQty"), dailyEl = $("#ucDaily");
    if(totalEl && price !== null) totalEl.value = String(price);
    if(qtyEl){
      if(parsed.qty) qtyEl.value = String(Math.round(parsed.qty * 100) / 100);
      else qtyEl.value = "";
    }
    ucSetUnitOption(parsed.unit || "개");
    ucParsedData = { title: title, unitPrice: unitTxt, total: price, parsed: parsed };
    const note = $("#ucUnitNote");
    if(note) note.textContent = "‘" + title + "’ 기준으로 총량을 자동으로 읽었어요. 이름·단위가격 문구에서 읽은 값이에요. 다르면 직접 고쳐 주세요.";
    if(dailyEl && !dailyEl.value) dailyEl.value = "";
    ucCompute();
  }
  function ucCompute(){
    const totalEl = $("#ucTotal"), qtyEl = $("#ucQty"), unitEl = $("#ucUnit"), dailyEl = $("#ucDaily");
    const total = ucNum(totalEl && totalEl.value);
    const qty = ucNum(qtyEl && qtyEl.value);
    const unit = unitEl ? unitEl.value : "개";
    const daily = ucNum(dailyEl && dailyEl.value);
    const per = $("#ucPer"), sub = $("#ucPerSub"), parsedBox = $("#ucParsed");
    if(!(total > 0) || !(qty > 0)){
      if(per) per.textContent = "전체 금액과 총 수량을 넣고 눌러 보세요";
      if(sub) sub.textContent = "";
      if(parsedBox) parsedBox.hidden = true;
      return;
    }
    const perUnit = total / qty;
    let headline;
    if(unit === "g" || unit === "ml"){
      const basis = perUnit * 100;
      headline = "100" + unit + "당 약 " + Math.round(basis).toLocaleString("ko-KR") + "원이에요";
    } else if(unit === "m"){
      headline = "1m당 약 " + Math.round(perUnit).toLocaleString("ko-KR") + "원이에요";
    } else {
      const v = perUnit >= 100 ? Math.round(perUnit) : Math.round(perUnit * 10) / 10;
      headline = "1" + unit + "당 약 " + v.toLocaleString("ko-KR") + "원이에요";
    }
    const parts = ["총 " + ucQtyFmt(qty, unit) + " · " + ucWon(total)];
    const pd = ucParsedData && ucParsedData.parsed;
    if(pd && pd.count && pd.count > 1 && (unit === "g" || unit === "ml" || unit === "m")){
      parts.push("1개(" + ucQtyFmt(qty / pd.count, unit) + ")당 약 " + ucWon(total / pd.count));
    }
    if(daily > 0){
      const days = qty / daily;
      const month = perUnit * daily * 30;
      parts.push("지금 쓰시는 양이면 약 " + ucQtyFmt(days, "일").replace(/일$/, "일") + " 동안 쓸 수 있어요");
      parts.push("한 달이면 약 " + ucWon(month));
    }
    if(per) per.textContent = headline;
    if(sub) sub.textContent = parts.join(" · ");
    if(parsedBox){
      const up = ucParsedData && ucParsedData.unitPrice ? ucParsedData.unitPrice : "";
      const list = ucParseUnitPrice(up);
      const own = ucParseUnitPrice(headline);
      if(list.length || own.length){
        parsedBox.hidden = false;
        let t = "";
        if(list.length) t += "하루픽 표기 단위가격: " + list.map(x => x.raw).join(" · ");
        if(own.length) t += (t ? " | " : "") + "계산 결과: " + own.map(x => x.raw).join(" · ");
        parsedBox.textContent = t;
      } else {
        parsedBox.hidden = true;
      }
    }
  }
  function ucResetForm(){
    ["#ucTotal", "#ucQty", "#ucDaily"].forEach(s => { const el = $(s); if(el) el.value = ""; });
    const note = $("#ucUnitNote");
    if(note) note.textContent = "상품을 고르면 이름과 단위가격에서 총량을 자동으로 읽어요. 하루 사용량을 넣으면 며칠 쓰는지도 알려 드려요.";
    const sel = $("#ucProductSel"); if(sel) sel.value = "";
    ucParsedData = null;
    ucCompute();
  }
  function initUnitCalc(){
    if(ucBound || !ucModal) return;
    ucBound = true;
    ucFillSelect("", "");
    const sel = $("#ucProductSel");
    if(sel) sel.addEventListener("change", () => { if(sel.value) ucApplyProduct(sel.value); });
    const srch = $("#ucProdSearch");
    if(srch) srch.addEventListener("input", () => ucFillSelect(srch.value, sel ? sel.value : ""));
    const btn = $("#ucCalcBtn");
    if(btn) btn.addEventListener("click", ucCompute);
    const rst = $("#ucResetBtn");
    if(rst) rst.addEventListener("click", ucResetForm);
    ["#ucTotal", "#ucQty", "#ucUnit", "#ucDaily"].forEach(s => {
      const el = $(s); if(el) el.addEventListener("change", () => { if(el.value !== "") ucCompute(); });
    });
  }
  function openUnitCalc(id){
    if(!ucModal) return;
    if(!ucBound) initUnitCalc();
    const sel = $("#ucProductSel");
    ucRefreshCatalog();
    if(sel && id && cardById.has(id)){
      ucFillSelect("", id);
      sel.value = id;
      ucApplyProduct(id);
    } else if(sel && sel.value && cardById.has(sel.value)){
      ucApplyProduct(sel.value);
    }
    openModal(ucModal);
  }

  /* ============ v25: 리필·교체 알림 .ics 캘린더 내보내기 (#icsModal) ============ */
  const icsModal = $("#icsModal");
  const ICS_KEY_RE = /필터|리필|칫솔|세제|유연제|화장지|물티슈|핫팩|면도|건전지|배터리|캡슐|원두|커피|사료|간식|패드|세정제|클리너|수세미|스펀지|비닐|봉투|마스크|영양제|비타민|유산균|치약|샴푸|린스|바디워시|핸드워시|로션|크림|앰플|선크림|쿠션|파운데이션|면봉|화장솜|호일|랩|지퍼백|우유|라면|생수|음료|쌀|식용유|양념|소스|꿀/;
  let icsBound = false;
  let icsCycle = 3;
  function icsCardTitle(c){ const t = c.querySelector(".p-title"); return t ? t.textContent.trim() : c.dataset.id; }
  function icsConsumable(c){ return ICS_KEY_RE.test(icsCardTitle(c) + " " + (c.dataset.search || "")); }
  function icsSuggestCycle(c){
    const title = icsCardTitle(c);
    if(/필터/.test(title)){ return /샤워|수도|싱크/.test(title) ? 2 : 6; }
    if(/칫솔모|칫솔/.test(title)) return 3;
    if(/화장지|물티슈|세제|유연제|핫팩|마스크|사료|간식|우유|라면|생수/.test(title)) return 1;
    return 3;
  }
  function icsFillSelect(keep){
    const sel = $("#icsProductSel");
    if(!sel) return;
    const cur = keep !== undefined && keep !== null ? keep : sel.value;
    const ads = ucAdList();
    const rec = ads.filter(icsConsumable).sort((a, b) => icsCardTitle(a).localeCompare(icsCardTitle(b), "ko"));
    const rest = ads.filter(c => rec.indexOf(c) === -1).sort((a, b) => icsCardTitle(a).localeCompare(icsCardTitle(b), "ko"));
    const opt = c => '<option value="' + esc(c.dataset.id) + '">' + esc(icsCardTitle(c)) + '</option>';
    let html = '<optgroup label="교체·리필 추천 상품">' + rec.slice(0, 160).map(opt).join("") + '</optgroup>';
    html += '<optgroup label="전체 상품">' + rest.map(opt).join("") + '</optgroup>';
    sel.innerHTML = html;
    if(cur && cardById.has(cur)) sel.value = cur;
    else if(sel.options.length) sel.selectedIndex = 0;
  }
  function icsRefreshCatalog(){
    const sel = $("#icsProductSel");
    if(!sel || !sel.options.length) return;
    const ads = Math.min(ucAdList().length, 160) + ucAdList().length;
    if(sel.options.length < ads) icsFillSelect(sel.value);
  }
  function pad2(n){ return String(n).padStart(2, "0"); }
  function addMonthsKst(months){
    const p = kstToday().iso.split("-").map(Number);
    const first = new Date(Date.UTC(p[0], p[1] - 1 + months, 1));
    const y = first.getUTCFullYear(), m = first.getUTCMonth();
    const lastDay = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    const d = Math.min(p[2], lastDay);
    const dt = new Date(Date.UTC(y, m, d));
    return { y: y, m: m + 1, d: d, wd: KST_WEEKDAY[dt.getUTCDay()], iso: y + "-" + pad2(m + 1) + "-" + pad2(d) };
  }
  function icsSyncCycleUI(){
    $$("#icsCycles [data-ics-cycle]").forEach(b => {
      const on = Number(b.getAttribute("data-ics-cycle")) === icsCycle;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function icsUpdateWhen(){
    const w = $("#icsWhen");
    const dt = addMonthsKst(icsCycle);
    if(w) w.textContent = "다음 교체일: " + dt.y + "년 " + dt.m + "월 " + dt.d + "일 (" + dt.wd + ") · 그날 아침에 알려드려요";
    icsSyncCycleUI();
  }
  function icsSelectedCard(){
    const sel = $("#icsProductSel");
    const id = sel && sel.value;
    return id ? cardById.get(id) : null;
  }
  function icsIcsText(v){ return String(v || "").replace(/\\/g, "\\\\").replace(/\n/g, "\\n").replace(/,/g, "\\,").replace(/;/g, "\\;"); }
  function downloadIcs(){
    const c = icsSelectedCard();
    if(!c){ showToast("바꿀 물건을 먼저 골라 주세요"); return; }
    const id = c.dataset.id;
    const name = icsCardTitle(c);
    const dt = addMonthsKst(icsCycle);
    const start = "" + dt.y + pad2(dt.m) + pad2(dt.d);
    const ed = new Date(Date.UTC(dt.y, dt.m - 1, dt.d + 1));
    const end = "" + ed.getUTCFullYear() + pad2(ed.getUTCMonth() + 1) + pad2(ed.getUTCDate());
    const now = new Date();
    const stamp = "" + now.getUTCFullYear() + pad2(now.getUTCMonth() + 1) + pad2(now.getUTCDate()) + "T" + pad2(now.getUTCHours()) + pad2(now.getUTCMinutes()) + pad2(now.getUTCSeconds()) + "Z";
    const url = "https://harupick.github.io/#" + encodeURIComponent(id);
    const lines = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//HaruPick//Refill Reminder//KO",
      "CALSCALE:GREGORIAN",
      "METHOD:PUBLISH",
      "BEGIN:VEVENT",
      "UID:harupick-refill-" + id + "-" + start + "@harupick.github.io",
      "DTSTAMP:" + stamp,
      "DTSTART;VALUE=DATE:" + start,
      "DTEND;VALUE=DATE:" + end,
      "SUMMARY:" + icsIcsText("[하루픽] " + name + " 바꿀 날"),
      "DESCRIPTION:" + icsIcsText(name + " 교체·리필할 때예요. 하루픽에서 가격과 단점 다시 보기: " + url),
      "URL:" + url,
      "BEGIN:VALARM",
      "TRIGGER:-P1D",
      "ACTION:DISPLAY",
      "DESCRIPTION:" + icsIcsText("내일 " + name + " 바꿀 날이에요 (하루픽)"),
      "END:VALARM",
      "END:VEVENT",
      "END:VCALENDAR",
      ""
    ];
    const body = lines.join("\r\n");
    const blob = new Blob([body], { type: "text/calendar;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "harupick-refill-" + id + "-" + start + ".ics";
    a.style.display = "none";
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { try { URL.revokeObjectURL(a.href); } catch(e){} if(a.parentNode) a.parentNode.removeChild(a); }, 4000);
    showToast("파일이 내려받아졌어요. 눌러서 달력에 추가해 주세요.");
  }
  function initIcsExport(){
    if(icsBound || !icsModal) return;
    icsBound = true;
    icsFillSelect("");
    icsModal.addEventListener("click", e => {
      const cy = e.target.closest("[data-ics-cycle]");
      if(cy){ icsCycle = Number(cy.getAttribute("data-ics-cycle")) || 3; icsUpdateWhen(); return; }
      if(e.target.closest("#icsSaveBtn")){ downloadIcs(); return; }
    });
    const sel = $("#icsProductSel");
    if(sel) sel.addEventListener("change", () => {
      const c = icsSelectedCard();
      if(c){ icsCycle = icsSuggestCycle(c); icsUpdateWhen(); }
    });
  }
  function openIcsModal(id){
    if(!icsModal) return;
    if(!icsBound) initIcsExport();
    const sel = $("#icsProductSel");
    icsFillSelect(id && cardById.has(id) ? id : (sel ? sel.value : ""));
    const c = icsSelectedCard();
    if(c){ icsCycle = icsSuggestCycle(c); }
    icsUpdateWhen();
    openModal(icsModal);
  }

  /* ============ v25: 가격 스냅샷 SVG 미니 차트 (#priceChartModal) — data/price-history.json 직결 ============ */
  const pcModal = $("#priceChartModal");
  let pcBound = false;
  let pcRange = 0;   // v26: 0 = 기록 전체(실제 스냅샷 날짜 수만큼만 그림) · 7/30일은 기록이 찼을 때만 열림
  let pcHistory = null;
  function pcFillSelect(keep){
    const sel = $("#pcProductSel");
    if(!sel) return;
    const cur = keep !== undefined && keep !== null ? keep : sel.value;
    const ads = ucAdList().slice().sort((a, b) => icsCardTitle(a).localeCompare(icsCardTitle(b), "ko"));
    let html = '<option value="">가격 흐름을 볼 상품을 골라 주세요</option>';
    ads.forEach(c => { html += '<option value="' + esc(c.dataset.id) + '">' + esc(icsCardTitle(c)) + '</option>'; });
    sel.innerHTML = html;
    if(cur && cardById.has(cur)) sel.value = cur;
  }
  function pcRefreshCatalog(){
    const sel = $("#pcProductSel");
    if(!sel || !sel.options.length) return;
    if(sel.options.length < ucAdList().length + 1) pcFillSelect(sel.value);
  }
  function pcGetData(){
    if(pcHistory) return Promise.resolve(pcHistory);
    return loadDealData().then(d => { pcHistory = d; return d; });
  }
  function pcSeries(id, range){
    if(!pcHistory) return [];
    const dates = (pcHistory.dates || []).slice().sort();
    const hist = pcHistory.history || {};
    const pts = dates.map(d => {
      const row = hist[d] && hist[d][id];
      const pr = row ? Number(row.price) : NaN;
      return { d: d, p: pr };
    }).filter(x => isFinite(x.p) && x.p > 0);
    if(!pts.length) return [];
    if(!range || range <= 0) return pts;   // v26: 전체 기록
    const last = new Date(pts[pts.length - 1].d + "T00:00:00Z").getTime();
    const min = last - (range - 1) * 86400000;
    return pts.filter(x => new Date(x.d + "T00:00:00Z").getTime() >= min);
  }
  function pcSvg(pts, range, small){
    const W = 320, H = small ? 62 : 150;
    const L = 14, R = 14, T = small ? 10 : 16, B = small ? 8 : 30;
    const vals = pts.map(p => p.p);
    let mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
    if(mn === mx){ mn = Math.max(0, mn - 1); mx = mx + 1; }
    const n = pts.length;
    const coords = pts.map((pt, i) => {
      const x = n === 1 ? (L + (W - L - R) / 2) : L + (i / (n - 1)) * (W - L - R);
      const y = T + (mx - pt.p) / (mx - mn) * (H - T - B);
      return { x: Math.round(x * 10) / 10, y: Math.round(y * 10) / 10, pt: pt };
    });
    const parts = [];
    const rangeLabel = range > 0 ? ("최근 " + range + "일 동안") : ("기록 " + pts.length + "일 동안");
    parts.push('<svg class="pc-svg' + (small ? " is-small" : "") + '" viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="' + H + '" role="img" aria-label="' + rangeLabel + ' 기록된 가격 흐름 그래프" preserveAspectRatio="none">');
    if(!small){
      [T, (T + H - B) / 2, H - B].forEach(y => {
        parts.push('<line x1="' + L + '" y1="' + (Math.round(y * 10) / 10) + '" x2="' + (W - R) + '" y2="' + (Math.round(y * 10) / 10) + '" class="pc-grid"/>');
      });
    }
    if(n > 1){
      parts.push('<polyline points="' + coords.map(c => c.x + "," + c.y).join(" ") + '" class="pc-line"/>');
    }
    coords.forEach((c, i) => {
      if(small && i !== n - 1) return;
      parts.push('<circle cx="' + c.x + '" cy="' + c.y + '" r="' + (i === n - 1 ? 4 : 3) + '" class="pc-dot' + (i === n - 1 ? " is-last" : "") + '"/>');
    });
    if(!small){
      const fmtD = d => d.slice(5).replace("-", "/");
      if(n >= 1){
        parts.push('<text x="' + L + '" y="' + (H - 8) + '" text-anchor="start" class="pc-lbl">' + fmtD(pts[0].d) + '</text>');
        if(n >= 3) parts.push('<text x="' + Math.round(W / 2) + '" y="' + (H - 8) + '" text-anchor="middle" class="pc-lbl">' + fmtD(pts[Math.floor((n - 1) / 2)].d) + '</text>');
        if(n >= 2) parts.push('<text x="' + (W - R) + '" y="' + (H - 8) + '" text-anchor="end" class="pc-lbl">' + fmtD(pts[n - 1].d) + '</text>');
      }
    }
    parts.push('</svg>');
    return parts.join("");
  }
  function pcRender(){
    const sel = $("#pcProductSel");
    const box = $("#pcChart"), sum = $("#pcSummary");
    if(!box) return;
    const id = sel ? sel.value : "";
    $$("#pcRange [data-pc-range]").forEach(b => {
      const on = Number(b.getAttribute("data-pc-range")) === pcRange;
      b.classList.toggle("active", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if(!id){
      box.innerHTML = '<p class="pc-empty">가격이 궁금한 상품을 골라 주세요.</p>';
      if(sum) sum.textContent = "";
      return;
    }
    pcGetData().then(() => {
      if(sel && sel.value !== id) return;
      const pts = pcSeries(id, pcRange);
      if(pts.length < 2){
        let h = '<p class="pc-empty">아직 기록이 쌓이는 중이에요. 며칠 뒤 다시 확인해 주세요.</p>';
        if(pts.length === 1) h += '<p class="pc-one">기록 1일 · ' + pts[0].d.slice(5).replace("-", "/") + " · " + ucWon(pts[0].p) + '</p>';
        box.innerHTML = h;
        if(sum) sum.textContent = pts.length === 1 ? "기록이 1일뿐이라 선 그래프는 아직 그릴 수 없어요." : "저장된 가격 기록이 아직 없어요.";
        return;
      }
      box.innerHTML = pcSvg(pts, pcRange, false);
      const vals = pts.map(p => p.p);
      const mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
      if(sum) sum.textContent = "기록 " + pts.length + "일 · " + pts[0].d.slice(5).replace("-", "/") + " " + ucWon(vals[0]) + " → " + pts[pts.length - 1].d.slice(5).replace("-", "/") + " " + ucWon(vals[vals.length - 1]) + " · 가장 낮은 날 " + ucWon(mn) + " · 가장 높은 날 " + ucWon(mx);
    });
  }
  function renderDetailSpark(id){
    const box = $("#dmSpark");
    if(!box) return;
    if(!cardById.has(id)){ box.hidden = true; return; }
    pcGetData().then(() => {
      if(currentDetailId !== id) return;
      const pts = pcSeries(id, 0);
      if(pts.length >= 2){
        box.innerHTML = '<div class="dm-spark-head"><span class="dm-spark-label">가격 기록</span><span class="dm-spark-sub">' + pts.length + '일 기록 · ' + ucWon(pts[pts.length - 1].p) + '</span></div>' + pcSvg(pts, 0, true);
        box.hidden = false;
      } else if(pts.length === 1){
        box.innerHTML = '<div class="dm-spark-head"><span class="dm-spark-label">최근 가격 흐름</span><span class="dm-spark-sub">기록 1일 · ' + ucWon(pts[0].p) + '</span></div><p class="dm-spark-note">아직 기록이 쌓이는 중이에요. 며칠 뒤 다시 확인해 주세요.</p>';
        box.hidden = false;
      } else {
        box.hidden = true;
      }
    });
  }
  function initPriceChart(){
    if(pcBound || !pcModal) return;
    pcBound = true;
    pcFillSelect("");
    pcModal.addEventListener("click", e => {
      const rb = e.target.closest("[data-pc-range]");
      if(rb){ if(rb.disabled) return; pcRange = Number(rb.getAttribute("data-pc-range")) || 0; pcRender(); }
    });
    const sel = $("#pcProductSel");
    if(sel) sel.addEventListener("change", pcRender);
  }
  function openPriceChart(id){
    if(!pcModal) return;
    if(!pcBound) initPriceChart();
    pcRefreshCatalog();
    const sel = $("#pcProductSel");
    if(sel && id && cardById.has(id)){ pcFillSelect(id); sel.value = id; }
    else if(sel && !sel.value){ pcFillSelect(""); }
    const activeRange = $("#pcRange .f-opt.active");
    pcRange = activeRange ? (Number(activeRange.getAttribute("data-pc-range")) || 0) : 0;
    pcRender();
    openModal(pcModal);
  }

  /* ============ v25: 최근 본 상품 & 복귀 트레이 (localStorage.hp_recent 최대 10개) ============ */
  const RECENT_MAX = 10;
  function getRecent(){
    try {
      const arr = JSON.parse(store.get(RECENT_KEY) || "[]");
      if(!Array.isArray(arr)) return [];
      return arr.map(x => (typeof x === "string" ? { id: x, p: null } : x))
        .filter(x => x && x.id && cardById.has(x.id)).slice(0, RECENT_MAX);
    } catch(e){ return []; }
  }
  function recordRecent(id){
    if(!id || !cardById.has(id)) return;
    const c = cardById.get(id);
    const price = numAttr(c.dataset.price);
    const list = getRecent().filter(x => x.id !== id);
    list.unshift({ id: id, p: price });
    store.set(RECENT_KEY, JSON.stringify(list.slice(0, RECENT_MAX)));
    renderRecent();
  }
  function renderRecent(){
    const strip = $("#recentStrip"), track = $("#recentTrack");
    if(!strip || !track) return;
    const list = getRecent();
    strip.hidden = list.length === 0;
    if(!list.length){ track.innerHTML = ""; return; }
    track.innerHTML = list.map(it => {
      const c = cardById.get(it.id);
      const img = c.querySelector(".p-thumb img");
      const titleEl = c.querySelector(".p-title");
      const title = titleEl ? titleEl.textContent.trim() : it.id;
      const cur = numAttr(c.dataset.price);
      const changed = (it.p !== null && it.p !== undefined && cur !== null && cur !== it.p);
      const diff = changed ? (cur < it.p ? "가격 내림" : "가격 올림") : "";
      return '<button class="rs-chip' + (changed ? " is-changed" : "") + '" type="button" data-open="' + esc(it.id) + '" title="' + esc(title) + ' · 다시 보기" aria-label="' + esc(title) + ' 다시 보기">'
        + '<img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="" loading="lazy">'
        + '<span class="rs-chip-txt"><span class="rs-chip-name">' + esc(title) + '</span>'
        + (diff ? '<span class="rs-diff">' + diff + '</span>' : '')
        + '</span></button>';
    }).join("");
  }

  /* ============ v26.6: UX 5종 (검색 엔진은 상단 공용 모듈) · 벤치마킹 4종 ============ */
  const HP_LAST_VIEWED = "hp_last_viewed";
  const HP_SITE_FALLBACK = "https://harupick.github.io/";
  var savedPickSel = new Set();
  var abCompareIds = [];

  /* ---- B2: 0건 스마트 구출 (그리드 #emptyRescue) ---- */
  function syncEmptyRescue(kw, visible){
    const box = $("#emptyRescue");
    if(!box) return;
    if(visible > 0 || !kw){ box.hidden = true; box.innerHTML = ""; return; }
    box.hidden = false;
    box.innerHTML = hpRescueHtml(kw, adCards(), "data-open");
  }

  /* ---- C1: 3종 결론 배지 (가성비 1위 · 가장 무난 · 성능·프리미엄 — 데이터 기반 자동 산출) ---- */
  function roleTargetCats(){
    if(bestMode) return [];
    if(activeTab === "all") return CATS.map(c => c.key);
    if(CAT_NAME[activeTab] && activeTab !== "info" && activeTab !== "home" && activeTab !== "saved") return [activeTab];
    return [];
  }
  function rolePct(arr, p){
    if(!arr.length) return 0;
    const a = arr.slice().sort((x, y) => x - y);
    return a[Math.min(a.length - 1, Math.max(0, Math.floor((a.length - 1) * p)))];
  }
  function applyRoleBadges(){
    $$(".hp-role-badge").forEach(b => b.remove());
    const target = roleTargetCats();
    if(!target.length) return;
    target.forEach(cat => {
      const pool = cards.filter(c => c.dataset.cat === cat && c.dataset.kind === "ad" && c.closest("#shelvesView") && c.dataset.clone !== "1");
      if(pool.length < 8) return;
      const items = pool.map(c => ({ c: c, price: numAttr(c.dataset.price), rev: numAttr(c.dataset.reviews) || 0 }))
        .filter(x => x.price !== null && x.price > 0);
      const valid = items.filter(x => x.rev >= 1000);
      if(items.length < 8 || valid.length < 3) return;
      const prices = items.map(x => x.price);
      const lo = rolePct(prices, 0.35), hi = rolePct(prices, 0.65);
      const used = new Set();
      const byRev = arr => arr.slice().sort((a, b) => (b.rev - a.rev) || (a.price - b.price));
      const pick = arr => arr.find(x => !used.has(x.c.dataset.id)) || null;
      const safe = pick(byRev(valid));
      if(safe) used.add(safe.c.dataset.id);
      const valuePool = valid.filter(x => x.price <= lo && !used.has(x.c.dataset.id));
      const value = pick(byRev(valuePool.length ? valuePool : valid));
      if(value) used.add(value.c.dataset.id);
      const premPool = valid.filter(x => x.price >= hi && !used.has(x.c.dataset.id));
      const prem = pick(premPool.sort((a, b) => (b.price - a.price) || (b.rev - a.rev)));
      if(prem) used.add(prem.c.dataset.id);
      const put = (it, cls, label, tip) => {
        if(!it || !it.c.isConnected) return;
        const holder = it.c.querySelector(".p-badges");
        if(!holder) return;
        const sp = document.createElement("span");
        sp.className = "hp-role-badge " + cls;
        sp.title = tip;
        sp.textContent = label;
        holder.insertBefore(sp, holder.firstChild);
      };
      put(safe, "is-safe", "가장 무난", "리뷰 " + commaNum(safe ? safe.rev : 0) + "개 — 이 카테고리 리뷰 최다 상품");
      put(value, "is-value", "가성비 1위", "이 카테고리 리뷰 1,000+ 상품 중 가격 하위 35% 안에서 리뷰가 가장 많은 상품");
      put(prem, "is-prem", "성능·프리미엄", "이 카테고리 리뷰 1,000+ 상품 중 가격 상위 35% 상품");
    });
  }

  /* ---- B3: 찜한 상품 2개 나란히 A|B 비교 ---- */
  function ensureSavedPickUI(){
    cards.forEach(c => {
      if(!c.closest("#shelvesView") || c.dataset.clone === "1") return;
      const top = c.querySelector(".p-top");
      if(!top || top.querySelector(".sv-pick")) return;
      const id = c.dataset.id || "";
      const code = c.dataset.code || "";
      const t = c.querySelector(".p-title");
      const lab = document.createElement("label");
      lab.className = "sv-pick";
      lab.innerHTML = '<input type="checkbox" data-cmp-pick="' + esc(id) + '" aria-label="' + esc((code ? "#" + code + " " : "") + (t ? t.textContent : "") + " 비교 선택") + '"><span class="sv-pick-box" aria-hidden="true"></span><span>비교</span>';
      top.appendChild(lab);
    });
  }
  function syncSavedPickUI(){
    ensureSavedPickUI();
    const on = activeTab === "saved";
    document.body.classList.toggle("saved-mode", on);
    Array.from(savedPickSel).forEach(id => { if(!isSaved(id) || !cardById.has(id)) savedPickSel.delete(id); });
    const bar = $("#savedCompareBar");
    if(bar) bar.hidden = !on;
    if(typeof renderSavedPriceAlerts === "function") renderSavedPriceAlerts();
    if(!on) return;
    $$("[data-cmp-pick]").forEach(inp => { inp.checked = savedPickSel.has(inp.dataset.cmpPick); });
    const cnt = $("#savedCompareCount"), go = $("#savedCompareGo");
    if(cnt) cnt.textContent = savedPickSel.size + " / 2 선택";
    if(go) go.disabled = savedPickSel.size !== 2;
  }
  function toggleSavedPick(id, checked){
    if(!id) return;
    if(checked){
      if(savedPickSel.has(id)) return;
      if(savedPickSel.size >= 2){
        const first = savedPickSel.values().next().value;
        savedPickSel.delete(first);
        showToast("2개까지 비교할 수 있어요 — 먼저 고른 1개를 해제했어요");
      }
      savedPickSel.add(id);
    } else savedPickSel.delete(id);
    syncSavedPickUI();
  }
  function openABCompare(ids){
    const list = (ids || []).map(id => cardById.get(id)).filter(Boolean).slice(0, 2);
    if(list.length !== 2) return;
    abCompareIds = list.map(c => c.dataset.id);
    const body = $("#abBody"), modal = $("#abModal");
    if(!body || !modal) return;
    const side = (c, label) => {
      const img = c.querySelector(".p-thumb img");
      const titleEl = c.querySelector(".p-title");
      const priceEl = c.querySelector(".p-price");
      const unit = c.querySelector(".p-unit");
      const fit = c.querySelector(".p-fit");
      const conRaw = (c.dataset.con || "").replace(/^단점:\s*/, "").split(/\s*·\s*패스:/)[0].trim();
      const rev = numAttr(c.dataset.reviews);
      const code = c.dataset.code || "";
      const buy = Array.from(c.querySelectorAll(".btn-row a")).find(a => a.classList.contains("primary")) || c.querySelector(".btn-row a");
      const href = buy ? buy.getAttribute("href") : "";
      const rel = buy ? (buy.getAttribute("rel") || "sponsored noopener noreferrer") : "sponsored noopener noreferrer";
      return '<div class="ab-col">'
        + '<div class="ab-head"><span class="ab-tag">' + label + '</span>' + (code ? '<span class="ab-code">#' + esc(code) + '</span>' : '') + '</div>'
        + '<div class="ab-thumb"><img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="' + esc(titleEl ? titleEl.textContent : "") + '" loading="lazy"></div>'
        + '<strong class="ab-name">' + esc(titleEl ? titleEl.textContent.trim() : "") + '</strong>'
        + '<dl class="ab-rows">'
        + '<div><dt>가격</dt><dd>' + esc(priceEl ? priceEl.textContent.trim() : "—") + '</dd></div>'
        + '<div><dt>단위가격</dt><dd>' + esc(unit ? unit.textContent.trim() : "—") + '</dd></div>'
        + '<div><dt>리뷰</dt><dd>' + (rev !== null ? esc(commaNum(rev)) + '개' : '—') + '</dd></div>'
        + '<div><dt>장점</dt><dd>' + esc(fit ? fit.textContent.trim() : "—") + '</dd></div>'
        + '<div><dt>아쉬운 점</dt><dd>' + esc(conRaw || "—") + '</dd></div>'
        + '</dl>'
        + (href ? '<a class="btn primary ab-buy" href="' + esc(href) + '" target="_blank" rel="' + esc(rel) + '">' + label + ' 가격 확인 →</a>' : '')
        + '</div>';
    };
    body.innerHTML = side(list[0], "A") + side(list[1], "B");
    openModal(modal);
  }

  /* ---- B4/B5: 상세 모달 확장 — #번호 링크 복사 · 대안 2개 ---- */
  function renderDetailExtras(id){
    const card = cardById.get(id);
    const cc = $("#dmCodeCopy");
    if(cc && card){
      const code = card.dataset.code || "";
      cc.textContent = code ? "#" + code + " 링크 복사" : "링크 복사";
      cc.dataset.code = code;
      cc.hidden = !code;
    }
    const box = $("#dmAlts");
    if(!box) return;
    if(!card){ box.hidden = true; box.innerHTML = ""; return; }
    const self = numAttr(card.dataset.price);
    const cat = card.dataset.cat;
    const cands = cards.filter(c => c !== card && c.dataset.kind === "ad" && c.dataset.cat === cat && c.dataset.clone !== "1" && (numAttr(c.dataset.price) || 0) > 0);
    const inBand = c => { const p = numAttr(c.dataset.price); return !!(self && p !== null && Math.abs(p - self) <= self * 0.3); };
    const byRev = arr => arr.slice().sort((a, b) => (numAttr(b.dataset.reviews) || 0) - (numAttr(a.dataset.reviews) || 0));
    let picks = byRev(cands.filter(inBand)).slice(0, 2);
    if(picks.length < 2){
      const have = new Set(picks.map(c => c.dataset.id));
      byRev(cands).forEach(c => { if(picks.length < 2 && !have.has(c.dataset.id)){ picks.push(c); have.add(c.dataset.id); } });
    }
    if(picks.length < 2){ box.hidden = true; box.innerHTML = ""; return; }
    box.hidden = false;
    box.innerHTML = '<div class="dm-alts-h"><span class="dm-alts-k">대안 상품</span><span class="dm-alts-sub">같은 카테고리 · 비슷한 예산(±30%) 또는 리뷰 상위 2개</span></div>'
      + picks.map(c => {
        const img = c.querySelector(".p-thumb img");
        const t = c.querySelector(".p-title");
        const p = c.querySelector(".p-price");
        const rev = numAttr(c.dataset.reviews);
        return '<button class="dm-alt-card" type="button" data-dm-alt="' + esc(c.dataset.id) + '" aria-label="' + esc((t ? t.textContent : "") + " 상세 보기") + '">'
          + '<img src="' + esc(img ? img.getAttribute("src") : "") + '" alt="" loading="lazy" width="56" height="56">'
          + '<span class="dm-alt-body"><span class="dm-alt-name">' + (c.dataset.code ? '<span class="dm-alt-code">#' + esc(c.dataset.code) + '</span> ' : '') + esc(t ? t.textContent.trim() : "") + '</span>'
          + '<span class="dm-alt-meta"><b>' + esc(p ? p.textContent.trim() : "") + '</b>' + (rev !== null ? ' · 리뷰 ' + esc(commaNum(rev)) + '개' : '') + '</span></span>'
          + '<span class="dm-alt-go" aria-hidden="true">→</span></button>';
      }).join("");
  }
  function copyCodeLink(code){
    if(!code) return;
    const url = HP_SITE_FALLBACK + "?code=" + encodeURIComponent(code);
    const done = ok => showToast(ok ? "#" + code + " 링크 복사 완료!" : url);
    if(navigator.clipboard && window.isSecureContext && navigator.clipboard.writeText){
      navigator.clipboard.writeText(url).then(() => done(true), () => done(fallbackCopy(url)));
      return;
    }
    done(fallbackCopy(url));
  }

  /* ---- B5: 방금 보던 #번호 이어 보기 (localStorage hp_last_viewed) ---- */
  function getLastViewed(){
    try { const j = JSON.parse(store.get(HP_LAST_VIEWED) || "null"); return (j && j.id && j.code) ? j : null; } catch(e){ return null; }
  }
  function recordLastViewed(id){
    const c = cardById.get(id);
    if(!c || !c.dataset.code) return;
    store.set(HP_LAST_VIEWED, JSON.stringify({ id: id, code: c.dataset.code }));
    updateLastViewedBar();
  }
  function updateLastViewedBar(){
    const bar = $("#lastViewedBar");
    if(!bar) return;
    const last = getLastViewed();
    const modalOpen = !!document.querySelector(".modal.open");
    if(!last || !last.code || !cardById.has(last.id) || modalOpen){ bar.hidden = true; return; }
    const codeEl = $("#lastViewedCode");
    if(codeEl) codeEl.textContent = "#" + last.code;
    bar.dataset.id = last.id;
    bar.hidden = false;
  }
  function initV266(){
    document.addEventListener("change", e => {
      const cb = e.target && e.target.closest ? e.target.closest("[data-cmp-pick]") : null;
      if(cb) toggleSavedPick(cb.dataset.cmpPick, cb.checked);
    });
    document.addEventListener("click", e => {
      if(!e.target || !e.target.closest) return;
      const cc = e.target.closest("#dmCodeCopy");
      if(cc){ e.preventDefault(); copyCodeLink(cc.dataset.code || ""); return; }
      const alt = e.target.closest("[data-dm-alt]");
      if(alt){ e.preventDefault(); openDetail(alt.dataset.dmAlt); return; }
      if(e.target.closest("#savedCompareGo")){
        if(savedPickSel.size === 2) openABCompare(Array.from(savedPickSel));
        return;
      }
      if(e.target.closest("#lastViewedGo")){
        const last = getLastViewed();
        if(last && cardById.has(last.id)) openDetail(last.id);
        else { store.del(HP_LAST_VIEWED); updateLastViewedBar(); }
        return;
      }
      if(e.target.closest("#lastViewedClose")){
        e.preventDefault(); store.del(HP_LAST_VIEWED); updateLastViewedBar(); showToast("이어 보기 바를 닫았어요");
        return;
      }
    });
    updateLastViewedBar();
  }

  /* ============ v26.10: 찜한 상품 가격 변동 요약·배지 (#savedPriceBanner · 100% 클라이언트) ============ */
  const SAVED_PRICE_PREFIX = "savep:";
  const SAVED_ID_RE = /^[a-z0-9][a-z0-9-]*$/;
  let savedPriceHistory = null;
  let savedPriceHistoryState = "loading";
  function savedCanonicalCards(){ return cards.filter(c => c.closest("#shelvesView") && c.dataset.clone !== "1"); }
  function savedIdsFromStore(){
    const out = [];
    try {
      for(let i = 0; i < localStorage.length; i++){
        const k = localStorage.key(i);
        if(!k || k.indexOf("save:") !== 0) continue;
        const id = k.slice(5);
        if(!SAVED_ID_RE.test(id) || localStorage.getItem(k) !== "1") continue;
        out.push(id);
      }
    } catch(e){}
    if(!out.length) savedCanonicalCards().forEach(c => { if(isSaved(c.dataset.id)) out.push(c.dataset.id); });
    return out;
  }
  function getSavedSnapshot(id){
    try {
      const raw = store.get(SAVED_PRICE_PREFIX + id);
      if(!raw) return null;
      const j = JSON.parse(raw);
      if(!j || typeof j !== "object") return null;
      const p = Number(j.p);
      if(!(p > 0)) return null;
      return { p: p, d: (typeof j.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(j.d)) ? j.d : null };
    } catch(e){ return null; }
  }
  function setSavedSnapshot(id){
    if(!id || !SAVED_ID_RE.test(id)) return;
    const c = cardById.get(id);
    const p = c ? numAttr(c.dataset.price) : null;
    store.set(SAVED_PRICE_PREFIX + id, JSON.stringify({ p: (p && p > 0) ? p : null, d: kstToday().iso }));
  }
  function clearSavedSnapshot(id){ if(id && SAVED_ID_RE.test(id)) store.del(SAVED_PRICE_PREFIX + id); }
  function getRecentPrice(id){
    try {
      const arr = JSON.parse(store.get(RECENT_KEY) || "[]");
      if(!Array.isArray(arr)) return null;
      for(let i = 0; i < arr.length; i++){
        const it = arr[i];
        if(it && typeof it === "object" && it.id === id){ const p = Number(it.p); return (p > 0) ? p : null; }
      }
    } catch(e){}
    return null;
  }
  function savedCardSoldOut(c){
    if(!c) return false;
    if(c.dataset.soldout === "1" || c.classList.contains("soldout")) return true;
    const parts = [];
    const meta = c.querySelector(".p-meta"), con = c.querySelector(".p-con"), badges = c.querySelector(".p-badges");
    if(meta) parts.push(meta.textContent || "");
    if(con) parts.push(con.textContent || "");
    if(badges) parts.push(badges.textContent || "");
    return /일시품절|품절|판매\s*종료/.test(parts.join(" "));
  }
  function savedHistSeries(id){
    const hist = savedPriceHistory && savedPriceHistory.history;
    if(!hist || typeof hist !== "object") return [];
    let dates = Array.isArray(savedPriceHistory.dates) ? savedPriceHistory.dates : Object.keys(hist);
    dates = dates.filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d) && hist[d] && typeof hist[d] === "object").sort();
    const pts = [];
    dates.forEach(d => {
      const rec = hist[d][id];
      const p = rec && typeof rec === "object" ? Number(rec.price) : Number(rec);
      if(p > 0) pts.push({ d: d, p: p });
    });
    return pts;
  }
  function savedFmtPct(pct){
    const t = (Math.round(Math.abs(pct) * 10) / 10).toFixed(1);
    return t.slice(-2) === ".0" ? t.slice(0, -2) : t;
  }
  function savedMd(d){ const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(d || "")); return m ? (Number(m[2]) + "/" + Number(m[3])) : ""; }
  function savedChangeInfo(id){
    const c = cardById.get(id) || null;
    const soldout = savedCardSoldOut(c);
    const snap = getSavedSnapshot(id);
    const recentP = getRecentPrice(id);
    const series = savedHistSeries(id);
    const last = series.length ? series[series.length - 1] : null;
    const prev = series.length > 1 ? series[series.length - 2] : null;
    const cardP = c ? numAttr(c.dataset.price) : null;
    const hasCardP = !!(cardP && cardP > 0);
    const info = { id: id, state: "unknown", pct: 0, was: null, now: null, wasSrc: "", baseDate: null, obsDate: last ? last.d : null };
    if(hasCardP) info.now = cardP;
    else if(last) info.now = last.p;
    if(soldout){ info.state = "soldout"; return info; }
    let wasP = null, wasSrc = "", baseDate = null;
    if(snap && snap.p){ wasP = snap.p; wasSrc = "save"; baseDate = snap.d; }
    else if(recentP){ wasP = recentP; wasSrc = "view"; }
    if(wasP){
      let nowP = null;
      if(hasCardP) nowP = cardP;
      else if(wasSrc === "save" && last && (!baseDate || last.d >= baseDate)) nowP = last.p;
      if(!nowP) return info;
      info.was = wasP; info.now = nowP; info.wasSrc = wasSrc; info.baseDate = baseDate;
      if(wasP === nowP){ info.state = "same"; return info; }
      info.pct = (nowP - wasP) / wasP * 100;
      info.state = info.pct < 0 ? "down" : "up";
      return info;
    }
    if(prev && last && prev.p !== last.p){
      info.was = prev.p; info.now = last.p; info.wasSrc = "obs"; info.baseDate = prev.d; info.obsDate = last.d;
      info.pct = (last.p - prev.p) / prev.p * 100;
      info.state = info.pct < 0 ? "down" : "up";
    }
    return info;
  }
  function savedSummary(list){
    const s = { total: list.length, down: 0, up: 0, soldout: 0, same: 0, unknown: 0, maxDown: null, maxUp: null };
    list.forEach(it => {
      if(it.state === "down"){ s.down++; if(!s.maxDown || it.pct < s.maxDown.pct) s.maxDown = it; }
      else if(it.state === "up"){ s.up++; if(!s.maxUp || it.pct > s.maxUp.pct) s.maxUp = it; }
      else if(it.state === "soldout") s.soldout++;
      else if(it.state === "same") s.same++;
      else s.unknown++;
    });
    return s;
  }
  function setSavedPriceHistory(data, src){
    try {
      if(data && data.ok !== false && data.history && typeof data.history === "object"){
        const base = (Array.isArray(data.dates) && data.dates.length) ? data.dates : Object.keys(data.history);
        savedPriceHistory = { dates: base.filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort(), history: data.history };
        savedPriceHistoryState = "ok";
      } else if(src === "load"){ savedPriceHistoryState = "fail"; }
      renderSavedPriceAlerts();
    } catch(e){}
  }
  function clearSavedBadges(){ $$(".spa-badge, .spa-line").forEach(el => el.remove()); }
  function renderSavedPriceBadges(infos){
    const map = new Map(infos.map(x => [x.id, x]));
    savedCanonicalCards().forEach(c => {
      const id = c.dataset.id || "";
      const info = isSaved(id) ? map.get(id) : null;
      $$(".spa-badge, .spa-line", c).forEach(el => el.remove());
      if(!info || (info.state !== "down" && info.state !== "up" && info.state !== "soldout")) return;
      const holder = c.querySelector(".p-badges");
      const priceRow = c.querySelector(".p-price-row");
      const label = info.state === "down" ? "-" + savedFmtPct(info.pct) + "%"
        : info.state === "up" ? "+" + savedFmtPct(info.pct) + "%" : "일시품절";
      const srcTxt = info.wasSrc === "save" ? "찜할 때" : info.wasSrc === "view" ? "최근 본 가격" : "이전 기록";
      const tip = info.state === "soldout" ? "일시품절된 상품이에요"
        : (srcTxt + " " + wonComma(info.was) + "원 → 지금 " + wonComma(info.now) + "원 (" + (info.state === "down" ? "내림 " : "올림 ") + savedFmtPct(info.pct) + "%)");
      if(holder){
        const b = document.createElement("span");
        b.className = "spa-badge is-" + info.state;
        b.setAttribute("data-spa-badge", id);
        b.textContent = label;
        b.title = tip;
        holder.insertBefore(b, holder.firstChild);
      }
      if(priceRow && info.state !== "soldout" && info.was && info.now){
        const line = document.createElement("div");
        line.className = "spa-line is-" + info.state;
        line.setAttribute("data-spa-line", id);
        line.innerHTML = '<span>' + srcTxt + ' <s>' + esc(wonComma(info.was)) + '</s></span>'
          + '<i class="spa-arr" aria-hidden="true">→</i><b>' + esc(wonComma(info.now)) + '</b>';
        priceRow.insertAdjacentElement("afterend", line);
      }
    });
  }
  function renderSavedPriceAlerts(){
    const box = $("#savedPriceBanner");
    if(activeTab !== "saved"){
      if(box) box.hidden = true;
      clearSavedBadges();
      return;
    }
    const infos = savedIdsFromStore().map(savedChangeInfo);
    const sum = savedSummary(infos);
    renderSavedPriceBadges(infos);
    if(!box) return;
    if(!sum.total){ box.hidden = true; box.innerHTML = ""; return; }
    box.hidden = false;
    const parts = [];
    if(sum.down) parts.push("가격이 내려간 상품 " + sum.down + "건");
    if(sum.up) parts.push("가격이 올라간 상품 " + sum.up + "건");
    if(sum.soldout) parts.push("일시품절 " + sum.soldout + "건");
    if(!parts.length) parts.push(sum.unknown && !sum.same ? "가격 기록 확인 중" : "가격 변동 없음");
    const title = "찜한 상품 " + sum.total + "개 중 " + parts.join(" · ");
    let sub = "";
    const suffix = x => x.wasSrc === "save" ? " (찜할 때 가격 기준)" : x.wasSrc === "view" ? " (최근 본 가격 기준)" : " (" + savedMd(x.baseDate) + " 기록 기준)";
    if(sum.maxDown && sum.maxDown.was && sum.maxDown.now){
      sub = "최대 <b>-" + savedFmtPct(sum.maxDown.pct) + "%</b> 내림 · " + wonComma(sum.maxDown.was) + "원 → " + wonComma(sum.maxDown.now) + "원" + suffix(sum.maxDown);
    } else if(sum.maxUp && sum.maxUp.was && sum.maxUp.now){
      sub = "최대 <b>+" + savedFmtPct(sum.maxUp.pct) + "%</b> 올림 · " + wonComma(sum.maxUp.was) + "원 → " + wonComma(sum.maxUp.now) + "원" + suffix(sum.maxUp);
    } else if(savedPriceHistoryState === "fail"){
      sub = "가격 기록을 불러오지 못해 찜할 때 가격과 지금 가격만 비교했어요.";
    } else if(savedPriceHistoryState === "loading"){
      sub = "가격 기록을 불러오는 중이에요…";
    } else if(sum.unknown){
      sub = "가격 기록이 없는 상품 " + sum.unknown + "개는 아직 비교하지 못했어요.";
    } else if(sum.same){
      sub = "찜한 상품의 가격이 아직 바뀌지 않았어요.";
    }
    box.innerHTML =
      '<div class="spa-head"><strong class="spa-title"><span class="spa-dot" aria-hidden="true"></span>' + esc(title) + '</strong></div>'
      + (sub ? '<p class="spa-sub">' + sub + '</p>' : "");
  }
  /* ============ v26.11: 가격 신선도 자동 전환 (Wirecutter·Rtings·다나와형 하이브리드) ============
     - 0~2일 내 확인: 정확한 숫자 유지 + hover 안내("변동 가능 · 구매 시점 기준")
     - 3일 이상 지난 상품: data-price는 그대로 두고 화면 표시만 "N만 원대 (참고)" 구간으로 자동 전환
     - 일시품절 상품: 기존 일시품절 배지·문구 보존
  */
  function tierLabelForPrice(p){
    if(!(p > 0)) return "";
    if(p < 10000) return "1만 원 미만 (참고)";
    const man = Math.floor(p / 10000);
    if(man < 10) return man + "만 원대 (참고)";
    const ten = Math.floor(man / 10) * 10;
    return ten + "만 원대 (참고)";
  }
  function parseCardAgeDays(c){
    const todayIso = kstToday().iso;
    let dIso = (c.dataset && c.dataset.updated) ? String(c.dataset.updated).slice(0, 10) : "";
    if(!/^\d{4}-\d{2}-\d{2}$/.test(dIso)){
      const meta = c.querySelector(".p-meta");
      const m = meta ? /(\d{1,2})\/(\d{1,2})\s*기준/.exec(meta.textContent || "") : null;
      if(m){
        const y = todayIso.slice(0, 4);
        dIso = y + "-" + String(m[1]).padStart(2, "0") + "-" + String(m[2]).padStart(2, "0");
      }
    }
    if(!/^\d{4}-\d{2}-\d{2}$/.test(dIso)) return null;
    const t0 = Date.parse(dIso + "T00:00:00+09:00");
    const t1 = Date.parse(todayIso + "T00:00:00+09:00");
    if(!isFinite(t0) || !isFinite(t1)) return null;
    const diff = Math.round((t1 - t0) / 86400000);
    return diff < 0 ? 0 : diff;
  }
  function applyFreshnessLabels(root){
    const scope = root && root.querySelectorAll ? root : document;
    scope.querySelectorAll(".p-card").forEach(c => {
      if(c.dataset.freshDone === "1") return;
      const priceEl = c.querySelector(".p-price");
      if(!priceEl) return;
      const age = parseCardAgeDays(c);
      if(age === null) return;
      c.dataset.freshDone = "1";
      const soldout = /일시품절|품절|판매\s*종료/.test((c.querySelector(".p-meta")?.textContent || "") + (c.querySelector(".p-con")?.textContent || ""));
      if(soldout){
        priceEl.setAttribute("title", "현재 일시품절로 확인된 상품이에요");
        return;
      }
      if(age >= 3){
        const p = numAttr(c.dataset.price);
        if(p && p > 0){
          const orig = (priceEl.textContent || "").trim();
          priceEl.dataset.exactPrice = orig;
          priceEl.textContent = tierLabelForPrice(p);
          priceEl.setAttribute("title", age + "일 전 참고 가격(" + orig + ") 기준 · 실제 가격은 판매처에서 확인하세요");
        }
      } else {
        priceEl.setAttribute("title", "변동 가능 · 구매 시점 판매처 가격 기준");
      }
    });
  }
  function initFreshnessLabels(){
    try {
      applyFreshnessLabels(document);
      const sv = document.getElementById("shelvesView");
      if(sv && window.MutationObserver){
        let scheduled = false;
        const mo = new MutationObserver(() => {
          if(scheduled) return;
          scheduled = true;
          requestAnimationFrame(() => { scheduled = false; applyFreshnessLabels(sv); });
        });
        mo.observe(sv, { childList: true, subtree: true });
      }
    } catch(e){}
  }

  function initSavedPriceAlerts(){
    window.addEventListener("storage", e => {
      const k = e && e.key;
      if(!k || String(k).indexOf("save:") === 0 || String(k).indexOf("savep:") === 0 || k === RECENT_KEY) renderSavedPriceAlerts();
    });
    initFreshnessLabels();
  }

  buildCatSheet();
  updateChipCounts();
  updateSavedUI();
  applySort();
  applyFilter();
  renderHero();
  initHeroQuiz();
  renderTimeChips();
  initV11Deal();
  setInterval(() => {
    const t = kstToday();
    if(heroIso && t.iso !== heroIso) renderHero();
    const tc = $("#v12Chips");
    const th = getKstHour();
    if(tc && tc.getAttribute("data-time-hour") !== String(th)) renderTimeChips(th);
    // 순위는 임의의 시간 경과만으로 다시 섞지 않음. 실제 데이터 재로딩 시 갱신.
  }, 60000);
  const catNavEl = $(".cat-nav");
  if(catNavEl) catNavEl.scrollLeft = 0;

  /* ---------- v7 init ---------- */
  initCalc();
  initSearchSheet();
  initBottomNav();
  warmDealData();
  initViewMode();
  initTheme();
  initShare();
  initFinderTry();
  initSmartFilter();
  initFontScale();
  initThemeStudio();
  initUnitCalc();
  initIcsExport();
  initPriceChart();
  renderRecent();
  initV266();
  initSavedPriceAlerts();
  /* ---------- v26: 상품번호 딥링크 /?code=042 (또는 ?no=42) — /p/ 있으면 이동, 없으면 카드 로드 후 상세 모달 ---------- */
  function hpMetaJson(){ try{ return JSON.parse(($("#hpSlimMeta") || {}).textContent || "{}"); }catch(e){ return {}; } }
  function initCodeDeepLink(){
    let raw = null;
    try{ const sp = new URLSearchParams(location.search); raw = sp.get("code") || sp.get("no"); }catch(e){}
    if(!raw) return false;
    const digits = String(raw).replace(/[^0-9]/g, "");
    if(!digits) return false;
    const code = padCode(Number(digits));
    fetch("data/product-codes.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => {
      const id = j && j.codes && j.codes[code];
      if(!id){ showToast("상품번호 #" + code + "에 맞는 상품이 없어요"); return; }
      const meta = hpMetaJson();
      if((meta.detail || []).indexOf(id) !== -1){ location.replace("/p/" + id + ".html"); return; }
      const openHit = () => {
        if(!cardById.has(id)) return;
        openDetail(id);
        const c = cardById.get(id);
        if(c) c.classList.add("hp-code-hit");
      };
      if(cardById.has(id)){ openHit(); return; }
      const idcat = meta.idcat || {};
      let cat = null;
      for(const k in idcat){ if(("," + idcat[k] + ",").indexOf("," + id + ",") !== -1){ cat = k; break; } }
      if(cat && window.__hpSlim && window.__hpSlim.ensureShelf){
        window.__hpSlim.ensureShelf(cat).then(openHit);
      } else { showToast("상품 정보를 불러오지 못했어요 — 잠시 후 다시 시도해 주세요"); }
    }).catch(() => {});
    return true;
  }
  /* ---------- v26.2: ?q= 딥링크 — 숫자 코드(042/#042/번호 42)면 ?code= 처럼 즉시 오픈/하이라이트 · 일반 키워드면 검색 결과 즉시 표시 ---------- */
  function initQueryDeepLink(){
    let raw = null, catRaw = null;
    try{ const sp = new URLSearchParams(location.search); raw = sp.get("q"); catRaw = sp.get("cat") || sp.get("category"); }catch(e){}
    /* v26.5: ?cat=<새 키 또는 구 키 alias> — 외부 카테고리 링크 호환 */
    if(raw === null && catRaw){ const ck = resolveCat(catRaw); if(CAT_NAME[ck]){ gotoCategory(ck); return true; } }
    if(raw === null) return false;
    const kw = String(raw).trim().slice(0, 60);
    if(!kw) return false;
    const codeRaw = kw.replace(/^#\s*/, "").replace(/^번호\s*/, "");
    if(/^\d{1,4}$/.test(codeRaw)){
      const code = padCode(Number(codeRaw));
      fetch("data/product-codes.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => {
        const id = j && j.codes && j.codes[code];
        if(!id){ showToast("상품번호 #" + code + "에 맞는 상품이 없어요"); return; }
        const meta = hpMetaJson();
        if((meta.detail || []).indexOf(id) !== -1){ location.replace("/p/" + id + ".html"); return; }
        const openHit = () => {
          if(!cardById.has(id)) return;
          if(q) q.value = "#" + code;
          if(qHero) qHero.value = "#" + code;
          syncQClear();
          openDetail(id);
          const c = cardById.get(id);
          if(c) c.classList.add("hp-code-hit");
        };
        if(cardById.has(id)){ openHit(); return; }
        const idcat = meta.idcat || {};
        let cat = null;
        for(const k in idcat){ if(("," + idcat[k] + ",").indexOf("," + id + ",") !== -1){ cat = k; break; } }
        if(cat && window.__hpSlim && window.__hpSlim.ensureShelf){
          window.__hpSlim.ensureShelf(cat).then(openHit);
        } else { showToast("상품 정보를 불러오지 못했어요 — 잠시 후 다시 시도해 주세요"); }
      }).catch(() => {});
      return true;
    }
    if(q) q.value = kw;
    if(qHero) qHero.value = kw;
    bestMode = false; activeGroup = null; activeTab = "all";
    setNav();
    applyFilter();
    hpTrk("search", { search_term: kw, location: "url_q" });
    setTimeout(scrollToResults, 80);
    return true;
  }
  const cmpParamIds = readCmpParam();
  if(initQueryDeepLink()){ /* ?q= 딥링크 처리 — 코드/키워드 통합 검색 */ }
  else if(initCodeDeepLink()){ /* ?code= 딥링크 처리 */ }
  else if(cmpParamIds.length) openCompareModal(cmpParamIds);
  else openFromHash();
  window.addEventListener("hashchange", onHashChange);

  /* ============ v26.8: 실측 하락 공지배너(#hpDropBar) + 전체 목록 시트(#dropSheet) ============
     · 배너 = build.py 가 data/price-history.json 의 직전 관측일 → 최신 관측일 실제 하락만으로 생성한 정적 슬라이드(최대 5)
     · 4.5초 크로스페이드 순환 — 호버·포커스·터치·탭 비활성·일시정지 버튼·모션 줄이기 설정이면 정지 (일시정지 토글은 세션 상태)
     · 배너 클릭 → 실측 하락 품목 전체 시트(#dropSheet) · 정렬 칩(하락률순/하락금액순) · 행 클릭 → openDetail(id)
     · 샤드 미로드 상품은 window.__hpSlim.ensureShelf(cat) 로 먼저 불러온 뒤 상세 모달 오픈(실패 시 /p/ 폴백) */
  (function initDropBar(){
    const bar = $("#hpDropBar");
    const track = $("#hpdTrack");
    const sheet = $("#dropSheet");
    if(!bar || !track) return;
    const slides = $$(".hpd-slide", track);
    const list = sheet ? $("#dropsList", sheet) : null;

    function openDropSheet(){
      if(!sheet) return;
      try { hpTrk("select_content", { content_type: "drop_list", item_id: "hpDropBar" }); } catch(e){}
      openModal(sheet);
      if(list) list.scrollTop = 0;
    }

    function sortDropRows(mode){
      if(!sheet || !list) return;
      const rows = Array.from(list.querySelectorAll(".drops-row"));
      const num = (el, k) => Number(el.getAttribute(k)) || 0;
      rows.sort((a, b) => {
        if(mode === "diff"){
          return (num(b, "data-diff") - num(a, "data-diff")) || (num(b, "data-pct") - num(a, "data-pct"));
        }
        if(mode === "price"){
          return (num(a, "data-now") - num(b, "data-now")) || (num(b, "data-pct") - num(a, "data-pct"));
        }
        return (num(b, "data-pct") - num(a, "data-pct")) || (num(b, "data-diff") - num(a, "data-diff"));
      });
      rows.forEach((r, i) => {
        const rk = r.querySelector(".drops-rank");
        if(rk){
          rk.textContent = String(i + 1);
          rk.classList.toggle("is-top", i < 3);
        }
        list.appendChild(r);
      });
      $$("[data-drop-sort]", sheet).forEach(b => {
        const on = b.getAttribute("data-drop-sort") === mode;
        b.classList.toggle("is-on", on);
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }

    function openDropProduct(row){
      const id = row.getAttribute("data-drop-id");
      const cat = row.getAttribute("data-drop-cat") || "";
      const href = row.getAttribute("data-drop-href") || "";
      if(!id) return;
      const tryOpen = () => {
        if(!cardById.has(id)) return false;
        if(sheet) closeModalNow(sheet);
        openDetail(id);
        return true;
      };
      if(tryOpen()) return;
      row.classList.add("is-loading");
      const done = () => {
        row.classList.remove("is-loading");
        if(tryOpen()) return;
        if(href){ location.href = href; return; }
        showToast("상품 정보를 불러오지 못했어요 — 잠시 후 다시 시도해 주세요");
      };
      const slim = window.__hpSlim;
      if(slim && slim.ensureShelf && cat){ slim.ensureShelf(cat).then(done, done); }
      else if(href){ done(); }
      else { row.classList.remove("is-loading"); showToast("상품 정보를 불러오지 못했어요 — 잠시 후 다시 시도해 주세요"); }
    }

    if(slides.length){
      const DROP_AUTO_MS = 4500;
      const reduceMotion = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
      const progEl = $("#hpdProg"), progFill = $("#hpdProgFill"), pauseBtn = $("#hpdPause");
      let cntEl = $("#hpdCount");
      if(!cntEl && slides.length > 1 && pauseBtn && pauseBtn.parentNode){
        cntEl = document.createElement("span");
        cntEl.id = "hpdCount";
        cntEl.className = "hpd-cnt";
        cntEl.setAttribute("aria-live", "polite");
        pauseBtn.parentNode.insertBefore(cntEl, pauseBtn);
      }
      function updateDropCnt(i){ const tot = Math.max(bar.querySelectorAll(".hpd-slide").length, 1); if(cntEl) cntEl.textContent = (i + 1) + " / " + tot; }
      let idx = Math.max(0, slides.findIndex(s => s.classList.contains("is-on")));
      updateDropCnt(idx);
      let autoTimer = 0, autoDeadline = 0, autoRemain = DROP_AUTO_MS;
      let autoHover = false, autoFocus = false, autoTouch = false, autoUserPaused = false;
      const DPAUSE_SVG = '<svg class="hpd-pico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 5v14M16 5v14" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg>';
      const DPLAY_SVG = '<svg class="hpd-pico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" focusable="false"><path d="M8 5l11 7-11 7z" fill="currentColor"/></svg>';
      function dropShow(i){
        idx = ((i % slides.length) + slides.length) % slides.length;
        slides.forEach((s, k) => { s.classList.toggle("is-on", k === idx); });
        bar.setAttribute("data-idx", String(idx));
        updateDropCnt(idx);
      }
      function dropBarRunning(){
        if(!progFill || !progEl) return;
        progFill.style.animationDuration = DROP_AUTO_MS + "ms";
        progEl.classList.remove("is-run");
        void progFill.offsetWidth;
        progEl.classList.add("is-run");
      }
      function dropBarPaused(paused){ if(progEl) progEl.classList.toggle("is-paused", !!paused); }
      function dropBlocked(){ return reduceMotion || document.hidden || autoHover || autoFocus || autoTouch || autoUserPaused; }
      function dropSyncBtn(){
        if(!pauseBtn) return;
        pauseBtn.innerHTML = autoUserPaused ? DPLAY_SVG : DPAUSE_SVG;
        pauseBtn.setAttribute("aria-label", autoUserPaused ? "자동 넘김 다시 시작" : "자동 넘김 일시정지");
        pauseBtn.setAttribute("aria-pressed", autoUserPaused ? "true" : "false");
        pauseBtn.classList.toggle("is-paused", autoUserPaused);
      }
      function dropStop(){ if(autoTimer){ clearTimeout(autoTimer); autoTimer = 0; } }
      function dropArm(){
        dropStop();
        if(dropBlocked()) return;
        autoDeadline = performance.now() + autoRemain;
        autoTimer = setTimeout(() => {
          autoTimer = 0;
          if(dropBlocked()) return;
          dropShow(idx + 1);
          dropReset();
        }, autoRemain);
      }
      function dropReset(){
        autoRemain = DROP_AUTO_MS;
        dropStop();
        if(dropBlocked()){ dropBarPaused(true); return; }
        dropBarRunning();
        dropBarPaused(false);
        dropArm();
      }
      function dropPauseAnim(){
        if(autoTimer){ autoRemain = Math.max(0, autoDeadline - performance.now()); dropStop(); }
        dropBarPaused(true);
      }
      function dropResume(){
        if(dropBlocked()){ dropBarPaused(true); return; }
        dropBarPaused(false);
        if(!autoTimer) dropArm();
      }
      dropShow(idx);
      if(pauseBtn){
        dropSyncBtn();
        pauseBtn.addEventListener("click", () => {
          autoUserPaused = !autoUserPaused;
          dropSyncBtn();
          if(autoUserPaused) dropPauseAnim(); else dropReset();
        });
      }
      $$("[data-drop-sheet]", bar).forEach(el => el.addEventListener("click", openDropSheet));
      window.hpDropBar = { show: dropShow, idx: () => idx, count: slides.length, ms: DROP_AUTO_MS,
        reduceMotion: reduceMotion, paused: () => autoUserPaused, remain: () => autoRemain, running: () => !!autoTimer };
      if(!reduceMotion){
        bar.addEventListener("mouseenter", () => { autoHover = true; dropPauseAnim(); });
        bar.addEventListener("mouseleave", () => { autoHover = false; dropResume(); });
        bar.addEventListener("focusin", () => { autoFocus = true; dropPauseAnim(); });
        bar.addEventListener("focusout", () => { autoFocus = false; dropResume(); });
        bar.addEventListener("touchstart", () => { autoTouch = true; dropPauseAnim(); }, { passive: true });
        bar.addEventListener("touchend", () => { autoTouch = false; dropResume(); }, { passive: true });
        bar.addEventListener("touchcancel", () => { autoTouch = false; dropResume(); }, { passive: true });
        document.addEventListener("visibilitychange", () => { if(document.hidden) dropPauseAnim(); else dropResume(); });
        dropReset();
      } else {
        if(pauseBtn) pauseBtn.hidden = true;
        dropBarPaused(true);
      }
    }

    if(sheet && list){
      const dataEl = $("#hpDropData");
      let dropData = null;
      try { dropData = dataEl ? JSON.parse(dataEl.textContent || "") : null; } catch(e){ dropData = null; }
      const dropMeta = hpMetaJson();
      const dropDetail = new Set((dropMeta && dropMeta.detail) || []);
      const DGO_SVG = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>';
      const pctStr = (p) => { const t = (Math.round(p * 10) / 10).toFixed(1); return t.slice(-2) === ".0" ? t.slice(0, -2) : t; };
      /* build.py 가 심은 #hpDropData([id, code, cat, name, img, was, now]) 로 시트 행을 만든다 — 목록은 price-history.json 실제 관측 하락만 */
      function buildDropRows(){
        if(!dropData || !Array.isArray(dropData.items)) return;
        list.innerHTML = "";
        let maxPct = 0, maxDiff = 0, validCount = 0;
        dropData.items.forEach((row) => {
          const id = row[0], code = row[1], cat = row[2], name = row[3], img = row[4], was = Number(row[5]), now = Number(row[6]);
          if(!id || !(was > now) || !(now > 0)) return;
          const diff = was - now, pct = diff / was * 100, pt = pctStr(pct);
          if(pct > maxPct) maxPct = pct;
          if(diff > maxDiff) maxDiff = diff;
          validCount++;
          const b = document.createElement("button");
          b.type = "button";
          b.className = "drops-row";
          b.setAttribute("data-drop-id", id);
          b.setAttribute("data-drop-cat", cat || "");
          if(dropDetail.has(id)) b.setAttribute("data-drop-href", "/p/" + id + ".html");
          b.setAttribute("data-pct", pct.toFixed(4));
          b.setAttribute("data-diff", String(diff));
          b.setAttribute("data-now", String(now));
          b.setAttribute("aria-label", "상품번호 " + code + " " + name + " · " + wonComma(was) + "에서 " + wonComma(now) + "으로 " + pt + "% (-" + wonComma(diff) + ") 인하 · 상세 보기");
          b.innerHTML = '<span class="drops-rank" aria-hidden="true"></span>'
            + '<span class="drops-thumb"><img src="' + esc(img) + '" alt="" width="56" height="56" loading="lazy"></span>'
            + '<span class="drops-body">'
            + '<span class="drops-name"><span class="drops-code">#' + esc(code) + '</span> ' + esc(name) + '</span>'
            + '<span class="drops-prices"><s>' + wonComma(was) + '</s><span class="drops-arr" aria-hidden="true">→</span><b>' + wonComma(now) + '</b></span>'
            + '<span class="drops-badges">'
            + '<span class="drops-badge">-' + pt + '%</span>'
            + '<span class="drops-diff-pill">-' + wonComma(diff) + '</span>'
            + '</span>'
            + '</span>'
            + '<span class="drops-go" aria-hidden="true">' + DGO_SVG + '</span>';
          b.addEventListener("click", () => openDropProduct(b));
          list.appendChild(b);
        });
        const sumEl = $("#dropsSummary", sheet);
        if(sumEl && validCount > 0){
          sumEl.innerHTML =
            '<div class="drops-kpi"><span class="dk-k">인하 상품</span><b class="dk-v">' + validCount + '종</b></div>'
            + '<div class="drops-kpi"><span class="dk-k">최대 인하율</span><b class="dk-v is-accent">-' + pctStr(maxPct) + '%</b></div>'
            + '<div class="drops-kpi"><span class="dk-k">최대 인하액</span><b class="dk-v is-accent">-' + wonComma(maxDiff) + '</b></div>';
        }
      }
      function fmtMd(d){
        const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(d || ""));
        return m ? (Number(m[2]) + "/" + Number(m[3])) : String(d || "");
      }
      let liveBusy = false;
      function syncLiveDrops(){
        if(liveBusy) return;
        liveBusy = true;
        fetch("data/price-history.json?_=" + Math.floor(Date.now() / 60000), { cache: "no-store" })
          .then(r => r.ok ? r.json() : null)
          .then(ph => {
            if(!ph || !ph.history || typeof ph.history !== "object") return;
            setSavedPriceHistory({ ok: true, dates: ph.dates, history: ph.history }, "live");
            const dates = Object.keys(ph.history).filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d) && ph.history[d] && Object.keys(ph.history[d]).length > 0).sort();
            if(dates.length < 2) return;
            const curD = dates[dates.length - 1], prevD = dates[dates.length - 2];
            const prevMd = fmtMd(prevD), curMd = fmtMd(curD);
            if(dropData && dropData.cur === curMd && dropData.prev === prevMd) return;
            const curMap = ph.history[curD] || {}, prevMap = ph.history[prevD] || {};
            const metaById = {};
            if(dropData && Array.isArray(dropData.items)){
              dropData.items.forEach(r => { if(r && r[0]) metaById[r[0]] = r; });
            }
            const nextRows = [];
            Object.keys(curMap).forEach(pid => {
              const cw = curMap[pid], pw = prevMap[pid];
              const now = typeof cw === "object" && cw ? Number(cw.price) : Number(cw);
              const was = typeof pw === "object" && pw ? Number(pw.price) : Number(pw);
              if(!(was > now && now > 0)) return;
              const known = metaById[pid];
              const card = cardById.get(pid);
              const code = known ? known[1] : (card ? (card.getAttribute("data-code") || "") : "");
              const cat = known ? known[2] : (card ? (card.getAttribute("data-cat") || "") : "");
              const name = known ? known[3] : (card ? ((card.querySelector(".p-title") || {}).textContent || pid) : pid);
              const img = known ? known[4] : (card && card.querySelector("img") ? (card.querySelector("img").getAttribute("src") || "") : "");
              nextRows.push([pid, code, cat, name.trim(), img, was, now]);
            });
            if(!nextRows.length) return;
            nextRows.sort((a, b) => ((b[5] - b[6]) / b[5]) - ((a[5] - a[6]) / a[5]));
            const cappedRows = nextRows.slice(0, 40);
            dropData = { prev: prevMd, cur: curMd, total: cappedRows.length, items: cappedRows };
            const sub = $(".drops-sub", sheet);
            if(sub) sub.innerHTML = '<b>' + esc(prevMd) + ' → ' + esc(curMd) + ' 비교</b> · 실제 인하 확인 <b>' + cappedRows.length + '종</b>';
            const cta = $(".hpd-cta", bar);
            if(cta) cta.innerHTML = cappedRows.length + '건 <span aria-hidden="true">→</span>';
            bar.setAttribute("aria-label", "가격 인하 공지 · " + prevMd + " → " + curMd + " 비교 " + cappedRows.length + "건");
            const hpdTrack = $("#hpdTrack", bar);
            if(hpdTrack){
              const topAll = cappedRows;
              hpdTrack.innerHTML = topAll.map((r, i) => {
                const diff = r[5] - r[6], pct = pctStr(diff / r[5] * 100);
                return '<button class="hpd-slide' + (i === 0 ? ' is-on' : '') + '" type="button" data-drop-open="' + esc(r[0]) + '">'
                  + '<span class="hpd-name">' + esc(r[3]) + '</span> '
                  + '<span class="hpd-was"><s>' + wonComma(r[5]) + '</s></span> '
                  + '<span class="hpd-now"><b>' + wonComma(r[6]) + '</b></span> '
                  + '<span class="hpd-pct">-' + pct + '%</span></button>';
              }).join("");
            }
            buildDropRows();
            sortDropRows("pct");
            list.setAttribute("data-count", String(list.children.length));
          })
          .catch(() => {})
          .finally(() => { liveBusy = false; });
      }
      $$("[data-drop-sort]", sheet).forEach(b => b.addEventListener("click", () => sortDropRows(b.getAttribute("data-drop-sort"))));
      buildDropRows();
      sortDropRows("pct");
      list.setAttribute("data-count", String(list.children.length));
      syncLiveDrops();
      document.addEventListener("visibilitychange", () => { if(!document.hidden) syncLiveDrops(); });
    }
  })();

  /* ============ v25.5: GA4 핵심 이벤트 추적 ============
     affiliate_click(store·product_id·location) · search · open_compare · finder_complete · view_item
     — 개인식별정보(PII) 없음: 상품 id·스토어·화면 위치만 전송. gtag 미로드/차단 시에도 조용히 무시. */
  function hpTrk(name, params){
    try { if(typeof window.hpTrack === "function") window.hpTrack(name, params || {}); } catch(e){}
  }
  document.addEventListener("click", e => {
    const t = e.target;
    const a = (t && t.closest) ? t.closest("a[href]") : null;
    if(!a) return;
    const href = a.getAttribute("href") || "";
    const ds = (a.dataset && a.dataset.store) || "";
    let store = "";
    if(ds === "coupang" || href.indexOf("link.coupang.com") >= 0) store = "coupang";
    else if(ds === "toss" || href.indexOf("toss.shopping") >= 0) store = "toss";
    if(!store) return;
    let pid = "";
    const card = a.closest(".p-card");
    if(card && card.dataset.id) pid = card.dataset.id;
    else if(a.closest("#detailModal") && currentDetailId) pid = currentDetailId;
    else {
      const de = a.closest("[data-id]");
      if(de && de.dataset.id) pid = de.dataset.id;
    }
    const loc = a.closest("#detailModal") ? "detail_modal"
      : a.closest(".hero-slide") ? "hero"
      : a.closest("#v12Top10") ? "top10"
      : a.closest("#v12DealCard") ? "deal"
      : a.closest("#homeView") ? "home"
      : a.closest("#bestView") ? "best"
      : a.closest("#shelvesView") ? "shelf"
      : "other";
    hpTrk("affiliate_click", { store: store, product_id: pid, location: loc });
  }, true);

/* v50: 히어로 3칸 퀵 필터(1만 원 이하 · 리뷰 1만+) */
document.addEventListener("click", (e) => {
  const btn = e.target.closest && e.target.closest("[data-hp-quick]");
  if(!btn) return;
  const kind = btn.getAttribute("data-hp-quick");
  const allSec = document.getElementById("allSection") || document.getElementById("products") || document.querySelector(".controls");
  if(kind === "under10k"){
    const b = document.getElementById("budgetSel");
    if(b){
      const opt = Array.from(b.options).find(o => o.value === "10000" || /1만/.test(o.text));
      if(opt){ b.value = opt.value; b.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    if(allSec) allSec.scrollIntoView({ behavior: "smooth", block: "start" });
  } else if(kind === "rev10k"){
    const s = document.getElementById("sortSel");
    if(s){
      const opt = Array.from(s.options).find(o => /rev/i.test(o.value) || /리뷰/.test(o.text));
      if(opt){ s.value = opt.value; s.dispatchEvent(new Event("change", { bubbles: true })); }
    }
    if(allSec) allSec.scrollIntoView({ behavior: "smooth", block: "start" });
  }
});

/* =====================================================================
   하루픽 2세대 경량 홈 — 클라이언트 즉시 렌더러 (build_slim_demo.py 가
   index.html 의 메인 IIFE 끝 `})();` 직전에 주입한다. IIFE 내부 스코프
   (cards · cardById · origOrder · shelves · applySort · applyFilter …) 를 그대로 쓴다.

   · 정적 포함: SEO 필수 TOP 10 카드 + 18개 카테고리 메타(선반 헤드·고르는 기준·개수)
   · 나머지 713종 카드: data/categories/{cat}.json 샤드에서 로드 →
     IntersectionObserver 로 화면 근처 선반 우선 렌더 + rAF 12장 청크 렌더
   · 검색·필터 진입 시 남은 선반 전부 백그라운드 프리패치
   ===================================================================== */
(function(){
  if(!window.fetch || !window.Promise) return;   // 구형 브라우저는 정적 TOP 10 만으로 동작
  var metaEl = document.getElementById("hpSlimMeta");
  if(!metaEl) return;
  var META = {};
  try { META = JSON.parse(metaEl.textContent || "{}"); } catch(e) { return; }
  var TRENDS = META.trends || {};
  var DETAIL = new Set(META.detail || []);
  var COUNTS = META.counts || {};
  var LABELS = META.labels || {};
  var CHUNK = 12;
  var loaded = new Set();
  var loading = new Map();

  /* ---------- v24.1: 해시 딥링크 (#{id}) — /all/ · 공유 링크에서 온 상품 카드로 확실히 이동 ----------
     /all/ 의 detailPage=false 상품 링크는 /#{id} 로 온다. 슬림 홈은 그 카드가 샤드에서 나중에 그려지므로
     id → 카테고리(#hpSlimMeta.idcat)를 찾아 해당 샤드를 최우선 로드 → 카드 생성 후 기존 focusCardFromHash 로
     탭 전환·스무스 스크롤·강조 테두리(deep-target + 2.4s hp-hash-target)까지 마무리한다. */
  var IDCAT = (function(){
    var out = {};
    var src = META.idcat || {};
    for(var k in src){
      String(src[k] || "").split(",").forEach(function(id){ if(id) out[id] = k; });
    }
    return out;
  })();
  function hashTargetId(){
    var h = (location.hash || "").slice(1);
    try { h = decodeURIComponent(h); } catch(e){}
    if(!h) return null;
    if(h.indexOf("p-") === 0 && !IDCAT[h]) h = h.slice(2);
    if(!h) return null;
    if(typeof cardById !== "undefined" && cardById.has(h)) return h;
    if(IDCAT[h]) return h;
    return null;
  }
  function revealHashTarget(id){
    var tries = 0;
    (function attempt(){
      var c = (typeof cardById !== "undefined" ? cardById.get(id) : null)
        || document.getElementById("p-" + id) || document.getElementById(id);
      if(c && c.classList){
        if(typeof focusCardFromHash === "function" && focusCardFromHash(id)){
          /* focusCardFromHash: 탭 전환 + smooth scroll + .deep-target(3.2s) */
        } else {
          try { c.scrollIntoView({ behavior: "smooth", block: "center" }); } catch(e){ c.scrollIntoView(); }
          c.classList.add("deep-target");
          setTimeout(function(){ c.classList.remove("deep-target"); }, 3200);
        }
        c.classList.add("hp-hash-target");
        setTimeout(function(){ c.classList.remove("hp-hash-target"); }, 2400);
        return;
      }
      if(tries++ < 50) setTimeout(attempt, 70);
    })();
  }
  function goHash(){
    var id = hashTargetId();
    if(!id) return false;
    var cat = IDCAT[id] || (typeof cardById !== "undefined" && cardById.has(id) ? cardById.get(id).dataset.cat : null);
    if(cat && !loaded.has(cat)){
      ensureShelf(cat).then(function(){ revealHashTarget(id); });
    } else {
      revealHashTarget(id);
    }
    return true;
  }

  function eT(v){ return String(v == null ? "" : v).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
  function eA(v){ return eT(v).replace(/"/g,"&quot;"); }
  function fmtWon(n){ return String(Math.round(Number(n))).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "원"; }
  function numStr(n){ return String(n == null ? "" : n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  function mdShort(d){ var s = String(d == null ? "" : d); return s.length >= 10 ? s.slice(5, 7) + "/" + s.slice(8, 10) : ""; }

  /* ---------- build.py render_store_row / render_button / render_card 의 JS 포트 ---------- */
  function tossActive(p){
    var t = p && p.toss;
    return (t && typeof t.url === "string" && t.url) ? t : null;
  }
  function deliveryLabel(s){
    var l = String(s.delivery || "").trim();
    if(l) return l;
    var fee = s.shippingFee || 0;
    return fee ? ("배송비 " + fmtWon(fee)) : "";
  }
  function tossPriceKnown(toss){
    return typeof toss.price === "number" && !isNaN(toss.price);
  }
  function storeBtn(key, name, url, price, store, fee, cheaper){
    var cls = "store-btn " + key + (cheaper ? " is-cheaper" : "");
    var parts = [];
    parts.push('<a class="' + cls + '" href="' + eA(url) + '" target="_blank" rel="sponsored noopener noreferrer" data-store="' + key + '"');
    parts.push(' aria-label="' + eA(name + " " + fmtWon(price) + (cheaper ? " 더 저렴" : "")) + '">');
    parts.push('<span class="store-name">' + name + '</span>');
    parts.push('<span class="store-price">' + fmtWon(price) + '</span>');
    var label = deliveryLabel(store);
    if(label) parts.push('<span class="store-delivery">' + eT(label) + '</span>');
    if(cheaper) parts.push('<span class="store-badge">더 저렴</span>');
    parts.push('</a>');
    return parts.join("");
  }
  function renderStoreRow(p){
    var toss = tossActive(p);
    if(!toss) return null;
    var cFee = Number(p.shippingFee || 0) || 0;
    if(!tossPriceKnown(toss)){
      var delivery = deliveryLabel(toss);
      var note = String(toss.label || "").trim();
      var aria = ["토스 가격 확인", note, delivery].filter(Boolean).join(" · ");
      var title = (note ? note + " · " : "") + "앱에서 가격 확인";
      var tp = [];
      tp.push('<a class="store-btn toss" href="' + eA(toss.url) + '" target="_blank" rel="sponsored noopener noreferrer" data-store="toss" data-price-state="app"');
      tp.push(' aria-label="' + eA(aria) + '" title="' + eA(title) + '">');
      tp.push('<span class="store-name">토스</span>');
      tp.push('<span class="store-price">가격 확인</span>');
      if(note) tp.push('<span class="store-label">' + eT(note) + '</span>');
      if(delivery) tp.push('<span class="store-delivery">' + eT(delivery) + '</span>');
      tp.push('</a>');
      return [
        '        <div class="store-row" role="group" aria-label="쿠팡·토스 상품 보기">',
        "        " + storeBtn("coupang", "쿠팡", p.link, Number(p.price), p, cFee, false),
        "        " + tp.join(""),
        "        </div>"
      ].join("\n");
    }
    var tFee = Number(toss.shippingFee || 0) || 0;
    var cTotal = Number(p.price) + cFee, tTotal = Number(toss.price) + tFee;
    return [
      '        <div class="store-row" role="group" aria-label="쿠팡·토스 실결제 기준 가격 비교">',
      "        " + storeBtn("coupang", "쿠팡", p.link, Number(p.price), p, cFee, cTotal < tTotal),
      "        " + storeBtn("toss", "토스", toss.url, Number(toss.price), toss, tFee, tTotal < cTotal),
      "        </div>"
    ].join("\n");
  }
  function renderButton(b){
    var cls = eA(b["class"] || "btn"), text = eT(b.text || ""), url = eA(b.url || ""), rel = eA(b.rel || "noopener");
    return '<a class="' + cls + '" href="' + url + '" target="_blank" rel="' + rel + '">' + text + '</a>';
  }
  function heartSvg(){
    try { if(typeof ICON !== "undefined" && ICON.heart) return ICON.heart; } catch(e) {}
    return '<svg class="ico ico-heart" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.6l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/></svg>';
  }
  function renderCardJS(p){
    var kind = p.kind || "ad";
    var cid = p.id;
    var code = p.code != null ? String(p.code) : "";
    var attrs = [];
    attrs.push('data-code="' + eA(code) + '"');
    if(kind === "ad"){
      attrs.push('data-con="' + eA(p.con || "") + '"');
      if(p.unitPrice) attrs.push('data-unit="' + eA(p.unitPrice) + '"');
      attrs.push('data-id="' + eA(cid) + '"');
      attrs.push('data-cat="' + eA(p.cat) + '"');
      attrs.push('data-kind="' + eA(kind) + '"');
      attrs.push('data-price="' + eA(p.price != null ? String(p.price) : "") + '"');
      attrs.push('data-reviews="' + (p.reviews == null ? "" : eA(String(p.reviews))) + '"');
      attrs.push('data-band="' + eA(p.band || "") + '"');
      attrs.push('data-search="' + eA(p.search || "") + '"');
      attrs.push('data-sit="' + eA((p.situations || []).join(",")) + '"');
      attrs.push('data-pass="' + eA((p.passTags || []).join(",")) + '"');
    } else {
      attrs.push('data-id="' + eA(cid) + '"');
      attrs.push('data-cat="' + eA(p.cat) + '"');
      attrs.push('data-kind="' + eA(kind) + '"');
      attrs.push('data-price=""'); attrs.push('data-reviews=""'); attrs.push('data-band=""');
      attrs.push('data-search="' + eA(p.search || "") + '"');
      attrs.push('data-sit=""'); attrs.push('data-pass=""');
    }
    var out = [];
    out.push('<article class="p-card" ' + attrs.join(" ") + '>');
    out.push('        <div class="p-thumb">');
    out.push('        <img src="' + eA(p.img) + '" alt="' + eA(p.imgAlt || p.name) + '" loading="lazy">');
    var badges = (p.badges || []).map(function(b){ return '<span class="' + eA(b["class"] || "") + '">' + eT(b.text || "") + '</span>'; }).join("");
    out.push('        <div class="p-badges">' + badges + '</div>');
    out.push('        <button class="heart" type="button" data-save="' + eA(cid) + '" aria-label="찜하기" aria-pressed="false">' + heartSvg() + '</button>');
    if(code) out.push('        <span class="p-code" aria-label="상품번호 ' + eA(code) + '">#' + eT(code) + '</span>');
    out.push("        </div>");
    out.push('        <div class="p-info">');
    out.push('        <div class="p-top"><span class="p-cat">' + eT(p.catLabel || p.cat || "") + '</span>'
      + '<button class="quick-view" type="button" data-open="' + eA(cid) + '">빠른 보기 →</button></div>');
    out.push('        <h3 class="p-title">' + eT(p.name) + '</h3>');
    var priceCls = p.priceClass ? ("p-price " + p.priceClass) : "p-price";
    out.push('        <div class="p-price-row"><span class="' + eA(priceCls) + '">' + eT(p.priceText || "") + '</span></div>');
    if(kind === "ad" && p.updatedAt && mdShort(p.updatedAt)){
      out.push('        <div class="p-checked">가격·리뷰 ' + eT(mdShort(p.updatedAt)) + ' 기준</div>');
    }
    var trend = TRENDS[cid];
    if(trend){
      var tcls = trend < 0 ? "down" : "up";
      var ttext = trend < 0 ? ("이전 대비 ▼" + numStr(Math.abs(Math.trunc(trend))) + "원") : ("이전 대비 ▲" + numStr(Math.trunc(trend)) + "원");
      out.push('        <div class="p-trend ' + tcls + '">' + ttext + '</div>');
    }
    if(kind === "ad"){
      if(p.unitPrice) out.push('        <div class="p-unit" data-unit="' + eA(p.unitPrice) + '">' + eT(p.unitPrice) + '</div>');
      out.push('        <div class="p-meta">' + eT(p.meta || "") + '</div>');
      var tags = p.tags || [], styles = p.tagStyles || [];
      if(tags.length){
        var spans = tags.map(function(t, i){ return '<span class="' + eA(i < styles.length ? styles[i] : "tag") + '">' + eT(t) + '</span>'; }).join(" ");
        out.push('        <div class="p-tags">' + spans + '</div>');
      }
      if(p.fit) out.push('        <p class="p-fit">' + eT(p.fit) + '</p>');
      if(p.con) out.push('        <p class="p-con">' + eT(String(p.con).replace(/^단점:\s*/, "").trim()) + '</p>');
    } else {
      if(p.meta) out.push('        <div class="p-meta">' + eT(p.meta) + '</div>');
      var relCats = p.relatedCats || [];
      if(relCats.length){
        var btns = relCats.map(function(rc){
          var label = LABELS[rc] || rc;
          var cnt = COUNTS[rc] || 0;
          return '<button type="button" class="rel-link" data-goto-cat="' + eA(rc) + '">' + eT(label) + ' ' + cnt + '종 보기 →</button>';
        });
        out.push('        <p class="p-rel">관련 상품: ' + btns.join(" · ") + '</p>');
      }
    }
    out.push('        <div class="btn-row">');
    var buttons = p.buttons || [];
    if(kind === "ad"){
      if(tossActive(p)){
        out.push(renderStoreRow(p));
      } else if(buttons.length){
        out.push("        " + renderButton(buttons[0]));
      }
      if(DETAIL.has(cid)) out.push('        <a class="btn p-detail" href="/p/' + eA(cid) + '.html">상세 비교 →</a>');
      for(var i = 1; i < buttons.length; i++) out.push("        " + renderButton(buttons[i]));
    } else {
      buttons.forEach(function(b){ out.push("        " + renderButton(b)); });
    }
    out.push("        </div>");
    out.push("        </div>");
    out.push("        </article>");
    return out.join("\n");
  }

  /* ---------- 선반 렌더 ---------- */
  function gridFor(cat){
    var sec = document.querySelector('#shelvesView [data-shelf="' + cat + '"]');
    return sec ? sec.querySelector(".p-grid") : null;
  }
  function schedule(fn){
    if(window.requestAnimationFrame) window.requestAnimationFrame(fn);
    else setTimeout(fn, 16);
  }
  var refreshQueued = false;
  function afterShelf(){
    if(refreshQueued) return;
    refreshQueued = true;
    schedule(function(){
      refreshQueued = false;
      try {
        var idx = 0;
        shelves.forEach(function(sh){ $$(".p-card", sh).forEach(function(c){ origOrder.set(c, idx++); }); });
        if(typeof SS_INDEX !== "undefined") SS_INDEX = null;   // 검색 제안 인덱스 재계산
        updateChipCounts();
        buildCatSheet();
        applySort();
        applyFilter();
        updateSavedUI();
        renderTop10();
        // v25: 최근 본 상품 트레이 · 신규 도구 셀렉트(단가 계산·교체일 .ics·가격 흐름) 카탈로그 갱신
        if(typeof renderRecent === "function") renderRecent();
        if(typeof ucRefreshCatalog === "function") ucRefreshCatalog();
        if(typeof icsRefreshCatalog === "function") icsRefreshCatalog();
        if(typeof pcRefreshCatalog === "function") pcRefreshCatalog();
        if(loaded.has("info")){ var fb = document.getElementById("infoFallback"); if(fb && fb.parentNode) fb.parentNode.removeChild(fb); }
        // v24: 샤드로 카드가 늘었으니 계산기·검색 시트·3초 맞춤 픽·히어로를 최신 DOM 기준으로 갱신
        if(typeof calcRefreshCatalog === "function") calcRefreshCatalog();
        if(typeof ftyFillCounts === "function") ftyFillCounts();
        if(typeof sfsOnCatalogChange === "function") sfsOnCatalogChange();
        if(typeof buildFtyPassOpts === "function") buildFtyPassOpts();
        if(typeof syncFtyUI === "function") syncFtyUI();
        if(typeof renderQsKeywords === "function") renderQsKeywords();
        if(typeof qsRender === "function") qsRender();
        var allLoaded = loaded.size >= shelves.length;
        if(typeof renderHero === "function"){
          /* v25 CLS: renderHero 는 확장(heroExpanded) 전에는 정적 슬라이드를 유지한다 */
          renderHero();
        }
        if(allLoaded && typeof initV11Deal === "function") initV11Deal();
      } catch(err) {
        if(window.console) console.warn("[hp-slim] refresh", err);
      }
    });
  }
  function reorderShelf(cat, items){
    var grid = gridFor(cat);
    if(!grid) return;
    var byId = new Map(Array.prototype.map.call(grid.querySelectorAll(".p-card"), function(c){ return [c.dataset.id, c]; }));
    items.forEach(function(p){ var el = byId.get(p.id); if(el) grid.appendChild(el); });   // 카탈로그 순서로 재배치
  }
  function appendChunks(grid, items, start){
    return new Promise(function(resolve){
      function step(){
        if(start >= items.length){ resolve(); return; }
        var end = Math.min(items.length, start + CHUNK);
        var frag = document.createDocumentFragment();
        for(var i = start; i < end; i++){
          var html = renderCardJS(items[i]);
          var tpl = document.createElement("template");
          tpl.innerHTML = html;
          var el = tpl.content.firstElementChild;
          if(el){
            if(!el.id && el.dataset && el.dataset.id) el.id = "p-" + el.dataset.id;   // v24.1: #id 딥링크·document.getElementById 호환
            frag.appendChild(el);
            cards.push(el);
            cardById.set(el.dataset.id, el);
          }
        }
        grid.appendChild(frag);
        start = end;
        schedule(step);
      }
      step();
    });
  }
  function ensureShelf(cat){
    if(loaded.has(cat)) return Promise.resolve();
    if(loading.has(cat)) return loading.get(cat);
    var pr = fetch("data/categories/" + encodeURIComponent(cat) + ".json", { cache: "force-cache" })
      .then(function(r){ if(!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function(obj){
        var items = obj.items || [];
        var grid = gridFor(cat);
        if(!grid) return;
        var have = new Set(Array.prototype.map.call(grid.querySelectorAll(".p-card"), function(c){ return c.dataset.id; }));
        var todo = items.filter(function(p){ return !have.has(p.id); });
        return appendChunks(grid, todo, 0).then(function(){ reorderShelf(cat, items); });
      })
      .then(function(){ loaded.add(cat); loading.delete(cat); afterShelf(); })
      .catch(function(err){ loading.delete(cat); if(window.console) console.warn("[hp-slim] shelf fail", cat, err); });
    loading.set(cat, pr);
    return pr;
  }

  /* ---------- IntersectionObserver: 화면 근처 선반 우선 ---------- */
  var queueAll = [];
  function prefetchAll(){
    // 순차(동시 2) 백그라운드 로드 — filter/search 진입 또는 홈 첫 화면 보강용
    var cats = shelves.map(function(s){ return s.dataset.shelf; }).filter(function(c){ return !loaded.has(c) && !loading.has(c); });
    var running = 0, cursor = 0;
    function next(){
      while(running < 2 && cursor < cats.length){
        (function(c){ running++; ensureShelf(c).then(function(){ running--; next(); }); })(cats[cursor++]);
      }
    }
    next();
  }
  function start(){
    goHash();   // v24.1: /#id 로 들어온 경우 해당 카테고리 샤드를 최우선으로 받는다
    window.addEventListener("hashchange", goHash);
    if("IntersectionObserver" in window){
      var io = new IntersectionObserver(function(entries){
        entries.forEach(function(en){
          if(en.isIntersecting){
            io.unobserve(en.target);
            ensureShelf(en.target.dataset.shelf);
          }
        });
      }, { rootMargin: "800px 0px" });
      shelves.forEach(function(sh){ io.observe(sh); });
    } else {
      prefetchAll();
    }
    // 검색·필터를 쓰기 시작하면 전체 선반 필요 → 백그라운드 프리패치
    var started = false;
    function kick(){
      if(started) return; started = true;
      if(window.requestIdleCallback) window.requestIdleCallback(prefetchAll, { timeout: 1500 });
      else setTimeout(prefetchAll, 300);
    }
    if(q) q.addEventListener("input", kick, { passive: true });
    document.addEventListener("click", function(e){
      var t = e.target && e.target.closest ? e.target.closest("[data-more],[data-goto-cat],[data-sit-chip],[data-chip],[data-tab],[data-menu-pass]") : null;
      if(!t) return;
      var cat = t.getAttribute("data-more") || t.getAttribute("data-goto-cat");
      if(!cat){
        var tab = t.getAttribute("data-tab");
        if(tab && META.counts && tab in META.counts) cat = tab;
      }
      if(cat) ensureShelf(cat);
      kick();
    }, true);
    // 홈 모드(선반 숨김)에서는 IO 가 안 뜨므로 오늘의 맞대결 카테고리만 먼저 받고, 나머지는 유휴 시간에 채운다
    if(typeof isHomeMode === "function" && isHomeMode()){
      try {
        if(typeof HERO_PAIRS !== "undefined" && typeof kstToday === "function"){
          var pinfo = kstToday(), pn = HERO_PAIRS.length;
          if(pn){
            var tp = HERO_PAIRS[((pinfo.dayNum % pn) + pn) % pn];
            [tp.a, tp.b].forEach(function(id){ var pc = IDCAT[id]; if(pc) ensureShelf(pc); });
          }
        }
      } catch(err){}
      kick();
    } else prefetchAll();
  }
  if(document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
  window.__hpSlim = { ensureShelf: ensureShelf, prefetchAll: prefetchAll, loaded: loaded, refresh: afterShelf, goHash: goHash, reveal: revealHashTarget };
})();
})();