#!/usr/bin/env python3
"""fast_validate_v2.py — 하루픽 2세대 초고속 링크 검증기 (Keep-Alive 풀 + 동적 워커 16~24 + --changed-only)

1세대 `fast_validate.py`(ThreadPoolExecutor 12 + urllib.request, 요청마다 새 TLS 핸드셰이크)와
같은 검사 항목·같은 판정 기준을 유지하면서 네트워크 계층만 2세대로 교체한다.

  · Keep-Alive 커넥션 풀 : 호스트별 `http.client.HTTPSConnection` 재사용 (TLS 핸드셰이크 1회/스레드)
                           응답 본문을 끝까지 읽어 소켓을 반납(`resp.read()`), `Connection: close`·오류 시 폐기
  · 동적 워커 16~24      : in-flight 상한을 16에서 시작해 0.25초마다 최근 창의 오류율·지연을 보고 16~24 조절
  · --changed-only       : 상태 파일(verify_state.json)의 콘텐츠 해시(sha256)가 같은 링크는 네트워크 0회 스킵
                           (변경·신규 링크만 검증 — ETag/If-Modified-Since 식 조건부 검증의 로컬 해시 버전)
  · 24h TTL 캐시         : 1세대 verify_cache.json 과 같은 스키마(그대로 호환·드롭인 교체 가능)
  · 로컬 검사            : 금지어/개인정보·중복 id/productId/itemId·고아 /p/·detailPage 매핑은
                           1세대 fast_validate 의 check_data / check_site 를 그대로 import 해 동일 판정

사용법 (저장소는 읽기 전용 — 캐시·상태 파일만 쓴다):
  python3 scripts/fast_validate_v2.py --workers auto --refresh --json-out /tmp/v2.json
  python3 scripts/fast_validate_v2.py --workers auto --changed-only --state .build-cache/verify_state.json
  python3 scripts/fast_validate_v2.py --workers 12 --offline
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import queue
import re
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import fast_validate as fv1  # 1세대 로컬 검사(check_data/check_site)·상수 재사용  # noqa: E402

UA_DESKTOP = fv1.UA_DESKTOP
STATE_SCHEMA = "harupick.verify-state"
STATE_VERSION = 1


# ---------------------------------------------------------------------------
# Keep-Alive 커넥션 풀
# ---------------------------------------------------------------------------
class _HostPool:
    """호스트 1개용 keep-alive 연결 풀 (LIFO — 최근에 쓴 따뜻한 연결부터 재사용)."""

    def __init__(self, host: str, port: int, timeout: float, max_idle: int = 64):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._idle: queue.LifoQueue = queue.LifoQueue(maxsize=max_idle)
        self._ssl = ssl.create_default_context()
        self._lock = threading.Lock()
        self.created = 0
        self.reused = 0
        self.recycled = 0   # 오류·close 응답으로 버린 연결
        self.failed = 0

    def _new(self):
        with self._lock:
            self.created += 1
        return http.client.HTTPSConnection(
            self.host, self.port, timeout=self.timeout, context=self._ssl
        )

    def acquire(self):
        try:
            conn = self._idle.get_nowait()
        except queue.Empty:
            return self._new()
        with self._lock:
            self.reused += 1
        return conn

    def release(self, conn, reusable: bool):
        if reusable and conn.sock is not None:
            try:
                self._idle.put_nowait(conn)
                return
            except queue.Full:
                pass
        self._close(conn)

    def _close(self, conn):
        try:
            conn.close()
        except Exception:
            pass
        with self._lock:
            self.recycled += 1

    def discard(self, conn):
        self._close(conn)


_FALLBACK_RE = re.compile(r"coupang\.com/?(?:\?|$)")


def _is_fallback(loc: str | None) -> bool:
    return bool(loc and ("/np/search" in loc or _FALLBACK_RE.search(loc)))


def _parse_target(url: str):
    u = urllib.parse.urlsplit(url)
    scheme = (u.scheme or "").lower()
    host = u.hostname or ""
    port = u.port or (443 if scheme == "https" else 80)
    path = u.path or "/"
    if u.query:
        path += "?" + u.query
    return scheme, host, port, path


def _raw_request(pool: _HostPool, method: str, path: str):
    """Keep-Alive 연결로 요청 1회. (status, headers, error, reusable)."""
    conn = pool.acquire()
    reusable = False
    try:
        conn.request(method, path, headers={
            "User-Agent": UA_DESKTOP, "Accept": "*/*", "Accept-Language": "ko-KR,ko;q=0.9",
            "Connection": "keep-alive",
        })
        resp = conn.getresponse()
        resp.read()   # 본문을 끝까지 읽어야 소켓이 재사용 가능 상태가 된다
        headers = {k.lower(): v for k, v in resp.getheaders()}
        status = resp.status
        reusable = (not resp.will_close) and headers.get("connection", "").lower() != "close"
        return status, headers, None, reusable
    except Exception as e:  # timeout / RemoteDisconnected / SSL ...
        with pool._lock:
            pool.failed += 1
        return None, {}, f"{type(e).__name__}: {e}", False
    finally:
        if reusable:
            pool.release(conn, True)
        else:
            pool.discard(conn)


def verify_one_v2(url: str, pools: dict, timeout: float) -> dict:
    """1세대 verify_one 과 동일한 판정(302 + productId + lptag + 비 fallback)."""
    t0 = time.perf_counter()
    scheme, host, port, path = _parse_target(url)
    if scheme not in ("http", "https") or not host:
        return {"status": None, "location_pid": None, "location_iid": None, "lptag": False,
                "fallback": False, "ok": False, "latency_ms": 0.0, "error": "bad url",
                "conn_reused": False}
    if scheme != "https":
        # http 링크는 1세대 경로로 폴백 (실제 데이터는 전부 https)
        status, loc, err = fv1.head_redirect(url, timeout=timeout)
        pid, iid = C.extract_coupang_ids(loc or "")
        lptag = bool(loc and "lptag=AF9494671" in loc)
        fallback = _is_fallback(loc)
        return {"status": status, "location_pid": pid, "location_iid": iid, "lptag": lptag,
                "fallback": fallback, "ok": bool(status == 302 and pid and lptag and not fallback),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "error": err,
                "conn_reused": False}
    key = (host, port)
    pool = pools.get(key)
    if pool is None:
        pool = _HostPool(host, port, timeout)
        pools[key] = pool
    reused_before = pool.reused
    status, headers, err, reusable = _raw_request(pool, "HEAD", path)

    # 1세대와 같은 기준: 상태코드 200/3xx 가 아니면 1회 더 시도하는 게 아니라,
    # 405/501/403(HEAD 미지원)이면 GET 으로 1회 재시도
    if status is not None and status not in (301, 302, 303, 307, 308) and status >= 400:
        status2, headers2, err2, reusable2 = _raw_request(pool, "GET", path)
        if status2 is not None:
            status, headers, err = status2, headers2, err2
        # GET 시도 결과가 성공이면 그 값 사용, 아니면 원래 HEAD 결과 유지
    loc = headers.get("location")
    ms = round((time.perf_counter() - t0) * 1000, 1)
    pid, iid = C.extract_coupang_ids(loc or "")
    lptag = bool(loc and "lptag=AF9494671" in loc)
    fallback = _is_fallback(loc)
    ok = bool(status == 302 and pid and lptag and not fallback)
    return {"status": status, "location_pid": pid, "location_iid": iid, "lptag": lptag,
            "fallback": fallback, "ok": ok, "latency_ms": ms, "error": err,
            "conn_reused": pool.reused > reused_before}


# ---------------------------------------------------------------------------
# 동적 워커 게이트 (16~24)
# ---------------------------------------------------------------------------
class AdaptiveGate:
    """in-flight 상한을 lo~hi 사이에서 조절하는 게이트.

    limit 은 0.25초마다 최근 완료 창(최대 60건)의 오류율·평균 지연을 보고:
      · 오류 0 & 평균 < slow_ms            → +2 (최대 hi)
      · 오류율 ≥ err_pct 또는 평균 > slow_ms → -2 (최소 lo)
    """

    def __init__(self, lo: int, hi: int, slow_ms: float = 1200.0, err_pct: float = 3.0):
        self.lo, self.hi = lo, hi
        self.slow_ms = slow_ms
        self.err_pct = err_pct
        self._cond = threading.Condition()
        self._limit = lo
        self._inflight = 0
        from collections import deque
        self._recent = deque(maxlen=60)
        self._lock = threading.Lock()
        self.trace: list[dict] = []

    @property
    def limit(self) -> int:
        return self._limit

    def acquire(self):
        with self._cond:
            while self._inflight >= self._limit:
                self._cond.wait(timeout=0.2)
            self._inflight += 1

    def release(self, ok: bool, latency_ms: float, hard_error: bool):
        with self._cond:
            self._inflight -= 1
            self._cond.notify_all()
        with self._lock:
            self._recent.append((ok, latency_ms, hard_error))

    def tune(self, done: int) -> int:
        with self._lock:
            if len(self._recent) < 8:
                return self._limit
            items = list(self._recent)
        n = len(items)
        errs = sum(1 for ok, ms, hard in items if (not ok) or hard)
        avg = sum(ms for _, ms, _ in items) / n
        err_pct = errs / n * 100.0
        new = self._limit
        if errs == 0 and avg < self.slow_ms and self._limit < self.hi:
            new = min(self.hi, self._limit + 2)
        elif (err_pct >= self.err_pct or avg > self.slow_ms) and self._limit > self.lo:
            new = max(self.lo, self._limit - 2)
        if new != self._limit:
            with self._cond:
                self._limit = new
                self._cond.notify_all()
            with self._lock:
                self.trace.append({"t": round(time.perf_counter(), 2), "done": done,
                                   "limit": new, "avg_ms": round(avg, 1), "err_pct": round(err_pct, 1)})
        return new


# ---------------------------------------------------------------------------
# 상태 파일 (--changed-only 용 콘텐츠 해시)
# ---------------------------------------------------------------------------
def _link_fingerprint(link: str, product: dict) -> str:
    """링크 + 상품 수정일(updatedAt)을 묶은 짧은 콘텐츠 해시."""
    raw = f"{link}|{product.get('updatedAt') or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def load_state(path: Path) -> dict:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and isinstance(obj.get("links"), dict):
            return obj
    except Exception:
        pass
    return {"schema": STATE_SCHEMA, "version": STATE_VERSION, "links": {}}


def save_json_atomic(path: Path, payload: dict) -> None:
    """tmp 파일 + fsync + os.replace (중간 크래시에도 기존 파일 보존)."""
    import os
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    data = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def run(args) -> int:
    repo = Path(args.repo).resolve()
    data_path = Path(args.data).resolve() if args.data else repo / "data" / "products.json"
    cache_path = Path(args.cache).resolve()
    state_path = Path(args.state).resolve() if args.state else cache_path.with_name("verify_state.json")
    t_start = time.perf_counter()
    timings: dict[str, float] = {}

    # ---- 0) load
    t = time.perf_counter()
    data = json.loads(data_path.read_text(encoding="utf-8"))
    cache_old = {} if args.refresh else C.load_verify_cache(cache_path)
    state_old = load_state(state_path) if args.changed_only else {"links": {}}
    timings["load"] = time.perf_counter() - t

    # ---- 1) data local checks (1세대 그대로)
    t = time.perf_counter()
    dres = fv1.check_data(data)
    timings["data_checks"] = time.perf_counter() - t
    issues: list[dict] = list(dres["issues"])

    # ---- 2) site checks (1세대 그대로 — workers 상한 사용)
    t = time.perf_counter()
    site_workers = args.workers if isinstance(args.workers, int) else args.max_workers
    sres = fv1.check_site(repo, data, max(1, min(int(site_workers), 24)))
    timings["site_checks"] = time.perf_counter() - t
    issues.extend(sres["issues"])

    # ---- 3) 링크 검증
    t = time.perf_counter()
    now = time.time()
    ttl = float(args.ttl_hours) * 3600.0
    fail_ttl = float(args.fail_ttl_min) * 60.0
    products = [p for p in data.get("products", []) if p.get("kind") == "ad"]
    by_id = {p["id"]: p for p in products}
    cache_new: dict[str, dict] = dict(cache_old)
    state_links: dict[str, dict] = dict(state_old.get("links") or {})
    results: dict[str, dict] = {}
    to_check: list[tuple[str, str]] = []
    cache_hits = 0
    unchanged_skipped = 0
    changed_detected = 0

    for p in products:
        link = p.get("link")
        if not isinstance(link, str) or not C.COUPANG_RE.match(link):
            continue
        fp = _link_fingerprint(link, p)
        if args.changed_only:
            ent = state_links.get(link)
            if isinstance(ent, dict) and ent.get("fp") == fp:
                unchanged_skipped += 1
                # 지난 결과(ok/status/pid…)를 results 에 그대로 반영
                prev = ent.get("result") or {}
                results[p["id"]] = dict(prev, cached=True, cached_age_s=round(now - float(ent.get("checked_at", now)), 1),
                                         skip_reason="unchanged")
                continue
            changed_detected += 1
            to_check.append((p["id"], link))
            continue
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
        else:
            to_check.append((p["id"], link))

    limit_note = (f"fixed {args.workers}" if isinstance(args.workers, int)
                  else f"auto {args.min_workers}-{args.max_workers}")
    network_done = 0
    net_t0 = time.perf_counter()
    pools: dict = {}
    gate_trace: list[dict] = []
    conn_stats: dict = {}
    stop_reason = None
    hard_error_streak = 0
    if args.offline:
        for p in products:
            if p["id"] not in results:
                results[p["id"]] = {"ok": None, "skipped": "offline"}
    elif to_check:
        if isinstance(args.workers, int):
            lo = hi = max(1, int(args.workers))
        else:
            lo, hi = int(args.min_workers), int(args.max_workers)
        gate = AdaptiveGate(lo, hi, slow_ms=float(args.slow_ms), err_pct=float(args.err_pct))
        lock = threading.Lock()
        consecutive_hard = 0

        def work(pid_link):
            nonlocal consecutive_hard
            pid, link = pid_link
            gate.acquire()
            try:
                r = verify_one_v2(link, pools, timeout=args.timeout)
            except Exception as e:  # 방어적
                r = {"status": None, "location_pid": None, "location_iid": None, "lptag": False,
                     "fallback": False, "ok": False, "latency_ms": 0.0, "error": f"{type(e).__name__}: {e}",
                     "conn_reused": False}
            hard = r.get("status") is None
            gate.release(bool(r.get("ok")), float(r.get("latency_ms") or 0), hard)
            with lock:
                if hard:
                    consecutive_hard += 1
                else:
                    consecutive_hard = 0
            return pid, link, r

        with ThreadPoolExecutor(max_workers=hi) as ex:
            futs = [ex.submit(work, pl) for pl in to_check]
            ctrl_stop = threading.Event()

            def controller():
                last_done = -1
                while not ctrl_stop.wait(0.25):
                    with lock:
                        done = network_done
                    if done != last_done:
                        gate.tune(done)
                        gate_trace.append({"t": round(time.perf_counter() - net_t0, 2), "done": done,
                                           "limit": gate.limit})
                        last_done = done
            ctrl = threading.Thread(target=controller, daemon=True)
            ctrl.start()
            for fut in as_completed(futs):
                pid, link, r = fut.result()
                if r.get("error") and r.get("status") is None and stop_reason is None and consecutive_hard >= int(args.abort_after_errors):
                    stop_reason = f"{consecutive_hard} consecutive network errors: {r.get('error')}"
                if stop_reason is not None and not args.ignore_abort:
                    continue  # 이미 제출된 작업은 결과만 버리고 기록하지 않음(남은 것은 취소 못 함)
                network_done += 1
                r2 = dict(r, checked_at=now, checkedDate=C.today_kst(), cached=False)
                cache_new[link] = {k: v for k, v in r2.items() if k not in ("cached",)}
                state_links[link] = {"fp": _link_fingerprint(link, by_id.get(pid, {})),
                                     "checked_at": now, "ok": r.get("ok"), "result": cache_new[link]}
                results[pid] = r2
            ctrl_stop.set()
    net_elapsed = time.perf_counter() - net_t0
    timings["link_verify_wall"] = time.perf_counter() - t
    timings["link_network_wall"] = net_elapsed if to_check else 0.0

    for key, pool in pools.items():
        conn_stats[f"{key[0]}:{key[1]}"] = {
            "connections_created": pool.created, "reused": pool.reused,
            "recycled": pool.recycled, "failed": pool.failed,
            "reuse_rate": round(pool.reused / max(1, pool.reused + pool.created), 4),
        }
    reuse_rate = (sum(v["reused"] for v in conn_stats.values())
                  / max(1, sum(v["reused"] + v["connections_created"] for v in conn_stats.values())))

    # ---- 집계 (1세대와 동일)
    bad_links: list[dict] = []
    pid_to_ids: dict[str, list[str]] = {}
    iid_to_ids: dict[str, list[str]] = {}
    verified_pass = verified_fail = cached_pass = 0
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
        ident = C.resolve_identity_from_cache(link, cache_new, p)
        if ident.get("productId") and r.get("location_pid") and str(ident["productId"]) != str(r["location_pid"]):
            issues.append({"check": "pid_mismatch",
                           "detail": f"{p['id']}: field pid {ident['productId']} != redirect {r['location_pid']}"})
    for pid, ids in sorted({k: v for k, v in pid_to_ids.items() if len(v) > 1}.items()):
        issues.append({"check": "dup_productId", "detail": f"productId {pid} ← {ids}"})
    for iid, ids in sorted({k: v for k, v in iid_to_ids.items() if len(v) > 1}.items()):
        issues.append({"check": "dup_itemId", "detail": f"itemId {iid} ← {ids}"})

    # ---- 캐시·상태 저장 (원자적)
    if not args.offline and not args.no_cache_write and network_done > 0:
        payload = {
            "schema": "harupick.verify-cache", "version": 1,
            "updatedAt": C.now_kst().isoformat(timespec="seconds"),
            "ttlHours": float(args.ttl_hours), "entries": cache_new,
        }
        save_json_atomic(cache_path, payload)
    if (args.changed_only or args.write_state) and not args.no_state_write and (network_done > 0 or changed_detected > 0):
        save_json_atomic(state_path, {
            "schema": STATE_SCHEMA, "version": STATE_VERSION,
            "updatedAt": C.now_kst().isoformat(timespec="seconds"),
            "links": state_links,
        })

    total_elapsed = time.perf_counter() - t_start
    latencies = [r["latency_ms"] for r in results.values() if not r.get("cached") and r.get("latency_ms") is not None]
    summary = {
        "schema": "harupick.fast-validate-report", "version": 2, "engine": "v2-keepalive",
        "generatedAt": C.now_kst().isoformat(timespec="seconds"),
        "data": str(data_path), "repo": str(repo),
        "workers": args.workers if isinstance(args.workers, int) else limit_note,
        "offline": bool(args.offline), "refresh": bool(args.refresh),
        "changedOnly": bool(args.changed_only),
        "counts": {
            "products": dres["products"], "info": dres["info"], "links_total": len(products),
            "cache_hits": cache_hits, "unchanged_skipped": unchanged_skipped, "changed_detected": changed_detected,
            "network_requests": network_done, "verified_pass": verified_pass, "cached_pass": cached_pass,
            "failed": verified_fail, "site_files_scanned": sres["files_scanned"],
            "site_bytes_scanned": sres["bytes_scanned"], "p_pages": sres["p_pages"], "orphans": len(sres["orphans"]),
        },
        "timings_s": {k: round(v, 4) for k, v in timings.items()},
        "total_elapsed_s": round(total_elapsed, 4),
        "network": {
            "requests": network_done, "wall_s": round(net_elapsed, 4),
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
            "max_latency_ms": max(latencies) if latencies else None,
            "requests_per_s": round(network_done / net_elapsed, 1) if net_elapsed > 0 and network_done else None,
            "est_parallelism": (round(network_done * (sum(latencies) / len(latencies)) / 1000 / net_elapsed, 1)
                                if latencies and net_elapsed > 0 else None),
            "keepalive": {"pools": conn_stats, "reuse_rate": round(reuse_rate, 4),
                          "connections_created": sum(v["connections_created"] for v in conn_stats.values()),
                          "recycled": sum(v["recycled"] for v in conn_stats.values()),
                          "failed": sum(v["failed"] for v in conn_stats.values())},
            "dynamic_workers": {"mode": limit_note, "final_limit": gate_trace[-1]["limit"] if gate_trace else None,
                                "trace": gate_trace[-40:]},
            "abort": stop_reason,
        },
        "issues_total": len(issues), "issues": issues, "bad_links": bad_links,
        "link_results": {
            pid: {k: r.get(k) for k in ("status", "location_pid", "location_iid", "lptag", "fallback",
                                         "ok", "cached", "latency_ms", "error", "conn_reused")}
            for pid, r in results.items()
        },
    }
    if args.json_out:
        save_json_atomic(Path(args.json_out), summary)

    c = summary["counts"]
    net = summary["network"]
    ka = net["keepalive"]
    print(f"[fast_validate_v2] products={c['products']} links={c['links_total']} | cache_hits={c['cache_hits']} "
          f"changed={c['changed_detected']} unchanged_skipped={c['unchanged_skipped']} network={c['network_requests']} "
          f"pass={c['verified_pass']}+{c['cached_pass']} fail={c['failed']}")
    print(f"[fast_validate_v2] workers={summary['workers']} wall={total_elapsed:.3f}s (links {timings['link_verify_wall']*1000:.0f}ms "
          f"[network {net['wall_s']:.3f}s, avg {net['avg_latency_ms']}ms/req, {net['requests_per_s']}req/s, "
          f"병렬도 x{net['est_parallelism']}]) keep-alive reused={ka['reuse_rate']*100:.1f}% "
          f"(created {ka['connections_created']} / recycled {ka['recycled']} / failed {ka['failed']})")
    if issues:
        print(f"[fast_validate_v2] ISSUES {len(issues)}:")
        for it in issues[:15]:
            print(f"  - {it['check']}: {it['detail']}")
    else:
        print("[fast_validate_v2] ISSUES 0")
    if bad_links:
        print(f"[fast_validate_v2] BAD LINKS {len(bad_links)}:")
        for b in bad_links[:10]:
            print(f"  - {b['id']} {b['link']} status={b['status']} lptag={b['lptag']} err={b['error']}")
    if stop_reason:
        print(f"[fast_validate_v2] ABORTED: {stop_reason}")
        return 2
    return 1 if issues or bad_links else 0


def _workers_arg(v: str):
    if str(v).strip().lower() in ("auto", "0"):
        return "auto"
    return int(v)


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="하루픽 2세대 검증기 (Keep-Alive + 동적 워커 + changed-only)")
    ap.add_argument("--repo", default=str(here.parent))   # v24: scripts/ 옆 = 저장소 루트
    ap.add_argument("--data", default=None)
    ap.add_argument("--cache", default=str(here / "verify_cache.json"))
    ap.add_argument("--state", default=None, help="changed-only 상태 파일 (기본: cache 옆 verify_state.json)")
    ap.add_argument("--workers", type=_workers_arg, default="auto",
                    help="정수(고정) 또는 auto(동적 16~24)")
    ap.add_argument("--min-workers", type=int, default=16)
    ap.add_argument("--max-workers", type=int, default=24)
    ap.add_argument("--slow-ms", type=float, default=1200.0, help="동적 워커 축소 기준 평균 지연")
    ap.add_argument("--err-pct", type=float, default=3.0, help="동적 워커 축소 기준 오류율(%)")
    ap.add_argument("--abort-after-errors", type=int, default=15, help="연속 네트워크 오류 N회면 중단")
    ap.add_argument("--ignore-abort", action="store_true")
    ap.add_argument("--changed-only", action="store_true", help="콘텐츠 해시가 바뀐 링크만 검증")
    ap.add_argument("--ttl-hours", type=float, default=24.0)
    ap.add_argument("--fail-ttl-min", type=float, default=60.0)
    ap.add_argument("--timeout", type=float, default=15.0)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-cache-write", action="store_true")
    ap.add_argument("--no-state-write", action="store_true")
    ap.add_argument("--write-state", action="store_true", help="changed-only 가 아니어도 상태 파일 갱신")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
