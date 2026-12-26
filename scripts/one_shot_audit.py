#!/usr/bin/env python3
"""하루픽 v26.5 — 원샷 헤드리스 브라우저 검수기 (로컬 http.server + Playwright Chromium).

기존 "중간 작업" 검수 흐름:
   preview 브랜치 생성 → 하네스 HTML 3개 커밋·푸시 → rawcdn 대기 → 원격 브라우저로 360/390/1280 열기 →
   스크린샷 여러 장 → 눈으로 콘솔·넘침·대비 확인  (브라우저 왕복 여러 번 · 수 분)

v26.5 한 방 검수:
   python3 scripts/one_shot_audit.py
     1) 저장소 루트를 로컬 http.server(127.0.0.1:임의포트)로 서빙 — /data/·/assets/ 절대경로까지 실제 사이트와 동일
     2) Playwright Chromium(헤드리스 셸) 1회 실행으로 360×780 · 390×844 · 1280×800 동시 점검:
        콘솔/JS 오류 · failed request · 가로 넘침 · 깨진 이미지 · CLS(layout-shift) ·
        WCAG 텍스트 대비(<4.5:1, 큰 글씨 <3:1) · 렌더 카드 수 · 로딩 시간
     3) 뷰포트별 세로 스티치 스크린샷 + 3종 비교용 컨택트 시트 1장 저장
   → 약 5~8초. 전부 통과면 exit 0, 오류(콘솔·넘침·깨진 이미지·CLS>0.1)면 exit 1.

사용법:
  python3 scripts/one_shot_audit.py                     # 홈(index.html) 3종 뷰포트
  python3 scripts/one_shot_audit.py --pages all/index.html,guide/index.html
  python3 scripts/one_shot_audit.py --no-shots          # 수치만(≈3초)
  python3 scripts/one_shot_audit.py --out work/my-audit --json-out result.json

요구 환경(이 워크스페이스에 설치 완료 · 2026-12-26):
  - pip install --user playwright  → /workspace/.local/lib/python3.12/site-packages/playwright
  - TMPDIR=/workspace/... python3 -m playwright install chromium-headless-shell  → /workspace/.cache/ms-playwright
  - 시스템 공유 라이브러리(13종) → /workspace/.local/lib/harupick-chromium (LD_LIBRARY_PATH 로 자동 주입)
  (미설치 환경에서는 import 오류 대신 설치 안내를 출력하고 exit 2.)
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _chromium_lib_dir() -> Path | None:
    here = Path(__file__).resolve()
    cands = [os.environ.get("HARUPICK_CHROMIUM_LIBS")]
    for i in range(2, 6):
        if len(here.parents) > i:
            cands.append(str(here.parents[i] / ".local" / "lib" / "harupick-chromium"))
        cands.append(str(Path.home() / ".local" / "lib" / "harupick-chromium"))
    cands.append(str(ROOT / ".cache" / "chromium-libs"))
    for c in cands:
        if c and Path(c).is_dir() and any(Path(c).glob("libnspr4.so*")):
            return Path(c)
    return None


def _serve(root: Path) -> tuple[socketserver.TCPServer, str]:
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401 - 조용한 서버
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    handler = functools.partial(Handler, directory=str(root))
    socketserver.TCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


INIT_JS = r"""
(() => {
  window.__errs = [];
  window.addEventListener('error', (e) => {
    const t = e.target;
    if (t && (t.tagName === 'IMG' || t.tagName === 'SCRIPT' || t.tagName === 'LINK')) {
      window.__errs.push('resource ' + t.tagName + ' ' + (t.src || t.href || ''));
    } else {
      window.__errs.push(String(e.message || e.error || 'error'));
    }
  }, true);
  window.addEventListener('unhandledrejection', (e) => window.__errs.push('rejection ' + String(e.reason)));
  window.__cls = 0; window.__clsMax = 0; window.__clsN = 0;
  try {
    new PerformanceObserver((l) => {
      for (const en of l.getEntries()) {
        if (!en.hadRecentInput) { window.__cls += en.value; window.__clsN++; if (en.value > window.__clsMax) window.__clsMax = en.value; }
      }
    }).observe({ type: 'layout-shift', buffered: true });
  } catch (e) {}
  window.__lt = [];
  try {
    new PerformanceObserver((l) => { for (const en of l.getEntries()) window.__lt.push(Math.round(en.duration)); }).observe({ type: 'longtask', buffered: true });
  } catch (e) {}
})();
"""

METRICS_JS = r"""
() => {
  const out = {};
  const vw = window.innerWidth, vh = window.innerHeight;
  const de = document.documentElement;
  out.viewport = [vw, vh];
  out.scrollWidth = de.scrollWidth;
  out.scrollHeight = de.scrollHeight;
  out.overflow = de.scrollWidth > vw + 1;
  out.docTitle = document.title;
  out.cards = document.querySelectorAll('.p-card[data-id]').length;
  out.cardsVisible = Array.from(document.querySelectorAll('.p-card[data-id]')).filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; }).length;

  // ---- 가로 넘침: 뷰포트 밖으로 나간 요소 (가로 스크롤 컨테이너 내부·fixed 는 제외)
  const wide = [];
  const selOf = (el) => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    if (el.classList && el.classList.length) s += '.' + Array.from(el.classList).slice(0, 2).join('.');
    return s;
  };
  const inScroller = (el) => {
    let p = el.parentElement;
    while (p && p !== document.body) {
      const ps = getComputedStyle(p);
      const ox = ps.overflowX;
      if ((ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') && p !== document.body && p !== de) return true;
      p = p.parentElement;
    }
    return false;
  };
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    if (r.right > vw + 1 && r.left < vw) {
      const cs = getComputedStyle(el);
      if (cs.position === 'fixed') continue;
      if (inScroller(el)) continue;
      wide.push({ sel: selOf(el), right: Math.round(r.right), w: Math.round(r.width), text: (el.textContent || '').trim().slice(0, 30) });
      if (wide.length >= 12) break;
    }
  }
  out.wide = wide;

  // ---- 깨진 이미지
  const imgs = Array.from(document.images);
  out.images = imgs.length;
  out.broken = imgs.filter(i => i.complete && i.naturalWidth === 0 && i.getAttribute('src')).map(i => i.getAttribute('src')).slice(0, 10);

  // ---- CLS
  out.cls = Math.round((window.__cls || 0) * 10000) / 10000;
  out.clsMax = Math.round((window.__clsMax || 0) * 10000) / 10000;
  out.longTasks = (window.__lt || []).slice(0, 10);
  out.errs = window.__errs || [];

  // ---- WCAG 텍스트 대비 (첫 3화면 안의 보이는 텍스트 요소)
  const parseColor = (s) => {
    let m = s.match(/^rgba?\(([^)]+)\)$/);
    if (m) { const p = m[1].split(/[,\s\/]+/).map(Number); return [p[0], p[1], p[2], p[3] === undefined ? 1 : p[3]]; }
    m = s.match(/^color\(srgb ([^)]+)\)$/);
    if (m) { const p = m[1].split(/[\/\s]+/).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p[3] === undefined ? 1 : p[3]]; }
    return null;
  };
  const blend = (f, b) => [f[0] * f[3] + b[0] * (1 - f[3]), f[1] * f[3] + b[1] * (1 - f[3]), f[2] * f[3] + b[2] * (1 - f[3]), 1];
  const effBg = (el) => {
    const stack = [];
    let n = el;
    while (n && n.nodeType === 1) {
      const cs = getComputedStyle(n);
      const c = parseColor(cs.backgroundColor);
      if (c && c[3] > 0) { stack.push(c); if (c[3] >= 1) break; }
      n = n.parentElement;
    }
    let outc = [255, 255, 255, 1];
    if (stack.length && stack[stack.length - 1][3] >= 1) { outc = stack.pop(); }
    for (let i = stack.length - 1; i >= 0; i--) outc = blend(stack[i], outc);
    return outc;
  };
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b); const hi = Math.max(l1, l2), lo = Math.min(l1, l2); return (hi + 0.05) / (lo + 0.05); };
  const low = []; let checked = 0;
  const scopeH = vh * 3;
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TITLE', 'OPTION', 'OPTGROUP', 'HTML', 'BODY'].includes(el.tagName)) continue;
    const hasText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (!hasText) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    const top = r.top + window.scrollY;
    if (top > scopeH) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    const op = parseFloat(cs.opacity); if (!(op > 0.05)) continue;
    const fg = parseColor(cs.color); if (!fg || fg[3] === 0) continue;
    const bg = effBg(el);
    const fg2 = fg[3] < 1 ? blend(fg, bg) : fg;
    const cr = ratio(fg2, bg);
    const fs = parseFloat(cs.fontSize); const fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const need = large ? 3.0 : 4.5;
    checked++;
    if (cr + 0.005 < need) {
      low.push({ sel: selOf(el), ratio: Math.round(cr * 100) / 100, need, fs: Math.round(fs * 10) / 10, fw,
                 color: cs.color, bg: 'rgb(' + bg.slice(0, 3).map(Math.round).join(',') + ')',
                 text: (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 36) });
    }
    if (checked >= 900) break;
  }
  out.contrastChecked = checked;
  low.sort((a, b) => a.ratio - b.ratio);
  out.contrastLow = low.slice(0, 15);
  out.contrastLowCount = low.length;

  // ---- 로딩 타이밍
  try {
    const nav = performance.getEntriesByType('navigation')[0];
    if (nav) { out.domContentLoaded = Math.round(nav.domContentLoadedEventEnd); out.load = Math.round(nav.loadEventEnd || nav.duration); }
    const res = performance.getEntriesByType('resource');
    out.resources = res.length;
    out.localBytes = Math.round(res.filter(r => r.name.indexOf(location.origin) === 0).reduce((a, r) => a + (r.transferSize || r.encodedBodySize || 0), 0));
  } catch (e) {}
  return out;
}
"""


def _stitch(paths: list[Path], out_path: Path) -> bool:
    try:
        from PIL import Image
    except Exception:
        return False
    imgs = [Image.open(p).convert("RGB") for p in paths]
    w = max(i.width for i in imgs)
    h = sum(i.height for i in imgs)
    canvas = Image.new("RGB", (w, h), (255, 255, 255))
    y = 0
    for im in imgs:
        canvas.paste(im, (0, y))
        y += im.height
    canvas.save(out_path, optimize=True)
    return True


def _contact_sheet(stitches: list[Path], out_path: Path, max_h: int = 2200) -> bool:
    try:
        from PIL import Image
    except Exception:
        return False
    imgs = [Image.open(p).convert("RGB") for p in stitches if p.is_file()]
    if not imgs:
        return False
    scaled = []
    for im in imgs:
        s = min(1.0, max_h / im.height)
        scaled.append(im.resize((max(1, int(im.width * s)), max(1, int(im.height * s)))) if s < 1 else im)
    gap = 16
    W = sum(i.width for i in scaled) + gap * (len(scaled) + 1)
    H = max(i.height for i in scaled) + gap * 2
    sheet = Image.new("RGB", (W, H), (40, 40, 44))
    x = gap
    for im in scaled:
        sheet.paste(im, (x, gap))
        x += im.width + gap
    sheet.save(out_path, optimize=True)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="하루픽 원샷 헤드리스 브라우저 검수 (로컬 서버 + Playwright Chromium)")
    ap.add_argument("--repo", default=str(ROOT), help="서빙할 저장소 루트(기본: 이 스크립트의 상위)")
    ap.add_argument("--pages", default="index.html", help="쉼표 구분 상대 경로(기본 index.html)")
    ap.add_argument("--viewports", default="360x780,390x844,1280x800", help="쉼표 구분 WxH")
    ap.add_argument("--out", default=None, help="스크린샷·metrics.json 저장 폴더")
    ap.add_argument("--json-out", default=None, help="결과 JSON 파일 경로(기본: OUT/metrics.json)")
    ap.add_argument("--no-shots", action="store_true", help="스크린샷 생략")
    ap.add_argument("--stitch-screens", type=int, default=3, help="뷰포트 높이 몇 화면을 세로로 스티치할지(기본 3)")
    ap.add_argument("--scroll-screens", type=int, default=6, help="CLS·샤드 로딩 확인용 스크롤 화면 수(기본 6)")
    ap.add_argument("--block-hosts", default="www.googletagmanager.com,google-analytics.com,googletagservices.com",
                    help="차단할 외부 호스트(쉼표). GA4 전송을 막아 속도·부작용 방지")
    ap.add_argument("--allow-external", action="store_true", help="외부 요청 차단 없이 전부 허용")
    ap.add_argument("--timeout", type=float, default=20.0, help="페이지 로드 타임아웃(초)")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve()
    if not (repo / "index.html").is_file():
        print(f"ERROR: {repo}/index.html 없음", file=sys.stderr)
        return 2
    libdir = _chromium_lib_dir()
    if libdir is not None:
        cur = os.environ.get("LD_LIBRARY_PATH", "")
        if str(libdir) not in cur.split(":"):
            os.environ["LD_LIBRARY_PATH"] = f"{libdir}:{cur}" if cur else str(libdir)
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:
        print("SKIP: playwright 미설치 —", e)
        print("  설치: pip install --user playwright && TMPDIR=<큰 tmp> python3 -m playwright install chromium-headless-shell")
        return 2

    pages = [p.strip() for p in args.pages.split(",") if p.strip()]
    vps = []
    for v in args.viewports.split(","):
        w, h = v.lower().split("x")
        vps.append((int(w), int(h)))
    out_dir = Path(args.out) if args.out else (repo.parent / f"one-shot-audit-{time.strftime('%Y%m%d-%H%M%S')}")
    out_dir.mkdir(parents=True, exist_ok=True)
    block_hosts = [] if args.allow_external else [h.strip() for h in args.block_hosts.split(",") if h.strip()]

    srv, base = _serve(repo)
    t0 = time.perf_counter()
    _dbg = bool(os.environ.get("HARUPICK_AUDIT_DEBUG"))

    def _d(msg: str) -> None:
        if _dbg:
            print(f"[debug +{time.perf_counter() - t0:.2f}s] {msg}", file=sys.stderr)
    results = []
    stitch_files = []
    ok = True
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"])
            _d("launched")
            for page_rel in pages:
                for (w, h) in vps:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1,
                                              locale="ko-KR", timezone_id="Asia/Seoul", service_workers="block")
                    ctx.add_init_script(INIT_JS)
                    if block_hosts:
                        # 해당 호스트 요청만 골라 차단한다(로컬 요청은 가로채지 않아 1,000장 이미지가 빠르다).
                        for b in block_hosts:
                            ctx.route(f"https://{b}/**", lambda route: route.abort())
                            ctx.route(f"https://*.{b}/**", lambda route: route.abort())
                            ctx.route(f"http://{b}/**", lambda route: route.abort())
                    pg = ctx.new_page()
                    console_errs, page_errs, failed_reqs, bad_resp = [], [], [], []
                    def _on_console(m, _c=console_errs):
                        if m.type != "error":
                            return
                        # 차단한 외부 호스트(GA4)의 리소스 실패는 의도된 것 — 로컬 4xx/5xx 는 response 리스너가 잡는다
                        if block_hosts and m.text.startswith("Failed to load resource"):
                            return
                        _c.append(m.text)
                    pg.on("console", _on_console)
                    pg.on("pageerror", lambda e, _p=page_errs: _p.append(str(e)))
                    pg.on("requestfailed", lambda r, _f=failed_reqs: _f.append(f"{r.method} {r.url} {r.failure}") if r.url.startswith(("http://127.0.0.1", "data:", "blob:")) else None)
                    pg.on("response", lambda r, _b=bad_resp: _b.append(f"{r.status} {r.url}") if r.url.startswith("http://127.0.0.1") and r.status >= 400 else None)
                    url = f"{base}/{page_rel}"
                    t_nav = time.perf_counter()
                    try:
                        pg.goto(url, wait_until="domcontentloaded", timeout=int(args.timeout * 1000))
                        try:
                            pg.wait_for_load_state("load", timeout=1500)
                        except Exception:
                            pass
                    except Exception as e:
                        page_errs.append(f"goto: {str(e).splitlines()[0][:120]}")
                    _d(f"ctx {w}x{h}")
                    pg.wait_for_timeout(450)
                    # 초기 로드 CLS(스크롤 전) — 스크롤로 샤드를 더 불러오기 전에 측정해 둔다.
                    cls_initial = pg.evaluate("() => Math.round((window.__cls || 0) * 10000) / 10000")
                    pg.evaluate("() => { window.__cls = 0; window.__clsMax = 0; window.__clsN = 0; }")
                    # 스크롤 패스: IntersectionObserver 샤드 로딩 + 스크롤 중 CLS 관찰
                    for i in range(args.scroll_screens):
                        pg.evaluate("(y) => window.scrollTo({top: y, left: 0, behavior: 'instant'})", (i + 1) * h)
                        pg.wait_for_timeout(110)
                    pg.evaluate("() => window.scrollTo({top: 0, left: 0, behavior: 'instant'})")
                    pg.wait_for_timeout(250)
                    _d(f"scroll done nav={round((time.perf_counter() - t_nav) * 1000)}ms")
                    m = pg.evaluate(METRICS_JS)
                    _d("metrics done")
                    m["clsInitial"] = cls_initial
                    m["clsScroll"] = m["cls"]
                    m["consoleErrors"] = list(console_errs)[:10]
                    m["pageErrors"] = list(page_errs)[:10]
                    m["failedRequests"] = list(failed_reqs)[:10]
                    m["badResponses"] = list(bad_resp)[:10]
                    m["navMs"] = round((time.perf_counter() - t_nav) * 1000)
                    m["page"] = page_rel
                    m["vp"] = f"{w}x{h}"
                    m["pass"] = (not m["overflow"] and not m["broken"] and not m["pageErrors"] and not m["consoleErrors"]
                                 and not m["badResponses"] and m["clsInitial"] <= 0.1)

                    stitched = None
                    if not args.no_shots:
                        seg_dir = out_dir / "_segments"
                        seg_dir.mkdir(exist_ok=True)
                        seg_paths = []
                        for i in range(max(1, args.stitch_screens)):
                            pg.evaluate("(y) => window.scrollTo({top: y, left: 0, behavior: 'instant'})", i * h)
                            pg.wait_for_timeout(180)
                            sp = seg_dir / f"{page_rel.replace('/', '_').replace('.html', '')}_{w}x{h}_{i}.png"
                            pg.screenshot(path=str(sp))
                            seg_paths.append(sp)
                        pg.evaluate("() => window.scrollTo({top: 0, left: 0, behavior: 'instant'})")
                        stitched = out_dir / f"stitch-{page_rel.replace('/', '_').replace('.html', '')}-{w}x{h}.png"
                        if _stitch(seg_paths, stitched):
                            stitch_files.append(stitched)
                            m["stitch"] = str(stitched)
                            for sp in seg_paths:
                                try:
                                    sp.unlink()
                                except OSError:
                                    pass
                        try:
                            seg_dir.rmdir()
                        except OSError:
                            pass
                    results.append(m)
                    ok = ok and m["pass"]
                    _d(f"shot done {page_rel} {w}x{h}")
                    ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    elapsed = time.perf_counter() - t0
    sheet = None
    if stitch_files and len(pages) == 1:
        sheet = out_dir / "contact-sheet.png"
        if _contact_sheet(stitch_files, sheet):
            pass
        else:
            sheet = None

    payload = {"schema": "harupick.one-shot-audit", "version": 1,
               "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "elapsedSec": round(elapsed, 2),
               "ok": ok, "results": results}
    jp = Path(args.json_out) if args.json_out else (out_dir / "metrics.json")
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"[one_shot_audit] {'PASS' if ok else 'CHECK'} · {len(results)} runs · {elapsed:.1f}s · out={out_dir}")
    for m in results:
        flag = "ok " if m["pass"] else "ERR"
        print(f"  [{flag}] {m['page']:<28} {m['vp']:<9} cards={m['cards']:<5} scrollW={m['scrollWidth']:<5} "
              f"overflow={'Y' if m['overflow'] else 'N'} imgs={m['images']} broken={len(m['broken'])} "
              f"CLS={m['clsInitial']}(scroll {m['clsScroll']}) err={len(m['consoleErrors']) + len(m['pageErrors'])} "
              f"contrast<need={m['contrastLowCount']}/{m['contrastChecked']} nav={m['navMs']}ms")
        if m["wide"]:
            print("        wide: " + "; ".join(f"{x['sel']}(r={x['right']})" for x in m["wide"][:4]))
        if m["consoleErrors"] or m["pageErrors"]:
            print("        err: " + " | ".join((m["consoleErrors"] + m["pageErrors"])[:3])[:200])
        if m.get("badResponses") or m.get("failedRequests"):
            print("        http: " + " | ".join((m.get("badResponses", []) + m.get("failedRequests", []))[:3])[:200])
        if m["broken"]:
            print("        broken: " + ", ".join(m["broken"][:4]))
        if m["contrastLow"]:
            print("        low-contrast: " + "; ".join(f"{x['sel']} {x['ratio']}:1 '{x['text']}'" for x in m["contrastLow"][:3])[:240])
    if sheet:
        print(f"  sheet: {sheet}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
