#!/usr/bin/env python3
"""merge_wave.py — Wave 후보 초고속 병합기

work/wave*-*/candidates.json 들을 한 번에 읽어
  ① 기존 products.json 및 후보 간 productId / itemId / 제목 / id / 링크 중복 자동 제거
  ② 금지어·개인정보·필수 필드·금지 상품(스마트폰 본체·기프트카드·유상보증) 필터
  ③ 쿠팡 단축 링크 미발급(coupangUrl 누락·형식 오류·검증 실패) 상품만 need_links.json 으로 추출
  ④ 발급 완료분을 정규화해 기존 products.json 뒤에 병합 (counts·categories[].count 재계산)

저장소(work/harupick-shop-git)는 기본적으로 **읽기만** 한다.
결과는 --out 폴더(products.merged.json · merged-report.json · need_links.json · rejected.json)에 쓰고,
--apply 를 명시한 경우에만 repo/data/products.json 을 백업 후 교체한다.

사용법:
  python3 merge_wave.py \
      --repo work/harupick-shop-git \
      --work-dir work --pattern 'wave*-*/candidates.json' \
      --out work/perf-engine-20261225/merged \
      --cache work/perf-engine-20261225/verify_cache.json
"""
from __future__ import annotations

import argparse
import copy
import glob
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCHEMA_REPORT = "harupick.merge-wave-report"
SCHEMA_NEED = "harupick.need-links"
VERSION = 1

# 후보가 쓸 수 있는 필드 별칭 → products.json 필드
ALIASES = {
    "name": ("name", "title"),
    "link": ("link", "coupangUrl", "coupangShortUrl", "short"),
    "img": ("img",),
    "imgUrl": ("imgUrl", "thumb", "thumbnail", "image"),
    "cat": ("cat",),
    "catLabel": ("catLabel",),
    "brand": ("brand",),
    "price": ("price",),
    "reviews": ("reviews",),
    "fit": ("fit",),
    "con": ("con",),
    "updatedAt": ("updatedAt", "checkedDate"),
    "unitPrice": ("unitPrice",),
    "tags": ("tags",),
    "situations": ("situations", "sit"),
    "passTags": ("passTags",),
    "search": ("search",),
    "meta": ("meta",),
    "imgAlt": ("imgAlt",),
    "priceText": ("priceText",),
    "band": ("band",),
    "kind": ("kind",),
    "detailPage": ("detailPage",),
    "id": ("id", "slug"),
}
TEXT_SCAN_FIELDS = ("name", "fit", "con", "unitPrice", "meta", "search", "brand", "imgAlt")
EXTRA_TEXT_FIELDS = ("title", "coupangSourceUrl")
SUBJECTIVE_BADGES = ("고단가", "베스트 비교", "인기", "가성비")


def _pick(cand: dict, field: str):
    for k in ALIASES.get(field, (field,)):
        if k in cand and cand[k] is not None:
            return cand[k]
    return None


def _rel_to_workspace(path: Path, base: Path) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve()))
    except Exception:
        return str(path)


def discover_files(work_dir: Path, patterns: list[str]) -> list[Path]:
    out: list[Path] = []
    for pat in patterns:
        for m in glob.glob(str(work_dir / pat)):
            p = Path(m)
            # 병합기 산출물 폴더 등은 제외 (candidates.json 만)
            if p.is_file() and p.name.endswith(".json") and p not in out:
                out.append(p)
    return sorted(out)


def load_candidates(path: Path) -> tuple[list[dict], str | None]:
    """candidates.json → 후보 리스트. {products:[...]} / [...] / {candidates:[...]} 모두 허용."""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return [], f"json_error: {e}"
    if isinstance(d, dict):
        for k in ("products", "candidates", "items"):
            if isinstance(d.get(k), list):
                return d[k], None
        return [], "no_products_array"
    if isinstance(d, list):
        return d, None
    return [], "unexpected_type"


def normalize_candidate(cand: dict, ctx: dict, today: str) -> tuple[dict | None, list[str], list[str]]:
    """후보 1건 → (정규화 상품 dict | None, reject reasons, warnings)."""
    reasons: list[str] = []
    warns: list[str] = []
    if not isinstance(cand, dict):
        return None, ["not_object"], warns

    pid = _pick(cand, "id")
    name = _pick(cand, "name")
    brand = _pick(cand, "brand")
    price = _pick(cand, "price")
    reviews = _pick(cand, "reviews")
    fit = _pick(cand, "fit")
    con = _pick(cand, "con")
    raw_updated = _pick(cand, "checkedAt", "observedAt", "updatedAt")
    if raw_updated:
        updated = raw_updated
    else:
        updated = today
        warns.append("updatedAt_defaulted_to_today")
    cat = _pick(cand, "cat")
    link = _pick(cand, "link")
    img = _pick(cand, "img")
    img_url = _pick(cand, "imgUrl")

    # ---- 필수 필드 검증
    if not isinstance(pid, str) or not C.ID_RE.match(pid):
        reasons.append("missing_or_invalid:id")
    if not isinstance(name, str) or not name.strip():
        reasons.append("missing_field:name")
    if not isinstance(brand, str) or not brand.strip():
        reasons.append("missing_field:brand")
    if not C.is_int(price) or price <= 0:
        reasons.append("missing_or_invalid:price")
    if reviews is not None and (not C.is_int(reviews) or reviews < 0):
        reasons.append("invalid_field:reviews")
    if not isinstance(fit, str) or not fit.strip():
        reasons.append("missing_field:fit")
    if not isinstance(con, str) or not con.strip():
        reasons.append("missing_field:con")
    if not C.valid_date(updated):
        reasons.append("missing_or_invalid:updatedAt/checkedDate")
    cats = ctx["cat_labels"]
    if cat not in cats or cat == "info":
        reasons.append(f"unknown_category:{cat!r}")
    # img: 로컬 경로가 원칙. thumb/imgUrl 이 하루픽 img/ URL 이면 로컬 경로를 유도
    if not isinstance(img, str) or not img.strip():
        if isinstance(img_url, str) and img_url.startswith(C.SITE + "/img/"):
            img = img_url[len(C.SITE) + 1:]
            warns.append("autofill:img_from_imgUrl")
        else:
            reasons.append("missing_field:img")
    elif not img.startswith("img/"):
        reasons.append("invalid_field:img")
    if img_url is not None and not isinstance(img_url, str):
        reasons.append("invalid_field:imgUrl")

    # ---- 금지 상품 / 금지어 / 개인정보
    banned = C.banned_item_reason(f"{name or ''} {brand or ''}")
    if banned:
        reasons.append(f"banned_item:{banned}")
    scan_text = " ".join(str(_pick(cand, f) or "") for f in TEXT_SCAN_FIELDS)
    scan_text += " " + " ".join(str(cand.get(f) or "") for f in EXTRA_TEXT_FIELDS)
    tags_raw = _pick(cand, "tags")
    if isinstance(tags_raw, list):
        scan_text += " " + " ".join(str(t) for t in tags_raw)
    for h in C.check_forbidden(scan_text):
        reasons.append(f"{h['kind']}:{h['token']}")

    if reasons:
        return None, reasons, warns

    # ---- 정규화 (누락된 파생 필드 자동 채움)
    tags = [str(t) for t in (tags_raw if isinstance(tags_raw, list) else []) if isinstance(t, str) and t.strip()]
    tag_styles = _pick(cand, "tagStyles")
    if not isinstance(tag_styles, list) or len(tag_styles) != len(tags):
        if tags:
            warns.append("autofill:tagStyles")
        tag_styles = ["tag blue"] * len(tags)

    sit_raw = _pick(cand, "situations")
    sit = []
    if isinstance(sit_raw, list):
        for v in sit_raw:
            if v in C.SITUATIONS and v not in sit:
                sit.append(v)
            elif v not in C.SITUATIONS:
                warns.append(f"drop_invalid:situation:{v}")
    pass_raw = _pick(cand, "passTags")
    pass_tags = []
    if isinstance(pass_raw, list):
        for v in pass_raw:
            if v in C.PASS_TAGS and v not in pass_tags:
                pass_tags.append(v)
            elif v not in C.PASS_TAGS:
                warns.append(f"drop_invalid:passTag:{v}")

    band = _pick(cand, "band")
    if band not in ("", "low", "mid", "high", None):
        warns.append(f"fix:band:{band}")
        band = ""
    band = band or ""
    price_class = _pick(cand, "priceClass")
    if price_class is None:
        price_class = ""
    elif price_class not in ("", "var", "info-txt"):
        warns.append(f"fix:priceClass:{price_class}")
        price_class = ""

    badges = cand.get("badges")
    if isinstance(badges, list) and badges:
        fixed = []
        for b in badges:
            if isinstance(b, dict) and b.get("text") in SUBJECTIVE_BADGES:
                warns.append(f"drop_badge:{b.get('text')}")
                continue
            if isinstance(b, dict):
                fixed.append({"class": b.get("class", "ad-tag"), "text": b.get("text", "광고")})
        badges = fixed or [{"class": "ad-tag", "text": "광고"}]
    else:
        badges = [{"class": "ad-tag", "text": "광고"}]
        warns.append("autofill:badges")

    # 링크 발급 여부 — 링크가 없거나 형식 오류면 여기서 rejected 가 아니라 pending(need_links)
    link_valid = isinstance(link, str) and bool(C.COUPANG_RE.match(link))
    buttons = cand.get("buttons")
    price_text = _pick(cand, "priceText") or f"{int(price):,}원"
    unit_price = _pick(cand, "unitPrice") or ""
    mmdd = updated[5:7] + "/" + updated[8:10]
    meta = _pick(cand, "meta")
    if not meta:
        meta = (f"리뷰 {reviews:,}개 · {mmdd} 기준" if C.is_int(reviews) else f"{mmdd} 기준")
        warns.append("autofill:meta")
    search = _pick(cand, "search") or f"{name} {brand}".strip()
    img_alt = _pick(cand, "imgAlt") or name
    derived_img_url = img_url if (isinstance(img_url, str) and img_url.startswith(C.SITE + "/img/")) else f"{C.SITE}/{img}"
    if not img_url:
        warns.append("autofill:imgUrl")

    if link_valid:
        if isinstance(buttons, list) and buttons and isinstance(buttons[0], dict):
            buttons = [dict(b) for b in buttons if isinstance(b, dict)]
            buttons[0]["url"] = link
            buttons[0]["class"] = buttons[0].get("class") or "btn primary"
            buttons[0]["text"] = buttons[0].get("text") or "쿠팡에서 구매하기"
            buttons[0]["rel"] = "sponsored noopener noreferrer" if "sponsored" not in (buttons[0].get("rel") or "") else buttons[0]["rel"]
            for b in buttons[1:]:
                b.setdefault("class", "btn ghost")
                b.setdefault("text", "더 보기")
                b.setdefault("rel", "noopener")
                b["rel"] = b["rel"].replace("sponsored", "").strip() or "noopener"
        else:
            buttons = [{"class": "btn primary", "text": "쿠팡에서 구매하기", "url": link,
                        "rel": "sponsored noopener noreferrer"}]
            warns.append("autofill:buttons")
    else:
        buttons = []

    ident = C.resolve_identity_from_cache(link if isinstance(link, str) else None, ctx["cache"], cand)
    product = {
        "id": pid,
        "cat": cat,
        "catLabel": cats[cat],
        "kind": "ad",
        "name": name.strip(),
        "brand": brand.strip(),
        "price": price,
        "priceText": price_text,
        "unitPrice": unit_price,
        "reviews": reviews,
        "fit": fit.strip(),
        "con": con.strip(),
        "link": link if link_valid else None,
        "img": img,
        "imgUrl": derived_img_url,
        "updatedAt": updated,
        "tags": tags,
        "band": band,
        "search": search,
        "meta": meta,
        "imgAlt": img_alt,
        "badges": badges,
        "buttons": buttons,
        "tagStyles": tag_styles,
        "priceClass": price_class,
        "detailPage": bool(cand.get("detailPage", False)),
        "passTags": pass_tags,
        "situations": sit,
    }
    if ident.get("productId"):
        product["productId"] = ident["productId"]
    if ident.get("itemId"):
        product["itemId"] = ident["itemId"]
    return product, [], warns


def merge_wave(
    repo: Path,
    data_path: Path,
    work_dir: Path,
    patterns: list[str],
    out_dir: Path,
    cache_path: Path,
    today: str | None = None,
    apply: bool = False,
) -> dict:
    today = today or C.today_kst()
    t_all = time.perf_counter()
    timings: dict[str, float] = {}

    t = time.perf_counter()
    data = json.loads(data_path.read_text(encoding="utf-8"))
    cache = C.load_verify_cache(cache_path)
    existing = C.load_existing_identities(repo, data, cache, work_dir=repo.parent)
    cats = {c["id"]: c.get("label") for c in data.get("categories", [])}
    timings["load"] = (time.perf_counter() - t) * 1000

    files = discover_files(work_dir, patterns)
    t = time.perf_counter()
    # 중복 판정용 누적 집합 (기존 → 후보 순으로 채움)
    seen = {
        "ids": set(existing["ids"]),
        "links": set(existing["links"]),
        "titles": set(existing["titles"]),
        "core_titles": set(existing["core_titles"]),
        "pids": set(existing["pids"]),
        "iids": set(existing["iids"]),
    }
    ctx = {"cat_labels": cats, "cache": cache}

    accepted: list[dict] = []
    need_links: list[dict] = []
    rejected: list[dict] = []
    batch_stats: list[dict] = []
    warns_count: dict[str, int] = {}
    unverified_accepted: list[dict] = []

    for f in files:
        batch = f.parent.name
        raw_list, err = load_candidates(f)
        stats = {"file": _rel_to_workspace(f, work_dir.parent if work_dir.name == "work" else work_dir),
                 "batch": batch, "candidates": len(raw_list), "accepted": 0, "need_links": 0, "rejected": 0}
        if err:
            stats["error"] = err
            rejected.append({"batch": batch, "index": None, "id": None, "name": None, "reasons": [err]})
            stats["rejected"] += 1
            batch_stats.append(stats)
            continue

        for idx, cand in enumerate(raw_list):
            if not isinstance(cand, dict):
                rejected.append({"batch": batch, "index": idx, "id": None, "name": None, "reasons": ["not_object"]})
                stats["rejected"] += 1
                continue
            pid_raw = _pick(cand, "id")
            name_raw = _pick(cand, "name")
            link_raw = _pick(cand, "link")
            ident = C.resolve_identity_from_cache(link_raw if isinstance(link_raw, str) else None, cache, cand)
            cpid, ciid = ident.get("productId"), ident.get("itemId")
            norm_title = C.normalize_title(name_raw) if isinstance(name_raw, str) else ""
            core = C.core_title(name_raw) if isinstance(name_raw, str) else ""

            # ---- ① 중복 (기존 + 이미 채택된 후보)
            dups: list[tuple[str, str]] = []
            if isinstance(pid_raw, str) and pid_raw in seen["ids"]:
                dups.append(("dup_id", pid_raw))
            if cpid and cpid in seen["pids"]:
                dups.append(("dup_productId", cpid))
            if ciid and ciid in seen["iids"]:
                dups.append(("dup_itemId", ciid))
            if isinstance(link_raw, str) and link_raw in seen["links"]:
                dups.append(("dup_link", link_raw))
            if norm_title and norm_title in seen["titles"]:
                dups.append(("dup_title", name_raw))
            elif core and core in seen["core_titles"]:
                dups.append(("dup_title_core", name_raw))
            if dups:
                kind, matched = dups[0]
                rejected.append({
                    "batch": batch, "index": idx, "id": pid_raw, "name": name_raw,
                    "reasons": [k for k, _ in dups], "matched": matched,
                    "coupangSourceUrl": cand.get("coupangSourceUrl"),
                })
                stats["rejected"] += 1
                continue

            # ---- ②③ 정규화·필터
            product, reasons, warns = normalize_candidate(cand, ctx, today)
            for w in warns:
                warns_count[w] = warns_count.get(w, 0) + 1
            if reasons:
                rejected.append({"batch": batch, "index": idx, "id": pid_raw, "name": name_raw, "reasons": reasons})
                stats["rejected"] += 1
                continue
            img_rel = product.get("img")
            if img_rel and not (repo / img_rel).is_file():
                warns_count["warn:img_file_missing_in_repo"] = warns_count.get("warn:img_file_missing_in_repo", 0) + 1

            # ---- ③ 링크 미발급 / 검증 실패 → need_links
            link = product.get("link")
            reason = None
            if not link_raw:
                reason = "missing_coupangUrl"
            elif not isinstance(link_raw, str) or not C.COUPANG_RE.match(link_raw):
                reason = "invalid_coupangUrl"
            else:
                ent = cache.get(link_raw)
                if isinstance(ent, dict) and ent.get("ok") is False:
                    reason = "verify_failed"
            if reason:
                need_links.append({
                    "id": product["id"], "name": product["name"], "brand": product["brand"],
                    "price": product["price"], "reviews": product["reviews"], "cat": product["cat"],
                    "batch": batch, "reason": reason,
                    "coupangSourceUrl": cand.get("coupangSourceUrl") or cand.get("sourceUrl"),
                    "productId": product.get("productId"), "itemId": product.get("itemId"),
                    "link": link_raw if isinstance(link_raw, str) else None,
                })
                stats["need_links"] += 1
                # 링크만 없는 같은 상품이 여러 Wave 에 또 오면 중복으로 잡히도록 신원은 등록
                if isinstance(pid_raw, str):
                    seen["ids"].add(pid_raw)
                if norm_title:
                    seen["titles"].add(norm_title)
                if core:
                    seen["core_titles"].add(core)
                if cpid:
                    seen["pids"].add(cpid)
                if ciid:
                    seen["iids"].add(ciid)
                continue

            # 채택 — 누적 집합에 등록 (후보 간 중복 차단)
            accepted.append(product)
            seen["ids"].add(product["id"])
            seen["links"].add(product["link"])
            if norm_title:
                seen["titles"].add(norm_title)
            if core:
                seen["core_titles"].add(core)
            if product.get("productId"):
                seen["pids"].add(product["productId"])
            if product.get("itemId"):
                seen["iids"].add(product["itemId"])
            ent = cache.get(product["link"])
            if not isinstance(ent, dict):
                unverified_accepted.append({"id": product["id"], "link": product["link"]})
            stats["accepted"] += 1
        batch_stats.append(stats)
    timings["dedupe_filter_ms"] = (time.perf_counter() - t) * 1000

    # ---- ④ 병합·정규화 (counts / categories[].count 재계산)
    t = time.perf_counter()
    merged = copy.deepcopy(data)
    before_counts = dict(data.get("counts") or {})
    cat_before = {c["id"]: c.get("count", 0) for c in data.get("categories", [])}
    merged["products"] = list(data.get("products", [])) + accepted
    if accepted:
        merged["updatedAt"] = max(today, str(data.get("updatedAt") or today))
        merged["generatedAt"] = C.now_kst().isoformat(timespec="seconds")
    C.sync_counts(merged)
    after_counts = dict(merged["counts"])
    changed_cats: dict[str, dict] = {}
    by_cat: dict[str, list[str]] = {}
    for p in accepted:
        by_cat.setdefault(p["cat"], []).append(p["id"])
    for cid, ids in sorted(by_cat.items()):
        after = next((c.get("count", 0) for c in merged["categories"] if c["id"] == cid), 0)
        changed_cats[cid] = {"before": cat_before.get(cid, 0), "after": after, "added": len(ids), "added_ids": ids}

    out_dir.mkdir(parents=True, exist_ok=True)
    merged_path = out_dir / "products.merged.json"
    merged_path.write_text(C.canonical_json(merged), encoding="utf-8")

    need_payload = {
        "schema": SCHEMA_NEED,
        "version": VERSION,
        "generatedAt": C.now_kst().isoformat(timespec="seconds"),
        "count": len(need_links),
        "items": need_links,
    }
    (out_dir / "need_links.json").write_text(json.dumps(need_payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out_dir / "rejected.json").write_text(json.dumps(rejected, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    timings["merge_write_ms"] = (time.perf_counter() - t) * 1000
    timings["total_ms"] = (time.perf_counter() - t_all) * 1000

    # 거절 사유 집계
    reason_counts: dict[str, int] = {}
    dup_counts: dict[str, int] = {}
    for r in rejected:
        for rs in r["reasons"]:
            key = rs.split(":")[0]
            if key.startswith("dup_"):
                dup_counts[key] = dup_counts.get(key, 0) + 1
            elif key in ("forbidden", "personal"):
                reason_counts[key] = reason_counts.get(key, 0) + 1
            elif key.startswith("banned_item"):
                reason_counts["banned_item"] = reason_counts.get("banned_item", 0) + 1
            elif key.startswith(("missing", "invalid")):
                reason_counts["missing_or_invalid_field"] = reason_counts.get("missing_or_invalid_field", 0) + 1
            else:
                reason_counts[key] = reason_counts.get(key, 0) + 1

    report = {
        "schema": SCHEMA_REPORT,
        "version": VERSION,
        "generatedAt": C.now_kst().isoformat(timespec="seconds"),
        "repo": str(repo),
        "data_source": str(data_path),
        "out_dir": str(out_dir),
        "today": today,
        "files_found": len(files),
        "batches": batch_stats,
        "totals": {
            "candidates": sum(b["candidates"] for b in batch_stats),
            "accepted": len(accepted),
            "need_links": len(need_links),
            "rejected": len(rejected),
            "duplicates": sum(dup_counts.values()),
            "dup_by_kind": dup_counts,
            "reject_by_kind": reason_counts,
            "unverified_accepted_links": len(unverified_accepted),
        },
        "counts_before": before_counts,
        "counts_after": after_counts,
        "changed_categories": changed_cats,
        "accepted_ids": [p["id"] for p in accepted],
        "unverified_accepted": unverified_accepted,
        "warnings": warns_count,
        "timings_ms": {k: round(v, 2) for k, v in timings.items()},
        "merged_file": str(merged_path),
        "need_links_file": str(out_dir / "need_links.json"),
        "rejected_file": str(out_dir / "rejected.json"),
    }
    (out_dir / "merged-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if apply:
        target = repo / "data" / "products.json"
        backup = repo / "data" / f"products.json.bak-{C.now_kst().strftime('%Y%m%d-%H%M%S')}"
        backup.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
        target.write_text(C.canonical_json(merged), encoding="utf-8")
        report["applied"] = {"target": str(target), "backup": str(backup)}
        (out_dir / "merged-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return report


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ws = here.parent.parent
    ap = argparse.ArgumentParser(description="하루픽 Wave 후보 초고속 병합기")
    ap.add_argument("--repo", default=str(ws / "work/harupick-shop-git"))
    ap.add_argument("--data", default=None, help="기본: {repo}/data/products.json (복사본 지정 가능)")
    ap.add_argument("--work-dir", default=str(ws / "work"))
    ap.add_argument("--pattern", default="wave*-*/candidates.json", help="쉼표로 여러 패턴 가능")
    ap.add_argument("--out", default=str(here / "merged"))
    ap.add_argument("--cache", default=str(here / "verify_cache.json"))
    ap.add_argument("--today", default=None)
    ap.add_argument("--apply", action="store_true", help="repo/data/products.json 에 실제 반영(백업 생성). 기본은 미반영")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    data_path = Path(args.data).resolve() if args.data else repo / "data" / "products.json"
    patterns = [p.strip() for p in args.pattern.split(",") if p.strip()]
    rep = merge_wave(repo, data_path, Path(args.work_dir).resolve(), patterns,
                     Path(args.out).resolve(), Path(args.cache).resolve(), today=args.today, apply=args.apply)

    t = rep["totals"]
    if not args.quiet:
        print(f"[merge_wave] files={rep['files_found']} candidates={t['candidates']} → accepted={t['accepted']} "
              f"need_links={t['need_links']} rejected={t['rejected']} (dups={t['duplicates']}, by kind {t['dup_by_kind']}) "
              f"| counts {rep['counts_before'].get('products')}→{rep['counts_after'].get('products')} products "
              f"({rep['counts_before'].get('total')}→{rep['counts_after'].get('total')} total) "
              f"| {rep['timings_ms']['total_ms']:.1f} ms")
        print(f"[merge_wave] reject_by_kind={t['reject_by_kind']} · warnings={rep['warnings']}")
        print(f"[merge_wave] changed_categories=" +
              ", ".join(f"{k}(+{v['added']}: {v['before']}→{v['after']})" for k, v in rep["changed_categories"].items()))
        print(f"[merge_wave] → {rep['merged_file']} · {rep['need_links_file']} · {rep['rejected_file']}")
    if rep["files_found"] == 0:
        print("[merge_wave] 후보 파일 없음 (pattern: " + args.pattern + ")")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
