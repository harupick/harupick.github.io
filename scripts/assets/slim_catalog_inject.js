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
        buildCatGrid();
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
        // 홈 픽·정보 카드가 이제 로드됐으면 채운다 (비어 있을 때만)
        var picks = $("#homePicks"), info = $("#homeInfo");
        if(picks && !picks.children.length && typeof PICK_IDS !== "undefined"){
          PICK_IDS.forEach(function(id){ var c = cloneCard(id, { pill: "에디터 픽" }); if(c) picks.appendChild(c); });
        }
        if(info && !info.children.length && typeof INFO_IDS !== "undefined"){
          INFO_IDS.forEach(function(id){ var c = cloneCard(id); if(c) info.appendChild(c); });
        }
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
