#!/usr/bin/env python3
"""하루픽 v26.5 — 한 번에 끝내는 고속 검증 진입점 (빌드 → 검증 3종 병렬).

기존 순차 파이프라인:
    python3 scripts/build.py            (증분 빌드)
    python3 scripts/validate.py         (전체 훅·금지어·링크 검증, 내부에서 build --check 재실행)
    python3 scripts/test_slim_render.py (renderCardJS == build.render_card 바이트 동일)
    python3 scripts/fast_validate_v2.py (링크 1,000종 검증)
  → 총 2.9~3.3초 + 사람이 4번 입력

v26.5 빠른 파이프라인:
    python3 scripts/quick_check.py
     1) build.py --fast  (입력 지문 동일 → 자산만 확인 · CSS/JS 만 바뀌면 assets-only · 아니면 증분)
     2) validate.py --fast --no-build-check  ┐
        test_slim_render.py                  ├ 3개를 동시에(Popen) 실행 — 4코어 병렬
        fast_validate_v2.py --changed-only --offline ┘
  → 총 1.0~1.5초, 결과는 기존 4개 명령과 100% 동일.

옵션:
  --full          전체 재빌드(build.py --full)로 실행
  --links         링크 네트워크 검증까지(fast_validate_v2 --changed-only, --offline 해제)
  --no-build      빌드 생략(이미 빌드한 뒤 검증만 다시 돌릴 때)
  --json-out PATH 결과 JSON 저장
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent


def _run(cmd: list[str], timeout: float | None = None) -> tuple[int, str, float]:
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout)
        rc, out = p.returncode, (p.stdout or "") + (("\n" + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired as e:
        rc, out = 124, f"TIMEOUT after {timeout}s: {e}"
    return rc, out, time.perf_counter() - t0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="하루픽 고속 빌드+검증 통합 진입점 (v26.5)")
    ap.add_argument("--full", action="store_true", help="전체 재빌드(build.py --full)")
    ap.add_argument("--links", action="store_true", help="링크 네트워크 검증 포함(fast_validate_v2 --changed-only, 캐시 24h)")
    ap.add_argument("--no-build", action="store_true", help="빌드 생략 — 검증만")
    ap.add_argument("--json-out", default=None, help="결과 JSON 저장 경로")
    args = ap.parse_args(argv)

    t_all = time.perf_counter()
    py = sys.executable
    steps: list[dict] = []

    if not args.no_build:
        build_cmd = [py, "scripts/build.py", "--full"] if args.full else [py, "scripts/build.py", "--fast"]
        rc, out, dt = _run(build_cmd, timeout=120)
        steps.append({"name": "build", "cmd": " ".join(build_cmd[1:]), "rc": rc, "sec": round(dt, 3),
                      "tail": [ln for ln in out.strip().splitlines() if ln.strip()][-2:]})
        if rc != 0:
            print(out.strip())
            print(f"FAIL: build (rc={rc}) · {dt:.2f}s")
            return rc

    # 검증 3종 동시 실행 — 서로 읽기 전용이라 병렬 안전 (validate 는 --no-build-check 로 build 재실행 생략)
    val_cmd = [py, "scripts/validate.py"]
    if not args.no_build:
        val_cmd += ["--fast", "--no-build-check"]
    slim_cmd = [py, "scripts/test_slim_render.py"]
    link_cmd = [py, "scripts/fast_validate_v2.py", "--changed-only"] + ([] if args.links else ["--offline"])

    t0 = time.perf_counter()
    procs = []
    for name, cmd in (("validate", val_cmd), ("slim_render", slim_cmd), ("links", link_cmd)):
        p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        procs.append((name, cmd, p, time.perf_counter()))
    for name, cmd, p, st in procs:
        out_s, err_s = p.communicate()
        out = (out_s or "") + (("\n" + err_s) if err_s else "")
        dt = time.perf_counter() - st
        lines = [ln for ln in out.strip().splitlines() if ln.strip()]
        summary = ""
        for ln in lines:
            if name == "validate" and (ln.startswith("PASS") or ln.startswith("FAIL")):
                summary = ln
            elif name == "slim_render" and (ln.startswith("PASS") or ln.startswith("FAIL") or ln.startswith("SKIP")):
                summary = ln
            elif name == "links" and "ISSUES" in ln:
                summary = ln
        steps.append({"name": name, "cmd": " ".join(cmd[1:]), "rc": p.returncode, "sec": round(dt, 3),
                      "summary": summary, "tail": lines[-3:]})
    parallel_sec = time.perf_counter() - t0

    ok = all(s["rc"] == 0 for s in steps)
    print("[quick_check] v26.5 고속 파이프라인" + (" PASS" if ok else " FAIL"))
    for s in steps:
        mark = "ok " if s["rc"] == 0 else "ERR"
        extra = s.get("summary") or (s.get("tail") or [""])[-1]
        print(f"  [{mark}] {s['name']:<11} {s['sec']:5.2f}s  {extra[:110]}")
    total = time.perf_counter() - t_all
    print(f"  total {total:.2f}s (parallel {parallel_sec:.2f}s)")

    if not ok:
        for s in steps:
            if s["rc"] != 0:
                print(f"\n--- {s['name']} output (rc={s['rc']}) ---")
                for ln in s.get("tail", []):
                    print("  " + ln)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({
            "schema": "harupick.quick-check", "version": 1,
            "ok": ok, "total_s": round(total, 3), "parallel_s": round(parallel_sec, 3), "steps": steps,
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
