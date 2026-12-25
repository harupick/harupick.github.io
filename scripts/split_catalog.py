#!/usr/bin/env python3
"""split_catalog.py — 하루픽 카테고리별 JSON 분할기 (1,000~5,000종 대응)

단일 data/products.json (전체 상세) →
  · catalog-index.json       홈/검색/TOP 10/필터용 경량 요약 (최소 필드만)
  · categories/{cat}.json    카테고리별 전체 상세 (13개: 상품 카테고리 12 + info)

사용법:
  python3 split_catalog.py \
      --src work/perf-engine-20261225/input/products.json \
      --out work/perf-engine-20261225/catalog \
      --benchmark --report-dir work/perf-engine-20261225/reports

  --benchmark : 실제 120종 측정 + 1,000종·5,000종 합성 스케일 측정 → 리포트(md/json) 저장
  --check     : 분할 결과를 원본과 왕복 대조(필드·개수·순서) — 불일치 시 exit 1
"""
from __future__ import annotations

import argparse
import copy
import gzip
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCHEMA_INDEX = "harupick.catalog-index"
SCHEMA_CATEGORY = "harupick.category"
VERSION = 1

# catalog-index.json 각 항목 — "최소 필드만" (brief 지정 11개 + catLabel/kind)
INDEX_FIELDS = [
    "id", "title", "price", "reviews", "cat", "catLabel", "kind",
    "sit", "con", "coupangUrl", "tossUrl", "thumb", "checkedDate",
]


def index_item(p: dict) -> dict:
    """products.json 항목 → catalog-index.json 경량 요약 1건."""
    kind = p.get("kind", "ad")
    is_ad = kind == "ad"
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
        "tossUrl": C.toss_url_of(p) if is_ad else None,
        "thumb": p.get("imgUrl"),
        "checkedDate": p.get("updatedAt") if is_ad else None,
    }


def split_catalog(data: dict) -> tuple[dict, dict[str, dict]]:
    """products.json dict → (catalog-index dict, {cat_id: category dict}). 순수 함수(측정용)."""
    cats = data.get("categories") or []
    by_cat: dict[str, list[dict]] = {c["id"]: [] for c in cats}
    for it in data.get("products", []) + data.get("info", []):
        if it.get("cat") in by_cat:
            by_cat[it["cat"]].append(it)

    cat_meta = {
        c["id"]: {
            "id": c.get("id"), "label": c.get("label"), "num": c.get("num"),
            "sub": c.get("sub"), "rel": c.get("rel"), "guide": c.get("guide") or [],
            "count": c.get("count"),
        }
        for c in cats
    }

    index = {
        "schema": SCHEMA_INDEX,
        "version": VERSION,
        "site": data.get("site"),
        "updatedAt": data.get("updatedAt"),
        "counts": {
            "products": len(data.get("products", [])),
            "info": len(data.get("info", [])),
            "categories": len(cats),
        },
        "categories": [
            {"id": c["id"], "label": c.get("label"), "num": c.get("num"),
             "sub": c.get("sub"), "count": c.get("count")}
            for c in cats
        ],
        "items": [index_item(p) for p in data.get("products", [])]
                 + [index_item(p) for p in data.get("info", [])],
    }

    categories: dict[str, dict] = {}
    for c in cats:
        cid = c["id"]
        items = by_cat[cid]
        dates = [p.get("updatedAt") for p in items if C.valid_date(p.get("updatedAt"))]
        categories[cid] = {
            "schema": SCHEMA_CATEGORY,
            "version": VERSION,
            "site": data.get("site"),
            "updatedAt": max(dates) if dates else data.get("updatedAt"),
            "category": cat_meta[cid],
            "count": len(items),
            "order": [p["id"] for p in items],
            "items": items,
        }
    return index, categories


def write_split(index: dict, categories: dict[str, dict], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cat_dir = out_dir / "categories"
    cat_dir.mkdir(parents=True, exist_ok=True)
    files = {}

    p = out_dir / "catalog-index.json"
    p.write_text(C.canonical_json(index), encoding="utf-8")
    files["catalog-index.json"] = p.stat().st_size

    for cid, cat in categories.items():
        f = cat_dir / f"{cid}.json"
        f.write_text(C.canonical_json(cat), encoding="utf-8")
        files[f"categories/{cid}.json"] = f.stat().st_size
    return files


def gz_bytes(obj) -> int:
    raw = C.canonical_json(obj).encode("utf-8")
    return len(gzip.compress(raw, compresslevel=9))


def verify_roundtrip(data: dict, out_dir: Path) -> list[str]:
    errs: list[str] = []
    index = C.read_json(out_dir / "catalog-index.json")
    if not isinstance(index, dict):
        return ["catalog-index.json 읽기 실패"]
    src_items = data.get("products", []) + data.get("info", [])
    if len(index.get("items", [])) != len(src_items):
        errs.append(f"index item 수 불일치: {len(index.get('items', []))} != {len(src_items)}")
    by_id = {p["id"]: p for p in src_items}
    for it in index.get("items", []):
        if set(it.keys()) != set(INDEX_FIELDS):
            errs.append(f"index 필드 불일치: {it.get('id')} -> {sorted(it.keys())}")
            break
        src = by_id.get(it.get("id"))
        if not src:
            errs.append(f"index 에 없는 상품 id: {it.get('id')}")
            continue
        exp = index_item(src)
        if exp != it:
            errs.append(f"index 값 불일치: {it.get('id')}")
    # 카테고리별 왕복: 전체 상세가 원본과 완전히 같아야 한다
    rebuilt: dict[str, dict] = {}
    for c in data.get("categories", []):
        cid = c["id"]
        cf = out_dir / "categories" / f"{cid}.json"
        cat = C.read_json(cf)
        if not isinstance(cat, dict):
            errs.append(f"카테고리 파일 누락: {cid}")
            continue
        for it in cat.get("items", []):
            if it.get("id") in rebuilt:
                errs.append(f"중복 id in categories: {it.get('id')}")
            rebuilt[it.get("id")] = it
            if it.get("cat") != cid:
                errs.append(f"카테고리 파일에 다른 cat 상품: {it.get('id')} in {cid}")
        if cat.get("order") != [p["id"] for p in src_items if p["cat"] == cid]:
            errs.append(f"order 불일치: {cid}")
    if set(rebuilt.keys()) != set(by_id.keys()):
        errs.append(f"카테고리 합집합 id 불일치: {len(rebuilt)} vs {len(by_id)}")
    for pid, src in by_id.items():
        if rebuilt.get(pid) != src:
            errs.append(f"상세 객체 불일치: {pid}")
    return errs


def synthesize(data: dict, target: int) -> dict:
    """스케일 측정용 합성 products.json (target종). 실제 120종을 복제·개명."""
    base = copy.deepcopy(data)
    prod = base.get("products", [])
    info = base.get("info", [])
    cats = [c["id"] for c in base.get("categories", []) if c["id"] != "info"]
    if not prod or not cats:
        return base
    out = list(prod)
    n = 0
    while len(out) < target:
        src = copy.deepcopy(prod[n % len(prod)])
        k = len(out) + 1
        src["id"] = f"{src['id']}-x{k}"
        src["name"] = f"{src['name']} 리필 {k}"
        src["search"] = f"{src.get('search', '')} x{k}"
        src["cat"] = cats[k % len(cats)]
        src["catLabel"] = next(c["label"] for c in base["categories"] if c["id"] == src["cat"])
        src["link"] = "https://link.coupang.com/a/" + (f"x{k:08d}"[:8])
        src["imgAlt"] = f"{src.get('imgAlt', '')} {k}"
        out.append(src)
        n += 1
    base["products"] = out[:target]
    C.sync_counts(base)
    return base


def measure(data: dict, label: str) -> dict:
    """분할 1회 측정: 시간·바이트·gzip·최대 카테고리."""
    src_bytes = len(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")) + 1
    src_bytes_compact = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    t0 = time.perf_counter()
    index, categories = split_catalog(data)
    t1 = time.perf_counter()
    index_text = C.canonical_json(index)
    index_bytes = len(index_text.encode("utf-8"))
    index_compact_bytes = len(json.dumps(index, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    cat_sizes = {cid: len(C.canonical_json(cat).encode("utf-8")) for cid, cat in categories.items()}
    total_split = index_bytes + sum(cat_sizes.values())
    src_gz = gz_bytes(data)
    index_gz = gz_bytes(index)
    cat_gz = {cid: gz_bytes(cat) for cid, cat in categories.items()}
    n_products = len(data.get("products", []))
    n_items = n_products + len(data.get("info", []))
    cat_arr = sorted(cat_sizes.items(), key=lambda kv: -kv[1])
    biggest = cat_arr[0] if cat_arr else ("-", 0)
    nonempty = [s for _, s in cat_arr if s > 0]
    return {
        "label": label,
        "products": n_products,
        "items": n_items,
        "categories": len(categories),
        "split_seconds": round(t1 - t0, 4),
        "source_bytes": src_bytes,
        "source_compact_bytes": src_bytes_compact,
        "source_gzip_bytes": src_gz,
        "index_bytes": index_bytes,
        "index_compact_bytes": index_compact_bytes,
        "index_compact_savings_pct": round((1 - index_compact_bytes / src_bytes) * 100, 1),
        "index_gzip_bytes": index_gz,
        "categories_total_bytes": sum(cat_sizes.values()),
        "all_split_bytes": total_split,
        "home_savings_pct": round((1 - index_bytes / src_bytes) * 100, 1),
        "home_gzip_savings_pct": round((1 - index_gz / src_gz) * 100, 1),
        "category_avg_bytes": round(sum(nonempty) / len(nonempty)) if nonempty else 0,
        "category_max": {"cat": biggest[0], "bytes": biggest[1]},
        "category_max_gzip_bytes": cat_gz.get(biggest[0], 0),
        "category_view_load_bytes": index_bytes + biggest[1],
        "category_view_savings_pct": round((1 - (index_bytes + biggest[1]) / src_bytes) * 100, 1),
        "page_load_savings_pct": round((1 - (index_bytes + biggest[1]) / src_bytes) * 100, 1),
        "avg_bytes_per_index_item": round(index_bytes / max(1, n_items)),
        "avg_bytes_per_detail_item": round(sum(cat_sizes.values()) / max(1, n_items)),
    }


def fmt_bytes(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n/1024/1024:.2f} MB"
    if n >= 1024:
        return f"{n/1024:.1f} KB"
    return f"{n} B"


def render_markdown(rows: list[dict], files: dict | None = None) -> str:
    L = []
    L.append("# split_catalog.py 벤치마크\n")
    L.append("| 대상 | 상품 | products.json | catalog-index.json | 절감률(홈 1회 로드) | 절감률(gzip) | 카테고리 파일 합 | 최대 카테고리 | index+최대카테고리 로드 | 절감률(카테고리 화면) | 분할 시간 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in rows:
        L.append(
            f"| {r['label']} | {r['products']}종 | {fmt_bytes(r['source_bytes'])} | {fmt_bytes(r['index_bytes'])} | "
            f"**{r['home_savings_pct']}%** | {r['home_gzip_savings_pct']}% | {fmt_bytes(r['categories_total_bytes'])} | "
            f"{r['category_max']['cat']} {fmt_bytes(r['category_max']['bytes'])} | {fmt_bytes(r['category_view_load_bytes'])} | "
            f"{r['category_view_savings_pct']}% | {r['split_seconds']*1000:.1f} ms |"
        )
    if files:
        L.append("\n## 실제 120종 분할 파일 목록\n")
        for k, v in files.items():
            L.append(f"- `{k}` — {fmt_bytes(v)}")
    L.append("\n## 해석\n")
    r120 = rows[0]
    L.append(
        f"- 지금은 홈/전체보기가 `data/products.json` 전체({fmt_bytes(r120['source_bytes'])})를 받아야 했지만, "
        f"`catalog-index.json`({fmt_bytes(r120['index_bytes'])})만 받으면 홈·검색·TOP 10·필터가 전부 동작한다 → **{r120['home_savings_pct']}% 절감**(gzip {r120['home_gzip_savings_pct']}%). "
        f"1,000종이 되면 전체 상세는 {fmt_bytes(rows[1]['source_bytes'] if len(rows)>1 else r120['source_bytes']*9)}이 되지만 index는 {fmt_bytes(rows[1]['index_bytes'] if len(rows)>1 else 0)}이다.\n")
    L.append(
        f"- 카테고리 파일은 상세 페이지(`/p/`)뿐 아니라 카테고리 더보기·비교표에서 그 카테고리({r120['category_max']['cat']} 최대 {fmt_bytes(r120['category_max']['bytes'])})만 받으면 된다. "
        f"카테고리 화면 기준 전체 대비 **{r120['category_view_savings_pct']}% 절감**.\n")
    L.append(
        f"- 같은 index 를 공백 없는 compact JSON 으로 내보내면 {fmt_bytes(r120['index_compact_bytes'])} → 전체 대비 **{r120['index_compact_savings_pct']}% 절감**(gzip {r120['home_gzip_savings_pct']}%).\n")
    L.append(
        f"- 분할 자체는 120종 {r120['split_seconds']*1000:.1f} ms, 1,000종 {(rows[1]['split_seconds']*1000 if len(rows)>1 else 0):.1f} ms — 빌드마다 돌려도 부담이 없다.\n")
    L.append(
        "- 스케일 행(1,000종·5,000종)은 실제 120종을 복제·개명한 **합성 데이터**로 측정한 예상치이며, 바이트는 상품당 크기에 비례해 선형 증가한다.\n")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="하루픽 카테고리별 JSON 분할기")
    ap.add_argument("--src", default=str(here / "input/products.json"))
    ap.add_argument("--out", default=str(here / "catalog"))
    ap.add_argument("--benchmark", action="store_true", help="120종 + 1,000/5,000종 합성 측정 리포트 생성")
    ap.add_argument("--report-dir", default=str(here / "reports"))
    ap.add_argument("--check", action="store_true", help="분할 결과 왕복 대조")
    args = ap.parse_args(argv)

    src = Path(args.src)
    data = json.loads(src.read_text(encoding="utf-8"))
    out_dir = Path(args.out)

    t0 = time.perf_counter()
    index, categories = split_catalog(data)
    files = write_split(index, categories, out_dir)
    t_write = time.perf_counter() - t0

    print(f"[split_catalog] {src.name}: {len(data.get('products', []))} products + {len(data.get('info', []))} info → "
          f"catalog-index.json({fmt_bytes(files['catalog-index.json'])}) + categories/*.json × {len(categories)} "
          f"(합 {fmt_bytes(sum(v for k, v in files.items() if k.startswith('categories/')))}) {t_write*1000:.1f} ms")

    rc = 0
    if args.check:
        errs = verify_roundtrip(data, out_dir)
        if errs:
            rc = 1
            print(f"[split_catalog] CHECK FAIL ({len(errs)}):")
            for e in errs[:20]:
                print("  - " + e)
        else:
            print("[split_catalog] CHECK OK: catalog-index.json 필드 전부 일치 · categories/*.json 왕복 완전 일치 · order 보존")

    if args.benchmark:
        rows = [measure(data, "실제 120종")]
        for target in (1000, 5000):
            syn = synthesize(data, target)
            rows.append(measure(syn, f"합성 {target:,}종 (120종 복제)"))
        report_dir = Path(args.report_dir)
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "split_catalog_benchmark.json").write_text(
            json.dumps({"rows": rows, "files_120": files}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md = render_markdown(rows, files)
        (report_dir / "split_catalog_benchmark.md").write_text(md, encoding="utf-8")
        print(md)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
