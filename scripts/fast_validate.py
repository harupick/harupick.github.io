#!/usr/bin/env python3
"""fast_validate.py — 하루픽 병렬 검증기 (ThreadPoolExecutor 12 + 24h 링크 캐시)

검사 항목:
  1. 쿠팡 단축 링크 병렬 검증 — ThreadPoolExecutor(max_workers=12)
       HEAD(302) → Location 에 /vp/products/{pid} · itemId · lptag=AF9494671 확인
       24시간 내 통과한 URL 은 verify_cache.json 으로 **0ms 스킵** (네트워크 요청 0)
  2. 금지어 / 개인정보 — data + index.html + all/ + p/*.html + guide/*.html + en/zh
  3. 중복 productId/itemId (리다이렉트 Location 해석 + 후보 필드) · 중복 id/링크 · 링크 형식
  4. 고아 /p/ 페이지 (index.html·guide/ 에서 내부 링크 0) · detailPage ↔ p/*.html 누락

사용법 (저장소는 읽기 전용 — 파일을 쓰지 않는다):
  python3 fast_validate.py \
      --repo work/harupick-shop-git \
      --data work/perf-engine-20261225/input/products.json \
      --cache work/perf-engine-20261225/verify_cache.json \
      --workers 12 \
      --json-out work/perf-engine-20261225/reports/fast_validate_report.json

  --offline       네트워크 생략(로컬 검사만)
  --refresh       캐시 무시하고 전부 재검증 (캐시는 새로 기록)
  --ttl-hours 24  캐시 유효 시간
  --workers 1     순차 베이스라인 측정용
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

UA_DESKTOP = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)
P_HREF_RE = re.compile(r'href=["\'](?:https://harupick\.github\.io)?/p/([a-z0-9][a-z0-9-]*)\.html["\']')
CAT_FILE_SKIP = {"index.html"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """3xx 를 따라가지 않고 상태코드·Location 을 그대로 잡는다."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_tls = threading.local()


def _opener():
    op = getattr(_tls, "opener", None)
    if op is None:
        op = urllib.request.build_opener(_NoRedirect)
        _tls.opener = op
    return op


def head_redirect(url: str, timeout: float = 15.0) -> tuple[int | None, str | None, str | None]:
    """(status, location, error). 302 Location 을 그대로 돌려준다."""
    req = urllib.request.Request(url, method="HEAD", headers={
        "User-Agent": UA_DESKTOP, "Accept": "*/*", "Accept-Language": "ko-KR,ko;q=0.9",
    })
    try:
        with _opener().open(req, timeout=timeout) as resp:
            return resp.status, resp.headers.get("Location"), None
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location") if e.headers else None
        return e.code, loc, None
    except Exception as e:  # timeout, DNS, TLS ...
        return None, None, f"{type(e).__name__}: {e}"


def verify_one(url: str, timeout: float) -> dict:
    t0 = time.perf_counter()
    status, loc, err = head_redirect(url, timeout=timeout)
    # HEAD 가 막힌 경우(405/501/403) GET(리다이렉트 미추적)으로 1회 재시도
    if status is not None and status not in (301, 302, 303, 307, 308) and status >= 400:
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": UA_DESKTOP})
        try:
            with _opener().open(req, timeout=timeout) as resp:
                status, loc = resp.status, resp.headers.get("Location")
        except urllib.error.HTTPError as e:
            status, loc = e.code, (e.headers.get("Location") if e.headers else None)
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    ms = round((time.perf_counter() - t0) * 1000, 1)
    pid, iid = C.extract_coupang_ids(loc or "")
    lptag = bool(loc and "lptag=AF9494671" in loc)
    fallback = bool(loc and ("/np/search" in loc or re.search(r"coupang\.com/?(?:\?|$)", loc)))
    ok = bool(status == 302 and pid and lptag and not fallback)
    return {
        "status": status, "location_pid": pid, "location_iid": iid,
        "lptag": lptag, "fallback": fallback, "ok": ok,
        "latency_ms": ms,
        "error": err,
    }


def check_data(data: dict) -> dict:
    """data/products.json 로컬 검사 (네트워크 X)."""
    issues: list[dict] = []
    products = data.get("products", [])
    info = data.get("info", [])

    # 1) 금지어/개인정보 (문자열 전체 스캔)
    raw = json.dumps(data, ensure_ascii=False)
    for h in C.check_forbidden(raw):
        issues.append({"check": h["kind"], "detail": f"data token '{h['token']}' ({raw.count(h['token'])}x)"})

    # 2) 중복 id / 링크 / 링크 형식
    seen_ids: dict[str, str] = {}
    seen_links: dict[str, str] = {}
    for it in products + info:
        pid = it.get("id")
        if pid in seen_ids:
            issues.append({"check": "dup_id", "detail": f"{pid} ({seen_ids[pid]} & {it.get('kind')})"})
        else:
            seen_ids[pid] = it.get("kind", "?")
        if it.get("kind") == "ad":
            link = it.get("link")
            if not isinstance(link, str) or not C.COUPANG_RE.match(link):
                issues.append({"check": "link_format", "detail": f"{pid}: {link!r}"})
            elif link in seen_links:
                issues.append({"check": "dup_link", "detail": f"{pid} == {seen_links[link]}"})
            else:
                seen_links[link] = pid

    return {"issues": issues, "seen_links": seen_links, "products": len(products), "info": len(info)}


def check_site(repo: Path, data: dict, workers: int) -> dict:
    """index/all/p/guide/en/zh 금지어·개인정보 + 고아 /p/ + detailPage 매핑 (병렬 읽기)."""
    targets: list[Path] = []
    for rel in ("index.html", "all/index.html", "en/index.html", "zh/index.html"):
        f = repo / rel
        if f.is_file():
            targets.append(f)
    p_files = sorted(f for f in (repo / "p").glob("*.html") if f.name not in CAT_FILE_SKIP)
    guide_files = sorted(f for f in (repo / "guide").glob("*.html") if f.name not in CAT_FILE_SKIP)
    targets.extend(p_files)
    targets.extend(guide_files)
    # v24 슬림: 데이터 파일(data/**)도 금지어·개인정보 검사 대상에 포함 (catalog-index·categories 샤드)
    data_targets = [repo / "data" / "catalog-index.json"] + sorted((repo / "data" / "categories").glob("*.json"))
    targets.extend(f for f in data_targets if f.is_file())

    issues: list[dict] = []
    texts: dict[Path, str] = {}

    def read_and_scan(f: Path):
        try:
            t = f.read_text(encoding="utf-8")
        except Exception as e:
            return f, None, [{"check": "read_error", "detail": f"{f}: {e}"}], 0
        hits = C.check_forbidden(t)
        local_issues = []
        rel = str(f.relative_to(repo))
        for h in hits:
            local_issues.append({"check": h["kind"], "detail": f"{rel}: '{h['token']}'"})
        return f, t, local_issues, len(t.encode("utf-8"))

    total_bytes = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(read_and_scan, f) for f in targets]
        for fut in as_completed(futs):
            f, t, li, nb = fut.result()
            total_bytes += nb
            issues.extend(li)
            if t is not None and (f.parent.name in ("guide",) or f.parent == repo and f.name == "index.html"):
                texts[f] = t

    # 고아 /p/ : index.html + guide/*.html 의 href="/p/{id}.html" 로 연결된 id
    linked: set[str] = set()
    index_text = texts.get(repo / "index.html", "")
    linked.update(P_HREF_RE.findall(index_text))
    # v24 슬림: 홈 카드의 /p/ 상세 링크는 샤드 항목을 JS 렌더러가 그릴 때 붙는다 → #hpSlimMeta.detail 도 연결로 집계
    _sm = re.search(r'<script type="application/json" id="hpSlimMeta">(.*?)</script>', index_text, re.S)
    if _sm:
        try:
            linked.update(json.loads(_sm.group(1)).get("detail") or [])
        except Exception:
            pass
    for f in guide_files:
        linked.update(P_HREF_RE.findall(texts.get(f, "")))
    p_stems = {f.stem for f in p_files}
    orphans = sorted(p_stems - linked)
    for pid in orphans:
        issues.append({"check": "orphan_p", "detail": pid})

    # detailPage=true ↔ p/{id}.html 매핑
    detail_ids = {p["id"] for p in data.get("products", []) if p.get("detailPage")}
    for pid in sorted(detail_ids - p_stems):
        issues.append({"check": "missing_p", "detail": f"detailPage=true 인데 p/{pid}.html 없음"})
    for pid in sorted(p_stems - detail_ids):
        issues.append({"check": "unflagged_p", "detail": f"p/{pid}.html 있는데 detailPage!=true"})

    return {
        "issues": issues,
        "files_scanned": len(targets),
        "bytes_scanned": total_bytes,
        "p_pages": len(p_files),
        "p_linked_home_guide": len(linked & p_stems),
        "orphans": orphans,
        "detail_ids": len(detail_ids),
    }


def run(args) -> int:
    here = Path(__file__).resolve().parent
    repo = Path(args.repo).resolve()
    data_path = Path(args.data).resolve() if args.data else repo / "data" / "products.json"
    cache_path = Path(args.cache).resolve()
    workers = max(1, int(args.workers))
    t_start = time.perf_counter()
    timings: dict[str, float] = {}

    # ---- 0) load
    t = time.perf_counter()
    data = json.loads(data_path.read_text(encoding="utf-8"))
    cache_old = {} if args.refresh else C.load_verify_cache(cache_path)
    timings["load"] = time.perf_counter() - t

    # ---- 1) data local checks
    t = time.perf_counter()
    dres = check_data(data)
    timings["data_checks"] = time.perf_counter() - t
    issues: list[dict] = list(dres["issues"])

    # ---- 2) site checks (parallel)
    t = time.perf_counter()
    sres = check_site(repo, data, workers)
    timings["site_checks"] = time.perf_counter() - t
    issues.extend(sres["issues"])

    # ---- 3) link verification (parallel + TTL cache)
    t = time.perf_counter()
    now = time.time()
    ttl = float(args.ttl_hours) * 3600.0
    fail_ttl = float(args.fail_ttl_min) * 60.0
    products = [p for p in data.get("products", []) if p.get("kind") == "ad"]
    cache_new: dict[str, dict] = dict(cache_old)
    results: dict[str, dict] = {}
    to_check: list[tuple[str, str]] = []
    cache_hits = 0
    for p in products:
        link = p.get("link")
        ent = cache_old.get(link) if isinstance(link, str) else None
        fresh = False
        if isinstance(ent, dict) and ent.get("checked_at"):
            age = now - float(ent["checked_at"])
            if ent.get("ok") and age < ttl:
                fresh = True
            elif (not ent.get("ok")) and age < fail_ttl:
                fresh = True
        if fresh:
            cache_hits += 1
            results[p["id"]] = dict(ent, cached=True, cached_age_s=round(now - float(ent["checked_at"]), 1))
        elif isinstance(link, str) and C.COUPANG_RE.match(link):
            to_check.append((p["id"], link))

    network_done = 0
    net_t0 = time.perf_counter()
    if args.offline:
        for p in products:
            if p["id"] not in results:
                results[p["id"]] = {"ok": None, "skipped": "offline"}
    elif to_check:
        def work(pid_link):
            pid, link = pid_link
            r = verify_one(link, timeout=args.timeout)
            return pid, link, r

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(work, pl) for pl in to_check]
            for fut in as_completed(futs):
                pid, link, r = fut.result()
                network_done += 1
                r2 = dict(r, checked_at=now, checkedDate=C.today_kst(), cached=False)
                cache_new[link] = {k: v for k, v in r2.items() if k not in ("cached",)}
                results[pid] = r2
    net_elapsed = time.perf_counter() - net_t0
    timings["link_verify_wall"] = time.perf_counter() - t
    timings["link_network_wall"] = net_elapsed

    # 상품별 링크 검증 결과 집계 + 상품에 source URL 이 있으면 pid/iid 일치 확인
    bad_links: list[dict] = []
    pid_to_ids: dict[str, list[str]] = {}
    iid_to_ids: dict[str, list[str]] = {}
    verified_pass = 0
    verified_fail = 0
    cached_pass = 0
    for p in products:
        r = results.get(p["id"], {})
        link = p.get("link")
        if r.get("ok") is True:
            if r.get("cached"):
                cached_pass += 1
            else:
                verified_pass += 1
        elif r.get("ok") is False:
            verified_fail += 1
            bad_links.append({"id": p["id"], "link": link, "status": r.get("status"),
                              "lptag": r.get("lptag"), "location_pid": r.get("location_pid"),
                              "fallback": r.get("fallback"), "error": r.get("error")})
        if r.get("location_pid"):
            pid_to_ids.setdefault(str(r["location_pid"]), []).append(p["id"])
        if r.get("location_iid"):
            iid_to_ids.setdefault(str(r["location_iid"]), []).append(p["id"])
        # 후보 필드의 productId와 리다이렉트 pid 불일치 검사
        ident = C.resolve_identity_from_cache(link, cache_new, p)
        if ident.get("productId") and r.get("location_pid") and str(ident["productId"]) != str(r["location_pid"]):
            issues.append({"check": "pid_mismatch",
                           "detail": f"{p['id']}: field pid {ident['productId']} != redirect {r['location_pid']}"})

    # 중복 productId / itemId (data 전체)
    dup_pids = {k: v for k, v in pid_to_ids.items() if len(v) > 1}
    dup_iids = {k: v for k, v in iid_to_ids.items() if len(v) > 1}
    for pid, ids in sorted(dup_pids.items()):
        issues.append({"check": "dup_productId", "detail": f"productId {pid} ← {ids}"})
    for iid, ids in sorted(dup_iids.items()):
        issues.append({"check": "dup_itemId", "detail": f"itemId {iid} ← {ids}"})

    # ---- 캐시 저장
    if not args.offline and not args.no_cache_write and network_done > 0:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "harupick.verify-cache",
            "version": 1,
            "updatedAt": C.now_kst().isoformat(timespec="seconds"),
            "ttlHours": float(args.ttl_hours),
            "entries": cache_new,
        }
        cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    total_elapsed = time.perf_counter() - t_start
    latencies = [r["latency_ms"] for r in results.values() if not r.get("cached") and r.get("latency_ms") is not None]
    summary = {
        "schema": "harupick.fast-validate-report",
        "version": 1,
        "generatedAt": C.now_kst().isoformat(timespec="seconds"),
        "data": str(data_path),
        "repo": str(repo),
        "workers": workers,
        "offline": bool(args.offline),
        "refresh": bool(args.refresh),
        "counts": {
            "products": dres["products"],
            "info": dres["info"],
            "links_total": len(products),
            "cache_hits": cache_hits,
            "network_requests": network_done,
            "verified_pass": verified_pass,
            "cached_pass": cached_pass,
            "failed": verified_fail,
            "site_files_scanned": sres["files_scanned"],
            "site_bytes_scanned": sres["bytes_scanned"],
            "p_pages": sres["p_pages"],
            "orphans": len(sres["orphans"]),
        },
        "timings_s": {k: round(v, 4) for k, v in timings.items()},
        "total_elapsed_s": round(total_elapsed, 4),
        "network": {
            "requests": network_done,
            "wall_s": round(net_elapsed, 4),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
            "max_latency_ms": max(latencies) if latencies else None,
            "requests_per_s": round(network_done / net_elapsed, 1) if net_elapsed > 0 and network_done else None,
            "est_parallelism": (round(network_done * (sum(latencies) / len(latencies)) / 1000 / net_elapsed, 1) if latencies and net_elapsed > 0 else None),
        },
        "issues_total": len(issues),
        "issues": issues,
        "bad_links": bad_links,
        "link_results": {
            pid: {k: r.get(k) for k in ("status", "location_pid", "location_iid", "lptag", "fallback", "ok", "cached", "latency_ms", "error")}
            for pid, r in results.items()
        },
    }

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    c = summary["counts"]
    net = summary["network"]
    print(f"[fast_validate] products={c['products']} info={c['info']} links={c['links_total']} "
          f"| cache_hits={c['cache_hits']} network={c['network_requests']} "
          f"pass={c['verified_pass']}+{c['cached_pass']} fail={c['failed']} "
          f"| site_files={c['site_files_scanned']} ({c['site_bytes_scanned']/1024:.0f} KB) "
          f"p_pages={c['p_pages']} orphans={c['orphans']}")
    print(f"[fast_validate] workers={workers} wall={total_elapsed:.2f}s "
          f"(load {timings['load']*1000:.0f}ms · data {timings['data_checks']*1000:.0f}ms · "
          f"site {timings['site_checks']*1000:.0f}ms · links {timings['link_verify_wall']*1000:.0f}ms "
          f"[network {net['wall_s']:.2f}s, avg {net['avg_latency_ms']}ms/req, {net['requests_per_s']}req/s, 병렬도 x{net['est_parallelism']}])")
    if issues:
        print(f"[fast_validate] ISSUES {len(issues)}:")
        for it in issues[:15]:
            print(f"  - {it['check']}: {it['detail']}")
        if len(issues) > 15:
            print(f"  ... +{len(issues)-15}")
    else:
        print("[fast_validate] ISSUES 0 — 금지어/개인정보/중복 id·productId·itemId/고아 p/ 전부 통과")
    if bad_links:
        print(f"[fast_validate] BAD LINKS {len(bad_links)}:")
        for b in bad_links[:10]:
            print(f"  - {b['id']} {b['link']} status={b['status']} lptag={b['lptag']} err={b['error']}")
    return 1 if issues or bad_links else 0


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ws = here.parent.parent
    ap = argparse.ArgumentParser(description="하루픽 병렬 검증기 (links + forbidden + orphans)")
    ap.add_argument("--repo", default=str(ws / "work/harupick-shop-git"))
    ap.add_argument("--data", default=None, help="기본: {repo}/data/products.json (복사본 지정 가능)")
    ap.add_argument("--cache", default=str(here / "verify_cache.json"))
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--ttl-hours", type=float, default=24.0)
    ap.add_argument("--fail-ttl-min", type=float, default=60.0)
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--refresh", action="store_true", help="캐시 무시하고 전부 재검증")
    ap.add_argument("--no-cache-write", action="store_true")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
