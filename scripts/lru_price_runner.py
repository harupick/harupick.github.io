#!/usr/bin/env python3
"""lru_price_runner.py — 하루픽 안전한 LRU 가격·리뷰 순환 점검 러너

`scripts/lru_queue.py`(회차당 오래된 N종 + 오늘 할인 + TOP 10 우선 선택)와 연동해
1,000종 기준 **하루 4회(회차당 N=250)** 로 오래된 상품부터 순환 갱신하는 스케줄러.

안전장치
  · 지수 백오프   : 일시 오류(타임아웃·5xx·파싱 실패)는 base×2^(n-1) (상한 backoff-max)로 재시도
  · 차단 감지     : HTTP 429/403/503 또는 차단 문구(캡차·Access Denied·비정상 접근 등)가
                    연속 block-threshold 회 나오면 **그 즉시 중단** (남은 항목 요청 0)
                    → 쿨다운(30분×2^사건, 상한 8시간) 기록 후 exit 2
  · 원자적 JSON   : 상태·데이터 저장은 tmp 파일 + fsync + os.replace (중간 크래시에도 기존 파일 보존)
  · 쿨다운 존중   : 쿨다운 중 실행하면 네트워크 0회로 exit 3
  · dry-run       : 네트워크 없이 결정론적 가짜 fetcher로 전체 흐름 검증 (--dry-run)

사용법:
  python3 lru_price_runner.py --repo input/repo --data input/products.json --price-history input/price-history.json \\
      --state queue/lru_runner_state.json --n 250 --dry-run --report reports/lru_runner_dryrun.json
  python3 lru_price_runner.py ... --synthetic 1000 --rounds 4 --dry-run   # 1,000종 합성 4회차 실측
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
STATE_SCHEMA = "harupick.lru-runner-state"
STATE_VERSION = 1
BLOCK_MARKERS = (
    "captcha", "access denied", "unusual traffic", "automated", "robot",
    "비정상", "자동화", "차단", "보안 확인", "로봇이 아닙니다",
)
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_BLOCKED = 2
EXIT_COOLDOWN = 3


# ---------------------------------------------------------------------------
# 원자적 JSON 저장
# ---------------------------------------------------------------------------
def save_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    data = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def load_state(path: Path) -> dict:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(obj, dict) and isinstance(obj.get("lastQueued"), dict):
            obj.setdefault("schema", STATE_SCHEMA)
            obj.setdefault("version", STATE_VERSION)
            return obj
    except Exception:
        pass
    return {"schema": STATE_SCHEMA, "version": STATE_VERSION, "round": 0,
            "lastQueued": {}, "lastChecked": {}, "history": [], "cooldownUntil": None,
            "blockEvents": 0}


# ---------------------------------------------------------------------------
# 응답 판정
# ---------------------------------------------------------------------------
def classify(status, body: str | None = None) -> str:
    """'ok' | 'blocked' | 'transient'."""
    body_l = (body or "").lower()
    if status in (429, 403, 503):
        return "blocked"
    if any(m in body_l for m in BLOCK_MARKERS):
        return "blocked"
    if status is None or status >= 500 or status == 408:
        return "transient"
    if 200 <= status < 300:
        return "ok"
    return "transient"


# ---------------------------------------------------------------------------
# fetcher (dry-run 결정론적 가짜 / 실제 HTTP 자리는 v24 어댑터로 교체)
# ---------------------------------------------------------------------------
def dry_fetcher(item: dict) -> dict:
    """네트워크 없이 결정론적 결과. (price·reviews 는 실제 스냅샷과 다르지 않게 유지)"""
    h = int(hashlib.sha256(item["id"].encode()).hexdigest()[:8], 16)
    return {
        "status": 200,
        "body": "",
        "price": item.get("price"),
        "reviews": (item.get("reviews") or 0) + (h % 3),
        "latency_ms": 0.0,
    }


class Runner:
    def __init__(self, *, data: dict, hist: dict, state_path: Path, queue_dir: Path,
                 n: int = 250, max_attempts: int = 3, backoff_base: float = 2.0,
                 backoff_factor: float = 2.0, backoff_max: float = 60.0,
                 block_threshold: int = 3, cooldown_min: float = 30.0, cooldown_max_h: float = 8.0,
                 polite_delay: float = 0.5, fetcher=None, sleep_fn=time.sleep,
                 clock=None, lq=None, C=None):
        self.data = data
        self.hist = hist
        self.state_path = state_path
        self.queue_dir = queue_dir
        self.n = n
        self.max_attempts = max_attempts
        self.backoff_base = backoff_base
        self.backoff_factor = backoff_factor
        self.backoff_max = backoff_max
        self.block_threshold = block_threshold
        self.cooldown_min = cooldown_min
        self.cooldown_max_h = cooldown_max_h
        self.polite_delay = polite_delay
        self.fetcher = fetcher or dry_fetcher
        self.sleep = sleep_fn
        self.clock = clock or time.time
        self.LQ = lq
        self.C = C

    # -- 유틸 ---------------------------------------------------------------
    def now_iso(self) -> str:
        return datetime.fromtimestamp(self.clock(), KST).isoformat(timespec="seconds")

    def today(self) -> str:
        return datetime.fromtimestamp(self.clock(), KST).date().isoformat()

    def _backoff_delay(self, attempt: int) -> float:
        return min(self.backoff_max, self.backoff_base * (self.backoff_factor ** (attempt - 1)))

    # -- 1회차 --------------------------------------------------------------
    def run_round(self, round_no: int | None = None, apply_updates: bool = False) -> dict:
        st = load_state(self.state_path)
        now = self.clock()
        # 쿨다운 존중
        if st.get("cooldownUntil"):
            try:
                cd = datetime.fromisoformat(st["cooldownUntil"])
                if cd.timestamp() > now:
                    return {"status": "cooldown", "exit": EXIT_COOLDOWN, "cooldownUntil": st["cooldownUntil"],
                            "requests": 0, "round": st.get("round", 0)}
            except ValueError:
                pass
        if round_no is None:
            round_no = int(st.get("round", 0)) + 1
        t0 = time.perf_counter()
        q, new_state = self.LQ.build_queue(self.data, self.hist, self.n, st, round_no, self.today())
        self.queue_dir.mkdir(parents=True, exist_ok=True)
        save_json_atomic(self.queue_dir / f"queue_round{round_no}.json", q)

        ok = failed = retries = 0
        blocked = 0
        consecutive_blocks = 0
        attempted_ids: list[str] = []
        updates: dict[str, dict] = {}
        aborted = None
        requests = 0
        nc = new_state.setdefault("lastChecked", {})
        by_id = {p["id"]: p for p in self.data["products"]}
        for e in q["queue"]:
            pid = e["id"]
            item = by_id.get(pid)
            if item is None:
                failed += 1
                continue
            attempted_ids.append(pid)
            success = False
            attempt = 0
            while attempt < self.max_attempts:
                attempt += 1
                if self.polite_delay and attempt == 1:
                    pass  # polite_delay 는 성공 요청 사이에만 (dry-run 0)
                requests += 1
                try:
                    r = self.fetcher(item)
                except Exception as ex:   # 타임아웃·연결 오류 → 일시 오류 취급
                    r = {"status": None, "body": f"{type(ex).__name__}: {ex}"}
                kind = classify(r.get("status"), r.get("body"))
                if kind == "ok":
                    success = True
                    consecutive_blocks = 0
                    new_price = r.get("price", item.get("price"))
                    new_reviews = r.get("reviews", item.get("reviews"))
                    updates[pid] = {"price": new_price, "reviews": new_reviews}
                    nc[pid] = {
                        "at": self.now_iso(), "ok": True, "price": new_price, "reviews": new_reviews,
                        "attempts": attempt,
                    }
                    break
                if kind == "blocked":
                    blocked += 1
                    consecutive_blocks += 1
                    ent = nc.setdefault(pid, {})
                    ent.update({"at": self.now_iso(), "ok": False, "blocked": True, "status": r.get("status")})
                    if consecutive_blocks >= self.block_threshold:
                        aborted = {"reason": "block_detected", "after_item": pid,
                                   "consecutive_blocks": consecutive_blocks, "status": r.get("status")}
                        break
                    break  # 이 항목은 실패 처리 (재시도하지 않음)
                # transient → 지수 백오프 후 재시도
                if attempt < self.max_attempts:
                    retries += 1
                    delay = self._backoff_delay(attempt)
                    self.sleep(delay)
            if aborted:
                break
            failed += 0 if success else 1
            if success:
                ok += 1
            if self.polite_delay:
                self.sleep(self.polite_delay)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        # 상태 갱신: 이번 회차에 실제로 요청한 항목만 '회차 소비'로 기록.
        # (build_queue 는 큐 전체를 lastQueued 에 찍으므로, 원래 값으로 되돌린 뒤 시도한 항목만 찍는다)
        # 차단 중단 이후 손대지 않은 남은 항목은 소비하지 않음 → 다음 회차에 다시 선정된다.
        new_state["lastQueued"] = dict(st.get("lastQueued") or {})
        for pid in attempted_ids:
            new_state["lastQueued"][pid] = round_no
        new_state["round"] = round_no
        new_state["updatedAt"] = self.now_iso()
        new_state["schema"] = STATE_SCHEMA
        new_state["version"] = STATE_VERSION

        entry = {
            "round": round_no, "at": self.now_iso(), "selected": len(q["queue"]),
            "ok": ok, "failed": failed, "retries": retries, "blocked": blocked,
            "requests": requests, "aborted": bool(aborted), "elapsed_ms": elapsed_ms,
            "byReason": q["summary"]["byReason"],
        }
        new_state.setdefault("history", []).append(entry)
        new_state["history"] = new_state["history"][-200:]

        exit_code = EXIT_OK
        if aborted:
            exit_code = EXIT_BLOCKED
            events = int(st.get("blockEvents", 0)) + 1
            cd_min = min(self.cooldown_max_h * 60, self.cooldown_min * (2 ** (events - 1)))
            new_state["cooldownUntil"] = datetime.fromtimestamp(now + cd_min * 60, KST).isoformat(timespec="seconds")
            new_state["blockEvents"] = events
            entry["cooldownMinutes"] = cd_min
        elif failed and not ok:
            exit_code = EXIT_FAILED
            new_state["cooldownUntil"] = None
        else:
            new_state["cooldownUntil"] = None
            new_state["blockEvents"] = 0

        # 데이터 반영(옵션) + 상태 저장 (원자적)
        if apply_updates and updates and not aborted:
            for pid, up in updates.items():
                for p in self.data["products"]:
                    if p["id"] == pid:
                        if isinstance(up.get("price"), (int, float)):
                            p["price"] = up["price"]
                        if isinstance(up.get("reviews"), int):
                            p["reviews"] = up["reviews"]
                        p["updatedAt"] = self.today()
        save_json_atomic(self.state_path, new_state)
        return {"status": exit_code, "exit": exit_code, "round": round_no, "entry": entry,
                "aborted": aborted, "cooldownUntil": new_state.get("cooldownUntil"),
                "queue_ids": [e["id"] for e in q["queue"]], "updates": updates}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="하루픽 LRU 가격·리뷰 순환 점검 러너 (안전장치 포함)")
    ap.add_argument("--repo", default=str(HERE.parent))   # v24: scripts/ 의 부모 = 저장소 루트
    ap.add_argument("--data", default=None, help="기본: <repo>/data/products.json")
    ap.add_argument("--price-history", default=None, help="기본: <repo>/data/price-history.json")
    ap.add_argument("--state", default=None, help="기본: <repo>/.build-cache/lru_runner_state.json")
    ap.add_argument("--queue-dir", default=None, help="기본: state 옆 queue/")
    ap.add_argument("--n", type=int, default=250, help="회차당 오염도 낮은 N종 (1,000종÷4회=250 권장)")
    ap.add_argument("--rounds", type=int, default=1, help="연속 실행할 회차 수 (dry-run 시뮬레이션)")
    ap.add_argument("--max-attempts", type=int, default=3)
    ap.add_argument("--backoff-base", type=float, default=2.0)
    ap.add_argument("--backoff-max", type=float, default=60.0)
    ap.add_argument("--block-threshold", type=int, default=3)
    ap.add_argument("--cooldown-min", type=float, default=30.0)
    ap.add_argument("--polite-delay", type=float, default=0.5)
    ap.add_argument("--dry-run", action="store_true", help="네트워크 없이 가짜 fetcher로 실행")
    ap.add_argument("--synthetic", type=int, default=0, help="합성 종수(예: 1000) 데이터로 실행")
    ap.add_argument("--apply", action="store_true", help="성공한 가격·리뷰를 --data 에 원자적 반영")
    ap.add_argument("--report", default=None)
    ap.add_argument("--backoff-scale", type=float, default=1.0, help="테스트용: sleep 배율(0=즉시)")
    args = ap.parse_args(argv)

    repo_scripts = Path(args.repo).resolve() / "scripts"
    sys.path.insert(0, str(repo_scripts))
    import lru_queue as LQ  # noqa: E402
    import common as C  # noqa: E402

    repo_root = Path(args.repo).resolve()
    data_path = Path(args.data).resolve() if args.data else repo_root / "data" / "products.json"
    hist_path = Path(args.price_history).resolve() if args.price_history else repo_root / "data" / "price-history.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    hist = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.is_file() else {}
    if args.synthetic:
        data, hist = LQ.synthesize(data, args.synthetic)

    state_path = Path(args.state).resolve() if args.state else repo_root / ".build-cache" / "lru_runner_state.json"
    queue_dir = Path(args.queue_dir).resolve() if args.queue_dir else state_path.parent / "queue"

    slept: list[float] = []

    def sleep_fn(sec: float):
        slept.append(round(sec, 3))
        if args.backoff_scale > 0:
            time.sleep(sec * args.backoff_scale)

    if not args.dry_run:
        # 실제 HTTP fetcher 는 fast_validate_v2 의 keep-alive 풀 재사용 어댑터로 교체할 자리.
        # 가짜 fetcher 로 실제 데이터(products.json)를 덮어쓰지 않도록 dry-run 만 허용한다.
        print("[lru_runner] 실네트워크 fetcher 미연결 — 지금은 --dry-run 만 지원합니다.", file=sys.stderr)
        return 4
    fetcher = dry_fetcher
    runner = Runner(data=data, hist=hist, state_path=state_path, queue_dir=queue_dir, n=args.n,
                    max_attempts=args.max_attempts, backoff_base=args.backoff_base,
                    backoff_max=args.backoff_max, block_threshold=args.block_threshold,
                    cooldown_min=args.cooldown_min, polite_delay=0.0 if args.dry_run else args.polite_delay,
                    fetcher=fetcher, sleep_fn=sleep_fn, lq=LQ, C=C)

    t0 = time.perf_counter()
    rounds = []
    exit_code = EXIT_OK
    for i in range(args.rounds):
        res = runner.run_round(apply_updates=args.apply)
        rounds.append(res)
        print(f"[lru_runner] round {res['round']} exit={res['exit']} status={res['status']} "
              + (f"selected={res['entry']['selected']} ok={res['entry']['ok']} failed={res['entry']['failed']} "
                 f"retries={res['entry']['retries']} blocked={res['entry']['blocked']} {res['entry']['elapsed_ms']}ms"
                 if 'entry' in res else f"(cooldownUntil={res.get('cooldownUntil')})"))
        exit_code = res["exit"]
        if exit_code in (EXIT_BLOCKED, EXIT_COOLDOWN):
            break
    if args.apply:
        data["counts"] = data.get("counts", {})
        save_json_atomic(data_path, data)
    wall = time.perf_counter() - t0
    if args.report:
        rep = {"schema": "harupick.lru-runner-run", "generatedAt": runner.now_iso(),
               "n": args.n, "rounds": len(rounds), "exit": exit_code,
               "dryRun": bool(args.dry_run), "synthetic": args.synthetic,
               "wall_ms": round(wall * 1000, 2),
               "totalSelected": sum(r.get("entry", {}).get("selected", 0) for r in rounds),
               "totalRequests": sum(r.get("entry", {}).get("requests", 0) for r in rounds),
               "totalRetries": sum(r.get("entry", {}).get("retries", 0) for r in rounds),
               "roundSummaries": [r.get("entry") or {"round": r.get("round"), "status": r["status"]} for r in rounds],
               "sleeps": slept}
        save_json_atomic(Path(args.report).resolve(), rep)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
