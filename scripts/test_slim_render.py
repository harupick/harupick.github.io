#!/usr/bin/env python3
"""v24 슬림 홈 — JS 카드 렌더러(renderCardJS) 바이트 동일 검증 (quickjs, 브라우저 없이).

scripts/assets/slim_catalog_inject.js 의 renderCardJS 가 build.py render_card 와 **바이트 동일**인지
데이터의 모든 상품(products + info)과 data/categories/*.json 샤드 항목에 대해 검사한다.
(quickjs 가 없으면 SKIP — validate.py 는 이 검사에 의존하지 않는다.)

사용법: python3 scripts/test_slim_render.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INJECT = ROOT / "scripts" / "assets" / "slim_catalog_inject.js"


def load_build():
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("hpbuild", ROOT / "scripts" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    try:
        import quickjs
    except Exception as e:
        print("SKIP: quickjs 없음 —", e)
        return 0
    B = load_build()
    data = B.load_data(ROOT)
    trends = B.price_trends(B.load_price_history(ROOT))
    cats = {c["id"]: c["label"] for c in data["categories"]}
    cat_short = {c["id"]: (c.get("short") or c["label"]) for c in data["categories"]}   # v53/v26.10: 카드 .p-cat 짧은 표시명
    dcounts = B.category_counts(data)
    detail = B.detail_ids(ROOT, data)

    inject = INJECT.read_text(encoding="utf-8")
    a = inject.index("  function eT(")
    b = inject.index("  /* ---------- 선반 렌더 ---------- */")
    pure = inject[a:b]
    harness = f"""
    var TRENDS = {json.dumps({k: v for k, v in trends.items() if v}, ensure_ascii=False)};
    var DETAIL = new Set({json.dumps(sorted(detail), ensure_ascii=False)});
    var COUNTS = {json.dumps(dcounts, ensure_ascii=False)};
    var LABELS = {json.dumps(cats, ensure_ascii=False)};
    var CSHORT = {json.dumps({c["id"]: c["short"] for c in data["categories"] if c.get("short")}, ensure_ascii=False)};
    var ICON = {{ heart: {json.dumps(B.HEART_SVG)} }};
    {pure}
    globalThis.__render = renderCardJS;
    """
    ctx = quickjs.Context()
    ctx.eval(harness)

    # 1) 샤드 항목 == products.json 원본
    all_items = data["products"] + data["info"]
    by_id = {p["id"]: p for p in all_items}
    shard_mismatch = 0
    shard_ids = set()
    for f in sorted((ROOT / "data" / "categories").glob("*.json")):
        obj = json.loads(f.read_text(encoding="utf-8"))
        for it in obj.get("items") or []:
            shard_ids.add(it.get("id"))
            if by_id.get(it.get("id")) != it:
                shard_mismatch += 1
    print(f"[shard] items={len(shard_ids)} products+info={len(by_id)} mismatch={shard_mismatch}")

    # 2) renderCardJS == build.render_card (전 상품)
    mismatches = []
    for p in all_items:
        want = B.render_card(p, cats, dcounts, detail, trends, cat_short=cat_short)
        got = ctx.eval("__render(" + json.dumps(p, ensure_ascii=False) + ")")
        if want != got:
            mismatches.append(p["id"])
            if len(mismatches) <= 2:
                wl, gl = want.splitlines(), got.splitlines()
                for i, (x, y) in enumerate(zip(wl, gl)):
                    if x != y:
                        print(f"  diff {p['id']} line {i}:\n    want {x[:160]}\n    got  {y[:160]}")
                        break
    print(f"[render] identical={len(all_items) - len(mismatches)}/{len(all_items)} mismatches={len(mismatches)}")
    if shard_mismatch or mismatches or shard_ids != set(by_id):
        print("FAIL")
        return 1
    print("PASS: renderCardJS == build.render_card (byte-identical) · shards == products.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
