#!/usr/bin/env python3
"""하루픽 정적 사이트 빌더 (Python 3 표준 라이브러리만 사용).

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
    "name": "하루픽",
    "alternateName": "하루픽 셀렉트샵",
    "description": "원룸·자취 가성비 가전과 생활용품을 가격·리뷰·스펙·단점·전기세 기준으로 비교한 셀렉트샵·비교 노트",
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
    for pid in ids:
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


def render_card(p: dict, cats: dict, dcounts: dict, detail: set[str], trends: dict) -> str:
    kind = p.get("kind", "ad")
    cid = p["id"]
    attrs = []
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
    out.append("        </div>")
    out.append('        <div class="p-info">')
    out.append(
        f'        <div class="p-top"><span class="p-cat">{esc_text(cats.get(p["cat"], p.get("catLabel", "")))}</span>'
        f'<button class="quick-view" type="button" data-open="{esc_attr(cid)}">빠른 보기 →</button></div>'
    )
    out.append(f'        <h3 class="p-title">{esc_text(p["name"])}</h3>')
    price_cls = ("p-price " + p["priceClass"]) if p.get("priceClass") else "p-price"
    out.append(f'        <div class="p-price-row"><span class="{esc_attr(price_cls)}">{esc_text(p.get("priceText") or "")}</span></div>')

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
            out.append(f'        <p class="p-con">{esc_text(p["con"])}</p>')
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
                         detail: set[str], trends: dict, info_fallback: list[dict] | None = None) -> str:
    """카테고리 선반 1개 HTML (기존 render_shelves 루프 본문 그대로)."""
    cid = cat["id"]
    grid_cls = "p-grid doc" if cid == "info" else "p-grid shop"
    lines = []
    lines.append(f'    <!-- Shelf {cat.get("num") or i + 1}: {cat["label"]} -->')
    lines.append(f'    <section class="shelf" data-shelf="{esc_attr(cid)}">')
    lines.append('      <div class="shelf-head">')
    lines.append("        <div>")
    lines.append(
        f'          <div class="shelf-title-row"><span class="shelf-num">{esc_text(cat.get("num") or f"{i + 1:02d}")}</span><h2>{esc_text(cat["label"])}</h2></div>'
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
        f'        <button class="more-btn" type="button" data-more="{esc_attr(cid)}">전체 {dcounts.get(cid, 0)} →</button>'
    )
    lines.append("      </div>")
    guide = cat.get("guide") or []
    if guide:
        lines.append('      <details class="shelf-guide">')
        lines.append('        <summary><span class="sg-k">고르는 기준</span><span class="sg-sep" aria-hidden="true"> · </span><span class="sg-t">이 카테고리에서 꼭 볼 3가지</span></summary>')
        lines.append("        <ol>")
        for g in guide:
            lines.append(f"          <li>{esc_text(g)}</li>")
        lines.append("        </ol>")
        lines.append("      </details>")
    lines.append("")
    lines.append(f'      <div class="{grid_cls}">')
    if cid == "info" and not items and info_fallback:
        lines.append(render_info_fallback(info_fallback, cats))
    for p in items:
        lines.append(render_card(p, cats, dcounts, detail, trends))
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
        "own": dcounts.get(cat["id"], 0),
        "rel": rel_counts,
        "items": [(hashes or {}).get(p["id"]) or product_hash(p) for p in items],
        "detail": [p["id"] in detail for p in items],
        "trends": [trends.get(p["id"]) for p in items],
    }
    return _sha(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def slim_base_score(p: dict, trends: dict):
    """v24 정적 TOP 10 — 런타임 JS top10BaseScore(리뷰 log10×10 + 할인 가산 + 토스 가산, 슬롯 지터 제외)의 파이썬 동일식."""
    rev = p.get("reviews")
    if not isinstance(rev, (int, float)) or isinstance(rev, bool) or rev < SLIM_TOP10_MIN_REVIEWS:
        return None
    score = math.log10(max(rev, 1)) * 10.0
    delta = trends.get(p["id"])
    if delta and delta < 0:
        prev = (p.get("price") or 0) - delta
        rate = (-delta) / prev * 100.0 if prev else 0.0
        score += 4 + rate * 0.6
    if toss_active(p):
        score += 2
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
    """v24 초경량 선반: 18개 카테고리 메타(선반 헤드·고르는 기준·개수) + 정적 카드 TOP 10장만.
    나머지 카드는 data/categories/{cat}.json 샤드에서 slim_catalog_inject.js 가 즉시 렌더한다."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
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
                                           info_fallback=(data.get("info") if cat["id"] == "info" else None)))
    lines.append("  </div>")
    return "\n".join(lines)


def render_shelves(data: dict, root: Path, trends: dict, cache: dict | None = None) -> str:
    """cache 가 주어지면 지문이 같고 캐시 파일이 있는 카테고리 선반은 재렌더 없이 재사용(증분)."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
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
                section = render_shelf_section(i, cat, items, cats, dcounts, detail, trends)
                cache.setdefault("dirty", []).append(cid)
                cache["dir"].mkdir(parents=True, exist_ok=True)
                cache_file.write_text(section, encoding="utf-8")
        else:
            section = render_shelf_section(i, cat, items, cats, dcounts, detail, trends)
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
                    "availability": "https://schema.org/InStock",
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
                "name": f"하루픽 검증 상품 {counts['products']}종",
                "numberOfItems": counts["products"],
                "itemListOrder": "https://schema.org/ItemListOrderAscending",
                "itemListElement": items,
            },
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#articles",
                "name": f"하루픽 절약·경제 정보 글 {counts['info']}편",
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
                    "availability": "https://schema.org/InStock",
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
                "name": f"하루픽 베스트 상품 TOP {len(items)} (전체 {counts['products']}종)",
                "numberOfItems": len(items),
                "itemListOrder": "https://schema.org/ItemListOrderAscending",
                "itemListElement": items,
            },
            {
                "@type": "ItemList",
                "@id": f"{SITE}/#articles",
                "name": f"하루픽 절약·경제 정보 글 {counts['info']}편",
                "numberOfItems": counts["info"],
                "itemListElement": articles,
            },
        ],
    }
    body = json.dumps(graph, ensure_ascii=False, indent=2)
    return f'<script type="application/ld+json">\n{body}\n</script>'


def slim_meta_obj(data: dict, root: Path, trends: dict, top10_ids: list[str]) -> dict:
    """#hpSlimMeta — 클라이언트 렌더러가 쓰는 작은 메타(개수·라벨·추세·상세 id·TOP10·맞대결 쌍 카테고리)."""
    cats = {c["id"]: c["label"] for c in data["categories"]}
    by_id = {p["id"]: p for p in data["products"]}
    pcat: dict[str, str] = {}
    for pair in hero_pool(data):
        for pid in (pair["a"], pair["b"]):
            if pid in by_id:
                pcat[pid] = by_id[pid]["cat"]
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
        "trends": {k: v for k, v in trends.items() if v},
        "detail": sorted(detail_ids(root, data)),
        "top10": top10_ids,
        "pcat": pcat,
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


def compute_asset_updates(root: Path, bundle: dict) -> tuple[dict[Path, bytes], list[Path]]:
    """새 해시 자산 파일(내용이 다를 때만) + 지워야 할 구버전 assets/app.* 파일."""
    adir = root / ASSET_DIRNAME
    updates: dict[Path, bytes] = {}
    for name, b in ((bundle["css_name"], bundle["css_bytes"]), (bundle["js_name"], bundle["js_bytes"])):
        f = adir / name
        if not f.is_file() or f.read_bytes() != b:
            updates[f] = b
    keep = {bundle["css_name"], bundle["js_name"]}
    stale = sorted(f for f in adir.glob("app.*.*") if f.name not in keep) if adir.is_dir() else []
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
        "‘순수 정보’ 표시 글에는 제휴 링크가 없으며, ‘광고’ 표시 상품만 제휴 링크가 포함됩니다. 가격·재고·배송 조건은 변동될 수 있으니 링크에서 최종 확인해 주세요. "
        f"(최근 업데이트: {esc_text(date)})</p>\n"
        "    </div>"
    )
    return top, footer


def render_meta(data: dict) -> tuple[str, str]:
    counts = compute_counts(data)
    copy = data.get("copy") or {}
    md = (copy.get("metaDescription") or "").format(**counts)
    og = (copy.get("ogDescription") or "").format(**counts)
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
    "cleaning": "청소·세탁 대표,", "winter": "겨울 계절가전,", "kitchen": "주방·식기 대표,",
    "digital": "디지털 주변기기,", "desk": "책상 위 아이템,", "living": "욕실·수납 대표,",
    "interior": "방 분위기 아이템,", "outdoor": "차량·캠핑 장비,", "fashion": "방한·패션잡화,",
    "daily": "생필품 대표,", "food": "식품 장보기,", "health": "건강·홈케어 대표,",
    "appliance": "생활가전 대표,", "beauty": "뷰티·헤어 대표,", "pet": "반려동물 대표,",
    "stationery": "문구·오피스 대표,", "sports": "스포츠·홈트 대표,",
}
HERO_NOUNS = sorted([
    "전기요", "전기방석", "전기장판", "탄소매트", "온수매트", "석영관 히터", "컨벡션 히터", "온풍기",
    "라디에이터", "히터", "가습기", "공기청정기", "제습기", "유선 청소기", "무선 청소기", "로봇청소기",
    "핸디형 무선 청소기", "스팀다리미", "빨래건조대", "전자레인지", "에어프라이어", "전기포트",
    "전기밥솥", "밥솥", "프라이팬", "냄비", "텀블러", "캡슐커피", "라면", "즉석밥", "생수", "우유",
    "보조배터리", "세탁세제", "섬유유연제", "샴푸", "화장지", "물티슈", "키친타월", "핫팩", "양말",
    "수건", "배변패드", "마우스", "키보드", "모니터암", "모니터 조명", "충전기", "볼펜", "도마",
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
    raw = p.get("con") or ""
    con = re.sub(r"^단점:\s*", "", raw)
    con = con.split("· 패스:")[0].strip()
    return con or "단점 정보 없음"


def hero_spec_text(p: dict) -> str:
    u = (p.get("unitPrice") or "").strip()
    if u:
        return re.sub(r"\s*\([^)]*\)\s*$", "", u)
    meta = p.get("meta") or ""
    parts = [x.strip() for x in re.split(r"\s+·\s+", meta) if x.strip()]
    parts = [x for x in parts if not re.match(r"^리뷰\s", x) and not re.match(r"^\d+/\d+\s*기준$", x)
             and "가격 변동" not in x and "로켓배송" not in x]
    return " · ".join(parts[:3]) or "—"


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
    for _sc, cat, g, a, b in selected:
        noun = g.replace("·", " ").strip()
        shortA, shortB = hero_short_name(a), hero_short_name(b)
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
            "tags": [noun, noun],
            "lead": lead,
            "fitA": hero_fit_phrase(a.get("fit") or ""),
            "fitB": hero_fit_phrase(b.get("fit") or ""),
        })
    if pool:
        idx = kst_today()["dayNum"] % len(pool)
        pool = pool[-idx:] + pool[:-idx] if idx else pool
    return pool


def kst_today() -> dict:
    """KST 오늘 날짜/일련번호 — hero_pool JS(kstToday) 와 같은 계산."""
    kst_now = time.gmtime(time.time() + 9 * 3600)
    y, mo, d = kst_now.tm_year, kst_now.tm_mon, kst_now.tm_mday
    import datetime
    day_num = (datetime.date(y, mo, d) - datetime.date(1970, 1, 1)).days
    return {"iso": f"{y:04d}-{mo:02d}-{d:02d}", "dayNum": day_num}


_HERO_CHECK_SVG = ('<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                   'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>')
_HERO_MINUS_SVG = ('<svg class="pill-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                   'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/></svg>')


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
    wp_a, wp_b = (" hd-win" if pa_n < pb_n else ""), (" hd-win" if pb_n < pa_n else "")
    wr_a, wr_b = (" hd-win" if ra_n > rb_n else ""), (" hd-win" if rb_n > ra_n else "")
    wp_a_tag = '<span class="hd-win-tag">우세</span>' if pa_n < pb_n else ""
    wp_b_tag = '<span class="hd-win-tag">우세</span>' if pb_n < pa_n else ""
    wr_a_tag = '<span class="hd-win-tag">우세</span>' if ra_n > rb_n else ""
    wr_b_tag = '<span class="hd-win-tag">우세</span>' if rb_n > ra_n else ""
    con_a, con_b = esc_text(hero_con_text(a)), esc_text(hero_con_text(b))
    alt = f"{esc_attr(a.get('imgAlt') or a['name'])} vs {esc_attr(b.get('imgAlt') or b['name'])} 비교"
    kicker = esc_text(iso.replace("-", "."))
    lines = [
        f'        <article class="hero-slide is-today" data-hero-slide="0" data-hero-pair="{esc_attr(cmp_val)}" aria-roledescription="slide" aria-label="오늘의 맞대결">',
        '          <div class="hero-copy">',
        f'            <span class="hero-kicker">{kicker}</span>',
        f'            <h2>{esc_text(pair["head"])}<br><span class="hl">{la}</span> vs <span class="hl">{lb}</span></h2>',
        '            <div class="hero-pros" role="group" aria-label="이런 분께 딱!">',
        '              <span class="hero-pros-badge">이런 분께 딱!</span>',
        f'              <div class="hero-pros-row"><span class="hp-who">A · {la}</span><span class="hp-fit">{esc_text(pair["fitA"])}</span></div>',
        f'              <div class="hero-pros-row"><span class="hp-who">B · {lb}</span><span class="hp-fit">{esc_text(pair["fitB"])}</span></div>',
        '            </div>',
        '            <div class="hero-compare hero-diff" role="table" aria-label="핵심 차이 3줄 비교">',
        f'              <div class="hero-diff-row hd-head" role="row"><span class="hd-k" role="columnheader"></span><span class="hd-cell hd-a" role="columnheader">A · {esc_text(t[0])}</span><span class="hd-cell hd-b" role="columnheader">B · {esc_text(t[1])}</span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">가격</span><span class="hd-cell hd-a{wp_a}" role="cell"><strong>{esc_text(a["priceText"])}{wp_a_tag}</strong></span><span class="hd-cell hd-b{wp_b}" role="cell"><strong>{esc_text(b["priceText"])}{wp_b_tag}</strong></span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">리뷰</span><span class="hd-cell hd-a{wr_a}" role="cell"><strong>{rev_a}{wr_a_tag}</strong></span><span class="hd-cell hd-b{wr_b}" role="cell"><strong>{rev_b}{wr_b_tag}</strong></span></div>',
        f'              <div class="hero-diff-row" role="row"><span class="hd-k" role="rowheader">핵심 강점</span><span class="hd-cell hd-a" role="cell">{esc_text(hero_spec_text(a))}</span><span class="hd-cell hd-b" role="cell">{esc_text(hero_spec_text(b))}</span></div>',
        '            </div>',
        f'            <p class="hero-cons" role="note" aria-label="아쉬운 점" title="A · {con_a} / B · {con_b}"><span class="hc-k">아쉬운 점</span> <span class="hd-con">A · {con_a}</span> <span class="hd-con">B · {con_b}</span></p>',
        '            <div class="btn-row hero-btns">',
        f'              <button class="btn" type="button" data-open="{esc_attr(pair["a"])}">A 자세히 보기</button>',
        f'              <button class="btn" type="button" data-open="{esc_attr(pair["b"])}">B 자세히 보기</button>',
        f'              <button class="btn hero-save-all" type="button" data-hero-save="{esc_attr(cmp_val)}">둘 다 찜하기</button>',
        f'              <button class="btn" type="button" data-hero-cmp="{esc_attr(cmp_val)}" aria-label="오늘의 맞대결 비교표 열기">비교표</button>',
        '            </div>',
        '          </div>',
        '          <div class="hero-media">',
        f'            <img src="{esc_attr(a["img"])}" alt="{alt}">',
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
        out.append(f'      <button class="c-dot{" active" if i == 0 else ""}" type="button" role="tab" data-hero-go="{i}" aria-label="{aria}"{cur}></button>')
    if n > m:
        out.append(f'      <span class="hero-dots-more" aria-hidden="true">+{n - m}</span>')
    return "\n".join(out)


def render_top10_board(data: dict, top10_ids: list[str], trends: dict) -> str:
    """v25 CLS: 홈 베스트 TOP 10 보드 정적 선렌더(JS renderTop10 이 같은 10장으로 교체 → 높이 변동 0 · SEO 보강)."""
    by_id = {p["id"]: p for p in data["products"]}
    out = []
    for i, pid in enumerate(top10_ids):
        p = by_id.get(pid)
        if not p:
            continue
        title = esc_text(p["name"])
        price = esc_text(p.get("priceText") or "")
        rev = p.get("reviews")
        has_toss = bool(toss_active(p))
        detail = f"/p/{pid}.html" if p.get("detailPage") else None
        href = esc_attr(detail) if detail else "#"
        open_attr = "" if detail else f' data-open="{esc_attr(pid)}" role="button"'
        ev = []
        if isinstance(rev, int):
            ev.append(f'<span class="v12-rank-rev v12-rank-ev is-rev">리뷰 {rev:,}개</span>')
        if has_toss:
            ev.append('<span class="v12-rank-rev v12-rank-ev is-toss">쿠팡+토스</span>')
        aria = f"베스트 {i + 1}위 {p['name']} · {p.get('priceText') or ''} · 직전 10분 대비 변동 없음"
        out.append(
            f'<a class="v12-rank{" is-top" if i < 3 else ""}" data-rank="{i + 1}" data-top-id="{esc_attr(pid)}" '
            f'href="{href}"{open_attr} aria-label="{esc_attr(aria)}">'
            f'<span class="v12-rank-no">{i + 1}</span>'
            f'<span class="v12-rank-thumb"><img src="{esc_attr(p["img"])}" alt="{title}" width="720" height="450" loading="lazy"></span>'
            f'<span class="v12-rank-body"><span class="v12-rank-top"><span class="v12-rank-name">{title}</span>'
            f'<span class="v12-rank-delta is-same" aria-label="직전 10분 대비 변동 없음">—</span></span>'
            f'<span class="v12-rank-meta"><strong class="v12-rank-price">{price}</strong>{"".join(ev)}</span></span></a>'
        )
    return "\n".join(out)


def render_hero_blocks(html: str, data: dict) -> str:
    pool = hero_pool(data)
    info = kst_today()
    n = len(pool)
    payload = {"date": info["iso"], "dayNum": info["dayNum"], "count": n, "pairs": pool}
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


def render_index(html: str, data: dict, root: Path, shelf_cache: dict | None = None, jsonld: str | None = None,
                 bundle: dict | None = None) -> str:
    counts = compute_counts(data)
    dcounts = category_counts(data)
    trends = price_trends(load_price_history(root))
    top10_ids = pick_top10(data, trends)

    html = replace_block(html, "JSONLD", render_slim_jsonld(data, top10_ids) if jsonld is None else jsonld)
    html = replace_block(html, "PRODUCTS", render_slim_shelves(data, root, trends, top10_ids))
    if "<!-- BUILD:TOP10_START -->" in html:
        html = replace_block(html, "TOP10", render_top10_board(data, top10_ids, trends))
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
        return f"<!--BUILD:COUNT:{key}-->{counts[key]}<!--/BUILD:COUNT:{key}-->"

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
    # v24: #hpSlimMeta JSON + 해시 자산 링크
    metas = SLIM_META_RE.findall(html)
    if len(metas) != 1:
        raise BuildError(f"hpSlimMeta block must appear exactly once in index.html (found {len(metas)})")
    m = SLIM_META_RE.search(html)
    meta_json = render_slim_meta(data, root, trends, top10_ids)
    html = html[:m.start()] + m.group(1) + meta_json + m.group(3) + html[m.end():]
    html = apply_asset_links(html, bundle if bundle is not None else compute_asset_bundle())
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
    ]
    for f in sorted((root / "guide").glob("*.html")):
        if f.name == "index.html":
            continue
        entries.append(("monthly", "0.7", f"{SITE}/guide/{f.name}", ""))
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
        new = "".join(out)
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
DETAIL_CTA_PRIMARY_RE = re.compile(
    r'[ \t]*<a class="btn primary" href="(?P<link>[^"]+)" target="_blank" rel="sponsored noopener noreferrer">쿠팡에서 구매하기.*?</a>\n'
)


def detail_store_content(p: dict, indent: str) -> str:
    lines = [ln.strip() for ln in render_store_row(p).splitlines() if ln.strip()]
    return "\n".join(indent + ln for ln in lines)


def apply_detail_page(src: str, p: dict | None) -> str:
    toss = toss_active(p) if p else None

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
        "아래 링크는 쿠팡 파트너스 제휴 링크로, 구매 시 하루픽이 일정액의 수수료를 제공받습니다.",
        "아래 링크는 쿠팡 파트너스·토스쇼핑 쉐어링크 제휴 링크로, 구매 시 하루픽이 일정액의 수수료를 제공받습니다. 토스쇼핑 가격은 앱에서 확인할 수 있습니다.",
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
        new = apply_detail_page(src, by_id.get(f.stem))
        if new != src:
            updates[f] = new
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
def count_guide_detail_links(texts) -> int:
    return sum(len(DETAIL_LINK_RE.findall(t)) for t in texts)


def build(root: Path = ROOT, check: bool = False) -> int:
    data = load_data(root)
    DATA_PATH = root / "data" / "products.json"
    raw_before = DATA_PATH.read_text(encoding="utf-8")
    data = sync_counts(data)
    synced_text = canonical_json(data)

    index_path = root / "index.html"
    index_before = index_path.read_text(encoding="utf-8")
    trends = price_trends(load_price_history(root))
    top10_ids = pick_top10(data, trends)
    bundle = compute_asset_bundle()
    index_after = render_index(index_before, data, root, bundle=bundle)

    sitemap_path = root / "sitemap.xml"
    sitemap_before = sitemap_path.read_text(encoding="utf-8") if sitemap_path.exists() else ""
    sitemap_after = render_sitemap(data, root)

    guide_updates = compute_guide_updates(data, root)
    detail_updates = compute_detail_updates(data, root)
    catalog_updates = compute_catalog_updates(data, root)
    asset_updates, stale_assets = compute_asset_updates(root, bundle)

    changed: list[str] = []
    if raw_before != synced_text:
        changed.append("data/products.json (counts sync)")
        if not check:
            DATA_PATH.write_text(synced_text, encoding="utf-8")
    if index_before != index_after:
        changed.append("index.html")
        if not check:
            index_path.write_text(index_after, encoding="utf-8")
    if sitemap_before != sitemap_after:
        changed.append("sitemap.xml")
        if not check:
            sitemap_path.write_text(sitemap_after, encoding="utf-8")
    for f in list(guide_updates) + list(detail_updates) + list(catalog_updates):
        new = guide_updates.get(f) or detail_updates.get(f) or catalog_updates.get(f)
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

    counts = compute_counts(data)
    detail = detail_ids(root, data)
    tossn = len(toss_products(data))
    pass_tagged = sum(1 for p in data["products"] if p.get("passTags"))
    sit_tagged = sum(1 for p in data["products"] if p.get("situations"))
    guide_links = count_guide_detail_links(
        [f.read_text(encoding="utf-8") for f in sorted((root / "guide").glob("*.html"))]
    )
    issues = slim_check_issues(root, data, top10_ids, bundle) if not check or not changed else []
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
    data = load_data(root)
    DATA_PATH = root / "data" / "products.json"
    raw_before = DATA_PATH.read_text(encoding="utf-8")
    data = sync_counts(data)
    synced_text = canonical_json(data)

    manifest = None if full else load_manifest(root)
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

    p_ids = p_page_ids(root)
    detail_set = detail_ids(root, data, p_ids)
    index_path = root / "index.html"
    index_before = index_path.read_text(encoding="utf-8")
    trends = price_trends(load_price_history(root))
    top10_ids = pick_top10(data, trends)
    bundle = compute_asset_bundle()
    index_after = render_index(index_before, data, root, bundle=bundle)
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
    sitemap_after = render_sitemap(data, root, p_ids=p_ids)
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

    save_manifest(root, {
        "version": MANIFEST_VERSION,
        "savedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "updatedAt": data.get("updatedAt"),
        "products": new_hashes,
        "detail_map_hash": dmap_hash,
        "assets": {"css": bundle["css_name"], "js": bundle["js_name"]},
    })

    issues = slim_check_issues(root, data, top10_ids, bundle)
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
    ap = argparse.ArgumentParser(description="하루픽 정적 사이트 빌더 (data/products.json → index.html·sitemap.xml·guide 링크·카탈로그 분할)")
    ap.add_argument("--check", action="store_true", help="전체 재생성 결과와 현재 파일이 다르면 exit 1 (증분 캐시 무시)")
    ap.add_argument("--full", action="store_true", help="증분 캐시를 무시하고 전체 재빌드")
    args = ap.parse_args(argv)
    try:
        if args.check:
            return build(ROOT, check=True)
        return build_incremental(ROOT, full=args.full)
    except BuildError as e:
        print(f"build error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
