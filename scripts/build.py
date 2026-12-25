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
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://harupick.github.io"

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
MANIFEST_VERSION = 1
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
            spans = "".join(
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


def render_shelf_section(i: int, cat: dict, items: list[dict], cats: dict, dcounts: dict,
                         detail: set[str], trends: dict) -> str:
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
        lines.append('        <summary><span class="sg-k">고르는 기준</span><span class="sg-t">이 카테고리 고르는 기준 3줄</span></summary>')
        lines.append("        <ol>")
        for g in guide:
            lines.append(f"          <li>{esc_text(g)}</li>")
        lines.append("        </ol>")
        lines.append("      </details>")
    lines.append("")
    lines.append(f'      <div class="{grid_cls}">')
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
            "쿠팡 파트너스·토스쇼핑 쉐어링크 활동으로 링크 구매 시 일정액의 수수료를 제공받습니다.</p>"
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


def render_index(html: str, data: dict, root: Path, shelf_cache: dict | None = None, jsonld: str | None = None) -> str:
    counts = compute_counts(data)
    dcounts = category_counts(data)
    trends = price_trends(load_price_history(root))

    html = replace_block(html, "JSONLD", render_jsonld(data) if jsonld is None else jsonld)
    html = replace_block(html, "PRODUCTS", render_shelves(data, root, trends, cache=shelf_cache))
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
    index_after = render_index(index_before, data, root)

    sitemap_path = root / "sitemap.xml"
    sitemap_before = sitemap_path.read_text(encoding="utf-8") if sitemap_path.exists() else ""
    sitemap_after = render_sitemap(data, root)

    guide_updates = compute_guide_updates(data, root)
    detail_updates = compute_detail_updates(data, root)
    catalog_updates = compute_catalog_updates(data, root)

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
    for f, new in guide_updates.items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")
    for f, new in detail_updates.items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.write_text(new, encoding="utf-8")
    for f, new in catalog_updates.items():
        changed.append(str(f.relative_to(root)))
        if not check:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(new, encoding="utf-8")

    counts = compute_counts(data)
    detail = detail_ids(root, data)
    tossn = len(toss_products(data))
    pass_tagged = sum(1 for p in data["products"] if p.get("passTags"))
    sit_tagged = sum(1 for p in data["products"] if p.get("situations"))
    guide_links = count_guide_detail_links(
        [f.read_text(encoding="utf-8") for f in sorted((root / "guide").glob("*.html"))]
    )
    summary = (
        f"cards={counts['total']} (products={counts['products']}, info={counts['info']}), "
        f"categories={counts['categories']}, detail_links_home={len(detail)}, "
        f"detail_links_guide={guide_links}, toss_links={tossn}, "
        f"pass_tagged={pass_tagged}, sit_tagged={sit_tagged}, updatedAt={data.get('updatedAt')}"
    )
    if check:
        if changed:
            print("OUT OF SYNC: " + summary)
            for c in changed:
                print("  - " + c)
            print("run: python3 scripts/build.py")
            return 1
        print("IN SYNC: " + summary)
        return 0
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
    shelf_cache = {
        "dir": root / CACHE_DIRNAME / "shelves",
        "old": (manifest or {}).get("shelves") or {},
        "full": bootstrap,
        "hashes": new_hashes,
        "detail": detail_set,
    }
    jsonld_path = root / CACHE_DIRNAME / "jsonld.html"
    jsonld = None
    if (not bootstrap) and not changed_ids and jsonld_path.is_file():
        jsonld = jsonld_path.read_text(encoding="utf-8")   # 상품 변경 0 → JSON-LD 재사용
    index_after = render_index(index_before, data, root, shelf_cache=shelf_cache, jsonld=jsonld)
    if jsonld is None:
        jsonld_path.parent.mkdir(parents=True, exist_ok=True)
        jsonld_path.write_text(render_jsonld(data), encoding="utf-8")
    if index_before != index_after:
        changed.append("index.html")
        index_path.write_text(index_after, encoding="utf-8")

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
        "shelves": shelf_cache.get("fingerprints") or {},
        "detail_map_hash": dmap_hash,
    })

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
        f"shelves dirty={len(shelf_cache.get('dirty', []))}/{len(data['categories'])} "
        f"(reused {len(shelf_cache.get('reused', []))}) · p_pages={p_scanned} (updated {len(detail_updates)}) · "
        f"guide_files={len(guide_updates)} · catalog_files={len(catalog_updates)} · {elapsed_ms:.0f} ms"
    )
    for c in changed:
        print("  updated " + c)
    if not changed:
        print("no changes")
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
