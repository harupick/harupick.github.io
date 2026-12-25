#!/usr/bin/env python3
"""lru_queue.py — 순환 점검(LRU) 큐 생성기 (1,000종에서도 전수 스캔 0)

매 회차 점검할 N종(기본 50종)을 JSON 큐로 뽑는다.
우선순위:
  1) '오늘 할인 중' — price-history 최신 스냅샷에서 직전 대비 가격이 내린 상품 (할인율 높은 순)
  2) TOP 10       — 리뷰 수 상위 10종 (리뷰 많은 순)
  3) 나머지       — LRU: 한 번도 큐에 없던 상품 → 마지막 큐 회차가 가장 오래된 상품 →
                     checkedDate(updatedAt·toss.checkedDate 중 더 오래된 날) 오래된 순

사용법:
  python3 lru_queue.py \
      --src work/perf-engine-20261225/input/products.json \
      --price-history work/perf-engine-20261225/input/price-history.json \
      --n 50 --out work/perf-engine-20261225/queue/queue_round1.json \
      --state work/perf-engine-20261225/queue/lru_state.json --commit \
      --simulate 24 --synthetic 1000 --report-dir work/perf-engine-20261225/reports
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SCHEMA = "harupick.lru-queue"
VERSION = 1


def _age_days(checked: str | None, today: str) -> int | None:
    if not checked:
        return None
    try:
        return (date.fromisoformat(today) - date.fromisoformat(checked)).days
    except ValueError:
        return None


def prepare_items(data: dict, today: str) -> list[dict]:
    items = []
    for p in data.get("products", []):
        if p.get("kind") != "ad":
            continue
        checked = C.checked_date_of(p)
        t = p.get("toss") if isinstance(p.get("toss"), dict) else {}
        items.append({
            "id": p["id"],
            "title": p.get("name"),
            "cat": p.get("cat"),
            "price": p.get("price"),
            "reviews": p.get("reviews"),
            "checkedDate": checked,
            "updatedAt": p.get("updatedAt"),
            "tossCheckedDate": t.get("checkedDate") if C.valid_date(t.get("checkedDate")) else None,
            "ageDays": _age_days(checked, today),
            "link": p.get("link"),
        })
    return items


def compute_priority(items: list[dict], hist: dict, n: int) -> tuple[list[dict], list[str], str | None]:
    """(priority entry list, top10 ids, dealDate)."""
    trends, deal_date = C.price_trends(hist)
    by_id = {it["id"]: it for it in items}

    deals = []
    for pid, delta in trends.items():
        if delta < 0 and pid in by_id:
            prev = (by_id[pid].get("price") or 0) - delta
            pct = round((-delta) / prev * 100, 1) if prev else 0.0
            deals.append((pct, -delta, pid))
    deals.sort(key=lambda x: (-x[0], -x[1], x[2]))

    top = sorted(
        [it for it in items if isinstance(it.get("reviews"), int)],
        key=lambda it: (-it["reviews"], it["id"]),
    )[:10]
    top10_ids = [it["id"] for it in top]

    priority: list[dict] = []
    seen: set[str] = set()
    for pct, drop, pid in deals:
        it = dict(by_id[pid])
        it.update({"reason": "deal", "dealDropWon": drop, "dealPct": pct,
                   "tags": ["deal"] + (["top10"] if pid in top10_ids else [])})
        priority.append(it)
        seen.add(pid)
    for pid in top10_ids:
        if pid in seen:
            continue
        it = dict(by_id[pid])
        it.update({"reason": "top10", "dealDropWon": 0, "dealPct": 0.0, "tags": ["top10"]})
        priority.append(it)
        seen.add(pid)
    return priority[:n], top10_ids, deal_date


def build_queue(data: dict, hist: dict, n: int, state: dict | None, round_no: int, today: str) -> tuple[dict, dict]:
    """큐 1회차 생성. (queue_result, new_state) 반환 — state 는 변경하지 않는다."""
    items = prepare_items(data, today)
    by_id = {it["id"]: it for it in items}
    last_queued = dict((state or {}).get("lastQueued") or {})
    priority_all, top10_ids, deal_date = compute_priority(items, hist, max(n, len(items)))
    priority_overflow = max(0, len(priority_all) - n)
    priority = priority_all[:n]
    picked_ids = {it["id"] for it in priority_all}
    remaining = [it for it in items if it["id"] not in picked_ids]

    def lru_key(it: dict):
        lq = last_queued.get(it["id"])
        return (lq is not None, lq if lq is not None else 0,
                it.get("checkedDate") or "9999-99-99", -(it.get("reviews") or 0), it["id"])

    remaining.sort(key=lru_key)
    take = max(0, n - len(priority))
    for it in remaining[:take]:
        e = dict(it)
        e.update({"reason": "lru", "dealDropWon": 0, "dealPct": 0.0, "tags": []})
        priority.append(e)
    # 큐 안 순서: deal → top10 → lru (각 그룹 내 정렬 유지)
    order = {"deal": 0, "top10": 1, "lru": 2}
    queue = sorted(enumerate(priority), key=lambda t: (order[t[1]["reason"]], t[0]))
    out_items = []
    for rank, (_, e) in enumerate(queue, 1):
        out_items.append({
            "rank": rank,
            "id": e["id"],
            "reason": e["reason"],
            "tags": e.get("tags", []),
            "title": e.get("title"),
            "cat": e.get("cat"),
            "price": e.get("price"),
            "reviews": e.get("reviews"),
            "dealDropWon": e.get("dealDropWon", 0),
            "dealPct": e.get("dealPct", 0.0),
            "checkedDate": e.get("checkedDate"),
            "ageDays": e.get("ageDays"),
            "tossCheckedDate": e.get("tossCheckedDate"),
            "updatedAt": e.get("updatedAt"),
            "lastQueuedRound": last_queued.get(e["id"]),
            "link": e.get("link"),
        })

    new_state = copy.deepcopy(state or {})
    nl = dict(new_state.get("lastQueued") or {})
    for e in out_items:
        nl[e["id"]] = round_no
    new_state["lastQueued"] = nl
    new_state["round"] = round_no

    counts = {"deal": 0, "top10": 0, "lru": 0}
    for e in out_items:
        counts[e["reason"]] += 1
    result = {
        "schema": SCHEMA,
        "version": VERSION,
        "generatedAt": C.now_kst().isoformat(timespec="seconds"),
        "today": today,
        "dealDate": deal_date,
        "round": round_no,
        "n": n,
        "totalProducts": len(items),
        "summary": {
            "selected": len(out_items),
            "byReason": counts,
            "deals": [e["id"] for e in out_items if e["reason"] == "deal"],
            "top10": top10_ids,
            "neverQueuedBefore": sum(1 for e in out_items if e["lastQueuedRound"] is None),
            "priorityOverflow": priority_overflow,
            "fullScanWouldBe": len(items),
            "scanReductionPct": round((1 - len(out_items) / len(items)) * 100, 1) if items else 0.0,
        },
        "queue": out_items,
        # 인덱스: id → 큐 내 순번 (검증 스크립트가 O(1) 로 확인)
        "idSet": {e["id"]: e["rank"] for e in out_items},
    }
    return result, new_state


def simulate(data: dict, hist: dict, n: int, rounds: int, today: str) -> dict:
    """rounds 회차를 메모리에서 순환 실행 → 커버리지·공백 통계."""
    items = prepare_items(data, today)
    total = len(items)
    state = {"round": 0, "lastQueued": {}}
    per_round = []
    selection_rounds: dict[str, list[int]] = {it["id"]: [] for it in items}
    t0 = time.perf_counter()
    for r in range(1, rounds + 1):
        q, state = build_queue(data, hist, n, state, r, today)
        ids = [e["id"] for e in q["queue"]]
        for pid in ids:
            selection_rounds[pid].append(r)
        per_round.append({
            "round": r,
            "selected": len(ids),
            "deal": q["summary"]["byReason"]["deal"],
            "top10": q["summary"]["byReason"]["top10"],
            "lru": q["summary"]["byReason"]["lru"],
            "uniqueCoveredSoFar": sum(1 for v in selection_rounds.values() if v),
        })
    elapsed = time.perf_counter() - t0
    rounds_to_full = next((pr["round"] for pr in per_round if pr["uniqueCoveredSoFar"] == total), None)
    never = [pid for pid, v in selection_rounds.items() if not v]
    # 같은 상품 재선택 간격 (연속 두 선택 회차 차이) — 우선순위 상품은 매 회차라 1
    gaps = []
    for pid, rs in selection_rounds.items():
        for a, b in zip(rs, rs[1:]):
            gaps.append(b - a)
    top_counts = sorted((len(v) for v in selection_rounds.values()))
    return {
        "totalProducts": total,
        "n": n,
        "rounds": rounds,
        "elapsed_ms": round(elapsed * 1000, 1),
        "ms_per_round": round(elapsed * 1000 / max(1, rounds), 2),
        "covered": total - len(never),
        "coveragePct": round((1 - len(never) / total) * 100, 1) if total else 0.0,
        "roundsToFullCoverage": rounds_to_full,
        "neverSelected": never,
        "selectionCountMin": top_counts[0] if top_counts else 0,
        "selectionCountMax": top_counts[-1] if top_counts else 0,
        "fullScanTotal": total * rounds,
        "queueTotal": sum(pr["selected"] for pr in per_round),
        "scanReductionPct": round((1 - sum(pr["selected"] for pr in per_round) / (total * rounds)) * 100, 1) if total else 0.0,
        "perRound": per_round,
    }


def synthesize(data: dict, target: int) -> dict:
    """스케일 측정용 합성 products.json — 날짜 분산·일부 할인(price-history) 포함."""
    base = copy.deepcopy(data)
    prod = base.get("products", [])
    out = []
    n = 0
    while len(out) < target:
        src = copy.deepcopy(prod[n % len(prod)])
        k = len(out) + 1
        src["id"] = f"{src['id']}-x{k}"
        src["name"] = f"{src['name']} 리필 {k}"
        src["link"] = "https://link.coupang.com/a/" + f"x{k:08d}"[:8]
        # checkedDate 를 최근 5일로 분산
        src["updatedAt"] = f"2026-12-{20 + (k % 6):02d}"
        if isinstance(src.get("toss"), dict):
            src["toss"]["checkedDate"] = f"2026-12-{21 + (k % 5):02d}"
        src["reviews"] = (src.get("reviews") or 0) + (k % 97)
        out.append(src)
        n += 1
    base["products"] = out[:target]
    C.sync_counts(base)
    # price-history: 최신일 기준 일부(약 3%) 가격 인하 + 신규 상품
    hist = {"schema": "harupick.price-history", "dates": ["2026-12-23", "2026-12-24"], "history": {"2026-12-23": {}, "2026-12-24": {}}}
    for i, p in enumerate(base["products"]):
        price = p.get("price") or 10000
        hist["history"]["2026-12-24"][p["id"]] = {"price": price, "reviews": p.get("reviews")}
        if i % 33 == 0:
            hist["history"]["2026-12-23"][p["id"]] = {"price": int(price * 1.1), "reviews": p.get("reviews")}
    return base, hist


def main(argv=None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="하루픽 순환 점검(LRU) 큐 생성기")
    ap.add_argument("--src", default=str(here / "input/products.json"))
    ap.add_argument("--price-history", default=str(here / "input/price-history.json"))
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--out", default=str(here / "queue/queue_round1.json"))
    ap.add_argument("--state", default=str(here / "queue/lru_state.json"))
    ap.add_argument("--commit", action="store_true", help="상태 파일에 이번 회차 반영")
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--today", default=None)
    ap.add_argument("--simulate", type=int, default=0, help="N회차 순환 시뮬레이션")
    ap.add_argument("--synthetic", type=int, default=0, help="합성 종수(예: 1000)로 시뮬레이션")
    ap.add_argument("--report-dir", default=str(here / "reports"))
    args = ap.parse_args(argv)

    today = args.today or C.today_kst()
    data = json.loads(Path(args.src).read_text(encoding="utf-8"))
    hist = C.read_json(Path(args.price_history), {}) or {}
    state_path = Path(args.state)
    state = C.read_json(state_path, {"round": 0, "lastQueued": {}}) or {"round": 0, "lastQueued": {}}
    round_no = args.round if args.round is not None else int(state.get("round", 0)) + 1

    t0 = time.perf_counter()
    q, new_state = build_queue(data, hist, args.n, state, round_no, today)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.commit:
        new_state["updatedAt"] = C.now_kst().isoformat(timespec="seconds")
        state_path.write_text(json.dumps(new_state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    s = q["summary"]
    print(f"[lru_queue] round {round_no} · total={q['totalProducts']} · n={args.n} · selected={s['selected']} "
          f"(deal {s['byReason']['deal']} / top10 {s['byReason']['top10']} / lru {s['byReason']['lru']}) "
          f"· dealDate={q['dealDate']} · 전수 대비 {s['scanReductionPct']}% 절감 · {elapsed_ms:.2f} ms → {out_path}")
    print(f"[lru_queue] deals={s['deals']} · top10={s['top10'][:5]}... · neverQueuedBefore={s['neverQueuedBefore']}")

    if args.simulate > 0:
        report_dir = Path(args.report_dir)
        report_dir.mkdir(parents=True, exist_ok=True)
        sim = simulate(data, hist, args.n, args.simulate, today)
        print(f"[lru_queue] SIM {today} {args.simulate}회차: coverage {sim['coveragePct']}% "
              f"(roundsToFull={sim['roundsToFullCoverage']}) · 선택횟수 min/max={sim['selectionCountMin']}/{sim['selectionCountMax']} · "
              f"큐 총 {sim['queueTotal']}건 vs 전수 {sim['fullScanTotal']}건 → {sim['scanReductionPct']}% 절감 · "
              f"{sim['ms_per_round']} ms/회차")
        rep = {"real120": sim}
        if args.synthetic:
            syn_data, syn_hist = synthesize(data, args.synthetic)
            # 회차당 N종이 50이면 우선순위(할인+TOP10)를 빼고 남는 LRU 슬롯이 적다 → N 확대 시나리오도 함께 측정
            syn_runs = {}
            for n_try in (args.n, 100, 200):
                rounds_needed = max(10, -(-(args.synthetic - 60) // max(1, n_try - 60)) + 4)
                sim_syn = simulate(syn_data, syn_hist, n_try, rounds_needed, today)
                syn_runs[str(n_try)] = sim_syn
                print(f"[lru_queue] SIM 합성 {args.synthetic}종 · N={n_try} × {rounds_needed}회차: coverage {sim_syn['coveragePct']}% "
                      f"(roundsToFull={sim_syn['roundsToFullCoverage']}) · {sim_syn['ms_per_round']} ms/회차 · "
                      f"큐 {sim_syn['queueTotal']}건 vs 전수 {sim_syn['fullScanTotal']}건 → {sim_syn['scanReductionPct']}% 절감")
            rep["synthetic"] = syn_runs[str(args.n)]
            rep["synthetic_by_n"] = {k: {kk: vv for kk, vv in v.items() if kk != "perRound"} for k, v in syn_runs.items()}
            # 큐 파일 1회 생성 시간(1,000종)
            t1 = time.perf_counter()
            qs, _ = build_queue(syn_data, syn_hist, args.n, {"round": 0, "lastQueued": {}}, 1, today)
            rep["synthetic_one_round_ms"] = round((time.perf_counter() - t1) * 1000, 2)
            rep["synthetic_one_round"] = {k: v for k, v in qs.items() if k not in ("queue", "idSet")}
            rep["synthetic_one_round"]["queue_count"] = len(qs["queue"])
        (report_dir / "lru_queue_benchmark.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
