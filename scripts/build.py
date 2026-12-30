#!/usr/bin/env python3
"""알뜰마켓 정적 사이트 빌더 (Python 3 표준 라이브러리만 사용).

단일 원본 data/products.json 에서 index.html 의
  - 상품 선반(전체 카드 HTML + /p/{id}.html 상세 비교 내부 링크)
  - JSON-LD (#products / #articles)
  - 카운트·메타 설명·상단·하단 제휴 고지
  - sitemap.xml
  - guide/*.html 의 /p/ 상세 비교 링크
를 결정론적으로 재생성한다.

사용법:
  python3 scripts/build.py          # 재빌드 (변경된 파일만 기록)
  python3 scripts/build.py --check  # 재생성 결과와 현재 파일이 다르면 exit 1 (CI/검증용)

멀티 스토어(쿠팡 vs 토스쇼핑 쉐어링크) 지원:
  상품 객체에 선택 필드
    "toss": { "url": "https://toss.shopping/_m/...", "price": 18900 | null, "checkedDate": "2026-12-24",
              "shippingFee": 0, "delivery": "내일도착·늦으면보상", "label": "토스 대체 상품" }
  가 있으면 카드에 쿠팡·토스 2-스토어 버튼을 렌더링한다.
  - toss.price 가 숫자면 `쿠팡 {price}원 | 토스 {toss.price}원` 비교 버튼을 렌더링하고
    실결제 체감가(price + shippingFee)가 더 낮은 쪽에만 `더 저렴` 배지를 붙인다.
  - toss.price 가 null 이면(토스 웹에 가격 미노출) 가격 비교·`더 저렴` 배지 없이
    쿠팡 가격 버튼 + `토스 가격 확인` 버튼(확인된 배송 라벨·선택 label)만 렌더링한다.
    가짜 가격·추정 가격·추정 배지는 절대 넣지 않는다.
  toss.url 이 없으면 기존 쿠팡 버튼만 렌더링한다(빈 버튼 없음).
  toss 링크가 1개 이상이면 상·하단 제휴 고지에 토스쇼핑 쉐어링크를 자동 병기한다.

가격 변동 시그널:
  data/price-history.json 에 날짜가 2일 이상 쌓이고 직전 기록 대비 가격이 다를 때만
  카드에 `이전 대비 ▼N원` / `▲N원` 한 줄을 표시한다. (Day-1 스냅샷뿐이면 표시 없음)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://harupick.github.io"

# ---------------------------------------------------------------------------
# v24: 초경량 홈(2세대 속도 개선 엔진)
#   index.html = 얇은 셸(헤드·히어로·모달·하단바) + SEO 필수 정적 TOP 10 카드 + 18개 선반 메타
#                + 축약 JSON-LD(TOP 10) + #hpSlimMeta JSON
#   CSS·JS      = scripts/assets/app.css · app.js(+ slim_catalog_inject.js) → assets/app.<sha8>.css|js
#   나머지 713종 = data/categories/{cat}.json 샤드 → 브라우저 IntersectionObserver + rAF 12장 청크 렌더
# ---------------------------------------------------------------------------
SLIM_TOP10_MIN_REVIEWS = 3000
SLIM_TOP10_COUNT = 10
ASSET_DIRNAME = "assets"
ASSET_SRC_DIR = Path(__file__).resolve().parent / "assets"
ASSET_CSS_SRC = ASSET_SRC_DIR / "app.css"
ASSET_JS_SRC = ASSET_SRC_DIR / "app.js"
ASSET_INJECT_SRC = ASSET_SRC_DIR / "slim_catalog_inject.js"
ASSET_CSS_RE = re.compile(r'<link rel="stylesheet" href="assets/app\.[0-9a-f]{8}\.css">')
ASSET_JS_RE = re.compile(r'<script src="assets/app\.[0-9a-f]{8}\.js" defer></script>')
SLIM_META_RE = re.compile(r'(<script type="application/json" id="hpSlimMeta">)(.*?)(</script>)', re.S)

HEART_SVG = (
    '<svg class="ico ico-heart" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.6l-1-1a5.5 5.5 0 0 0-7.8 7.8l1 1L12 21.2l7.8-7.8 1-1a5.5 5.5 0 0 0 0-7.8z"/>'
    "</svg>"
)

WEBSITE_LD = {
    "@type": "WebSite",
    "@id": f"{SITE}/#website",
    "url": f"{SITE}/",
    "name": "알뜰마켓",
    "alternateName": "알뜰마켓",
    "description": "생활용품·가전·식품의 가격·리뷰·단위가격·장단점을 비교해 나에게 맞는 상품 선택을 돕는 알뜰마켓",
    "inLanguage": "ko-KR",
}


class BuildError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# escaping helpers (keep text clean; escape only what HTML needs)
# ---------------------------------------------------------------------------
def esc_text(value) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(value) -> str:
    return esc_text(value).replace('"', "&quot;")


def fmt_count(v) -> str:
    """v26.3: 화면용 개수 표기 — 1,000종처럼 천 단위 쉼표."""
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    return str(v)


# ---------------------------------------------------------------------------
# data helpers
# ---------------------------------------------------------------------------
def load_data(root: Path) -> dict:
    path = root / "data" / "products.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "harupick.products":
        raise BuildError("data/products.json schema must be 'harupick.products'")
    if not isinstance(data.get("products"), list) or not isinstance(data.get("info"), list):
        raise BuildError("data/products.json must contain products[] and info[]")
    if not isinstance(data.get("categories"), list):
        raise BuildError("data/products.json must contain categories[]")
    return data


CATEGORY_GUIDES_PATH = "data/category-guides.json"
_CAT_GUIDES_CACHE: dict | None = None
P_BUYCHECKS_PATH = "data/p-buychecks.json"
_P_BUYCHECKS_CACHE: dict | None = None


def load_p_buychecks(root: Path | None = None) -> dict:
    """v26.9: /p/ 60종 상품별 '구매 전 체크 3줄' (data/p-buychecks.json) → {product_id: [3줄]}.

    카테고리 공통 체크(data/category-guides.json)가 주방세제에 열원 호환·우유에 에어프라이어처럼
    상품과 엉키는 문제를 상품 단위 체크로 교정한다. 항목이 없으면 apply_detail_v266 이 카테고리 체크로 폴백.
    """
    global _P_BUYCHECKS_CACHE
    if _P_BUYCHECKS_CACHE is not None and root is None:
        return _P_BUYCHECKS_CACHE
    r = root or ROOT
    out: dict = {}
    try:
        obj = json.loads((r / P_BUYCHECKS_PATH).read_text(encoding="utf-8"))
        for pid, checks in (obj.get("products") or {}).items():
            rows = [str(x).strip() for x in (checks or []) if str(x).strip()]
            if len(rows) == 3:
                out[str(pid)] = rows
    except Exception:
        out = {}
    if root is None:
        _P_BUYCHECKS_CACHE = out
    return out


def load_category_guides(root: Path | None = None) -> dict:
    """v26.6: 카테고리별 '구매 전 체크 3줄' (data/category-guides.json) → {cat_id: [3줄]}."""
    global _CAT_GUIDES_CACHE
    if _CAT_GUIDES_CACHE is not None and root is None:
        return _CAT_GUIDES_CACHE
    r = root or ROOT
    f = r / CATEGORY_GUIDES_PATH
    out: dict = {}
    try:
        obj = json.loads(f.read_text(encoding="utf-8"))
        for cid, g in (obj.get("categories") or {}).items():
            checks = [str(x).strip() for x in (g.get("checks") or []) if str(x).strip()]
            if checks:
                out[cid] = checks
    except Exception:
        out = {}
    if root is None:
        _CAT_GUIDES_CACHE = out
    return out


def compute_counts(data: dict) -> dict:
    cats = data["categories"]
    return {
        "products": len(data["products"]),
        "info": len(data["info"]),
        "total": len(data["products"]) + len(data["info"]),
        "categories": len(cats),
    }


def category_counts(data: dict) -> dict:
    """광고 상품 + 정보 글을 카테고리별로 센다(정보 카테고리 포함)."""
    counts = {c["id"]: 0 for c in data["categories"]}
    for item in data["products"] + data["info"]:
        if item["cat"] not in counts:
            raise BuildError(f"unknown category id: {item['cat']} ({item['id']})")
        counts[item["cat"]] += 1
    return counts


def sync_counts(data: dict) -> dict:
    """counts / categories[].count 를 실제 목록에서 다시 계산해 맞춘다(in place)."""
    counts = compute_counts(data)
    cc = category_counts(data)
    data["counts"] = counts
    for c in data["categories"]:
        c["count"] = cc[c["id"]]
    return data


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------------------
# v26: 고정 상품번호(#001~#1,000) — data/product-codes.json 원장
#   · 번호는 상품 id 에 영구 고정된다(기존 상품 번호는 절대 바뀌지 않음) · 신규 상품만 맨 뒤에 append
#   · products.json 각 상품에 code 필드를 채워 카드(data-code)·샤드·검색·딥링크가 같은 번호를 쓴다
# ---------------------------------------------------------------------------
PRODUCT_CODES_SCHEMA = "harupick.product-codes"
PRODUCT_CODES_PATH = "data/product-codes.json"


def md_of(date_str) -> str:
    """'2026-12-24' → '12/24' (카드·상세의 확인일 표기)."""
    if not isinstance(date_str, str) or len(date_str) < 10:
        return ""
    return f"{date_str[5:7]}/{date_str[8:10]}"


def sync_product_codes(root: Path, data: dict) -> dict[str, str]:
    """고정 상품번호 원장을 읽어 신규 상품만 뒤에 append 하고 products[].code 를 채운다(in place)."""
    f = root / PRODUCT_CODES_PATH
    by_code: dict[str, str] = {}
    if f.is_file():
        try:
            obj = json.loads(f.read_text(encoding="utf-8"))
            by_code = {str(k): str(v) for k, v in (obj.get("codes") or {}).items()}
        except Exception:
            by_code = {}
    by_id = {pid: code for code, pid in by_code.items()}
    used = {int(c) for c in by_code if c.isdigit()}
    next_n = (max(used) if used else 0) + 1
    for p in data["products"]:
        pid = p["id"]
        code = by_id.get(pid)
        if not code:
            code = f"{next_n:03d}"
            next_n += 1
            by_code[code] = pid
            by_id[pid] = code
        p["code"] = code
    return {p["id"]: p["code"] for p in data["products"]}


def product_codes_obj(data: dict) -> dict:
    """data/product-codes.json 본문 — codes(번호→id) + byId(id→번호)."""
    by_code = {p["code"]: p["id"] for p in data["products"] if p.get("code")}
    codes = {k: by_code[k] for k in sorted(by_code, key=lambda x: int(x))}
    return {
        "schema": PRODUCT_CODES_SCHEMA,
        "version": 1,
        "site": SITE,
        "updatedAt": data.get("updatedAt"),
        "digits": 3,
        "count": len(codes),
        "note": "알뜰마켓 고정 상품번호 원장 — 번호는 상품 id 에 영구 고정되며 신규 상품만 맨 뒤에 추가된다. 검색: 042 / #042 / 번호 42 · 링크: /?code=042",
        "codes": codes,
        "byId": {p["id"]: p["code"] for p in data["products"] if p.get("code")},
    }


CACHE_DIRNAME = ".build-cache"
MANIFEST_VERSION = 2
CATALOG_INDEX_SCHEMA = "harupick.catalog-index"
CATALOG_CATEGORY_SCHEMA = "harupick.category"
CATALOG_VERSION = 1


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def product_hash(p: dict) -> str:
    return _sha(json.dumps(p, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def load_manifest(root: Path) -> dict | None:
    path = root / CACHE_DIRNAME / "build-manifest.json"
    if not path.is_file():
        return None
    try:
        m = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(m, dict) or m.get("version") != MANIFEST_VERSION:
        return None
    return m


def save_manifest(root: Path, manifest: dict) -> None:
    path = root / CACHE_DIRNAME / "build-manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# v26.5 속도: --fast / --assets-only — 내용 해시 지문으로 자산만 바뀐 경우를 자동 감지
# ---------------------------------------------------------------------------
FAST_FINGERPRINT_FILES = ("data/products.json", "data/product-codes.json", "data/price-history.json",
                          "data/catalog-index.json", "index.html", "all/index.html")


def fast_inputs_fingerprint(root: Path) -> dict:
    """비(非)자산 입력의 내용 SHA-256 지문 — scripts/assets/* 만 바뀐 상태인지 싸게 판별한다.

    products.json·product-codes·price-history·catalog-index·index.html·all/index.html·guide/*.html·p/*.html
    의 내용을 해시한다(파일 mtime 이 아니라 내용 기준이라 같은 초에 두 번 고쳐도 정확).
    """
    h = hashlib.sha256()
    for rel in FAST_FINGERPRINT_FILES:
        f = root / rel
        h.update(rel.encode("utf-8") + b"\0")
        h.update(hashlib.sha256(f.read_bytes()).digest() if f.is_file() else b"-")
    for sub in ("guide", "p"):
        d = root / sub
        for f in (sorted(d.glob("*.html")) if d.is_dir() else []):
            h.update(f"{sub}/{f.name}".encode("utf-8") + b"\0")
            h.update(hashlib.sha256(f.read_bytes()).digest())
    return {"sha": h.hexdigest()}


def build_assets_only(root: Path = ROOT) -> int:
    """v26.5 속도: scripts/assets/* 만 수정했을 때의 최단 경로(≈0.05초).

    해시 자산(app.<sha8>.css|js) + .asset-history.json + index.html 의 자산 링크만 갱신한다.
    자산을 참조하는 파일은 index.html 뿐이라(data·guide·/p/·샤드·sitemap·sw.js 는 해시 자산명을 쓰지 않음)
    데이터 재파싱·index 재렌더를 건너뛴다 — 결과는 증분 빌드와 바이트 동일.
    """
    t0 = time.perf_counter()
    bundle = compute_asset_bundle()
    index_path = root / "index.html"
    index_before = index_path.read_text(encoding="utf-8")
    # v4 알뜰마켓 홈·리다이렉트 페이지는 해시 자산(app.<sha8>.css|js) 링크를 쓰지 않는다.
    if is_v4_index(index_before) or is_redirect_index(index_before):
        index_after = index_before
    else:
        index_after = apply_asset_links(index_before, bundle)
    asset_updates, stale_assets = compute_asset_updates(root, bundle)
    changed: list[str] = []
    for f, b in asset_updates.items():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
        changed.append(f"assets/{f.name}")
    for f in stale_assets:
        changed.append(f"assets/{f.name} (stale)")
        try:
            f.unlink()
        except OSError:
            pass
    if index_before != index_after:
        index_path.write_text(index_after, encoding="utf-8")
        changed.append("index.html")
    manifest = load_manifest(root)
    if manifest is not None:
        manifest["assets"] = {"css": bundle["css_name"], "js": bundle["js_name"]}
        manifest["today"] = kst_today()["label"]
        manifest["fast_inputs"] = fast_inputs_fingerprint(root)
        manifest["savedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        save_manifest(root, manifest)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"built(assets-only): assets css={bundle['css_name']} js={bundle['js_name']} · {elapsed_ms:.0f} ms")
    for c in changed:
        print("  updated " + c)
    if not changed:
        print("no changes")
    return 0


def build_fast(root: Path = ROOT) -> int:
    """v26.5 --fast: 입력 지문이 직전 빌드와 같으면 자산만 확인한다.

    - 변경 없음 → 자산 링크·해시만 확인하고 즉시 종료(0.05초대)
    - CSS/JS(scripts/assets/*)만 변경 → build_assets_only(0.05초대)
    - 데이터·가이드·/p/·index 등이 바뀜 → 기존 증분 빌드(build_incremental)로 자동 라우팅
    """
    manifest = load_manifest(root)
    if (manifest and manifest.get("fast_inputs") == fast_inputs_fingerprint(root)
            and manifest.get("today") == kst_today()["label"]):
        return build_assets_only(root)
    return build_incremental(root)


def detail_link_map_hash(data: dict, root: Path, p_ids: set[str] | None = None) -> str:
    ids = p_ids if p_ids is not None else p_page_ids(root)
    pairs = sorted(
        (p["link"], p["id"]) for p in data["products"]
        if p.get("kind") == "ad" and p.get("detailPage") and p["id"] in ids
    )
    return _sha(json.dumps(pairs, ensure_ascii=False))


def toss_active(p: dict) -> dict | None:
    t = p.get("toss")
    if isinstance(t, dict) and t.get("url"):
        return t
    return None


def toss_products(data: dict) -> list[dict]:
    return [p for p in data["products"] if toss_active(p)]


def load_price_history(root: Path) -> dict:
    path = root / "data" / "price-history.json"
    if not path.exists():
        return {}
    try:
        hist = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(hist.get("history"), dict) or not isinstance(hist.get("dates"), list):
        return {}
    return hist


def price_trends(hist: dict) -> dict:
    """날짜 기록이 2일 이상이고 직전 기록 대비 가격이 다를 때만 {id: delta}."""
    dates = sorted(d for d in (hist.get("dates") or []) if isinstance(d, str))
    if len(dates) < 2:
        return {}
    out = {}
    history = hist.get("history") or {}
    ids = set()
    for d in dates:
        day = history.get(d)
        if isinstance(day, dict):
            ids.update(day.keys())
    for pid in sorted(ids):   # v26.7: set 순서(PYTHONHASHSEED) 비결정 → 정렬해 build --check IN SYNC 보장
        series = []
        for d in dates:
            day = history.get(d)
            rec = day.get(pid) if isinstance(day, dict) else None
            price = rec.get("price") if isinstance(rec, dict) else None
            if isinstance(price, (int, float)) and not isinstance(price, bool):
                series.append(price)
        if len(series) >= 2 and series[-1] != series[-2]:
            out[pid] = series[-1] - series[-2]
    return out


# ---------------------------------------------------------------------------
# v26.8: 실측 하락 공지배너(#hpDropBar) + 전체 목록 시트(#dropSheet)
#   data/price-history.json 의 직전 관측 스냅샷 → 최신 관측 스냅샷에서 가격이
#   내려간 '광고' 상품만 계산한다. 가짜 % 0 · 하락 0건이면 배너·시트를 렌더하지 않는다.
# ---------------------------------------------------------------------------
DROP_BAR_MAX = 40     # v43: TOP 5 제한 해제 → 시트 전체(최대 40건)를 배너에서 모두 순환(1 / N 일치)
DROP_SHEET_MAX = 40   # 전체 목록 시트 상한(현재 데이터 ~10건)
DROP_CODE_RE = re.compile(
    r"^(?:[A-Z]{1,6}-[A-Z0-9\-]*\d[A-Z0-9\-]*|[A-Z]{1,6}\d{2,}[A-Z0-9]*|[A-Z]{1,4}\d{1,4})$")
DROP_UNIT_RE = re.compile(
    r"^\d+(?:[.,]\d+)?(?:W|GB|TB|MB|mAh|L|ml|mL|kg|g|mm|cm|m|개|매|입|겹|팩|롤|병|캔|회|P|p|매입|구)$")


def drop_pct_text(pct: float) -> str:
    """8.54 → '8.5' · 2.00 → '2' (카드 배지와 같은 소수 1자리 반올림)."""
    s = f"{pct:.1f}"
    return s[:-2] if s.endswith(".0") else s


def drop_short_name(p: dict, max_len: int = 20) -> str:
    """배너용 짧은 상품명 — 쉼표 뒤 옵션·+ 구성품·모델코드·단위를 덜어내고 단어 경계로 자른다."""
    name = (p.get("name") or "").strip()
    brand = (p.get("brand") or "").strip()
    s = name.split(",")[0]
    s = re.split(r"\s+[+＋]\s+", s)[0]
    s = re.sub(r"\([^)]*\)", " ", s)
    toks = [t for t in s.split() if not (DROP_CODE_RE.match(t) or DROP_UNIT_RE.match(t))]
    s = re.sub(r"\s+", " ", " ".join(toks)).strip()
    if brand and s and not s.startswith(brand):
        s = f"{brand} {s}".strip()
    if len(s) > max_len:
        cut = s[: max_len - 1]
        if " " in cut:
            head = cut.rsplit(" ", 1)[0].strip()
            if len(head) >= 8:
                cut = head
        s = cut.rstrip(" ·,+") + "…"
    return s or name[:max_len]


def drop_compare_pair(hist: dict) -> tuple[str, str] | None:
    """가격 인하 비교에 쓸 (직전 관측일, 최신 관측일) 쌍.
    v26.13: 관측일마다 스냅샷 크기가 다르다(어떤 날은 신규 1종만 적재). 최신 날짜 스냅샷이 직전 날짜와
    겹치는 상품이 하나도 없으면 최신 두 날짜만 비교했을 때 인하 0건이 되므로, 최신 날짜부터 거슬러
    올라가 두 스냅샷에 모두 실제 가격이 있는 상품이 하나 이상인 쌍을 고른다.
    (예: 12/27 1종 스냅샷이 12/26과 겹치지 않으면 12/25→12/26 비교를 유지)"""
    dates = sorted(d for d in (hist.get("dates") or []) if isinstance(d, str))
    history = hist.get("history") or {}
    for i in range(len(dates) - 1, 0, -1):
        cur = history.get(dates[i])
        prev = history.get(dates[i - 1])
        if not isinstance(cur, dict) or not isinstance(prev, dict):
            continue
        for pid, rec_c in cur.items():
            rec_p = prev.get(pid)
            if not isinstance(rec_c, dict) or not isinstance(rec_p, dict):
                continue
            now_raw, was_raw = rec_c.get("price"), rec_p.get("price")
            if (isinstance(now_raw, (int, float)) and not isinstance(now_raw, bool)
                    and isinstance(was_raw, (int, float)) and not isinstance(was_raw, bool)):
                return dates[i - 1], dates[i]
    return None


DROP_MIN_PCT = 2.0    # v26.15: 인하율 2% 미만 소액 변동(-60원·-90원 등)은 배너·/drops/ 잡음이라 제외


def drop_movers(data: dict, root: Path, hist: dict) -> dict:
    """직전 관측일 → 최신 관측일 스냅샷에서 가격이 내려간 광고 상품 목록(하락률 내림차순).

    v26.15: 인하율 DROP_MIN_PCT(%) 미만의 소액 변동은 제외한다. 제외 후 0건이면
    호출부(render_drop_banner·render_drop_sheet)가 빈 블록 → 배너·시트 자동 숨김.
    rawTotal 은 기준미만 포함 원래 인하 건수(참고용).
    """
    out = {"prevDate": "", "date": "", "items": [], "total": 0, "rawTotal": 0}
    pair = drop_compare_pair(hist)
    if not pair:
        return out
    prev_date, cur_date = pair
    history = hist.get("history") or {}
    cur = history.get(cur_date) or {}
    prev = history.get(prev_date) or {}
    by_id = {p["id"]: p for p in data["products"]}
    items: list[dict] = []
    raw_counts = 0
    for pid in sorted(cur.keys()):
        p = by_id.get(pid)
        if not p or p.get("kind") != "ad":
            continue
        rec_c = cur.get(pid) if isinstance(cur.get(pid), dict) else {}
        rec_p = prev.get(pid) if isinstance(prev.get(pid), dict) else {}
        now_raw, was_raw = rec_c.get("price"), rec_p.get("price")
        if isinstance(now_raw, bool) or isinstance(was_raw, bool):
            continue
        if not isinstance(now_raw, (int, float)) or not isinstance(was_raw, (int, float)):
            continue
        now, was = int(round(now_raw)), int(round(was_raw))
        if was <= 0 or now <= 0 or now >= was:
            continue
        diff = was - now
        pct = diff / was * 100
        raw_counts += 1
        if pct < DROP_MIN_PCT:
            continue
        detail = f"/p/{pid}.html" if (p.get("detailPage") and (root / "p" / f"{pid}.html").is_file()) else ""
        items.append({
            "id": pid,
            "code": str(p.get("code") or ""),
            "cat": p.get("cat") or "",
            "name": p.get("name") or "",
            "short": drop_short_name(p),
            "img": p.get("img") or "",
            "was": was,
            "now": now,
            "diff": diff,
            "pct": pct,
            "pctText": drop_pct_text(pct),
            "reviews": p.get("reviews") if isinstance(p.get("reviews"), int) else 0,
            "detail": detail,
        })
    items.sort(key=lambda it: (-it["pct"], -it["reviews"], -it["diff"], it["id"]))
    out["prevDate"], out["date"] = prev_date, cur_date
    out["rawTotal"] = raw_counts
    out["items"] = items[:DROP_SHEET_MAX]
    out["total"] = len(out["items"])
    return out


def render_drop_banner(data: dict, root: Path, hist: dict) -> str:
    """v26.8 상단 1줄 공지배너 — 하락률 상위 DROP_BAR_MAX건을 정적 슬라이드로(CLS 0 · JS 없이도 첫 장 노출).
    · 배지('실측 하락')·CTA('전체 N건 →')는 슬라이드 밖 공통 요소 · 슬라이드 버튼 텍스트 자체가 접근성 이름
    · index.html 250KB 예산: 인라인 SVG·중복 문구를 최소화한다."""
    mv = drop_movers(data, root, hist)
    items, total = mv["items"], mv["total"]
    if not items:
        return ""
    prev_md, cur_md = md_of(mv["prevDate"]), md_of(mv["date"])
    slides = []
    for i, it in enumerate(items):
        slides.append(
            f'<button class="hpd-slide{" is-on" if i == 0 else ""}" type="button" data-drop-sheet>'
            f'<span class="hpd-code">#{esc_text(it["code"])}</span>'
            f'<span class="hpd-name">{esc_text(it["short"])}</span>'
            f'<span class="hpd-prices"><s>{it["was"]:,}원</s><i>→</i><b>{it["now"]:,}원</b></span>'
            f'<span class="hpd-pct">{it["pctText"]}%</span>'
            f'</button>'
        )
    return (
        f'<section class="hp-dropbar" id="hpDropBar" aria-label="가격 인하 공지 · {prev_md} → {cur_md} 비교 {total}건">\n'
        '  <span class="hpd-badge">가격 인하</span>\n'
        '  <div class="hpd-track" id="hpdTrack">\n'
        + "".join(f"    {s}\n" for s in slides)
        + '  </div>\n'
        f'  <button class="hpd-cta" type="button" data-drop-sheet>{total}건 <span aria-hidden="true">→</span></button>\n'
        '  <button class="hpd-pause" id="hpdPause" type="button" aria-label="자동 넘김 일시정지" aria-pressed="false">'
        '<svg class="hpd-pico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true">'
        '<path d="M8 5v14M16 5v14" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/></svg></button>\n'
        '  <span class="hpd-prog" id="hpdProg" aria-hidden="true"><i class="hpd-prog-fill" id="hpdProgFill"></i></span>\n'
        '</section>'
    )


def render_drop_sheet(data: dict, root: Path, hist: dict) -> str:
    """v26.9 '오늘 내린 상품' 전체 목록 시트 껍데기 + 행 데이터 JSON(#hpDropData).
    · 행 HTML·요약 KPI 는 app.js 가 #hpDropData 로 만들어 인하율순/인하금액순/낮은가격순 재정렬한다."""
    mv = drop_movers(data, root, hist)
    items, total = mv["items"], mv["total"]
    if not items:
        return ""
    prev_md, cur_md = md_of(mv["prevDate"]), md_of(mv["date"])
    rows = [[it["id"], it["code"], it["cat"], it["name"], it["img"], it["was"], it["now"]] for it in items]
    blob = json.dumps({"prev": prev_md, "cur": cur_md, "total": total, "items": rows},
                      ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return (
        f'<script type="application/json" id="hpDropData">{blob}</script>\n'
        '<div class="modal" id="dropSheet" aria-hidden="true">\n'
        '  <div class="modal-backdrop" data-close></div>\n'
        '  <div class="sheet drops-sheet" role="dialog" aria-modal="true" aria-labelledby="dropsTitle">\n'
        '    <header class="drops-head">\n'
        '      <span class="drops-kicker">알뜰마켓 가격 트래커</span>\n'
        '      <h2 class="drops-title" id="dropsTitle">오늘 내린 상품</h2>\n'
        f'      <p class="drops-sub"><b>{prev_md} → {cur_md} 비교</b> · 실제 인하 확인 <b>{total}종</b></p>\n'
        '      <button class="modal-close" type="button" data-close aria-label="닫기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>\n'
        '    </header>\n'
        '    <div class="drops-summary" id="dropsSummary" aria-label="가격 인하 요약"></div>\n'
        '    <div class="drops-sort" role="group" aria-label="정렬 기준">\n'
        '      <button class="drops-chip is-on" type="button" data-drop-sort="pct" aria-pressed="true">인하율순 (%)</button>\n'
        '      <button class="drops-chip" type="button" data-drop-sort="diff" aria-pressed="false">인하금액순 (원)</button>\n'
        '      <button class="drops-chip" type="button" data-drop-sort="price" aria-pressed="false">낮은가격순</button>\n'
        '    </div>\n'
        '    <div class="drops-list" id="dropsList" aria-label="오늘 내린 상품 목록"></div>\n'
        f'    <p class="drops-note">알뜰마켓 가격 기록(price-history.json)의 {prev_md}·{cur_md} 실제 관측값 기준이며, 현재 판매가와 다를 수 있어요.</p>\n'
        '    <div class="modal-foot"><a class="sheet-close-btn" href="/drops/" style="text-decoration:none">전체 페이지로 보기 →</a> <button class="sheet-close-btn" type="button" data-close>닫기</button></div>\n'
        '  </div>\n'
        '</div>'
    )


# ---------------------------------------------------------------------------
# card rendering
# ---------------------------------------------------------------------------
def p_page_ids(root: Path) -> set[str]:
    return {f.stem for f in (root / "p").glob("*.html") if f.name != "index.html"}


def detail_ids(root: Path, data: dict, p_ids: set[str] | None = None) -> set[str]:
    """detailPage=true 이고 p/{id}.html 가 실제로 있는 상품 ID."""
    ids = p_ids if p_ids is not None else p_page_ids(root)
    out = set()
    for p in data["products"]:
        if p.get("detailPage") and p.get("id") in ids:
            out.add(p["id"])
    return out


def fmt_won(n: int) -> str:
    return f"{int(n):,}원"


def delivery_label(store: dict) -> str:
    label = (store.get("delivery") or "").strip()
    fee = store.get("shippingFee") or 0
    if label:
        return label
    if fee:
        return f"배송비 {int(fee):,}원"
    return ""


def toss_price_known(toss: dict) -> bool:
    """toss.price 가 실제로 확인된 숫자인지(웹 미노출 = null 이면 False)."""
    price = toss.get("price")
    return isinstance(price, (int, float)) and not isinstance(price, bool)


def render_store_row(p: dict) -> str:
    """쿠팡 vs 토스 2-스토어 버튼.

    toss.price 가 숫자면 실결제 체감가(price + shippingFee)를 비교해 낮은 쪽에만 `더 저렴` 배지를 붙이고,
    toss.price 가 null 이면(토스 웹 가격 미노출) 비교·배지 없이 `토스 가격 확인` 버튼만 렌더링한다.
    """
    toss = toss_active(p)
    if not toss:
        raise BuildError(f"render_store_row called without toss: {p['id']}")
    if p.get("price") is None or not isinstance(p.get("price"), (int, float)):
        raise BuildError(f"toss requires numeric product price: {p['id']}")
    price = toss.get("price")
    if price is not None and not toss_price_known(toss):
        raise BuildError(f"toss.price must be numeric or null: {p['id']}")
    c_fee = int(p.get("shippingFee") or 0)

    def btn(store_key: str, name: str, url: str, price: int, store: dict, fee: int, cheaper: bool) -> str:
        cls = f"store-btn {store_key}" + (" is-cheaper" if cheaper else "")
        parts = [
            f'<a class="{cls}" href="{esc_attr(url)}" target="_blank" rel="sponsored noopener noreferrer" data-store="{store_key}"',
            f' aria-label="{name} {fmt_won(price)}' + (" 더 저렴" if cheaper else "") + f'">',
            f'<span class="store-name">{name}</span>',
            f'<span class="store-price">{fmt_won(price)}</span>',
        ]
        label = delivery_label(store)
        if label:
            parts.append(f'<span class="store-delivery">{esc_text(label)}</span>')
        if cheaper:
            parts.append('<span class="store-badge">더 저렴</span>')
        parts.append("</a>")
        return "".join(parts)

    if not toss_price_known(toss):
        # 토스 웹에는 금액이 없다: 가짜 가격·`더 저렴` 배지 없이 `토스 가격 확인` 버튼만.
        delivery = delivery_label(toss)
        note = (toss.get("label") or "").strip()
        aria = " · ".join(x for x in ("토스 가격 확인", note, delivery) if x)
        title = (note + " · " if note else "") + "앱에서 가격 확인"
        toss_parts = [
            f'<a class="store-btn toss" href="{esc_attr(toss["url"])}" target="_blank" rel="sponsored noopener noreferrer" data-store="toss" data-price-state="app"',
            f' aria-label="{esc_attr(aria)}" title="{esc_attr(title)}">',
            '<span class="store-name">토스</span>',
            '<span class="store-price">가격 확인</span>',
        ]
        if note:
            toss_parts.append(f'<span class="store-label">{esc_text(note)}</span>')
        if delivery:
            toss_parts.append(f'<span class="store-delivery">{esc_text(delivery)}</span>')
        toss_parts.append("</a>")
        lines = [
            '        <div class="store-row" role="group" aria-label="쿠팡·토스 상품 보기">',
            "        " + btn("coupang", "쿠팡", p["link"], int(p["price"]), p, c_fee, False),
            "        " + "".join(toss_parts),
            "        </div>",
        ]
        return "\n".join(lines)

    t_fee = int(toss.get("shippingFee") or 0)
    c_total = int(p["price"]) + c_fee
    t_total = int(toss["price"]) + t_fee
    c_cheaper = c_total < t_total
    t_cheaper = t_total < c_total

    lines = [
        '        <div class="store-row" role="group" aria-label="쿠팡·토스 실결제 기준 가격 비교">',
        "        " + btn("coupang", "쿠팡", p["link"], int(p["price"]), p, c_fee, c_cheaper),
        "        " + btn("toss", "토스", toss["url"], int(toss["price"]), toss, t_fee, t_cheaper),
        "        </div>",
    ]
    return "\n".join(lines)


def render_button(b: dict) -> str:
    cls = esc_attr(b.get("class", "btn"))
    text = esc_text(b.get("text", ""))
    url = esc_attr(b.get("url", ""))
    rel = esc_attr(b.get("rel", "noopener"))
    return f'<a class="{cls}" href="{url}" target="_blank" rel="{rel}">{text}</a>'


def card_con_line(p: dict) -> str:
    """v26.2.1: 카드 '아쉬운 점' 1줄 — '단점:' 라벨은 CSS 칩(::before)으로 옮기고 본문만 남긴다(데이터 con 은 그대로)."""
    return re.sub(r"^단점:\s*", "", p.get("con") or "").strip()


def card_con_weak(p: dict) -> str:
    """v26.2.1: TOP 10 '아쉬운 점' 1줄 — con 에서 단점 본문만(패스 조건 제외)."""
    return card_con_line(p).split("· 패스:")[0].strip()


def render_card(p: dict, cats: dict, dcounts: dict, detail: set[str], trends: dict,
                cat_short: dict | None = None) -> str:
    kind = p.get("kind", "ad")
    cid = p["id"]
    code = str(p.get("code") or "")
    attrs = []
    attrs.append(f'data-code="{esc_attr(code)}"')
    if kind == "ad":
        attrs.append(f'data-con="{esc_attr(p.get("con") or "")}"')
        if p.get("unitPrice"):
            attrs.append(f'data-unit="{esc_attr(p["unitPrice"])}"')
        attrs.append(f'data-id="{esc_attr(cid)}"')
        attrs.append(f'data-cat="{esc_attr(p["cat"])}"')
        attrs.append(f'data-kind="{esc_attr(kind)}"')
        attrs.append(f'data-price="{esc_attr(str(p["price"]) if p.get("price") is not None else "")}"')
        rev = p.get("reviews")
        attrs.append(f'data-reviews="{"" if rev is None else esc_attr(str(rev))}"')
        attrs.append(f'data-band="{esc_attr(p.get("band") or "")}"')
        attrs.append(f'data-search="{esc_attr(p.get("search") or "")}"')
        attrs.append(f'data-sit="{esc_attr(",".join(p.get("situations") or []))}"')
        attrs.append(f'data-pass="{esc_attr(",".join(p.get("passTags") or []))}"')
    else:
        attrs.append(f'data-id="{esc_attr(cid)}"')
        attrs.append(f'data-cat="{esc_attr(p["cat"])}"')
        attrs.append(f'data-kind="{esc_attr(kind)}"')
        attrs.append('data-price=""')
        attrs.append('data-reviews=""')
        attrs.append('data-band=""')
        attrs.append(f'data-search="{esc_attr(p.get("search") or "")}"')
        attrs.append('data-sit=""')
        attrs.append('data-pass=""')

    out = []
    out.append(f'<article class="p-card" {" ".join(attrs)}>')
    out.append('        <div class="p-thumb">')
    out.append(f'        <img src="{esc_attr(p["img"])}" alt="{esc_attr(p.get("imgAlt") or p["name"])}" loading="lazy">')
    badges = "".join(
        f'<span class="{esc_attr(b.get("class", ""))}">{esc_text(b.get("text", ""))}</span>'
        for b in (p.get("badges") or [])
    )
    out.append(f'        <div class="p-badges">{badges}</div>')
    out.append(
        f'        <button class="heart" type="button" data-save="{esc_attr(cid)}" aria-label="찜하기" aria-pressed="false">{HEART_SVG}</button>'
    )
    if code:
        out.append(f'        <span class="p-code" aria-label="상품번호 {esc_attr(code)}">#{esc_text(code)}</span>')
    out.append("        </div>")
    out.append('        <div class="p-info">')
    out.append(
        f'        <div class="p-top"><span class="p-cat">{esc_text((cat_short or cats).get(p["cat"], p.get("catLabel", "")))}</span>'
        f'<button class="quick-view" type="button" data-open="{esc_attr(cid)}">빠른 보기 →</button></div>'
    )
    out.append(f'        <h3 class="p-title">{esc_text(p["name"])}</h3>')
    price_cls = ("p-price " + p["priceClass"]) if p.get("priceClass") else "p-price"
    out.append(f'        <div class="p-price-row"><span class="{esc_attr(price_cls)}">{esc_text(p.get("priceText") or "")}</span></div>')
    if kind == "ad" and md_of(p.get("updatedAt")):
        out.append(f'        <div class="p-checked">가격·리뷰 {md_of(p.get("updatedAt"))} 기준</div>')


    trend = trends.get(cid)
    if trend:
        tcls = "down" if trend < 0 else "up"
        ttext = f"이전 대비 ▼{abs(int(trend)):,}원" if trend < 0 else f"이전 대비 ▲{int(trend):,}원"
        out.append(f'        <div class="p-trend {tcls}">{ttext}</div>')

    if kind == "ad":
        if p.get("unitPrice"):
            out.append(f'        <div class="p-unit" data-unit="{esc_attr(p["unitPrice"])}">{esc_text(p["unitPrice"])}</div>')
        out.append(f'        <div class="p-meta">{esc_text(p.get("meta") or "")}</div>')
        tags = p.get("tags") or []
        styles = p.get("tagStyles") or []
        if tags:
            spans = " ".join(
                f'<span class="{esc_attr(styles[i] if i < len(styles) else "tag")}">{esc_text(t)}</span>'
                for i, t in enumerate(tags)
            )
            out.append(f'        <div class="p-tags">{spans}</div>')
        if p.get("fit"):
            out.append(f'        <p class="p-fit">{esc_text(p["fit"])}</p>')
        if p.get("con"):
            out.append(f'        <p class="p-con">{esc_text(card_con_line(p))}</p>')
    else:
        if p.get("meta"):
            out.append(f'        <div class="p-meta">{esc_text(p["meta"])}</div>')
        rel_cats = p.get("relatedCats") or []
        if rel_cats:
            btns = []
            for rc in rel_cats:
                label = cats.get(rc, rc)
                cnt = dcounts.get(rc, 0)
                btns.append(
                    f'<button type="button" class="rel-link" data-goto-cat="{esc_attr(rc)}">{esc_text(label)} {cnt}종 보기 →</button>'
                )
            out.append('        <p class="p-rel">관련 상품: ' + " · ".join(btns) + "</p>")

    out.append('        <div class="btn-row">')
    buttons = p.get("buttons") or []
    if kind == "ad":
        if toss_active(p):
            out.append(render_store_row(p))
        elif buttons:
            out.append("        " + render_button(buttons[0]))
        if cid in detail:
            out.append(f'        <a class="btn p-detail" href="/p/{esc_attr(cid)}.html">상세 비교 →</a>')
        for b in buttons[1:]:
            out.append("        " + render_button(b))
    else:
        for b in buttons:
            out.append("        " + render_button(b))
    out.append("        </div>")
    out.append("        </div>")
    out.append("        </article>")
    return "\n".join(out)


def render_info_fallback(items: list[dict], cats: dict) -> str:
    """v25: 18 절약·경제 정보 정적 폴백 — JS 샤드 렌더 전(no-JS · 정적 본문 QA)에도 정보 글 링크 4편을 보여 준다.
    slim_catalog_inject.js 가 info 샤드를 그린 뒤 #infoFallback 을 제거한다."""
    out = ['        <div class="info-fallback" id="infoFallback" aria-label="절약·경제 정보 글 목록">']
    for p in items:
        url = ""
        for b in (p.get("buttons") or []):
            if b.get("url"):
                url = b["url"]
                break
        meta = p.get("meta") or "순수 정보 글"
        out.append(
            f'          <a class="info-fb-item" href="{esc_attr(url)}" target="_blank" rel="noopener">'
            f'<strong>{esc_text(p["name"])}</strong><span class="info-fb-meta">{esc_text(meta)}</span>'
            f'<span class="info-fb-go">글 보기 →</span></a>'
        )
    out.append('        </div>')
    return "\n".join(out)


def render_shelf_section(i: int, cat: dict, items: list[dict], cats: dict, dcounts: dict,
                         detail: set[str], trends: dict, info_fallback: list[dict] | None = None,
                         cat_short: dict | None = None) -> str:
    """카테고리 선반 1개 HTML (기존 render_shelves 루프 본문 그대로).
    v53 표시 라벨: 카테고리 data에 `short`(짧은 표시명)가 있으면 선반 제목·카드 카테고리 칩에 short를 쓴다."""
    cid = cat["id"]
    disp = cat.get("short") or cat["label"]
    grid_cls = "p-grid doc" if cid == "info" else "p-grid shop"
    lines = []
    lines.append(f'    <!-- Shelf {cat.get("num") or i + 1}: {cat["label"]} -->')
    lines.append(f'    <section class="shelf" data-shelf="{esc_attr(cid)}">')
    lines.append('      <div class="shelf-head">')
    lines.append("        <div>")
    if cid == "info":
        # v26.4(표기 정리): 정보 선반은 상품 번호가 아니라 글 모음 — '18' 빈 번호 대신 '정보' 라벨
        lines.append(
            f'          <div class="shelf-title-row"><span class="shelf-num shelf-num-info">정보</span> <h2>{esc_text(cat["label"])}</h2></div>'
        )
    else:
        lines.append(
            f'          <div class="shelf-title-row"><span class="shelf-num">{esc_text(cat.get("num") or f"{i + 1:02d}")}</span> <h2>{esc_text(disp)}</h2></div>'
        )
    if cat.get("sub"):
        lines.append(f'          <p class="shelf-sub">{esc_text(cat["sub"])}</p>')
    rel = cat.get("rel")
    if rel and rel.get("target"):
        lines.append(
            f'          <p class="shelf-rel">관련 정보 글: <button type="button" class="rel-link" data-open="{esc_attr(rel["target"])}">{esc_text(rel.get("label") or "")}</button></p>'
        )
    lines.append("        </div>")
    lines.append(
        f'        <button class="more-btn" type="button" data-more="{esc_attr(cid)}">전체 {dcounts.get(cid, 0)}{"편" if cid == "info" else ""} →</button>'
    )
    lines.append("      </div>")
    guide = load_category_guides().get(cid) or cat.get("guide") or []
    if guide:
        lines.append('      <details class="shelf-guide" data-guide="buy-check-3">')
        lines.append('        <summary><span class="sg-k">고르는 기준</span><span class="sg-sep" aria-hidden="true"> · </span><span class="sg-t">구매 전 체크 3줄</span></summary>')
        # v26.6: 250KB 슬림 예산 — 구매 전 체크 3줄은 한 줄로 압축 출력
        lines.append("        <ol>" + "".join(f"<li>{esc_text(g)}</li>" for g in guide[:3]) + "</ol>")
        lines.append("      </details>")
    lines.append("")
    lines.append(f'      <div class="{grid_cls}">')
    if cid == "info" and not items and info_fallback:
        lines.append(render_info_fallback(info_fallback, cats))
    for p in items:
        lines.append(render_card(p, cats, dcounts, detail, trends, cat_short=cat_short))
    lines.append("      </div>")
    lines.append("    </section>")
    return "\n".join(lines)


def shelf_fingerprint(cat: dict, items: list[dict], dcounts: dict, detail: set[str], trends: dict,
                      hashes: dict | None = None) -> str:
    """선반 1개를 다시 그려야 하는지 판단하는 지문(카테고리 메타·상품 해시·상세링크 유무·가격추이·개수)."""
    rel_counts = {}
    for p in items:
        for rc in (p.get("relatedCats") or []):
            rel_counts[rc] = dcounts.get(rc, 0)
    payload = {
        "cat": cat,
        "guides": load_category_guides().get(cat["id"]),
        "own": dcounts.get(cat["id"], 0),
        "rel": rel_counts,
        "items": [(hashes or {}).get(p["id"]) or product_hash(p) for p in items],
        "detail": [p["id"] in detail for p in items],
        "trends": [trends.get(p["id"]) for p in items],
    }
    return _sha(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def slim_base_score(p: dict, trends: dict):
    """v25.4 정적 TOP 10 — 런타임 JS top10BaseScore(리뷰 log10×10 + 확인된 가격 하락 가산)의 파이썬 동일식.

    제휴처 연결 여부(토스)는 추천 순위의 이해상충을 막기 위해 점수에 반영하지 않는다(10분 슬롯 지터도 없음).
    """
    rev = p.get("reviews")
    if not isinstance(rev, (int, float)) or isinstance(rev, bool) or rev < SLIM_TOP10_MIN_REVIEWS:
        return None
    score = math.log10(max(rev, 1)) * 10.0
    delta = trends.get(p["id"])
    if delta and delta < 0:
        prev = (p.get("price") or 0) - delta
        rate = (-delta) / prev * 100.0 if prev else 0.0
        score += 4 + rate * 0.6
    # 제휴처 연결 여부는 순위 점수에 반영하지 않음: 추천 순위의 이해상충 방지
    return score


def pick_top10(data: dict, trends: dict) -> list[str]:
    """카테고리별 1종(리뷰 3,000+ 후보) → 상위 10개 분야 대표 10종 id."""
    best: dict[str, tuple] = {}
    for p in data["products"]:
        if p.get("kind") != "ad":
            continue
        cat = p.get("cat")
        if not cat or cat == "info":
            continue
        s = slim_base_score(p, trends)
        if s is None:
            continue
        cur = best.get(cat)
        key = (s, p.get("reviews") or 0)
        if cur is None or key > (cur[0], cur[1]) or (key == (cur[0], cur[1]) and p["id"] < cur[2]):
            best[cat] = (s, p.get("reviews") or 0, p["id"])
    ranked = sorted(best.values(), key=lambda t: (-t[0], t[2]))
    return [t[2] for t in ranked[:SLIM_TOP10_COUNT]]


def render_slim_shelves(data: dict, root: Path, trends: dict, top10_ids: list[str]) -> str:
    """v24 초경량 선반: 13개 쇼핑 카테고리(+info) 메타(선반 헤드·고르는 기준·개수) + 정적 카드 TOP 10장만.
    나머지 카드는 data/categories/{cat}.json 샤드에서 slim_catalog_inject.js 가 즉시 렌더한다."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
    cat_short = {c["id"]: (c.get("short") or c["label"]) for c in data["categories"]}
    dcounts = category_counts(data)
    detail = detail_ids(root, data)
    top10_set = set(top10_ids)
    by_cat: dict[str, list[dict]] = {c["id"]: [] for c in data["categories"]}
    for p in data["products"] + data["info"]:
        if p["id"] in top10_set and p["cat"] in by_cat:
            by_cat[p["cat"]].append(p)
    lines = ['  <div id="shelvesView" data-slim="1">',
             '    <noscript><p class="slim-noscript">카테고리별 전체 목록은 <a href="/all/">전체 상품 목록</a>에서 볼 수 있어요.</p></noscript>']
    for i, cat in enumerate(data["categories"]):
        lines.append("")
        lines.append(render_shelf_section(i, cat, by_cat[cat["id"]], cats, dcounts, detail, trends,
                                           info_fallback=(data.get("info") if cat["id"] == "info" else None),
                                           cat_short=cat_short))
    lines.append("  </div>")
    return "\n".join(lines)


def render_shelves(data: dict, root: Path, trends: dict, cache: dict | None = None) -> str:
    """cache 가 주어지면 지문이 같고 캐시 파일이 있는 카테고리 선반은 재렌더 없이 재사용(증분)."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
    cat_short = {c["id"]: (c.get("short") or c["label"]) for c in data["categories"]}
    dcounts = category_counts(data)
    detail = cache.get("detail") if cache is not None and cache.get("detail") is not None else detail_ids(root, data)
    by_cat: dict[str, list[dict]] = {c["id"]: [] for c in data["categories"]}
    for p in data["products"] + data["info"]:
        by_cat[p["cat"]].append(p)

    lines = ['  <div id="shelvesView">']
    for i, cat in enumerate(data["categories"]):
        cid = cat["id"]
        items = by_cat[cid]
        section = None
        if cache is not None:
            fp = shelf_fingerprint(cat, items, dcounts, detail, trends, hashes=cache.get("hashes"))
            cache.setdefault("fingerprints", {})[cid] = fp
            old_fp = (cache.get("old") or {}).get(cid)
            cache_file = cache["dir"] / f"{cid}.html"
            if (not cache.get("full")) and old_fp == fp and cache_file.is_file():
                cached = cache_file.read_text(encoding="utf-8")
                if cached.startswith("    <!-- Shelf") and cached.rstrip().endswith("</section>"):
                    section = cached
                    cache.setdefault("reused", []).append(cid)
            if section is None:
                section = render_shelf_section(i, cat, items, cats, dcounts, detail, trends, cat_short=cat_short)
                cache.setdefault("dirty", []).append(cid)
                cache["dir"].mkdir(parents=True, exist_ok=True)
                cache_file.write_text(section, encoding="utf-8")
        else:
            section = render_shelf_section(i, cat, items, cats, dcounts, detail, trends, cat_short=cat_short)
        lines.append("")
        lines.append(section)
    lines.append("  </div>")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# JSON-LD
# ---------------------------------------------------------------------------
def product_description(p: dict) -> str:
    fit = (p.get("fit") or "").strip()
    con = (p.get("con") or "").strip()
    return (fit + " " + con).strip()


def render_jsonld(data: dict) -> str:
    counts = compute_counts(data)
    items = []
    for i, p in enumerate(data["products"], 1):
        items.append({
            "@type": "ListItem",
            "position": i,
            "item": {
                "@type": "Product",
                "name": p["name"],
                "brand": {"@type": "Brand", "name": p.get("brand") or ""},
                "description": product_description(p),
                "image": p["imgUrl"],
                "url": p["link"],
                "category": p["catLabel"],
                "offers": {
                    "@type": "Offer",
                    "price": str(p["price"]),
                    "priceCurrency": "KRW",
                    # 실시간 재고를 확인하지 않으므로 availability 단정(예: InStock)을 넣지 않는다.
                    "url": p["link"],
                },
            },
        })
    articles = []
    for i, p in enumerate(data["info"], 1):
        articles.append({
            "@type": "ListItem",
            "position": i,
            "item": {
                "@type": "Article",
                "name": p["name"],
                "url": p["link"],
                "image": p["imgUrl"],
                "articleSection": p["catLabel"],
            },
        })
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            WEBSITE_LD,
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#products",
                "name": f"알뜰마켓 비교 상품 {fmt_count(counts['products'])}종 이상",
                "numberOfItems": counts["products"],
                "itemListOrder": "https://schema.org/ItemListOrderAscending",
                "itemListElement": items,
            },
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#articles",
                "name": f"알뜰마켓 절약·경제 정보 글 {counts['info']}편",
                "numberOfItems": counts["info"],
                "itemListElement": articles,
            },
        ],
    }
    body = json.dumps(graph, ensure_ascii=False, indent=2)
    return f'<script type="application/ld+json">\n{body}\n</script>'


# ---------------------------------------------------------------------------
# v24: 축약 JSON-LD (WebSite + TOP 10 ItemList + 정보글) · #hpSlimMeta · 해시 자산
# ---------------------------------------------------------------------------
def render_slim_jsonld(data: dict, top10_ids: list[str]) -> str:
    counts = compute_counts(data)
    by_id = {p["id"]: p for p in data["products"]}
    items = []
    for i, pid in enumerate(top10_ids, 1):
        p = by_id.get(pid)
        if p is None:
            raise BuildError(f"TOP10 id not found in products: {pid}")
        items.append({
            "@type": "ListItem",
            "position": i,
            "item": {
                "@type": "Product",
                "name": p["name"],
                "brand": {"@type": "Brand", "name": p.get("brand") or ""},
                "description": product_description(p),
                "image": p["imgUrl"],
                "url": p["link"],
                "category": p["catLabel"],
                "offers": {
                    "@type": "Offer",
                    "price": str(p["price"]),
                    "priceCurrency": "KRW",
                    # 실시간 재고를 확인하지 않으므로 availability 단정(예: InStock)을 넣지 않는다.
                    "url": p["link"],
                },
            },
        })
    articles = []
    for i, p in enumerate(data["info"], 1):
        articles.append({
            "@type": "ListItem",
            "position": i,
            "item": {
                "@type": "Article",
                "name": p["name"],
                "url": p["link"],
                "image": p["imgUrl"],
                "articleSection": p["catLabel"],
            },
        })
    graph = {
        "@context": "https://schema.org",
        "@graph": [
            WEBSITE_LD,
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#products",
                "name": f"알뜰마켓 리뷰·가격 데이터 기반 참고 TOP {len(items)} (전체 {fmt_count(counts['products'])}종 이상)",
                "numberOfItems": len(items),
                "itemListOrder": "https://schema.org/ItemListOrderAscending",
                "itemListElement": items,
            },
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#articles",
                "name": f"알뜰마켓 절약·경제 정보 글 {counts['info']}편",
                "numberOfItems": counts["info"],
                "itemListElement": articles,
            },
        ],
    }
    # v26.8: JSON-LD 압축 출력(들여쓰기 제거) — 의미·검증 동일, index.html 250KB 예산에서 -3.7KB 확보
    body = json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
    return f'<script type="application/ld+json">\n{body}\n</script>'


def slim_meta_obj(data: dict, root: Path, trends: dict, top10_ids: list[str]) -> dict:
    """#hpSlimMeta — 클라이언트 렌더러가 쓰는 작은 메타(개수·라벨·추세·상세 id·TOP10·맞대결 쌍 카테고리)."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
    # v26.3: 맞대결 쌍 pcat 는 idcat(IDCAT)으로 대체 가능해 제거 (-5.5KB · index 250KB 유지)
    # v24.1: 해시 딥링크(#{id}) — 카드가 아직 DOM 에 없을 때 id→카테고리 샤드를 찾기 위한 경량 맵
    #        (카테고리별 id 를 콤마로 이은 문자열 → JSON 크기 최소)
    idcat: dict[str, str] = {}
    for it in data["products"] + data["info"]:
        if it.get("cat") in cats:
            idcat.setdefault(it["cat"], []).append(it["id"])
    idcat = {k: ",".join(v) for k, v in idcat.items()}
    return {
        "counts": category_counts(data),
        "labels": cats,
        # v53/v26.10: 홈 카드 .p-cat 은 짧은 표시명(categories[].short) — 샤드 카드도 정적 카드와 동일하게 표시
        "catshort": {c["id"]: c["short"] for c in data["categories"] if c.get("short")},
        "trends": {k: v for k, v in trends.items() if v},
        "detail": sorted(detail_ids(root, data)),
        "top10": top10_ids,
        "idcat": idcat,
    }


def render_slim_meta(data: dict, root: Path, trends: dict, top10_ids: list[str]) -> str:
    meta = slim_meta_obj(data, root, trends, top10_ids)
    return json.dumps(meta, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def _sha8(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:8]


def compute_asset_bundle() -> dict:
    """scripts/assets/app.css + app.js(+ slim_catalog_inject.js 주입) → 해시 파일명 자산 2개."""
    if not ASSET_CSS_SRC.is_file() or not ASSET_JS_SRC.is_file() or not ASSET_INJECT_SRC.is_file():
        raise BuildError("scripts/assets/app.css · app.js · slim_catalog_inject.js 가 필요합니다 (v24)")
    css = ASSET_CSS_SRC.read_text(encoding="utf-8")
    main_js = ASSET_JS_SRC.read_text(encoding="utf-8")
    inject = ASSET_INJECT_SRC.read_text(encoding="utf-8")
    close_at = main_js.rfind("})();")
    if close_at == -1 or close_at < len(main_js) - 40:
        raise BuildError("scripts/assets/app.js 는 메인 IIFE `})();` 로 끝나야 합니다")
    js = main_js[:close_at] + "\n" + inject.strip() + "\n" + main_js[close_at:]
    css_b, js_b = css.encode("utf-8"), js.encode("utf-8")
    return {
        "css_text": css, "css_bytes": css_b, "css_name": f"app.{_sha8(css_b)}.css",
        "js_text": js, "js_bytes": js_b, "js_name": f"app.{_sha8(js_b)}.js",
    }


def apply_asset_links(html: str, bundle: dict) -> str:
    css_tag = f'<link rel="stylesheet" href="{ASSET_DIRNAME}/{bundle["css_name"]}">'
    js_tag = f'<script src="{ASSET_DIRNAME}/{bundle["js_name"]}" defer></script>'
    n_css, n_js = len(ASSET_CSS_RE.findall(html)), len(ASSET_JS_RE.findall(html))
    if n_css != 1 or n_js != 1:
        raise BuildError(f"index.html must carry exactly one assets/app.<sha8>.css|js link (found css={n_css}, js={n_js})")
    html = ASSET_CSS_RE.sub(css_tag, html, count=1)
    html = ASSET_JS_RE.sub(js_tag, html, count=1)
    return html


ASSET_HISTORY_FILE = ".asset-history.json"
ASSET_KEEP_MAX = 24  # v25.2→v26.8: 형식당 최근 24개(현재 + 직전 23개) 보존 — 보존 목록 가장 오래된 자산(v24.1·v25.1 라이브)까지 유지해 구 index.html 캐시 404 영구 차단


def _load_asset_history(root: Path) -> dict:
    f = root / ASSET_DIRNAME / ASSET_HISTORY_FILE
    try:
        obj = json.loads(f.read_text(encoding="utf-8"))
        return {"css": [str(x) for x in (obj.get("css") or [])],
                "js": [str(x) for x in (obj.get("js") or [])]}
    except Exception:
        return {"css": [], "js": []}


def compute_asset_updates(root: Path, bundle: dict) -> tuple[dict[Path, bytes], list[Path]]:
    """새 해시 자산 파일(내용이 다를 때만) + 보존 정책을 넘긴 구버전 assets/app.* 파일.

    v25.2 P0 fix: 해시 자산을 즉시 삭제하지 않는다. GitHub Pages·브라우저·SW 가 직전 index.html 을
    잠시 캐시한 동안 그 index 가 참조하는 assets/app.<old>.css|js 가 404 로 사라지면 페이지가
    무스타일 HTML 로 붕괴한다. assets/.asset-history.json 에 이력을 남기고 형식별 최근 ASSET_KEEP_MAX
    개(현재 + 직전 11개)를 보존한다.
    """
    adir = root / ASSET_DIRNAME
    updates: dict[Path, bytes] = {}
    for name, b in ((bundle["css_name"], bundle["css_bytes"]), (bundle["js_name"], bundle["js_bytes"])):
        f = adir / name
        if not f.is_file() or f.read_bytes() != b:
            updates[f] = b
    hist = _load_asset_history(root)
    for name in (bundle["css_name"], bundle["js_name"]):
        kind = "css" if name.endswith(".css") else "js"
        lst = hist.setdefault(kind, [])
        if name in lst:
            lst.remove(name)
        lst.append(name)
    # 이력 파일이 없는 첫 적용: 디스크에 남은 기존 해시 자산을 이력 앞쪽에 보충(보존)
    if adir.is_dir():
        for kind in ("css", "js"):
            for f in sorted(adir.glob(f"app.*.{kind}")):
                if f.name not in hist[kind]:
                    hist[kind].insert(0, f.name)
    keep: set[str] = set()
    for kind in ("css", "js"):
        lst = hist[kind]
        if len(lst) > ASSET_KEEP_MAX:
            hist[kind] = lst[-ASSET_KEEP_MAX:]
        keep.update(hist[kind])
    stale = sorted(f for f in adir.glob("app.*.*") if f.name not in keep) if adir.is_dir() else []
    hist_obj = {
        "note": "v25.2: 해시 자산 보존 이력. build.py 가 현재 해시를 맨 뒤에 추가하고 형식당 최근 "
                f"{ASSET_KEEP_MAX}개만 남긴다 — 구 index.html 캐시의 assets/app.<old>.css|js 404 방지.",
        "css": hist["css"], "js": hist["js"],
    }
    hb = (json.dumps(hist_obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    hf = adir / ASSET_HISTORY_FILE if adir.is_dir() else None
    if hf is not None and (not hf.is_file() or hf.read_bytes() != hb):
        updates[hf] = hb
    return updates, stale


def slim_check_issues(root: Path, data: dict, top10_ids: list[str], bundle: dict) -> list[str]:
    """v24 --check 보강: 정적 TOP10 == pick_top10 · 샤드 합 == products+info · 샤드 항목 == 원본 · 자산 해시."""
    issues: list[str] = []
    html = (root / "index.html").read_text(encoding="utf-8")
    static_ids = []
    for tag in re.findall(r'<article class="p-card"[^>]*>', html):
        m = re.search(r'data-id="([^"]+)"', tag)
        if m:
            static_ids.append(m.group(1))
    if sorted(static_ids) != sorted(top10_ids):
        issues.append(f"index.html 정적 카드 {len(static_ids)}장 != TOP10 id {len(top10_ids)}종")
    by_id = {p["id"]: p for p in data["products"] + data["info"]}
    seen: dict[str, dict] = {}
    for c in data["categories"]:
        f = root / "data" / "categories" / f"{c['id']}.json"
        if not f.is_file():
            issues.append(f"샤드 누락: data/categories/{c['id']}.json")
            continue
        try:
            obj = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            issues.append(f"샤드 JSON 오류: {c['id']} ({e})")
            continue
        items = obj.get("items") or []
        if [it.get("id") for it in items] != obj.get("order"):
            issues.append(f"샤드 order != items 순서: {c['id']}")
        if obj.get("count") != len(items):
            issues.append(f"샤드 count != items 수: {c['id']}")
        for it in items:
            pid = it.get("id")
            if pid in seen:
                issues.append(f"샤드 중복 항목: {pid}")
            seen[pid] = it
            if it.get("cat") != c["id"]:
                issues.append(f"샤드 카테고리 불일치: {pid} ({c['id']})")
    if set(seen) != set(by_id):
        issues.append(f"샤드 항목 {len(seen)}개 != products+info {len(by_id)}개")
    for pid, p in by_id.items():
        if pid in seen and seen[pid] != p:
            issues.append(f"샤드 항목이 products.json 과 다름: {pid}")
            break
    ci = root / "data" / "catalog-index.json"
    if not ci.is_file():
        issues.append("data/catalog-index.json 누락")
    else:
        try:
            cobj = json.loads(ci.read_text(encoding="utf-8"))
            ids = [it.get("id") for it in cobj.get("items") or []]
            if len(ids) != len(by_id) or set(ids) != set(by_id):
                issues.append(f"catalog-index 항목 {len(ids)}개 != products+info {len(by_id)}개")
        except Exception as e:
            issues.append(f"catalog-index JSON 오류: {e}")
    for name, b in ((bundle["css_name"], bundle["css_bytes"]), (bundle["js_name"], bundle["js_bytes"])):
        f = root / ASSET_DIRNAME / name
        if not f.is_file():
            issues.append(f"자산 누락: assets/{name}")
        elif f.read_bytes() != b:
            issues.append(f"자산 내용 불일치: assets/{name}")
    m = SLIM_META_RE.search(html)
    if not m:
        issues.append("#hpSlimMeta 누락")
    else:
        try:
            meta = json.loads(m.group(2))
            if meta.get("top10") != top10_ids:
                issues.append("#hpSlimMeta.top10 != pick_top10")
        except Exception as e:
            issues.append(f"#hpSlimMeta JSON 오류: {e}")
    return issues


# ---------------------------------------------------------------------------
# index.html block replacement
# ---------------------------------------------------------------------------
def replace_block(html: str, name: str, content: str) -> str:
    start_tag = f"<!-- BUILD:{name}_START -->"
    end_tag = f"<!-- BUILD:{name}_END -->"
    s_at = html.find(start_tag)
    if s_at == -1 or html.find(start_tag, s_at + 1) != -1:
        raise BuildError(f"marker block {name} must appear exactly once (found {0 if s_at == -1 else 2})")
    e_at = html.find(end_tag, s_at + len(start_tag))
    if e_at == -1 or html.find(end_tag, e_at + 1) != -1:
        raise BuildError(f"marker block {name} end tag must appear exactly once")
    return html[:s_at] + start_tag + "\n" + content + "\n" + end_tag + html[e_at + len(end_tag):]


def render_disclosures(data: dict) -> tuple[str, str]:
    counts = compute_counts(data)
    toss_on = len(toss_products(data)) > 0
    if toss_on:
        top = (
            '  <p class="top-disclosure" id="topDisclosure" role="note"><b>광고 포함</b> · '
            "쿠팡 파트너스·토스쇼핑 제휴 링크 구매 시 수수료 지급</p>"
        )
        partner = "쿠팡 파트너스·토스쇼핑 쉐어링크"
    else:
        top = (
            '  <p class="top-disclosure" id="topDisclosure" role="note"><b>광고 포함</b> · '
            "쿠팡 파트너스 활동으로 링크 구매 시 일정액의 수수료를 제공받습니다.</p>"
        )
        partner = "쿠팡 파트너스"
    date = data.get("updatedAt") or ""
    footer = (
        '    <div id="disclosure" class="disclosure">\n'
        '      <span class="disclosure-title">광고·제휴 안내</span>\n'
        f"      <p>이 페이지의 상품 링크는 <strong>{partner} 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</strong> "
        "‘순수 정보’ 표시 글에는 제휴 링크가 없으며, ‘광고’ 표시 상품만 제휴 링크가 포함됩니다. 특정 브랜드 협찬 없이 실제 데이터·단점 기준으로 정리합니다. 가격·재고·배송 조건은 변동될 수 있으니 링크에서 최종 확인해 주세요. "
        f"(최근 업데이트: {esc_text(date)})</p>\n"
        "    </div>"
    )
    return top, footer


def render_meta(data: dict) -> tuple[str, str]:
    counts = compute_counts(data)
    copy = data.get("copy") or {}
    fcounts = {k: fmt_count(v) for k, v in counts.items()}
    md = (copy.get("metaDescription") or "").format(**fcounts)
    og = (copy.get("ogDescription") or "").format(**fcounts)
    return (
        f'<meta name="description" content="{esc_attr(md)}">',
        f'<meta property="og:description" content="{esc_attr(og)}">',
    )


# ---------------------------------------------------------------------------
# v23: 오늘의 맞대결 자동 매칭 엔진 (products.json → 30쌍+ 풀 · KST 날짜 순환)
#   카테고리 대표 쌍(카테고리별 상위 검증 2종) + 품목별 상위 2종 쌍 + 크로스 테마 쌍.
#   풀 전체를 index.html <script id="heroPairsData"> JSON 으로 심고, JS 가 KST 날짜로
#   오늘의 쌍을 골라 슬라이드 0(맨앞)으로 배치한다 — 풀이 30쌍 이상이라 한 달 넘게 안 겹침.
# ---------------------------------------------------------------------------
HERO_CAT_HEAD = {
    "living_interior": "욕실·수납·인테리어 대표,", "daily_clean": "생필품·청소·세탁 대표,",
    "food": "식품 장보기,", "kitchen": "주방·조리·식기 대표,", "desk_office": "사무·문구·책상템 대표,",
    "appliance": "생활·계절가전 대표,", "beauty": "뷰티·헤어·바디 대표,", "digital": "디지털·PC 주변기기 대표,",
    "pet": "반려동물 대표,", "outdoor": "차량·캠핑 장비,", "fashion": "패션·잡화 대표,",
    "sports": "스포츠·홈트 대표,", "health": "건강·마사지 대표,",
}
HERO_NOUNS = sorted([
    "전기요", "전기방석", "전기장판", "탄소매트", "온수매트", "석영관 히터", "컨벡션 히터", "온풍기",
    "라디에이터", "히터", "가습기", "공기청정기", "제습기", "유선 청소기", "무선 청소기", "로봇청소기",
    "핸디형 무선 청소기", "스팀다리미", "빨래건조대", "전자레인지", "에어프라이어", "전기포트",
    "전기밥솥", "밥솥", "프라이팬", "냄비", "텀블러", "캡슐커피", "라면", "즉석밥", "생수", "우유",
    "보조배터리", "세탁세제", "섬유유연제", "샴푸", "화장지", "물티슈", "키친타월", "핫팩", "양말",
    "수건", "배변패드", "마우스 장패드", "마우스", "키보드", "모니터암", "모니터 조명", "충전기", "볼펜", "도마",
    "마스크", "멀티탭", "건전지", "마사지기", "디퓨저", "핸드솝", "오뚜기밥", "배수구세정제", "주방세제",
    "식기세척기 세제", "호일", "청소포", "청소티슈", "강화유리 필름", "액정보호필름", "보호필름",
    "충전 케이블", "고속충전케이블", "코팅필름", "바지걸이", "호텔수건", "장작", "차량용 디퓨저",
    "패딩조끼", "발열내의", "머플러", "귀마개", "비타500", "비타민C", "보풀제거기", "면도기 세정액",
    "코털정리기", "염색제", "연필깎이", "헤어밴드", "안면마스크", "캠핑 의자", "배드민턴 라켓",
    "요가매트", "아령", "아이스크림", "도시락", "보온도시락", "계란찜기", "블렌더", "토스터",
    "커피머신", "정수기", "진공포장기", "주방저울", "쌀통", "행주", "식기건조대", "김치통",
    "수저", "식기세트", "그릇", "프라이팬", "궁중팬", "그리들", "압력솥", "캔들워머", "전구", "램프",
], key=len, reverse=True)
HERO_WATT_RE = re.compile(r"(?<![\dA-Za-z.,])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*W(?![A-Za-z0-9])")
HERO_WATT_EXCL = re.compile("충전기|보조배터리|멀티탭|스마트 에너지|에너지 모니터링|케이블|어댑터|무선충전|거치대")
HERO_TYPE_GROUPS = [
    ("전기요", r"전기요|전기장판|전기매트|탄소매트|온돌마루", None),
    ("히터·온풍기", r"온풍기|히터|전기난로|라디에이터", None),
    ("제습기", r"제습기", None),
    ("공기청정기", r"공기청정기", None),
    ("청소기", r"청소기", None),
    ("스팀다리미", r"스팀다리미", None),
    ("에어프라이어", r"에어프라이어", None),
    ("전기포트", r"전기포트", None),
    ("전자레인지", r"전자레인지(?!.*밥솥)", None),
    ("밥솥", r"밥솥", r"전자레인지"),
    ("프라이팬", r"프라이팬|후라이팬", None),
    ("냄비", r"냄비", None),
    ("텀블러", r"텀블러", None),
    ("캡슐커피", r"캡슐커피|캡슐 커피", None),
    ("라면", r"라면", None),
    ("즉석밥", r"오뚜기밥|햇반|즉석밥", None),
    ("우유", r"우유", None),
    ("세탁세제", r"세탁세제|액상세제", None),
    ("섬유유연제", r"섬유유연제", None),
    ("샴푸", r"샴푸", None),
    ("화장지", r"화장지", None),
    ("물티슈", r"물티슈", None),
    ("키친타월", r"키친타월|키친타올", None),
    ("핫팩", r"핫팩", None),
    ("양말", r"양말", None),
    ("수건", r"수건", None),
    ("배변패드", r"배변패드", None),
    ("고양이 간식", r"고양이.*(간식|스낵|캔|짜먹)", None),
    ("마우스", r"마우스", None),
    ("키보드", r"키보드", None),
    ("모니터암·받침대", r"모니터암|모니터 받침대|모니터받침대", None),
    ("충전기", r"충전기", None),
    ("볼펜", r"볼펜", None),
    ("도마", r"도마", None),
    ("마스크", r"마스크", None),
    ("멀티탭", r"멀티탭", None),
    ("건전지", r"건전지", None),
    ("마사지기", r"마사지기", None),
    ("디퓨저", r"디퓨저", None),
    ("핸드워시", r"핸드솝|핸드워시", None),
    ("배수구세정제", r"배수구세정제|펑크린|드릴펑|매직펑펑", None),
    ("주방세제", r"주방세제", None),
    ("식기세척기세제", r"식기세척기", None),
    ("호일", r"호일", None),
]
HERO_THEMES = [
    dict(key="vac", head="원룸 청소기,", a=r"유선.*청소기|2IN1 유선", b=r"무선.*청소기|핸디형 무선",
         tags=["유선 청소기", "무선 청소기"],
         lead="메인 바닥 청소면 흡입력 높은 유선, 소파·책상 부스러기 보조면 가벼운 무선이 편해요."),
    dict(key="warm", head="겨울 난방,", a=r"전기요|전기장판|전기매트", b=r"전기방석",
         tags=["전기요", "전기방석"],
         lead="침대 전체는 전기요, 의자·책상 앞 한 자리는 전기방석. 전기세 차이까지 함께 비교했어요."),
    dict(key="cook", head="자취 주방,", a=r"에어프라이어", b=r"전자레인지(?!.*밥솥)",
         tags=["에어프라이어", "전자레인지"],
         lead="튀김·구이가 많으면 에어프라이어, 데우기 중심이면 전자레인지. 오늘 가격 차이부터 비교했어요."),
    dict(key="charge", head="외출·책상 충전,", a=r"보조배터리", b=r"GaN|멀티.*충전기|초고속 충전기",
         tags=["보조배터리", "고속 충전기"],
         lead="밖에서 폰만 충전하면 보조배터리, 노트북·태블릿까지 챙기면 멀티포트 고속 충전기."),
    dict(key="staple", head="생필품 장보기,", a=r"생수|먹는샘물", b=r"오뚜기밥|햇반|즉석밥",
         tags=["생수", "즉석밥"],
         lead="생수와 즉석밥, 매일 꺼내 먹는 기본템을 단위가격(100ml·1개당)으로 비교했어요."),
    dict(key="desk", head="책상 장비,", a=r"마우스", b=r"모니터 ?조명|모니터라이트|스크린바",
         tags=["마우스", "모니터 조명"],
         lead="밤 작업 소음을 줄이려면 무소음 마우스, 눈 피로를 덜려면 모니터 조명."),
    dict(key="air", head="겨울 실내,", a=r"가습기", b=r"공기청정기",
         tags=["가습기", "공기청정기"],
         lead="건조한 밤엔 가습기, 미세먼지가 걱정이면 공기청정기. 오늘 가격 차이부터 비교했어요."),
    dict(key="scl", head="겨울 난방 보조,", a=r"온풍기|히터|전기난로", b=r"핫팩",
         tags=["히터", "핫팩"],
         lead="공간을 데우면 히터, 밖에서 몸을 녹이면 핫팩. 전기세와 사용 시간까지 함께 비교했어요."),
    dict(key="clean", head="집안 청소,", a=r"물걸레 청소포|청소포", b=r"다목적 알코올 티슈|청소티슈",
         tags=["청소포", "청소티슈"],
         lead="바닥 물걸레는 청소포, 수시로 닦는 곳은 청소티슈. 단가와 사용량을 비교했어요."),
]


def _hero_has_batchim(word: str) -> bool:
    if not word:
        return False
    ch = word[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - 0xAC00) % 28 != 0
    return ch.isdigit()


def hero_wa(w: str) -> str:
    return w + ("과" if _hero_has_batchim(w) else "와")


_HERO_SPEC_RE = re.compile(r"(\d+(?:\.\d+)?(?:ml|mL|L|cm|mm|kg|g|W|개|매|입|롤|켤레|세트|정|호|인용))")


def _hero_spec_token(name: str, taken: str) -> str:
    for m in _HERO_SPEC_RE.finditer(name or ""):
        tok = m.group(1)
        if tok not in taken:
            return tok
    return ""


def _hero_score(p: dict) -> float:
    import math
    r = p.get("reviews") or 0
    return math.log10(max(r, 1) + 1) * 10 + (2 if p.get("toss") else 0)


def hero_watt(p: dict):
    if HERO_WATT_EXCL.search(p.get("name") or ""):
        return None
    for f in ("unitPrice", "meta", "name"):
        m = HERO_WATT_RE.search(p.get(f) or "")
        if m:
            try:
                w = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            if 0 < w <= 3500:
                return int(w) if float(w).is_integer() else w
    return None


def hero_short_name(p: dict) -> str:
    brand = (p.get("brand") or "").strip()
    name = p.get("name") or ""
    noun = None
    for n in HERO_NOUNS:
        if n in name:
            noun = n
            break
    if noun == "오뚜기밥":
        noun = "즉석밥"
    if noun == "고속충전케이블":
        noun = "충전 케이블"
    if noun == "액정보호필름":
        noun = "보호필름"
    if noun:
        s = (brand + " " + noun).strip() if brand and brand not in noun else (brand or noun)
        if brand and (brand in name and name.startswith(brand + " ") is False):
            pass
        if brand and noun in brand:  # 예: 서울우유 + 우유
            s = brand
        if s.startswith(noun + " "):  # 예: 비타500 비타500
            s = brand or noun
        w = hero_watt(p)
        if w:
            s += f" {w}W"
        return s[:24]
    s = name.split(",")[0]
    if brand and s.startswith(brand):
        s = s[len(brand):].strip()
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"\b[A-Z]{1,5}-?[A-Z0-9]{2,}\b", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return ((brand + " " + s).strip() if brand else s)[:24] or name[:24]


def hero_fit_phrase(fit: str) -> str:
    """'이런 분은 A' 선택 기준 — 상품 fit 문장(첫 문장)을 그대로 짧게 쓴다."""
    s = (fit or "").strip()
    if not s:
        return ""
    s = re.split(r"(?<=[.!?])\s", s)[0].rstrip(".。!? ")
    s = s.strip(" ,·")
    if len(s) > 62:
        s = s[:61].rstrip() + "…"
    return s


def hero_con_text(p: dict) -> str:
    """맞대결 '아쉬운 점' — v25.5: 쌍별 교정 문구(HERO_CON_SHORT) 우선, 없으면 상품 con."""
    ov = HERO_CON_SHORT.get(p.get("id") or "")
    if ov:
        return ov
    raw = p.get("con") or ""
    con = re.sub(r"^단점:\s*", "", raw)
    con = con.split("· 패스:")[0].strip()
    return con or "단점 정보 없음"


HERO_SPEC_COLOR_RE = re.compile(r"^(?:블랙|화이트|블루|네이비|그린|민트|핀크|레드|그레이|진그레이|쿨그레이|세이지그린|해링본그레이|딥블랙|아이보리|옐로우|베이지|트로피칼 레드|오션틸|화이트\+블루|샌드베이지|멜론민트|펄핀크|혼합색상)$")
HERO_SPEC_UNIT_OK_RE = re.compile(r"^\d+(?:\.\d+)?(?:L|ml|g|kg|W|cm|mm|m|V|인지)$")
HERO_SPEC_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-/+]*$")


HERO_UNIT_SHORT_RE = re.compile(r"(\d+(?:\.\d+)?\s?(?:g|kg|ml|L|m|매|개|켤레|장|세트|롤|캡슐)당[^·(]*?원)")


def hero_unit_short(unit_text) -> str:
    """v25.5: 단위가격 문자열에서 '10g당 702원' 부분만 짧게 뽑는다(맞대결 가격 셀 보조줄).

    총액만 보면 단위당 가격이 역전되는 경우를 독자가 바로 확인할 수 있도록 병기한다.
    """
    if not unit_text:
        return ""
    m = HERO_UNIT_SHORT_RE.search(str(unit_text))
    if not m:
        return ""
    return re.sub(r"\s+", " ", m.group(1)).replace("약 ", "").strip()


# ---------------------------------------------------------------------------
# v26.9 — 맞대결 1초 퀴즈 정답 스포일러 방지
#   퀴즈 바로 위 비교표·아쉬운 점·한눈에 결론에 정답(단위당/총액 승자)이 그대로 보이던 문제 수정.
#   정답 전에는 가격·결론 자리를 .hq-hide 칩('정답 후 공개')으로 가리고, 퀴즈를 고르면
#   (.hqz.is-answered · .is-quiz-done) 원문이 드러난다. 원문은 DOM에 그대로 둔다(CSS로만 가림).
#   ※ 같은 규칙이 scripts/assets/app.js heroHideText/heroHideVerdict/heroSpecMaskHtml 에도 있다.
# ---------------------------------------------------------------------------
HERO_HIDE_COMP_RE = re.compile(r"(?:배|비쌈|비싸|저렴|높음|낮음|우세)")


def _hero_seg_spoiler(seg: str) -> bool:
    """' · ' 토막 하나가 단위가격·가격 비교(정답 스포일러)를 담고 있는지."""
    if "원" not in seg:
        return False
    if "당" in seg and re.search(r"[\d,.]\s*원", seg):
        return True
    return bool(re.search(r"[\d,]+\s*원", seg) and HERO_HIDE_COMP_RE.search(seg))


def hero_hide_text(text: str) -> str:
    """아쉬운 점 — 가격·단위가격 비교가 담긴 토막을 .hq-hide 칩으로 감싼 HTML."""
    out = []
    for seg in str(text or "").split(" · "):
        if seg.strip() and _hero_seg_spoiler(seg):
            out.append(f'<span class="hq-hide">{esc_text(seg)}</span>')
        else:
            out.append(esc_text(seg))
    return " · ".join(out)


HERO_VERDICT_TRAIT_RE = re.compile(r"(?:가격|가성비|리뷰)")
HERO_VERDICT_WIN_RE = re.compile(r"([AB](?:\s*우세)?)$")


def hero_hide_verdict(text: str) -> str:
    """한눈에 결론 — 가격·가성비·리뷰 승자(A/B·A 우세/B 우세)만 .hq-hide 칩으로 가린 HTML.

    예) '2L·리뷰는 A, 8개는 B' → '2L·리뷰는 <span class="hq-hide">A</span>, 8개는 B'
        '12.6L·리뷰·가성비 모두 A 우세' → '12.6L·리뷰·가성비 모두 <span class="hq-hide">A 우세</span>'
    """
    out = []
    for seg in str(text or "").split(", "):
        m = HERO_VERDICT_WIN_RE.search(seg) if HERO_VERDICT_TRAIT_RE.search(seg) else None
        if m:
            out.append(esc_text(seg[:m.start()]) + f'<span class="hq-hide">{esc_text(m.group(1))}</span>')
        else:
            out.append(esc_text(seg))
    return ", ".join(out)


def hero_spec_html(p: dict) -> str:
    """핵심 강점 셀 — 단위가격 토막('100ml당 약 321원')은 .hq-hide 로 가려 HTML 구성."""
    out = []
    for seg in hero_spec_text(p).split(" · "):
        if "당" in seg and "원" in seg:
            out.append(f'<span class="hq-hide">{esc_text(seg)}</span>')
        else:
            out.append(esc_text(seg))
    return " · ".join(out)


# ---------------------------------------------------------------------------
# v26.7 — 오늘의 맞대결 1초 퀴즈: 단위당(불가 시 총액) 승자 자동 계산
# ---------------------------------------------------------------------------
HERO_QUIZ_UNIT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(kg|g|ml|L|m|cm|GB|MB|TB|개입|회분|매|개|세트|켤레|장|정|롤|캡슐|봉|포|대|입)\s*당(?:\s*약)?\s*([\d,]+(?:\.\d+)?)\s*원"
)
_HERO_QUIZ_DIM = {
    "g": ("mass", 1.0), "kg": ("mass", 1000.0),
    "ml": ("vol", 1.0), "L": ("vol", 1000.0),
    "m": ("len", 1.0), "cm": ("len", 0.01),
    "GB": ("data", 1.0), "MB": ("data", 0.001), "TB": ("data", 1000.0),
}
_HERO_QUIZ_BASIS_UP = {
    "mass": ((1000.0, "kg"), (1.0, "g")),
    "vol": ((1000.0, "L"), (1.0, "ml")),
    "len": ((1.0, "m"),),
    "data": ((1000.0, "TB"), (1.0, "GB")),
}


def _hero_quiz_parse(text):
    m = HERO_QUIZ_UNIT_RE.search(str(text or ""))
    if not m:
        return None
    qty, unit, price = float(m.group(1)), m.group(2), float(m.group(3).replace(",", ""))
    if qty <= 0 or price <= 0:
        return None
    dim, mult = _HERO_QUIZ_DIM.get(unit, ("cnt:" + unit, 1.0))
    base_qty = qty * mult
    return {"unit": unit, "dim": dim, "base_qty": base_qty, "per": price / base_qty}


def _hero_quiz_basis(dim: str, unit: str, base_qty: float) -> str:
    if dim in _HERO_QUIZ_BASIS_UP:
        for div, u in _HERO_QUIZ_BASIS_UP[dim]:
            if base_qty >= div:
                return f"{base_qty / div:g}{u}"
    return f"{base_qty:g}{unit}"


def hero_quiz(a: dict, b: dict) -> list:
    """v26.7 1초 퀴즈 정답 데이터 — [mode, winner, basis, diff, lowTot]

    · 두 상품의 단위가격(unitPrice)을 같은 차원(질량·부피·길이·데이터·같은 개수 단위)으로
      환산해 단위당 더 저렴한 쪽을 자동 계산한다(mode 'u').
    · 단위 비교가 불가하거나 단위당 값이 사실상 같으면 총액(price) 기준 승자(mode 't').
    · lowTot = 총액이 더 낮은 쪽(정답이 단위당 승자와 다를 때 '겉가격은 낮아도' 문구용).
    """
    pa, pb = a.get("price"), b.get("price")
    pa_i = pa if isinstance(pa, int) and pa > 0 else None
    pb_i = pb if isinstance(pb, int) and pb > 0 else None
    ua, ub = _hero_quiz_parse(a.get("unitPrice")), _hero_quiz_parse(b.get("unitPrice"))
    if ua and ub and ua["dim"] == ub["dim"]:
        basis_qty = max(ua["base_qty"], ub["base_qty"])
        diff = round(abs(ua["per"] - ub["per"]) * basis_qty)
        if diff >= 1:
            winner = "A" if ua["per"] < ub["per"] else "B"
            basis = _hero_quiz_basis(ua["dim"], ua["unit"], basis_qty)
            low_tot = ""
            if pa_i is not None and pb_i is not None and pa_i != pb_i:
                low_tot = "A" if pa_i < pb_i else "B"
            return ["u", winner, basis, int(diff), low_tot]
    if pa_i is None or pb_i is None or pa_i == pb_i:
        return ["t", "=", "", 0, ""]
    winner = "A" if pa_i < pb_i else "B"
    return ["t", winner, "", int(abs(pa_i - pb_i)), winner]


def hero_quiz_html(pair: dict) -> str:
    """v26.7 — 오늘의 맞대결 액션 버튼 바로 아래 초슬림 1박스(정적 슬라이드). JS heroQuizHtml 과 동일 구조."""
    q = pair.get("quiz") or ["t", "=", "", 0, ""]
    qs = "|".join(str(x) for x in q)
    qtext = "이 둘 중 단위당 실제로 더 싼 쪽은?" if q[0] == "u" else "이 둘 중 총액이 더 싼 쪽은?"
    la, lb = esc_attr(pair.get("shortA") or ""), esc_attr(pair.get("shortB") or "")
    return (
        f'            <div class="hqz" id="matchQuizBox" data-q="{esc_attr(qs)}" role="group" aria-label="오늘의 가성비 퀴즈">'
        f'<p class="hqz-q">{qtext}</p>'
        f'<div class="hqz-opts"><button class="hqz-opt" type="button" data-hqz="A" aria-label="A {la} 고르기">A</button>'
        f'<button class="hqz-opt" type="button" data-hqz="B" aria-label="B {lb} 고르기">B</button></div>'
        f'<p class="hqz-res" role="status" aria-live="polite" hidden></p>'
        f'<div class="hqz-foot" hidden><span class="hqz-streak"></span><button class="hqz-share" type="button">친구한테 도전장 보내기</button></div>'
        f'</div><div class="vs-hub-link" style="margin-top:8px;text-align:right"><a href="/vs/" style="font-size:12.5px;font-weight:700;color:var(--sub);text-decoration:none">맞대결 65쌍 모아보기 →</a></div>'
    )


def hero_spec_token_ok(tok: str) -> bool:
    """v25.2: 핵심 강점에는 단가·모델코드(ZL-23AF·K560)·색상·개수만 있는 토큰을 뺀다."""
    if not tok:
        return False
    if "당" in tok:  # 100ml당 127원 같은 단가
        return False
    if re.match(r"^리뷰\s", tok) or re.match(r"^\d+/\d+\s*기준$", tok):
        return False
    if "가격 변동" in tok or "로켓배송" in tok:
        return False
    if re.fullmatch(r"\d+(?:\.\d+)?\s*(?:개|세트|개입|입|켤렌|롤|매|회분|팩|묶음)", tok):
        return False
    if len(tok) == 1 and "가" <= tok <= "힣":
        return False
    if HERO_SPEC_COLOR_RE.match(tok):
        return False
    if (HERO_SPEC_MODEL_RE.match(tok) and re.search(r"[A-Za-z]", tok) and re.search(r"\d", tok)
            and not HERO_SPEC_UNIT_OK_RE.match(tok) and tok != "A4"):
        return False
    return True


def hero_spec_text(p: dict) -> str:
    """v25.2: unitPrice + meta + tags 를 합쳐 중복·모델코드·색상·단가를 거르고 최대 3개 스펙.
    스펙이 적으면 카드 태그 → 단가(예: 10m당 약 201원) 순으로 보충한다."""
    specs: list[str] = []

    def norm(tok: str) -> str:
        return re.sub(r"[^0-9A-Za-z가-힣]", "", tok).lower()

    def push(tok: str):
        nt = norm(tok)
        if not nt:
            return
        for e in specs:
            ne = norm(e)
            if nt == ne or nt.startswith(ne) or ne.startswith(nt):
                return
        specs.append(tok)

    units: list[str] = []
    for src in (p.get("unitPrice") or "", p.get("meta") or ""):
        for raw in re.split(r"\s+·\s+", src):
            x = raw.strip()
            if not x:
                continue
            if "당" in x and "원" in x:
                ux = re.sub(r"\s*\([^)]*\)\s*$", "", x).strip()
                if ux not in units:
                    units.append(ux)
                continue
            x = re.sub(r"\s*\(([^)]*)\)\s*$", r" \1", x).strip()
            if hero_spec_token_ok(x):
                push(x)
    name = p.get("name") or ""
    if len(specs) < 3:
        for t in (p.get("tags") or []):
            t0 = str(t).strip()
            if not t0 or "로켓배송" in t0:
                continue
            # JS heroSpecLine 과 동일 규칙: 상품명 첫머리(브랜드)인 태그는 제외
            if name.startswith(t0):
                continue
            t = re.sub(r"\s*\(([^)]*)\)\s*$", r" \1", t0).strip()
            if not hero_spec_token_ok(t):
                continue
            push(t)
            if len(specs) >= 3:
                break
    for u in units:
        if len(specs) >= 3:
            break
        if u not in specs:
            specs.append(u)
    return " · ".join(specs[:3]) or "—"


HERO_SYN = [
    (r"로봇\s*청소기", "로봇청소기"), (r"핸디.*청소기", "핸디청소기"),
    (r"(유선|2IN1)\s*청소기", "유선청소기"), (r"무선\s*청소기", "무선청소기"),
    (r"스프레이\s*맙|밀대\s*청소기", "밀대청소기"),
    (r"전기\s*요|전기장판|전기매트|탄소매트|온돌마루|전기방석", "전기요"),
    (r"전자\s*레인지", "전자레인지"), (r"화장지|롤화장지|두루마리", "화장지"),
    (r"키친타[월올]", "키친타월"), (r"핸드\s*솝|핸드워시", "핸드솝"),
    (r"배수구\s*세정제", "배수구세정제"), (r"주방\s*세제", "주방세제"),
    (r"섬유\s*유연제", "섬유유연제"), (r"세탁\s*세제|액상세제", "세탁세제"),
    (r"식기세척기.*세제", "식기세척기세제"), (r"모니터\s*받침대|모니터암", "모니터암"),
    (r"모니터\s*조명|스크린바", "모니터조명"), (r"무선\s*마우스|무선마우스", "마우스"),
    (r"보조\s*배터리", "보조배터리"), (r"물\s*티슈", "물티슈"),
    (r"배변\s*패드", "배변패드"), (r"고양이.*(?:간식|스낵|캔|짜먹)", "고양이간식"),
    (r"캡슐\s*커피", "캡슐커피"), (r"즉석밥|오뚜기밥|햇반", "즉석밥"),
    (r"프라이팬|후라이팬", "프라이팬"),
]
HERO_BAD_TOK = ("키보드", "풋샴푸", "발을씻자", "장패드")


def _hero_norm_tokens(p: dict) -> set:
    n = (p.get("name") or "").lower()
    for rx, rep in HERO_SYN:
        n = re.sub(rx, rep, n)
    n = re.sub(r"[(),/·+]", " ", n)
    toks = set()
    for t in n.split():
        t = re.sub(r"^\d+|\d+$", "", t)
        if len(t) < 2:
            continue
        if re.fullmatch(r"[\d.]+(ml|l|cm|mm|kg|g|w|개|매|입|롤|켤레|세트|팩|정|호|인용|x\d+)?", t):
            continue
        if t in ("개입", "세트", "개", "팩"):
            continue
        toks.add(t)
    br = (p.get("brand") or "").lower()
    if br:
        toks.discard(br)
        toks = {t for t in toks if br not in t}
    return toks


def _hero_type_group(p: dict):
    n = p.get("name") or ""
    for key, rx, ex in HERO_TYPE_GROUPS:
        if re.search(rx, n) and not (ex and re.search(ex, n)):
            return key
    for noun in HERO_NOUNS:
        if noun in n:
            return noun
    return None


# ---------------------------------------------------------------------------
# v25.2: 한줄 결론(verdict) — 리뷰·가성비·가격·특징·수치 승자를 한 줄로
# ---------------------------------------------------------------------------
_HV_KEYWORDS = [
    (r"무소음", "무소음"), (r"저소음", "저소음"),
    (r"멀티커넥트|멀티페어링", "멀티페어링"), (r"블루투스", "블루투스"),
    (r"유무선", "유무선"), (r"무선", "무선"), (r"유선", "유선"),
    (r"가스스프링", "가스스프링"), (r"개별", "개별스위치"), (r"과부하차단|4구", "4구"),
    (r"청축", "청축"), (r"적축", "적축"),
    (r"거품형|헬로 ?버블", "거품형"), (r"새치", "새치"),
    (r"휴대용", "휴대용"), (r"접이식", "접이식"), (r"3단", "3단"), (r"스텐", "스텐"),
    (r"탄소열선|탄소매트|카본", "탄소열선"), (r"양면", "양면"),
    (r"거실용|온돌마루", "거실용"), (r"싱글|1인용", "싱글"),
    (r"오븐", "오븐형"), (r"시각화", "시각화"), (r"리모컨", "리모컨"), (r"타워", "타워형"),
    (r"항균", "항균"), (r"다이얼", "다이얼"), (r"버튼", "버튼"),
    (r"저지방", "저지방"), (r"잡곡", "잡곡밥"),
    (r"3색", "3색"), (r"0\.38mm", "0.38mm"), (r"0\.7mm", "0.7mm"), (r"0\.5mm", "0.5mm"),
    (r"장패드|데스크 ?매트", "장패드"), (r"짱구", "짱구"), (r"가죽", "가죽"),
    (r"키보드 ?\+ ?마우스|마우스 세트|무선키보드", "세트"),
    (r"폼솝", "폼"), (r"삼각", "삼각 그립"), (r"케이블", "케이블"),
    (r"디카페인", "디카페인"), (r"손잡이|빨대", "손잡이"), (r"밀폐", "밀폐"),
    (r"골지", "골지"), (r"발목", "발목"), (r"더블액션", "더블액션"),
    (r"(?<!클라)(?<!그린)우드", "우드"), (r"인덕션", "인덕션"),
    (r"무지", "무지"), (r"컬러", "컬러"),
]


def _hv_text(p: dict) -> str:
    return " ".join(x for x in (p.get("name"), p.get("unitPrice"), p.get("meta")) if x)


def _hv_features(p: dict) -> list[str]:
    t = _hv_text(p)
    out: list[str] = []
    for rx, label in _HV_KEYWORDS:
        if re.search(rx, t) and label not in out:
            out.append(label)
    return out


def _hv_piece(p: dict) -> dict:
    """단품 기준 용량(ml)/무게(g)/개수(n, unit, mul) — 상품명 우선."""
    t = p.get("name") or ""
    out: dict = {}
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ml|L)(?!\s*당)", t)
    if m:
        out["ml"] = float(m.group(1)) * (1000 if m.group(2) == "L" else 1)
        mm = re.search(r"(?:ml|L)\s*[,×x]?\s*(\d+)\s*(?:개(?!입)|팩|묶음|세트|박스)", t[m.start():])
        out["ml_mul"] = int(mm.group(1)) if mm else 1
    m = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g)(?!\s*당)", t)
    if m:
        out["g"] = float(m.group(1)) * (1000 if m.group(2) == "kg" else 1)
        mm = re.search(r"(?:kg|g)\s*[,×x]?\s*(\d+)\s*(?:개(?!입)|팩|묶음|세트|박스)", t[m.start():])
        out["g_mul"] = int(mm.group(1)) if mm else 1
    mc = re.search(r"(\d+)\s*(개입|캡슐|롤|켤레|회분|매|장|개|입|p)(?![가-힣])", t)
    if mc:
        out["n"] = int(mc.group(1))
        out["n_unit"] = mc.group(2)
        mm = re.search(r"(?:개입|캡슐|롤|켤레|회분|매|장|개|입|p)\s*[,×x]?\s*(\d+)\s*(?:개(?!입)|팩|묶음|세트|박스)", t[mc.start():])
        out["n_mul"] = int(mm.group(1)) if mm else 1
    return out


def _hv_unit(p: dict):
    u = p.get("unitPrice") or ""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ml|L|g|kg|m|매|개|켤레|세트|캡슐|장|p)\s*당[^\d]*([\d,]+(?:\.\d+)?)\s*원", u)
    if not m:
        return None
    qty = float(m.group(1))
    unit = m.group(2)
    norm_unit, mul = {"L": ("ml", 1000), "kg": ("g", 1000), "p": ("매", 1)}.get(unit, (unit, 1))
    qty *= mul
    price = float(m.group(3).replace(",", ""))
    return (norm_unit, price / qty)


def _hv_josa(word: str, with_b: str, without_b: str) -> str:
    w = (word or "").strip()
    if not w:
        return without_b
    ch = w[-1]
    if "가" <= ch <= "힣":
        return with_b if (ord(ch) - 0xAC00) % 28 != 0 else without_b
    low = w.lower()
    if (low.endswith("kg") or low.endswith("g") or (low.endswith("l") and not low.endswith("ml"))):
        return with_b
    if low.endswith("ml") or low.endswith("mm") or low.endswith("cm") or low.endswith("w") or low.endswith("p"):
        return without_b
    if ch.isdigit() or "a" <= ch <= "z":
        return with_b if (ord(ch) % 2 == 0) else without_b
    return without_b


def hero_verdict(a: dict, b: dict) -> str:
    """한줄 결론 — 예: '리뷰·가성비는 A, 90롤·가격은 B' (모든 쌍 공통 자동 생성)."""
    ta, tb = _hv_text(a), _hv_text(b)
    pa_piece, pb_piece = _hv_piece(a), _hv_piece(b)
    fa, fb = _hv_features(a), _hv_features(b)
    feat_a = [x for x in fa if x not in fb]
    feat_b = [x for x in fb if x not in fa]
    cand: list[tuple] = []  # (카테고리 우선순위, 비율, side, label)

    def wnum(t):
        m = re.search(r"(\d+(?:\.\d+)?)\s*W(?!\s*케이블)", t)
        return float(m.group(1)) if m else None
    wa, wb = wnum(ta), wnum(tb)
    if wa and wb:
        r = max(wa, wb) / max(min(wa, wb), 1)
        if r >= 1.15:
            cand.append((1, r, "a" if wa > wb else "b", f"{(wa if wa > wb else wb):g}W"))
    elif wa and not wb and wa >= 300:
        cand.append((1, 1.0, "a", f"{wa:g}W"))
    elif wb and not wa and wb >= 300:
        cand.append((1, 1.0, "b", f"{wb:g}W"))

    va, vb = pa_piece.get("ml"), pb_piece.get("ml")
    ga, gb = pa_piece.get("g"), pb_piece.get("g")
    ca, cb = pa_piece.get("n"), pb_piece.get("n")
    na, nb = pa_piece.get("n_unit"), pb_piece.get("n_unit")
    norm = {"p": "매"}
    na_n, nb_n = norm.get(na, na), norm.get(nb, nb)
    if va and vb:
        xa, xb = va * pa_piece.get("ml_mul", 1), vb * pb_piece.get("ml_mul", 1)
        r = max(xa, xb) / max(min(xa, xb), 1)
        if r >= 1.2:
            if ca == cb and ca:
                big = va if va > vb else vb
            else:
                big = max(xa, xb)
            label = f"{big / 1000:g}L" if big >= 1000 else f"{big:g}ml"
            cand.append((2, r, "a" if xa > xb else "b", label))
    if ga and gb:
        r = max(ga, gb) / max(min(ga, gb), 1)
        if r >= 1.25:
            big = max(ga, gb)
            label = f"{big / 1000:g}kg" if big >= 1000 else f"{big:g}g"
            cand.append((3, r, "a" if ga > gb else "b", label))
        elif ca == cb or not ca or not cb:
            xa, xb = ga * pa_piece.get("g_mul", 1), gb * pb_piece.get("g_mul", 1)
            r2 = max(xa, xb) / max(min(xa, xb), 1)
            if r2 >= 1.25:
                big = max(xa, xb)
                label = f"{big / 1000:g}kg" if big >= 1000 else f"{big:g}g"
                cand.append((3, r2, "a" if xa > xb else "b", label))
    if ca and cb and na_n == nb_n:
        xa, xb = ca * pa_piece.get("n_mul", 1), cb * pb_piece.get("n_mul", 1)
        r = max(xa, xb) / max(min(xa, xb), 1)
        if r >= 1.15:
            cand.append((4, r, "a" if xa > xb else "b", f"{(xa if xa > xb else xb)}{na_n}"))

    sa = re.search(r"(\d+(?:\.\d+)?)\s*(cm|mm)", ta)
    sb = re.search(r"(\d+(?:\.\d+)?)\s*(cm|mm)", tb)
    if sa and sb:
        xa = float(sa.group(1)) / (10 if sa.group(2) == "mm" else 1)
        xb = float(sb.group(1)) / (10 if sb.group(2) == "mm" else 1)
        r = max(xa, xb) / max(min(xa, xb), 1)
        if r >= 1.1:
            cand.append((5, r, "a" if xa > xb else "b", f"{(xa if xa > xb else xb):g}cm"))
    ia = re.search(r"(\d+)\s*인치", ta)
    ib = re.search(r"(\d+)\s*인치", tb)
    if ia and ib:
        xa, xb = int(ia.group(1)), int(ib.group(1))
        r = max(xa, xb) / max(min(xa, xb), 1)
        if r >= 1.1:
            cand.append((5, r, "a" if xa > xb else "b", f"{(xa if xa > xb else xb)}인치"))
    elif ia and not ib:
        cand.append((5, 1.0, "a", f"{ia.group(1)}인치"))
    elif ib and not ia:
        cand.append((5, 1.0, "b", f"{ib.group(1)}인치"))

    num_a: list[str] = []
    num_b: list[str] = []
    for _prio, _r, side, label in sorted(cand, key=lambda x: (x[0], -x[1])):
        lst = num_a if side == "a" else num_b
        if not lst:
            lst.append(label)

    feats_a = num_a + [x for x in feat_a if x not in num_a]
    feats_b = num_b + [x for x in feat_b if x not in num_b]

    ra, rb = a.get("reviews") or 0, b.get("reviews") or 0
    pa, pb = a.get("price") or 0, b.get("price") or 0
    ua, ub = _hv_unit(a), _hv_unit(b)
    traits_a: list[str] = []
    traits_b: list[str] = []
    if feats_a:
        traits_a.append(feats_a[0])
    if feats_b:
        traits_b.append(feats_b[0])
    if ra and rb and max(ra, rb) / max(min(ra, rb), 1) >= 1.05:
        (traits_a if ra > rb else traits_b).append("리뷰")
    if ua and ub and ua[0] == ub[0]:
        lo, hi = sorted((ua[1], ub[1]))
        if hi / max(lo, 1e-9) >= 1.12:
            (traits_a if ua[1] < ub[1] else traits_b).append("가성비")
    if pa and pb and abs(pa - pb) / max(pa, pb) >= 0.03:
        (traits_a if pa < pb else traits_b).append("가격")

    def clean(xs):
        out: list[str] = []
        for x in xs:
            if x not in out:
                out.append(x)
        return out
    traits_a, traits_b = clean(traits_a), clean(traits_b)

    def phrase(traits, side):
        t2 = traits[:2]
        # 직관적 선택 공식: '가격·가성비 좋으면 B', '리뷰 좋으면 A', '12.6L 원하면 A'
        friendly = []
        for x in t2:
            if x in ("리뷰", "가성비", "가격"):
                friendly.append(x)
            else:
                friendly.append(x)
        joined = "·".join(friendly)
        if any(x in ("리뷰", "가성비", "가격") for x in t2):
            return f"{joined} 좋은 건 {side}"
        return f"{joined} 원하면 {side}"

    if traits_a and traits_b:
        return phrase(traits_a, "A") + " · " + phrase(traits_b, "B")
    if traits_a:
        return "·".join(traits_a[:3]) + " 모두 A 추천"
    if traits_b:
        return "·".join(traits_b[:3]) + " 모두 B 추천"
    return "가격은 " + ("A" if pa < pb else "B") + ", 리뷰는 " + ("A" if ra >= rb else "B")


# >>> v25.2 HERO_FIT_SHORT
HERO_FIT_SHORT = {
    "dryrack-comet": "대형 2단 · 실내 빨래 넓게 펴기",  # A · 코멧 빨래건조대
    "dryrack-panmulsan-stainless-foldable": "스텐 접이식 · 좁은 자리엔 접어서",  # B · 팬물산 빨래건조대
    "massager-hyuplus-c11": "무선 커브건 · 목·어깨 집에서 풀기",  # A · 휴플러스 마사지기
    "massager-omron-hvf022-2": "저주파 2개 세트 · 온 가족 함께",  # B · 오므론 마사지기
    "microwave-cuckoo": "다이얼만 돌리면 끝 · 20L 자취용",  # A · 쿠쿠 전자레인지 700W
    "microwave-magicchef-memgw20u": "다이얼+버튼 · 시간 설정까지 세밀하게",  # B · 매직쉐프 전자레인지
    "mat-hanil": "가벼운 2만 원대 · 1인 침대 150W",  # A · 한일의료기 전기요 150W
    "mat-hanilplus-hip3000-large": "대형 양면 · 2인 침대까지 덮는 사이즈",  # B · 한일플러스 전기요
    "keyboard-pleigo-kb10": "9천 원대 슬림 · 태블릿에 붙이기",  # A · PLEIGO 키보드
    "keyboard-logitech-k120": "유선 풀배열 · 오래 쓰는 사무용",  # B · 로지텍 키보드
    "keyboard-cox-ck01-red": "조용한 적축 · 게임·타건 재미",  # A · COX 키보드
    "keyboard-inote-bluetooth-k608rb": "멀티페어링 · 기기 3대 번갈아 쓰기",  # B · 아이노트 키보드
    "iron-shinil-sei-gy58a": "유무선 3만 원대 · 코드 없이 다리기",  # A · 신일 스팀다리미
    "iron-tefal-fv2839k0": "스팀 중심 · 셔츠 주름 빠르게 펴기",  # B · 테팔 스팀다리미
    "yogamat-arif-nbr": "1만 원대 NBR · 바닥 쿠션 가볍게",  # A · 아리프 요가매트
    "yogamat-melkin-tpe-8mm-3": "TPE 8mm 3개 · 두께감 있는 홈트",  # B · 멜킨스포츠 요가매트
    "charger-gan65-goodvalue": "65W 3포트 · 노트북까지 한 대로",  # A · 굿밸류 충전기
    "charger-boltik-50w-cc": "50W+케이블 세트 · 가볍게 1만 원대",  # B · 볼틱 충전기
    "monitorstand-hp": "3단 높이조절 · 시선 올리고 수납까지",  # A · 홈플래닛 3단 높이조절 모니터 받침대
    "monitorstand-imhome-simplec": "9천 원대 심플 · 모니터 아래 공간 살리기",  # B · 아임홈리빙 심플C 모니터 받침대
    "heater-homeplanet-ptc-tower-dq2133r": "리모컨 타워형 · 침실 보조 난방",  # A · 홈플래닛 온풍기
    "heater-haanheeh-p5000m": "4만 원대 타워형 · 책상 옆 집중 난방",  # B · 한경희생활과학 온풍기
    "tissue-kleenex-deco": "48롤 3겹 · 인기 브랜드 대용량",  # A · 크리넥스 화장지
    "toiletroll-codi-lavender-30-3": "90롤 대용량 · 오래 사지 않기",  # B · 코디 화장지
    "rice-hetbahn": "1,100원대 잡곡밥 · 쟁여 두는 비상식량",  # A · 햇반 현미·흑미·보리 잡곡밥 210g × 2
    "rice-ottogi-white-210x36": "흰밥 36개 · 밥 짓기 귀찮은 날",  # B · 오뚜기 즉석밥
    "softener-pigeon-pinkrose-refill": "12.6L 리필 · 빨래 잦은 집에 넉넉",  # A · 피죤 섬유유연제
    "softener-snuggle-huggablecotton-4l": "허거블 코튼향 4L · 향 좋아하는 집",  # B · 스너글 섬유유연제
    "milk-lacfree-mini-125-144": "락토프리 125ml · 우유가 부담될 때",  # A · 소화가잘되는우유
    "milk-mtgt-lowfat-190-144": "저지방 190ml · 매일 한 팩씩 가볍게",  # B · 맛있는우유GT
    "hairdye-miseenscene-hellobubble-4": "거품형 4개 · 혼자서도 간편하게",  # A · 미쟝센 염색제
    "haircolor-rien-heukmo-2": "새치 커버 24회분 · 자연스럽게 덮기",  # B · 리엔 염색제
    "diffuser-kundal-hinoki-4": "500ml 4개 · 집 전체 같은 향으로",  # A · 쿤달 디퓨저
    "diffuser-ascent-greenairy-8": "200ml 8개 · 방·화장실 나눠 두기",  # B · 에이센트 디퓨저
    "capsule-dolcegusto-starbucks-12x4": "48캡슐 · 스타벅스 하우스 블렌드",  # A · 스타벅스 캡슐커피
    "capsule-dolcegusto-lungo-30-2": "60캡슐 · 두고두고 뽑아 마시기",  # B · 돌체구스토 캡슐커피
    "milk-namyang-gt-900x4": "9천 원 안쪽 · 900ml 4개 매일 우유",  # A · 남양유업 우유
    "milk-mamiseoul-lowfat-900x4": "저지방 900ml 4개 · 8천 원대 실속",  # B · 맛있는우유GT
    "dishsoap-trio-antibac-10": "1kg 10개 · 설거지 많은 집·매장용",  # A · 트리오 주방세제
    "dishsoap-pril-wildberry-5": "베이킹소다 5개 · 향 있는 세제 찾을 때",  # B · 프릴 주방세제
    "catpuree-goodbalance-12x120": "짜먹는 120개 · 기호 좋은 냥이용",  # A · 굿밸런스 고양이 짜먹는 간식 플러스
    "catsnack-dongwon-moist-60": "80g 60개 습식 · 밥에 섞어 주기",  # B · 동원뉴트리플랜 고양이 모이스트루 습식 간식
    "dishsoap-soonsaem-baking-soda-14l-2": "6천 원대 2개 · 가볍게 바꿔 쓰기",  # A · 순샘 주방세제
    "dishsoap-chamgreen-pomegranate-860x2": "석류식초 2개 · 냄새 잡는 설거지",  # B · 참그린 주방세제
    "socks-basealpha-mid-10": "무지 10켤레 · 기본 양말 한 번에",  # A · 베이스알파에센셜 양말
    "socks-roji-color-mid-10": "컬러 10종 · 매일 색 바꿔 신기",  # B · ROJI 양말
    "capsule-starbucks-veranda-6": "72캡슐 · 스타벅스 베란다 블렌드",  # A · 스타벅스 캡슐커피
    "capsule-dolcegusto-lungo-decaf-5": "디카페인 80캡슐 · 카페인 부담 적게",  # B · 돌체구스토 캡슐커피
    "detergent-acts-indoor-3": "실내건조 8.1L · 실내 빨래 냄새 줄이기",  # A · 액츠 퍼펙트 실내건조 액상세제 일반용
    "detergent-atosafe-dustmite-25l-4": "10L 대용량 · 침구 세탁 자주 할 때",  # B · 아토세이프 집먼지 진드기 세탁 액상세제 본품
    "capsule-dolcegusto-starbucks-espresso-3": "36캡슐 · 진한 에스프레소 한 잔",  # A · 돌체구스토 캡슐커피
    "capsule-illy-classico-2": "42캡슐 · 부드러운 클래식 맛",  # B · 일리 캡슐커피
    "diffuser-veca-aqua-2": "2개 선물세트 · 1만 원 아래 방향",  # A · 뷰카 디퓨저
    "diffuser-cocodor-refill-soap-200-5": "200ml 5개 · 화장실·현관 저렴 리필",  # B · 코코도르 디퓨저
    "catcan-sajo-loveit-160x24": "160g 24캔 · 사료 위에 토핑으로",  # A · 사조 러브잇 고양이 레드라벨 간식캔
    "cattreat-partymix-original-170-4": "한 알씩 4봉지 · 간식 던져 주기",  # B · 파티믹스 고양이 간식
    "softener-downy-white-tea-lily-1l-6": "1L 6개 · 향 오래 남기기",  # A · 다우니 섬유유연제
    "softener-pigeon-regular-yellowmimosa-refill-4": "9.2L 리필 · 1만 원대 대용량",  # B · 피죤 섬유유연제
    "dishsoap-pongpong": "6천 원 안쪽 · 기름기 많은 설거지",  # A · 퐁퐁 주방세제
    "dishsoap-soonsaem-grapefruit-3": "1.6L 3개 · 기름때 저렴하게",  # B · 순샘 주방세제
    "hotpack-happyday-pocket-150g-100": "150g 100개 · 한 겨울 넉넉히",  # A · 해피데이 핫팩
    "hotpack-bulgomhousa-patch-50g-200": "붙이는 200개 · 옷 안쪽에 오래",  # B · 불곰하사 핫팩
    "mopcloth-cakecleanup-30x10": "30매 10팩 · 원룸 바닥 자주 닦기",  # A · 케이크린업 청소포
    "dustcloth-scotch-pet60x3": "정전기 60매×3개 · 머리카락 한 번에",  # B · 스카치브라이트 청소포 (v26.9: 60매 1팩 오해 → 60매×3개=180매)
    "softener-downy-indoor-freshclean-5": "실내건조 5L · 2만 원대 향",  # A · 다우니 섬유유연제
    "softener-pigeon-indoor-mysticrain-refill-2": "실내건조 4.6L · 1만 원대 실속",  # B · 피죤 섬유유연제
    "kitchentowel-comet-150": "48롤 대용량 · 오래 쓰는 주방",  # A · 코멧 키친타월
    "kitchentowel-kleenex-master-5": "3롤 5팩 · 도톰한 흡수력",  # B · 크리넥스 키친타월
    "kitchentowel-kodi-ukp-6x20": "6롤 20팩 · 기름 흡수 좋은 타월",  # A · 코디 기름먹는 천연펄프 키친타올
    "kitchentowel-monariza-natureblanc-96": "150매 96개 · 한 박스 대용량",  # B · 모나리자 네이처블랑 에어볼 키친타올
    "tumbler-stanley-quencher-887": "887ml 대용량 · 책상·차에서 오래",  # A · 스탠리 텀블러
    "tumbler-locknlock-metro-mint-475-2": "475ml 2개 · 밀폐 머그로 출근",  # B · 락앤락 텀블러
    "catsnack-temptations-mixup-75x5": "3가지 맛 5봉 · 좋아하는 맛 골라",  # A · 템테이션 고양이 믹스업 스낵
    "cattreat-pororo-snack-40-36": "40g 36봉 · 작게 자주 간식",  # B · 에이비에스엘 뽀로로 맛있는 고양이 스낵
    "multitap-sseazio": "개별 스위치 3구 · 대기전력 차단",  # A · 써지오 멀티탭
    "powerstrip-swethome-4out-1m": "4구 납작 · 책상 위 문어발 정리",  # B · 스윗홈 멀티탭
    "dishsoap-soonsaem-lime-4": "12L 대용량 · 설거지 많은 집에",  # A · 순샘 주방세제
    "dishsoap-pril-greenherb-6": "1L 6개 · 베이킹소다 그린허브",  # B · 프릴 주방세제
    "cuttingboard-doble-antibac": "항균 도마 1개 · 위생적으로 손질",  # A · 도블레 도마
    "cuttingboard-modori-clean-2": "도마 2개 세트 · 채소·고기 분리",  # B · 모도리 도마
    "monitorarm-nb-f80": "가스스프링 · 32인치까지 단단하게",  # A · 노스바유 모니터암
    "monitorarm-camel-ca1": "2만 원대 싱글암 · 좁은 책상용",  # B · 카멜 모니터암
    "handwash-ikekkut-portable-5": "50ml 5개 · 가방에 넣고 다니기",  # A · 아이깨끗해 휴대용 핸드워시 레몬향
    "handwash-kleenex-foam-lilac-4l-2": "4L 2개 · 욕실 대용량 리필",  # B · 크리넥스 폼솝 핸드워시 로즈라일락향
    "towel-softtouch-hotel": "180g 10장 · 손님용·여유분 채우기",  # A · 소프트터치 호텔수건
    "towel-cottoncloud-200g-5": "200g 40수 · 도톰한 감촉 5장",  # B · 코튼클라우드 호텔수건
    "facemask-blackyak-cool-3": "쿨 안면 3개 · 자전거·등산 햇빛",  # A · 블랙야크 마스크
    "facemask-9fx-cool": "썸머 페이스가드 · 러닝 얼굴 시원",  # B · 나인에프엑스 마스크
    "mat-gompyohanil-msc100gy-single": "싱글 카본매트 · 침대 속만 따뜻",  # A · 곰표한일 전기장판
    "mat-hanilmedical-ondol-lancho-mini": "거실 온돌매트 · 소파 앞 발밑",  # B · 한일의료기 거실용 온돌마루 전기매트 난초
    "tumbler-oslo-outback-350": "350ml 슬림 · 가방에 쏙 출근길",  # A · 오슬로 텀블러
    "tumbler-locknlock-pop-2": "350ml 2개 · 카페서 원터치로",  # B · 락앤락 텀블러
    "mop-comet-set-2": "막대걸레 세트 · 바닥 청소 시작용",  # A · 코멧 청소포
    "mopcloth-monstergel-refill-24-2": "도톰 리필 2팩 · 물걸레 교체용",  # B · 몬스터겔 청소포
    "towel-terryfarmer-200g-white-20": "200g 20장 · 자취 수건 한 번에",  # A · 테리파머 수건
    "towel-songwol-180g-40s-navy-10": "국산 40수 10장 · 넉넉히 갖추기",  # B · 송월타월 수건
    "pot-cookin-greenwood-24": "24cm 양수냄비 · 라면·찌개 한 냄비",  # A · 쿠킨 냄비
    "pot-sisaem-jeongol-24-2": "24cm 2개 · 전골·찌개 넉넉히",  # B · 시샘 냄비
    "pen-pilot-frixion-ball-3c": "지워지는 3색 · 회의·필기용",  # A · 프릭션 볼펜
    "pen-monami-tripis-36": "36개 묶음 · 필기 입문 데일리",  # B · 모나미 볼펜
    "laminatingfilm-loadmail-a4-400": "A4 400매 · 자격증·자료 코팅",  # A · 로드메일코리아 코팅필름
    "laminatingfilm-hyundai-a4-250": "A4 250매 · 2만 원대 코팅",  # B · 현대오피스 코팅필름
    "towel-cottoncloud-220g-deepgray-5": "220g 40수 · 도톰·흡수 좋은 수건",  # A · 코튼클라우드 호텔수건
    "towel-cottonharmony-200g-pink-5": "200g 40수 · 캔디핑크 포인트",  # B · 코튼하모니 호텔수건
    "socks-basealpha-halfgolji-10": "하프 골지 10켤레 · 데일리 무지",  # A · 베이스알파 양말
    "socks-dubalro-sneaker-ankle-10": "발목 10켤레 · 스니커즈에 딱",  # B · 두발로 양말
    "lintremover-philips-gc026": "1만 원대 · 겨울 니트 보풀 정리",  # A · 필립스 보풀제거기
    "lintremover-deluce-sflt303": "9천 원대 · 코트 보풀 빠르게",  # B · 델루체 보풀제거기
    "deskmat-leto": "짱구 장패드 2개 · 책상 꾸미기",  # A · 레토 마우스
    "deskmat-yast-leather-wide": "가죽 와이드 · 깔끔한 책상 매트",  # B · 야스트 마우스
    "pen-jetstream-sxn150-40": "0.7mm 40개 · 번짐 없이 부드럽게",  # A · 제트스트림 볼펜
    "pen-pilot-juiceup-05-20": "0.5mm 20개 · 슬림 그립 필기",  # B · 파이롯트 볼펜
    "saucepan-tamsa-ceramic-18": "18cm 편수 · 1인분 라면·찌개",  # A · 탐사 냄비
    "pot-cookin-wood-ceramic-20": "20cm 편수 · 두부찌개까지",  # B · 쿠킨 냄비
    "airfryer-oyeah": "부담 없는 4만 원대 · 속 보이는 5L 실속형",  # A · OYEAH 에어프라이어
    "airfryer-zilec-oven-18l": "3~4인 넉넉하게 · 부피 큰 요리 한 번에",  # B · 자일렉 에어프라이어
    "mopcloth-basic-12": "12팩 묶음 · 바닥 청소 오래",  # A · 기본에 청소포
    "mopcloth-3m-doubleaction-20p-5": "더블액션 5팩 · 물걸레 교체 자주",  # B · 스카치브라이트 청소포
    "keyboard-cox-ck420-mech": "청축 기계식 · 경쾌한 타건감",  # A · COX 키보드
    "keyboard-abko-k560-red": "적축 기계식 · 조용한 타건 원할 때",  # B · 앱코 키보드
    "keyboardset-logitech-mk235": "무선 세트 · 데스크 한 번에 정리",  # A · 로지텍 마우스
    "mouse-redbean-dual-receiver-a37r": "무소음 충전식 · 도서관·사무실용",  # B · 레드빈 마우스
}
# <<< v25.2 HERO_FIT_SHORT

# >>> v25.5 HERO_CON_SHORT
# 오늘의 맞대결 61쌍 '아쉬운 점' — A·B가 같은 말(예: 둘 다 '보관 공간')로 겹치지 않게
# 실제 선택 갈림길(단가 배수·용량·향·호환·소음·색상 등)이 드러나는 서로 다른 구체 문구로 교정.
HERO_CON_SHORT = {
    "tissue-kleenex-deco": "10m당 230원으로 코디의 2배 비쌈 · 48롤뿐",
    "toiletroll-codi-lavender-30-3": "라벤더 향 호불호 · 90롤이라 보관 자리 크게 필요",
    "rice-hetbahn": "현미·흑미·보리 잡곡 식감 호불호 · 24개라 금방 떨어짐",
    "rice-ottogi-white-210x36": "흰쌀밥 단일 구성 · 30,500원 한 번에 결제",
    "softener-pigeon-pinkrose-refill": "리필 파우치 6개라 빈 용기 준비 필요 · 핑크로즈 향 호불호",
    "softener-snuggle-huggablecotton-4l": "100ml당 411원으로 피죤의 3.2배 · 4L 통이 부피 큼",
    "milk-lacfree-mini-125-144": "100ml당 516원으로 저지방 우유의 1.6배 · 144팩 냉장 보관",
    "milk-mtgt-lowfat-190-144": "지방을 뺀 담백한 맛 호불호 · 144개라 보관 자리 차지",
    "hairdye-miseenscene-hellobubble-4": "10g당 818원으로 리엔의 2.5배 · 4개라 반년 넘게 남음",
    "haircolor-rien-heukmo-2": "크림형이라 거품처럼 빠르게 바르기 번거로움 · 자연갈색 한 색",
    "diffuser-kundal-hinoki-4": "500ml 큰 병 4개라 향이 강하게 퍼질 수 있음 · 히노키 향 호불호",
    "diffuser-ascent-greenairy-8": "10ml당 217원으로 쿤달의 1.3배 · 200ml 8개라 리필 잦음",
    "capsule-dolcegusto-starbucks-12x4": "48캡슐(408g)로 60캡슐보다 12캡슐 적음 · 10g당 737원",
    "capsule-dolcegusto-lungo-30-2": "10g당 813원으로 스타벅스보다 10% 비쌈 · 60캡슐(390g)",
    "milk-namyang-gt-900x4": "일반 우유라 100ml당 247원으로 저지방보다 11원 비쌈",
    "milk-mamiseoul-lowfat-900x4": "저지방이라 고소한 지방 맛이 덜함 · 900ml 4개 빨리 마셔야 함",
    "dishsoap-trio-antibac-10": "1kg 10개(10kg)라 보관 자리와 무게 부담 큼",
    "dishsoap-pril-wildberry-5": "100ml당 470원으로 트리오의 2.1배 · 와일드베리 향 호불호",
    "catpuree-goodbalance-12x120": "12g 소포장이라 하루 여러 개 필요 · 10g당 210원",
    "catsnack-dongwon-moist-60": "80g×60개(4.8kg)라 보관 부피 큼 · 개봉 후 냉장 보관",
    "dishsoap-soonsaem-baking-soda-14l-2": "리필 1.4L×2라 용기 따로 준비 · 피톤치드 향 호불호",
    "dishsoap-chamgreen-pomegranate-860x2": "860ml×2로 순샘의 61% 용량 · 100ml당 355원으로 1.6배",
    "socks-basealpha-mid-10": "무지 단색 10켤레뿐이라 디자인 단조 · 컬러 선택 없음",
    "socks-roji-color-mid-10": "10색 컬러라 취향에 안 맞는 색이 섞임 · 중목이라 여름엔 더움",
    "capsule-starbucks-veranda-6": "카페인 든 일반 블렌드 · 72캡슐(612g)이라 80캡슐보다 적음",
    "capsule-dolcegusto-lungo-decaf-5": "디카페인이라 각성 효과는 없음 · 10g당 742원으로 40원 비쌈",
    "detergent-acts-indoor-3": "일반용이라 드럼 겸용 여부 확인 필요 · 100ml당 328원으로 1.8배",
    "detergent-atosafe-dustmite-25l-4": "집먼지 진드기용이라 실내건조 냄새엔 덜 특화 · 10L 보관 자리 부담",
    "capsule-dolcegusto-starbucks-espresso-3": "5.5g 소캡슐 36잔뿐 · 10g당 1,236원으로 일리의 1.4배",
    "capsule-illy-classico-2": "일리 전용 머신 호환 확인 필요 · 42캡슐(281g)",
    "diffuser-veca-aqua-2": "260ml 2개뿐이라 큰 방은 금방 옅어짐 · 아쿠아키스 향 호불호",
    "diffuser-cocodor-refill-soap-200-5": "리필액만 와서 용기·막대 별도 · 비누향 취향 갈림",
    "catcan-sajo-loveit-160x24": "160g 큰 캔 24개라 개봉 후 냉장 보관·자리 차지",
    "cattreat-partymix-original-170-4": "10g당 353원으로 사조 캔의 6.8배 · 4봉지라 습기 차단 필요",
    "softener-downy-white-tea-lily-1l-6": "100ml당 448원으로 피죤의 3.2배 · 1L 6통",
    "softener-pigeon-regular-yellowmimosa-refill-4": "리필형이라 빈 통 필요 · 9.2L라 무게·보관 부담",
    "dishsoap-pongpong": "총 2.4L로 순샘 4.8L의 절반 · 민트향 취향 갈림",
    "dishsoap-soonsaem-grapefruit-3": "리필형이라 펌프 용기 별도 · 자몽 향 호불호",
    "hotpack-happyday-pocket-150g-100": "1개당 439원으로 붙이는 핫팩의 2.7배 · 150g 100개 보관 부피",
    "hotpack-bulgomhousa-patch-50g-200": "50g 소형 붙이는형이라 옷에 붙여야 · 200개 대량",
    "mopcloth-cakecleanup-30x10": "내 밀대 규격·사이즈 확인 필요 · 300매라 보관 자리 필요",
    "dustcloth-scotch-pet60x3": "정전기용이라 물때·기름때는 잘 안 지워짐 · 10매당 723원으로 1.5배",
    "softener-downy-indoor-freshclean-5": "100ml당 567원으로 피죤의 1.7배 · 1L 5통 보관",
    "softener-pigeon-indoor-mysticrain-refill-2": "리필형이라 통 필요 · 2.3L 2개라 무거움",
    "kitchentowel-comet-150": "48롤(총 1,548m)이라 보관 부피 큼 · 2겹이라 도톰함은 아쉬움",
    "kitchentowel-kleenex-master-5": "1m당 81원으로 코멧의 3.9배 · 15롤뿐이라 금방 소진",
    "kitchentowel-kodi-ukp-6x20": "120롤(92,280원) 대용량이라 보관 자리 크고 한 번에 큰 지출",
    "kitchentowel-monariza-natureblanc-96": "150매 96개 박스(14,400매) · 낱개 소량 구매 불가",
    "tumbler-stanley-quencher-887": "887ml·손잡이로 크고 무거워 가방 휴대 불편 · 48,400원 한 개",
    "tumbler-locknlock-metro-mint-475-2": "475ml 소용량이라 물 자주 채움 · 민트색 한 가지",
    "catsnack-temptations-mixup-75x5": "75g 5개뿐이라 36봉보다 금방 떨어짐 · 10g당 330원으로 2.8배",
    "cattreat-pororo-snack-40-36": "40g 36봉 대량이라 보관 자리 필요 · 10g당 116원",
    "multitap-sseazio": "3구라 4구보다 한 칸 적음 · 스위치별 어느 가전인지 헷갈림",
    "powerstrip-swethome-4out-1m": "1m 짧은 선과 4구 한정 · 리뷰 2,765개로 표본 적음",
    "dishsoap-soonsaem-lime-4": "3L 4개 12L라 보관 자리·무게 부담 · 라임 향 호불호",
    "dishsoap-pril-greenherb-6": "100ml당 411원으로 순샘의 2.8배 · 리필형이라 용기 필요",
    "cuttingboard-doble-antibac": "1개뿐이라 채소·고기 분리 어려움 · 17,010원 한 장",
    "cuttingboard-modori-clean-2": "2개 세트라 도마 자리 부족 · 리뷰 5,012개로 표본 적음",
    "monitorarm-nb-f80": "최대 9kg·32인치까지만 가능 · 베사 규격 맞춰야 설치",
    "monitorarm-camel-ca1": "최대 무게·인치 표기 없어 대형 모니터엔 불확실 · 리뷰 4,855개",
    "handwash-ikekkut-portable-5": "50ml 5개 소용량으로 100ml당 6,424원 · 집에서 쓰기엔 적음",
    "handwash-kleenex-foam-lilac-4l-2": "4L 2통(8L)이라 리필 통 나눠 담아야 함 · 라일락 향 호불호",
    "towel-softtouch-hotel": "180g 30수라 200g 40수보다 얇음 · 진그레이 한 색",
    "towel-cottoncloud-200g-5": "1개당 3,980원으로 소프트터치보다 1.5배 · 블루그레이 한 색·5장",
    "facemask-blackyak-cool-3": "1개당 5,623원으로 나인에프엑스보다 2.5배 · 쿨 소재라 한겨울 보온 불가",
    "facemask-9fx-cool": "1개뿐이라 세탁 전 교체 어려움 · 트로피칼 레드 한 색",
    "mat-gompyohanil-msc100gy-single": "싱글 105×180cm라 2인 침대엔 작음 · EMF 카본 단일",
    "mat-hanilmedical-ondol-lancho-mini": "미니 70×183cm 거실용 폭이라 침대엔 좁음 · 57,200원으로 1.3배",
    "tumbler-oslo-outback-350": "1개 19,110원으로 락앤락 2개보다 개당 5,000원 비쌈 · 350ml 소용량",
    "tumbler-locknlock-pop-2": "멜론민트 한 색뿐 · 1개당 14,155원",
    "mop-comet-set-2": "정전기 청소포라 물걸레질엔 아쉬움 · 2세트라 안 쓰는 1세트 보관",
    "mopcloth-monstergel-refill-24-2": "리필만 와서 전용 밀대 필요 · 10매당 4,329원으로 단가 높음",
    "towel-terryfarmer-200g-white-20": "30수라 40수 송월보다 촘촘함 덜함 · 흰색 20장 변색 관리",
    "towel-songwol-180g-40s-navy-10": "1개당 4,080원으로 테리파머보다 1.5배 · 진청 한 색뿐",
    "pot-cookin-greenwood-24": "24cm라 3~4인 국물 요리엔 작음 · 한 개뿐",
    "pot-sisaem-jeongol-24-2": "24cm 2개라 주방 수납 부담 · 1개당 12,525원",
    "pen-pilot-frixion-ball-3c": "1개당 4,490원으로 모나미의 20배 · 0.38mm 얇은 심",
    "pen-monami-tripis-36": "36개 대량이라 다 쓰기 오래 걸림 · 0.7mm 굵은 심",
    "laminatingfilm-loadmail-a4-400": "400매라 자료 적으면 남음 · 코팅기 별도 필요",
    "laminatingfilm-hyundai-a4-250": "250매뿐이라 대량 출력엔 부족 · 1매당 80원으로 4원 비쌈",
    "towel-cottoncloud-220g-deepgray-5": "220g 두께라 건조가 늦음 · 딥그레이 한 색·1개당 4,750원",
    "towel-cottonharmony-200g-pink-5": "200g으로 220g보다 얇음 · 캔디핑크 한 색라 변색 관리",
    "socks-basealpha-halfgolji-10": "하프 골지 무지라 무늬·컬러 없이 단조로움",
    "socks-dubalro-sneaker-ankle-10": "발목 기장이라 추울 때 발목 시림 · 리뷰 6,030개로 표본 적음",
    "lintremover-philips-gc026": "날 닿는 부분만 제거돼 두꺼운 보풀은 반복 · 2,000원 비쌈",
    "lintremover-deluce-sflt303": "유선형이라 콘센트 가까이서만 사용 · 화이트 한 색",
    "deskmat-leto": "780×300mm 캐릭터 무늬 호불호 · 2개라 1장당 8,750원",
    "deskmat-yast-leather-wide": "가죽 재질이라 물·음식 얼룩 관리 필요 · 세탁 불가",
    "pen-jetstream-sxn150-40": "0.7mm 굵은 심·블루 한 색 40개로 다 쓰기 전 보관 부담",
    "pen-pilot-juiceup-05-20": "1개당 1,263원으로 제트스트림의 1.5배 · 0.5mm 얇은 심",
    "saucepan-tamsa-ceramic-18": "18cm 소형이라 1인분 라면·찌개 전용 · 14,070원",
    "pot-cookin-wood-ceramic-20": "20cm로도 3~4인 국물 요리엔 작음 · 17,370원으로 3,300원 비쌈",
    "airfryer-oyeah": "5L 바스켓이라 18L 오븐형보다 한 번 조리량 적음 · 세척·보관 자리",
    "airfryer-zilec-oven-18l": "18L 오븐형이라 주방 한 자리 크게 차지 · 예열이 더 걸림",
    "mopcloth-basic-12": "밀대 규격·사이즈 확인 필요 · 12팩이라 보관 자리",
    "mopcloth-3m-doubleaction-20p-5": "10매당 3,622원으로 단가 높은 편 · 20p 5팩 100매뿐",
    "keyboard-cox-ck420-mech": "청축이라 소리 커서 사무실·밤엔 부담 · 5,980원 비쌈",
    "keyboard-abko-k560-red": "적축이라 청축의 경쾌한 타건감은 덜함 · 유선 풀배열로 책상 넓게 차지",
    "keyboardset-logitech-mk235": "일반형 풀사이즈라 책상 폭 넓게 · 타자감은 기계식보다 단순",
    "mouse-redbean-dual-receiver-a37r": "마우스 하나뿐이라 키보드는 별도 · 충전식이라 USB-C 케이블 챙김",
    "dryrack-comet": "펼치면 1240×520mm로 방 한쪽 차지 · 무거운 이불은 흔들릴 수 있음",
    "dryrack-panmulsan-stainless-foldable": "접이식이라 펼친 높이가 낮음 · 리뷰 3,304개로 표본 적음",
    "massager-hyuplus-c11": "무선 충전식이라 사용 시간 제한·모터 소음 · 리뷰 1,125개",
    "massager-omron-hvf022-2": "103,500원으로 18,500원 비쌈 · 2개 세트라 1개만 필요하면 남음",
    "microwave-cuckoo": "표시창·자동 메뉴 없어 시간 설정은 다이얼 눈대중",
    "microwave-magicchef-memgw20u": "68,560원으로 14,000원 비쌈 · 20L라 큰 접시는 어려움",
    "mat-hanil": "1인용(M) 사이즈라 2인 침대엔 작음 · 150W",
    "mat-hanilplus-hip3000-large": "대형(135×180cm)이라 1인 침대엔 남고 접어 써야 · 39,000원",
    "keyboard-pleigo-kb10": "슬림 저소음이라 깊은 타자감 어려움 · 블랙 한 색",
    "keyboard-logitech-k120": "유선 전용이고 무선·LED 없음 · 4,000원 비쌈",
    "keyboard-cox-ck01-red": "유선 전용·풀배열이라 책상 폭 넓게 차지 · 네이비 한 색",
    "keyboard-inote-bluetooth-k608rb": "제조사축이라 기계식 타건감 없음 · 화이트 한 색",
    "iron-shinil-sei-gy58a": "유무선이라 충전 시간 필요·무게 있음 · 리뷰 1,660개",
    "iron-tefal-fv2839k0": "유선형이라 다림판 함께 필요 · 스팀 전용 주름 펴기 위주",
    "yogamat-arif-nbr": "NBR이라 TPE보다 무르고 초기 냄새 · 1개뿐",
    "yogamat-melkin-tpe-8mm-3": "8mm 두꺼워 균형 동작엔 둔함 · 3개 묶음 보관 부피",
    "charger-gan65-goodvalue": "3포트 동시 사용 시 출력 나뉨 · 케이블 별매",
    "charger-boltik-50w-cc": "50W라 고출력 노트북엔 부족할 수 있음 · 1포트뿐",
    "monitorstand-hp": "3단 단위로만 높이 조절 · 2,020원 비쌈",
    "monitorstand-imhome-simplec": "높이 조절이 아예 없어 시선 맞추기 어려움 · 9,990원",
    "heater-homeplanet-ptc-tower-dq2133r": "PTC 온풍기라 팬 소리 있고 방 전체 난방엔 부족 · 34,990원",
    "heater-haanheeh-p5000m": "48,900원으로 13,910원 비쌈 · 타워형이라 놓을 자리 차지",
    "electricblanket-perffier-carbon-single": "리뷰 1,217개로 적은 편 · 싱글 100×180cm",
}
# <<< v25.5 HERO_CON_SHORT


# v26.10: 한눈에 결론 수동 조정 — 자동 문구가 31~32자라 360px 한 줄(≤30자)을 넘어 두 줄로 접히던 3쌍
#  (실측 360px hero-copy 내용 폭 306px: 30자 이하 1줄 · 31자 이상 2줄)
HERO_VERDICT_FIX = {
    ("catpuree-goodbalance-12x120", "catsnack-dongwon-moist-60"): "리뷰 좋은 건 A · 80g·가성비 좋은 건 B",
    ("hotpack-happyday-pocket-150g-100", "hotpack-bulgomhousa-patch-50g-200"): "리뷰 좋은 건 A · 200개·가성비 좋은 건 B",
    ("dishsoap-pongpong-29l-4", "dishsoap-safe-mineral-refill-1l-3"): "가성비 좋은 건 A · 리뷰·가격 좋은 건 B",
    # v26.15: 단위당 A(100ml당 179원)가 B(100ml당 691원)보다 훨씬 싸므로 '가격 좋은 건 B'를 '총액 낮은 건 B'로 구분
    ("detergent-atosafe-dustmite-25l-4", "detergent-pigeon-moracella-indoor-23l"): "100ml당·리뷰 좋은 건 A · 총액 낮은 건 B",
    # v26.15: 단위가격 1개당 기준 통일 후 — 1개당은 B(847원)가 싸고 총액은 A(26,770원)가 싸다 → '가격' 대신 '총액'
    ("rice-hetbahn", "rice-ottogi-white-210x36"): "잡곡밥·총액 좋은 건 A · 36개·리뷰 좋은 건 B",
}


def hero_pool(data: dict) -> list[dict]:
    """v25: HERO_PAIRS 전면 재선별 — 같은 카테고리 · 같은 품목 · 비슷한 가격대(2.2배 이내)
    · 리뷰 1,000+ · 서로 다른 선택 포인트(브랜드/용량/스펙 상이)만 남긴 진짜 라이벌 쌍."""
    import math
    prods = [p for p in data.get("products", []) if p.get("cat") != "info"]
    elig = [p for p in prods if (p.get("reviews") or 0) >= 1000
            and isinstance(p.get("price"), int) and p["price"] > 0]
    toks = {p["id"]: _hero_norm_tokens(p) for p in elig}
    specs = {p["id"]: set(m.group(1) for m in _HERO_SPEC_RE.finditer(p.get("name") or "")) for p in elig}
    groups: dict = {}
    for p in elig:
        g = _hero_type_group(p)
        if g:
            groups.setdefault((p["cat"], g), []).append(p)

    def pair_score(a, b):
        if not (toks[a["id"]] & toks[b["id"]]):
            return None
        pa, pb = a["price"], b["price"]
        hi, lo = max(pa, pb), min(pa, pb)
        if hi / lo > 2.2 or hi - lo > max(15000, 0.55 * lo):
            return None
        if a["name"] == b["name"]:
            return None
        if (toks[a["id"]] ^ toks[b["id"]]) & set(HERO_BAD_TOK):
            return None
        sc = math.log10(a["reviews"] + 1) + math.log10(b["reviews"] + 1) + 4 * (1 - (hi - lo) / hi)
        if (a.get("brand") or "") != (b.get("brand") or ""):
            sc += 2.5
        if specs[a["id"]] != specs[b["id"]]:
            sc += 1.5
        return sc

    cat_order = {c["id"]: i for i, c in enumerate(data.get("categories", []))}
    cat_label = {c["id"]: c.get("label", "") for c in data.get("categories", [])}
    selected = []
    used = set()
    for (cat, g), arr in sorted(groups.items(), key=lambda kv: (cat_order.get(kv[0][0], 99), kv[0][1])):
        cand = []
        for i in range(len(arr)):
            for j in range(i + 1, len(arr)):
                sc = pair_score(arr[i], arr[j])
                if sc is not None:
                    cand.append((sc, arr[i], arr[j]))
        cand.sort(key=lambda x: (-x[0], x[1]["id"], x[2]["id"]))
        cap = 3 if len(arr) >= 6 else 2
        got = 0
        for sc, a, b in cand:
            if a["id"] in used or b["id"] in used:
                continue
            if hero_short_name(a) == hero_short_name(b):
                continue
            selected.append((sc, cat, g, a, b))
            used.add(a["id"])
            used.add(b["id"])
            got += 1
            if got >= cap:
                break

    selected.sort(key=lambda x: (-x[0], x[1], x[2], x[3]["id"]))
    pool = []
    HERO_BAD_PAIRS = {
        frozenset(("hygrometer-bruma-bt11", "battery-duracell-cr2032-4")),
        frozenset(("multitap-hyundai-server-4-hdsval-gn43t", "multitapbox-marketplan-woodwhite-10")),
        frozenset(("keyboardset-logitech-mk235", "mouse-redbean-dual-receiver-a37r")),
    }
    HERO_SHORT_FIX = {
        "햇반 현미·흑미·보리 잡곡밥 210g × 2": "햇반 잡곡밥 24개",
        "굿밸런스 고양이 짜먹는 간식 플러스": "굿밸런스 짜먹는 간식",
        "동원뉴트리플랜 고양이 모이스트루 습식 간식": "동원 모이스트루 습식",
        "아토세이프 집먼지 진드기 세탁 액상세제 본품": "아토세이프 액상세제",
        "사조 러브잇 고양이 레드라벨 간식캔": "사조 러브잇 간식캔",
        "동원 뉴트리플랜 고양이 뽀짜툰 건강 프로젝트": "동원 뉴트리플랜 캔",
        "모나리자 네이처블랑 에어볼 키친타올": "모나리자 에어볼 키친타올",
        "크리넥스 폼솝 핸드워시 로즈라일락향": "크리넥스 폼솝 핸드워시",
        "액츠 퍼펙트 실내건조 액상세제 일반용": "액츠 실내건조 세제",
        "홈플래닛 3단 높이조절 모니터 받침대": "홈플래닛 모니터 받침대",
    }
    for _sc, cat, g, a, b in selected:
        if frozenset((a["id"], b["id"])) in HERO_BAD_PAIRS:
            continue
        noun = g.replace("·", " ").strip()
        # v26.15: 책상 장패드(마우스 장패드) — 묶음 그룹 키 '마우스'는 그대로 두고 표기만 '마우스 장패드'로
        if noun == "마우스" and ("장패드" in (a.get("name") or "") or "장패드" in (b.get("name") or "")):
            noun = "마우스 장패드"
        shortA, shortB = hero_short_name(a), hero_short_name(b)
        shortA = HERO_SHORT_FIX.get(shortA, shortA)
        shortB = HERO_SHORT_FIX.get(shortB, shortB)
        # v25.2 비교표 열 헤더 — 같은 카테고리명 금지, 브랜드(고유 짧은 이름)로 구분 (61쌍 전부 상이)
        brandA = (a.get("brand") or "").strip()
        brandB = (b.get("brand") or "").strip()
        if not brandA or brandA == brandB:
            brandA = shortA.split(" ")[0]
        if not brandB or brandB == brandA:
            brandB = shortB.split(" ")[0]
        brandA, brandB = brandA[:12], brandB[:12]
        lead = (f"{hero_wa(shortA)} {shortB}, 같은 {cat_label.get(cat, '')} 안 "
                f"비슷한 가격대 {noun} 2종을 가격·리뷰·핵심 강점 3줄로 비교했어요.")
        if len(lead) > 82:
            lead = f"{hero_wa(shortA)} {shortB}, 비슷한 가격대 {noun} 2종을 3줄로 비교했어요."
        pool.append({
            "kind": "rival",
            "key": f"rival-{cat}-{a['id']}-{b['id']}"[:120],
            "cat": cat,
            "head": f"{noun},",
            "a": a["id"], "b": b["id"],
            "shortA": shortA, "shortB": shortB,
            "brandA": brandA, "brandB": brandB,
            "tags": [noun, noun],
            "lead": lead,
            "fitA": HERO_FIT_SHORT.get(a["id"]) or hero_fit_phrase(a.get("fit") or ""),
            "fitB": HERO_FIT_SHORT.get(b["id"]) or hero_fit_phrase(b.get("fit") or ""),
            "conA": hero_con_text(a),
            "conB": hero_con_text(b),
            "verdict": HERO_VERDICT_FIX.get((a["id"], b["id"]), hero_verdict(a, b)),
            "quiz": hero_quiz(a, b),
        })
    # v25.3: 풀 회전 제거 — 오늘의 쌍은 호출부에서 pool[dayNum % n] 로 고른다.
    #        (회전 + dayNum % n 이중 적용 시 매일 같은 old[0] 쌍만 나오던 버그 수정)
    return pool


def kst_today() -> dict:
    """KST 오늘 날짜/일련번호 — hero_pool JS(kstToday) 와 같은 계산."""
    kst_now = time.gmtime(time.time() + 9 * 3600)
    y, mo, d = kst_now.tm_year, kst_now.tm_mon, kst_now.tm_mday
    import datetime
    day_num = (datetime.date(y, mo, d) - datetime.date(1970, 1, 1)).days
    wd = "월화수목금토일"[datetime.date(y, mo, d).weekday()]
    return {"iso": f"{y:04d}-{mo:02d}-{d:02d}", "dayNum": day_num,
            "label": f"{mo}월 {d}일 ({wd})"}


_HERO_CHECK_SVG = ('<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                   'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>')
_HERO_MINUS_SVG = ('<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                   'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/></svg>')


def hero_buy_link(p: dict, label: str) -> str:
    """v26.4(전환율): 맞대결 A/B 메인 강조 버튼 — 상품 상세(/p/) 있으면 상세 직결, 없으면 쿠팡 제휴 링크 직결(금지어 0)."""
    pid = esc_attr(p["id"])
    if p.get("detailPage"):
        return f'<a class="btn primary hero-buy" href="/p/{pid}.html" data-hero-buy="{pid}" data-id="{pid}">{esc_text(label)}</a>'
    link = p.get("link") or ""
    if link:
        return (f'<a class="btn primary hero-buy" href="{esc_attr(link)}" target="_blank" rel="sponsored noopener noreferrer" '
                f'data-hero-buy="{pid}" data-id="{pid}">{esc_text(label)}</a>')
    return f'<button class="btn primary hero-buy" type="button" data-open="{pid}">{esc_text(label)}</button>'


def hero_static_slide(pair: dict, data: dict, iso: str) -> str:
    """오늘의 맞대결 static 슬라이드 1장 — JS heroSlideMarkup 과 같은 v25 장점 우선 템플릿."""
    prods = {p["id"]: p for p in data.get("products", [])}
    a, b = prods.get(pair["a"]), prods.get(pair["b"])
    if not a or not b:
        return ""
    la, lb = esc_text(pair["shortA"]), esc_text(pair["shortB"])
    t = pair["tags"] if len(pair.get("tags") or []) >= 2 else [pair["shortA"], pair["shortB"]]
    cmp_val = f"{pair['a']},{pair['b']}"
    ra_n, rb_n = a.get("reviews") or 0, b.get("reviews") or 0
    pa_n, pb_n = a.get("price") or 0, b.get("price") or 0
    rev_a = f"{ra_n:,}개" if isinstance(a.get("reviews"), int) else "—"
    rev_b = f"{rb_n:,}개" if isinstance(b.get("reviews"), int) else "—"
    # v26.9: 가격·리뷰 행은 승자 표시('총액 낮음'·'리뷰 많음'·hd-win)를 뺀 중립 표기 — 퀴즈 정답 스포일러 방지.
    #        (퀴즈 4유형: 단위당/총액·리뷰 많은 쪽·더 비싼 쪽·가격 차이 — 어느 유형이든 정답을 바로 알려 주지 않게)
    #        단위가격 보조줄(.hd-unit)·핵심 강점 단위가격·아쉬운 점 가격 토막·한눈에 결론의 승자는
    #        .hq-hide 칩('정답 후 공개')으로 가렸다가 퀴즈를 고르면 공개한다(v25.5 단위당 역전 정보는 정답 후 그대로 유지).
    ua, ub = hero_unit_short(a.get("unitPrice")), hero_unit_short(b.get("unitPrice"))
    ua_html = f'<em class="hd-unit"><span class="hq-hide">{esc_text(ua)}</span></em>' if ua else ""
    ub_html = f'<em class="hd-unit"><span class="hq-hide">{esc_text(ub)}</span></em>' if ub else ""
    con_a, con_b = hero_hide_text(hero_con_text(a)), hero_hide_text(hero_con_text(b))
    alt_a = esc_attr(a.get('imgAlt') or a['name'])
    alt_b = esc_attr(b.get('imgAlt') or b['name'])
    code_a, code_b = str(a.get("code") or ""), str(b.get("code") or "")
    code_a_html = f'<span class="vs-code" aria-label="상품번호 {esc_attr(code_a)}">#{esc_text(code_a)}</span>' if code_a else ""
    code_b_html = f'<span class="vs-code" aria-label="상품번호 {esc_attr(code_b)}">#{esc_text(code_b)}</span>' if code_b else ""
    verdict = hero_hide_verdict(pair.get("verdict") or "")
    kicker = esc_text(iso.replace("-", "."))
    lines = [
        f'        <article class="hero-slide is-today" data-hero-slide="0" data-hero-pair="{esc_attr(cmp_val)}" aria-roledescription="slide" aria-label="오늘의 맞대결">',
        '          <div class="hero-copy">',
        f'            <span class="hero-kicker">{kicker}</span>',
        f'            <h2>{esc_text(pair["head"])}<br> <span class="hl">{la}</span> vs <span class="hl">{lb}</span></h2>',
        f'            <p class="hero-verdict"><span class="hv-k">한눈에 결론</span> <span class="hv-t">{verdict}</span></p>',
        '            <div class="hero-pros" role="group" aria-label="이런 분께 딱!">',
        '              <span class="hero-pros-badge">이런 분께 딱!</span>',
        f'              <div class="hero-pros-row"><span class="hp-side" aria-label="A · {la}">A</span> <span class="hp-fit">{esc_text(pair["fitA"])}</span></div>',
        f'              <div class="hero-pros-row"><span class="hp-side" aria-label="B · {lb}">B</span> <span class="hp-fit">{esc_text(pair["fitB"])}</span></div>',
        '            </div>',
        '            <div class="hero-compare hero-diff" role="table" aria-label="핵심 차이 3줄 비교">',
        f'              <div class="hero-diff-row hd-head" role="row"><span class="hd-k" role="columnheader"></span><span class="hd-cell hd-a" role="columnheader">A · {esc_text(pair.get("brandA") or t[0])}</span><span class="hd-cell hd-b" role="columnheader">B · {esc_text(pair.get("brandB") or t[1])}</span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">가격</span><span class="hd-cell hd-a" role="cell"><strong>{esc_text(a["priceText"])}</strong>{ua_html}</span><span class="hd-cell hd-b" role="cell"><strong>{esc_text(b["priceText"])}</strong>{ub_html}</span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">리뷰</span><span class="hd-cell hd-a" role="cell"><strong>{rev_a}</strong></span><span class="hd-cell hd-b" role="cell"><strong>{rev_b}</strong></span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">핵심 강점</span><span class="hd-cell hd-a" role="cell">{hero_spec_html(a)}</span><span class="hd-cell hd-b" role="cell">{hero_spec_html(b)}</span></div>',
        '            </div>',
        '            <div class="hero-cons" role="note" aria-label="아쉬운 점">',
        '              <span class="hc-k">아쉬운 점</span>',
        '              <span class="hero-cons-rows">',
        f'                <span class="hd-con"><span class="hc-side">A</span> {con_a}</span>',
        f'                <span class="hd-con"><span class="hc-side">B</span> {con_b}</span>',
        '              </span>',
        '            </div>',
        '            <div class="btn-row hero-btns">',
        f'              {hero_buy_link(a, "A 현재가 보기 →")}',
        f'              {hero_buy_link(b, "B 현재가 보기 →")}',
        f'              <button class="btn hero-save-all" type="button" data-hero-save="{esc_attr(cmp_val)}">둘 다 찜</button>',
        f'              <button class="btn" type="button" data-hero-cmp="{esc_attr(cmp_val)}" aria-label="오늘의 맞대결 상세 비교 열기">상세 비교</button>',
        '            </div>',
        hero_quiz_html(pair),
        '          </div>',
        '          <div class="hero-media hero-vs" role="group" aria-label="A와 B 상품 사진 나란히 비교">',
        '            <div class="hero-vs-pane hero-vs-a">',
        f'              <div class="hero-vs-img"><img src="{esc_attr(a["img"])}" alt="{alt_a}" loading="eager" fetchpriority="high"></div>',
        f'              <span class="hero-vs-cap"><span class="vs-side">A</span><span class="vs-name">{la}</span>{code_a_html}</span>',
        '            </div>',
        '            <span class="hero-vs-badge" aria-hidden="true">VS</span>',
        '            <div class="hero-vs-pane hero-vs-b">',
        f'              <div class="hero-vs-img"><img src="{esc_attr(b["img"])}" alt="{alt_b}" loading="eager" fetchpriority="high"></div>',
        f'              <span class="hero-vs-cap"><span class="vs-side">B</span><span class="vs-name">{lb}</span>{code_b_html}</span>',
        '            </div>',
        '            <span class="hero-badge">오늘의 맞대결</span>',
        '            <span class="ad-badge">광고 포함</span>',
        '          </div>',
        '        </article>',
    ]
    return "\n".join(lines)


def hero_static_dots(n: int) -> str:
    m = min(n, 7)
    out = []
    for i in range(m):
        aria = "오늘의 맞대결 보기" if i == 0 else f"지난 맞대결 {i + 1} / {n} 보기"
        cur = ' aria-current="true"' if i == 0 else ""
        out.append(f'      <button class="c-dot{" active" if i == 0 else ""}" type="button" data-hero-go="{i}" aria-label="{aria}"{cur}></button>')
    if n > m:
        out.append(f'      <span class="hero-dots-more" aria-hidden="true">+{n - m}</span>')
    return "\n".join(out)


HOME_TOP_N = 10  # v26.2: 홈 메인 '오늘의 추천 상품 TOP 10' (PC 2줄×5칸)


def render_top10_board(data: dict, top10_ids: list[str], trends: dict) -> str:
    """v26.2 홈 '오늘의 추천 상품 TOP 10' 정적 선렌더 — 상품번호(#042)·확인일('가격·리뷰 M/D 기준') 병기.

    · 잔존 '직전 10분 대비 변동 없음' 변동 배지는 제거(v26) — 순위·가격·리뷰·확인일·상품번호만 노출.
    · JS renderTop10() 도 홈(#v12Top10Grid) 10장을 같은 규칙으로 그린다.
    """
    by_id = {p["id"]: p for p in data["products"]}
    out = []
    for i, pid in enumerate(top10_ids[:HOME_TOP_N]):
        p = by_id.get(pid)
        if not p:
            continue
        title = esc_text(p["name"])
        price = esc_text(p.get("priceText") or "")
        rev = p.get("reviews")
        has_toss = bool(toss_active(p))
        code = str(p.get("code") or "")
        md = md_of(p.get("updatedAt"))
        detail = f"/p/{pid}.html" if p.get("detailPage") else None
        href = esc_attr(detail) if detail else "#"
        open_attr = "" if detail else f' data-open="{esc_attr(pid)}" role="button"'
        ev = []
        if isinstance(rev, int):
            ev.append(f'<span class="v12-rank-rev v12-rank-ev is-rev">리뷰 {rev:,}개</span>')
        if has_toss:
            ev.append('<span class="v12-rank-rev v12-rank-ev is-toss">쿠팡+토스</span>')
        if md:
            ev.append(f'<span class="v12-rank-date">가격·리뷰 {md} 기준</span>')
        code_badge = (f'<span class="v12-rank-code" aria-label="상품번호 {esc_attr(code)}">#{esc_text(code)}</span>'
                      if code else "")
        aria = f"오늘의 추천 {i + 1}위 {p['name']} · {p.get('priceText') or ''}" + (f" · 상품번호 {code}" if code else "")
        # v26.2.1: 장점 1줄 먼저 → 아쉬운 점 1줄 (카드와 같은 균형 · 실데이터 fit/con 만 사용)
        pc_html = ""
        fit_txt, weak_txt = (p.get("fit") or "").strip(), card_con_weak(p)
        if fit_txt or weak_txt:
            pc_html = ('<span class="v12-rank-pc">'
                       + (f'<span class="v12-rank-pro"><b>장점</b> {esc_text(fit_txt)}</span>' if fit_txt else '')
                       + (f'<span class="v12-rank-con"><b>아쉬운 점</b> {esc_text(weak_txt)}</span>' if weak_txt else '')
                       + '</span>')
        out.append(
            f'<a class="v12-rank{" is-top" if i < 3 else ""}" data-rank="{i + 1}" data-top-id="{esc_attr(pid)}" data-code="{esc_attr(code)}" '
            f'href="{href}"{open_attr} aria-label="{esc_attr(aria)}">'
            f'<span class="v12-rank-no">{i + 1}</span>'
            f'<span class="v12-rank-thumb"><img src="{esc_attr(p["img"])}" alt="{title}" width="720" height="450" loading="lazy">{code_badge}</span>'
            f'<span class="v12-rank-body"><span class="v12-rank-top"><span class="v12-rank-name">{title}</span></span>'
            f'<span class="v12-rank-meta"><strong class="v12-rank-price">{price}</strong> {"".join(ev)}</span>'
            f'{pc_html}</span></a>'
        )
    return "\n".join(out)


def render_cat_grid(data: dict) -> str:
    """v26.5 홈 ⑤ 카테고리별 쇼핑 — 새 13개 쇼핑 카테고리 카드 그리드(정적, 클릭 시 data-goto-cat 으로 선반/필터로 바로 이동).

    · info 4편(절약·경제 정보)은 쇼핑 카테고리 칩에서 제외하고 꿀팁 노트(/guide/) 링크 칩으로 연결한다.
    """
    counts = category_counts(data)
    out = []
    for c in data["categories"]:
        cid = c["id"]
        if cid == "info":
            continue
        n = counts.get(cid, 0)
        num = c.get("num") or ""
        out.append(
            f'<button class="hp26-cat" type="button" data-goto-cat="{esc_attr(cid)}" aria-label="{esc_attr(c["label"])} {n}종 모아보기">'
            f'<span class="hp26-cat-num">{esc_text(num)}</span>'
            f'<span class="hp26-cat-name">{esc_text(c.get("short") or c["label"])}</span>'
            f'<span class="hp26-cat-count">{n}종</span></button>'
        )
    # v26.5: info 4편은 쇼핑 카테고리 칩에서 빠지고 꿀팁 노트(/guide/) 링크로 이어진다
    out.append(
        f'<a class="hp26-cat hp26-cat-guide" href="/guide/" aria-label="꿀팁 노트 · 절약경제 정보 보기">'
        f'<span class="hp26-cat-name">꿀팁 노트</span>'
        f'<span class="hp26-cat-count">가이드·절약 정보</span><span class="hp26-cat-go" aria-hidden="true">→</span></a>'
    )
    return "\n".join(out)


def render_pc_history(root: Path) -> str:
    """v26 정직한 가격 기록 기간 — price-history.json 실제 스냅샷 날짜 수를 세어 7일/30일 버튼을 실제 기간과 일치시킨다.

    · 실제 기록 < 7일: 7일·30일 버튼은 비활성(데이터 수집 중) · '기록 전체 (현재 N일)' 버튼을 기본 선택
    · 7일 이상: 7일 열림 · 30일 이상: 30일 열림(기본 값)
    """
    hist = load_price_history(root)
    dates = sorted(hist.get("dates") or [])
    n = len(dates)
    days = n
    if n >= 2:
        import datetime
        try:
            d0 = datetime.date.fromisoformat(dates[0])
            d1 = datetime.date.fromisoformat(dates[-1])
            days = max(n, (d1 - d0).days + 1)
        except ValueError:
            days = n
    if days >= 30:
        default = "30"
    elif days >= 7:
        default = "7"
    else:
        default = "0"
    out = []
    for req, label in ((7, "최근 7일"), (30, "최근 30일")):
        if days >= req:
            on = (default == str(req))
            out.append(
                f'        <button class="f-opt{" active" if on else ""}" type="button" data-pc-range="{req}" '
                f'aria-pressed="{"true" if on else "false"}">{label}</button>'
            )
        else:
            out.append(
                f'        <button class="f-opt" type="button" data-pc-range="{req}" aria-pressed="false" disabled '
                f'aria-disabled="true" title="데이터 수집 중 (현재 {days}일 기록)">{label}</button>'
            )
    if default == "0":
        out.append(f'        <button class="f-opt active" type="button" data-pc-range="0" aria-pressed="true">기록 전체 (현재 {days}일)</button>')
    if days < 7:
        note = f"데이터 수집 중 (현재 {days}일 기록) · 매일 자동으로 쌓여 7일·30일 흐름이 차례로 열려요."
    elif days < 30:
        note = f"데이터 수집 중 (현재 {days}일 기록) · 30일 흐름은 기록이 30일 쌓이면 열려요."
    else:
        note = f"기록 {days}일 · 최근 7일·30일 가격 흐름을 볼 수 있어요."
    btn_html = "\n".join(out)
    return ('      <div class="pc-range" id="pcRange" role="group" aria-label="기간 선택">\n'
            + btn_html + "\n      </div>\n"
            + f'      <p class="pc-collect" id="pcCollectNote">{esc_text(note)}</p>')


def render_hero_blocks(html: str, data: dict) -> str:
    pool = hero_pool(data)
    info = kst_today()
    n = len(pool)
    # v26: 히어로 데이터 경량화 — 화면·검증에서 쓰지 않는 'lead' 필드는 payload 에서 뺀다
    # v26.7: 런타임 미사용 'key'(70쌍 ≈5.4KB) 제거 + 퀴즈 정답 배열 'quiz'(≈2KB) 추가 → index.html 250KB 예산 유지
    pairs_out = [{k: v for k, v in pr.items() if k not in ("lead", "kind", "key")} for pr in pool]
    payload = {"date": info["iso"], "dayNum": info["dayNum"], "count": n, "pairs": pairs_out}
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    if "<!-- BUILD:HERO_DATA_START -->" in html:
        html = replace_block(html, "HERO_DATA", f'  <script type="application/json" id="heroPairsData">{blob}</script>')
    if n:
        today_idx = info["dayNum"] % n
        today_pair = pool[today_idx]
        if "<!-- BUILD:HERO_SLIDE_START -->" in html:
            html = replace_block(html, "HERO_SLIDE", hero_static_slide(today_pair, data, info["iso"]))
        if "<!-- BUILD:HERO_DOTS_START -->" in html:
            html = replace_block(html, "HERO_DOTS", hero_static_dots(n))
        if "<!-- BUILD:HERO_HINT_START -->" in html:
            html = replace_block(html, "HERO_HINT", f'{n}쌍 순환')
    return html


# ---------------------------------------------------------------------------
# v25.5: GA4(gtag.js) — 알뜰마켓 웹 스트림(G-Y08EGM8ENF) 공통 태그
#   · async 로드라 렌더 차단 0 · DOM 추가 0(CLS 영향 0) · 개인식별정보(PII) 파라미터 없음
#   · 공개 HTML(index · all · p/* · guide/*)의 </head> 직전에 1회만 삽입(멱등)
# ---------------------------------------------------------------------------
GA4_MEASUREMENT_ID = "G-Y08EGM8ENF"
GA4_SNIPPET = (
    "<!-- BUILD:GA4_START · v25.5 GA4(gtag.js) 알뜰마켓 웹 스트림 · 비동기 로드(CLS 영향 0) -->\n"
    '<script async src="https://www.googletagmanager.com/gtag/js?id=G-Y08EGM8ENF"></script>\n'
    "<script>\n"
    "window.dataLayer = window.dataLayer || [];\n"
    "function gtag(){dataLayer.push(arguments);}\n"
    'gtag("js", new Date());\n'
    'gtag("config", "G-Y08EGM8ENF");\n'
    'window.hpTrack = window.hpTrack || function(name, params){ try { if(typeof gtag === "function") gtag("event", name, params || {}); } catch(e){} };\n'
    "</script>\n"
    "<!-- BUILD:GA4_END -->"
)
GA4_BLOCK_RE = re.compile(r"<!-- BUILD:GA4_START.*?<!-- BUILD:GA4_END -->", re.S)
EXTRA_STATIC_PAGES = ("all/index.html", "guide/index.html", "p/index.html")


def inject_ga4(html: str) -> str:
    """모든 공개 HTML 에 GA4 공통 태그를 1회만 보장(멱등)."""
    if GA4_BLOCK_RE.search(html):
        return GA4_BLOCK_RE.sub(lambda m: GA4_SNIPPET, html, count=1)
    if "</head>" in html:
        return html.replace("</head>", GA4_SNIPPET + "\n</head>", 1)
    return html


def inject_p_page_view(html: str, pid: str) -> str:
    """p/{id}.html: GA4 view_item 1회(상품 상세 페이지 조회 · PII 없음)."""
    if "<!-- BUILD:VIEW_ITEM -->" in html:
        return html
    safe = esc_attr(pid)
    tag = ('<!-- BUILD:VIEW_ITEM --><script>try{window.hpTrack&&hpTrack("view_item",'
           '{product_id:"' + safe + '",location:"p_page"});}catch(e){}</script>')
    return html.replace("<!-- BUILD:GA4_END -->", "<!-- BUILD:GA4_END -->\n" + tag, 1)


# ---------------------------------------------------------------------------
# v26.13: GA4 affiliate_click 위임 추적 — /p/·/vs/·/guide/·en·zh 138장 공통
#   기존엔 홈(app.js)·/all/·/drops/ 만 제휴 클릭을 보냈고 /p/ 60 · /vs/ 65 · /guide/ 11 ·
#   en · zh 에서는 쿠팡·토스를 눌러도 affiliate_click 이 0건이었다. 페이지 끝 </body> 직전에
#   작은 위임 리스너 1개를 BUILD:AFF_TRACK 블록으로 주입/갱신(멱등).
#   파라미터: { store: "coupang"|"toss", product_id, page_location: pathname, placement }
#   placement: p_page | vs_page | guide_page | en_page | zh_page · PII 없음
#   · gtag/hpTrack 이 없거나 차단돼도 조용히 무시 · 상품 id 는 이 페이지의 제휴 링크 URL→상품 id
#     매핑(LINKS) → [data-id] 순으로 찾고, /p/ 는 페이지 상품 id(PID)로 확정한다.
# ---------------------------------------------------------------------------
AFF_TRACK_START = "<!-- BUILD:AFF_TRACK_START · v26.13 GA4 affiliate_click (p·vs·guide·en·zh 공통) · PII 없음 -->"
AFF_TRACK_END = "<!-- BUILD:AFF_TRACK_END -->"
AFF_TRACK_RE = re.compile(re.escape(AFF_TRACK_START) + r".*?" + re.escape(AFF_TRACK_END), re.S)


def render_aff_track(placement: str, pid: str = "", linkmap: dict | None = None) -> str:
    """제휴 링크 클릭 위임 리스너(작게). 링크가 없는 페이지에서도 무시되도록 가볍게 둔다."""
    lm = json.dumps(linkmap or {}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    js = (
        "(function(){try{\n"
        "  var PLACEMENT=" + json.dumps(placement) + ",PID=" + json.dumps(pid) + ",LINKS=" + lm + ";\n"
        "  document.addEventListener(\"click\",function(e){\n"
        "    var t=e.target;if(!t||!t.closest)return;\n"
        "    var a=t.closest(\"a[href]\");if(!a)return;\n"
        "    var href=a.getAttribute(\"href\")||\"\";\n"
        "    var ds=a.getAttribute(\"data-store\")||\"\";\n"
        "    var store=\"\";\n"
        "    if(ds===\"coupang\"||href.indexOf(\"link.coupang.com\")>=0)store=\"coupang\";\n"
        "    else if(ds===\"toss\"||href.indexOf(\"toss.shopping\")>=0)store=\"toss\";\n"
        "    if(!store)return;\n"
        "    var pid=LINKS[href]||LINKS[a.href]||a.getAttribute(\"data-id\")||\"\";\n"
        "    if(!pid){var box=a.closest(\"[data-id]\");if(box)pid=box.getAttribute(\"data-id\")||\"\";}\n"
        "    if(!pid)pid=PID;\n"
        "    if(typeof window.hpTrack===\"function\")window.hpTrack(\"affiliate_click\","
        "{store:store,product_id:pid||\"\",page_location:(location&&location.pathname)||\"\",placement:PLACEMENT});\n"
        "  },true);\n"
        "}catch(err){}})();"
    )
    return AFF_TRACK_START + "\n<script>\n" + js + "\n</script>\n" + AFF_TRACK_END


def apply_aff_track(html: str, placement: str, pid: str = "", linkmap: dict | None = None) -> str:
    block = render_aff_track(placement, pid=pid, linkmap=linkmap)
    if AFF_TRACK_RE.search(html):
        return AFF_TRACK_RE.sub(lambda m: block, html, count=1)
    if "</body>" in html:
        return html.replace("</body>", block + "\n</body>", 1)
    return html


# ---------------------------------------------------------------------------
# v26.15: /drops/ '오늘 내린 상품' 페이지 자동 동기화 (BUILD:DROPS_* 블록)
#   · 홈 배너·시트(drop_movers)와 같은 비교 쌍(직전 관측일 → 비교 관측일)과
#     같은 기준(인하율 DROP_MIN_PCT% 이상)을 표·숫자·제목·JSON-LD·FAQ에 그대로 반영한다.
#   · 인하율 기준미만으로 items 가 0건이면 페이지를 건드리지 않는다(홈 배너·시트는 자동 숨김).
# ---------------------------------------------------------------------------
def _pct1(x: float) -> str:
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def _drops_stats(data: dict, hist: dict) -> dict | None:
    pair = drop_compare_pair(hist)
    if not pair:
        return None
    prev_date, cur_date = pair
    history = hist.get("history") or {}
    prev = history.get(prev_date) or {}
    cur = history.get(cur_date) or {}
    prev_ids, cur_ids = set(prev.keys()), set(cur.keys())
    both = prev_ids & cur_ids
    down_all = same = up = 0
    for pid in both:
        rc, rp = cur.get(pid) or {}, prev.get(pid) or {}
        now_raw, was_raw = rc.get("price") if isinstance(rc, dict) else None, rp.get("price") if isinstance(rp, dict) else None
        if isinstance(now_raw, bool) or isinstance(was_raw, bool):
            continue
        if not isinstance(now_raw, (int, float)) or not isinstance(was_raw, (int, float)):
            continue
        now, was = int(round(now_raw)), int(round(was_raw))
        if now < was:
            down_all += 1
        elif now == was:
            same += 1
        else:
            up += 1
    dates = sorted(d for d in (hist.get("dates") or []) if isinstance(d, str))
    total_products = len(data.get("products") or [])
    union = prev_ids | cur_ids
    return {
        "prevDate": prev_date, "curDate": cur_date,
        "prevCount": len(prev_ids), "curCount": len(cur_ids),
        "compared": len(both), "downAll": down_all, "same": same, "up": up,
        "prevOnly": len(prev_ids - both), "curOnly": len(cur_ids - both),
        "neither": max(0, total_products - len(union)),
        "excludedTotal": max(0, total_products - len(both)),
        "totalProducts": total_products,
        "firstDate": dates[0] if dates else prev_date, "lastDate": dates[-1] if dates else cur_date,
        "days": len(dates),
    }


def _drops_row_html(it: dict, p: dict, rank: int, prev_md: str, cur_md: str) -> str:
    pid = it["id"]
    has_p = bool(it.get("detail"))
    href = it["detail"] or f"/#{pid}"
    ghost = "상세 비교 →" if has_p else "홈에서 보기 →"
    fit = (p.get("fit") or "").strip()
    con_raw = (p.get("con") or "").strip()
    con = re.sub(r"^단점:\s*", "", con_raw)
    weak, pas = (con.split(" · 패스:", 1) + [""])[:2] if " · 패스:" in con else (con, "")
    weak, pas = weak.strip(), pas.strip()
    rev = p.get("reviews")
    rev_txt = f" · 리뷰 {rev:,}" if isinstance(rev, int) else ""
    cat = p.get("catLabel") or ""
    code = it.get("code") or ""
    link = p.get("link") or ""
    img = "../" + (p.get("img") or "").lstrip("./")
    return (
        f'          <tr id="d-{esc_attr(pid)}">\n'
        f'            <td class="c-rank num"><span class="rank{" is-top" if rank <= 3 else ""}">{rank}</span></td>\n'
        f'            <td class="c-prod"><a class="prod" href="{esc_attr(href)}"><img src="{esc_attr(img)}" alt="" width="56" height="56" loading="lazy" decoding="async"><span class="prod-t"><span class="prod-code">#{esc_text(code)}</span><strong class="prod-name">{esc_text(p.get("name") or it.get("name") or "")}</strong><span class="prod-cat">{esc_text(cat)}{rev_txt}</span></span></a></td>\n'
        f'            <td class="c-was num" data-label="이전가 ({prev_md})"><s>{it["was"]:,}원</s></td>\n'
        f'            <td class="c-now num" data-label="현재가 ({cur_md})"><b>{it["now"]:,}원</b></td>\n'
        f'            <td class="c-drop num" data-label="인하"><span class="badge">-{esc_text(it["pctText"])}%</span><span class="diff">-{it["diff"]:,}원</span></td>\n'
        f'            <td class="c-note" data-label="장점 · 아쉬운 점"><p class="fit"><span class="lbl">장점</span>{esc_text(fit)}</p><p class="con"><span class="lbl">아쉬움</span>{esc_text(weak)}</p><p class="pass"><span class="lbl">패스</span>{esc_text(pas)}</p></td>\n'
        f'            <td class="c-go"><a class="btn-ghost" href="{esc_attr(href)}" data-detail="{esc_attr(pid)}">{ghost}</a><a class="btn-buy" href="{esc_attr(link)}" target="_blank" rel="sponsored noopener noreferrer" data-store="coupang" data-id="{esc_attr(pid)}">쿠팡에서 현재가 확인 →</a></td>\n'
        f'          </tr>'
    )


def render_drops_page(src: str, data: dict, root: Path, hist: dict) -> str:
    """drops/index.html — BUILD:DROPS_* 블록을 price-history·products.json 으로 다시 그린다(멱등)."""
    mv = drop_movers(data, root, hist)
    st = _drops_stats(data, hist)
    if st is None or not mv.get("items"):
        return src
    items = mv["items"]
    n = len(items)
    by_id = {p["id"]: p for p in data.get("products") or []}
    prev_date, cur_date = st["prevDate"], st["curDate"]
    prev_md, cur_md = md_of(prev_date), md_of(cur_date)
    pmin = f"{DROP_MIN_PCT:g}"
    compared, down_all, same, up = st["compared"], st["downAll"], st["same"], st["up"]
    excluded = max(0, down_all - n)
    total = st["totalProducts"]
    site_date = data.get("updatedAt") or cur_date
    top_pct = items[0]
    top_diff = max(items, key=lambda x: (x["diff"], x["pct"]))
    maxpct, maxdiff = top_pct["pctText"], top_diff["diff"]
    SITE = "https://harupick.github.io"
    og_img = f"{SITE}/{top_pct['img'].lstrip('./')}"

    title = f"오늘 내린 상품 — {prev_md}→{cur_md} 가격 인하 {n}종 (관측 {compared}종 중) | 알뜰마켓"
    if top_diff["id"] == top_pct["id"]:
        desc = (f"{prev_md}·{cur_md} 양일 모두 가격이 기록된 {compared}종 중 {down_all}종이 내렸고, "
                f"인하율 {pmin}% 미만 {excluded}종을 빼고 {n}종을 실었어요. "
                f"최대 인하율·인하액 {maxpct}%·{maxdiff:,}원 {top_pct['short']}({top_pct['was']:,}→{top_pct['now']:,}원). 이전가·현재가·장점·아쉬운 점 비교표.")
    else:
        desc = (f"{prev_md}·{cur_md} 양일 모두 가격이 기록된 {compared}종 중 {down_all}종이 내렸고, "
                f"인하율 {pmin}% 미만 {excluded}종을 빼고 {n}종을 실었어요. "
                f"최대 인하율 {maxpct}% {top_pct['short']}({top_pct['was']:,}→{top_pct['now']:,}원), 최대 인하액 {maxdiff:,}원 {top_diff['short']}. 이전가·현재가·장점·아쉬운 점 비교표.")
    og_desc = f"{prev_md}·{cur_md} 양일 관측 {compared}종 중 {n}종 인하(인하율 {pmin}% 이상). 최대 {maxpct}% · {maxdiff:,}원."
    itemlist = []
    for i, it in enumerate(items):
        p = by_id.get(it["id"]) or {}
        url = f"{SITE}/p/{it['id']}.html" if it.get("detail") else f"{SITE}/#{it['id']}"
        itemlist.append({
            "@type": "ListItem", "position": i + 1, "url": url,
            "item": {
                "@type": "Product", "name": p.get("name") or it["name"],
                "image": f"{SITE}/{(p.get('img') or it['img']).lstrip('./')}",
                "sku": str(it.get("code") or ""), "category": p.get("catLabel") or "",
                "offers": {"@type": "Offer", "price": str(it["now"]), "priceCurrency": "KRW", "url": p.get("link") or ""},
                "brand": {"@type": "Brand", "name": p.get("brand") or ""},
            },
        })
    q1 = "‘오늘 내린 상품’은 어떤 기준인가요?"
    a1 = (f"알뜰마켓이 기록한 가격 기록(price-history.json)에서 직전 관측일({prev_md})과 비교 관측일({cur_md})의 가격을 비교해, "
          f"가격이 내려간 광고 상품만 모은 목록이에요. 인하율이 큰 순서이고, 인하율 {pmin}% 미만 소액 변동은 목록에서 뺐어요. "
          f"관측하지 않은 가격은 추정해서 넣지 않아요.")
    q2 = f"{n}종이 알뜰마켓 전체 {total:,}종 중 내린 상품 전부인가요?"
    a2_html = (f"아니에요. 두 날 모두 가격이 기록된 {compared}종만 비교할 수 있었고, 그중 {down_all}종이 내렸어요. "
               f"이 중 인하율 {pmin}% 미만 {excluded}종을 빼고 {n}종만 실었어요. "
               f"나머지는 하루만 기록됐거나 두 날 모두 기록이 없어 비교에서 빠졌어요. 기록이 쌓이면 비교 범위는 넓어집니다.")
    a2_ld = (f"아니에요. 두 날 모두 가격이 기록된 {compared}종만 비교할 수 있었고, 그중 {down_all}종이 내렸어요. "
             f"이 중 인하율 {pmin}% 미만 {excluded}종을 빼고 {n}종만 실었어요. "
             f"나머지 {st['excludedTotal']}종은 하루만 기록됐거나 두 날 모두 기록이 없어 비교에서 빠졌어요.")
    q3 = "가격은 언제 갱신되나요?"
    a3 = (f"새 가격 관측이 price-history.json에 기록되고 사이트가 다시 빌드될 때 이 페이지와 홈의 가격 인하 배너·목록이 함께 갱신돼요. "
          f"지금은 {cur_date} 관측값 기준이에요.")

    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "@id": f"{SITE}/drops/#webpage", "url": f"{SITE}/drops/", "name": title,
             "description": desc, "inLanguage": "ko-KR", "dateModified": site_date,
             "isPartOf": {"@type": "WebSite", "name": "알뜰마켓", "url": f"{SITE}/"},
             "breadcrumb": {"@id": f"{SITE}/drops/#breadcrumb"}, "mainEntity": {"@id": f"{SITE}/drops/#itemlist"}},
            {"@type": "BreadcrumbList", "@id": f"{SITE}/drops/#breadcrumb", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "알뜰마켓", "item": f"{SITE}/"},
                {"@type": "ListItem", "position": 2, "name": "오늘 내린 상품", "item": f"{SITE}/drops/"},
            ]},
            {"@type": "ItemList", "@id": f"{SITE}/drops/#itemlist",
             "name": f"{prev_md} → {cur_md} 가격이 내린 상품 {n}종 (양일 관측 {compared}종 중)",
             "numberOfItems": n, "itemListOrder": "https://schema.org/ItemListOrderDescending",
             "itemListElement": itemlist},
            {"@type": "FAQPage", "@id": f"{SITE}/drops/#faq", "mainEntity": [
                {"@type": "Question", "name": q1, "acceptedAnswer": {"@type": "Answer", "text": a1}},
                {"@type": "Question", "name": q2, "acceptedAnswer": {"@type": "Answer", "text": a2_ld}},
                {"@type": "Question", "name": q3, "acceptedAnswer": {"@type": "Answer", "text": a3}},
            ]},
        ],
    }
    ld_txt = json.dumps(ld, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    meta_block = "\n".join([
        f"<title>{esc_text(title)}</title>",
        f'<meta name="description" content="{esc_attr(desc)}">',
        f'<link rel="canonical" href="{SITE}/drops/">',
        '<link rel="icon" type="image/png" href="/img/logo.png">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="알뜰마켓">',
        f'<meta property="og:title" content="{esc_attr(title[:-len(" | 알뜰마켓")])}">',
        f'<meta property="og:description" content="{esc_attr(og_desc)}">',
        f'<meta property="og:url" content="{SITE}/drops/">',
        f'<meta property="og:image" content="{esc_attr(og_img)}">',
        '<meta property="og:locale" content="ko_KR">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc_attr(title[:-len(" | 알뜰마켓")])}">',
        f'<meta name="twitter:description" content="{esc_attr(og_desc)}">',
        f'<meta name="twitter:image" content="{esc_attr(og_img)}">',
        '<script type="application/ld+json">',
        ld_txt,
        '</script>',
    ])

    crumb_block = "\n".join([
        '<nav class="crumb" aria-label="위치">',
        f'    <a href="/">알뜰마켓</a> <span class="sep" aria-hidden="true">/</span>',
        f'    <a href="/drops/">오늘 내린 상품</a> <span class="sep" aria-hidden="true">/</span>',
        f'    <span class="cur" aria-current="page">{prev_md} → {cur_md} 비교 {n}종</span>',
        '  </nav>',
    ])

    cov_pct = _pct1(compared / max(total, 1) * 100)
    down_pct = _pct1(down_all / max(compared, 1) * 100)
    hero_block = "\n".join([
        f'    <span class="kicker">알뜰마켓 가격 트래커 · {cur_date} 관측</span>',
        '    <h1 id="dropsTitle">오늘 내린 상품</h1>',
        f'    <p class="lead">알뜰마켓 가격 기록(data/price-history.json)에서 직전 관측일({prev_md})과 비교 관측일({cur_md})의 가격을 비교해, 실제로 내려간 상품 중 인하율 {pmin}% 이상만 모았어요. 인하율이 큰 순서입니다.</p>',
        f'    <p class="stamp">‘오늘’은 알뜰마켓 비교 관측일 {cur_date}을 뜻해요 · 직전 관측일 {prev_date}와 비교 · 인하율 {pmin}% 이상만 · 가격 기록 {st["days"]}일({md_of(st["firstDate"])}~{md_of(st["lastDate"])})</p>',
        '    <ul class="kpis" aria-label="가격 인하 요약">',
        f'      <li class="kpi"><span class="kpi-k">인하 상품</span><b class="kpi-v">{n}종</b></li>',
        f'      <li class="kpi"><span class="kpi-k">최대 인하율</span><b class="kpi-v is-accent">-{maxpct}%</b></li>',
        f'      <li class="kpi"><span class="kpi-k">최대 인하액</span><b class="kpi-v is-accent">-{maxdiff:,}원</b></li>',
        '    </ul>',
        '    <aside class="coverage" id="coverage" aria-labelledby="covTitle">',
        '      <p class="cov-title" id="covTitle">이 숫자가 어디까지인지 먼저 알려드려요</p>',
        '      <ul>',
        f'        <li><b>비교한 상품은 {compared}종</b> — 알뜰마켓 전체 {total:,}종 가운데 {prev_md}·{cur_md} 두 날 모두 가격이 기록된 상품만 비교할 수 있어요. 전체의 {cov_pct}%예요.</li>',
        f'        <li><b>그 {compared}종 중 {down_all}종({down_pct}%)이 내렸어요</b> — 이 중 인하율 {pmin}% 미만 소액 변동 {excluded}종을 빼고 {n}종만 실었어요. {same}종은 그대로, {up}종은 올랐어요. 오른 상품은 이 표에 넣지 않았어요.</li>',
        f'        <li><span class="warn">나머지 {st["excludedTotal"]}종은 비교에서 빠졌어요</span> — {prev_md}만 기록 {st["prevOnly"]}종, {cur_md}만 기록 {st["curOnly"]}종, 두 날 모두 기록 없음 {st["neither"]}종이에요. 하루만 관측된 상품은 올랐는지 내렸는지 말할 수 없어서 ‘{n}종’은 {total:,}종 전체에서 내린 상품 수가 아닙니다.</li>',
        '      </ul>',
        '    </aside>',
    ])

    listhead_block = "\n".join([
        f'    <h2 id="listTitle">{prev_md} → {cur_md} 내려간 상품 <span class="cnt">{n}종</span></h2>',
        f'    <p class="sec-note">인하율이 큰 순서(같으면 리뷰가 많은 순)예요. 인하율 {pmin}% 이상 상품만 실었어요. 가격은 각 날짜의 관측가이며 지금 판매가와 다를 수 있어요.</p>',
    ])

    caption_block = (f'        <caption class="sr-only">{prev_date} 이전가와 {cur_date} 현재가, 인하율, 장점·아쉬운 점을 정리한 표. '
                     f'두 날 모두 가격이 기록된 {compared}종 중 인하율 {pmin}% 이상 내려간 {n}종.</caption>')

    rows_block = "\n".join(
        _drops_row_html(it, by_id.get(it["id"]) or {}, i + 1, prev_md, cur_md) for i, it in enumerate(items)
    )

    notes_block = "\n".join([
        '  <section class="block notes" aria-labelledby="notesTitle">',
        '    <h2 id="notesTitle">표를 읽는 법 · 계산 기준</h2>',
        '    <ul>',
        '      <li>인하율 = (이전가 − 현재가) ÷ 이전가 × 100을 소수 첫째 자리로 반올림했어요. 인하액 = 이전가 − 현재가(원 단위)예요.</li>',
        f'      <li>이전가는 직전 관측일({prev_date}), 현재가는 비교 관측일({cur_date})에 알뜰마켓이 기록한 가격이에요. 기록한 적 없는 가격은 추정해서 채우지 않았어요.</li>',
        '      <li>관측 시점·옵션·쿠폰에 따라 실제 판매가는 다를 수 있어요. 구매 전 링크에서 오늘 가격을 확인하세요.</li>',
        f'      <li>인하율 {pmin}% 이상인 상품만 표에 실어요 — {pmin}% 미만의 소액 변동은 체감하기 어려워 목록에서 뺐어요.</li>',
        f'      <li>비교 범위: {prev_md} 기록 {st["prevCount"]}종 · {cur_md} 기록 {st["curCount"]}종 → 두 날 모두 기록된 {compared}종 중 {down_all}종이 내렸어요({same}종 그대로 · {up}종 올라감). 이 중 인하율 {pmin}% 미만 {excluded}종을 빼고 {n}종을 실었어요. 나머지 {st["excludedTotal"]}종은 관측이 겹치지 않아 비교에서 빠졌어요.</li>',
        f'      <li>알뜰마켓 가격 기록은 현재 {st["days"]}일({st["firstDate"]}~{st["lastDate"]})치예요. 기록이 쌓일수록 비교 범위가 넓어져요.</li>',
        '    </ul>',
        '  </section>',
    ])

    archive_block = "\n".join([
        '  <section class="block archive" aria-labelledby="archTitle">',
        '    <h2 id="archTitle">지난 관측 비교</h2>',
        '    <ul class="arch-list">',
        '      <li></li>',
        '    </ul>',
        '    <p class="sec-note">날짜별 비교는 기록이 쌓일수록 여기에 남아요.</p>',
        '  </section>',
    ])

    faq_block = "\n".join([
        '  <section class="block faq" aria-labelledby="faqTitle">',
        '    <h2 id="faqTitle">자주 묻는 질문</h2>',
        '    <details class="faq-item" open>',
        f'      <summary>{q1}</summary>',
        f'      <p>{esc_text(a1)}</p>',
        '    </details>',
        '    <details class="faq-item" open>',
        f'      <summary>{q2}</summary>',
        f'      <p>{esc_text(a2_html)}</p>',
        '    </details>',
        '    <details class="faq-item" open>',
        f'      <summary>{q3}</summary>',
        f'      <p>{esc_text(a3)}</p>',
        '    </details>',
        '  </section>',
    ])

    footerdisc_block = "\n".join([
        '    <div id="disclosure" class="disclosure">',
        '      <span class="disclosure-title">광고·제휴 안내</span>',
        '      <p>이 페이지의 상품 링크는 <strong>쿠팡 파트너스·토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</strong> ‘순수 정보’ 표시 글에는 제휴 링크가 없으며, ‘광고’ 표시 상품만 제휴 링크가 포함됩니다. 특정 브랜드 협찬·광고비 없이 실제 데이터와 단점 기준으로 정리합니다. 가격·재고·배송 조건은 변동될 수 있으니 링크에서 최종 확인해 주세요. '
        f'(최근 업데이트: {site_date})</p>',
        '    </div>',
    ])

    out = src
    out = replace_block(out, "DROPS_META", meta_block)
    out = replace_block(out, "DROPS_CRUMB", crumb_block)
    out = replace_block(out, "DROPS_HERO", hero_block)
    out = replace_block(out, "DROPS_LISTHEAD", listhead_block)
    out = replace_block(out, "DROPS_CAPTION", caption_block)
    out = replace_block(out, "DROPS_ROWS", rows_block)
    out = replace_block(out, "DROPS_NOTES", notes_block)
    out = replace_block(out, "DROPS_ARCHIVE", archive_block)
    out = replace_block(out, "DROPS_FAQ", faq_block)
    out = replace_block(out, "DROPS_FOOTERDISC", footerdisc_block)
    out = re.sub(r'<span id="lastUpdated">\d{4}-\d{2}-\d{2}</span>',
                 lambda m: f'<span id="lastUpdated">{site_date}</span>', out, count=1)
    return out


def compute_drops_page_updates(data: dict, root: Path) -> dict[Path, str]:
    f = root / "drops" / "index.html"
    if not f.is_file():
        return {}
    hist = load_price_history(root)
    src = f.read_text(encoding="utf-8")
    new = render_drops_page(src, data, root, hist)
    return {f: new} if new != src else {}


# ---------------------------------------------------------------------------
# v26.15: /vs/ '오늘의 맞대결' 오늘 카드 — 홈 히어로와 같은 쌍(hero_pool[dayNum % n])으로 통일
#   · 이전에는 v26.13 정적 생성 시점의 쌍(65쌍 가운데 7번째)이 그대로 남아 홈과 다른 쌍을 '오늘'로 보여 줬다.
# ---------------------------------------------------------------------------
VS_TODAY_RE = re.compile(r'<section id="today" class="card" aria-labelledby="todayTitle">.*?</section>', re.S)


def _vs_pair_verdict(root: Path, pair: dict, fallback: str) -> str:
    f = root / "vs" / f"{pair['a']}--{pair['b']}.html"
    if f.is_file():
        s = f.read_text(encoding="utf-8")
        m = re.search(r'<p class="verdict"><span class="vk">한눈에 결론</span> <strong>(.*?)</strong>', s, re.S)
        if m:
            return m.group(1).strip()
    return fallback


def render_vs_index_today(src: str, data: dict, root: Path) -> str:
    """vs/index.html 의 #today 섹션을 홈 '오늘의 맞대결'과 같은 쌍·같은 날짜로 다시 그린다(멱등)."""
    if not VS_TODAY_RE.search(src):
        return src
    pool = hero_pool(data)
    if not pool:
        return src
    info = kst_today()
    n = len(pool)
    idx = info["dayNum"] % n
    pair = pool[idx]
    prods = {p["id"]: p for p in data.get("products") or []}
    a, b = prods.get(pair["a"]), prods.get(pair["b"])
    if not a or not b:
        return src
    link = f"/vs/{pair['a']}--{pair['b']}.html"
    iso = info["iso"]
    wd = info["label"].split("(")[-1].rstrip(")") if "(" in info["label"] else ""
    kicker = f"오늘의 맞대결 · {iso.replace('-', '.')} ({wd}) · {n}쌍 가운데 {idx + 1}번째"
    verdict = _vs_pair_verdict(root, pair, pair.get("verdict") or "")

    def pane(side: str, p: dict, short: str, brand: str) -> str:
        code = str(p.get("code") or "")
        code_html = (f' <span class="pill code" aria-label="상품번호 {esc_attr(code)}">#{esc_text(code)}</span>'
                     if code else "")
        unit = hero_unit_short(p.get("unitPrice"))
        rev = p.get("reviews")
        meta = (f"리뷰 {rev:,}개" if isinstance(rev, int) else "")
        if unit:
            meta += (" · " if meta else "") + unit
        return (
            f'<a class="today-pane" href="{esc_attr(link)}"><img src="/{esc_attr((p.get("img") or "").lstrip("./"))}" alt="{esc_attr(p.get("imgAlt") or p.get("name") or "")}" width="84" height="84" loading="eager">'
            f'<span class="tp-body"><span class="tp-side">{side} · {esc_text(brand)}{code_html}</span>'
            f'<span class="tp-name">{esc_text(short)}</span><span class="tp-price">{esc_text(p.get("priceText") or "")}</span>'
            f'<span class="tp-meta">{esc_text(meta)}</span></span></a>'
        )

    block = "\n".join([
        '<section id="today" class="card" aria-labelledby="todayTitle">',
        f'<p class="kicker">{esc_text(kicker)}</p>',
        f'<h2 id="todayTitle">{esc_text(pair.get("head") or "")} <span class="hl">{esc_text(pair["shortA"])}</span> <span class="vs">vs</span> <span class="hl">{esc_text(pair["shortB"])}</span></h2>',
        f'<p class="verdict"><span class="vk">한눈에 결론</span> <strong>{verdict}</strong></p>',
        '<div class="today-media">',
        pane("A", a, pair["shortA"], pair.get("brandA") or a.get("brand") or ""),
        '<span class="vs-badge" aria-hidden="true">VS</span>',
        pane("B", b, pair["shortB"], pair.get("brandB") or b.get("brand") or ""),
        '</div>',
        f'<div class="btns"><a class="btn primary" href="{esc_attr(link)}">오늘의 맞대결 자세히 보기 →</a><a class="btn ghost" href="/#heroSection">홈에서 퀴즈로 풀기 →</a></div>',
        '</section>',
    ])
    return VS_TODAY_RE.sub(lambda m: block, src, count=1)


def compute_vs_index_updates(data: dict, root: Path) -> dict[Path, str]:
    f = root / "vs" / "index.html"
    if not f.is_file():
        return {}
    src = f.read_text(encoding="utf-8")
    new = render_vs_index_today(src, data, root)
    return {f: new} if new != src else {}



def compute_aff_track_updates(root: Path) -> dict[Path, str]:
    """v26.13: /p/ 60 · /vs/ 65 · /guide/ 11 · en · zh = 138장에 affiliate_click 위임 스니펫 주입(멱등)."""
    data = load_data(root)
    link_to_id: dict[str, str] = {}
    for p in data["products"]:
        if isinstance(p.get("link"), str) and p["link"]:
            link_to_id[p["link"]] = p["id"]
        toss = p.get("toss")
        if isinstance(toss, dict) and isinstance(toss.get("url"), str) and toss["url"]:
            link_to_id.setdefault(toss["url"], p["id"])
    updates: dict[Path, str] = {}

    def scan_links(text: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for url in re.findall(r'href="(https://(?:link\.coupang\.com|toss\.shopping)/[^"]+)"', text):
            pid_ = link_to_id.get(url)
            if pid_:
                out[url] = pid_
        for m in re.finditer(r"<article\b[^>]*>", text):
            tag = m.group(0)
            idm = re.search(r'data-id="([^"]+)"', tag)
            cm = re.search(r'data-coupang="([^"]+)"', tag)
            if idm and cm:
                out[cm.group(1).replace("&amp;", "&")] = idm.group(1)
        return out

    targets: list[tuple[Path, str, str]] = []
    for f in sorted((root / "p").glob("*.html")):
        if f.name != "index.html":
            targets.append((f, "p_page", f.stem))
    for f in sorted((root / "vs").glob("*.html")):
        if f.name != "index.html":
            targets.append((f, "vs_page", ""))
    for f in sorted((root / "guide").glob("*.html")):
        if f.name != "index.html":
            targets.append((f, "guide_page", ""))
    targets.append((root / "en" / "index.html", "en_page", ""))
    targets.append((root / "zh" / "index.html", "zh_page", ""))
    for f, placement, pid in targets:
        if not f.is_file():
            continue
        src = f.read_text(encoding="utf-8")
        lm = {} if placement == "p_page" else scan_links(src)
        new = apply_aff_track(src, placement, pid=pid, linkmap=lm)
        if new != src:
            updates[f] = new
    return updates


def apply_count_placeholders(html: str, counts: dict) -> str:
    def repl(m):
        key = m.group(1)
        if key not in counts:
            raise BuildError(f"unknown count token: {key}")
        return f"<!--BUILD:COUNT:{key}-->{fmt_count(counts[key])}<!--/BUILD:COUNT:{key}-->"

    return re.sub(r"<!--BUILD:COUNT:([a-z]+)-->.*?<!--/BUILD:COUNT:\1-->", repl, html, flags=re.S)


def compute_extra_page_updates(data: dict, root: Path) -> dict[Path, str]:
    """빌드가 직접 생성하지 않는 정적 HTML(all·guide·p 인덱스) — GA4 태그 주입 + 카운트 토큰 치환."""
    counts = compute_counts(data)
    updates: dict[Path, str] = {}
    for rel in EXTRA_STATIC_PAGES:
        f = root / rel
        if not f.is_file():
            continue
        src = f.read_text(encoding="utf-8")
        new = inject_ga4(apply_count_placeholders(src, counts))
        if new != src:
            updates[f] = new
    return updates


def render_index(html: str, data: dict, root: Path, shelf_cache: dict | None = None, jsonld: str | None = None,
                 bundle: dict | None = None) -> str:
    counts = compute_counts(data)
    dcounts = category_counts(data)
    hist = load_price_history(root)
    trends = price_trends(hist)
    top10_ids = pick_top10(data, trends)

    html = replace_block(html, "JSONLD", render_slim_jsonld(data, top10_ids) if jsonld is None else jsonld)
    html = replace_block(html, "PRODUCTS", render_slim_shelves(data, root, trends, top10_ids))
    # v26.8: 실측 하락 공지배너 + 전체 목록 시트 (price-history.json 실제 관측 하락 · 0건이면 빈 블록)
    if "<!-- BUILD:DROPBAR_START -->" in html:
        html = replace_block(html, "DROPBAR", render_drop_banner(data, root, hist))
    if "<!-- BUILD:DROPSHEET_START -->" in html:
        html = replace_block(html, "DROPSHEET", render_drop_sheet(data, root, hist))
    if "<!-- BUILD:TOP10_START -->" in html:
        html = replace_block(html, "TOP10", render_top10_board(data, top10_ids, trends))
    if "<!-- BUILD:CATGRID_START -->" in html:
        html = replace_block(html, "CATGRID", render_cat_grid(data))
    if "<!-- BUILD:PCHIST_START -->" in html:
        html = replace_block(html, "PCHIST", render_pc_history(root))
    top, footer = render_disclosures(data)
    html = replace_block(html, "TOP_DISCLOSURE", top)
    html = replace_block(html, "FOOTER_DISCLOSURE", footer)
    md, og = render_meta(data)
    html = replace_block(html, "META_DESC", md)
    html = replace_block(html, "OG_DESC", og)

    def count_repl(m):
        key = m.group(1)
        if key not in counts:
            raise BuildError(f"unknown count token: {key}")
        return f"<!--BUILD:COUNT:{key}-->{fmt_count(counts[key])}<!--/BUILD:COUNT:{key}-->"

    html = re.sub(r"<!--BUILD:COUNT:([a-z]+)-->.*?<!--/BUILD:COUNT:\1-->", count_repl, html, flags=re.S)

    def cat_repl(m):
        key = m.group(1)
        if key not in dcounts:
            raise BuildError(f"unknown category token: {key}")
        return f"<!--BUILD:CAT:{key}-->{dcounts[key]}<!--/BUILD:CAT:{key}-->"

    html = re.sub(r"<!--BUILD:CAT:([a-z0-9_-]+)-->.*?<!--/BUILD:CAT:\1-->", cat_repl, html, flags=re.S)

    date = data.get("updatedAt") or ""
    html = re.sub(r"<!--BUILD:DATE-->.*?<!--/BUILD:DATE-->", lambda m: f"<!--BUILD:DATE-->{esc_text(date)}<!--/BUILD:DATE-->", html, flags=re.S)
    html = render_hero_blocks(html, data)
    # v25.3: 날짜 kicker(#v12Today) 도 build 시점 KST 날짜로 갱신(정적 텍스트 stale 방지)
    if "<!-- BUILD:TODAY_START -->" in html:
        html = replace_block(html, "TODAY", f'        <p class="v12-kicker" id="v12Today">{esc_text(kst_today()["label"])} · 알뜰마켓 셀렉션</p>')
    # v24: #hpSlimMeta JSON + 해시 자산 링크
    metas = SLIM_META_RE.findall(html)
    if len(metas) != 1:
        raise BuildError(f"hpSlimMeta block must appear exactly once in index.html (found {len(metas)})")
    m = SLIM_META_RE.search(html)
    meta_json = render_slim_meta(data, root, trends, top10_ids)
    html = html[:m.start()] + m.group(1) + meta_json + m.group(3) + html[m.end():]
    html = apply_asset_links(html, bundle if bundle is not None else compute_asset_bundle())
    html = inject_ga4(html)
    return html


# ---------------------------------------------------------------------------
# sitemap.xml
# ---------------------------------------------------------------------------
def render_sitemap(data: dict, root: Path, p_ids: set[str] | None = None) -> str:
    lastmod = data.get("updatedAt") or ""
    ids = p_ids if p_ids is not None else p_page_ids(root)
    entries: list[tuple[str, str, str, str]] = [
        ("daily", "1.0", f"{SITE}/", ""),
        ("daily", "0.8", f"{SITE}/en/", ""),
        ("daily", "0.8", f"{SITE}/zh/", ""),
        ("daily", "0.8", f"{SITE}/guide/", ""),
        ("daily", "0.8", f"{SITE}/all/", ""),
        ("daily", "0.8", f"{SITE}/drops/", ""),   # v26.13: 가격 인하 전용 페이지
        ("weekly", "0.8", f"{SITE}/vs/", ""),     # v26.13: 오늘의 맞대결 모아보기
    ]
    for f in sorted((root / "guide").glob("*.html")):
        if f.name == "index.html":
            continue
        entries.append(("monthly", "0.7", f"{SITE}/guide/{f.name}", ""))
    # v26.13: 실제 파일이 있는 /vs/<pair>.html 만 (삭제된 쌍은 파일이 없으니 자동 제외 · 404 0)
    for f in sorted((root / "vs").glob("*.html")):
        if f.name == "index.html":
            continue
        entries.append(("weekly", "0.7", f"{SITE}/vs/{f.name}", ""))
    entries.append(("weekly", "0.8", f"{SITE}/p/", ""))

    listed = set()
    for p in data["products"]:
        if p.get("detailPage") and p["id"] in ids:
            entries.append(("monthly", "0.7", f"{SITE}/p/{p['id']}.html", ""))
            listed.add(f"{p['id']}.html")
    for stem in sorted(ids):
        if f"{stem}.html" in listed:
            continue
        # 실제 파일이 있으면(예: detailPage 플래그 누락) sitemap 에는 포함한다. validate 가 매핑 오류를 잡는다.
        entries.append(("monthly", "0.7", f"{SITE}/p/{stem}.html", ""))

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for freq, priority, loc, _ in entries:
        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        lines.append(f"    <lastmod>{lastmod}</lastmod>")
        lines.append(f"    <changefreq>{freq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# guide/*.html detail links pass (idempotent)
# ---------------------------------------------------------------------------
DETAIL_LINK_RE = re.compile(r'\n[ \t]*<a class="btn ghost build-detail" href="/p/[^"]+\.html">상세 비교 →</a>')


def compute_guide_updates(data: dict, root: Path) -> dict[Path, str]:
    detail_map = {
        p["link"]: p["id"]
        for p in data["products"]
        if p.get("kind") == "ad" and p.get("detailPage") and (root / "p" / f"{p['id']}.html").is_file()
    }
    updates: dict[Path, str] = {}
    for f in sorted((root / "guide").glob("*.html")):
        if f.name == "index.html":
            continue
        src = f.read_text(encoding="utf-8")
        cleaned = DETAIL_LINK_RE.sub("", src)
        out = []
        pos = 0
        for m in re.finditer(r'<div class="btns">(.*?)</div>', cleaned, re.S):
            block = m.group(1)
            link_m = re.search(
                r'<a class="btn primary" href="(https://link\.coupang\.com/a/[^"]+)"[^>]*>.*?</a>',
                block,
                re.S,
            )
            if not link_m:
                continue
            pid = detail_map.get(link_m.group(1))
            if not pid:
                continue
            insert_at = link_m.end()
            new_block = (
                block[:insert_at]
                + f'\n        <a class="btn ghost build-detail" href="/p/{pid}.html">상세 비교 →</a>'
                + block[insert_at:]
            )
            out.append(cleaned[pos:m.start(1)])
            out.append(new_block)
            pos = m.end(1)
        out.append(cleaned[pos:])
        new = inject_ga4("".join(out))
        if new != src:
            updates[f] = new
    return updates


# ---------------------------------------------------------------------------
# p/{id}.html detail page pass (idempotent)
#   - 모든 /p/ 상세 페이지 하단: p/index.html 과 동일한 1줄 텔레그램 링크
#   - toss 매칭 상세 페이지: 홈 카드와 동일한 v9 `쿠팡 | 토스 가격 확인` 2버튼(store-row)과
#     `쿠팡 파트너스·토스쇼핑 쉐어링크` 고지 병기
# ---------------------------------------------------------------------------
DETAIL_TG_CSS = (
    ".tg-line{margin:0;font-size:11.5px;font-weight:600;color:var(--sub)}\n"
    ".tg-line a{color:var(--accent-ink);text-decoration:none}\n"
    ".tg-line a:hover{text-decoration:underline}\n"
)
DETAIL_STORE_CSS = (
    ".store-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;width:100%}\n"
    ".cta-row .store-row{flex:1 1 100%}\n"
    ".store-btn{position:relative;display:inline-flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:2px;min-height:46px;padding:6px 10px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--ink);text-decoration:none;line-height:1.25}\n"
    ".store-btn:hover{border-color:var(--ink);background:var(--canvas);color:var(--ink)}\n"
    ".store-name{font-size:10.5px;font-weight:600;color:var(--sub);letter-spacing:.01em}\n"
    ".store-price{font-size:13px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.02em}\n"
    ".store-delivery{font-size:10px;font-weight:500;color:var(--sub)}\n"
    ".store-label{display:inline-block;font-size:9.5px;font-weight:600;line-height:1.2;padding:1px 4px;border:1px solid var(--line);border-radius:3px;background:var(--canvas);color:var(--sub);letter-spacing:.01em}\n"
)
DETAIL_TG_LINE = (
    '  <p class="tg-line"><a href="https://t.me/harupick_deals" target="_blank" '
    'rel="noopener noreferrer">텔레그램 가격 할인 알림 →</a></p>\n'
)
DETAIL_FOOT_HOVER = ".foot-links a:hover{color:var(--ink);text-decoration:underline}\n"
# v26: 상세 페이지 상단 — 고정 상품번호(#042) + 가격·리뷰 M/D 기준 한 줄
DETAIL_CODE_CSS = (
    "/* v26: 상품번호·확인일 한 줄 */\n"
    ".hp-prodline{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0 0 9px;font-size:11.5px;font-weight:600;color:var(--sub);line-height:1.4}\n"
    ".hp-prodline .hp-code{display:inline-flex;align-items:center;height:22px;padding:0 9px;border-radius:999px;background:var(--accent-soft);color:var(--accent-ink);font-size:11.5px;font-weight:800;letter-spacing:.01em;font-variant-numeric:tabular-nums}\n"
)
DETAIL_PRODLINE_RE = re.compile(r'        <p class="hp-prodline">.*?</p>\n', re.S)
DETAIL_CTA_PRIMARY_RE = re.compile(
    r'[ \t]*<a class="btn primary" href="(?P<link>[^"]+)" target="_blank" rel="sponsored noopener noreferrer">쿠팡에서 현재가 확인.*?</a>\n'
)


def detail_store_content(p: dict, indent: str) -> str:
    lines = [ln.strip() for ln in render_store_row(p).splitlines() if ln.strip()]
    return "\n".join(indent + ln for ln in lines)


# ---------------------------------------------------------------------------
# v26.6: /p/ 60종 — 구매 전 체크 3줄(카테고리) + FAQ 3문답 + FAQPage JSON-LD
# ---------------------------------------------------------------------------
DETAIL_V266_CSS = """<style id="hp-v266-css">
.buycheck-list{margin:10px 0 0;padding:0 0 0 20px;display:flex;flex-direction:column;gap:7px}
.buycheck-list li{font-size:13px;line-height:1.62;color:var(--ink-2);word-break:keep-all;overflow-wrap:anywhere}
.buycheck-list li::marker{color:var(--accent);font-weight:800}
.faq-list{margin:10px 0 0;display:flex;flex-direction:column;gap:8px}
.faq-item{border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:0 14px}
.faq-item summary{cursor:pointer;padding:12px 0;font-size:13.5px;font-weight:800;line-height:1.5;color:var(--ink);letter-spacing:-.01em}
.faq-item summary b{color:var(--accent-ink);margin-right:6px}
.faq-item p{margin:0 0 12px;font-size:13px;line-height:1.68;color:var(--ink-2);word-break:keep-all;overflow-wrap:anywhere}
.crumb .sep{color:var(--sub)}
</style>
"""
BUYCHECK_BLOCK_RE = re.compile(r"<!-- v26\.6:BUYCHECK_START -->.*?<!-- v26\.6:BUYCHECK_END -->\n?", re.S)
FAQ_BLOCK_RE = re.compile(r"<!-- v26\.6:FAQ_START -->.*?<!-- v26\.6:FAQ_END -->\n?", re.S)
FAQ_LD_RE = re.compile(r'<script type="application/ld\+json" id="hpFaqLd">.*?</script>\n?', re.S)


def _faq_con_parts(p: dict) -> tuple[str, str]:
    con = (p.get("con") or "").strip()
    m = re.match(r"^단점:\s*(.+?)\s*·\s*패스:\s*(.+)$", con)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return con.replace("단점:", "").strip(), ""


def detail_faq_items(p: dict, checks: list[str]) -> list[tuple[str, str]]:
    """실제 상품 데이터(가격 확인일·단위가격·장점·아쉬운 점·구매 전 체크·제휴 안내) 기반 FAQ 3문답."""
    name = p.get("name") or ""
    code = p.get("code") or ""
    date = p.get("updatedAt") or ""
    md = md_of(date)
    price_txt = (p.get("priceText") or f"{p.get('price', 0):,}원").strip()
    var = price_txt.endswith("~") or p.get("priceClass") == "var"
    rev = p.get("reviews")
    unit = (p.get("unitPrice") or "").strip()
    q1 = f"{name} 가격은 얼마인가요?"
    # v26.15: '43,900원~부터' 중복 제거 — 가격대(~)는 떼고 '부터'만 붙인다
    price_base = price_txt[:-1].strip() if price_txt.endswith("~") else price_txt
    head = f"{name}의 {date} 기준 가격은 {price_base}{'부터' if var else ''}"
    head += (f"이고, 리뷰는 {rev:,}개입니다." if isinstance(rev, int) and rev > 0 else "입니다.")
    a1 = head
    if unit:
        # v26.9: 표 라벨('단위가격·기준:') 그대로 노출 → 문장으로 정리(스펙만 적힌 항목은 '주요 스펙'으로)
        if "당" in unit and "원" in unit:
            a1 += f" 단위가격은 {unit}입니다."
        elif "원" in unit:
            a1 += f" 참고 기준은 {unit}입니다."
        else:
            a1 += f" 주요 스펙은 {unit}입니다."
    # v26.15: FAQ Q1 끝의 가격 변동 면책 문장 제거 — 같은 안내가 cta-note·푸터에 이미 2회 있어 중복(면책은 핵심 2곳만)
    q2 = "어떤 분께 추천하나요?"
    fit = (p.get("fit") or "").strip()
    a2 = (fit + " " if fit else "") + (f"구매 전 체크 — {checks[0]}" if checks else "")
    weak, pas = _faq_con_parts(p)
    q3 = "아쉬운 점과 패스해야 할 경우는?"
    parts = []
    if weak:
        parts.append(f"아쉬운 점 — {weak}.")
    if pas:
        parts.append(f"이럴 땐 패스 — {pas}.")
    if len(checks) > 1:
        parts.append(f"구매 전 체크 — {checks[1]}")
    parts.append("이 페이지의 구매 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.")
    a3 = " ".join(parts)
    return [(q1, a1), (q2, a2), (q3, a3)]


def apply_detail_v266(src: str, p: dict) -> str:
    """v26.6 /p/ 상세: 구매 전 체크 3줄 섹션 + FAQ 3문답 섹션 + FAQPage JSON-LD (멱등)."""
    cid = p.get("cat") or ""
    # v26.9: 상품별 구매 전 체크 3줄 우선 → 없으면 카테고리 공통 체크로 폴백
    checks = load_p_buychecks().get(p.get("id") or "") or load_category_guides().get(cid) or []
    label = p.get("catLabel") or ""
    if '<style id="hp-v266-css">' in src:
        src = re.sub(r'<style id="hp-v266-css">.*?</style>\n?', lambda m: DETAIL_V266_CSS, src, count=1, flags=re.S)
    elif "</head>" in src:
        src = src.replace("</head>", DETAIL_V266_CSS + "</head>", 1)

    # 1) 구매 전 체크 3줄 — 같은 카테고리 비교(#compare) 바로 앞
    if checks:
        b_html = (
            "<!-- v26.6:BUYCHECK_START -->\n"
            '    <section class="sec" id="buyCheck" aria-labelledby="buyCheckTitle">\n'
            '      <p class="sec-kicker">BEFORE YOU BUY</p>\n'
            f'      <h2 id="buyCheckTitle">구매 전 체크 3줄 · {esc_text(label)}</h2>\n'
            '      <p class="lead">이 상품을 사기 전 아래 세 가지를 먼저 확인하면 실패를 줄일 수 있어요.</p>\n'
            '      <ol class="buycheck-list">'
            + "".join(f"<li>{esc_text(c)}</li>" for c in checks[:3])
            + "</ol>\n    </section>\n"
            "<!-- v26.6:BUYCHECK_END -->\n"
        )
        if BUYCHECK_BLOCK_RE.search(src):
            src = BUYCHECK_BLOCK_RE.sub(lambda m: b_html, src, count=1)
        elif '<section class="sec" id="compare"' in src:
            src = src.replace('    <section class="sec" id="compare"', b_html + '\n    <section class="sec" id="compare"', 1)

    # 2) FAQ 3문답 + FAQPage JSON-LD
    items = detail_faq_items(p, checks)
    faq_html = (
        "<!-- v26.6:FAQ_START -->\n"
        '    <section class="sec" id="faq" aria-labelledby="faqTitle">\n'
        '      <p class="sec-kicker">FAQ</p>\n'
        '      <h2 id="faqTitle">자주 묻는 질문 3가지</h2>\n'
        '      <div class="faq-list">\n'
        + "\n".join(
            f'        <details class="faq-item" open><summary><b>Q.</b> {esc_text(q)}</summary><p>{esc_text(a)}</p></details>'
            for q, a in items
        )
        + "\n      </div>\n    </section>\n<!-- v26.6:FAQ_END -->\n"
    )
    if FAQ_BLOCK_RE.search(src):
        src = FAQ_BLOCK_RE.sub(lambda m: faq_html, src, count=1)
    elif '<section class="support" id="support"' in src:
        src = src.replace('  <section class="support" id="support"', faq_html + '\n  <section class="support" id="support"', 1)
    ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in items
        ],
    }
    ld_txt = ('<script type="application/ld+json" id="hpFaqLd">\n'
              + json.dumps(ld, ensure_ascii=False, indent=1).replace("</", "<\\/")
              + "\n</script>\n")
    if FAQ_LD_RE.search(src):
        src = FAQ_LD_RE.sub(lambda m: ld_txt, src, count=1)
    elif "</head>" in src:
        src = src.replace("</head>", ld_txt + "</head>", 1)
    return src


def apply_detail_page(src: str, p: dict | None) -> str:
    toss = toss_active(p) if p else None
    if p:
        src = apply_detail_v266(src, p)

    # 0) v26: 상품번호(#042) + 가격·리뷰 M/D 기준 한 줄 — h1 바로 아래(상단)
    if p and p.get("code"):
        code = str(p["code"])
        md = md_of(p.get("updatedAt"))
        date_txt = f'<span class="hp-prodline-date">가격·리뷰 {md} 기준</span>' if md else ""
        line = (f'        <p class="hp-prodline"><span class="hp-code" aria-label="상품번호 {esc_attr(code)}">#{esc_text(code)}</span> '
                f'{date_txt}</p>\n')
        if DETAIL_PRODLINE_RE.search(src):
            src = DETAIL_PRODLINE_RE.sub(lambda m: line, src, count=1)
        elif '<h1 id="prodTitle">' in src:
            src = re.sub(r'(<h1 id="prodTitle">.*?</h1>\n)', lambda m: m.group(1) + line, src, count=1, flags=re.S)
        if "/* v26: 상품번호" not in src and "</style>\n<!-- BUILD:GA4_START" in src:
            src = src.replace("</style>\n<!-- BUILD:GA4_START", DETAIL_CODE_CSS + "</style>\n<!-- BUILD:GA4_START", 1)

    # 1) 텔레그램 1줄 (모든 /p/ 상세 페이지)
    if 'class="tg-line"' not in src:
        if DETAIL_FOOT_HOVER in src and ".tg-line{" not in src:
            src = src.replace(DETAIL_FOOT_HOVER, DETAIL_FOOT_HOVER + DETAIL_TG_CSS, 1)
        src = re.sub(
            r'(  <div class="foot-links">.*?</div>\n)',
            lambda m: m.group(1) + DETAIL_TG_LINE,
            src,
            count=1,
            flags=re.S,
        )

    if not toss:
        return src

    # 2) 토스 매칭 페이지: store-row CSS + 2버튼 + 고지 병기
    if ".store-row{" not in src:
        anchor = DETAIL_FOOT_HOVER + DETAIL_TG_CSS
        if anchor in src:
            src = src.replace(anchor, DETAIL_FOOT_HOVER + DETAIL_STORE_CSS + DETAIL_TG_CSS, 1)
    need_hero = "<!-- BUILD:STORE_HERO_START -->" not in src
    need_buy = "<!-- BUILD:STORE_BUY_START -->" not in src
    if need_hero or need_buy:
        matches = list(DETAIL_CTA_PRIMARY_RE.finditer(src))
        if len(matches) >= 2 and matches[0].group("link") == p["link"] and matches[1].group("link") == p["link"]:
            for name, m, indent in (("STORE_BUY", matches[1], "        "), ("STORE_HERO", matches[0], "          ")):
                if not ((name == "STORE_HERO" and need_hero) or (name == "STORE_BUY" and need_buy)):
                    continue
                repl = f'{indent}<!-- BUILD:{name}_START -->\n{indent}<!-- BUILD:{name}_END -->\n'
                src = src[: m.start()] + repl + src[m.end():]
    src = src.replace(
        "이 포스팅은 쿠팡 파트너스 활동의 일환으로",
        "이 포스팅은 쿠팡 파트너스·토스쇼핑 쉐어링크 활동의 일환으로",
    )
    src = src.replace(
        "쿠팡 파트너스 활동으로 링크 구매 시",
        "쿠팡 파트너스·토스쇼핑 쉐어링크 활동으로 링크 구매 시",
    )
    src = src.replace(
        "<strong>쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</strong>",
        "<strong>쿠팡 파트너스·토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</strong>",
    )
    src = src.replace(
        '<h2 id="buyTitle">쿠팡에서 최신 가격 확인하기</h2>',
        '<h2 id="buyTitle">쿠팡·토스에서 최신 가격 확인하기</h2>',
    )
    src = src.replace(
        "아래 링크는 쿠팡 파트너스 제휴 링크로, 구매 시 알뜰마켓이 일정액의 수수료를 제공받습니다.",
        "아래 링크는 쿠팡 파트너스·토스쇼핑 쉐어링크 제휴 링크로, 구매 시 알뜰마켓이 일정액의 수수료를 제공받습니다. 토스쇼핑 가격은 앱에서 확인할 수 있습니다.",
    )

    if "<!-- BUILD:STORE_HERO_START -->" in src:
        src = replace_block(src, "STORE_HERO", detail_store_content(p, "          "))
    if "<!-- BUILD:STORE_BUY_START -->" in src:
        src = replace_block(src, "STORE_BUY", detail_store_content(p, "        "))
    return src


def compute_detail_updates(data: dict, root: Path, only_ids: set[str] | None = None) -> dict[Path, str]:
    """only_ids 가 주어지면 그 상품의 /p/{id}.html 만 읽어 갱신(증분). None 이면 전체."""
    by_id = {p["id"]: p for p in data["products"]}
    updates: dict[Path, str] = {}
    if only_ids is None:
        files = [f for f in sorted((root / "p").glob("*.html")) if f.name != "index.html"]
    else:
        files = [root / "p" / f"{pid}.html" for pid in sorted(only_ids) if (root / "p" / f"{pid}.html").is_file()]
    for f in files:
        src = f.read_text(encoding="utf-8")
        new = inject_p_page_view(inject_ga4(apply_detail_page(src, by_id.get(f.stem))), f.stem)
        if new != src:
            updates[f] = new
    return updates


# ---------------------------------------------------------------------------
# v27.0: /p/ 60종 상세 + /p/index.html — data/products.json 전수 동기화 패스
#   · 원인: 상세 60장과 p/index.html 은 최초 생성 시점의 스냅샷이 HTML 에 굳어 있고,
#     build.py 의 apply_detail_page() 는 hp-prodline 날짜·FAQ·store-row 만,
#     compute_extra_page_updates() 는 GA4·카운트 토큰만 갱신했다.
#     → 가격·기준일·단위가격·meta-line·고지문·<title>/description/og·JSON-LD Offer.price·
#       비교/대안 카드·푸터 날짜는 구 스냅샷 그대로 남았다.
#   · 이 패스가 products.json 하나만 보고 60장 + 인덱스를 매 빌드마다 다시 맞춘다(멱등).
#     손글씨 문장 골격은 유지하고, 데이터에서 나온 값만 구조 블록 재렌더 + 토큰 치환으로 교체.
# ---------------------------------------------------------------------------
P_UNIT_LABEL_RE = re.compile(r"([0-9A-Za-z가-힣]+당)\s*(약\s*)?([\d,]+원)")
P_CMP_GRID_RE = re.compile(r'<div class="cmp-grid">.*?</div>', re.S)
P_ALT_GRID_RE = re.compile(r'<div class="alt-grid">.*?</div>', re.S)
P_CMP_CARD_RE = re.compile(r'(<a class="cmp-card" href="/p/([^"]+)\.html">)(.*?)(</a>)', re.S)
P_ALT_CARD_RE = re.compile(r'(<a class="alt-card" href="(?:/p/|/#)([^".]+)(?:\.html)?">)(.*?)(</a>)', re.S)
P_PCARD_RE = re.compile(r'(<a class="pcard" href="/p/([^"]+)\.html">)(.*?)(</a>)', re.S)


def _p_first(pattern: str, text: str, default: str = "", flags: int = 0) -> str:
    m = re.search(pattern, text, flags)
    return m.group(1) if m else default


def _p_tok_sub(text: str, old: str, new: str) -> str:
    """숫자·날짜 토큰 치환 — 숫자 경계를 지켜 긴 숫자의 일부가 바뀌지 않게 한다."""
    if not old or old == new:
        return text
    if re.search(r"\d", old):
        pat = r"(?<![0-9,])" + re.escape(old) + (r"(?!\d)" if old[-1].isdigit() else "")
        return re.sub(pat, lambda m: new, text)
    return text.replace(old, new)


def _p_unit_amounts(text: str) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for m in P_UNIT_LABEL_RE.finditer(text or ""):
        out.setdefault(m.group(1), set()).add(m.group(3))
    return out


def _p_unit_token_pairs(old_unit: str, new_unit: str, old_meta: str, new_meta: str) -> list[tuple[str, str]]:
    """단위가격 라벨(10m당·1개당·장당·1L당…)별 금액을 구↔신 매칭한다.

    예) old '100g당 약 438원' + old meta '1개당 약 525원 · 100g당 약 438원'
        → new '100g당 약 506원' + new meta '1개당 약 607원 · 100g당 약 506원'
        ⇒ [('525원','607원'), ('438원','506원')]
    """
    old_map = _p_unit_amounts((old_unit or "") + " · " + (old_meta or ""))
    new_map = _p_unit_amounts((new_unit or "") + " · " + (new_meta or ""))
    pairs: list[tuple[str, str]] = []
    for label, olds in old_map.items():
        news = new_map.get(label) or set()
        if len(olds) == 1 and len(news) == 1:
            o, n = next(iter(olds)), next(iter(news))
            if o != n:
                pairs.append((o, n))
    return pairs


def _p_review_band(n) -> str:
    """리뷰 배지 5구간(validate v255_badge 와 같은 규칙)."""
    if not isinstance(n, int):
        return ""
    if n >= 100000:
        return "리뷰 10만+"
    if n >= 50000:
        return "리뷰 5만+"
    if n >= 10000:
        return "리뷰 1만+"
    if n >= 5000:
        return "리뷰 5천+"
    if n >= 1000:
        return "리뷰 1천+"
    return ""


def _p_weak_con(q: dict) -> str:
    """con 에서 '단점:' 라벨과 '· 패스:' 이후를 뺀 아쉬운 점 한 줄."""
    con = (q.get("con") or "").strip()
    con = re.sub(r"^단점:\s*", "", con)
    return con.split(" · 패스:")[0].strip()


def _p_cmp_meta(q: dict, old: str = "") -> str:
    """비교 카드 메타 한 줄 — '리뷰 N개 · <단위가격>'.

    products.json 의 unitPrice 가 비어 있으면(단위가격 미표기 상품) 데이터에 없는 단위 설명을
    지우지 않도록 기존 카드의 꼬리를 그대로 보존하고 리뷰 수만 갱신한다.
    """
    rev = q.get("reviews")
    rev_txt = f"리뷰 {rev:,}개" if isinstance(rev, int) else "리뷰 -"
    unit = (q.get("unitPrice") or "").strip()
    if unit:
        return rev_txt + " · " + unit
    if " · " in (old or ""):
        return rev_txt + " · " + old.split(" · ", 1)[1]
    return rev_txt + " · 단위가격 미표기"


def _p_alt_head(q: dict, p: dict, minus: str) -> str:
    """대안 카드 가격차 헤드 — '+N원' / '−N원' / 가격대 상품은 '부터'."""
    delta = int(q.get("price") or 0) - int(p.get("price") or 0)
    head = ("+" if delta >= 0 else minus) + f"{abs(delta):,}원"
    if str(q.get("priceText") or "").endswith("~"):
        head += "부터"
    return head


def _p_sync_cmp_grid(block: str, p: dict, by_id: dict[str, dict]) -> str:
    """같은 카테고리 비교 카드 2장 — 연결된 상품 데이터로 필드 재렌더(링크·문구 골격 유지)."""
    def one(m):
        head, cid, body, tail = m.group(1), m.group(2), m.group(3), m.group(4)
        q = by_id.get(cid)
        if not q:
            return m.group(0)
        body = re.sub(
            r'(<span class="cmp-thumb"><img src=")[^"]*(" alt=")[^"]*(")',
            lambda x: x.group(1) + "../" + esc_attr(q["img"]) + x.group(2)
            + esc_attr(q.get("imgAlt") or q["name"]) + x.group(3), body, count=1)
        body = re.sub(r'(<span class="cmp-title">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q["name"]) + x.group(2), body, count=1)
        body = re.sub(r'(<span class="cmp-price">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q.get("priceText") or "") + x.group(2), body, count=1)
        body = re.sub(r'(<span class="cmp-meta">)(.*?)(</span>)',
                      lambda x: x.group(1) + esc_text(_p_cmp_meta(q, x.group(2))) + x.group(3),
                      body, count=1)
        body = re.sub(r'(<span class="cmp-pro">).*?(</span>)',
                      lambda x: x.group(1) + esc_text("장점: " + (q.get("fit") or "")) + x.group(2),
                      body, count=1, flags=re.S)
        body = re.sub(r'(<span class="cmp-con">).*?(</span>)',
                      lambda x: x.group(1) + esc_text("아쉬운 점: " + _p_weak_con(q)) + x.group(2),
                      body, count=1, flags=re.S)
        return head + body + tail
    return P_CMP_CARD_RE.sub(one, block)


def _p_sync_alt_grid(block: str, p: dict, by_id: dict[str, dict]) -> str:
    """대안 상품 카드 2장 — /p/ 링크·/#딥링크 공통 재렌더(차액 헤드는 현재가 기준 재계산)."""
    def one(m):
        head, cid, body, tail = m.group(1), m.group(2), m.group(3), m.group(4)
        q = by_id.get(cid)
        if not q:
            return m.group(0)
        body = re.sub(
            r'(<span class="alt-thumb"><img src=")[^"]*(" alt=")[^"]*(")',
            lambda x: x.group(1) + "../" + esc_attr(q["img"]) + x.group(2)
            + esc_attr(q.get("imgAlt") or q["name"]) + x.group(3), body, count=1)
        body = re.sub(r'(<span class="alt-title">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q["name"]) + x.group(2), body, count=1)
        rev = q.get("reviews")
        rev_txt = f"{rev:,}개" if isinstance(rev, int) else "-"
        body = re.sub(
            r'<span class="alt-price">.*?</span>',
            lambda x: ('<span class="alt-price">' + esc_text(q.get("priceText") or "")
                       + '<small>리뷰 ' + esc_text(rev_txt) + '</small></span>'),
            body, count=1, flags=re.S)

        def diff_repl(x):
            cur = x.group(1)
            parts = cur.split(" · ", 1)
            minus = "−" if "−" in parts[0] else "-"
            head_txt = _p_alt_head(q, p, minus)
            new_txt = head_txt + (" · " + parts[1] if len(parts) > 1 else "")
            return '<span class="alt-diff">' + esc_text(new_txt) + '</span>'

        body = re.sub(r'<span class="alt-diff">(.*?)</span>', diff_repl, body, count=1, flags=re.S)
        return head + body + tail
    return P_ALT_CARD_RE.sub(one, block)


def apply_detail_data_sync(src: str, p: dict, data: dict) -> str:
    """/p/{id}.html 1장을 products.json 의 p 값으로 다시 맞춘다(멱등)."""
    by_id = {x["id"]: x for x in data["products"]}
    price_txt = (p.get("priceText") or f"{int(p.get('price') or 0):,}원").strip()
    date_iso = p.get("updatedAt") or ""
    date_md = md_of(date_iso)
    reviews = p.get("reviews")
    rev_txt = f"{reviews:,}개" if isinstance(reviews, int) else ""
    meta_new = (p.get("meta") or "").strip()
    if not (price_txt and date_iso and meta_new):
        return src

    price_old = _p_first(r'<span class="price">(.*?)</span>', src)
    date_old = _p_first(r'<div class="fact"><dt>기준일</dt><dd>(\d{4}-\d{2}-\d{2})</dd></div>', src)
    unit_old = _p_first(r'<div class="fact"><dt>단위가격 · 기준</dt><dd>(.*?)</dd></div>', src)
    meta_old = _p_first(r'<p class="meta-line">(.*?)</p>', src)
    rev_old = _p_first(r'<div class="fact"><dt>리뷰 수</dt><dd>(.*?)</dd></div>', src)
    if not (price_old and date_old and unit_old and meta_old):
        return src  # 알 수 없는 /p/ 문서는 건드리지 않는다

    unit_new = (p.get("unitPrice") or "").strip() or unit_old

    # 1) 비교/대안 카드는 '다른 상품' 데이터라 소유 상품 토큰 치환에서 제외(마스킹)
    cmp_blocks: list[str] = []
    alt_blocks: list[str] = []

    def _mask_cmp(m):
        cmp_blocks.append(m.group(0))
        return f"\x00CMP{len(cmp_blocks) - 1}\x00"

    def _mask_alt(m):
        alt_blocks.append(m.group(0))
        return f"\x00ALT{len(alt_blocks) - 1}\x00"

    work = P_CMP_GRID_RE.sub(_mask_cmp, src)
    work = P_ALT_GRID_RE.sub(_mask_alt, work)

    # 2) 구조화 데이터 블록 — 템플릿 재렌더 (히어로·facts·고지·가격 메모·JSON-LD·푸터)
    var_note = " · 가격 변동 가능" if "가격 변동 가능" in meta_new else ""
    work = re.sub(r'<span class="price">.*?</span>',
                  lambda m: f'<span class="price">{esc_text(price_txt)}</span>', work, count=1)
    work = re.sub(r'<span class="price-note">.*?</span>',
                  lambda m: f'<span class="price-note">{esc_text(date_md)} 기준{esc_text(var_note)}</span>',
                  work, count=1)
    work = re.sub(r'<p class="meta-line">.*?</p>',
                  lambda m: f'<p class="meta-line">{esc_text(meta_new)}</p>', work, count=1)
    work = re.sub(r'(<div class="fact"><dt>가격</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(price_txt) + m.group(2), work, count=1)
    work = re.sub(r'(<div class="fact"><dt>기준일</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(date_iso) + m.group(2), work, count=1)
    work = re.sub(r'(<div class="fact"><dt>단위가격 · 기준</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(unit_new) + m.group(2), work, count=1)
    if rev_txt:
        work = re.sub(r'(<div class="fact"><dt>리뷰 수</dt><dd>).*?(</dd></div>)',
                      lambda m: m.group(1) + esc_text(rev_txt) + m.group(2), work, count=1)
    work = re.sub(r'가격·리뷰·재고·배송 조건은 \d{4}-\d{2}-\d{2} 기준이며',
                  lambda m: f'가격·리뷰·재고·배송 조건은 {date_iso} 기준이며', work, count=1)
    work = re.sub(r'카드의 <b>\d{4}-\d{2}-\d{2}</b> 기준 표기입니다',
                  lambda m: f'카드의 <b>{date_iso}</b> 기준 표기입니다', work, count=1)
    work = re.sub(r'(<div class="kv-row"><dt>표기 가격</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(price_txt) + m.group(2), work, count=1)
    work = re.sub(r'(<div class="kv-row"><dt>단위가격 · 기준</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(unit_new) + m.group(2), work, count=1)
    if rev_txt:
        work = re.sub(r'(<div class="kv-row"><dt>리뷰 수</dt><dd>).*?(</dd></div>)',
                      lambda m: m.group(1) + esc_text(rev_txt) + m.group(2), work, count=1)
    work = re.sub(r'(<div class="kv-row"><dt>기준일</dt><dd>).*?(</dd></div>)',
                  lambda m: m.group(1) + esc_text(date_iso) + m.group(2), work, count=1)
    if isinstance(p.get("price"), int):
        work = re.sub(r'"price":\s*"\d+"',
                      lambda m: f'"price": "{int(p["price"])}"', work, count=1)
    work = re.sub(r'(<span class="hp-prodline-date">가격·리뷰 )\d+/\d+( 기준</span>)',
                  lambda m: f'{m.group(1)}{date_md}{m.group(2)}', work, count=1)
    band = _p_review_band(reviews)
    if band:
        work = re.sub(r'(<span class="pill-rev">).*?(</span>)',
                      lambda m: m.group(1) + band + m.group(2), work, count=1)
    site_date = data.get("updatedAt") or date_iso
    work = re.sub(r'(최근 업데이트: )\d{4}-\d{2}-\d{2}(\))',
                  lambda m: m.group(1) + site_date + m.group(2), work)
    work = re.sub(r'(상품 페이지 \d+종 · 최근 업데이트 )\d{4}-\d{2}-\d{2}',
                  lambda m: m.group(1) + site_date, work)

    # 3) 손글씨 문장(타이틀·description·og·JSON-LD 설명·리드·체크리스트·팁) 안의 데이터 토큰
    pairs: list[tuple[str, str]] = []
    if price_old and price_old != price_txt:
        pairs.append((price_old, price_txt))
    if date_old != date_iso:
        pairs.append((date_old, date_iso))
    md_old = md_of(date_old)
    if md_old and md_old != date_md:
        pairs.append((md_old, date_md))
    if rev_old and rev_txt and rev_old != rev_txt:
        pairs.append((rev_old, rev_txt))
    pairs += _p_unit_token_pairs(unit_old, unit_new, meta_old, meta_new)
    seen: set[str] = set()
    for o, n in sorted(pairs, key=lambda x: -len(x[0])):
        if o in seen or o == n:
            continue
        seen.add(o)
        work = _p_tok_sub(work, o, n)

    # 3-b) 타이틀 등에 남은 '…당 N원'이 현재 단위가격과 어긋나면(더 이전 스냅샷 잔존 값) 라벨 기준으로 맞춘다.
    #      '…원대'·'…원 안팎' 같은 손글씨 어림 표현은 건드리지 않는다.
    cur_amounts = {k: next(iter(v)) for k, v in _p_unit_amounts(unit_new + " · " + meta_new).items()
                   if len(v) == 1}
    for label, amt in cur_amounts.items():
        work = re.sub(
            r"(?<![0-9A-Za-z가-힣])(" + re.escape(label) + r")(\s*)(약\s*)?([\d,]+원)(?!\s*(?:대|안팎))",
            lambda m, amt=amt: (m.group(0) if m.group(4) == amt
                                else m.group(1) + m.group(2) + (m.group(3) or "") + amt),
            work)

    # 4) 마스킹 해제 + 비교/대안 카드 재렌더
    for i, blk in enumerate(cmp_blocks):
        work = work.replace(f"\x00CMP{i}\x00", _p_sync_cmp_grid(blk, p, by_id))
    for i, blk in enumerate(alt_blocks):
        work = work.replace(f"\x00ALT{i}\x00", _p_sync_alt_grid(blk, p, by_id))
    return work


def apply_p_index_sync(src: str, data: dict) -> str:
    """/p/index.html — 60종 카드·카테고리 카운트·기준일 범위·푸터 날짜를 products.json 으로 다시 맞춘다."""
    by_id = {x["id"]: x for x in data["products"]}

    def card(m):
        head, cid, body, tail = m.group(1), m.group(2), m.group(3), m.group(4)
        q = by_id.get(cid)
        if not q:
            return m.group(0)
        unit_old = _p_first(r'<span class="pcard-unit">(.*?)</span>', body)
        unit_new = (q.get("unitPrice") or "").strip() or unit_old
        body = re.sub(
            r'(<span class="pcard-thumb"><img src=")[^"]*(" alt=")[^"]*(")',
            lambda x: x.group(1) + "../" + esc_attr(q["img"]) + x.group(2)
            + esc_attr(q.get("imgAlt") or q["name"]) + x.group(3), body, count=1)
        body = re.sub(r'(<span class="pcard-cat">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q.get("catLabel") or "") + x.group(2), body, count=1)
        body = re.sub(r'(<span class="pcard-title">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q["name"]) + x.group(2), body, count=1)
        body = re.sub(
            r'<span class="pcard-price">.*?</span>',
            lambda x: ('<span class="pcard-price">' + esc_text(q.get("priceText") or "")
                       + '<small>' + esc_text(md_of(q.get("updatedAt"))) + ' 기준</small></span>'),
            body, count=1, flags=re.S)
        body = re.sub(r'(<span class="pcard-unit">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(unit_new) + x.group(2), body, count=1)
        body = re.sub(r'(<span class="pcard-rev">).*?(</span>)',
                      lambda x: x.group(1) + esc_text(f"리뷰 {int(q.get('reviews') or 0):,}개") + x.group(2),
                      body, count=1)
        body = re.sub(r'(<span class="pcard-fit"><b class="pcard-tag pro">장점</b> ).*?(</span>)',
                      lambda x: x.group(1) + esc_text(q.get("fit") or "") + x.group(2),
                      body, count=1, flags=re.S)
        body = re.sub(r'(<span class="pcard-con"><b class="pcard-tag weak">아쉬운 점</b> ).*?(</span>)',
                      lambda x: x.group(1) + esc_text(card_con_line(q)) + x.group(2),
                      body, count=1, flags=re.S)
        return head + body + tail

    out = P_PCARD_RE.sub(card, src)

    ids = [m.group(2) for m in P_PCARD_RE.finditer(out)]
    dates = sorted(by_id[i].get("updatedAt") for i in ids if by_id.get(i) and by_id[i].get("updatedAt"))
    if dates:
        out = re.sub(r'(기준일\()\d{4}-\d{2}-\d{2}( ~ )\d{4}-\d{2}-\d{2}(\))',
                     lambda m: m.group(1) + dates[0] + m.group(2) + dates[-1] + m.group(3),
                     out, count=1)

    counts: dict[str, int] = {}

    def sec(m):
        sec_txt = m.group(0)
        sid = m.group(1)
        n = len(P_PCARD_RE.findall(sec_txt))
        counts[sid] = n
        return re.sub(r'(<span class="cat-count">)\d+종(</span>)',
                      lambda x: x.group(1) + str(n) + "종" + x.group(2), sec_txt, count=1)

    out = re.sub(r'<section class="cat-sec" id="([a-z0-9_]+)".*?</section>', sec, out, flags=re.S)
    if counts:
        def nav_repl(m):
            if m.group(2) in counts:
                return m.group(1) + str(counts[m.group(2)]) + m.group(3)
            return m.group(0)
        out = re.sub(r'(<a href="#([a-z0-9_]+)">[^<]*<b>)\d+(</b></a>)', nav_repl, out)

    site_date = data.get("updatedAt") or ""
    if site_date:
        out = re.sub(r'(최근 업데이트: )\d{4}-\d{2}-\d{2}(\))',
                     lambda m: m.group(1) + site_date + m.group(2), out)
        out = re.sub(r'(상품 페이지 \d+종 · 최근 업데이트 )\d{4}-\d{2}-\d{2}',
                     lambda m: m.group(1) + site_date, out)
    return out


def compute_p_data_sync_updates(data: dict, root: Path) -> dict[Path, str]:
    """/p/*.html 60장 + /p/index.html 동기화 결과(바뀐 파일만)."""
    by_id = {p["id"]: p for p in data["products"]}
    updates: dict[Path, str] = {}
    pdir = root / "p"
    if not pdir.is_dir():
        return updates
    for f in sorted(pdir.glob("*.html")):
        if f.name == "index.html":
            continue
        p = by_id.get(f.stem)
        if not p:
            continue
        src = f.read_text(encoding="utf-8")
        new = apply_detail_data_sync(src, p, data)
        if new != src:
            updates[f] = new
    ix = pdir / "index.html"
    if ix.is_file():
        src = ix.read_text(encoding="utf-8")
        new = apply_p_index_sync(src, data)
        if new != src:
            updates[ix] = new
    return updates

# ---------------------------------------------------------------------------
# 카테고리별 JSON 분할 (data/catalog-index.json + data/categories/{cat}.json)
#   — 같은 로직이 work/perf-engine-20261225/split_catalog.py 에도 있다(프로토타입).
# ---------------------------------------------------------------------------
def catalog_index_item(p: dict) -> dict:
    kind = p.get("kind", "ad")
    is_ad = kind == "ad"
    toss = p.get("toss") if isinstance(p.get("toss"), dict) else None
    return {
        "id": p.get("id"),
        "title": p.get("name"),
        "price": p.get("price") if is_ad else None,
        "reviews": p.get("reviews") if is_ad else None,
        "cat": p.get("cat"),
        "catLabel": p.get("catLabel"),
        "kind": kind,
        "sit": list(p.get("situations") or []) if is_ad else [],
        "con": p.get("con") if is_ad else None,
        "coupangUrl": p.get("link") if is_ad else None,
        "tossUrl": (toss.get("url") if toss and isinstance(toss.get("url"), str) and toss.get("url") else None) if is_ad else None,
        "thumb": p.get("imgUrl"),
        "checkedDate": p.get("updatedAt") if is_ad else None,
    }


def catalog_category_obj(data: dict, c: dict, items: list[dict]) -> dict:
    dates = [p.get("updatedAt") for p in items if isinstance(p.get("updatedAt"), str)]
    return {
        "schema": CATALOG_CATEGORY_SCHEMA,
        "version": CATALOG_VERSION,
        "site": data.get("site"),
        "updatedAt": max(dates) if dates else data.get("updatedAt"),
        "category": {
            "id": c.get("id"), "label": c.get("label"), "num": c.get("num"), "sub": c.get("sub"),
            "rel": c.get("rel"), "guide": c.get("guide") or [], "count": c.get("count"),
        },
        "count": len(items),
        "order": [p["id"] for p in items],
        "items": items,
    }


def split_catalog(data: dict, only_cats: set[str] | None = None) -> tuple[dict, dict[str, dict]]:
    cats = data.get("categories") or []
    by_cat: dict[str, list[dict]] = {c["id"]: [] for c in cats}
    for it in data.get("products", []) + data.get("info", []):
        if it.get("cat") in by_cat:
            by_cat[it["cat"]].append(it)
    index = {
        "schema": CATALOG_INDEX_SCHEMA,
        "version": CATALOG_VERSION,
        "site": data.get("site"),
        "updatedAt": data.get("updatedAt"),
        "counts": {
            "products": len(data.get("products", [])),
            "info": len(data.get("info", [])),
            "categories": len(cats),
        },
        "categories": [
            {"id": c["id"], "label": c.get("label"), "num": c.get("num"), "sub": c.get("sub"), "count": c.get("count")}
            for c in cats
        ],
        "items": [catalog_index_item(p) for p in data.get("products", [])]
                 + [catalog_index_item(p) for p in data.get("info", [])],
    }
    categories: dict[str, dict] = {}
    for c in cats:
        cid = c["id"]
        if only_cats is not None and cid not in only_cats:
            continue
        categories[cid] = catalog_category_obj(data, c, by_cat[cid])
    return index, categories


def compute_catalog_updates(data: dict, root: Path, changed_ids: set[str] | None = None,
                            changed_cats: set[str] | None = None) -> dict[Path, str]:
    """changed_ids/changed_cats 가 주어지면 바뀐 파일만 계산(증분). None 이면 전체."""
    updates: dict[Path, str] = {}
    f = root / "data" / "catalog-index.json"
    need_index = changed_ids is None or bool(changed_ids) or not f.is_file()
    only_cats = changed_cats
    if changed_cats is not None and len(changed_cats) < len(data.get("categories") or []):
        # 파일이 아직 없는 카테고리는 포함
        missing = {c["id"] for c in data["categories"] if not (root / "data" / "categories" / f"{c['id']}.json").is_file()}
        only_cats = set(changed_cats) | missing
    if need_index or only_cats is not None:
        index, categories = split_catalog(data, only_cats=only_cats)
        if need_index:
            txt = canonical_json(index)
            if not f.is_file() or f.read_text(encoding="utf-8") != txt:
                updates[f] = txt
        for cid, cat in categories.items():
            cf = root / "data" / "categories" / f"{cid}.json"
            ctxt = canonical_json(cat)
            if not cf.is_file() or cf.read_text(encoding="utf-8") != ctxt:
                updates[cf] = ctxt
    return updates


# ---------------------------------------------------------------------------
# main build / check
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# v26.9: 하위 정적 페이지(/p/·/all/·/guide/) 공통 화면 취향 부트스트랩
#   홈(v26.2 화면 취향)의 hp_bg_theme · hp_accent · hp_font_scale(base/lg/xl)을
#   v20-dark 블록(<!-- v20-dark:start --> … <!-- v20-dark:end -->) 자리에 주입한다.
#   · p  패밀리: /p/*.html · /p/index.html · /all/index.html   (--canvas/--surface 토큰)
#   · guide 패밀리: /guide/*.html                              (--bg/--card 토큰)
#   · 기존 v20 다크 스타일 블록은 그대로 보존하고, 뒤에 팔레트 확장만 덧붙인다(멱등).
# ---------------------------------------------------------------------------
SUBPAGE_THEME_RE = re.compile(
    r'<!-- v20-dark:start -->\s*(<script>.*?</script>)\s*(<style id="hp-dark-(?:sub|guide)">.*?</style>)\s*<!-- v20-dark:end -->',
    re.S,
)
SUBPAGE_THEME_EXT_RE = re.compile(r'/\*hp-theme-ext:start\*/.*?/\*hp-theme-ext:end\*/', re.S)
SUBPAGE_FONT_BLOCK_RE = re.compile(r'<!-- hp-subpage-font:start -->.*?<!-- hp-subpage-font:end -->\n?', re.S)

SUBPAGE_BG_LIGHT = [
    ("white",    "#FFFFFF", "#FFFFFF", "#F5F5F2", "#141414", "#333333", "#5F6368", "#6B7075", "#E6E6E2", "#D6D6D0"),
    ("paper",    "#F6F3EE", "#FCFBF8", "#F0EBE2", "#1B1814", "#3B352D", "#5E574C", "#6C6558", "#E4DCD0", "#D2C6B6"),
    ("ivory",    "#FAF7EF", "#FFFEFA", "#F3EFE4", "#1C1913", "#3C372C", "#605A4B", "#6E6857", "#E8E1D2", "#D8CEBB"),
    ("sage",     "#F1F5F2", "#F9FBF9", "#E9F0EB", "#131A16", "#303C35", "#53635A", "#606F66", "#DCE5DF", "#C6D4CB"),
    ("mint",     "#EEF7F3", "#F8FCFA", "#E3F1EA", "#111A16", "#2E3D36", "#50665B", "#5D7267", "#D5E7DE", "#BBD6C9"),
    ("sky",      "#F0F5FB", "#F9FBFE", "#E6EEF8", "#10161F", "#2C3847", "#4E607A", "#5A6C86", "#D8E2EF", "#BCCEE4"),
    ("blue",     "#F0F5FB", "#F9FBFE", "#E6EEF8", "#10161F", "#2C3847", "#4E607A", "#5A6C86", "#D8E2EF", "#BCCEE4"),
    ("lavender", "#F4F2FA", "#FBFAFE", "#ECE9F6", "#17141F", "#342F45", "#59547A", "#655F86", "#DFDAEF", "#C9C1E2"),
    ("peach",    "#FDF3EE", "#FFFBF9", "#F9EAE2", "#1F1713", "#3E322B", "#66564D", "#74645A", "#F0DDD3", "#E2C5B5"),
    ("sand",     "#F5F0E6", "#FCFAF4", "#EFE8D8", "#1B1811", "#3A3529", "#5D5747", "#6A6452", "#E3D9C4", "#D1C3A6"),
    ("xmas",     "#F2F7F3", "#FCFDFB", "#EAF2EC", "#131A16", "#303C35", "#53635A", "#606F66", "#DCE6DE", "#C6D5C9"),
]
SUBPAGE_BG_DARK = [
    ("midnight", "#0E0E10", "#161618", "#1E1E22", "#2A2A30", "#3A3A42", "#F5F5F7", "#D6D6DC", "#A1A1AA", "#9B9BA6"),
    ("charcoal", "#161616", "#1F1F1F", "#282828", "#333333", "#474747", "#F2F2F2", "#D4D4D4", "#A6A6A6", "#9E9E9E"),
    ("espresso", "#14100C", "#1E1813", "#29211A", "#362C22", "#4A3C2F", "#F5EFE6", "#DED4C6", "#B3A594", "#AB9D8C"),
    ("navy",     "#0B1120", "#121A2C", "#1A2438", "#25324A", "#354664", "#EEF3FB", "#D3DDEC", "#9AAAC4", "#94A4BE"),
    ("forest",   "#0D1512", "#14201B", "#1C2B24", "#29392F", "#3A5044", "#EEF6F1", "#D2E2D8", "#9CB3A5", "#95AC9E"),
]
# (id, accent, accent-ink, accent-soft, accent-solid, accent-text, accent-on)
SUBPAGE_AC_LIGHT = [
    ("deepblue",   "#1E40AF", "#1A3693", "#E8EDFB", "#1E40AF", "#1A3693", "#FFFFFF"),
    ("ink",        "#141414", "#1F1F1F", "#F2F2F0", "#141414", "#1F1F1F", "#FFFFFF"),
    ("forest",     "#15803D", "#14532D", "#E8F5EC", "#166534", "#14532D", "#FFFFFF"),
    ("coral",      "#E2554A", "#B03128", "#FDECEB", "#BE3A30", "#B03128", "#FFFFFF"),
    ("burgundy",   "#9B1C31", "#7A1F2E", "#FBEBEE", "#8A1A2B", "#7A1F2E", "#FFFFFF"),
    ("cobalt",     "#2457D6", "#1C44AA", "#EBF0FC", "#2457D6", "#1C44AA", "#FFFFFF"),
    ("amber",      "#B45309", "#8A3F07", "#FBEFE2", "#B45309", "#8A3F07", "#FFFFFF"),
    ("plum",       "#7343D6", "#5A32A8", "#F2ECFC", "#6B3CC9", "#5A32A8", "#FFFFFF"),
    ("teal",       "#0F766E", "#0E5F66", "#E6F5F4", "#0F766E", "#0E5F66", "#FFFFFF"),
    ("rose",       "#D6336C", "#A6264F", "#FDECF2", "#BE2B5E", "#A6264F", "#FFFFFF"),
    ("slate",      "#475569", "#334155", "#EEF2F6", "#3B4A5E", "#334155", "#FFFFFF"),
    ("olive",      "#65731F", "#4D5A14", "#F1F4E3", "#55621A", "#4D5A14", "#FFFFFF"),
    ("indigo",     "#4338CA", "#3538A8", "#EEEDFD", "#4338CA", "#3538A8", "#FFFFFF"),
    ("terracotta", "#C2502A", "#9A4520", "#FCEEE7", "#A8451F", "#9A4520", "#FFFFFF"),
    ("emerald",    "#15805A", "#0F6446", "#E6F4EE", "#15805A", "#0F6446", "#FFFFFF"),
    ("xmas",       "#B4232E", "#8E1A24", "#FBECEC", "#B4232E", "#9E1E28", "#FFFFFF"),
    ("seollal",    "#8C1D2F", "#6E1624", "#F8EEE6", "#8C1D2F", "#7A1A29", "#FFFFFF"),
    ("spring",     "#D94F6A", "#B0334D", "#FDEFF1", "#BC3550", "#B8334E", "#FFFFFF"),
    ("summer",     "#2457D6", "#1C44AA", "#EBF0FC", "#2457D6", "#1C44AA", "#FFFFFF"),
    ("autumn",     "#B45309", "#8A3F07", "#FBEFE2", "#B45309", "#8A3F07", "#FFFFFF"),
]
SUBPAGE_AC_DARK = [
    ("deepblue",   "#93B4FF", "#BFD2FF", "rgba(30,64,175,.32)",  "#2F5BD0", "#93B4FF", "#FFFFFF"),
    ("ink",        "#F2F2F4", "#FFFFFF", "rgba(255,255,255,.12)", "#E4E4E7", "#F2F2F4", "#141414"),
    ("forest",     "#6FD3A3", "#9BE6C1", "rgba(22,163,74,.24)",  "#1E7A4B", "#6FD3A3", "#FFFFFF"),
    ("coral",      "#FF8E82", "#FFB4AB", "rgba(226,85,74,.24)",  "#C24A40", "#FF8E82", "#FFFFFF"),
    ("burgundy",   "#F08A9B", "#FFB3C0", "rgba(155,28,49,.36)",  "#9E2438", "#F08A9B", "#FFFFFF"),
    ("cobalt",     "#7FA8FF", "#A9C4FF", "rgba(36,87,214,.30)",  "#2F5BD0", "#7FA8FF", "#FFFFFF"),
    ("amber",      "#F2B35C", "#FFD08F", "rgba(180,83,9,.30)",   "#9A5A10", "#F2B35C", "#FFFFFF"),
    ("plum",       "#C39BFF", "#D9BFFF", "rgba(115,67,214,.32)", "#6B3CC9", "#C39BFF", "#FFFFFF"),
    ("teal",       "#4FD1D9", "#8FE6EB", "rgba(15,118,110,.32)", "#11736C", "#4FD1D9", "#FFFFFF"),
    ("rose",       "#FF8FB0", "#FFB7CC", "rgba(214,51,108,.26)", "#B62E60", "#FF8FB0", "#FFFFFF"),
    ("slate",      "#A5B4C8", "#C4D0DF", "rgba(71,85,105,.38)",  "#52647C", "#A5B4C8", "#FFFFFF"),
    ("olive",      "#B5C46A", "#CFDC8E", "rgba(101,115,31,.34)", "#5C6A1C", "#B5C46A", "#FFFFFF"),
    ("indigo",     "#9AA5FF", "#BFC7FF", "rgba(67,56,202,.34)",  "#4338CA", "#9AA5FF", "#FFFFFF"),
    ("terracotta", "#F09A6B", "#FFB78F", "rgba(194,80,42,.30)",  "#A8451F", "#F09A6B", "#FFFFFF"),
    ("emerald",    "#4FD1A0", "#8FE3C0", "rgba(21,128,90,.28)",  "#15805A", "#4FD1A0", "#FFFFFF"),
    ("xmas",       "#FF8A8A", "#FFB3B3", "rgba(180,35,46,.26)",  "#B4232E", "#FF8A8A", "#FFFFFF"),
    ("seollal",    "#E89AA6", "#F5C2CA", "rgba(140,29,47,.30)",  "#8C1D2F", "#E89AA6", "#FFFFFF"),
    ("spring",     "#FF8FA3", "#FFB7C3", "rgba(217,79,106,.24)", "#BC3550", "#FF8FA3", "#FFFFFF"),
    ("summer",     "#7AA2FF", "#A9C1FF", "rgba(36,87,214,.28)",  "#2457D6", "#7AA2FF", "#FFFFFF"),
    ("autumn",     "#F0A85A", "#FFC98F", "rgba(180,83,9,.26)",   "#B45309", "#F0A85A", "#FFFFFF"),
]

SUBPAGE_THEME_SCRIPT = (
    '<script>(function(){try{var de=document.documentElement,L=localStorage;'
    'var BG=["white","paper","ivory","sage","mint","sky","lavender","peach","sand","midnight","charcoal","espresso","navy","forest","xmas"];'
    'var AC=["deepblue","ink","forest","coral","burgundy","cobalt","amber","plum","teal","rose","slate","olive","indigo","terracotta","emerald","xmas","seollal","spring","summer","autumn"];'
    'var DARK={midnight:1,charcoal:1,espresso:1,navy:1,forest:1},BA={dark:"charcoal",blue:"sky"},AA={black:"ink",royal:"cobalt",violet:"plum"};'
    'var k=new Date(Date.now()+9*3600*1000),y=k.getUTCFullYear(),m=k.getUTCMonth()+1,d=k.getUTCDate();'
    'var HOL=[[2026,216,218,"seollal"],[2026,924,926,"chuseok"],[2027,206,209,"seollal"],[2027,914,916,"chuseok"],[2028,125,127,"seollal"],[2028,1002,1004,"chuseok"]];'
    'var season=(m===12&&d===25)?"xmas":(m===1&&d===1)?"newyear":null;'
    'if(!season){for(var hi=0;hi<HOL.length;hi++){var hh=HOL[hi];if(hh[0]===y&&(m*100+d)>=hh[1]&&(m*100+d)<=hh[2]){season=hh[3];break;}}}'
    'if(!season)season=(m===12||m<=2)?"winter":(m<=5)?"spring":(m<=8)?"summer":"autumn";'
    'var SB={xmas:"xmas",newyear:"ivory",seollal:"paper",chuseok:"paper",winter:"white",spring:"white",summer:"sky",autumn:"paper"};'
    'var SA={xmas:"xmas",newyear:"deepblue",seollal:"seollal",chuseok:"terracotta",winter:"deepblue",spring:"spring",summer:"summer",autumn:"autumn"};'
    'var legacyDark=localStorage.getItem("hp_theme")==="dark";'
    'var bgRaw=L.getItem("hp_bg_theme");if(bgRaw===null||bgRaw==="")bgRaw=legacyDark?"midnight":"auto";'
    'var acRaw=L.getItem("hp_accent")||"auto";'
    'var bgPref=BA[bgRaw]||bgRaw;if(bgPref!=="auto"&&BG.indexOf(bgPref)<0)bgPref="white";'
    'var bg=bgPref==="auto"?SB[season]:bgPref;'
    'var acPref=AA[acRaw]||acRaw;var ac=acPref==="auto"?SA[season]:acPref;if(AC.indexOf(ac)<0)ac="deepblue";'
    'var dark=!!DARK[bg];'
    'if(dark)de.setAttribute("data-theme","dark");else de.setAttribute("data-theme","light");'
    'de.setAttribute("data-bg-theme",bg);de.setAttribute("data-accent",ac);de.setAttribute("data-season",season);'
    'var fs=L.getItem("hp_font_scale")||"base";if(fs==="normal")fs="base";if(["base","lg","xl"].indexOf(fs)<0)fs="base";'
    'if(fs==="lg"||fs==="xl")de.classList.add("font-lg");if(fs==="xl")de.classList.add("font-xl");'
    'de.setAttribute("data-font-scale",fs);'
    'var f=function(){var tm=document.querySelector(\'meta[name=theme-color]\');if(tm)tm.setAttribute("content",dark?"#0E0E10":"#141414");};'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",f);else f();'
    '}catch(e){}})();</script>'
)


def _subpage_theme_ext_css(family: str) -> str:
    out = ["/*hp-theme-ext:start*/"]
    if family == "guide":
        for cid, bg, card, _ss, ink, _ink2, sub, _mut, line, _line2 in SUBPAGE_BG_LIGHT:
            out.append(f'html[data-bg-theme="{cid}"]{{--bg:{bg};--card:{card};--line:{line};--ink:{ink};--sub:{sub};}}')
        for cid, bg, card, ss, line, line2, ink, ink2, sub, _mut in SUBPAGE_BG_DARK:
            out.append(f'html[data-theme="dark"][data-bg-theme="{cid}"]{{--bg:{bg};--card:{card};--line:{line};--ink:{ink};--sub:{sub};}}')
        for cid, ac, _ai, soft, solid, _at, _on in SUBPAGE_AC_LIGHT:
            out.append(f'html[data-theme="light"][data-accent="{cid}"]{{--accent:{solid};--accent-soft:{soft};}}')
        for cid, ac, _ai, soft, _solid, _at, _on in SUBPAGE_AC_DARK:
            out.append(f'html[data-theme="dark"][data-accent="{cid}"]{{--accent:{ac};--accent-soft:{soft};}}')
        out.append('html[data-theme="light"][data-bg-theme] body{background:var(--bg);color:var(--ink);}')
        out.append('html[data-theme="light"][data-bg-theme] .guide-list a,html[data-theme="light"][data-bg-theme] .support,'
                   'html[data-theme="light"][data-bg-theme] footer .disclosure,html[data-theme="light"][data-bg-theme] .card,'
                   'html[data-theme="light"][data-bg-theme] .toc a,html[data-theme="light"][data-bg-theme] .table-wrap,'
                   'html[data-theme="light"][data-bg-theme] .calcbox,html[data-theme="light"][data-bg-theme] .related a,'
                   'html[data-theme="light"][data-bg-theme] .btn.ghost{background:var(--card);}')
    else:
        for cid, canvas, surface, ss, ink, ink2, sub, mut, line, line2 in SUBPAGE_BG_LIGHT:
            out.append(f'html[data-theme="light"][data-bg-theme="{cid}"]{{--canvas:{canvas};--surface:{surface};--surface-soft:{ss};'
                       f'--ink:{ink};--ink-2:{ink2};--sub:{sub};--muted:{mut};--line:{line};--line-strong:{line2};}}')
        for cid, canvas, surface, ss, line, line2, ink, ink2, sub, mut in SUBPAGE_BG_DARK:
            out.append(f'html[data-theme="dark"][data-bg-theme="{cid}"]{{--canvas:{canvas};--surface:{surface};--surface-soft:{ss};'
                       f'--line:{line};--line-strong:{line2};--ink:{ink};--ink-2:{ink2};--sub:{sub};--muted:{mut};}}')
        for cid, ac, ai, soft, solid, at, on in SUBPAGE_AC_LIGHT:
            out.append(f'html[data-theme="light"][data-accent="{cid}"]{{--accent:{ac};--accent-ink:{ai};--accent-soft:{soft};'
                       f'--accent-solid:{solid};--accent-text:{at};--accent-on:{on};}}')
        for cid, ac, ai, soft, solid, at, on in SUBPAGE_AC_DARK:
            out.append(f'html[data-theme="dark"][data-accent="{cid}"]{{--accent:{ac};--accent-ink:{ai};--accent-soft:{soft};'
                       f'--accent-solid:{solid};--accent-text:{at};--accent-on:{on};}}')
        out.append('html[data-theme="light"][data-bg-theme]{background:var(--canvas);}')
        out.append('html[data-theme="light"][data-bg-theme] body{background:var(--canvas);color:var(--ink);}')
        out.append('html[data-theme="light"][data-bg-theme] .site-head{background:var(--surface);}')
        out.append('html[data-theme="light"][data-bg-theme] .btn:not(.primary),html[data-theme="light"][data-bg-theme] .vcard,'
                   'html[data-theme="light"][data-bg-theme] .cmp-card,html[data-theme="light"][data-bg-theme] .alt-card,'
                   'html[data-theme="light"][data-bg-theme] .store-btn,html[data-theme="light"][data-bg-theme] .disclosure,'
                   'html[data-theme="light"][data-bg-theme] .controls,html[data-theme="light"][data-bg-theme] .list-view,'
                   'html[data-theme="light"][data-bg-theme] .ccard,html[data-theme="light"][data-bg-theme] .tg-strip,'
                   'html[data-theme="light"][data-bg-theme] .search-input,html[data-theme="light"][data-bg-theme] .reset-btn,'
                   'html[data-theme="light"][data-bg-theme] .view-toggle,html[data-theme="light"][data-bg-theme] .chip-toggle,'
                   'html[data-theme="light"][data-bg-theme] .state-msg,html[data-theme="light"][data-bg-theme] .empty-msg,'
                   'html[data-theme="light"][data-bg-theme] .mini,html[data-theme="light"][data-bg-theme] .to-top,'
                   'html[data-theme="light"][data-bg-theme] .media .pill-rev{background:var(--surface);}')
        out.append('html[data-theme="light"][data-bg-theme] .top-disclosure{background:var(--surface-soft);}')
    out.append("/*hp-theme-ext:end*/")
    return "".join(out)


def _subpage_main_css(src: str) -> str:
    blocks = re.findall(r'<style([^>]*)>(.*?)</style>', src, re.S)
    return "\n".join(body for attrs, body in blocks
                     if "hp-dark-" not in attrs and "hp-subpage-font" not in attrs)


def _scale_font_rules(css: str, prefix: str, factor: float, floor: float) -> str:
    def one(selector: str, body: str):
        if not selector or selector.startswith("@"):
            return ""
        if re.search(r"(^|,)\s*(html|:root|body)\b", selector):
            return ""
        fm = re.search(r"font-size\s*:\s*([^;}]+)", body)
        if not fm or "px" not in fm.group(1):
            return ""
        val = fm.group(1)
        nv = re.sub(
            r"(\d+(?:\.\d+)?)px",
            lambda m: ("%.1f" % max(floor, round(float(m.group(1)) * factor * 2) / 2)).rstrip("0").rstrip(".") + "px",
            val,
        )
        if nv == val:
            return ""
        return ", ".join(prefix + " " + p.strip() for p in selector.split(",") if p.strip()) + "{font-size:" + nv.strip() + "}"

    def flat(text: str) -> str:
        return "".join(one(m.group(1).strip(), m.group(2)) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", text))

    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    media = []

    def mrepl(m):
        inner = flat(m.group(2))
        if inner:
            media.append(re.sub(r"\s+", " ", m.group(1).strip()) + "{" + inner + "}")
        return ""

    head = re.sub(r"(@media[^{]+)\{((?:[^{}]|\{[^{}]*\})*)\}", mrepl, css)
    return flat(head) + "".join(media)


@lru_cache(maxsize=16)
def _subpage_font_css_cached(main_css: str) -> str:
    lg = _scale_font_rules(main_css, "html.font-lg", 1.15, 12.0)
    xl = _scale_font_rules(main_css, "html.font-xl", 1.30, 14.0)
    return (
        "html.font-lg body{font-size:17.5px;line-height:1.6}"
        "html.font-xl body{font-size:19.5px;line-height:1.62}"
        + lg + xl
        + "html.font-lg .btn{min-height:50px}html.font-xl .btn{min-height:54px}"
    )


def apply_subpage_theme(src: str, family: str) -> str:
    """하위 정적 페이지 <head>의 v20-dark 블록을 화면 취향(배경·포인트·글자 크기) 부트스트랩으로 교체(멱등).
    기존 다크 스타일 규칙은 base 로 보존하고 hp-theme-ext 확장만 덧붙인다."""
    m = SUBPAGE_THEME_RE.search(src)
    if not m:
        return src
    style = SUBPAGE_THEME_EXT_RE.sub("", m.group(2))
    ext = _subpage_theme_ext_css(family)
    style = style.replace("</style>", ext + "</style>", 1)
    new_block = "<!-- v20-dark:start -->\n" + SUBPAGE_THEME_SCRIPT + "\n" + style + "\n<!-- v20-dark:end -->"
    src = src[:m.start()] + new_block + src[m.end():]
    # 글자 크기(lg/xl) 자동 확대 블록 — 페이지 자체 <style>(다크/테마 블록 제외)의 px 글자 크기를 배율 확대
    src = SUBPAGE_FONT_BLOCK_RE.sub("", src)
    main_css = _subpage_main_css(src)
    font_css = _subpage_font_css_cached(main_css) if main_css else ""
    if font_css and "</head>" in src:
        block = ("<!-- hp-subpage-font:start -->\n<style id=\"hp-subpage-font\">\n"
                 + font_css + "\n</style>\n<!-- hp-subpage-font:end -->\n")
        src = src.replace("</head>", block + "</head>", 1)
    return src


def subpage_theme_targets(root: Path) -> list[tuple[Path, str]]:
    out = [(root / "all" / "index.html", "p"), (root / "p" / "index.html", "p"),
           (root / "guide" / "index.html", "guide")]
    out += [(f, "p") for f in sorted((root / "p").glob("*.html")) if f.name != "index.html"]
    out += [(f, "guide") for f in sorted((root / "guide").glob("*.html")) if f.name != "index.html"]
    return [(f, fam) for f, fam in out if f.is_file()]


def compute_subpage_theme_updates(root: Path) -> dict[Path, str]:
    updates: dict[Path, str] = {}
    for f, fam in subpage_theme_targets(root):
        src = f.read_text(encoding="utf-8")
        new = apply_subpage_theme(src, fam)
        if new != src:
            updates[f] = new
    return updates


def count_guide_detail_links(texts) -> int:
    return sum(len(DETAIL_LINK_RE.findall(t)) for t in texts)


V4_INDEX_MARKER = 'name="generator" content="altteulmarket-v40"'


def is_v4_index(html_text: str) -> bool:
    """v4.0 알뜰마켓 홈(정적 앱)인지 판별.
    v4 홈은 work/altteulmarket-prod-v40/src/build.py 가 조립하며, 이 빌더는 index.html·sitemap.xml·
    옛 홈 전용 검사를 건너뛰고 /p/·/guide/·/vs/·/drops/·en·zh 등 나머지 페이지만 갱신한다."""
    return V4_INDEX_MARKER in html_text


REDIRECT_INDEX_MARKER = 'name="generator" content="altteulmarket-redirect"'


def is_redirect_index(html_text: str) -> bool:
    """하루픽(harupick.github.io) → 알뜰마켓(altteulmarket.github.io) 자동 리다이렉트 페이지 판별.
    2026-12-30 도메인 이전: harupick.github.io 루트 index.html 은 새 주소로 즉시 보내는
    리다이렉트 페이지만 둔다. 이 빌더는 리다이렉트 index.html·sitemap.xml·옛 홈 전용 검사를
    건너뛰어(자정 자동 롤오버가 리다이렉트를 덮지 않게) 나머지 데이터·하위 페이지만 갱신한다.
    (img/·icons/·data.js·robots.txt 등 하위 자산은 그대로 유지해 404 를 막는다.)"""
    return REDIRECT_INDEX_MARKER in html_text


def build(root: Path = ROOT, check: bool = False) -> int:
    data = load_data(root)
    DATA_PATH = root / "data" / "products.json"
    raw_before = DATA_PATH.read_text(encoding="utf-8")
    data = sync_counts(data)
    sync_product_codes(root, data)
    synced_text = canonical_json(data)

    index_path = root / "index.html"
    index_before = index_path.read_text(encoding="utf-8")
    trends = price_trends(load_price_history(root))
    top10_ids = pick_top10(data, trends)
    bundle = compute_asset_bundle()
    v4 = is_v4_index(index_before) or is_redirect_index(index_before)
    index_after = index_before if v4 else render_index(index_before, data, root, bundle=bundle)

    codes_path = root / "data" / "product-codes.json"
    codes_before = codes_path.read_text(encoding="utf-8") if codes_path.exists() else ""
    codes_after = canonical_json(product_codes_obj(data))

    sitemap_path = root / "sitemap.xml"
    sitemap_before = sitemap_path.read_text(encoding="utf-8") if sitemap_path.exists() else ""
    sitemap_after = sitemap_before if v4 else render_sitemap(data, root)

    guide_updates = compute_guide_updates(data, root)
    detail_updates = compute_detail_updates(data, root)
    catalog_updates = compute_catalog_updates(data, root)
    extra_updates = compute_extra_page_updates(data, root)
    asset_updates, stale_assets = compute_asset_updates(root, bundle)

    changed: list[str] = []
    if raw_before != synced_text:
        changed.append("data/products.json (counts sync)")
        if not check:
            DATA_PATH.write_text(synced_text, encoding="utf-8")
    if codes_before != codes_after:
        changed.append("data/product-codes.json")
        if not check:
            codes_path.write_text(codes_after, encoding="utf-8")
    if index_before != index_after:
        changed.append("index.html")
        if not check:
            index_path.write_text(index_after, encoding="utf-8")
    if sitemap_before != sitemap_after:
        changed.append("sitemap.xml")
        if not check:
            sitemap_path.write_text(sitemap_after, encoding="utf-8")
    for f in list(guide_updates) + list(detail_updates) + list(catalog_updates) + list(extra_updates):
        new = (guide_updates.get(f) or detail_updates.get(f) or catalog_updates.get(f)
               or extra_updates.get(f))
        changed.append(str(f.relative_to(root)))
        if not check:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(new, encoding="utf-8")
    for f, b in asset_updates.items():
        changed.append(f"assets/{f.name}")
        if not check:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)
    for f in stale_assets:
        changed.append(f"assets/{f.name} (stale)")
        if not check:
            try:
                f.unlink()
            except OSError:
                pass
    # v26.9: 하위 정적 페이지 공통 화면 취향 부트스트랩(배경·포인트·글자 크기) — 위 갱신 결과를 읽어 멱등 주입
    for f, new in compute_subpage_theme_updates(root).items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")

    # v27.0: /p/ 60종 상세 + /p/index.html — data/products.json 최신 값으로 전수 동기화(멱등)
    for f, new in compute_p_data_sync_updates(data, root).items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")

    # v26.15: /drops/ 오늘 내린 상품 + /vs/ 오늘의 맞대결 카드 — price-history·hero_pool 최신값으로 동기화(멱등)
    for f, new in list(compute_drops_page_updates(data, root).items()) + list(compute_vs_index_updates(data, root).items()):
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")

    # v26.13: GA4 affiliate_click 위임 스니펫 — 앞선 갱신이 끝난 파일을 다시 읽어 /p/·/vs/·/guide/·en·zh 138장에 주입(멱등)
    for f, new in compute_aff_track_updates(root).items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")

    counts = compute_counts(data)
    detail = detail_ids(root, data)
    tossn = len(toss_products(data))
    pass_tagged = sum(1 for p in data["products"] if p.get("passTags"))
    sit_tagged = sum(1 for p in data["products"] if p.get("situations"))
    guide_links = count_guide_detail_links(
        [f.read_text(encoding="utf-8") for f in sorted((root / "guide").glob("*.html"))]
    )
    issues = [] if v4 else (slim_check_issues(root, data, top10_ids, bundle) if not check or not changed else [])
    summary = (
        f"cards={counts['total']} (products={counts['products']}, info={counts['info']}), "
        f"categories={counts['categories']}, detail_links_home={len(detail)}, "
        f"detail_links_guide={guide_links}, toss_links={tossn}, "
        f"pass_tagged={pass_tagged}, sit_tagged={sit_tagged}, updatedAt={data.get('updatedAt')}"
    )
    if check:
        if changed or issues:
            print("OUT OF SYNC: " + summary)
            for c in changed:
                print("  - " + c)
            for i in issues:
                print("  ! " + i)
            print("run: python3 scripts/build.py")
            return 1
        print("IN SYNC: " + summary)
        return 0
    if issues:
        print("slim check failed after build: " + summary)
        for i in issues:
            print("  ! " + i)
        return 2
    if changed:
        print("built: " + summary)
        for c in changed:
            print("  updated " + c)
    else:
        print("no changes: " + summary)
    return 0


def build_incremental(root: Path = ROOT, full: bool = False) -> int:
    """증분 빌드: 바뀐 상품의 /p/{id}.html · 바뀐 카테고리 선반 · 바뀐 카테고리 JSON 만 재생성.

    - .build-cache/build-manifest.json : 상품별 해시 + 카테고리 선반 지문 + 상세링크 맵 해시
    - .build-cache/shelves/{cat}.html  : 카테고리 선반 HTML 캐시 (지문이 같으면 재사용)
    - 매니페스트가 없거나 --full 이면 전체 재빌드(부트스트랩) 후 매니페스트 생성.
    - --check 는 기존 전체 비교 build(root, check=True) 를 그대로 사용한다(무결성 우선).
    """
    t0 = time.perf_counter()
    manifest = None if full else load_manifest(root)
    data = load_data(root)
    DATA_PATH = root / "data" / "products.json"
    raw_before = DATA_PATH.read_text(encoding="utf-8")
    raw_sha = hashlib.sha256(raw_before.encode("utf-8")).hexdigest()
    # v26.5 속도: 직전 빌드가 쓴 products.json 그대로이고 counts·code 변화가 없으면
    # canonical_json(1.9MB 들여쓰기 덤프 ≈ 0.17초)을 건너뛴다 — 결과 텍스트는 100% 동일.
    prev_counts = data.get("counts")
    data = sync_counts(data)
    codes_before_sync = [p.get("code") for p in data["products"]]
    sync_product_codes(root, data)
    codes_changed = any(p.get("code") != c for p, c in zip(data["products"], codes_before_sync))
    if (manifest and manifest.get("products_json_sha") == raw_sha
            and not codes_changed and prev_counts == data.get("counts")):
        synced_text = raw_before
    else:
        synced_text = canonical_json(data)

    bootstrap = manifest is None
    prev_products = (manifest or {}).get("products") or {}
    new_hashes = {p["id"]: product_hash(p) for p in data["products"] + data["info"]}
    added_ids = sorted(set(new_hashes) - set(prev_products))
    removed_ids = sorted(set(prev_products) - set(new_hashes))
    changed_ids = sorted(i for i in new_hashes if prev_products.get(i) != new_hashes[i])
    changed_set = set(changed_ids)
    by_id = {p["id"]: p for p in data["products"]}

    changed: list[str] = []
    if raw_before != synced_text:
        changed.append("data/products.json (counts sync)")
        DATA_PATH.write_text(synced_text, encoding="utf-8")
    codes_path = root / "data" / "product-codes.json"
    codes_before = codes_path.read_text(encoding="utf-8") if codes_path.exists() else ""
    codes_after = canonical_json(product_codes_obj(data))
    if codes_before != codes_after:
        changed.append("data/product-codes.json")
        codes_path.write_text(codes_after, encoding="utf-8")

    p_ids = p_page_ids(root)
    detail_set = detail_ids(root, data, p_ids)
    index_path = root / "index.html"
    index_before = index_path.read_text(encoding="utf-8")
    trends = price_trends(load_price_history(root))
    top10_ids = pick_top10(data, trends)
    bundle = compute_asset_bundle()
    v4 = is_v4_index(index_before) or is_redirect_index(index_before)
    index_after = index_before if v4 else render_index(index_before, data, root, bundle=bundle)
    if index_before != index_after:
        changed.append("index.html")
        index_path.write_text(index_after, encoding="utf-8")
    asset_updates, stale_assets = compute_asset_updates(root, bundle)
    for f, b in asset_updates.items():
        changed.append(f"assets/{f.name}")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
    for f in stale_assets:
        changed.append(f"assets/{f.name} (stale)")
        try:
            f.unlink()
        except OSError:
            pass

    sitemap_path = root / "sitemap.xml"
    sitemap_before = sitemap_path.read_text(encoding="utf-8") if sitemap_path.exists() else ""
    sitemap_after = sitemap_before if v4 else render_sitemap(data, root, p_ids=p_ids)
    if sitemap_before != sitemap_after:
        changed.append("sitemap.xml")
        sitemap_path.write_text(sitemap_after, encoding="utf-8")

    dmap_hash = detail_link_map_hash(data, root, p_ids=p_ids)
    if bootstrap or (manifest or {}).get("detail_map_hash") != dmap_hash:
        guide_updates = compute_guide_updates(data, root)
    else:
        guide_updates = {}
    for f, new in guide_updates.items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    if bootstrap:
        detail_updates = compute_detail_updates(data, root, only_ids=None)
        p_scanned = len(p_ids)
    else:
        p_targets = {pid for pid in changed_set if pid in by_id and by_id[pid].get("detailPage")}
        detail_updates = compute_detail_updates(data, root, only_ids=p_targets)
        p_scanned = len(p_targets)
    for f, new in detail_updates.items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    if bootstrap or removed_ids:
        catalog_updates = compute_catalog_updates(data, root)
    else:
        changed_cats = set()
        for pid in changed_ids:
            p = by_id.get(pid)
            if p is not None:
                changed_cats.add(p["cat"])
        catalog_updates = compute_catalog_updates(data, root, changed_ids=changed_set, changed_cats=changed_cats)
    for f, new in catalog_updates.items():
        changed.append(str(f.relative_to(root)))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(new, encoding="utf-8")

    extra_updates = compute_extra_page_updates(data, root)
    for f, new in extra_updates.items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")
    # v26.9: 하위 정적 페이지 공통 화면 취향 부트스트랩 — 테마/글자 크기 규칙 변경도 증분 빌드마다 반영
    for f, new in compute_subpage_theme_updates(root).items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    # v27.0: /p/ 60종 상세 + /p/index.html — data/products.json 최신 값으로 전수 동기화(멱등)
    for f, new in compute_p_data_sync_updates(data, root).items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    # v26.15: /drops/ 오늘 내린 상품 + /vs/ 오늘의 맞대결 카드 — price-history·hero_pool 최신값으로 동기화(멱등)
    for f, new in list(compute_drops_page_updates(data, root).items()) + list(compute_vs_index_updates(data, root).items()):
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    # v26.13: GA4 affiliate_click 위임 스니펫 — 앞선 갱신이 끝난 파일을 다시 읽어 138장에 주입(멱등)
    for f, new in compute_aff_track_updates(root).items():
        changed.append(str(f.relative_to(root)))
        f.write_text(new, encoding="utf-8")

    save_manifest(root, {
        "version": MANIFEST_VERSION,
        "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "updatedAt": data.get("updatedAt"),
        "products": new_hashes,
        "detail_map_hash": dmap_hash,
        "assets": {"css": bundle["css_name"], "js": bundle["js_name"]},
        "products_json_sha": raw_sha if raw_before == synced_text else hashlib.sha256(synced_text.encode("utf-8")).hexdigest(),
        "today": kst_today()["label"],
        "fast_inputs": fast_inputs_fingerprint(root),
    })

    issues = [] if v4 else slim_check_issues(root, data, top10_ids, bundle)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    counts = compute_counts(data)
    detail = detail_set
    summary = (
        f"cards={counts['total']} (products={counts['products']}, info={counts['info']}), "
        f"categories={counts['categories']}, detail_links_home={len(detail)}, updatedAt={data.get('updatedAt')}"
    )
    mode = "full" if bootstrap else "incremental"
    print(f"built({mode}): " + summary)
    print(
        f"  changed_ids={len(changed_ids)} (added {len(added_ids)}, removed {len(removed_ids)}) · "
        f"p_pages={p_scanned} (updated {len(detail_updates)}) · guide_files={len(guide_updates)} · "
        f"catalog_files={len(catalog_updates)} · assets={len(asset_updates)} · {elapsed_ms:.0f} ms"
    )
    printed = set()
    for c in changed:
        if c not in printed:
            print("  updated " + c)
            printed.add(c)
    if not changed:
        print("no changes")
    if issues:
        print("slim check failed after build:")
        for i in issues:
            print("  ! " + i)
        return 2
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="알뜰마켓 정적 사이트 빌더 (data/products.json → index.html·sitemap.xml·guide 링크·카탈로그 분할)")
    ap.add_argument("--check", action="store_true", help="전체 재생성 결과와 현재 파일이 다르면 exit 1 (증분 캐시 무시)")
    ap.add_argument("--full", action="store_true", help="증분 캐시를 무시하고 전체 재빌드")
    ap.add_argument("--fast", action="store_true",
                    help="v26.5 초고속: 입력 지문 동일 → 자산만 확인(변경 없으면 즉시 종료 · CSS/JS 만 바뀌면 assets-only) · 아니면 증분 빌드")
    ap.add_argument("--assets-only", action="store_true",
                    help="v26.5: scripts/assets/* 만 바꿨을 때 해시 자산·이력·index.html 링크만 갱신(데이터 재파싱 0)")
    args = ap.parse_args(argv)
    try:
        if args.check:
            return build(ROOT, check=True)
        if args.assets_only:
            return build_assets_only(ROOT)
        if args.fast:
            return build_fast(ROOT)
        return build_incremental(ROOT, full=args.full)
    except BuildError as e:
        print(f"build error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
