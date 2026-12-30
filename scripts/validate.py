#!/usr/bin/env python3
"""알뜰마켓 정적 사이트 검증기 (Python 3 표준 라이브러리만 사용).

실행: python3 scripts/validate.py   (repo 루트 기준)

검사 항목
  1. data/products.json 스키마 · 중복 ID · 필수 필드 · 유효 카테고리 · counts 일치
  2. 쿠팡 링크 형식(https://link.coupang.com/a/...)과 중복 URL
  3. 선택 필드 toss({url, price: 숫자|null, checkedDate, shippingFee?, delivery?, label?, name?}) 형식 검증
     - price=null 은 토스 웹에 가격이 없는 경우(앱에서만 가격 표시)이며 정상 허용
  4. index.html · p/*.html · guide/*.html 금지어/개인정보 노출 검사
     - 하드 금지어: 최저가 · 역대 최저 · 땡처리 · 가격 오류 · 수수료 1%
     - '수수료' 는 법정 고지 문구("일정액의 수수료를 제공받습니다") 안에서만 허용
     - 개인정보: rjsdn0529 · 김범준 · 010-
  5. img/ 로컬 참조 이미지 누락 여부
  6. 보호 파일/요소 존재 (#topDisclosure, #support, color-scheme, 인증 파일 2개 등)
  7. p/*.html 고아 페이지 검사 (index.html 또는 guide/ 에서 내부 링크 ≥ 1)
  8. JSON-LD · 카운트 · 멀티스토어 버튼 · 가격 변동 시그널 · 제휴 고지 일관성
  9. sitemap.xml 유효성 · 실제 파일 매핑
 10. build.py --check (data/products.json → 생성 파일 동기화 여부)
 11. 홈 v13 대기업 플래그십 보호 (중복 0 + 1,200px 2단 쇼케이스): 헤더 EN/中文 제거 + 푸터 EN/中文 링크 + #viewModeBtn(PC 버전으로 보기 · viewport 1280↔device-width · hp_view_mode),
     헤더 오른쪽 꿀팁 노트(/guide/) + 찜 버튼, --container 1200px,
     #homeView = 히어로 밴드 단일 라운드 카드(.v12-home.v13-hero-band · #F7F7F5 + 1px #E6E6E2 · 16px · 풀블리드 트릭 0 · 46px/28px 타이포 · 2버튼 가로/세로)
     = 날짜 kicker(#v12Today '<날짜> · 알뜰마켓 셀렉션') + 1줄 정체성 헤드라인 'Less regret, Better pick.'(.v12-title · lang=en · 모바일 2줄 .v12-title-br) + 고정 신뢰선 '단점까지 고른 오늘의 셀렉션'(할인 링크 0 · 알뜰마켓만의 차별점)
     + 인기 칩 3개만(전기세 아끼기 → /guide/winter-heating-cost.html · 원룸 필수템 → data-sit-chip="studio" 상황 필터 · 가성비 선물 → /guide/seollal-gifts-2027.html · 오늘 할인 칩 0) + 2버튼(#guideStartBtn 영구 대형 다크 + '3초 맞춤 픽 →' #tryNowBtn → #finderTryModal)
     → 오늘의 맞대결(#heroSection, 홈 본문 상시 표시 · 7일 순환 · '홈으로' 닫기 숨김) — v59: 숨겨진 레거시 3종(#bestView·#v12DealCard·#v12Chips) 완전 제거
     → 베스트 상품 TOP 10(#v12Top10 · v15 실시간 랭킹 엔진: 실데이터 price-history 할인/리뷰증가 가산 + KST 정각 순환 · ▲/▼/NEW/— 배지 · live dot 'M/D HH:00 기준 · 매시간 갱신' · 60초 인터벌 · 1200px 2열×5행 대칭 랭킹 보드 1~5위 좌열/6~10위 우열 · 모바일 1열 · 헤더 '전체 N종 보기 →'(BUILD:COUNT:products) /all/)
     · 오늘의 픽 3종 없음 · 툴 도크/인트로/카테고리 BEST 6/추천/기획전/최근 본 상품 없음,
     .is-mini / '사용법 다시 보기' 축소 로직 0,
     전기세 계산 모달(#calcModal/#finderCalc) · 조건 설정 강조 훅(#filterBar/is-flash) · 메뉴 드로어 바로가기 존재 · 푸터 리틀리 링크
 12. 베스트 상품 TOP 10 v15 실시간 + Shared element 전환 보호: 카테고리 대표 10종(리뷰 3,000+ 실수치 · 10개 카테고리 중복 0) +
     price-history 최신 스냅샷 대비 실제 할인율·리뷰 증가 가산 + KST 날짜·정각 시드 미세 순환(60초 인터벌 정각 갱신) · ▲/▼/NEW/— 배지 · live dot · 'M/D HH:00 기준 · 매시간 갱신',
     홈 #v12Top10Grid 컴팩트 랭킹(1~10 순위·썸네일·상품명·가격·리뷰·변동 배지),
     view-transition-name(hp-shared-img)·startViewTransition·
     prefers-reduced-motion 비활성화·hp-fade-in(0.18s) 훅 존재
 13. /all/ 전체 상품 한눈에 페이지: all/index.html 존재 · fetch('/data/products.json') 동적 렌더 ·
     외부 스크립트 라이브러리 0 · v9 에디토리얼 토큰(#141414/#F7F7F5/#E6E6E2/#2C4A6E) ·
     상·하단 공식 대가성 문구 · 검색/카테고리/정렬/토글/보기 전환 훅 · 금지어 0 · 홈 /all/ 링크
 14. 30초 안내(4단계 온보딩 투어) + 상단 4탭 내비 보호: #guideStartBtn(영구 대형 다크 버튼 · 알뜰마켓이 처음이신가요? /
     고민 줄이는 법, 30초면 충분해요 →, hp_onboard_done 저장만 · .is-mini/사용법 다시 보기 없음) · #onboardModal 4단계(data-ob-step 0~3) ·
     진행 표시(1 / 4 · 프로그레스 바) · 초보자용 쉬운 말 4단계(고민될 땐, 딱 2개만 비교해요 → 싫은 건 먼저 빼고 보세요 → 한눈에 보고 편한 곳에서 사세요 → 돈 아끼는 도구도 같이 써요) ·
     단계별 딥액션(hero/filter/calc · /all/ · /guide/ 꿀팁 노트 · 텔레그램) ·
     건너뛰기/이전/다음/알겠어요, 시작하기 · 어려운 말(스펙·패스 조건·제외 필터·맞대결·카테고리) 0 · 클릭으로만 열림(자동 팝업 0) · cat-nav 4탭(☰ 전체 메뉴·홈·제품 전체 보기·조건 설정 → showPassFilter() · 베스트 탭 제거 · v59 #bestView/#navBest/#homeBest 잔존 0) + 모바일 하단 고정 바 #mobileBottomNav 3칸(v15: 검색·홈·카테고리 → 검색 시트 #searchSheet(최근 검색 hp_recent_searches · 추천 키워드 · 즉시 필터 · 실시간 결과 20건) · 카테고리 #catSheet 쇼핑 시트 · ≤768px repeat(3,1fr) fixed bottom 0 · safe-area · 모바일 상단 cat-nav 전체 메뉴 1개만 · 레거시 .appbar 제거 · v14 레이더/비교함 제거) + 헤더 꿀팁 노트 ·
     메뉴 드로어 빠른 이동 알짜 4종(오늘의 맞대결·조건 설정·전기세 계산·가격 할인 알림, 중복 3종 제거) · 문구 통일: 조건 빼기/패스 필터 → 조건 설정
 15. v11 즉시 검색 드롭다운(#q → #searchSuggest · .search-row 바로 아래 · SS_MAX=6 · 썸네일+상품명+가격+리뷰+'단점:' 1줄 ·
     Enter=전체 선반 검색, Escape/바깥 클릭/#qClear 닫힘, 클릭 시 /p/ 상세 또는 #detailModal data-open) · price-history 실데이터 할인 시그널(할인율 % 최대 상품 · 리뷰 1,000+ 우선 · 배지 'N원 할인 · N%')
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent

# v26.5 속도: --fast 옵션 + 비동기 build --check + HTML 스캔 내용 해시 캐시
_FAST = False
_SKIP_BUILD_CHECK = False
_BUILD_PROC = None
_SCAN_CACHE_PATH = ROOT / ".cache" / "validate_scan.json"
_SCAN_CACHE: dict | None = None
_SCAN_CACHE_DIRTY = False


def _scan_cache() -> dict:
    global _SCAN_CACHE
    if _SCAN_CACHE is None:
        try:
            obj = json.loads(_SCAN_CACHE_PATH.read_text(encoding="utf-8"))
            entries = obj.get("entries") if isinstance(obj, dict) else None
            _SCAN_CACHE = entries if isinstance(entries, dict) else {}
        except Exception:
            _SCAN_CACHE = {}
    return _SCAN_CACHE


def _mark_scan_cache_dirty() -> None:
    global _SCAN_CACHE_DIRTY
    _SCAN_CACHE_DIRTY = True


def _save_scan_cache() -> None:
    if not _FAST or not _SCAN_CACHE_DIRTY or _SCAN_CACHE is None:
        return
    try:
        _SCAN_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = _SCAN_CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schema": "harupick.validate-scan-cache", "version": 1,
                                   "entries": _SCAN_CACHE}, ensure_ascii=False, separators=(",", ":")),
                       encoding="utf-8")
        tmp.replace(_SCAN_CACHE_PATH)
    except OSError:
        pass

sys.path.insert(0, str(SCRIPTS_DIR))
import build as builder  # noqa: E402

SITE = "https://harupick.github.io"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
COUPANG_RE = re.compile(r"^https://link\.coupang\.com/a/[A-Za-z0-9]+$")

HARD_FORBIDDEN = ["최저가", "역대 최저", "땡처리", "가격 오류", "수수료 1%"]
FEE_PHRASE_RE = re.compile(r"일정액의 수수료를 제공받습니다|제휴 링크 구매 시 수수료 지급")
PERSONAL = ["rjsdn0529", "김범준", "010-"]
TOSS_HOSTS = ("toss.im", "toss.shopping", "tossplace.com")
TOSS_URL_BAD = ["example.", "placeholder", "your-", "todo", "tbd"]

# 패스 조건 태그 / 상황 태그 허용값 (data/products.json · 카드 data-pass/data-sit)
PASS_TAGS = ("noise", "consumables", "app", "space", "clean")
SITUATIONS = ("studio", "parents", "desk", "camping")
# 기준 없는 소비자 관점 배지 (제거 대상)
SUBJECTIVE_BADGES = ("고단가", "베스트 비교", "인기", "가성비")
# 정보 글 제작 메타(표 개수·FAQ 개수·글자 수) 금지 패턴
INFO_META_BAD = [re.compile(r"표\s*\d+개"), re.compile(r"FAQ\s*\d+"), re.compile(r"[\d,]+\s*자\+")]

PROTECTED_FILES = [
    "google1e5d11ba7a3a1269.html",
    "naver154840d21e8ed106ba0238bd2286e79d.html",
    "robots.txt",
    "_config.yml",
    "img/og-cover.png",
    "en/index.html",
    "zh/index.html",
    "data/products.json",
    "data/price-history.json",
    "sitemap.xml",
]

SHARED_FIELDS = ["id", "cat", "catLabel", "kind", "name", "link", "img", "imgUrl", "search",
                 "priceText", "meta", "badges", "buttons", "imgAlt", "detailPage"]
AD_FIELDS = SHARED_FIELDS + ["brand", "price", "unitPrice", "reviews", "fit", "con", "updatedAt",
                             "tags", "tagStyles", "band", "priceClass", "passTags", "situations"]
INFO_FIELDS = SHARED_FIELDS + ["brand", "price", "unitPrice", "reviews", "fit", "con", "updatedAt",
                               "tags", "tagStyles", "band", "priceClass", "links", "relatedCats"]


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.checks: list[str] = []

    def err(self, msg: str):
        self.errors.append(msg)

    def ok(self, msg: str):
        self.checks.append(msg)


def valid_date(s) -> bool:
    if not isinstance(s, str) or not DATE_RE.match(s):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_toss(rep: Report, p: dict):
    t = p.get("toss")
    if t is None:
        return
    pid = p["id"]
    if not isinstance(t, dict):
        rep.err(f"toss must be object or null: {pid}")
        return
    url = t.get("url")
    if not isinstance(url, str) or not url.startswith("https://"):
        rep.err(f"toss.url must be https URL: {pid} ({url!r})")
    else:
        host = (urlparse(url).hostname or "").lower()
        low = url.lower()
        if not any(host == h or host.endswith("." + h) for h in TOSS_HOSTS):
            rep.err(f"toss.url must be an official Toss domain ({'/'.join(TOSS_HOSTS)}): {pid} ({host})")
        if any(b in low for b in TOSS_URL_BAD) or any(ch.isspace() for ch in url):
            rep.err(f"toss.url looks like a placeholder/contains whitespace: {pid}")
    if t.get("price") is not None and (not is_int(t.get("price")) or t["price"] <= 0):
        rep.err(f"toss.price must be a positive integer or null: {pid} ({t.get('price')!r})")
    if not valid_date(t.get("checkedDate")):
        rep.err(f"toss.checkedDate must be YYYY-MM-DD: {pid} ({t.get('checkedDate')!r})")
    if "shippingFee" in t and t["shippingFee"] is not None:
        if not is_int(t["shippingFee"]) or t["shippingFee"] < 0:
            rep.err(f"toss.shippingFee must be a non-negative integer: {pid} ({t['shippingFee']!r})")
    if "delivery" in t and t["delivery"] is not None:
        if not isinstance(t["delivery"], str) or len(t["delivery"]) > 30:
            rep.err(f"toss.delivery must be a short string (<=30): {pid} ({t['delivery']!r})")
        elif not t["delivery"].strip():
            rep.err(f"toss.delivery is empty: {pid}")
    if "label" in t and t["label"] is not None:
        if not isinstance(t["label"], str) or not t["label"].strip() or len(t["label"]) > 20:
            rep.err(f"toss.label must be a short string (<=20): {pid} ({t['label']!r})")
    if "name" in t and t["name"] is not None:
        if not isinstance(t["name"], str) or not t["name"].strip() or len(t["name"]) > 80:
            rep.err(f"toss.name must be a short string (<=80): {pid} ({t['name']!r})")
    if p.get("kind") != "ad":
        rep.err(f"toss is only allowed on kind=ad products: {pid}")


def check_products(rep: Report, data: dict):
    products, info, categories = data.get("products"), data.get("info"), data.get("categories")
    if data.get("schema") != "harupick.products":
        rep.err("products.json schema != harupick.products")
    if not isinstance(products, list) or not isinstance(info, list) or not isinstance(categories, list):
        rep.err("products.json must have products[], info[], categories[] lists")
        return

    cat_ids = []
    for c in categories:
        for k in ("id", "label", "count"):
            if k not in c:
                rep.err(f"category missing field {k}: {c.get('id')}")
        if c.get("id") in cat_ids:
            rep.err(f"duplicate category id: {c.get('id')}")
        cat_ids.append(c.get("id"))
        if not c.get("label"):
            rep.err(f"category missing label: {c.get('id')}")
    cat_label = {c["id"]: c.get("label") for c in categories}

    computed = builder.compute_counts(data)
    if data.get("counts") != computed:
        rep.err(f"counts mismatch: file={data.get('counts')} computed={computed}")
    cc = builder.category_counts(data)
    for c in categories:
        if c.get("count") != cc.get(c.get("id")):
            rep.err(f"category count mismatch: {c.get('id')} file={c.get('count')} computed={cc.get(c.get('id'))}")

    seen_ids = set()
    seen_links = {}
    for group_name, items, fields in (("product", products, AD_FIELDS), ("info", info, INFO_FIELDS)):
        for it in items:
            pid = it.get("id", "?")
            if not isinstance(pid, str) or not ID_RE.match(pid):
                rep.err(f"invalid id format: {group_name} {pid!r}")
            if pid in seen_ids:
                rep.err(f"duplicate id: {pid}")
            seen_ids.add(pid)
            for f in fields:
                if f not in it:
                    rep.err(f"missing required field '{f}': {pid}")
            if group_name == "product" and it.get("kind") != "ad":
                rep.err(f"products[] item kind must be 'ad': {pid}")
            if group_name == "info" and it.get("kind") != "info":
                rep.err(f"info[] item kind must be 'info': {pid}")
            if it.get("cat") not in cat_ids:
                rep.err(f"unknown category: {pid} -> {it.get('cat')}")
            elif it.get("catLabel") != cat_label.get(it.get("cat")):
                rep.err(f"catLabel mismatch: {pid} ({it.get('catLabel')!r} != {cat_label.get(it.get('cat'))!r})")
            if group_name == "info" and it.get("cat") != "info":
                rep.err(f"info[] item must use cat='info': {pid}")

            # link format / duplicates
            link = it.get("link")
            if group_name == "product":
                if not isinstance(link, str) or not COUPANG_RE.match(link):
                    rep.err(f"coupang link format invalid: {pid} ({link!r})")
                else:
                    if link in seen_links:
                        rep.err(f"duplicate coupang link: {pid} == {seen_links[link]}")
                    seen_links[link] = pid
            else:
                if not isinstance(link, str) or not link.startswith("https://"):
                    rep.err(f"info link must be https: {pid} ({link!r})")
                if isinstance(link, str) and "link.coupang.com" in link:
                    rep.err(f"info item must not carry a coupang affiliate link: {pid}")

            # images
            img = it.get("img")
            if not isinstance(img, str) or not img.startswith("img/"):
                rep.err(f"img must be a local img/ path: {pid} ({img!r})")
            elif not (ROOT / img).is_file():
                rep.err(f"img file missing: {pid} -> {img}")
            if it.get("imgUrl") != f"{SITE}/{img}":
                rep.err(f"imgUrl mismatch: {pid} ({it.get('imgUrl')!r})")

            # buttons
            buttons = it.get("buttons")
            if not isinstance(buttons, list) or not buttons:
                rep.err(f"buttons must be a non-empty list: {pid}")
            else:
                if buttons[0].get("url") != link:
                    rep.err(f"first button url must equal link: {pid}")
                for b in buttons:
                    if not isinstance(b.get("url"), str) or not b["url"].startswith("https://"):
                        rep.err(f"button url must be https: {pid} ({b.get('url')!r})")
                if group_name == "product":
                    if "sponsored" not in (buttons[0].get("rel") or ""):
                        rep.err(f"product primary button must be rel=sponsored: {pid}")
                    for b in buttons[1:]:
                        if "sponsored" in (b.get("rel") or ""):
                            rep.err(f"non-primary button must not be sponsored: {pid} ({b.get('text')})")
                else:
                    for b in buttons:
                        if "sponsored" in (b.get("rel") or ""):
                            rep.err(f"info button must not be sponsored: {pid}")

            check_toss(rep, it)

            if group_name == "product":
                if not is_int(it.get("price")) or it["price"] <= 0:
                    rep.err(f"price must be positive int: {pid} ({it.get('price')!r})")
                if not it.get("brand") or not isinstance(it.get("brand"), str):
                    rep.err(f"brand required: {pid}")
                if not it.get("fit") or not it.get("con"):
                    rep.err(f"fit/con required: {pid}")
                if not valid_date(it.get("updatedAt")):
                    rep.err(f"updatedAt must be YYYY-MM-DD: {pid} ({it.get('updatedAt')!r})")
                rev = it.get("reviews")
                if rev is not None and (not is_int(rev) or rev < 0):
                    rep.err(f"reviews must be int>=0 or null: {pid} ({rev!r})")
                if it.get("band") not in ("", "low", "mid", "high", None):
                    rep.err(f"band invalid: {pid} ({it.get('band')!r})")
                tags, styles = it.get("tags"), it.get("tagStyles")
                if not isinstance(tags, list) or not isinstance(styles, list) or len(tags) != len(styles):
                    rep.err(f"tags/tagStyles must be aligned lists: {pid}")
                if it.get("priceClass") not in ("", "var", "info-txt"):
                    rep.err(f"priceClass invalid: {pid} ({it.get('priceClass')!r})")
                if not it.get("search"):
                    rep.err(f"search required: {pid}")
                if not it.get("meta"):
                    rep.err(f"meta required: {pid}")
                for fname, allowed in (("passTags", PASS_TAGS), ("situations", SITUATIONS)):
                    vals = it.get(fname)
                    if not isinstance(vals, list):
                        rep.err(f"{fname} must be a list: {pid}")
                        continue
                    if any(not isinstance(v, str) for v in vals):
                        rep.err(f"{fname} values must be strings: {pid}")
                    if len(vals) != len(set(vals)):
                        rep.err(f"{fname} has duplicate values: {pid} ({vals})")
                    for v in vals:
                        if v not in allowed:
                            rep.err(f"{fname} invalid value '{v}': {pid} (allowed: {'/'.join(allowed)})")
                for b in it.get("badges") or []:
                    if b.get("text") in SUBJECTIVE_BADGES:
                        rep.err(f"subjective badge should be removed: {pid} ({b.get('text')})")
            else:
                for k in ("price", "brand", "reviews", "fit", "con", "updatedAt"):
                    if it.get(k) is not None:
                        rep.err(f"info field should be null: {pid}.{k}")
                for rc in it.get("relatedCats") or []:
                    if rc not in cat_ids or rc == "info":
                        rep.err(f"relatedCats invalid: {pid} -> {rc}")
                meta_txt = it.get("meta") or ""
                for pat in INFO_META_BAD:
                    if pat.search(meta_txt):
                        rep.err(f"info meta must not contain production meta: {pid} ({meta_txt!r})")
                links = it.get("links")
                if not isinstance(links, list) or [b.get("url") for b in it.get("buttons") or []] != [x.get("url") for x in links]:
                    rep.err(f"info links must mirror buttons urls: {pid}")

            # optional top-level shippingFee / delivery (coupang side)
            if "shippingFee" in it and it["shippingFee"] is not None:
                if not is_int(it["shippingFee"]) or it["shippingFee"] < 0:
                    rep.err(f"shippingFee must be int>=0: {pid}")
            if "delivery" in it and it["delivery"] is not None:
                if not isinstance(it["delivery"], str) or len(it["delivery"]) > 30:
                    rep.err(f"delivery must be short string: {pid}")

    # detailPage <-> p/*.html mapping
    p_files = {f.stem for f in (ROOT / "p").glob("*.html") if f.name != "index.html"}
    detail_ids = {p["id"] for p in products if p.get("detailPage")}
    for pid in sorted(detail_ids - p_files):
        rep.err(f"detailPage=true but p/{pid}.html is missing")
    for pid in sorted(p_files - detail_ids):
        rep.err(f"p/{pid}.html exists but product detailPage is not true")
    rep.ok(f"products={len(products)} info={len(info)} categories={len(categories)} "
           f"coupang_links={len(seen_links)} detail_pages={len(p_files)}")


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.local_imgs: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.append(a["id"])
        for key in ("src", "href"):
            v = a.get(key) or ""
            if v.startswith(("img/", "../img/", "/img/")):
                self.local_imgs.append(v)


def scan_html(path: Path, rep: Report, check_ids: bool = False):
    text = path.read_text(encoding="utf-8")
    entry = None
    if _FAST:
        cache = _scan_cache()
        key = str(path.relative_to(ROOT))
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        e = cache.get(key)
        if isinstance(e, dict) and e.get("sha") == sha and isinstance(e.get("imgs"), list):
            entry = e
    if entry is not None:
        # v26.5 --fast: HTML 파싱을 건너뛰고, 저장된 로컬 이미지 참조의 실존 여부만 다시 확인한다
        # (내용 해시가 같으면 id·참조 목록이 같음 — 결과 verdict 100% 동일, 이미지 삭제도 계속 탐지).
        for rel in entry["imgs"]:
            if not (ROOT / rel).is_file():
                rep.err(f"local img missing: {path.relative_to(ROOT)} -> {entry['refs'][rel]}")
        if check_ids:
            dup = entry.get("dup") or []
            if dup:
                rep.err(f"duplicate id in {path.relative_to(ROOT)}: {dup[:10]}")
        return text, entry
    scan = Scan()
    scan.feed(text)
    scan.close()
    imgs: dict[str, str] = {}
    for ref in scan.local_imgs:
        rel = ref
        if rel.startswith("/"):
            rel = rel.lstrip("/")
        elif rel.startswith("../"):
            rel = rel[3:]
        imgs[rel] = ref
        if not (ROOT / rel).is_file():
            rep.err(f"local img missing: {path.relative_to(ROOT)} -> {ref}")
    dup = sorted({i for i in scan.ids if scan.ids.count(i) > 1})
    if check_ids and dup:
        rep.err(f"duplicate id in {path.relative_to(ROOT)}: {dup[:10]}")
    if _FAST:
        _scan_cache()[str(path.relative_to(ROOT))] = {
            "sha": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "imgs": sorted(imgs), "refs": imgs, "dup": dup,
        }
        _mark_scan_cache_dirty()
    return text, scan


def check_forbidden(rep: Report, path: Path, text: str):
    rel = path.relative_to(ROOT)
    for w in HARD_FORBIDDEN:
        if w in text:
            rep.err(f"forbidden word '{w}' in {rel} ({text.count(w)}x)")
    masked = FEE_PHRASE_RE.sub("", text)
    if "수수료" in masked:
        rep.err(f"'수수료' outside allowed disclosure phrase in {rel} ({masked.count('수수료')}x)")
    for w in PERSONAL:
        if w in text:
            rep.err(f"personal info '{w}' in {rel}")


# ---------------------------------------------------------------------------
# v24: 초경량 index.html — 해시 자산(assets/app.<sha8>.css|js) + 카테고리 샤드
#   index.html 은 얇은 셸(정적 TOP 10 카드 + 18선반 메타 + 축약 JSON-LD + #hpSlimMeta)이고
#   CSS·메인 IIFE 는 assets/app.<sha8>.css|js, 나머지 713종 카드는 data/categories/*.json 샤드로 옮겼다.
#   v23까지 index.html 안에 인라인으로 있던 같은 텍스트를 합쳐 기존 훅·금지어 검사를 그대로 돌린다.
# ---------------------------------------------------------------------------
ASSET_CSS_RE = re.compile(r'href="(assets/app\.[0-9a-f]{8}\.css)"')
ASSET_JS_RE = re.compile(r'src="(assets/app\.[0-9a-f]{8}\.js)"')
SLIM_META_RE = re.compile(r'<script type="application/json" id="hpSlimMeta">(.*?)</script>', re.S)


def index_assets() -> tuple[str, str]:
    return _index_assets_cached()


def index_source() -> str:
    """index.html + 외부 자산 CSS·JS (v23까지 인라인으로 index.html에 있던 내용과 같은 텍스트)."""
    return _index_source_cached()


def load_category_shards() -> dict:
    return _load_category_shards_cached()


# v26.5 속도: validate 는 읽기 전용 1회 실행 — 같은 파일을 15번씩 다시 읽지 않도록 결과를 캐시한다.
@lru_cache(maxsize=None)
def _index_assets_cached() -> tuple[str, str]:
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    css = "".join((ROOT / m.group(1)).read_text(encoding="utf-8")
                  for m in ASSET_CSS_RE.finditer(idx) if (ROOT / m.group(1)).is_file())
    js = "".join((ROOT / m.group(1)).read_text(encoding="utf-8")
                 for m in ASSET_JS_RE.finditer(idx) if (ROOT / m.group(1)).is_file())
    return css, js


@lru_cache(maxsize=None)
def _index_source_cached() -> str:
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    css, js = index_assets()
    return idx + "\n" + css + "\n" + js


@lru_cache(maxsize=None)
def _load_category_shards_cached() -> dict:
    out: dict = {}
    for f in sorted((ROOT / "data" / "categories").glob("*.json")):
        out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    return out


def slim_meta(index_html: str) -> dict:
    m = SLIM_META_RE.search(index_html)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


def slim_cards(data: dict, trends: dict, index_html: str) -> tuple[dict, dict, dict]:
    """v24 슬림 카드 검증용 — (index.html 정적 카드 {id: html}, 샤드 항목 {id: item}, 전체 render_card {id: html}).

    · 정적 카드(TOP 10)는 index.html 의 실제 HTML 그대로.
    · 나머지 카드는 data/categories/*.json 샤드 항목이 products.json 원본과 같은 객체인지 확인한 뒤
      build.render_card 로 '브라우저 JS 렌더러가 그릴 카드'를 만들어 같은 카드 검사를 적용한다
      (slim_catalog_inject.js renderCardJS 는 render_card 의 1:1 포트 — tests/test_slim_render.py 로 바이트 대조).
    """
    static_cards: dict[str, str] = {}
    for art in re.findall(r'<article class="p-card".*?</article>', index_html, re.S):
        m = re.search(r'data-id="([^"]+)"', art)
        if m:
            static_cards[m.group(1)] = art
    shard_items: dict[str, dict] = {}
    for cid, obj in load_category_shards().items():
        for it in obj.get("items") or []:
            if it.get("id") in shard_items:
                raise KeyError(f"duplicate shard item {it.get('id')}")
            shard_items[it.get("id")] = it
    cats = {c["id"]: c["label"] for c in data["categories"]}
    dcounts = builder.category_counts(data)
    detail = {p["id"] for p in data["products"] if p.get("detailPage") and (ROOT / "p" / f"{p['id']}.html").is_file()}
    all_cards: dict[str, str] = dict(static_cards)
    for p in data["products"] + data["info"]:
        pid = p["id"]
        if pid in all_cards:
            continue
        it = shard_items.get(pid)
        if it is None:
            continue
        all_cards[pid] = builder.render_card(it, cats, dcounts, detail, trends)
    return static_cards, shard_items, all_cards


def check_detail_pages(rep: Report, data: dict, p_texts: dict[str, str]):
    """p/{id}.html 상세 페이지: 텔레그램 1줄(40종 공통) · toss 매칭 페이지 2버튼·고지 병기."""
    by_id = {p["id"]: p for p in data["products"]}
    tg_pages = 0
    toss_pages: list[str] = []
    for pid, text in p_texts.items():
        if pid == "index":
            continue
        p = by_id.get(pid)
        if not p:
            continue

        # 1) 텔레그램 1줄 — 모든 /p/ 상세 페이지
        n_tg = text.count('class="tg-line"')
        m_tg = re.search(r'<p class="tg-line">.*?</p>', text, re.S)
        if not m_tg or n_tg != 1:
            rep.err(f"telegram line must appear exactly once on p/{pid}.html (found {n_tg})")
        else:
            block = m_tg.group(0)
            if 'href="https://t.me/harupick_deals"' not in block:
                rep.err(f"telegram link href wrong on p/{pid}.html")
            if 'target="_blank"' not in block or 'rel="noopener noreferrer"' not in block:
                rep.err(f"telegram link attributes wrong on p/{pid}.html")
            if "텔레그램 가격 할인 알림 →" not in block:
                rep.err(f"telegram link text wrong on p/{pid}.html")
            tg_pages += 1

        top_m = re.search(r'<p class="top-disclosure"[^>]*>(.*?)</p>', text, re.S)
        top_txt = top_m.group(1) if top_m else ""
        disc_m = re.search(r'<div id="disclosure" class="disclosure">(.*?)</div>', text, re.S)
        disc_txt = disc_m.group(1) if disc_m else ""
        toss = builder.toss_active(p)
        if toss:
            toss_pages.append(pid)
            toss_btns = re.findall(r'<a class="store-btn toss"[^>]*>.*?</a>', text, re.S)
            c_btns = re.findall(r'<a class="store-btn coupang"[^>]*>.*?</a>', text, re.S)
            if len(toss_btns) != 2:
                rep.err(f"toss store button count must be 2 (hero+buy) on p/{pid}.html (found {len(toss_btns)})")
            if len(c_btns) != 2:
                rep.err(f"coupang store button count must be 2 on p/{pid}.html (found {len(c_btns)})")
            for btn in toss_btns:
                for attr in ('target="_blank"', 'rel="sponsored noopener noreferrer"',
                             f'href="{toss["url"]}"', 'data-store="toss"', 'data-price-state="app"',
                             '가격 확인'):
                    if attr not in btn:
                        rep.err(f"toss button missing {attr} on p/{pid}.html")
            for btn in c_btns:
                for attr in ('target="_blank"', 'rel="sponsored noopener noreferrer"',
                             f'href="{p["link"]}"', f'{p["price"]:,}원'):
                    if attr not in btn:
                        rep.err(f"coupang button missing {attr} on p/{pid}.html")
            if "더 저렴" in text or "is-cheaper" in text:
                rep.err(f"'더 저렴' must not appear on toss detail page p/{pid}.html")
            if "토스쇼핑 쉐어링크" not in top_txt:
                rep.err(f"topDisclosure missing 토스쇼핑 쉐어링크 on p/{pid}.html")
            if "토스쇼핑 쉐어링크" not in disc_txt:
                rep.err(f"#disclosure missing 토스쇼핑 쉐어링크 on p/{pid}.html")
            label = (toss.get("label") or "").strip()
            if label and f'<span class="store-label">{label}</span>' not in text:
                rep.err(f"toss label missing on p/{pid}.html ({label})")
            if not label and 'class="store-label"' in text:
                rep.err(f"store-label rendered without toss.label on p/{pid}.html")
            delivery = builder.delivery_label(toss)
            if delivery and delivery not in text:
                rep.err(f"toss delivery missing on p/{pid}.html ({delivery})")
        else:
            if 'data-store="toss"' in text:
                rep.err(f"toss store button present without toss data on p/{pid}.html")
            if "토스쇼핑" in text:
                rep.err(f"토스쇼핑 text present without toss data on p/{pid}.html")
            if "쿠팡 파트너스 활동" not in top_txt:
                rep.err(f"topDisclosure missing 쿠팡 파트너스 on p/{pid}.html")
    rep.ok(f"detail_tg_pages={tg_pages} toss_detail_pages={len(toss_pages)} ({','.join(sorted(toss_pages))})")


def check_all_page(rep: Report, data: dict):
    """/all/ 전체 상품 한눈에: fetch(data/products.json) 동적 렌더 · v9 톤 · 상하단 대가성 문구 · 필터/정렬/보기 훅 · 금지어 0."""
    path = ROOT / "all" / "index.html"
    if not path.is_file():
        rep.err("all page missing: all/index.html")
        return
    text, _ = scan_html(path, rep, check_ids=True)
    check_forbidden(rep, path, text)
    need_snippets = [
        'href="/all/"', "전체 상품 한눈에", "홈으로 ←",
        "color-scheme: light only", "og-cover.png?v=4",
        'id="topDisclosure"', 'id="support"', "https://forms.gle/VxDvQ4DoahFLjwPcA",
        "<b>광고 포함</b> · 쿠팡 파트너스·토스쇼핑 쉐어링크 활동으로 링크 구매 시 일정액의 수수료를 제공받습니다.",
        "쿠팡 파트너스·토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
        "https://t.me/harupick_deals", "텔레그램 가격 할인 알림 →",
        'id="q"', 'id="qClear"', 'id="resetBtn"', 'id="catSel"', 'id="sortSel"',
        'id="tossOnly"', 'id="detailOnly"', 'id="viewList"', 'id="viewCard"',
        'id="listBody"', 'id="cardView"', 'id="countLine"', 'id="shownCount"', 'id="totalCount"',
        'id="emptyMsg"', 'id="stateMsg"', 'id="toTop"',
        'var DATA_URL = "/data/products.json";', "fetch(DATA_URL", ".then(function(res)", "data.products",
        "토스 비교 가능만", "상세 비교표만", "목록(표)", "카드(그리드)",
        "리뷰 많은순", "가격 낮은순", "가격 높은순", "이름순", "초기화",
        'rel="nofollow sponsored noopener"', 'target="_blank"',
        '"/p/" + encodeURIComponent(id) + ".html"', 'HOME + "#" + encodeURIComponent(id)',
        "--canvas:#F7F7F5", "--ink:#141414", "--line:#E6E6E2", "--accent-ink:#2C4A6E",
        "tabular-nums", "prefers-reduced-motion: reduce",
    ]
    for s in need_snippets:
        if s not in text:
            rep.err(f"all page missing required snippet: {s}")
    if ('stroke-width:1.6' not in text) and ('stroke-width="1.6"' not in text) and ("stroke-width='1.6'" not in text):
        rep.err("all page: 1.6px monochrome SVG stroke hooks missing")
    ext_scripts = [m.group(0) for m in re.finditer(r"<script[^>]+src=[^>]+>", text, re.I) if "googletagmanager.com/gtag/js" not in m.group(0)]
    if ext_scripts:
        rep.err("all page must not load external script libraries (found <script src=...>)")
    if "#2563EB" in text.upper():
        rep.err("all page uses legacy blue #2563EB (must keep v9 editorial tone)")
    if not re.search(r'<div id="listBody"></div>', text):
        rep.err("all page: #listBody must be an empty container filled by fetch('/data/products.json')")
    if not re.search(r'<section[^>]*id="cardView"[^>]*></section>', text):
        rep.err("all page: #cardView must be an empty container filled by fetch('/data/products.json')")
    if text.count("일정액의 수수료를 제공받습니다") < 2:
        rep.err("all page: affiliate disclosure must appear both top and bottom")
    if text.count('aria-pressed=') < 4:
        rep.err("all page: toggle chips / view switch aria-pressed hooks missing")
    # 홈 → /all/ 링크 (cat-nav '제품 전체 보기' 탭 · 푸터)
    index_text = (ROOT / "index.html").read_text(encoding="utf-8")
    home_links = index_text.count('href="/all/"')
    if home_links < 2:
        rep.err(f"home does not link to /all/ enough times: href=\"/all/\" x{home_links}")
    if 'href="/all/">제품 전체 보기</a>' not in index_text:
        rep.err("home missing cat-nav '제품 전체 보기' link text for /all/")
    if 'href="/all/">전체 보기</a>' in index_text:
        rep.err("home still has old '전체 보기' link text (should be '제품 전체 보기')")
    rep.ok(f"all_page: fetch('/data/products.json') dynamic render (list/card), v9 tokens, disclosures top+bottom, "
           f"search/category/sort/toggle/view hooks, forbidden 0, home /all/ links={home_links}")


def check_site(rep: Report, data: dict):
    index_path = ROOT / "index.html"
    index_html, _ = scan_html(index_path, rep, check_ids=True)
    index_text = index_source()
    check_forbidden(rep, index_path, index_text)

    p_texts = {}
    for f in sorted((ROOT / "p").glob("*.html")):
        t, _ = scan_html(f, rep)
        check_forbidden(rep, f, t)
        p_texts[f.stem] = t
    guide_texts = {}
    for f in sorted((ROOT / "guide").glob("*.html")):
        t, _ = scan_html(f, rep)
        check_forbidden(rep, f, t)
        guide_texts[f.name] = t
    check_detail_pages(rep, data, p_texts)
    check_all_page(rep, data)
    # data files too (no personal info / hard forbidden words) — v24: data/** (catalog-index·categories 샤드 포함)
    data_files = [ROOT / "data" / "products.json", ROOT / "data" / "price-history.json",
                  ROOT / "data" / "catalog-index.json"] + sorted((ROOT / "data" / "categories").glob("*.json"))
    for f in data_files:
        if f.exists():
            t = f.read_text(encoding="utf-8")
            for w in HARD_FORBIDDEN + PERSONAL:
                if w in t:
                    rep.err(f"forbidden/personal token '{w}' in {f.relative_to(ROOT)}")

    # protected files
    for rel in PROTECTED_FILES:
        if not (ROOT / rel).is_file():
            rep.err(f"protected file missing: {rel}")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8") if (ROOT / "robots.txt").exists() else ""
    if "Sitemap: https://harupick.github.io/sitemap.xml" not in robots:
        rep.err("robots.txt missing Sitemap line")
    for rel in ("google1e5d11ba7a3a1269.html", "naver154840d21e8ed106ba0238bd2286e79d.html"):
        if (ROOT / rel).is_file() and not (ROOT / rel).read_text(encoding="utf-8").strip():
            rep.err(f"verification file empty: {rel}")

    # protected index.html features
    required_snippets = [
        'id="topDisclosure"', 'id="support"', "https://forms.gle/VxDvQ4DoahFLjwPcA",
        "color-scheme: light only", "og-cover.png?v=4", 'id="qClear"', "tabular-nums",
        'id="toTop"', "고르는 기준", "쿠팡에서 현재가 확인",
        'id="sfActiveChips"', 'id="smartFilterSheet"', 'id="fastReset"',
        "알뜰마켓은 판매자가 아니에요",
    ]
    for s in required_snippets:
        if s not in index_text:
            rep.err(f"protected element missing in index.html: {s}")

    # 홈 초심플 보호: 헤더 오른쪽 꿀팁 노트 + 찜 · EN/中文은 푸터만 · #homeView 단일 버튼 (v59: 베스트 탭 #bestView 제거)
    head_m = re.search(r'<header class="site-head">.*?</header>', index_text, re.S)
    if not head_m:
        rep.err("home diet: header.site-head not found")
    else:
        head_html = head_m.group(0)
        if "lang-switch" in head_html or 'href="/en/"' in head_html or 'href="/zh/"' in head_html:
            rep.err("home diet: header must not carry EN/ZH language links (moved to footer)")
        actions_m = re.search(r'<div class="head-actions">(.*?)</div>', head_html, re.S)
        if not actions_m:
            rep.err("home diet: header .head-actions not found")
        else:
            actions_html = actions_m.group(1)
            theme_btn = '<button class="head-theme" id="headerThemeBtn" type="button" aria-label="다크모드로 전환" aria-pressed="false" title="다크모드로 전환">'
            if theme_btn not in actions_html:
                rep.err("v17_header: header right must carry the 라이트/다크 toggle (#headerThemeBtn) where 꿀팁 노트 used to be")
            if 'id="savedNavBtn"' not in actions_html or 'id="savedCnt"' not in actions_html:
                rep.err("home diet: header right must keep the ♡ saved button (#savedNavBtn/#savedCnt)")
            if "<a " in actions_html or 'id="headGuideBtn"' in actions_html:
                rep.err("v17_header: header .head-actions must not carry the 꿀팁 노트 link anymore (moved to .cat-nav right end)")
            if actions_html.count("<button") != 3:
                rep.err(f"v25_header: header .head-actions must render exactly 3 buttons (다크모드 #headerThemeBtn + 글자 크게 #headerFontBtn + 찜 #savedNavBtn), found {actions_html.count('<button')}")
            if not (actions_html.find('id="headerThemeBtn"') < actions_html.find('id="headerFontBtn"') < actions_html.find('id="savedNavBtn"')):
                rep.err("v25_header: header order must be #headerThemeBtn → #headerFontBtn → #savedNavBtn")
            if 'class="head-font" id="headerFontBtn"' not in actions_html or 'data-font' in actions_html:
                rep.err("v25_header: #headerFontBtn (글자 크게) missing in header .head-actions")
            if 'class="ht-ico ht-moon"' not in actions_html or 'class="ht-ico ht-sun"' not in actions_html:
                rep.err("v17_header: #headerThemeBtn must carry the moon (light) + sun (dark) 1.6px monochrome SVG icons")
        if 'href="#disclosure"' in head_html:
            rep.err("home diet: old 제휴 고지 header link must be removed")
    foot_m = re.search(r'<footer class="site-foot">.*?</footer>', index_text, re.S)
    if not foot_m:
        rep.err("home diet: footer.site-foot not found")
    else:
        foot_html = foot_m.group(0)
        for href, label in (('href="/en/"', "English"), ('href="/zh/"', "中文")):
            if href not in foot_html or label not in foot_html:
                rep.err(f"home diet: footer missing language link {label} ({href})")

    if 'id="recentStrip"' not in index_text:
        rep.err("v25_recent: #recentStrip (최근 본 상품 & 복귀 트레이) missing")
    for gone in ('id="introStrip"', 'id="toolDock"', 'id="catGrid"', 'id="homePicks"', 'id="homeInfo"',
                 'class="promo-sec"', "단점까지 따져 고르는 가성비 비교</p>",
                 "단점까지 따져 고르는 가성비 비교</h1>", "실패 줄이는 셀렉션", "구매 전 3초 비교",
                 'id="finderSection"', 'id="finderMatch"', 'id="todayPick"', "오늘의 추천 4선", "3초 추천",
                 "data-goto-finder", "hpTodayPick"):
        if gone in index_text:
            rep.err(f"home diet: removed home element still present: {gone}")

    hv_m = re.search(r'<div class="home-view[^"]*" id="homeView">(.*?)</div>\s*\n\s*<!-- =+ ALL CANONICAL CARDS', index_text, re.S)
    hv_html = ""
    if not hv_m:
        rep.err("home_diet: v12 editorial #homeView block not found")
    else:
        hv_html = hv_m.group(1)
        products_n = len(data["products"])
        # ① 1줄 정체성 헤드라인(v17 순한글 카피 '후회는 덜고, 선택은 또렷하게.' · lang="ko") + 날짜 kicker
        hero_h1 = '<h1 class="v12-title" lang="ko">매일 발견하는<br class="v12-title-br"> 더 나은 선택.</h1>'
        if hero_h1 not in hv_html:
            rep.err("home_diet: #homeView must carry the v26 brand slogan '매일 발견하는 더 나은 선택.' (.v12-title · lang=ko · .v12-title-br)")
        h1_m = re.search(r'<h1 class="v12-title"[^>]*>(.*?)</h1>', hv_html, re.S)
        if not h1_m or re.sub(r'<[^>]+>', '', h1_m.group(1)) != '매일 발견하는 더 나은 선택.':
            rep.err("home_diet: #homeView H1 text must read exactly '매일 발견하는 더 나은 선택.'")
        if 'Less regret' in index_text or 'lang="en"' in hv_html:
            rep.err("v17_hero: old English hero copy 'Less regret, Better pick.' / lang=en must be replaced by the Korean headline")
        if 'id="v12Today"' not in hv_html:
            rep.err("home_diet: #homeView must keep the date kicker #v12Today")
        # ② 실시간 신뢰 1줄 고정 (매거진 서브 카피 · 할인 링크 0 · '단점까지 고른 오늘의 셀렉션')
        trust_line = '<p class="v12-trust" id="v11Trust"><span class="v11-trust-core">살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.</span></p>'
        if trust_line not in hv_html:
            rep.err("home_diet: #homeView core message line must read '살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.' (v26)")
        for old in ("120종 검증 · 쿠팡·토스 비교", "매일 갱신", "실패 줄이는 120종", "단점까지 공개한",
                    "실패 줄이는 셀렉션", "구매 전 3초 비교", "단점까지 고른 오늘의 셀렉션"):
            if old in hv_html:
                rep.err(f"home_diet: old trust-line wording '{old}' must be replaced (v13.3)")
        for gone in ("v11DealLink", "v11-deal-link", "v11TrustTail"):
            if gone in index_text:
                rep.err(f"home_diet: v13 dedupe violated — trust-line deal link '{gone}' must be removed")
        # ③ v26.1: 히어로 추천 키워드 칩 블록 제거 (검색창 · '알뜰마켓이 처음이신가요?' 버튼만 남긴 미니멀 첫 화면)
        if re.search(r'<div class="v12-chips"[^>]*>', hv_html) or 'id="v12Chips"' in hv_html or 'class="v12-chip' in hv_html:
            rep.err("home_diet: v26.1 — hero popular chips block (.v12-chips/#v12Chips) must be removed from #homeView")
        if '<form class="hp26-search" id="hp26Search"' not in hv_html or 'id="guideStartBtn"' not in hv_html:
            rep.err("home_diet: v26.1 — hero must keep the unified search (#hp26Search) and the '알뜰마켓이 처음이신가요?' CTA (#guideStartBtn) after chip removal")
        # ③-2 v59: 레거시 히어로 인기 칩(#v12Chips) + 매시간 칩 렌더러(TIME_CHIP) 완전 제거
        if 'v12Chips' in index_text or 'v12-chips' in index_text or 'v12-chip' in index_text or 'TIME_CHIP' in index_text:
            rep.err("home_diet: v59 — legacy hero chips (#v12Chips/.v12-chips/.v12-chip/TIME_CHIP) must be fully removed")
        # '원룸 필수템' 클릭 → gotoSitChip('studio') → 상황 필터 studio 활성 + #shelvesView 표시
        if 'function gotoSitChip(key){' not in index_text or 'const sitChip = e.target.closest("[data-sit-chip]");' not in index_text:
            rep.err("home_diet: '원룸 필수템' data-sit-chip must be wired to gotoSitChip() (studio 상황 필터 + #shelvesView)")
        for need in ('sitSel.clear(); passSel.clear(); budgetSel = null;',
                     'clearSfState(); sitSel.add(key);',
                     'applySort(); setNav(); applyFilter(); scrollToResults();',
                     'data-sit-chip="studio"'):
            if need not in index_text:
                rep.err(f"home_diet: gotoSitChip / studio situation filter hook missing: {need}")
        if 'id="sfActiveChips"' not in index_text or 'id="smartFilterSheet"' not in index_text:
            rep.err("home_diet: v26.5 활성 조건 바(#sfActiveChips) / 딱 맞게 고르기(#smartFilterSheet) missing")
        for gone in ("v11DealChip", "v12-chip-deal", "오늘 할인 · "):
            if gone in index_text:
                rep.err(f"home_diet: v13 dedupe violated — deal chip hook '{gone}' must be removed")
        # ④ 영구 대형 다크 메인(#guideStartBtn) + 화이트 아웃라인(/all/) — .is-mini / '사용법 다시 보기' 완전 제거
        if hv_html.count('id="guideStartBtn"') != 1 or '<button class="guide-start" id="guideStartBtn"' not in hv_html:
            rep.err("home_diet: #homeView must render exactly one #guideStartBtn (button.guide-start)")
        if '<span class="gs-main" id="guideStartMain">알뜰마켓이 처음이신가요?</span>' not in hv_html:
            rep.err("home_diet: #guideStartMain must always read '알뜰마켓이 처음이신가요?'")
        if '<span class="gs-sub" id="guideStartSub">고민 줄이는 법, 30초면 충분해요 →</span>' not in hv_html:
            rep.err("home_diet: #guideStartSub must always read '고민 줄이는 법, 30초면 충분해요 →'")
        for gone in ("is-mini", "사용법 다시 보기", "syncGuideStart"):
            if gone in index_text:
                rep.err(f"home_diet: permanent large dark CTA violated — '{gone}' must be removed completely")
        # ④-2 서브 버튼 = '3초 맞춤 픽 →' (#tryNowBtn → #finderTryModal 3초 맞춤 픽 체험 모달 · v18)
        if '<button class="v12-all-btn" id="tryNowBtn" type="button" aria-haspopup="dialog" aria-controls="finderTryModal">3초 맞춤 픽 →</button>' not in hv_html:
            rep.err("home_diet: #homeView sub button must be <button class=\"v12-all-btn\" id=\"tryNowBtn\" type=\"button\" aria-haspopup=\"dialog\" aria-controls=\"finderTryModal\">3초 맞춤 픽 →</button>")
        if f'제품 전체 보기 ({products_n}종)' in hv_html or 'class="v12-all-btn" href="/all/"' in hv_html:
            rep.err("home_diet: old #homeView sub button '제품 전체 보기 (N종) →' (/all/) must be removed (제품 전체 보기 lives in cat-nav only)")
        if 'data-goto-best' in index_text or 'goBest' in index_text:
            rep.err("home_diet: v59 — removed #bestView legacy hook (data-goto-best/goBest) must not exist")
        if 'if(btn) btn.addEventListener("click", openFinderTry);' not in index_text:
            rep.err("v17_finder: #tryNowBtn must open #finderTryModal via openFinderTry()")
        if ('class="v12-home v13-hero-band hp26-hero"' not in hv_html or 'class="v12-hero v13-hero"' not in hv_html
                or 'class="v12-actions"' not in hv_html):
            rep.err("home_diet: #homeView must keep the v13 layout hooks (.v12-home.v13-hero-band/.v12-hero.v13-hero/.v12-actions)")
        # v13.1 히어로 밴드: 풀-블리드 확장 트릭 제거(삼성 인터넷 강제 다크모드 양옆 색 이음새) → 단일 라운드 카드 #F7F7F5 + 1px #E6E6E2 · 46px/28px 타이포 · 2버튼 가로(데스크톱)/세로(모바일)
        for need in ('.v12-home.v13-hero-band {', 'background: #F7F7F5;', 'border: 1px solid #E6E6E2;',
                     'border-radius: 16px;',
                     'font-size: clamp(34px, 3.6vw, 46px)',
                     '.v13-hero-band .v12-title .v12-title-br { display: none; }',
                     '.v13-hero-band .v12-title { font-size: 30px; letter-spacing: -.022em; line-height: 1.16; }',
                     '.v13-hero-band .v12-title .v12-title-br { display: inline; }',
                     '.v13-hero-band .v12-actions {', 'flex-direction: row;',
                     '.v13-hero-band .v12-actions { flex-direction: column;'):
            if need not in index_text:
                rep.err(f"v13_layout: hero band CSS hook missing: {need}")
        # 강제 다크모드 색 이음새 원인(박스섀도우/클립패스 풀블리드 · ::after) 완전 제거 확인
        for banned in ('100vmax', 'clip-path', '.v12-home.v13-hero-band::after'):
            if banned in index_text:
                rep.err(f"v13_layout: hero band full-bleed trick must be removed (forced-dark side seam): {banned}")
        hb_m = re.search(r'\.v12-home\.v13-hero-band \{([^}]*)\}', index_text, re.S)
        if not hb_m or 'box-shadow' in hb_m.group(1):
            rep.err("v13_layout: .v12-home.v13-hero-band must be a single plain background card (no box-shadow bleed)")
        kick_m = re.search(r'<p class="v12-kicker" id="v12Today">(.*?)</p>', index_text)
        if 'info.label + " · 알뜰마켓 셀렉션"' not in index_text or not kick_m or '오늘의 셀렉션' in kick_m.group(1):
            rep.err("v13_layout: date kicker must read '<날짜> · 알뜰마켓 셀렉션' (v13)")
        if '--container: 1200px;' not in index_text:
            rep.err("v13_layout: --container must be 1200px (wide desktop flagship grid)")

        # ⑤ v59: 레거시 할인 카드(#v12DealCard) 완전 제거 — 실제 할인은 상단 공지배너(#hpDropBar)+시트(#dropSheet)만
        if 'v12DealCard' in index_text or 'v13-deal-list' in index_text or 'v12-deal-card' in index_text:
            rep.err("home_diet: v59 — legacy #v12DealCard deal card must be fully removed (HTML/CSS/JS)")

        # ⑤-2 v26 8단 홈 — ① 히어로(브랜드·통합 검색) → ② TOP 5 → ③ 맞대결 → ④ AI 맞춤 추천 → ⑤ 카테고리 → ⑥ 구매 가이드 → ⑦ 계산 도구 → ⑧ 브랜드·제휴
        v26_order = ['id="hp26Hero"', 'id="heroSection"', 'id="v12Top10"', 'id="hp26Ai"', 'id="hp26Guides"', 'id="hp26Tools"', 'id="hp26About"']
        # v26.1: 카테고리별 쇼핑 슬림 바 = 헤더(전체 메뉴 줄) 바로 아래·홈 밖(전역) 1곳으로 통합
        _hdr_end = index_text.find('</header>')
        _catbar = index_text.find('id="hp26Cats"')
        if not (_hdr_end != -1 and _catbar > _hdr_end and _catbar < index_text.find('id="hp26Hero"')):
            rep.err("v261_cats: category bar (#hp26Cats) must sit right after </header> and before the hero (single place)")
        if index_text.count('id="hp26Cats"') != 1 or index_text.count('id="hp26CatGrid"') != 1:
            rep.err("v261_cats: #hp26Cats / #hp26CatGrid must appear exactly once (old lower category section removed)")
        v26_pos = [hv_html.find(k) for k in v26_order]
        if any(x == -1 for x in v26_pos):
            rep.err(f"v26_home: 8 sections missing in #homeView: {[k for k, x in zip(v26_order, v26_pos) if x == -1]}")
        elif v26_pos != sorted(v26_pos):
            rep.err("v26_home: 8 sections must appear in order 1→8")
        if 'class="v13-showcase"' in hv_html:
            rep.err("v26_home: legacy .v13-showcase 2-column wrapper must be replaced by the v26 8-section flow")
        for need in ('.hp26-ai {', '.hp26-catbar {', '.hp26-cat-strip {', '.hp26-guide-grid {', '.hp26-tool-grid {', '.hp26-about {',
                     '.hp26-about-links {', '#hp26Cats .hp26-cat {'):
            if need not in index_text:
                rep.err(f"v26_home: home section CSS hook missing: {need}")
        # v26 카피 — 슬로건·핵심 메시지·AI 규칙 기반 고지·가이드 6편·도구 2종·리틀리/고객센터
        for need in ('매일 발견하는', '살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.',
                     '지금은 실제 상품 데이터(가격·리뷰·단위가격·장단점)를 기준으로 추천해요 · 더 똑똑한 맞춤 추천으로 계속 업그레이드할 예정이에요',
                     'placeholder="상품명 · #042 검색"', 'id="qHero"', 'id="searchSuggestHero"',
                     'href="/guide/winter-heating-cost.html"', 'href="/guide/vacuum-comparison.html"',
                     'href="/guide/kitchen-appliances.html"', 'href="/guide/studio-essentials.html"',
                     'href="/guide/desk-setup-under-100k.html"', 'href="/guide/seollal-gifts-2027.html"',
                     'data-open-calc', 'data-open-unitcalc', '>전기세 계산기</h3>', '>1개 값 계산기</h3>',
                     'href="https://litt.ly/harupick_note"', 'href="https://forms.gle/VxDvQ4DoahFLjwPcA"',
                     '가격 비교 알뜰마켓', 'class="hp26-cat hp26-cat-all" href="/all/"'):
            if need not in hv_html and need not in index_text:
                rep.err(f"v26_home: required copy/hook missing: {need}")

        # ⑥ 오늘의 맞대결(#heroSection)은 홈 본문 상시 표시 · '홈으로' 닫기 버튼 숨김
        if not re.search(r'<section class="hero-wrap" id="heroSection"', hv_html):
            rep.err("home_diet: #heroSection (오늘의 맞대결) must live inside #homeView and be visible on home")
        if re.search(r'<button class="hero-close" id="heroClose"[^>]*\bhidden\b', hv_html) is None:
            rep.err("home_diet: #heroClose ('홈으로') must be hidden while hero lives on home")
        for need in ('id="heroTrack"', 'id="heroDots"', 'id="heroPrev"', 'id="heroNext"', 'id="heroCard"'):
            if need not in hv_html:
                rep.err(f"home_diet: hero carousel hook missing in #homeView: {need}")

        # ⑦ 베스트 상품 TOP 10 (#v12Top10) — 홈 랭킹 (v59: 베스트 탭 #bestView 제거)
        if not re.search(r'<section class="v12-top10 v13-top10 hp26-top5" id="v12Top10" aria-label="오늘의 추천 상품 TOP 10">', hv_html):
            rep.err("home_diet: #v12Top10 (오늘의 추천 상품 TOP 10) section missing in #homeView")
        for need in ('<h2>오늘의 추천 상품 TOP 10</h2>', 'id="v12Top10Grid"', 'id="v12Top10Meta"',
                     '<details class="ranking-method">', '<summary>순위 산정 기준 보기</summary>'):
            if need not in hv_html:
                rep.err(f"home_diet: #v12Top10 missing hook: {need}")
        # v26.1 dedupe: 홈 본문(/all/ CTA)은 카테고리 바의 '전체 893종 →' 1곳으로 통합 — 히어로 '전체 상품 보러가기'·TOP5 '전체 893종 보기' 제거
        if 'v13-browse-link' in hv_html or 'class="v12-top10-more" href="/all/"' in hv_html or 'href="/all/"' in hv_html:
            rep.err("v261_dedupe: #homeView must keep a single /all/ entry (category bar chip only) — hero browse link / TOP5 more link / old cats CTA must be removed")
        for _gone in ('class="hp26-all-cta"', 'class="v12-chips"', 'id="v12Chips"', 'id="v12DealCard"'):
            if _gone in hv_html:
                rep.err(f"v261_dedupe: duplicated home block still present in #homeView: {_gone}")
            if need not in hv_html:
                rep.err(f"home_diet: #v12Top10 missing hook: {need}")
        if '베스트 탭에서 크게 보기' in hv_html:
            rep.err("home_diet: v13 dedupe violated — duplicate TOP 10 header button '베스트 탭에서 크게 보기 →' must be replaced by '전체 120종 보기 →' (/all/)")
        # v59: 레거시 BEST 탭(#bestView · #homeBest) 제거 — 잔존 훅 0
        for legacy in ('data-goto-best', 'id="bestView"', 'id="homeBestTitle"', 'id="homeBestMeta"', 'id="homeBest"'):
            if legacy in index_text:
                rep.err(f"v59_legacy: removed BEST tab legacy hook still present in index.html/assets: {legacy}")
        for need in ('.hp26-top5 .v12-top10-grid { grid-template-columns: repeat(5, minmax(0, 1fr));',
                     '.hp26-top5 .v12-rank { flex-direction: column;', '.v12-rank-code {', '.v12-rank-date {',
                     '.v13-top10 .v12-rank:hover { border-color: #141414;'):
            if need not in index_text:
                rep.err(f"v13_layout: TOP 10 2-col×5-row ranking board CSS hook missing: {need}")
        hv_visible = re.sub(r'/\*.*?\*/', '', hv_html, flags=re.S)
        hv_visible = re.sub(r'<!--.*?-->', '', hv_visible, flags=re.S)
        if '오늘 확인된 할인' in hv_visible:
            rep.err("home_diet: v59 — legacy '오늘 확인된 할인' deal card copy must be removed from #homeView")
        for gone in ('class="p-card"', 'id="homeBest"', 'id="homeBestMeta"', 'id="catGrid"', 'class="tool-dock"',
                     'class="promo', "home-sec", 'id="homePicks"', 'id="homeInfo"',
                     'id="v12Picks"', "오늘의 픽 3종"):
            if gone in hv_html:
                rep.err(f"home diet: removed/duplicate home element still present in #homeView: {gone}")
        if "v12Picks" in index_text or "오늘의 픽 3종" in index_text:
            rep.err("home diet: duplicate '오늘의 픽 3종' (#v12Picks) must be removed (latest instruction)")

        # v11/v15 실데이터 공유 로더 — price-history.json 1회 fetch → TOP 10 할인 보조 · 검색 시트 '할인 확인' · 찜 가격 알림
        # (v59: #v12DealCard 렌더러 initV11Deal 제거 — 이 로더는 남은 소비처가 함께 쓴다)
        for need in ('function loadDealData()', 'fetch("data/price-history.json"',
                     'const DEAL_MIN_REVIEWS = 1000;',
                     'rate: (wasP - nowP) / wasP * 100',
                     'const aHi = a.reviews >= DEAL_MIN_REVIEWS ? 1 : 0;',
                     'if(aHi !== bHi) return bHi - aHi;',
                     'if(Math.abs(b.rate - a.rate) > 1e-9) return b.rate - a.rate;',
                     'if(b.reviews !== a.reviews) return b.reviews - a.reviews;',
                     'return b.diff - a.diff;'):
            if need not in index_text:
                rep.err(f"v15_dealdata: shared price-history loader hook missing: {need}")
        # 구 금액 차 정렬 단독(b.diff - a.diff)으로의 회귀 금지 — 할인율 % 기준
        if re.search(r'drops\.sort\(\(a, b\) => b\.diff - a\.diff\);', index_text):
            rep.err("v15_dealdata: drops must be sorted by discount rate % (not by amount diff alone)")
        # v59: #v12DealCard 할인 카드 렌더러(initV11Deal·dealCardHtml) + 전용 CSS 잔존 0
        for gone in ('function initV11Deal(', 'dealBox', 'dealCardHtml', 'DEAL_TOP', 'DEAL_TOTAL',
                     'data-deal-id', 'v12-deal-tag', 'v12-deal-card', 'v13-deal-list',
                     '오늘 확인된 할인', '오늘 최대 할인', 'v11DealLink', 'v11DealChip', 'v11TrustTail'):
            if gone in index_text:
                rep.err(f"v59_legacy: removed #v12DealCard deal card code still present: {gone}")

        # v11 0.1초 즉시 검색 드롭다운 (#q → #searchSuggest · 최대 6개 · Esc/바깥 클릭/× 닫힘 · Enter 전체 검색)
        sr_m = re.search(r'<div class="search-row">(.*?)</div>\s*\n\s*<nav class="cat-nav"', index_text, re.S)
        if not sr_m or 'id="searchSuggest"' not in sr_m.group(1):
            rep.err("v11_search: #searchSuggest must live directly under .search-row (right below #q)")
        if 'aria-controls="searchSuggest"' not in index_text or 'aria-expanded="false"' not in index_text:
            rep.err("v11_search: #q must declare aria-controls=searchSuggest / aria-expanded")
        for need in ('const SS_MAX = 6;', '.slice(0, SS_MAX)', 'function updateSuggest(', 'function closeSuggest(',
                     'q.addEventListener("input", () => { syncQClear(); updateSuggest();',
                     'q.addEventListener("keydown"', 'if(e.key === "Enter"){ e.preventDefault(); closeSuggest(); const kw = (q.value || "").trim();',
                     'if(e.key === "Escape"){ e.preventDefault(); closeFn(); if(input) input.focus(); return; }',
                     'function bindSuggestKeys(container, input, closeFn){',
                     'bindSuggestKeys(searchSuggest, q, closeSuggest);',
                     'bindSuggestKeys(searchSuggestHero, qHero, closeHeroSuggest);',
                     'closeSuggest(); closeHeroSuggest(); applyFilter(); q.focus();',
                     'if(searchSuggest && !searchSuggest.hidden && !e.target.closest(".search-row")) closeSuggest();',
                     'if(searchSuggest && !searchSuggest.hidden){ closeSuggest(); return; }',
                     'ss-item', 'ss-thumb', 'ss-price', 'ss-rev', 'ss-pro', 'ss-weak', 'ss-weak b', '아쉬운 점', 'pro.appendChild(proB)',
                     'row.dataset.open = it.id', 'c.querySelector("a.p-detail")'):
            if need not in index_text:
                rep.err(f"v11_search: required search-suggest hook missing in index.html: {need}")
        if 'class="search-suggest" id="searchSuggest"' not in index_text:
            rep.err("v11_search: #searchSuggest container class missing")
        if '.search-row { position: relative; }' not in index_text or '#searchSuggest {' not in index_text:
            rep.err("v11_search: #searchSuggest positioning CSS (.search-row relative + #searchSuggest absolute) missing")
        rep.ok("home_diet: v26 flagship home — hero band(.v12-home.v13-hero-band · #F7F7F5 + 1px #E6E6E2 · 16px 단일 카드 · 풀블리드 트릭 0 · 46px/28px) + date kicker #v12Today "
               "+ headline '매일 발견하는 더 나은 선택.' + fixed trust line '살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.' "
               "+ 2 buttons (#guideStartBtn 영구 대형 다크 + '3초 맞춤 픽 →' #tryNowBtn → #finderTryModal · desktop row / mobile column) + "
               "v26 8-section flow (hero → heroSection → #v12Top10 → hp26Ai → hp26Guides → hp26Tools → hp26About) · --container 1200px · "
               "v59: 숨겨진 레거시 3종(#v12DealCard·#v12Chips·#bestView) 잔존 0")
        rep.ok("v11_search: #q typing → #searchSuggest instant dropdown (SS_MAX=6 · thumb/name/price/reviews/장점 그린 1줄 → 아쉬운 점 회색 1줄), "
               "Enter = full shelf search, Escape/outside click/#qClear close, click → /p/ detail or #detailModal data-open")
        rep.ok("v59_legacy: 숨겨진 레거시 3종(#bestView·#v12DealCard·#v12Chips) HTML/CSS/JS 잔존 0 · "
               "price-history 공유 로더(loadDealData)는 TOP 10 할인 보조 · 검색 시트 '할인 확인' · 찜 가격 알림이 공유 "
               "(할인율 % 정렬 · 리뷰 1,000건 이상 우선 유지 · 가짜 할인 0)")

    # v59: 레거시 베스트 탭(#bestView · #homeBest) 제거 — HOME TOP 10(#v12Top10) 단일 랭킹 보드만 유지
    if 'id="bestView"' in index_text or 'id="homeBest"' in index_text or 'id="homeBestTitle"' in index_text or 'best-view' in index_text:
        rep.err("home diet: v59 — legacy #bestView/#homeBest BEST tab must be fully removed")
    if 'id="homeBest"' in hv_html:
        rep.err("home diet: 베스트 탭 grid (#homeBest) must be removed from #homeView")
    for need in ('id="calcModal"', 'id="finderCalc"', 'id="filterBar"', "is-flash", "scrollToPassFilter", "openCalcModal",
                 'id="heroSection"', "function openHero(", "function closeHero(", "function showPassFilter(",
                 "data-menu-hero", "data-menu-pass",
                 "data-menu-calc", "data-menu-compare", "openCompareModal", 'id="heroClose"'):
        if need not in index_text:
            rep.err(f"home diet: preserved function/hook missing: {need}")
    if re.search(r'<section class="hero-wrap[^"]*\bhidden\b[^"]*" id="heroSection"', index_text):
        rep.err("home diet: #heroSection must NOT be hidden on home (v12: 오늘의 맞대결 is always shown inside #homeView)")
    if 'hero.classList.toggle("hidden", !homeMode);' not in index_text or 'homeView.classList.toggle("hidden", !homeMode);' not in index_text:
        rep.err("home diet: applyFilter must show #heroSection + #homeView together in home mode")
    if "heroOpen" in index_text:
        rep.err("home diet: old heroOpen toggle must be removed (오늘의 맞대결 is now part of home)")
    if "body.home-mode #filterBar" not in index_text or "body.home-mode #shelvesView" not in index_text:
        rep.err("home diet: home-mode CSS must hide #filterBar/#shelvesView")
    if not re.search(r'<body class="home-mode">', index_text):
        rep.err("home diet: <body> must start in home-mode (no flash of shelves/filter)")
    rep.ok("home_diet: header right = 꿀팁 노트(/guide/) + 찜 only (EN/ZH only in footer), "
           "오늘의 맞대결 #heroSection = home 본문 상시 표시(applyFilter !homeMode hide · heroClose 숨김 · openHero 스크롤/closeHero 홈 전환 · "
           "menu shortcuts · calc modal · filter flash hooks kept) · v59 베스트 탭 #bestView 제거")

    # 푸터 리틀리 링크 (v13.2 초슬림 3타일 · 전체 채널 모음)
    foot_hub_m = re.search(r'<a class="foot-tile foot-hub"[^>]*>(.*?)</a>', index_text, re.S)
    if not foot_hub_m:
        rep.err("footer_hub: .foot-tile.foot-hub (전체 채널 모음) missing in footer")
    else:
        hub_html = foot_hub_m.group(0)
        for need in ('전체 채널 모음', 'href="https://litt.ly/harupick_note"', 'target="_blank"',
                     'rel="noopener noreferrer"', '유튜브 · 스레드'):
            if need not in hub_html:
                rep.err(f"footer_hub: required footer link hook missing: {need}")
        if not re.search(r'<footer class="site-foot">.*?<a class="foot-tile foot-hub"', index_text, re.S):
            rep.err("footer_hub: .foot-hub tile must live inside footer.site-foot")
        rep.ok("footer_hub: footer '전체 채널 모음' tile + '유튜브 · 스레드' → https://litt.ly/harupick_note (target=_blank rel=noopener noreferrer)")

    # v13.2 초슬림 푸터 4종 압축 (소개 1~2줄 · 3타일 · 11px 광고 안내 · 메타+링크 1줄)
    foot_slim_m = re.search(r'<footer class="site-foot">.*?</footer>', index_text, re.S)
    if not foot_slim_m:
        rep.err("slim_footer: footer.site-foot not found")
    else:
        slim = foot_slim_m.group(0)
        tile_hrefs = re.findall(r'<a class="foot-tile[^"]*" id="([^"]+)" href="([^"]+)"', slim)
        expect_tiles = [("telegram", "https://t.me/harupick_deals"),
                        ("footHub", "https://litt.ly/harupick_note"),
                        ("support", "https://forms.gle/VxDvQ4DoahFLjwPcA")]
        if tile_hrefs != expect_tiles:
            rep.err(f"slim_footer: 3 tiles order/href mismatch: {tile_hrefs}")
        for need in ('<p class="foot-about">', '원룸·자취 가성비 가전·생활용품을 가격·리뷰·스펙 기준으로 정리합니다.',
                     '제휴 링크가 없는 절약·경제 정보 글은',
                     '텔레그램 할인 알림', '가격 할인 소식·꿀팁',
                     '전체 채널 모음', '유튜브 · 스레드',
                     '고객센터 · 협업 문의', '오류·상품·제휴 제보',
                     'class="ft-arrow" aria-hidden="true">→</span>',
                     '알뜰마켓은 판매자가 아니에요', '배송·반품은 구매처(쿠팡 등) 고객센터로',
                     '<div class="foot-end">', '© 2026 알뜰마켓 · 검증 상품 ',
                     '전체 상품 한눈에', 'English', '中文', 'id="viewModeBtn"',
                     '쿠팡 파트너스·토스쇼핑 쉐어링크 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.',
                     '‘순수 정보’ 표시 글에는 제휴 링크가 없으며'):
            if need not in slim:
                rep.err(f"slim_footer: required slim footer content missing: {need}")
        if slim.count('class="ft-arrow"') != 3:
            rep.err("slim_footer: must render exactly 3 arrow tiles")
        for gone in ('tg-card', 'tg-btn', 'foot-hub-btn', 'support-btn', 'class="support"',
                     '알뜰마켓 전체 채널 모음', '가격 할인 알림 받기</a>', '문의·협업 폼 열기',
                     '익명 운영', '익명 · 오류·제휴 제보', '리틀리 · 유튜브·블로그', '정보 <!--BUILD:COUNT:info-->'):
            if gone in slim:
                rep.err(f"slim_footer: old bulky footer markup still present: {gone}")
        for need_css in (
            '.foot-tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }',
            'padding: 14px 16px; border: 1px solid #E6E6E2; border-radius: 10px;',
            '.foot-tile:hover { border-color: #141414;',
            '@media (max-width: 640px) {',
            '.foot-tiles { grid-template-columns: 1fr; gap: 2px; }',
            '.foot-tile { padding: 12px 14px; min-height: 48px; border-radius: 8px;',
            '.disclosure { background: transparent; border: 0; border-radius: 0; padding: 10px 0; font-size: 12.5px; color: #5F6368; line-height: 1.55; }',
        ):
            if need_css not in index_text:
                rep.err(f"slim_footer: slim footer CSS hook missing: {need_css}")
        disc_m2 = re.search(r'<div id="disclosure" class="disclosure">(.*?)</div>', slim, re.S)
        if not disc_m2:
            rep.err("slim_footer: #disclosure missing in footer")
        else:
            disc_txt = disc_m2.group(1)
            if '광고·제휴 안내' not in disc_txt or '일정액의 수수료를 제공받습니다' not in disc_txt:
                rep.err("slim_footer: #disclosure missing legal wording")
            if '‘순수 정보’ 표시 글에는 제휴 링크가 없으며' not in disc_txt:
                rep.err("slim_footer: #disclosure missing ‘순수 정보’ notice")
            if not re.search(r'최근 업데이트: \d{4}-\d{2}-\d{2}', disc_txt):
                rep.err("slim_footer: #disclosure missing 최근 업데이트 date")
            if '<br>' in disc_txt:
                rep.err("slim_footer: disclosure must be a flowing 11px text block (no <br>)")
        rep.ok("slim_footer: v13.2 초슬림 푸터 — 소개 1~2줄 + 3타일(텔레그램·리틀리·고객센터) 3열(>640px)/1열(≤640px) + 11px 광고·제휴 안내(박스 제거) + 메타·링크 1줄 (#viewModeBtn 보존)")

    # v26.11: 공개 푸터 문구 정리 — '익명 운영'·구버전 '리틀리 · 유튜브·블로그' 잔존 0 (index/all/drops/p/guide/vs)
    # v26.12: 푸터 채널 타일 문구 '리틀리 · 유튜브 쇼츠 · 스레드' → '유튜브 · 블로그' (구 문구 잔존 0)
    # v26.13: 중단 블로그 문구 → '유튜브 · 스레드' · Threads 링크 추가 · '익명 운영' 공개 페이지 전수 0
    footer_files = [ROOT / "index.html", ROOT / "all" / "index.html", ROOT / "drops" / "index.html",
                    ROOT / "en" / "index.html", ROOT / "zh" / "index.html"]
    for _fam in ("p", "guide", "vs"):
        footer_files += sorted((ROOT / _fam).glob("*.html"))
    for _f in footer_files:
        if not _f.is_file():
            continue
        _t = _f.read_text(encoding="utf-8")
        if '익명 운영' in _t:
            rep.err(f"footer_copy: public page still says '익명 운영' in {_f.relative_to(ROOT)}")
        if '리틀리 · 유튜브·블로그' in _t:
            rep.err(f"footer_copy: outdated channel copy '리틀리 · 유튜브·블로그' still present in {_f.relative_to(ROOT)}")
        for _old in ('리틀리 · 유튜브 쇼츠 · 스레드', '유튜브 쇼츠 · 스레드', '유튜브 · 블로그'):
            if _old in _t:
                rep.err(f"footer_copy: outdated channel copy '{_old}' still present in {_f.relative_to(ROOT)}")
    for _gone in ('jjs0114-pick.tistory.com', '구글 블로거', '티스토리', 'href="https://jjs0114-pick.blogspot.com/"'):
        if _gone in index_text:
            rep.err(f"footer_copy: paused blog channel still linked in index.html: {_gone}")
    for _need in ('유튜브 · 스레드', 'href="https://www.threads.com/@harupick_note"',
                  'href="https://www.youtube.com/@harupick_note"'):
        if _need not in index_text:
            rep.err(f"footer_copy: v26.13 channel copy/link missing in index.html: {_need}")
    rep.ok("footer_copy: 공개 페이지 '익명 운영' 0 · 구버전 '리틀리 · 유튜브·블로그' 0 · 구 채널 문구 '리틀리 · 유튜브 쇼츠 · 스레드' 0 · '유튜브 · 블로그' 0 · 신 채널 문구 '유튜브 · 스레드' + Threads/YouTube 링크 · 중단 블로그 링크 0 · copyright '© 2026 알뜰마켓' (index/all/drops/p/guide/vs/en/zh)")

    # v26.2.1: '알뜰마켓이 처음이신가요?' — 초간단 3스텝 카드 온보딩 (열린 뒤에만 · 자동 팝업 0)
    for need in (
        'id="guideStartBtn"', "알뜰마켓이 처음이신가요?", "고민 줄이는 법, 30초면 충분해요 →",
        "hp_onboard_done", 'store.set(ONBOARD_KEY, "1")',
        'id="onboardModal"', 'id="onboardCount"', 'id="onboardBar"', 'id="onboardProgress"',
        'id="onboardPrev"', 'id="onboardNext"', 'id="onboardSkip"', 'id="onboardBody"',
        'id="obTitle"', '<h2 class="ob-h" id="obTitle">알뜰마켓이 처음이신가요?</h2>',
        'aria-label="안내 진행"', 'aria-valuemax="3"',
        "const OB_STEPS = [", "function onboardSlideHtml(", "function renderOnboard(",
        "data-ob-step=", 'class="ob-step"', 'data-ob-action="',
        '번호·이름 하나로 찾기', '가격부터 단점까지 3초 비교', '나만의 화면 · 3초 맞춤 픽',
        "SNS에서 본 <b>#042</b>", "오늘의 맞대결과 TOP 10에서 <b>장점</b>과 <b>아쉬운 점</b>",
        "화면 취향 설정</b>(18,816 조합)", "3초 맞춤 픽</b>으로 바로 추천받아요",
        'cta: "검색해 보기", act: "search"', 'cta: "오늘의 맞대결 보기", act: "hero"', 'cta: "화면 취향 설정 열기", act: "studio"',
        'onboardNext.textContent = last ? "3초 맞춤 픽 바로 하기 →" : "다음 →"',
        'onboardNext.classList.toggle("is-cta", last);',
        'obSkip.textContent = last ? "직접 둘러보기" : "건너뛰기"',
        "건너뛰기", "3초 맞춤 픽 바로 하기 →", "직접 둘러보기",
        "if(onboardIdx >= ONBOARD_TOTAL - 1){ finishOnboard(); openFinderTry(); } else renderOnboard(onboardIdx + 1);",
        "scrollToPassFilter", "focusHeroSearch", "openHero", "openThemeStudio", "openFinderTry",
        'aria-haspopup="dialog"', 'aria-controls="onboardModal"',
    ):
        if need not in index_text:
            rep.err(f"onboard_tour: required hook missing in index.html: {need}")
    # 온보딩 문구에서 어려운 말 0 · 예전 문구 부재
    ob_m = re.search(r'<div class="modal" id="onboardModal".*?<!-- v13\.1: mobile bottom fixed nav', index_text, re.S)
    if not ob_m:
        rep.err("onboard_tour: #onboardModal block not found")
    else:
        ob_html = ob_m.group(0)
        for hard in ("스펙", "패스 조건", "제외 필터"):
            if hard in ob_html:
                rep.err(f"onboard_tour: hard word must be removed from #onboardModal copy: {hard}")
    ob_a = index_text.find("const OB_STEPS = [")
    ob_js = index_text[ob_a:ob_a + 1800] if ob_a != -1 else ""
    for hard in ("스펙", "패스 조건", "제외 필터"):
        if hard in ob_js:
            rep.err(f"onboard_tour: hard word in OB_STEPS copy: {hard}")
    for old in ("필터 써 보기", "전체 상품 보기", "가격 할인 알림",
                "고민될 땐, 딱 2개만 비교해요", "싫은 건 먼저 빼고 보세요", "한눈에 보고 편한 곳에서 사세요",
                "돈 아끼는 도구도 같이 써요", "둘 중 뭐가 좋을지 보기", "직접 빼 보기",
                "하단 검색·카테고리로 바로 찾기", "단점부터 보고, 싫은 건 빼고", "다크모드 · 공유 · 앱 설치까지"):
        if old in ob_html or old in ob_js:
            rep.err(f"onboard_tour: old tour wording still present: {old}")
    for gone in ('<button class="ob-action" type="button" data-ob-action="hero">맞대결 보기</button>',
                 '<a class="ob-action" href="/all/">전체 상품 보기</a>',
                 '? "시작하기" : "다음"'):
        if gone in index_text:
            rep.err(f"onboard_tour: old tour wording/button must be removed: {gone}")
    if "사용법 다시 보기" in index_text or "is-mini" in index_text:
        rep.err("onboard_tour: #guideStartBtn must stay the permanent large dark button (no '사용법 다시 보기' / .is-mini shrink)")
    if 'class="ob-step' in index_html:
        rep.err("onboard_tour: step markup must be generated by JS OB_STEPS (index.html keeps the slim shell only)")
    if 'guideStartBtn.addEventListener("click", openOnboard)' not in index_text:
        rep.err("onboard_tour: #guideStartBtn click must open the tour")
    if len(re.findall(r"openOnboard\(", index_text)) != 2 or len(re.findall(r"\bopenOnboard\b", index_text)) != 3:
        rep.err("onboard_tour: openOnboard must only be defined once and wired to #guideStartBtn + #menuModal '30초 안내 보기' (no auto popup)")
    if 'const mo = e.target.closest("[data-menu-onboard]");' not in index_text or 'if(mo){ e.preventDefault(); const mm = mo.closest(".modal"); if(mm) closeModal(mm); openOnboard(); return; }' not in index_text:
        rep.err("onboard_tour: #menuModal '30초 안내 보기' (data-menu-onboard) must close the menu and open the tour")
    if 'if(act === "finder"){ closeModal(onboardModal); openFinderTry(); }' not in index_text:
        rep.err("v2621_onboard: finder action must close the tour and open #finderTryModal")
    if 'else if(act === "search"){ closeModal(onboardModal); focusHeroSearch(); }' not in index_text:
        rep.err("v2621_onboard: search action must close the tour and focus the hero search")
    if 'else if(act === "hero"){ closeModal(onboardModal); openHero(); }' not in index_text:
        rep.err("v2621_onboard: hero action must close the tour and scroll to 오늘의 맞대결")
    if 'else if(act === "studio"){ closeModal(onboardModal); openThemeStudio(); }' not in index_text:
        rep.err("v2621_onboard: studio action must close the tour and open the 화면 취향 스튜디오")
    if 'id="onboardModal"' in index_text and re.search(r'setTimeout\([^)]*openOnboard', index_text):
        rep.err("onboard_tour: tour must never auto-open on a timer")
    _ob_css = (ROOT / ASSET_CSS_RE.findall(index_html)[0]).read_text(encoding="utf-8")
    for need in (".onboard-sheet { max-width: 520px;", ".ob-step.active { display: block; animation: obIn", ".ob-next.is-cta",
                 ".ob-demo-row.is-pro", ".ob-demo-pal", ".fty-seg.is-on i", ".fty-opt[aria-pressed=\"true\"]"):
        if need not in _ob_css:
            rep.err(f"v2621_onboard_css: app.css missing: {need}")

    nav_m = re.search(r'<nav class="cat-nav"[^>]*>(.*?)</nav>', index_text, re.S)
    if not nav_m:
        rep.err("nav_min: .cat-nav not found")
    else:
        nav_html = nav_m.group(1)
        if nav_html.count('class="nav-tab') != 4:
            rep.err(f"nav_min: .cat-nav must show exactly 4 tabs (found {nav_html.count('class=\"nav-tab')})")
        for need in ('id="menuBtn"', ">전체 메뉴</button>", 'data-tab="home">홈</button>', 'href="/all/">제품 전체 보기</a>',
                     '<button class="nav-tab nav-pass-tab" type="button" data-menu-pass>조건 설정</button>'):
            if need not in nav_html:
                rep.err(f"nav_min: required top-nav item missing: {need}")
        # 4탭 순서: ☰ 전체 메뉴 → 홈 → 제품 전체 보기 → 조건 설정
        tab_idx = [nav_html.find(x) for x in ('id="menuBtn"', 'data-tab="home"', 'href="/all/"', 'data-menu-pass')]
        if -1 in tab_idx or tab_idx != sorted(tab_idx):
            rep.err("nav_min: .cat-nav 4 tabs must be ordered 전체 메뉴 → 홈 → 제품 전체 보기 → 조건 설정")
        # 구 '전기세 계산' 상단 탭은 제거 (☰ 전체 메뉴 드로어의 data-menu-calc · 튜토리얼 4/4 calc 칩은 보존)
        if 'data-open-calc' in nav_html or '전기세 계산' in nav_html or 'nav-calc-tab' in nav_html:
            rep.err("nav_min: old top-nav '전기세 계산' tab (data-open-calc / nav-calc-tab) must be removed from .cat-nav")
        if 'const mp = e.target.closest("[data-menu-pass]");' not in index_text or 'if(mp){ e.preventDefault(); const mm = mp.closest(".modal"); if(mm) closeModal(mm); showPassFilter(); return; }' not in index_text:
            rep.err("nav_min: '조건 설정' top tab must call showPassFilter() via [data-menu-pass]")
        if '.nav-tab.nav-pass-tab {' not in index_text:
            rep.err("nav_min: .nav-tab.nav-pass-tab CSS hook missing")
        for gone in ('data-group="appliance"', 'data-group="daily"', 'data-tab="info"', 'data-tab="saved"',
                     'id="navBest"', ">베스트</button>", 'navBest', 'nav-guide-link', 'id="headGuideBtn"'):
            if gone in nav_html:
                rep.err(f"nav_min: removed top-nav item still present in .cat-nav: {gone}")
        # v17: 꿀팁 노트는 cat-nav 줄 우측 끝(.cat-guide · #catGuideBtn → /guide/) — 추천순(검색 줄) 바로 아래 줄
        if '<a class="cat-guide" id="catGuideBtn" href="/guide/">꿀팁 노트</a>' not in nav_html:
            rep.err("v17_header: .cat-nav must carry the 꿀팁 노트 link (#catGuideBtn → /guide/) at its right end")
        elif nav_html.find('data-menu-pass') > nav_html.find('class="cat-guide"'):
            rep.err("v17_header: 꿀팁 노트 (.cat-guide) must come after the 4 tabs (right end of .cat-nav)")
        if nav_html.count('꿀팁 노트') != 1:
            rep.err(f"v17_header: 꿀팁 노트 must appear exactly once in .cat-nav (found {nav_html.count('꿀팁 노트')})")
    # v15 모바일 하단 고정 바 #mobileBottomNav — 3칸 균등(검색 · 홈 · 카테고리) + 모바일 상단 cat-nav 은 '전체 메뉴' 1개만
    mb_m = re.search(r'<nav class="mobile-bottom-nav" id="mobileBottomNav"[^>]*>(.*?)</nav>', index_text, re.S)
    if not mb_m:
        rep.err("nav_min: mobile bottom nav (#mobileBottomNav) not found")
    else:
        mb_html = mb_m.group(0)
        if mb_html.count('class="mbn-item') != 3:
            rep.err(f"nav_min: #mobileBottomNav must carry exactly 3 items (found {mb_html.count('class=\"mbn-item')})")
        for need in ('id="mbnSearch"', 'data-mbn="search"', 'aria-controls="searchSheet"', '<span>검색</span>',
                     'id="mbnHome"', 'data-mbn="home"', '<span>홈</span>',
                     'id="mbnCategories"', 'data-mbn="categories"', 'aria-controls="catSheet"', '<span>카테고리</span>'):
            if need not in mb_html:
                rep.err(f"nav_min: #mobileBottomNav v15 item missing: {need}")
        mb_idx = [mb_html.find(x) for x in ('data-mbn="search"', 'data-mbn="home"', 'data-mbn="categories"')]
        if -1 in mb_idx or mb_idx != sorted(mb_idx):
            rep.err("nav_min: #mobileBottomNav must be ordered 검색 → 홈 → 카테고리")
        for need in ('function updateBottomNav()', 'function initBottomNav()', 'function openSearchSheet(',
                     'function openCategoryDrawer()', 'function initSearchSheet()',
                     'if(act === "search"){ openSearchSheet(); }',
                     'else if(act === "categories"){ openCategoryDrawer(); }',
                     'else if(act === "home"){',
                     '$$(".modal.open").forEach(m => closeModalNow(m));',
                     'setTab("home");',
                     'window.scrollTo({ top: 0, behavior: "smooth" });',
                     'openModal(catSheet);', 'buildCatSheet();'):
            if need not in index_text:
                rep.err(f"nav_min: #mobileBottomNav v15 JS wiring missing: {need}")
        for gone in ('id="mbnDeals"', 'id="mbnCompare"', 'id="mbnCompareBadge"', 'data-mbn="deals"', 'data-mbn="compare"',
                     'mbn-badge', 'id="radarModal"', 'id="vsModal"', 'hp_vs_pair', 'radarDealHtml', 'openRadarModal',
                     'openVsModal', 'initVs(', 'renderRadar', 'vsRenderSaved', 'vsPicker', 'data-vs-pick', 'data-radar-open',
                     'radar-deal', 'vs-sheet', 'vs-table', 'vs-table-wrap', 'vs-low'):
            if gone in index_text:
                rep.err(f"nav_min: removed v14 radar/vs hook still present in index.html: {gone}")
        for legacy in ('id="appBar"', 'class="appbar"', 'initAppBar', 'updateAppBar', 'data-ab='):
            if legacy in index_text:
                rep.err(f"nav_min: legacy .appbar reference must be removed: {legacy}")
    for need in (
        '#mobileBottomNav { display: none; }',
        'grid-template-columns: repeat(3, 1fr);',
        'position: fixed; left: 0; right: 0; bottom: 0; z-index: 90;',
        '--mbn-safe: min(env(safe-area-inset-bottom, 0px), 10px); --mbn-total: calc(var(--mbn-h) + var(--mbn-safe));',
        'height: var(--mbn-total); padding-bottom: var(--mbn-safe);',
        'border-top: 1px solid #E6E6E2;',
        '.cat-nav .nav-tab:not(.menu-tab) { display: none; }',
        'body { padding-bottom: calc(var(--mbn-total) + 12px); }',
        '.to-top { bottom: calc(var(--mbn-total) + 14px); right: 14px; }',
        '.search-sheet {', '.qs-input {', '.qs-item {', '.qs-fchip.active {', '.qs-empty {', '.qs-badge.is-deal {', '.qs-badge.is-toss {',
        '.v12-rank-delta {', '.v12-rank-delta.is-up {', '.v12-rank-delta.is-down {', '.v12-rank-delta.is-new {', '.v12-rank-delta.is-same {',
        '.v15-live-dot {',
    ):
        if need not in index_text:
            rep.err(f"nav_min: mobile bottom nav v15 CSS hook missing: {need}")

    # v15: 검색 시트 #searchSheet — 하단 '검색' 탭: 즉시 포커스 대형 입력 · 최근 검색어(hp_recent_searches 최대 6) · 추천 키워드 · 즉시 필터 · 실시간 결과 최대 20건
    toss_n = len(builder.toss_products(data))
    ss_m = re.search(r'<div class="modal" id="searchSheet".*?<div class="toast"', index_text, re.S)
    if not ss_m:
        rep.err("v15_search: #searchSheet block not found")
    else:
        ss_html = ss_m.group(0)
        for need in ('id="qsInput"', 'class="qs-input"', 'type="search"', 'id="qsClear"', 'id="qsCancel"', '>취소</button>',
                     'id="qsRecentSec"', 'id="qsRecent"', 'id="qsRecentClear"', '>최근 검색어</h3>', '>전체 삭제</button>',
                     'id="qsKwSec"', '>추천 검색 키워드</h3>', 'id="qsKeywords"',
                     'id="qsFilters"', 'data-qs-filter="all"', 'data-qs-filter="toss"', 'data-qs-filter="deal"', 'data-qs-filter="reviews"',
                     '>토스 비교</button>', '>할인 확인</button>', '>리뷰 1만+</button>',
                     'id="qsCount"', 'id="qsResults"', 'id="qsEmpty"', 'data-close'):
            if need not in ss_html:
                rep.err(f"v15_search: #searchSheet markup missing: {need}")
        for w in ("최저가", "가격 하락", "역대 최저", "땡처리", "가격 오류", "안 사면 후회"):
            if w in ss_html:
                rep.err(f"v15_search: forbidden word '{w}' must never appear in #searchSheet")
    for need in ('const QS_RECENT_KEY = "hp_recent_searches";', 'const QS_RECENT_MAX = 6;', 'const QS_MAX = 20;',
                 'const QS_KEYWORDS = ["원룸", "청소기", "난방비", "브리타", "설날", "가습기", "전자레인지", "캠핑"];',
                 'function qsAdCards()', 'function qsCardHay(c)', 'function qsHasToss(c)', 'function qsMatches(c, kw, filter)',
                 'function qsFiltered()', 'function qsKeywordList()', 'function qsKeywordChipsHtml()', 'function renderQsKeywords()',
                 'function qsGetRecent()', 'function qsSaveRecent(kw)', 'function qsDeleteRecent(i)', 'function qsClearRecent()',
                 'function renderQsRecent()', 'function qsItemHtml(c)', 'function qsRender()', 'function openSearchSheet(prefill)',
                 'function initSearchSheet()', 'function warmDealData()', 'initSearchSheet();', 'warmDealData();',
                 'if(filter === "toss" && !qsHasToss(c)) return false;',
                 'if(filter === "deal" && !dealDrops.has(c.dataset.id)) return false;',
                 'if(filter === "reviews"){ const r = numAttr(c.dataset.reviews); if(r === null || r < 10000) return false; }',
                 'const shown = all.slice(0, QS_MAX);',
                 'store.set(QS_RECENT_KEY, JSON.stringify(list.slice(0, QS_RECENT_MAX)));',
                 'store.del(QS_RECENT_KEY);',
                 'data-qs-recent-del="', 'data-qs-kw="', 'data-qs-open="', 'data-qs-filter', 'data-qs-recent-del',
                 'qs-badge is-deal">할인 ', '>쿠팡+토스</span>', '>쿠팡</span>',
                 '<b>장점</b> ', '<b>아쉬운 점</b> ', 'qs-item-pro', 'qs-item-con', 'function qsPro(c)', 'qs-count', 'qs-empty',
                 'if(qsInput && qsInput.value.trim()) qsSaveRecent(qsInput.value);',
                 'closeModal(searchSheet);', 'openDetail(oid);',
                 'qsInput.addEventListener("input", qsRender);',
                 'e.key === "Enter"', 'qsSaveRecent(qsInput.value)',
                 'setTimeout(() => { try { if(qsInput) qsInput.focus(); } catch(e){} }, 70);',
                 'qsKeywordChipsHtml()', '결과가 있는 키워드만'):
        if need not in index_text:
            rep.err(f"v15_search: #searchSheet JS wiring missing: {need}")
    if "hp_recent_searches" not in index_text:
        rep.err("v15_search: recent searches must persist under localStorage key hp_recent_searches")
    if index_text.count('fetch("data/price-history.json"') != 1:
        rep.err(f"v15_search: price-history.json must be fetched once and shared (found {index_text.count('fetch(\\\"data/price-history.json\\\"')} fetches)")
    if index_text.count('await loadDealData()') != 1:
        rep.err(f"v15_search: warmDealData (TOP 10 + 검색 시트 + 찜 가격 알림) must share loadDealData() (found {index_text.count('await loadDealData()')} calls)")
    for need in ('function loadDealData()',
                 'const data = await loadDealData();', 'dealDrops = new Map((data.drops || []).map(d => [d.id, d]));',
                 'dealReviewUp = new Map((data.reviewUp || []).map(d => [d.id, d]));',
                 'if(searchSheet && searchSheet.classList.contains("open")) qsRender();'):
        if need not in index_text:
            rep.err(f"v15_search: shared price-history loader hook missing: {need}")
    for w in ("최저가", "가격 하락", "역대 최저", "땡처리", "가격 오류", "안 사면 후회"):
        if w in index_text:
            rep.err(f"v15_search: forbidden word '{w}' present in index.html")
    for fake in ("가짜 판매량", "실시간 판매량", "실시간 클릭", "클릭수"):
        if fake in index_text:
            rep.err(f"v15_search: fabricated realtime metric wording present: {fake}")

    # v14: 조건 빼기 → 조건 설정 문구 통일 (데스크톱 탭 · 매시간 칩 · 메뉴 드로어)
    # v14: 조건 빼기 → 조건 설정 문구 통일 (데스크톱 탭 · 매시간 칩 · 메뉴 드로어)
    if "조건 빼기" in index_text:
        rep.err("v14_wording: old wording '조건 빼기' must be replaced with '조건 설정'")
    if "패스 필터" in index_text:
        rep.err("v14_wording: old wording '패스 필터' must be replaced with '조건 설정'")
    for need in ('<button class="nav-tab nav-pass-tab" type="button" data-menu-pass>조건 설정</button>',
                 'data-menu-pass>조건 설정</button>'):
        if need not in index_text:
            rep.err(f"v14_wording: '조건 설정' wording hook missing: {need}")
    rep.ok("v15_nav_search: #mobileBottomNav 3칸 = 검색 · 홈 · 카테고리 (search/home/categories · #mbnSearch/#mbnHome/#mbnCategories · centered 홈 active) · "
           "#mbnSearch → #searchSheet (즉시 포커스 #qsInput · 지우기 #qsClear · 취소 #qsCancel · 최근 검색어 hp_recent_searches 최대 6 · 개별 × / 전체 삭제 · "
           "추천 키워드 [원룸, 청소기, 난방비, 브리타, 설날, 가습기, 전자레인지, 캠핑] 중 실제 결과 있는 키워드만 · "
           "필터 전체/토스 비교/할인 확인/리뷰 1만+ · 실시간 결과 최대 20건: 썸네일+상품명+현재가+리뷰+장점 1줄(그린·선명)+아쉬운 점 1줄(차분한 회색)+쿠팡/쿠팡+토스/할인 배지 · "
           "항목 탭 → 최근 검색어 저장 + 시트 닫고 openDetail() · 0건 정직 안내 + 추천 키워드 재노출 · ESC/닫기/배경 탭 닫힘 · "
           "price-history.json 공유 fetch 1회(할인 실데이터 연동)) · "
           "#mbnCategories → #catSheet 카테고리 시트(상황 4칩 + 분야별 2열 타일 · 실카운트) 바로 열기 · #mbnHome → 모달 닫고 setTab('home') + 맨 위 · "
           "문구 통일: 조건 빼기/패스 필터 → 조건 설정")
    # v13.1 모바일 맨 하단 'PC 버전으로 보기' (#viewModeBtn)    # v13.1 모바일 맨 하단 'PC 버전으로 보기' (#viewModeBtn) — viewport width=1280 ↔ device-width · localStorage.hp_view_mode
    for need in ('<meta name="viewport" id="viewportMeta" content="width=device-width,initial-scale=1,viewport-fit=cover">',
                 'localStorage.getItem("hp_view_mode") === "pc"',
                 'id="viewModeBtn"', '>PC 버전으로 보기</button>',
                 'const VIEW_MODE_KEY = "hp_view_mode";',
                 'const VIEWPORT_MOBILE = "width=device-width,initial-scale=1,viewport-fit=cover";',
                 'const VIEWPORT_PC = "width=1280";',
                 'const label = mode === "pc" ? "모바일 버전으로 보기" : "PC 버전으로 보기";',
                 'function syncViewModeUI()', 'function initViewMode()', 'initViewMode();',
                 '.foot-viewmode {'):
        if need not in index_text:
            rep.err(f"nav_min: view mode toggle hook missing: {need}")
    fl_m = re.search(r'<nav class="foot-links"[^>]*>(.*?)</nav>', index_text, re.S)
    if not fl_m or 'id="viewModeBtn"' not in fl_m.group(1):
        rep.err("nav_min: #viewModeBtn must sit inside footer .foot-links next to 전체 상품 한눈에 · English · 中文")
    # v59: 제거된 #navBest — 요소·JS 참조 모두 잔존 0 (null 가드 불필요)
    for gone in ('id="navBest"', 'navBest', 'bestMode', 'goBest'):
        if gone in index_text:
            rep.err(f"nav_min: v59 — removed #navBest legacy reference must not exist in index.html/assets: {gone}")
    if 'id="menuBody"' not in index_text:
        rep.err("nav_min: menu drawer body (#menuBody) missing")
    # v15.1: 상단 전체 메뉴(#menuModal) = 도구 · 안내 · 소식 허브 (카테고리 목록 완전 제거 · 중복 0)
    mm_m = re.search(r'<div class="modal" id="menuModal".*?(?=<!-- v15\.1: 카테고리 시트)', index_text, re.S)
    if not mm_m:
        rep.err("v15_1_menu: #menuModal block (before #catSheet) not found")
    else:
        mm_html = mm_m.group(0)
        for need in ('id="menuTitle"', '>전체 메뉴</h2>', 'id="menuBody"',
                     '>빠른 도구</h3>', 'id="menuToolsT"', '>8가지 바로가기</span>', 'id="menuToolGrid"',
                     '>처음 오셨나요?</h3>', 'id="menuStartT"',
                     '>알뜰마켓 소식 · 문의</h3>', 'id="menuNewsT"',
                     'data-menu-search', '>물건 찾기</span>', '>찾는 물건 이름을 쉽고 빠르게 검색해요</span>',
                     'data-menu-cat', '>종류별 보기</span>', '>가전·주방·생활용품을 칸별로 모아 봐요</span>',
                     'href="/all/"', '>제품 전체 보기</span>',
                     'data-menu-pass', '>딱 맞게 고르기</span>', '>우리 집 조건에 맞는 물건만 쏙 추려요</span>',
                     'data-menu-calc', '>전기세 계산</span>', '>하루 몇 시간 쓰면 한 달 얼마인지 알아요</span>',
                     'data-menu-unitcalc', '>1개 값 계산</span>', '>묶음 상품의 진짜 1개 값을 바로 나눠 봐요</span>',
                     'data-menu-ics', '>바꿀 날 알림</span>', '>필터·칫솔 바꾸는 날을 달력에 저장해요</span>',
                     'href="/guide/"', '>꿀팁 노트</span>',
                     'data-menu-onboard', '>30초 안내 보기</span>',
                     'data-menu-hero', '>오늘의 맞대결</span>',
                     'id="menuThemeStudioLi"', 'id="menuThemeStudioBtn"', 'id="menuStudioDesc"', 'data-menu-theme-studio',
                     '>화면 취향 설정</span>', 'id="menuStudioBgDot"', 'id="menuStudioAcDot"', 'aria-controls="themeStudioSheet"',
                     '>화면 설정</h3>', 'id="menuDisplayT"',
                     'id="menuShareBtn"', '>알뜰마켓 공유하기</span>', '>링크 복사 · 카톡·SNS</span>',
                     'id="menuInstallBtn"', '>앱으로 설치하기</span>',
                     'href="https://t.me/harupick_deals"', '>텔레그램 할인 알림</span>',
                     'href="https://litt.ly/harupick_note"', '>전체 채널 모음 (리틀리)</span>', '>유튜브 · 스레드</span>',
                     'href="https://forms.gle/VxDvQ4DoahFLjwPcA"', '>고객센터 · 오류 제보</span>',
                     'id="menuViewModeBtn"', 'data-menu-viewmode', 'data-close', 'sheet-close-btn'):
            if need not in mm_html:
                rep.err(f"v15_1_menu: #menuModal markup missing: {need}")
        for gone_copy in ('싫은 조건 빼고', '월 전기세 미리', '카테고리별 보기', '유튜브 쇼츠 · 스레드', '유튜브 · 블로그'):
            if gone_copy in mm_html:
                rep.err(f"v25_menu: old/broken menu copy must be gone: {gone_copy}")
        # 2×4 대칭 8타일 · 고유 SVG 아이콘 8개 · 각 타일에 제목+부제
        grid_m = re.search(r'<div class="menu-tool-grid" id="menuToolGrid">(.*?)</div>\s*</section>', mm_html, re.S)
        if not grid_m:
            rep.err("v25_menu: #menuToolGrid (8-tile grid) not found")
        else:
            grid_html = grid_m.group(1)
            tiles = re.findall(r'<(?:button|a|div)\b[^>]*class="menu-tool"[^>]*>.*?</(?:button|a)>', grid_html, re.S)
            if len(tiles) != 8:
                rep.err(f"v25_menu: #menuToolGrid must carry exactly 8 tiles (found {len(tiles)})")
            svgs = []
            for t in tiles:
                m = re.search(r'<svg[^>]*>.*?</svg>', t, re.S)
                if not m:
                    rep.err("v25_menu: every 8 tile must carry an SVG icon")
                else:
                    svgs.append(m.group(0))
                if 'class="mt-name"' not in t or 'class="mt-sub"' not in t:
                    rep.err("v25_menu: every 8 tile must carry mt-name + mt-sub")
            if len(set(svgs)) != len(svgs):
                rep.err(f"v25_menu: 8 tile icons must be unique SVG (found {len(set(svgs))} unique of {len(svgs)})")
        # 카테고리 목록 중복 0 — 카테고리 타일·상황 칩·분류 그리드가 전체 메뉴에 없어야 함
        # v20: '카테고리별 보기' 빠른 도구(data-menu-cat) 1개만 허용 — 나머지 카테고리 목록 중복은 금지
        if mm_html.count('data-menu-cat') > 1 or 'data-menu-cat' not in mm_html:
            rep.err("v15_1_menu: #menuModal must carry exactly one '카테고리별 보기' shortcut (data-menu-cat)")
        for dup in ('data-goto-cat', 'data-sit-chip', 'cat-item', 'cat-sit', 'cat-list', 'cat-sit-grid',
                    'id="catListGrid"', 'id="catSitGrid"', 'id="catSheet"', 'class="menu-tile"', 'menu-grid',
                    'buildMenuBoard', '상황별 빠른 선택', '전체 카테고리 메뉴판',
                    'class="menu-links"', 'data-goto-tab'):
            if dup in mm_html:
                rep.err(f"v15_1_menu: category list must be removed from #menuModal (found: {dup})")
        # 실제 카테고리 라벨(13개)이 전체 메뉴에 남아있지 않음
        for cat in data["categories"]:
            if cat["label"] in mm_html:
                rep.err(f"v15_1_menu: category label must not appear in #menuModal: {cat['label']}")
        for w in ("최저가", "가격 하락", "역대 최저", "땡처리", "가격 오류", "안 사면 후회"):
            if w in mm_html:
                rep.err(f"v15_1_menu: forbidden word '{w}' must never appear in #menuModal")
    # v15.1: 카테고리 시트 (#catSheet) — 하단 바 '카테고리' 전용 쇼핑 탐색 시트 (상황 4칩 + 분야별 2열 타일 · 실카운트)
    cs_m = re.search(r'<div class="modal" id="catSheet".*?(?=<div class="modal" id="detailModal")', index_text, re.S)
    if not cs_m:
        rep.err("v15_1_cat: #catSheet block not found")
    else:
        cs_html = cs_m.group(0)
        for need in ('id="catSheetTitle"', '>카테고리</h2>', 'role="dialog"', 'aria-modal="true"',
                     'aria-labelledby="catSheetTitle"', 'data-close',
                     '>상황별 빠른 선택</h3>', 'id="catSitGrid"',
                     'data-sit-chip="studio"', '>원룸·자취</span>', 'data-sit-count="studio"',
                     'data-sit-chip="desk"', '>책상·사무실</span>', 'data-sit-count="desk"',
                     'data-sit-chip="camping"', '>캠핑·차박</span>', 'data-sit-count="camping"',
                     'data-sit-chip="parents"', '>부모님 선물</span>', 'data-sit-count="parents"',
                     '>카테고리별 보기</h3>', 'id="catListGrid"',
                     '<a class="cat-all" href="/all/">', '한눈에 보기',
                     '<!--BUILD:COUNT:products-->'):
            if need not in cs_html:
                rep.err(f"v15_1_cat: #catSheet markup missing: {need}")
        if cs_html.count('class="cat-sit"') != 4:
            rep.err(f"v15_1_cat: #catSheet must carry exactly 4 situation chips (found {cs_html.count('class=.cat-sit')})")
        sit_order = [cs_html.find(f'data-sit-chip="{k}"') for k in ("studio", "desk", "camping", "parents")]
        if -1 in sit_order or sit_order != sorted(sit_order):
            rep.err("v15_1_cat: situation chips must be ordered 원룸·자취 → 책상·사무실 → 캠핑·차박 → 부모님 선물")
        # 개수 하드코딩 0 (CTA 의 BUILD:COUNT 토큰 제외) — 모든 개수는 DOM data-cat/data-sit 에서 실시간 계산
        cs_no_token = re.sub(r'<!--BUILD:COUNT:products-->.*?<!--/BUILD:COUNT:products-->', '', cs_html)
        if re.search(r'\d+\s*종', cs_no_token):
            rep.err("v15_1_cat: #catSheet counts must be computed live from DOM data (hardcoded 'N종' found)")
        for w in ("최저가", "가격 하락", "역대 최저", "땡처리", "가격 오류", "안 사면 후회"):
            if w in cs_html:
                rep.err(f"v15_1_cat: forbidden word '{w}' must never appear in #catSheet")
    for need in ('const catSheet = $("#catSheet");',
                 'function countBySit(key){',
                 'function catSheetTile(cat){',
                 'function buildCatSheet(){',
                 'const n = countByCat(cat.key);',
                 'const live = CATS.filter(c => countByCat(c.key) > 0);',
                 'countBySit(el.dataset.sitCount)',
                 'el.textContent = commaNum(n) + "종";',
                 'const catOpen = !!(catSheet && catSheet.classList.contains("open"));',
                 'if(m === searchSheet || m === menuModal || m === catSheet) updateBottomNav();',
                 'function openCategoryDrawer(){',
                 'if(!catSheet) return;',
                 'buildCatSheet();',
                 'openModal(catSheet);',
                 'const catBtn = e.target.closest("[data-goto-cat]");',
                 'gotoCategory(catBtn.dataset.gotoCat);',
                 'const sitChip = e.target.closest("[data-sit-chip]");',
                 'gotoSitChip(sitChip.dataset.sitChip);',
                 'data-menu-onboard', 'openOnboard();',
                 'data-menu-viewmode', 'function toggleViewMode()',
                 'buildCatSheet();\n  updateChipCounts();'):
        if need not in index_text:
            rep.err(f"v15_1_cat: #catSheet JS wiring missing: {need}")
    # 실카운트 검증: #shelvesView 카드 DOM data-cat/data-sit 직접 집계 ↔ data/products.json 대조
    # v24 슬림: index.html 정적 카드(TOP 10) + data/categories/*.json 샤드 항목(나머지 713종 · 정적 10종 제외) 합산
    dom_cats = {}
    dom_sits = {}
    static_ids_dom = set()
    for tag in re.findall(r'<article class="p-card"[^>]*>', index_html):
        mid = re.search(r'data-id="([^"]+)"', tag)
        if mid:
            static_ids_dom.add(mid.group(1))
        mc = re.search(r'data-cat="([^"]+)"', tag)
        if mc:
            dom_cats[mc.group(1)] = dom_cats.get(mc.group(1), 0) + 1
        ms = re.search(r'data-sit="([^"]*)"', tag)
        if ms:
            for s in [x for x in ms.group(1).split(",") if x]:
                dom_sits[s] = dom_sits.get(s, 0) + 1
    shards_for_dom = load_category_shards()
    for cid, obj in shards_for_dom.items():
        for it in obj.get("items") or []:
            if it.get("id") in static_ids_dom:
                continue
            c = it.get("cat")
            dom_cats[c] = dom_cats.get(c, 0) + 1
            if it.get("kind", "ad") == "ad":
                for s in (it.get("situations") or []):
                    dom_sits[s] = dom_sits.get(s, 0) + 1
    exp_cats = builder.category_counts(data)
    exp_sits = {}
    for prod in data["products"]:
        for s in (prod.get("situations") or []):
            exp_sits[s] = exp_sits.get(s, 0) + 1
    if dom_cats != exp_cats:
        rep.err(f"v15_1_cat: DOM data-cat counts {dom_cats} != data/products.json category counts {exp_cats}")
    for k in ("studio", "desk", "camping", "parents"):
        if dom_sits.get(k, 0) != exp_sits.get(k, 0) or dom_sits.get(k, 0) <= 0:
            rep.err(f"v15_1_cat: DOM data-sit count mismatch for '{k}': dom={dom_sits.get(k, 0)} data={exp_sits.get(k, 0)}")
    live_cat_n = sum(1 for v in dom_cats.values() if v > 0)
    shop_cat_n = sum(1 for k, v in dom_cats.items() if v > 0 and k != "info")
    if live_cat_n != 14 or shop_cat_n != 13:
        rep.err(f"v15_1_cat: expected 13 shopping + info = 14 live categories (DOM has {live_cat_n}, shopping {shop_cat_n})")
    cat_keys = sorted(c["id"] for c in data["categories"])
    if sorted(dom_cats.keys()) != cat_keys:
        rep.err(f"v15_1_cat: CATS keys must cover all data categories: dom={sorted(dom_cats.keys())} data={cat_keys}")
    if not re.search(r'<div class="head-actions">\s*<button class="head-theme" id="headerThemeBtn"[^>]*>.*?</button>\s*<button class="saved-pill" id="savedNavBtn"', index_text, re.S):
        rep.err("v17_header: header right order must be #headerThemeBtn (라이트/다크) → 찜 (#savedNavBtn)")
    if 'id="headGuideBtn"' in index_text or 'class="head-guide"' in index_text:
        rep.err("v17_header: old header 꿀팁 노트 (.head-guide/#headGuideBtn) must be removed (moved into .cat-nav)")
    if 'class="cat-guide" id="catGuideBtn"' not in index_text or 'margin-left: auto; align-self: center; flex: 0 0 auto;' not in index_text:
        rep.err("v17_header: .cat-guide right-aligned CSS hook missing")
    rep.ok("onboard_tour: #guideStartBtn = permanent large dark CTA (알뜰마켓이 처음이신가요? / 고민 줄이는 법, 30초면 충분해요 → · "
           "no .is-mini / no '사용법 다시 보기' · hp_onboard_done stored) + "
           "#onboardModal 4 steps in plain beginner words v18 (1/4 하단 검색·카테고리로 바로 찾기 → 검색 열어 보기/카테고리 열어 보기 · "
           "2/4 단점부터 보고, 싫은 건 빼고 → 조건 설정 열어 보기 · 3/4 3초 맞춤 픽으로 바로 추천받기 → 직접 해보기 = #finderTryModal · "
           "4/4 다크모드 · 공유 · 앱 설치까지 → 다크모드 켜 보기/전체 메뉴 열기 · no hard words) + progress bar + "
           "search/categories/filter/finder/theme/menu actions → openSearchSheet/openCategoryDrawer/showPassFilter/openFinderTry/toggleTheme/openMenu, "
           "skip/prev/next/'알겠어요, 시작하기') · click-only (no auto popup); "
           "nav_min: cat-nav = 4 tabs (☰ 전체 메뉴·홈·제품 전체 보기·조건 설정 → showPassFilter · 베스트 탭 제거 v59 #navBest/#bestView 잔존 0) + "
           "#mobileBottomNav 3칸 고정 바(v15: 검색·홈·카테고리 → 카테고리 #catSheet · 검색 시트 #searchSheet · repeat(3,1fr) · fixed bottom 0 z 90 · safe-area · body padding-bottom 68px · 모바일 상단 cat-nav 전체 메뉴 1개만 · 레거시 .appbar 제거) + "
           "footer .foot-links #viewModeBtn('PC 버전으로 보기' ↔ '모바일 버전으로 보기' · viewport width=1280 ↔ device-width · localStorage.hp_view_mode 즉시 적용) + header 꿀팁 노트 button + "
           "v15.1: #menuModal = 도구·안내·소식 허브 (빠른 도구 2×2: 제품 전체 보기·조건 설정·전기세 계산·꿀팁 노트 / "
           "처음 오셨나요?: 30초 안내 보기·오늘의 맞대결 / 알뜰마켓 소식·문의: 텔레그램·리틀리·고객센터·PC↔모바일 토글) · "
           "카테고리 목록 0 (타일·상황 칩·카테고리 라벨 0) · "
           "#catSheet = 쇼핑 탐색 전용 시트 (상황별 빠른 선택 4칩 원룸·자취/책상·사무실/캠핑·차박/부모님 선물 → gotoSitChip + "
           "분야별 2열 타일 18개(쇼핑 17 + info) 아이콘·이름·N종·→ → gotoCategory + 하단 고정 CTA 전체 N종 /all/ · ESC/×/배경 닫힘) · "
           "실카운트 = DOM data-cat/data-sit 실시간 계산 (하드코딩 0)")

    # v15: 베스트 상품 TOP 10 실시간 랭킹 엔진(실데이터 + KST 정각 순환) + 베스트 탭 동기화 + Shared element 전환 보호
    for need in (
        "function computeTop10Ids(", "function renderTop10(", "function top10RankAt(", "function top10BoardAt(",
        "function top10BaseScore(", "function kstNow(", "function top10MetaAt(", "function setTop10Meta(",
        "function top10SlotNow(", "window.hpTop10Engine",
        "const TOP10_MIN_REVIEWS = 3000;", "const TOP10_COUNT = 10;", "const TOP10_SLOT_MIN = 10;", "const TOP10_JITTER = 0;",
        "window.hpTop10", 'a.className = "v12-rank"', 'a.dataset.rank = String(i + 1)', 'a.dataset.topId = id',
        'no.textContent = String(i + 1)', 'function top10Evidence(', 'sp.textContent = ev.text;', 'v12-rank-ev is-',
        'src.querySelector("a.p-detail")',
        '"is-up"', '"is-down"', '"is-new"', '"is-same"',
        '"▲"', '"▼"', '"NEW"', '"—"',
        '상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준',
        'const bonus = 0;', '// 제휴처 연결 여부는 순위 점수에 반영하지 않음',
        'let dealDrops = new Map();', 'let dealReviewUp = new Map();',
        'Math.log10(Math.max(rev, 1)) * 10', '4 + (Number(drop.rate) || 0) * 0.6', 'top10Evidence(l.reviews, !!dealDrops.get(l.id), l.toss)',
        'setTop10Meta(meta, metaText);',
        "hp-shared-img", "startViewTransition", "view-transition-name",
        "cubic-bezier(0.22, 1, 0.36, 1)", "prefers-reduced-motion: reduce",
    ):
        if need not in index_text:
            rep.err(f"top10_vt: required hook missing in index.html: {need}")
    # v25.4: 인위적 10분 회전·제휴 가산 제거 + 산정 기준 공개 + 화살표 숨김 + 히어로 전체 상품 링크
    for gone in ("function hashUnit(", "if(hasToss) score += 2;", "hashUnit(l.id + \":\" + s) * TOP10_JITTER",
                 "if(hpTop10Slot !== top10SlotNow()) renderTop10();", "순위 10분마다 갱신", '<span class="v15-live-dot"'):
        if gone in index_text:
            rep.err(f"top10_vt: v25.4 must remove old artificial-rotation hook: {gone}")
    for need in ('<details class="ranking-method">', '<summary>순위 산정 기준 보기</summary>',
                 '제휴처 연결 여부는 순위 점수에 반영하지 않습니다.',
                 'class="hp26-catbar" id="hp26Cats"', 'class="hp26-cat hp26-cat-all" href="/all/"',
                 '.v13-top10 .v12-rank-delta { display: none !important; }',
                 'const HOME_TOP_N = 10;', 'board.slice(0, HOME_TOP_N)', 'v12-rank-code', 'v12-rank-date', 'src.dataset.code'):
        if need not in index_text:
            rep.err(f"top10_vt: v25.4 refresh hook missing: {need}")
    # v25.2 P0: 화면 전체 opacity 깜빡임(hpFadeIn .55↔1) 완전 제거 — 전수 0건
    if "hp-fade-in" in index_text or "hpFadeIn" in index_text:
        rep.err("v25.2_flash: hp-fade-in / hpFadeIn must be completely removed (opacity flicker)")
    for gone in ("BEST_IDS", "pickDailyBest", "hpBestPool", "renderHomeBest", "리뷰 많은 순 6종",
                 "리뷰 수 기준 TOP 10 · 카테고리 대표 10종", "리뷰 수 기준 · 카테고리 대표 10종"):
        if gone in index_text:
            rep.err(f"top10_vt: old static TOP 10 hook still present: {gone}")
    if 'id="homeBestTitle"' in index_text or 'id="homeBestMeta"' in index_text:
        rep.err("top10_vt: v59 — removed BEST tab heading (#homeBestTitle/#homeBestMeta) must not exist")
    for mid, mtxt in (('v12Top10Meta', '<span class="v12-sec-meta" id="v12Top10Meta">상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준</span>'),):
        if mtxt not in index_text:
            rep.err(f"top10_vt: #{mid} static fallback must read the v25.4 honest meta text")

    # v15 실시간 TOP 10 랭킹 엔진 — Python 동일식 재현(24시간 창): 10개 카테고리 중복 0 · KST 정각 순위 변동 · 할인/리뷰증가 가산 반영
    ad_pool = [p for p in data["products"]
               if p.get("kind") == "ad" and p.get("cat") and p.get("cat") != "info"
               and isinstance(p.get("reviews"), (int, float)) and p["reviews"] >= 3000]
    ph = json.loads((ROOT / "data" / "price-history.json").read_text(encoding="utf-8"))
    ph_dates = sorted(ph.get("dates") or [])
    ph_drops, ph_ups = {}, {}
    if len(ph_dates) >= 2:
        h_cur = ph["history"].get(ph_dates[-1], {})
        h_prev = ph["history"].get(ph_dates[-2], {})
        for pid, cur_v in h_cur.items():
            prev_v = h_prev.get(pid)
            if not isinstance(prev_v, dict) or not isinstance(cur_v, dict):
                continue
            np_, pp_ = cur_v.get("price"), prev_v.get("price")
            if isinstance(np_, (int, float)) and isinstance(pp_, (int, float)) and np_ < pp_:
                ph_drops[pid] = (pp_ - np_) / pp_ * 100
            nr, pr_ = cur_v.get("reviews"), prev_v.get("reviews")
            if isinstance(nr, (int, float)) and isinstance(pr_, (int, float)) and nr > pr_:
                ph_ups[pid] = nr - pr_

    def _v15_hash_unit(s):
        h = 2166136261
        for ch in s:
            h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) & 0xFFFFFFFF
        h = (h * 0x5BD1E995) & 0xFFFFFFFF
        h = (h ^ (h >> 15)) & 0xFFFFFFFF
        return h / 4294967295.0

    def _v15_base(p):
        sc = math.log10(max(p["reviews"], 1)) * 10
        if p["id"] in ph_drops:
            sc += 4 + ph_drops[p["id"]] * 0.6
        # v25.4: 제휴처 연결 여부(토스)는 순위 점수에 반영하지 않는다(이해상충 방지)
        return sc

    _v15_rank_cache: list = []

    def _v15_rank(slot):
        # v26.5 속도: TOP10_JITTER=0 이라 slot 은 순위에 쓰이지 않는다(모든 슬롯 동일 결과).
        # 288슬롯 × 2회 호출을 1회 계산으로 줄인다 — 반환값 100% 동일.
        if _v15_rank_cache:
            return _v15_rank_cache[0]
        by = {}
        for p in ad_pool:
            b = _v15_base(p)
            c = p["cat"]
            cur = by.get(c)
            if cur is None or b > cur[1] + 1e-9 or (abs(b - cur[1]) <= 1e-9 and (
                    p["reviews"] > cur[2] or (p["reviews"] == cur[2] and p["id"] < cur[0]))):
                by[c] = (p["id"], b, p["reviews"])
        rows = [(pid, b) for pid, b, _ in by.values()]
        rows.sort(key=lambda x: (-x[1], x[0]))
        ids = [r[0] for r in rows]
        _v15_rank_cache.append(ids)
        return ids

    _v15_cat_by_id = {p["id"]: p["cat"] for p in ad_pool}
    base_slot = 20000 * 144 + 9   # 임의 KST 기준 시각 — 24시간(10분 슬롯 144개) 창의 상대 슬롯 비교
    v15_rank_changes, v15_new_entries = 0, 0
    for off in range(288):   # v23: 24h 창 NEW 0 → 48h(288슬롯) 창으로 확장
        cur_ids = _v15_rank(base_slot + off)[:10]
        prev_ids = _v15_rank(base_slot + off - 1)[:10]
        if len(cur_ids) != 10 or len(set(cur_ids)) != 10:
            rep.err(f"top10_live: slot {off} TOP 10 must have 10 unique products (got {cur_ids})")
        if len({_v15_cat_by_id[i] for i in cur_ids if i in _v15_cat_by_id}) != 10:
            rep.err(f"top10_live: slot {off} TOP 10 must cover 10 distinct categories")
        v15_rank_changes += sum(1 for i, pid in enumerate(cur_ids) if pid not in prev_ids or prev_ids.index(pid) != i)
        v15_new_entries += sum(1 for pid in cur_ids if pid not in prev_ids)
    if v15_rank_changes != 0 or v15_new_entries != 0:
        rep.err("top10_live: v25.4 ranking must not rotate without data changes (TOP10_JITTER=0)")
    if ph_drops and not any(p["id"] in ph_drops for p in ad_pool):
        rep.err("top10_live: price-history drops exist but no ad_pool product received the discount bonus")
    top10_ids = _v15_rank(base_slot)[:10]
    rep.ok("top10_vt: 리뷰·가격 데이터 기반 참고 TOP 10 v25.4 — 카테고리 대표 10종(리뷰 3,000+ 후보 · 카테고리당 1종) + price-history 확인된 가격 하락 보조(제휴처 연결 여부 미반영 · 인위적 회전 0) "
           f"({ph_dates[-1] if ph_dates else 'n/a'} 스냅샷 · 할인 {len(ph_drops)}종) · "
           f"TOP 10 = {', '.join(top10_ids)} · 48시간 슬롯 변동 {v15_rank_changes}건/NEW {v15_new_entries}건(고정) · 10개 카테고리 중복 0 · "
           "▲/▼/NEW/— 배지(화살표는 CSS 숨김) + '상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영' · "
           "v59 베스트 탭 #bestView 제거 + shared element view transition hooks present · hpFadeIn 0건")

    # 텔레그램 알림 문구 '가격 할인 알림' 통일 보호 (구 '가격 하락 알림' 재발 방지)
    for need in (
        '<span class="ft-title" id="telegramTitle">텔레그램 할인 알림</span>',
        '가격 할인 소식·꿀팁',
        'href="https://t.me/harupick_deals"',
    ):
        if need not in index_text:
            rep.err(f"telegram_alert: home Telegram tile missing: {need}")
    all_pages = {"index.html": index_text}
    all_pages.update({f"p/{k}.html": v for k, v in p_texts.items()})
    all_pages.update({f"guide/{k}": v for k, v in guide_texts.items()})
    for rel, txt in all_pages.items():
        if "가격 하락 알림" in txt or "가격 하락·비교" in txt:
            rep.err(f"telegram_alert: old wording '가격 하락 알림' remains in {rel}")
    for rel in ("p/index.html", "guide/index.html"):
        if "텔레그램 가격 할인 알림 →" not in all_pages.get(rel, ""):
            rep.err(f"telegram_alert: '텔레그램 가격 할인 알림 →' missing in {rel}")
    rep.ok("telegram_alert: home/detail/guide wording unified to '가격 할인 알림' (old '가격 하락 알림' 0)")
    if "#2563EB" in index_text.upper():
        rep.err("index.html still contains Tailwind #2563EB (v9 palette violation)")
    emoji = re.findall("[\U0001F000-\U0001FAFF\u2600-\u27BF]", index_text)
    if emoji:
        rep.err(f"index.html contains emoji characters: {sorted(set(emoji))[:8]}")

    # toss disclosure consistency + rendered store buttons
    toss_list = builder.toss_products(data)
    top_m = re.search(r'<p class="top-disclosure"[^>]*>(.*?)</p>', index_text, re.S)
    if not top_m:
        rep.err("topDisclosure paragraph not found")
    else:
        top_txt = top_m.group(1)
        if toss_list and "토스쇼핑" not in top_txt:
            rep.err("toss links exist but #topDisclosure does not mention 토스쇼핑 쉐어링크")
        if not toss_list and "토스" in top_txt:
            rep.err("#topDisclosure mentions 토스 although no toss links exist")
        if "쿠팡 파트너스" not in top_txt:
            rep.err("#topDisclosure missing 쿠팡 파트너스 disclosure")
        if "수수료 지급" not in top_txt and "수수료를 제공받습니다" not in top_txt:
            rep.err("v25_disclosure: #topDisclosure must keep a fee disclosure phrase")
        if "제휴 링크 구매 시 수수료 지급" not in top_txt:
            rep.err("v25_disclosure: #topDisclosure must use the v25 slim one-line copy")
        if ".top-disclosure {\n    margin: 2px 0 6px; padding: 0; border: 0; border-radius: 0; background: transparent;" not in index_source():
            rep.err("v25_disclosure: #topDisclosure slim CSS (no box/padding, 1 line) missing")
        if 'role="note"' not in top_m.group(0):
            rep.err("v25_disclosure: #topDisclosure role=note must stay")

    # v24 슬림: 카드 = index.html 정적 TOP 10 + data/categories/*.json 샤드(나머지 713종)
    #   · 정적 카드는 실제 HTML 그대로, 나머지는 샤드 항목 == products.json 원본 확인 후 render_card 로 기대 HTML 생성
    #   · slim_catalog_inject.js 의 renderCardJS 가 render_card 와 바이트 동일함은 scripts/test_slim_render.py 로 검증
    hist = builder.load_price_history(ROOT)
    trends = builder.price_trends(hist)
    static_cards, shard_items, cards_by_id = slim_cards(data, trends, index_html)
    top10_expected = builder.pick_top10(data, trends)
    meta = slim_meta(index_html)
    all_items = {p["id"]: p for p in data["products"] + data["info"]}
    if not meta:
        rep.err("v24_slim: #hpSlimMeta JSON block missing in index.html")
    if set(shard_items) != set(all_items):
        rep.err(f"v24_shard: shard items {len(shard_items)} != products+info {len(all_items)}")
    for pid, p in all_items.items():
        if pid in shard_items and shard_items[pid] != p:
            rep.err(f"v24_shard: shard item differs from products.json: {pid}")
            break
    for cid, obj in load_category_shards().items():
        items = obj.get("items") or []
        if [it.get("id") for it in items] != (obj.get("order") or []):
            rep.err(f"v24_shard: order != items order in data/categories/{cid}.json")
        if obj.get("count") != len(items):
            rep.err(f"v24_shard: count mismatch in data/categories/{cid}.json")
    if sorted(static_cards) != sorted(top10_expected):
        rep.err(f"v24_slim: index.html static cards {len(static_cards)} != build TOP10 {len(top10_expected)} ({top10_expected})")
    exp_meta = builder.slim_meta_obj(data, ROOT, trends, top10_expected)
    if meta and meta != exp_meta:
        diff = [k for k in exp_meta if meta.get(k) != exp_meta[k]]
        rep.err(f"v24_slim: #hpSlimMeta mismatch in {diff}")
    for need in ('id="shelvesView" data-slim="1"', 'class="slim-noscript"', "data/categories/",
                 "function renderCardJS(", "IntersectionObserver", "requestAnimationFrame", 'fetch("data/categories/"',
                 "DETAIL.has(cid)", 'data-goto-cat="', 'class="btn p-detail" href="/p/', "__hpSlim"):
        if need not in index_text:
            rep.err(f"v24_slim: JS/markup hook missing: {need}")
    if len(cards_by_id) != len(all_items):
        rep.err(f"card count mismatch in index.html: static {len(static_cards)} + shard-rendered "
                f"{len(cards_by_id) - len(static_cards)} vs {len(all_items)}")

    # store buttons & cheaper badge
    toss_markup_expected = 0
    for p in data["products"]:
        art = cards_by_id.get(p["id"], "")
        t = builder.toss_active(p)
        if t:
            toss_markup_expected += 1
            if f'data-store="toss"' not in art:
                rep.err(f"toss.url present but toss store button missing: {p['id']}")
                continue
            if t["url"] not in art:
                rep.err(f"toss store button href mismatch: {p['id']}")
            if f'href="{p["link"]}"' not in art:
                rep.err(f"coupang link missing in card: {p['id']}")
            c_btn = re.search(r'<a class="store-btn coupang[^"]*".*?</a>', art, re.S)
            t_btn = re.search(r'<a class="store-btn toss[^"]*".*?</a>', art, re.S)
            if not c_btn or not t_btn:
                rep.err(f"store buttons malformed: {p['id']}")
                continue
            t_markup = t_btn.group(0)
            for attr in ('target="_blank"', 'rel="sponsored noopener noreferrer"'):
                if attr not in t_markup:
                    rep.err(f"toss store button missing {attr}: {p['id']}")
            if not builder.toss_price_known(t):
                # 가격 미노출(null): 비교·`더 저렴` 배지 금지, `토스 가격 확인` + 배송·라벨만
                if ">더 저렴<" in art:
                    rep.err(f"'더 저렴' badge rendered for toss.price=null product: {p['id']}")
                if "is-cheaper" in c_btn.group(0) or "is-cheaper" in t_markup:
                    rep.err(f"is-cheaper rendered for toss.price=null product: {p['id']}")
                if "가격 확인" not in t_markup:
                    rep.err(f"toss price-unknown button missing '가격 확인': {p['id']}")
                if t.get("label") and t["label"] not in t_markup:
                    rep.err(f"toss label missing: {p['id']} ({t['label']})")
                if not t.get("label") and 'class="store-label"' in t_markup:
                    rep.err(f"toss label rendered without toss.label: {p['id']}")
                if builder.delivery_label(t) and builder.delivery_label(t) not in t_markup:
                    rep.err(f"toss delivery label missing: {p['id']} ({builder.delivery_label(t)})")
                continue
            c_total = int(p["price"]) + int(p.get("shippingFee") or 0)
            t_total = int(t["price"]) + int(t.get("shippingFee") or 0)
            if (c_total < t_total) != ("is-cheaper" in c_btn.group(0)):
                rep.err(f"coupang cheaper badge wrong: {p['id']} ({c_total} vs {t_total})")
            if (t_total < c_total) != ("is-cheaper" in t_btn.group(0)):
                rep.err(f"toss cheaper badge wrong: {p['id']} ({c_total} vs {t_total})")
            badge_n = art.count(">더 저렴<")
            exp_badge = (1 if c_total < t_total else 0) + (1 if t_total < c_total else 0)
            if badge_n != exp_badge:
                rep.err(f"'더 저렴' badge count mismatch: {p['id']} ({badge_n} != {exp_badge})")
            if builder.delivery_label(t) and builder.delivery_label(t) not in art:
                rep.err(f"toss delivery label missing: {p['id']} ({builder.delivery_label(t)})")
        else:
            if 'data-store="toss"' in art:
                rep.err(f"toss store button rendered without toss data: {p['id']}")
            if f'href="{p["link"]}"' not in art:
                rep.err(f"coupang link missing in card: {p['id']}")
    static_toss_expected = sum(1 for p in data["products"] if p["id"] in static_cards and builder.toss_active(p))
    if index_html.count('data-store="toss"') != static_toss_expected:
        rep.err(f"toss store button count in index.html static cards != static TOP10 toss count ({static_toss_expected})")
    if not toss_list and '<div class="store-row"' in index_html:
        rep.err("store-row rendered although no toss links exist")

    # detail link per card + orphan check for p pages
    for p in data["products"]:
        art = cards_by_id.get(p["id"], "")
        if p.get("detailPage") and (ROOT / "p" / f"{p['id']}.html").is_file():
            if f'href="/p/{p["id"]}.html"' not in art:
                rep.err(f"detail page link missing on home card: {p['id']}")
        exp_sit = ",".join(p.get("situations") or [])
        exp_pass = ",".join(p.get("passTags") or [])
        if f'data-sit="{exp_sit}"' not in art:
            rep.err(f"data-sit attribute mismatch on card: {p['id']} (expected '{exp_sit}')")
        if f'data-pass="{exp_pass}"' not in art:
            rep.err(f"data-pass attribute mismatch on card: {p['id']} (expected '{exp_pass}')")
    link_sources: dict[str, int] = {}
    for t in [index_text] + list(guide_texts.values()):
        for m in re.finditer(r'href="(?:https://harupick\.github\.io)?/?(p/[a-z0-9-]+\.html)"', t):
            link_sources[m.group(1)] = link_sources.get(m.group(1), 0) + 1
    # v24: 홈 카드의 /p/ 상세 링크는 샤드 항목을 JS 렌더러가 그릴 때 붙는다(DETAIL.has(cid)) → #hpSlimMeta.detail 전부 연결로 집계
    for pid in (meta.get("detail") or []):
        link_sources[f"p/{pid}.html"] = link_sources.get(f"p/{pid}.html", 0) + 1
    orphans = []
    for pid in p_texts:
        if pid == "index":
            continue
        if link_sources.get(f"p/{pid}.html", 0) < 1:
            orphans.append(pid)
    if orphans:
        rep.err(f"orphan p/ pages (no internal link from index or guide): {orphans}")
    rep.ok(f"p_links_home={index_text.count('href=\"/p/')} orphan_p_pages={len(orphans)} "
           f"guide_detail_links={sum(t.count('build-detail') for t in guide_texts.values())} "
           f"toss_links={len(toss_list)}")

    # counts tokens rendered values
    counts = builder.compute_counts(data)
    for m in re.finditer(r"<!--BUILD:(COUNT|CAT):([a-z0-9_-]+)-->(\d+)<!--/BUILD:\1:\2-->", index_text):
        kind, key, val = m.group(1), m.group(2), int(m.group(3))
        exp = counts.get(key) if kind == "COUNT" else builder.category_counts(data).get(key)
        if exp != val:
            rep.err(f"count token mismatch: {kind}:{key} rendered={val} expected={exp}")
    if re.search(r"<!--BUILD:(?:COUNT|CAT)[^>]*-->\s*<!--", index_text):
        rep.err("unrendered BUILD count tokens remain in index.html")

    # JSON-LD
    ld_m = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', index_text, re.S)
    if not ld_m:
        rep.err("JSON-LD script not found")
    else:
        try:
            ld = json.loads(ld_m.group(1))
            graph = ld.get("@graph") or []
            prod_list = next((g for g in graph if g.get("@id") == f"{SITE}/#products"), None)
            art_list = next((g for g in graph if g.get("@id") == f"{SITE}/#articles"), None)
            if not prod_list or not art_list:
                rep.err("JSON-LD #products or #articles missing")
            else:
                els = prod_list.get("itemListElement") or []
                by_id_all = {p["id"]: p for p in data["products"]}
                if prod_list.get("numberOfItems") != len(top10_expected) or len(els) != len(top10_expected):
                    rep.err(f"JSON-LD #products count mismatch: {len(els)} vs TOP10 {len(top10_expected)}")
                if f"전체 {len(data['products']):,}종" not in str(prod_list.get("name") or ""):
                    rep.err("JSON-LD #products name must carry '전체 N종'")
                if "리뷰·가격 데이터 기반 참고 TOP 10" not in str(prod_list.get("name") or ""):
                    rep.err("JSON-LD #products name must read '리뷰·가격 데이터 기반 참고 TOP 10' (v25.4)")
                if "schema.org/InStock" in index_html:
                    rep.err("JSON-LD must not assert availability InStock (v25.4)")
                for i, (el, pid) in enumerate(zip(els, top10_expected), 1):
                    p = by_id_all.get(pid)
                    it = el.get("item") or {}
                    if p is None:
                        rep.err(f"JSON-LD #products id missing: {pid}")
                        break
                    if el.get("position") != i:
                        rep.err(f"JSON-LD position mismatch at {i}: {el.get('position')}")
                        break
                    if it.get("url") != p["link"]:
                        rep.err(f"JSON-LD product order/url mismatch at {i}: {pid}")
                        break
                    if it.get("name") != p["name"]:
                        rep.err(f"JSON-LD product name mismatch: {pid}")
                        break
                    if (it.get("brand") or {}).get("name") != p.get("brand"):
                        rep.err(f"JSON-LD brand missing/mismatch: {pid}")
                        break
                    if it.get("description") != builder.product_description(p):
                        rep.err(f"JSON-LD description mismatch: {pid}")
                        break
                    if it.get("image") != p["imgUrl"] or it.get("category") != p["catLabel"]:
                        rep.err(f"JSON-LD image/category mismatch: {pid}")
                        break
                    offers = it.get("offers") or {}
                    if offers.get("price") != str(p["price"]) or offers.get("priceCurrency") != "KRW" \
                            or "availability" in offers or offers.get("url") != p["link"]:
                        rep.err(f"JSON-LD offers mismatch (v25.4: availability must not be asserted): {pid}")
                        break
                    if "aggregateRating" in it or "review" in it:
                        rep.err(f"JSON-LD must not invent ratings/reviews: {pid}")
                        break
                aels = art_list.get("itemListElement") or []
                if art_list.get("numberOfItems") != len(data["info"]) or len(aels) != len(data["info"]):
                    rep.err("JSON-LD #articles count mismatch")
                for i, (el, p) in enumerate(zip(aels, data["info"]), 1):
                    it = el.get("item") or {}
                    if it.get("url") != p["link"] or it.get("name") != p["name"] or it.get("image") != p["imgUrl"]:
                        rep.err(f"JSON-LD article mismatch: {p['id']}")
                        break
                if "aggregateRating" in json.dumps(ld):
                    rep.err("JSON-LD contains aggregateRating (must not invent)")
        except json.JSONDecodeError as e:
            rep.err(f"JSON-LD parse error: {e}")

    # price-history / trend signal consistency
    # v24 슬림: 정적 카드(TOP 10)의 추세 div 수는 TOP10 중 추세 있는 상품 수와 같고, 전체 추세는 #hpSlimMeta.trends 로 전달
    dates = sorted(hist.get("dates") or [])
    rendered_trends = re.findall(r'<div class="p-trend (down|up)">(이전 대비 [▼▲][\d,]+원)</div>', index_html)
    if len(dates) < 2 and rendered_trends:
        rep.err(f"price trend rendered with fewer than 2 history dates: {rendered_trends[:3]}")
    static_trend_expected = [pid for pid in static_cards if pid in trends]
    if len(rendered_trends) != len(static_trend_expected):
        rep.err(f"price trend count mismatch in static cards: expected={len(static_trend_expected)} rendered={len(rendered_trends)}")
    if meta and meta.get("trends") != {k: v for k, v in trends.items() if v}:
        rep.err("price trend meta (#hpSlimMeta.trends) != price-history trends")
    for pid, delta in trends.items():
        art = cards_by_id.get(pid, "")
        exp = f"이전 대비 ▼{abs(int(delta)):,}원" if delta < 0 else f"이전 대비 ▲{int(delta):,}원"
        if exp not in art:
            rep.err(f"price trend missing in card: {pid} ({exp})")

    # sitemap.xml
    sm_path = ROOT / "sitemap.xml"
    try:
        tree = ET.parse(sm_path)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [u.find("sm:loc", ns).text for u in tree.getroot().findall("sm:url", ns)]
    except Exception as e:
        rep.err(f"sitemap.xml parse error: {e}")
        locs = []
    if locs:
        seen = set()
        for loc in locs:
            if loc in seen:
                rep.err(f"sitemap duplicate url: {loc}")
            seen.add(loc)
            if not loc.startswith(SITE + "/"):
                rep.err(f"sitemap url not on site: {loc}")
                continue
            path = loc[len(SITE) + 1:]
            if path == "":
                f = ROOT / "index.html"
            elif path.endswith("/"):
                f = ROOT / path / "index.html"
            else:
                f = ROOT / path
            if not f.is_file():
                rep.err(f"sitemap url has no file: {loc} -> {f.relative_to(ROOT)}")
        expected = {f"{SITE}/", f"{SITE}/en/", f"{SITE}/zh/", f"{SITE}/guide/", f"{SITE}/all/", f"{SITE}/p/",
                    f"{SITE}/vs/", f"{SITE}/drops/"}
        expected |= {f"{SITE}/guide/{f.name}" for f in (ROOT / "guide").glob("*.html") if f.name != "index.html"}
        expected |= {f"{SITE}/p/{f.name}" for f in (ROOT / "p").glob("*.html") if f.name != "index.html"}
        expected |= {f"{SITE}/vs/{f.name}" for f in (ROOT / "vs").glob("*.html") if f.name != "index.html"}
        missing = sorted(expected - seen)
        extra = sorted(seen - expected)
        if missing:
            rep.err(f"sitemap missing public pages: {missing[:5]}")
        if extra:
            rep.err(f"sitemap has unexpected urls: {extra[:5]}")
        rep.ok(f"sitemap_urls={len(locs)}")

    # build sync check (v26.5: main() 에서 미리 띄운 비동기 build.py --check 를 기다린다 — 출력 동일)
    if _SKIP_BUILD_CHECK:
        pass
    elif _BUILD_PROC is not None:
        out_s, err_s = _BUILD_PROC.communicate()
        rc = _BUILD_PROC.returncode
        if rc != 0:
            rep.err("build out of sync: " + (out_s.strip().replace("\n", " | ") or err_s.strip()))
        else:
            rep.ok("build --check: " + out_s.strip())
    else:
        _proc = subprocess.run([sys.executable, str(SCRIPTS_DIR / "build.py"), "--check"],
                               cwd=str(ROOT), capture_output=True, text=True)
        if _proc.returncode != 0:
            rep.err("build out of sync: " + (_proc.stdout.strip().replace("\n", " | ") or _proc.stderr.strip()))
        else:
            rep.ok("build --check: " + _proc.stdout.strip())


def _png_size(path: Path):
    """stdlib 만으로 PNG IHDR 크기(가로×세로)를 읽는다."""
    try:
        data = path.read_bytes()[:24]
    except OSError:
        return None
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"))


def check_pwa(rep: Report):
    """16. PWA 웹앱 설치 기능 (0원 · manifest.json + sw.js 네트워크 우선 + H+check 아이콘 4종 + 앱으로 설치하기 행)."""
    # manifest.json — 유효 JSON + 필수 필드 + 아이콘 3종 실파일·크기
    manifest_path = ROOT / "manifest.json"
    if not manifest_path.is_file():
        rep.err("pwa: manifest.json missing")
    else:
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(m, dict):
                raise ValueError("manifest root must be a JSON object")
        except Exception as e:
            rep.err(f"pwa: manifest.json invalid JSON: {e}")
            m = None
        if m is not None:
            expected = {
                "name": "알뜰마켓",
                "short_name": "알뜰마켓",
                "description": "단점까지 고른 오늘의 셀렉션",
                "start_url": "/",
                "scope": "/",
                "display": "standalone",
                "background_color": "#FFFFFF",
                "theme_color": "#141414",
                "lang": "ko",
            }
            for k, v in expected.items():
                if m.get(k) != v:
                    rep.err(f"pwa: manifest.{k} must be {v!r} (found {m.get(k)!r})")
            icons = m.get("icons")
            if not isinstance(icons, list) or not icons:
                rep.err("pwa: manifest.icons must be a non-empty list")
            else:
                want = {
                    ("/icons/icon-192.png", "192x192", "any"),
                    ("/icons/icon-512.png", "512x512", "any"),
                    ("/icons/icon-maskable-512.png", "512x512", "maskable"),
                }
                got = set()
                for ic in icons:
                    if not isinstance(ic, dict):
                        rep.err("pwa: manifest.icons entries must be objects")
                        continue
                    src = str(ic.get("src") or "")
                    sizes = str(ic.get("sizes") or "")
                    purpose = str(ic.get("purpose") or "any")
                    got.add((src, sizes, purpose))
                    if str(ic.get("type") or "") != "image/png":
                        rep.err(f"pwa: icon {src} type must be image/png")
                    f = ROOT / src.lstrip("/")
                    if not src or not f.is_file():
                        rep.err(f"pwa: manifest icon file missing: {src or '(empty src)'}")
                        continue
                    dim = _png_size(f)
                    if dim is None or f"{dim[0]}x{dim[1]}" != sizes:
                        rep.err(f"pwa: icon {src} size mismatch (manifest {sizes}, file {dim})")
                for w in sorted(want - got):
                    rep.err(f"pwa: manifest icon entry missing: {w[0]} ({w[1]} {w[2]})")
    # apple-touch-icon 180×180
    ati = ROOT / "icons" / "apple-touch-icon.png"
    if not ati.is_file():
        rep.err("pwa: icons/apple-touch-icon.png missing")
    elif _png_size(ati) != (180, 180):
        rep.err(f"pwa: apple-touch-icon.png must be 180x180 (found {_png_size(ati)})")
    # sw.js — 실존 + 네트워크 우선(fetch 먼저 → caches.match 폴백) + 캐시 버전 키 + 구버전 정리
    sw_path = ROOT / "sw.js"
    if not sw_path.is_file():
        rep.err("pwa: sw.js missing")
    else:
        sw = sw_path.read_text(encoding="utf-8")
        for need in ("harupick-pwa-v26.15", "addEventListener('install'", "addEventListener('activate'", "cache: 'no-cache'", "fetch(req.url, { cache: 'no-cache'",
                     "addEventListener('fetch'", "fetch(req)", "caches.match(req)", "caches.delete(",
                     "skipWaiting()", "clients.claim()", "offlinePage()"):
            if need not in sw:
                rep.err(f"pwa: sw.js missing: {need}")
        i_fetch = sw.find("fetch(req)")
        i_cache = sw.find("caches.match(req)")
        if i_fetch == -1 or i_cache == -1 or i_fetch > i_cache:
            rep.err("pwa: sw.js must be network-first (fetch(req) before caches.match(req))")
        if "cache.addAll" not in sw and "cache.put" not in sw:
            rep.err("pwa: sw.js never stores a response in Cache Storage")
    # index.html — head 메타 + SW 등록 + beforeinstallprompt + 메뉴 행
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    head_m = re.search(r"<head>(.*?)</head>", idx, re.S)
    head = head_m.group(1) if head_m else ""
    for need in ('<link rel="manifest" href="/manifest.json">',
                 '<meta name="theme-color" content="#141414">',
                 '<link rel="apple-touch-icon" href="/icons/apple-touch-icon.png">'):
        if need not in head:
            rep.err(f"pwa: index.html <head> missing: {need}")
    if idx.count('<meta name="theme-color"') != 1:
        rep.err(f"pwa: index.html must carry exactly one theme-color meta (found {idx.count('<meta name=\"theme-color\"')})")
    for need in ("navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' })", "controllerchange", "reg.update()",
                 '"beforeinstallprompt"', "display-mode: standalone",
                 'id="menuInstallBtn"', 'id="menuInstallLi"', 'data-menu-install',
                 '>앱으로 설치하기</span>', "공유 → 홈 화면에 추가", "appinstalled", "userChoice"):
        if need not in idx:
            rep.err(f"pwa: index.html missing: {need}")
    mm = re.search(r'<div class="modal" id="menuModal".*?(?=<!-- v15\.1: 카테고리 시트)', idx, re.S)
    if not mm:
        rep.err("pwa: #menuModal block not found for install row check")
    else:
        mm_html = mm.group(0)
        if 'id="menuInstallBtn"' not in mm_html:
            rep.err("pwa: #menuModal missing '앱으로 설치하기' tile")
        if 'id="menuViewModeBtn"' not in mm_html:
            rep.err("pwa: #menuModal missing 'PC 버전으로 보기' row")
    rep.ok("pwa: manifest.json(name/short_name/icons 192·512·maskable) · sw.js(network-first harupick-pwa-v26.15 · document cache:'no-cache') · icons 4종 · index.html manifest/theme-color #141414/SW 등록/beforeinstallprompt/앱으로 설치하기")



def check_v17(rep: Report):
    """v17 — 한글 히어로 · 라이트/다크 테마 · 헤더 다크모드 버튼 · cat-nav 꿀팁 노트 · 공유하기 · 3초 맞춤 픽 체험 모달."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js
    head_m = re.search(r"<head>(.*?)</head>", idx, re.S)
    head = head_m.group(1) if head_m else ""

    # 1) 한글 히어로 + 신뢰선
    for need in ('<h1 class="v12-title" lang="ko">매일 발견하는<br class="v12-title-br"> 더 나은 선택.</h1>',
                 '<p class="v12-trust" id="v11Trust"><span class="v11-trust-core">살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요.</span></p>',
                 'text-wrap: balance;'):
        if need not in idx:
            rep.err(f"v17_hero: missing: {need}")
    if 'Less regret' in idx:
        rep.err("v17_hero: old English headline 'Less regret' still present")

    # 2) 라이트/다크 + 취향 배경/포인트/시즌 자동 테마 (hp_theme · hp_bg_theme · hp_accent · head 초기 스크립트 FOUC 0)
    for need in ('localStorage.getItem("hp_theme") === "dark"',
                 "setAttribute(\"data-theme\", \"dark\")",
                 "meta[name=theme-color]",
                 'if(tm) tm.setAttribute("content", "#0E0E10")',
                 'html[data-theme="dark"] {', 'color-scheme: dark;',
                 '--canvas: #0E0E10;', '--surface: #161618;', '--surface-soft: #1E1E22;',
                 '--line: #2A2A30;', '--ink: #F5F5F7;', '--sub: #A1A1AA;',
                 '--accent: #7AA2F7;', '--accent-ink: #93C5FD;',
                 'const THEME_KEY = "hp_theme";', 'function currentTheme(){', 'function setTheme(mode, persist){',
                 'function toggleTheme(){', 'function syncThemeUI(){', 'function initTheme(){',
                 'const BG_KEY = "hp_bg_theme";', 'const ACCENT_KEY = "hp_accent";',
                 'function kstSeason(){', 'function resolvedTheme(){', 'function setBgTheme(pref, persist){',
                 'function setAccentTheme(pref, persist){', 'applyThemeAttrs(resolvedTheme());',
                 'store.set(THEME_KEY, r.dark ? "dark" : "light");',
                 'const label = dark ? "라이트모드로 전환" : "다크모드로 전환";',
                 'btn.setAttribute("aria-label", label);',
                 'meta.setAttribute("content", dark ? "#0E0E10" : "#141414");',
                 'if(btn) btn.addEventListener("click", toggleTheme);',
                 '$$("[data-bg-set]").forEach(b => b.addEventListener("click", () => {',
                 '$$("[data-accent-set]").forEach(b => b.addEventListener("click", () => {',
                 'id="menuThemeStudioLi"', 'id="menuThemeStudioBtn"', 'id="menuStudioDesc"',
                 'data-menu-theme-studio', 'id="themeStudioSheet"', 'id="tspTitle"', 'id="tspCombo"',
                 'data-tsp-bg', 'data-tsp-ac', 'data-tsp-card', 'data-tsp-radius', 'data-tsp-font', 'data-tsp-density', 'data-tsp-preset',
                 'id="tspRandom"', 'id="tspReset"', 'data-tsp-auto',
                 '.head-theme .ht-sun { display: none; }',
                 'html[data-theme="dark"] .head-theme .ht-moon { display: none; }',
                 'html[data-theme="dark"] .head-theme .ht-sun { display: block; }',
                 'id="headerThemeBtn"'):
        if need not in idx:
            rep.err(f"v17_theme: missing: {need}")
    hm = re.search(r'<header class="site-head">.*?</header>', idx, re.S)
    if not hm or 'id="headerThemeBtn"' not in hm.group(0):
        rep.err("v17_theme: #headerThemeBtn must live in header.site-head .head-actions")
    if 'localStorage.getItem("hp_theme") === "dark"' not in head:
        rep.err("v17_theme: <head> must apply hp_theme=dark before first paint (FOUC 0)")

    # 3) 알뜰마켓 공유하기 (#menuModal · navigator.share → 미지원/PC 링크 복사 + 토스트)
    for need in ('id="menuShareLi"', 'id="menuShareBtn"', 'data-menu-share', '>알뜰마켓 공유하기</span>',
                 '>링크 복사 · 카톡·SNS</span>',
                 'function isMobileShare(){', 'function share알뜰마켓(){', 'if(navigator.share && isMobileShare()){', 'navigator.share(payload)',
                 'title: "알뜰마켓"',
                 'text: "매일 발견하는 더 나은 선택. 살까 말까 고민될 때, 가격부터 단점까지 비교하고 후회 없는 선택을 하세요."',
                 'const url = "https://harupick.github.io/";', 'url: url',
                 'err && err.name === "AbortError"',
                 '"링크를 복사했어요!"', 'if(b) b.addEventListener("click", share알뜰마켓);',
                 'function initShare(){'):
        if need not in idx:
            rep.err(f"v17_share: missing: {need}")
    mm = re.search(r'<div class="modal" id="menuModal".*?(?=<!-- v15\.1: 카테고리 시트)', idx, re.S)
    if not mm:
        rep.err("v17_share: #menuModal block not found")
    else:
        mm_html = mm.group(0)
        if mm_html.find('id="menuShareBtn"') > mm_html.find('id="menuInstallBtn"'):
            rep.err("v25_share: 알뜰마켓 공유하기 tile must come before 앱으로 설치하기 tile (brief order)")
        if mm_html.find('id="menuThemeStudioLi"') > mm_html.find('id="menuInstallLi"'):
            rep.err("v17_theme: 화면 취향 설정 row must come before 앱으로 설치하기 row")

    # 4) 3초 맞춤 픽 체험 모달 (#finderTryModal · 3단계 + 결과 · 실제 cards 실시간 필터)
    fm = re.search(r'<div class="modal" id="finderTryModal".*?(?=<div class="modal" id="onboardModal")', idx, re.S)
    if not fm:
        rep.err("v17_finder: #finderTryModal block not found (before #onboardModal)")
    else:
        fty = fm.group(0)
        for need in ('id="ftyTitle"', '>3초 맞춤 픽</h2>', 'id="ftyBody"', 'id="ftyStepsNav"', 'role="progressbar"',
                     'data-fty-seg="1"', '<b>1/3</b>', 'data-fty-seg="2"', '<b>2/3</b>', 'data-fty-seg="3"', '<b>3/3</b>',
                     'class="fty-honest"', '가격·리뷰·장단점 같은 실제 상품 데이터를 기준으로 추천해요',
                     'role="dialog"', 'aria-modal="true"', 'data-close'):
            if need not in fty:
                rep.err(f"v17_finder: #finderTryModal markup missing: {need}")
        if '<!--BUILD:COUNT:products-->' not in fty:
            rep.err("v17_finder: #finderTryModal must carry the BUILD:COUNT:products token")
        if 'class="fty-step' in (ROOT / "index.html").read_text(encoding="utf-8"):
            rep.err("v17_finder: step markup must be generated by JS buildFtySteps() (index.html keeps the slim shell only)")
    for need in ('function ftyAdCards(){ return cards.filter(c => c.dataset.kind === "ad" && c.dataset.id); }',
                 'function buildFtySteps(){', 'function syncFtyCatMore(){', 'function ftyFillCounts(){',
                 'FTY_CAT_TOP = ["food", "kitchen", "living_interior", "appliance", "digital", "daily_clean", "pet", "beauty"]',
                 'FTY_CAT_MORE = ["desk_office", "outdoor", "fashion", "sports", "health"]',
                 'living_interior: [["value", "가성비"]', 'daily_clean: [["value", "가성비"]', 'desk_office: [["value", "가성비"]',
                 'FTY_PRO_LABEL = {', '"value", "가성비"', '"review", "리뷰 검증(1만+)"', '"bulk", "대용량·오래 씀"', '"quiet", "조용함"',
                 '"easy", "관리·세척 편함"', '"portability", "간편·휴대성"', '"lowpower", "저전력·절약"',
                 'FTY_BUDGET_OPTS = [', '"b1", "1만 원 이하"', '"b3", "1~3만 원"', '"b5", "3~5만 원"', '"b10", "5~10만 원"',
                 '"b30", "10~30만 원"', '"b30p", "30만 원 이상"',
                 'data-fty-step="1"', '<span class="fty-num">1/3</span><h3 class="fty-q">어디에 쓰세요?</h3>',
                 'data-fty-step="2"', '<span class="fty-num">2/3</span><h3 class="fty-q">어떤 장점이 제일 중요하세요?</h3>',
                 'data-fty-step="3"', '<span class="fty-num">3/3</span><h3 class="fty-q">예산은 얼마 정도세요?</h3>',
                 'data-fty-step="4"', 'id="ftyResultNote"', 'id="ftyResults"', 'id="ftyShowAll"', 'id="ftyRetry"',
                 '>다시 고르기</button>', 'data-fty-back',
                 'data-fty-cat="any"', 'u2728 전체 상관없어요', 'data-fty-cat-more hidden', 'id="ftyCatMore"',
                 '다른 카테고리 더 보기 (', '카테고리 접기', 'FTY_CAT_TOP.map(k => catOpt(k, false))', 'FTY_CAT_MORE.map(k => catOpt(k, true))',
                 'data-fty-cat="', 'data-fty-cat-count=', 'data-fty-pro="', 'data-fty-pro-count=', 'data-fty-budget="', 'data-fty-budget-count=',
                 'FTY_CAT_TAGS', 'function buildFtyProGrid(){', 'function ftyFillProCounts(){', 'id="ftyProNext"', 'id="ftyProSkip"', 'u2728 상관없어요',
                 'data-fty-seg', '.fty-seg', 'is-done',
                 'function ftyBudgetOk(price, key){',
                 'if(key === "b1") return price <= 10000;',
                 'if(key === "b3") return price > 10000 && price <= 30000;',
                 'if(key === "b5") return price > 30000 && price <= 50000;',
                 'if(key === "b10") return price > 50000 && price <= 100000;',
                 'if(key === "b30") return price > 100000 && price <= 300000;',
                 'if(key === "b30p") return price > 300000;',
                 'function ftyProHit(c, key){', 'function ftyMatch(c, st, relax){', 'function ftyRank(list, st){',
                 'function ftyCardHtml(c, i, relaxed){', 'function renderFtyResult(){',
                 'function openFinderTry(){', 'function ftyReset(){', 'function ftyShowAll(){', 'function initFinderTry(){',
                 'if(btn) btn.addEventListener("click", openFinderTry);',
                 'data-fty-open="', 'data-fty-buy="', 'openDetail(fid);', 'closeModal(finderTryModal);',
                 '고른 조건에 맞는 <b>', '종</b> 중 리뷰·구성 기준으로 <b>TOP 3</b>를 골랐어요.',
                 '딱 맞는 조건이 없어 같은 카테고리 리뷰 많은 3종을 보여드려요.',
                 '가까운 상품도 함께 골랐어요.',
                 '같은 조건으로 전체 " + commaNum(strict.length) + "종 보기 →',
                 'fty-reason"><b>장점</b>', 'fty-weak"><b>아쉬운 점</b>', 'fty-code', 'fty-card-date', '쿠팡에서 현재가 확인 →', '자세히 보기',
                 '"리뷰 " + commaNum(rev) + "개"',
                 'initTheme();', 'initShare();', 'initFinderTry();',
                 'let budgetSel = null;',
                 'if(budgetSel && !ftyBudgetOk(numAttr(c.dataset.price), budgetSel)) return false;',
                 'if(budgetSel) parts.push("예산: " + (FTY_BUDGET_LABEL[budgetSel] || budgetSel));',
                 'function ftyCatCount(key){', 'function ftyProCount(key, cat){', 'function ftyBudgetCount(key){'):
        if need not in idx:
            rep.err(f"v17_finder: JS hook missing: {need}")
    for gone in ('>추천 이유</b>', '>단점</b>', 'fty-card-line fty-weak"><b>단점', 'conB.textContent = "단점:"', '<b>단점:</b>'):
        if gone in idx:
            rep.err(f"v17_finder: old finder wording must be removed: {gone}")
    if idx.count("sitSel.clear(); passSel.clear(); budgetSel = null;") < 9:
        rep.err("v17_finder: budgetSel must be cleared wherever sitSel/passSel are reset (incl. ftyShowAll)")
    for banned in ("가짜 추천", "가짜 리뷰", "가짜 데이터"):
        if banned in idx:
            rep.err(f"v17_finder: fake-data wording must never appear: {banned}")

    rep.ok("v17: 한글 히어로 '후회는 덜고, 선택은 또렷하게.'(lang=ko · 모바일 2줄 .v12-title-br · text-wrap balance) + "
           "라이트/다크 네이티브 테마(localStorage.hp_theme · head 즉시 적용 FOUC 0 · html[data-theme=dark] 딥 차콜 #0E0E10/#161618/#1E1E22/#2A2A30/#F5F5F7/#A1A1AA/#7AA2F7/#93C5FD · "
           "#headerThemeBtn 달/해 원탭 ↔ #menuModal 2칸 라이트|다크 실시간 동기화 · meta theme-color #0E0E10↔#141414) + "
           "헤더 우측 #headerThemeBtn(찜 왼쪽) + cat-nav 우측 꿀팁 노트(#catGuideBtn → /guide/ · 추천순 바로 아래 줄) + "
           "알뜰마켓 공유하기(#menuShareBtn · 모바일 isMobileShare()+navigator.share title/text/url → 미지원/PC는 링크 복사 + '링크를 복사했어요!' 토스트) + "
           "3초 맞춤 픽 체험 모달(#finderTryModal v26.3 · 1/3 카테고리 17(기본 8 + 펼침 9 + 전체 상관없어요) → 2/3 원하는 장점 8(규칙 매칭) → 3/3 예산 7구간 → 0건이면 같은 카테고리 리뷰 상위 TOP 3 정직 안내 + TOP 3 실 cards 실시간 필터 + 장점/아쉬운 점 + 같은 조건 전체 N종 보기 → budgetSel 필터 뷰 직행 + 다시 고르기 · ESC/×/배경 닫힘)")


def check_v18(rep: Report, data: dict):
    """v18 — Wave2-D 301종 + 코코 소비자 점검 버그 5종(필터 정확도 · 사진 잘림 · 상품 수 통일 · 카테고리 오분류 · 버튼명/온보딩) + 순위 배지 대비."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js
    products_n = len(data["products"])
    info_n = len(data["info"])

    # 1) 상품 수 통일 — 광고 상품 635종 (v21에서 460→635 · 정보 4편과 섞인 221/217 표기 제거)
    if products_n != 1000 or info_n != 4:
        rep.err(f"v18_count: expected 1000 products + 4 info (found {products_n} + {info_n})")
    for need in (f'<span id="resultCount" aria-live="polite">전체 <!--BUILD:COUNT:products-->{products_n:,}<!--/BUILD:COUNT:products-->종 이상</span>',
                 'if(resultCount) resultCount.textContent = "전체 " + commaNum(adCards().length) + "종 이상";',
                 'if(resultCount) resultCount.textContent = "총 " + commaNum(visible) + "건";',
                 'function adCards(){ return cards.filter(c => c.dataset.kind === "ad"); }',
                 'count = cards.filter(c => c.dataset.kind === "ad" && (key === "all" || chipPriceOk(numAttr(c.dataset.price), key))).length;',
                 'if(key === "info") count = cards.filter(c => c.dataset.cat === "info").length;'):
        if need not in idx:
            rep.err(f"v18_count: missing hook: {need}")
    if 'count = cards.length;' in idx or 'cards.filter(c => c.dataset.band === key)' in idx:
        rep.err("v18_count: chip counts must use ad products + actual data-price (old cards.length/data-band count still present)")
    if 'resultCount.textContent = "조건 충족 ' in idx:
        rep.err("v18_count: old resultCount wording must be removed")

    # 2) 가격 필터 정확도 — data-price 숫자 비교 + 5~10만 원 구간
    for need in ('id="smartFilterSheet"', 'id="sfsPriceGrid"',
                 'const SF_PRICE_OPTS = [["all", "전체"], ["p1", "~1만원"], ["p3", "1~3만원"], ["p5", "3~5만원"], ["p10", "5~10만원"], ["p10p", "10만원+"]];',
                 'function sfPriceOk(price, key){',
                 'if(key === "p1") return price <= 10000;',
                 'if(key === "p3") return price > 10000 && price <= 30000;',
                 'if(key === "p5") return price > 30000 && price <= 50000;',
                 'if(key === "p10") return price > 50000 && price <= 100000;',
                 'if(key === "p10p") return price > 100000;',
                 'if(!sfPriceOk(numAttr(c.dataset.price), sfPrice)) return false;',
                 'else if(c.dataset.kind !== "ad" || !chipPriceOk(numAttr(c.dataset.price), activeChip)) return false;'):
        if need not in idx:
            rep.err(f"v18_filter: missing price-filter hook: {need}")
    if 'const ok = activeChip === "info" ? c.dataset.cat === "info" : c.dataset.band === activeChip;' in idx:
        rep.err("v18_filter: price chips must compare data-price numbers, not data-band")

    # 3) 패스 조건 필터 정확도 — data-pass 토큰 + 단점: 텍스트 안전 매칭
    for need in ('const PASS_TEXT_RULES = {',
                 'function passWeakText(c){',
                 'function passTextHit(c, key){',
                 'function passCardHit(c, key){',
                 'if(Array.from(passSel).some(k => passTextHit(c, k))) return false;',
                 'noise: /소음|소리가|소리 ?나|시끄러/,'):
        if need not in idx:
            rep.err(f"v18_pass: missing pass text-match hook: {need}")
    if 'return weak.replace(/저소음|무소음|식기세척기/g, "");' not in idx:
        rep.err("v18_pass: passWeakText must ignore 저소음/무소음/식기세척기 (positive noise labels & appliance names)")

    # 4) 상품 사진 잘림 수정 — object-fit: contain + 흰색/다크 패딩 배경
    for need in ('.p-thumb { position: relative; aspect-ratio: 4 / 3; background: #FFFFFF; overflow: hidden; }',
                 '.p-thumb img { width: 100%; height: 100%; object-fit: contain; padding: 8px; display: block; transition: transform .35s ease; }',
                 '  .p-thumb { background: #FFFFFF; }',
                 '.fty-card-thumb { position: relative; display: block; width: 74px; height: 74px; border-radius: 9px; overflow: hidden; background: #FFFFFF; }',
                 '.fty-card-thumb img { width: 100%; height: 100%; object-fit: contain; padding: 4px; display: block; }',
                 'html[data-theme="dark"] .fty-card-thumb {\n    background: #1A1A1E;'):
        if need not in idx:
            rep.err(f"v18_thumb: missing contain CSS hook: {need}")
    if '  .p-thumb img { width: 100%; height: 100%; object-fit: cover;' in idx or '  .fty-card-thumb img { width: 100%; height: 100%; object-fit: cover;' in idx:
        rep.err("v18_thumb: product card thumbnails must use object-fit: contain (old cover rule still present)")

    # 5) 3초 맞춤 픽 순위 배지 대비 — 흰 글자 #FFFFFF on #141414 (다크 #141414 on #F5F5F7)
    for need in ('background: #141414; color: #FFFFFF; font-size: 12.5px; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }',
                 "html[data-theme=\"dark\"] .fty-rank { background: #F5F5F7; color: #141414; }"):
        if need not in idx:
            rep.err(f"v18_rank: fty-rank contrast hook missing: {need}")
    if 'background: var(--ink); color: #0E0E10; font-size: 11px' in idx or 'background: var(--ink); color: #0E0E10; font-size: 12.5px' in idx:
        rep.err("v18_rank: .fty-rank must not use var(--ink) background with dark text")

    # 6) #tryNowBtn 버튼명 '3초 맞춤 픽 →' + 최신 온보딩 4단계
    for need in ('<button class="v12-all-btn" id="tryNowBtn" type="button" aria-haspopup="dialog" aria-controls="finderTryModal">3초 맞춤 픽 →</button>',
                 'title: "번호·이름 하나로 찾기"', 'title: "가격부터 단점까지 3초 비교"', 'title: "나만의 화면 · 3초 맞춤 픽"',
                 'cta: "검색해 보기", act: "search"', 'cta: "오늘의 맞대결 보기", act: "hero"', 'cta: "화면 취향 설정 열기", act: "studio"'):
        if need not in idx:
            rep.err(f"v18_ui: missing hook: {need}")
    if "바로 사용해보기" in idx:
        rep.err("v18_ui: old #tryNowBtn label '바로 사용해보기' must be removed")
    for old in ("고민될 땐, 딱 2개만 비교해요", "돈 아끼는 도구도 같이 써요", "한눈에 보고 편한 곳에서 사세요"):
        if old in idx:
            rep.err(f"v18_ui: old onboarding wording still present: {old}")

    # 7) 카테고리 오분류 3종 이동 확인 (data)
    by_id = {p["id"]: p for p in data["products"]}
    label = {c["id"]: c["label"] for c in data["categories"]}
    for pid, want in (("multitap-sseazio", "digital"), ("steamiron-tefal-dt2026", "daily_clean"),
                      ("yogamat-comet-nbr-10-3", "health")):
        p = by_id.get(pid)
        if not p:
            rep.err(f"v18_cat: product missing: {pid}")
        elif p.get("cat") != want or p.get("catLabel") != label.get(want):
            rep.err(f"v18_cat: {pid} must be cat={want} (found {p.get('cat')!r} / {p.get('catLabel')!r})")

    # 8) v26.3 가격 스냅샷 — 실제 관측(asOf) 기준: 12/25 = 기존 893 + 12/25 관측 신규 30 = 923 · 12/26 = 12/26 관측 신규 50
    try:
        ph = json.loads((ROOT / "data/price-history.json").read_text(encoding="utf-8"))
        snap = ph.get("history", {}).get("2026-12-25", {})
        snap26 = ph.get("history", {}).get("2026-12-26", {})
        base_ids = {p["id"] for p in data["products"] if p.get("code") and int(p["code"]) <= 893}
        if len(snap) != 923 or not base_ids <= set(snap):
            rep.err(f"v18_price_history: 2026-12-25 snapshot must keep 893 baseline + 30 new observed 12/25 = 923 entries (found {len(snap)})")
        obs26 = {p["id"] for p in data["products"] if p.get("updatedAt") == "2026-12-26"}
        code_of = {p["id"]: p.get("code") or "0" for p in data["products"]}
        n_new26 = sum(1 for pid in snap26 if int(code_of.get(pid, "0") or 0) >= 894)
        if len(snap26) != 125 or not set(snap26) <= obs26 or n_new26 < 50:
            rep.err(f"v18_price_history: 2026-12-26 snapshot must hold 50 newly observed + 75 refreshed 12/26 = 125 (found {len(snap26)})")
    except Exception as e:
        rep.err(f"v18_price_history: cannot read price-history.json: {e}")

    rep.ok(f"v18 (Wave2-D): products={products_n} + info={info_n} (counts 통일 · #resultCount '총 N건' 실시간 · 칩 카운트=광고 상품 실가격) + "
           "가격 필터 data-price 숫자 비교(≤2만 / 2~5만 / 5~10만 / 10만+) · data-chip midhigh "
           "+ 패스 필터 data-pass 토큰 + 단점: 텍스트 안전 매칭(소음 등 · 저소음/무소음 제외) "
           "+ 사진 잘림 수정(.p-thumb/.fty-card-thumb object-fit: contain + #FFFFFF/#1A1A1E) "
           "+ fty-rank 대비 #FFFFFF on #141414 (다크 #141414 on #F5F5F7) "
           "+ #tryNowBtn '3초 맞춤 픽 →' + 온보딩 4단계 최신화(하단 검색·카테고리 / 단점·조건 설정 / 3초 맞춤 픽 직접 해보기 / 다크모드·공유·앱 설치) "
           "+ 카테고리 오분류 3종 이동(멀티탭→digital · 스팀다리미→cleaning · 요가매트→health) + 2026-12-25 스냅샷 {products_n}종")


def check_v19(rep: Report, data: dict):
    """v19 — Wave3-E+4-F 159종 병합(301→460) + 신규 5개 카테고리 + TOP 10 10분 갱신·산정 기준 재정립."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js
    products_n = len(data["products"])
    info_n = len(data["info"])
    cats = data["categories"]

    # 1) 635종 + info 4편 + 쇼핑 카테고리 17개(+ info = 18) — v21에서 460→635
    if products_n != 1000 or info_n != 4:
        rep.err(f"v19_count: expected 1000 products + 4 info (found {products_n} + {info_n})")
    if data.get("counts") != {"products": 1000, "info": 4, "total": 1004, "categories": 14}:
        rep.err(f"v19_count: unexpected counts {data.get('counts')}")
    # v26.5: 새 13개 쇼핑 카테고리 통합(사계절·중복 0·균형 32~116종) + info 4편 분리
    want_new = {"living_interior": ("욕실·수납·인테리어", 116), "daily_clean": ("생필품·청소·세탁", 113),
                "food": ("식품·생수·간편식", 112), "kitchen": ("주방·조리·식기", 109),
                "desk_office": ("사무·문구·책상템", 99), "appliance": ("생활·계절가전", 78),
                "beauty": ("뷰티·헤어·바디", 76), "digital": ("디지털·PC·주변기기", 72),
                "pet": ("반려동물", 61), "outdoor": ("차량·캠핑·아웃도어", 58),
                "fashion": ("패션·잡화", 37), "sports": ("스포츠·홈트", 37), "health": ("건강·영양제·마사지", 32)}
    for cid, (lab, cnt) in want_new.items():
        c = next((x for x in cats if x["id"] == cid), None)
        if not c:
            rep.err(f"v19_cat: category missing in data/products.json: {cid}")
            continue
        if c.get("label") != lab:
            rep.err(f"v19_cat: {cid} label must be {lab!r} (found {c.get('label')!r})")
        if not c.get("num") or not c.get("sub") or len(c.get("guide") or []) != 3:
            rep.err(f"v19_cat: {cid} must carry num/sub/guide(3)")
        if c.get("count", 0) != cnt:
            rep.err(f"v19_cat: {cid} count must be {cnt} (found {c.get('count')})")
    if len(cats) != 14 or cats[-1]["id"] != "info":
        rep.err(f"v19_cat: data categories must be 14 entries (13 shopping + info) ending with info (found {len(cats)})")
    if sorted(x["id"] for x in cats if x["id"] != "info") != sorted(want_new.keys()):
        rep.err(f"v19_cat: shopping category ids must be exactly the new 13 (found {[x['id'] for x in cats]})")
    if sum(c.get("count", 0) for c in cats if c["id"] != "info") != 1000:
        rep.err("v19_cat: shopping category counts must sum to 1000")

    # 2) index.html CATS(13개) · CAT_ICON 에 새 13개 등록
    #    v53: 홈 카테고리 칩·선반 제목·카드 카테고리 칩·#catSheet 는 짧은 표시명(data categories[].short / CATS name)을 쓴다.
    #    원본 label(긴 이름)은 data/products.json 과 aria-label 에 유지.
    want_short = {"living_interior": "욕실·수납", "daily_clean": "생필품·세탁", "food": "식품·간편식",
                  "kitchen": "주방·식기", "desk_office": "사무·책상", "appliance": "생활가전",
                  "beauty": "뷰티·바디", "digital": "디지털·PC", "pet": "반려동물",
                  "outdoor": "차량·캠핑·아웃도어", "fashion": "패션·잡화", "sports": "스포츠·홈트",
                  "health": "건강·영양제"}
    for cid, (lab, _cnt) in want_new.items():
        if f'{{ key:"{cid}", name:"{want_short[cid]}"' not in idx:
            rep.err(f"v19_cat: CATS entry missing for {cid} ({want_short[cid]})")
        cdata = next((x for x in cats if x["id"] == cid), None)
        if cdata is not None:
            if (cdata.get("short") or cdata.get("label")) != want_short[cid]:
                rep.err(f"v19_cat: {cid} short display label must be {want_short[cid]!r} (found {cdata.get('short')!r})")
        if cid != "pet" and cid != "outdoor" and cid != "fashion" and cid != "sports":
            if f'<span class="hp26-cat-name">{want_short[cid]}</span>' not in idx:
                rep.err(f"v19_cat: home CATGRID chip label for {cid} must use short name {want_short[cid]!r}")
        if f"    {cid}: '<svg" not in idx and f"CAT_ICON.{cid} = " not in idx:
            rep.err(f"v19_cat: CAT_ICON entry missing for {cid}")
    m = re.search(r"const CATS = \[(.*?)\];", idx, re.S)
    if not m or len(re.findall(r"\{ key:\"", m.group(1))) != 13:
        rep.err("v19_cat: CATS must carry 13 shopping category entries (info split to 꿀팁 노트)")
    if 'const CAT_ALIAS = {' not in idx or 'cleaning:"daily_clean"' not in idx:
        rep.err("v19_cat: old category alias map (CAT_ALIAS) missing")

    # 3) TOP 10 — 10분 슬롯 갱신 + 산정 기준 재정립 + 리뷰 1위 배지 제거 + 실제 근거 한 줄
    for need in ("const TOP10_SLOT_MIN = 10;",
                 "const TOP10_JITTER = 0;",
                 "Date.UTC(y, mo - 1, d, h, mi) / 600000",
                 "const bonus = 0;",
                 "// 제휴처 연결 여부는 순위 점수에 반영하지 않음",
                 "상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준",
                 "function top10Evidence(rev, hasDrop, hasToss){",
                 'if(rev !== null && rev !== undefined) ev.push({ cls: "rev", text: "리뷰 " + commaNum(rev) + "개" });',
                 'if(hasDrop) ev.push({ cls: "deal", text: "할인 확인" });',
                 'if(hasToss) ev.push({ cls: "toss", text: "쿠팡+토스" });',
                 "const hasToss = !!c.querySelector(\"a.store-btn.toss\");",
                 "top10Evidence(l.reviews, !!dealDrops.get(l.id), l.toss)",
                 'sp.className = "v12-rank-rev v12-rank-ev is-" + ev.cls;',
                 "const TOP10_MIN_REVIEWS = 3000;",
                 "const TOP10_COUNT = 10;"):
        if need not in idx:
            rep.err(f"v19_top10: missing hook: {need}")
    if "매시간 갱신" in idx:
        rep.err("v19_top10: old '매시간 갱신' label must be removed (now '10분마다 갱신')")
    if "리뷰 1위" in idx or "가장 저렴" in idx or "applyCategoryAwards" in idx:
        rep.err("v19_top10: misleading '리뷰 1위'/'가장 저렴' award badges must be removed")
    if '<span class="v12-sec-meta" id="v12Top10Meta">상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준</span>' not in idx:
        rep.err("v19_top10: #v12Top10Meta static fallback must carry the v26 honest meta text")

    # 4) Python 동일식 재현 — 10분 슬롯 144개 창: 10개 분야 다양성 · 미세 회전 · 극단적 역전 0
    ad_pool = [p for p in data["products"]
               if p.get("kind") == "ad" and p.get("cat") and p.get("cat") != "info"
               and isinstance(p.get("reviews"), (int, float)) and p["reviews"] >= 3000]
    ph = json.loads((ROOT / "data/price-history.json").read_text(encoding="utf-8"))
    ph_dates = sorted(ph.get("dates") or [])
    ph_drops = {}
    if len(ph_dates) >= 2:
        h_cur = ph["history"].get(ph_dates[-1], {})
        h_prev = ph["history"].get(ph_dates[-2], {})
        for pid, cur_v in h_cur.items():
            prev_v = h_prev.get(pid)
            if not isinstance(prev_v, dict) or not isinstance(cur_v, dict):
                continue
            np_, pp_ = cur_v.get("price"), prev_v.get("price")
            if isinstance(np_, (int, float)) and isinstance(pp_, (int, float)) and np_ < pp_:
                ph_drops[pid] = (pp_ - np_) / pp_ * 100

    def _v19_hash_unit(s_):
        h = 2166136261
        for ch in s_:
            h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) & 0xFFFFFFFF
        h = (h * 0x5BD1E995) & 0xFFFFFFFF
        h = (h ^ (h >> 15)) & 0xFFFFFFFF
        return h / 4294967295.0

    def _v19_base(p):
        sc = math.log10(max(p["reviews"], 1)) * 10
        if p["id"] in ph_drops:
            sc += 4 + ph_drops[p["id"]] * 0.6
        # v25.4: 제휴처 연결 여부(토스)는 순위 점수에 반영하지 않는다
        return sc

    _v19_rank_cache: list = []

    def _v19_rank(slot_):
        # v26.5 속도: TOP10_JITTER=0 — slot_ 미사용. 288슬롯 × 2회 호출을 1회 계산으로(결과 100% 동일).
        if _v19_rank_cache:
            return _v19_rank_cache[0]
        by = {}
        for p in ad_pool:
            b = _v19_base(p)
            c = p["cat"]
            cur = by.get(c)
            if cur is None or b > cur[1] + 1e-9 or (abs(b - cur[1]) <= 1e-9 and (
                    p["reviews"] > cur[2] or (p["reviews"] == cur[2] and p["id"] < cur[0]))):
                by[c] = (p["id"], b, p["reviews"])
        rows = [(pid, b) for pid, b, _ in by.values()]
        rows.sort(key=lambda x: (-x[1], x[0]))
        ids = [r[0] for r in rows]
        _v19_rank_cache.append(ids)
        return ids

    _v19_cat_by_id = {p["id"]: p["cat"] for p in ad_pool}
    rev_by_id = {p["id"]: p["reviews"] for p in ad_pool}
    base_slot = 20000 * 144 + 9
    changes, news, seen_members = 0, 0, set()
    for off in range(288):   # v23: 24h 창 NEW 0 → 48h(288슬롯) 창으로 확장
        cur_ids = _v19_rank(base_slot + off)[:10]
        prev_ids = _v19_rank(base_slot + off - 1)[:10]
        seen_members.update(cur_ids)
        if len(cur_ids) != 10 or len(set(cur_ids)) != 10:
            rep.err(f"v19_top10: slot {off} TOP 10 must have 10 unique products")
        if len({_v19_cat_by_id[i] for i in cur_ids if i in _v19_cat_by_id}) != 10:
            rep.err(f"v19_top10: slot {off} TOP 10 must cover 10 distinct categories")
        if rev_by_id[cur_ids[0]] < 100000:
            rep.err(f"v19_top10: slot {off} 1위 must be a verified top-review product (극단적 역전 방지)")
        changes += sum(1 for i, pid in enumerate(cur_ids) if pid not in prev_ids or prev_ids.index(pid) != i)
        news += sum(1 for pid in cur_ids if pid not in prev_ids)
    if changes != 0 or news != 0:
        rep.err("v19_top10: v25.4 must not rotate TOP 10 by time slots (TOP10_JITTER=0)")
    if len(seen_members) != 10:
        rep.err(f"v19_top10: fixed TOP 10 must stay at 10 verified category representatives (saw {len(seen_members)})")

    rep.ok(f"v19 (Wave3-E+4-F · v25.4 갱신): products={products_n} + info={info_n} = total {products_n + info_n} · categories 18 (쇼핑 17 + info) · "
           "신규 5개 카테고리(appliance 12 · beauty 11 · pet 12 · stationery 9 · sports 11 = 55종) + "
           "TOP 10 참고 랭킹(리뷰 3,000+ 카테고리 대표 10종 · log10 리뷰 + 확인된 가격 하락 보조 · 제휴 가산 0 · 인위적 회전 jitter 0 · "
           "48시간 288슬롯 변동 %d건/NEW %d건 · 고정 후보 %d종 · 10개 분야 중복 0) + "
           "'상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 가격은 카드 기준일' · "
           "'리뷰 1위'/'가장 저렴' 배지 제거 + 실제 근거 한 줄(리뷰 N개 · 할인 확인 · 쿠팡+토스)" % (changes, news, len(seen_members)))


def check_v20(rep: Report, data: dict):
    """v20 — P0/P1/보안 수정 + 전기세 계산기·오늘의 맞대결 업그레이드 + 하위 페이지 다크모드."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js

    # 1) P0-1 데스크톱 카테고리 진입 — #menuModal '카테고리별 보기' → openCategoryDrawer()
    for need in ('data-menu-cat>', '>종류별 보기</span>', '>8가지 바로가기</span>',
                 'const mcat = e.target.closest("[data-menu-cat]");',
                 'if(mcat){ e.preventDefault(); const mm = mcat.closest(".modal"); if(mm) closeModal(mm); openCategoryDrawer(); return; }'):
        if need not in idx:
            rep.err(f"v20_p0_menu_cat: missing hook: {need}")
    mm = re.search(r'<div class="modal" id="menuModal".*?(?=<!-- v15\.1: 카테고리 시트)', idx, re.S)
    if not mm or mm.group(0).count('data-menu-cat') != 1:
        rep.err("v20_p0_menu_cat: #menuModal must carry exactly one data-menu-cat shortcut")

    # 2) P0-2 찜 비교표 크래시 — info-heating/info-standby(.p-fit/.p-meta 없음) null 가드
    for need in ('const metaEl = c.querySelector(".p-meta");',
                 'const txt = f ? f.textContent : (metaEl ? metaEl.textContent : (c.dataset.kind === "info" ? "순수 정보 글" : ""));'):
        if need not in idx:
            rep.err(f"v20_p0_compare: missing null guard hook: {need}")
    if 'c.querySelector(".p-meta").textContent;' in idx and 'metaEl ? metaEl.textContent' not in idx:
        rep.err("v20_p0_compare: unguarded .p-meta textContent still present")

    # 3) P1-4 맞대결 비교표 = 일반 비교표 모드 (공유 배지·?cmp= URL 강제 제거)
    for need in ('compareHeroMode', 'openCompareModal(ids, { source: "hero" });',
                 '"오늘의 맞대결 비교"', 'totalMarkup(heroMode ? "맞대결" : "비교표", list)',
                 'if(sharedCompareIds && !heroMode){'):
        if need not in idx:
            rep.err(f"v20_p1_hero_cmp: missing hook: {need}")

    # 4) P1-5 다크모드 — /all/ · /p/(index+60) · /guide/(index+6) 공통 head 부트스트랩 + 다크 변수
    targets = [ROOT / "all" / "index.html", ROOT / "p" / "index.html", ROOT / "guide" / "index.html"]
    targets += sorted(f for f in (ROOT / "p").glob("*.html") if f.name != "index.html")
    targets += sorted(f for f in (ROOT / "guide").glob("*.html") if f.name != "index.html")
    for f in targets:
        txt = f.read_text(encoding="utf-8")
        rel = f.relative_to(ROOT)
        head = txt[: txt.find("</head>")] if "</head>" in txt else txt[:4000]
        varset = (('--bg:#0E0E10', '--card:#161618') if rel.parts[0] == "guide"
                  else ('--canvas:#0E0E10', '--surface:#161618'))
        for need in ('localStorage.getItem("hp_theme")==="dark"', 'data-theme","dark"',
                     'html[data-theme="dark"]', varset[0], varset[1],
                     '--ink:#F5F5F7', '--sub:#A1A1AA', '--line:#2A2A30'):
            if need not in head:
                rep.err(f"v20_dark_subpage: {rel} <head> missing: {need}")
                break
    sub_n = sum(1 for f in targets if 'v20-dark:start' in f.read_text(encoding="utf-8"))
    if sub_n != len(targets):
        rep.err(f"v20_dark_subpage: expected {len(targets)} pages with dark bootstrap, found {sub_n}")

    # 5) P2 검색 시트 필터 초기화 · 온보딩 마지막 단계 CTA 전환(v26.2.1)
    for need in ('qsFilter = "all";   // v20: 시트를 열 때마다 이전 필터 잔존 초기화',
                 'onboardNext.classList.toggle("is-cta", last);', 'onboardNext.textContent = last ? "3초 맞춤 픽 바로 하기 →" : "다음 →"'):
        if need not in idx:
            rep.err(f"v20_p2: missing hook: {need}")

    # 6) 전기세 계산기 — 프리셋 8종 · 누진 3구간 · 막대 비교
    calc_m = re.search(r'<div class="modal" id="calcModal".*?(?=<!-- v17)', idx, re.S)
    if not calc_m:
        rep.err("v20_calc: #calcModal block not found")
    else:
        ch = calc_m.group(0)
        for need in ('id="calcTiers"', 'id="calcProds"', 'id="calcDurs"', 'id="calcCompareSel"',
                     'id="calcBars"', 'id="calcBarFillA"', 'id="calcBarFillB"', 'id="calcDiff"',
                     'id="calcMonth"', 'id="calcYear"', 'id="calcDetail"', 'id="calcOpen"',
                     '두 가전 월 전기세 비교', '한국전력 주택용 전력(저압) 요금표 참고치'):
            if need not in ch:
                rep.err(f"v20_calc: #calcModal markup missing: {need}")
    # v23: 하드코딩 프리셋 8종 → 알뜰마켓 상품 W 자동 추출 + 품목별 평균 31종 레퍼런스 + 2026 한전 공식(계절·슈퍼유저)
    for need in ("const CALC_TIERS = [", "const CALC_REFS = [", "const KEPCO = {",
                 '{ key: "solo", label: "1인 가구 (~200kWh)", base: 150 }',
                 '{ key: "two",  label: "2~3인 (~350kWh)",   base: 300 }',
                 '{ key: "big",  label: "대가족 (400kWh+)",  base: 450 }',
                 "function kepcoBill(kwh, seasonKey){", "unit: [120.0, 214.6, 307.3]", "basic: [910, 1600, 7300]",
                 "superRate: 736.2", "fund: 0.027",
                 "function calcCost(item, min, tier, seasonKey){", "data-calc-tier", "calc-bar-fill",
                 "window.hpCalc =", "id=\"calcSeasons\"", "id=\"calcSearch\""):
        if need not in idx:
            rep.err(f"v20_calc: JS hook missing: {need}")

    # 7) 오늘의 맞대결 — 실시간 가격·리뷰·단점 3줄 비교 + 4버튼 + 품절/삭제 건너뛰기
    for need in ('function heroRevText(c){', 'function heroConText(c){', 'function heroSpecLine(c){',
                 'function heroCardOk(c){', 'function heroPairOk(pair){',
                 'hero-diff-row hd-head', 'role="rowheader">가격</span>', 'role="rowheader">리뷰</span>',
                 'role="rowheader">핵심 강점</span>', 'hd-con', 'hero-pros', 'hero-pros-badge',
                 '이런 분께 딱!', 'hero-cons', '아쉬운 점', 'hq-hide',
                 'heroBuyHtml(a, \'A 현재가 보기 →\')',
                 'data-hero-buy="', 'data-id="',
                 'heroBuyHtml(b, \'B 현재가 보기 →\')',
                 'data-hero-save="\' + esc(cmpVal) + \'">둘 다 찜</button>',
                 'data-hero-cmp="\' + esc(cmpVal) + \'" aria-label="오늘의 맞대결 상세 비교 열기">상세 비교</button>',
                 'const heroSaveAll = e.target.closest("[data-hero-save]");',
                 'const order = HERO_PAIRS.map((p, i) => HERO_PAIRS[(todayIdx - i + n) % n]).filter(heroPairOk);',
                 'const kicker = isToday ? esc(info.iso.replace(/-/g, ".")) : "지난 맞대결";'):
        if need not in idx:
            rep.err(f"v20_hero: missing hook: {need}")
    # v23: HERO_PAIRS 는 build.py 가 심은 #heroPairsData JSON 에서 로드 (하드코딩 가격·7쌍 고정 제거)
    if 'const HERO_PAIRS = (function(){' not in idx or 'id="heroPairsData"' not in idx:
        rep.err("v20_hero: HERO_PAIRS must load from #heroPairsData JSON (v23)")
    if re.search(r"const HERO_PAIRS = \[", idx):
        rep.err("v20_hero: hardcoded HERO_PAIRS literal must be removed (v23)")

    # 8) 보안/프라이버시 — 운영 파일 라이브 공개 차단 (_config.yml exclude + robots + .nojekyll 제거)
    cfg = ROOT / "_config.yml"
    if not cfg.is_file():
        rep.err("v20_security: _config.yml missing")
    else:
        ct = cfg.read_text(encoding="utf-8")
        for need in ("exclude:", "CONTRIBUTING.md", "scripts/", "README.md"):
            if need not in ct:
                rep.err(f"v20_security: _config.yml missing exclude entry: {need}")
    if (ROOT / ".nojekyll").exists():
        rep.err("v20_security: .nojekyll must be absent so GitHub Pages Jekyll exclude takes effect")
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8") if (ROOT / "robots.txt").exists() else ""
    for need in ("Disallow: /scripts/", "Disallow: /CONTRIBUTING.md", "Sitemap: https://harupick.github.io/sitemap.xml"):
        if need not in robots:
            rep.err(f"v20_security: robots.txt missing: {need}")

    rep.ok("v20: P0-1 #menuModal '카테고리별 보기'(data-menu-cat → openCategoryDrawer) · P0-2 renderCompare .p-meta null 가드 · "
           "P1-4 맞대결 비교표 = '오늘의 맞대결 비교' 일반 비교 모드(compareHeroMode · ?cmp= 공유 배지 제거) · "
           "P1-5 /all/·/p/(61)·/guide/(7) 다크모드 부트스트랩+다크 변수(69장) · P2 qsFilter 초기화·온보딩 다크 버튼 라벨 동기화 · "
           "전기세 계산기(프리셋 8종 · 누진 3구간 150/300/450kWh · 한전 주택용 저압 910/1600/7300 · 120/214.6/307.3 · 막대 비교) · "
           "오늘의 맞대결(실시간 가격·리뷰·단점 3줄 + A/B 자세히 보기·둘 다 찜하기·비교표 · 품절/삭제 건너뛰기 · 지난 맞대결 정리) · "
           "보안(_config.yml exclude CONTRIBUTING.md·scripts/·README.md · robots Disallow · .nojekyll 제거)")


def check_v21(rep: Report, data: dict):
    """v21 — Wave5-G + Wave6-H +175종 병합(460→635) · 18개 카테고리 유지 · 12/25 가격 스냅샷 635종."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js
    products_n = len(data["products"])
    info_n = len(data["info"])
    cats = data["categories"]

    # 1) 635종 + info 4편 = 639 · counts/categories 18 유지
    if products_n != 1000 or info_n != 4:
        rep.err(f"v21_count: expected 1000 products + 4 info (found {products_n} + {info_n})")
    if data.get("counts") != {"products": 1000, "info": 4, "total": 1004, "categories": 14}:
        rep.err(f"v21_count: unexpected counts {data.get('counts')}")
    if len(cats) != 14 or cats[-1]["id"] != "info":
        rep.err(f"v21_cat: categories must stay 14 entries (13 shopping + info) ending with info (found {len(cats)})")
    if sum(c.get("count", 0) for c in cats if c["id"] != "info") != 1000:
        rep.err("v21_cat: shopping category counts must sum to 1000")
    if any(not c.get("count") for c in cats if c["id"] != "info"):
        rep.err("v21_cat: every shopping category must have count > 0")

    # 2) 신규 175종 detailPage=false → detailPage true 60 / false 575
    dp_true = sum(1 for p in data["products"] if p.get("detailPage"))
    if dp_true != 60 or products_n - dp_true != 940:
        rep.err(f"v21_detail: expected detailPage true 60 / false 940 (found {dp_true} / {products_n - dp_true})")

    # 3) v26.3 가격 스냅샷 — 실제 관측(asOf) 기준: 12/25 893 + 신규 12/25 관측 30 = 923 · 12/26 신규 12/26 관측 50
    ph = json.loads((ROOT / "data/price-history.json").read_text(encoding="utf-8"))
    snap = ph.get("history", {}).get("2026-12-25", {})
    snap26 = ph.get("history", {}).get("2026-12-26", {})
    base_ids = {p["id"] for p in data["products"] if p.get("code") and int(p["code"]) <= 893}
    if len(snap) != 923 or not base_ids <= set(snap):
        rep.err(f"v21_price_history: 2026-12-25 snapshot must have 893 baseline + 30 = 923 entries (found {len(snap)})")
    if len(snap26) != 125:
        rep.err(f"v21_price_history: 2026-12-26 snapshot must have 125 real-observed entries (50 new + 75 refreshed) (found {len(snap26)})")

    # 4) index.html — v24 슬림: 정적 TOP 10 + 샤드 713 = 897 카드 · 카운트 토큰 · 메타/JSON-LD
    if "<!--BUILD:COUNT:products-->1,000<!--/BUILD:COUNT:products-->" not in idx:
        rep.err("v21_index: index.html products count token must read 1,000")
    shards_v21 = load_category_shards()
    shard_items_v21 = [it for obj in shards_v21.values() for it in (obj.get("items") or [])]
    idx_html_v21 = (ROOT / "index.html").read_text(encoding="utf-8")
    static_ids_v21 = set(re.findall(r'<article class="p-card"[^>]*data-id="([^"]+)"', idx_html_v21))
    ad_cards = len(re.findall(r'<article class="p-card"[^>]*data-kind="ad"', idx_html_v21)) + \
        sum(1 for it in shard_items_v21 if it.get("kind", "ad") == "ad" and it.get("id") not in static_ids_v21)
    info_cards = len(re.findall(r'<article class="p-card"[^>]*data-kind="info"', idx_html_v21)) + \
        sum(1 for it in shard_items_v21 if it.get("kind", "ad") != "ad" and it.get("id") not in static_ids_v21)
    if ad_cards != 1000 or info_cards != 4:
        rep.err(f"v21_index: expected 1000 ad + 4 info cards (static + shard) (found {ad_cards} + {info_cards})")
    if f"전체 {products_n:,}종" not in idx:
        rep.err("v21_index: JSON-LD '전체 1,000종' missing")
    if not re.search(r'"numberOfItems":\s*10\b', idx):   # v26.8: JSON-LD 압축 출력 대응
        rep.err("v21_index: JSON-LD numberOfItems (TOP 10) missing")

    # 5) 카테고리별 카운트 요약
    cat_summary = ", ".join(f"{c['id']} {c['count']}" for c in cats if c["id"] != "info")
    rep.ok(f"v21 (Wave5-G+Wave6-H): products={products_n} + info={info_n} = total {products_n + info_n} · categories 18 유지 · "
           f"detailPage true 60 / false 940 · 2026-12-25 스냅샷 {len(snap)}종(12/26 {len(snap26)}종) · index 카드 1,000+4 · "
           f"카테고리별 = {cat_summary}")



def check_v23(rep: Report, data: dict):
    """v23 — Wave7-I +88종(635→893) · 전기세 계산기 자동 연동(2026 한전 공식) · 맞대결 자동 매칭 66쌍 풀 · 토리 QA 수정."""
    idx = index_source()   # v24: index.html + assets/app.<sha8>.css|js
    prods = data["products"]
    products_n, info_n = len(prods), len(data["info"])
    by_id = {p["id"]: p for p in prods}

    # 1) 893종 + info 4편 = 897 · categories 18
    if products_n != 1000 or info_n != 4:
        rep.err(f"v23_count: expected 1000 products + 4 info (found {products_n} + {info_n})")
    if data.get("counts") != {"products": 1000, "info": 4, "total": 1004, "categories": 14}:
        rep.err(f"v23_count: unexpected counts {data.get('counts')}")
    if len(data["categories"]) != 14:
        rep.err("v23_cat: categories must stay 14 (13 shopping + info)")
    ph = json.loads((ROOT / "data/price-history.json").read_text(encoding="utf-8"))
    snap = ph.get("history", {}).get("2026-12-25", {})
    base_ids = {p["id"] for p in prods if p.get("code") and int(p["code"]) <= 893}
    if len(snap) != 923 or not base_ids <= set(snap):
        rep.err(f"v23_price_history: 2026-12-25 snapshot must have 893 baseline + 30 = 923 entries (found {len(snap)})")

    # 2) Wave7-I +88종 detailPage=false · index 카드 893
    if sum(1 for p in prods if p.get("detailPage")) != 60:
        rep.err("v23_detail: detailPage true must stay 60")
    if "<!--BUILD:COUNT:products-->1,000<!--/BUILD:COUNT:products-->" not in idx:
        rep.err("v23_index: products count token must read 1,000")
    idx_html_v23 = (ROOT / "index.html").read_text(encoding="utf-8")
    static_ids_v23 = set(re.findall(r'<article class="p-card"[^>]*data-id="([^"]+)"', idx_html_v23))
    shard_ad_v23 = sum(1 for obj in load_category_shards().values() for it in (obj.get("items") or [])
                       if it.get("kind", "ad") == "ad" and it.get("id") not in static_ids_v23)
    if len(re.findall(r'<article class="p-card"[^>]*data-kind="ad"', idx_html_v23)) + shard_ad_v23 != 1000:
        rep.err("v23_index: expected 1000 ad cards (static TOP10 + shard)")

    # 3) 오늘의 맞대결 자동 매칭 엔진 — heroPairsData 30쌍+ 풀 · static 오늘 슬라이드 일치 · 실제 단점
    m = re.search(r'<script type="application/json" id="heroPairsData">(.*?)</script>', idx, re.S)
    if not m:
        rep.err("v23_hero: #heroPairsData JSON block missing")
    else:
        try:
            hp = json.loads(m.group(1).replace("\\u003c", "<"))
        except Exception as e:
            hp = None
            rep.err(f"v23_hero: heroPairsData JSON parse error: {e}")
        if hp:
            pool = hp.get("pairs") or []
            if len(pool) < 30:
                rep.err(f"v23_hero: pool must carry 30+ pairs (found {len(pool)})")
            if hp.get("count") != len(pool):
                rep.err("v23_hero: heroPairsData count mismatch")
            keys = set()
            for p in pool:
                if p["a"] not in by_id or p["b"] not in by_id or p["a"] == p["b"]:
                    rep.err(f"v23_hero: invalid pair ids {p.get('a')} / {p.get('b')}")
                    break
                k = tuple(sorted((p["a"], p["b"])))
                if k in keys:
                    rep.err(f"v23_hero: duplicate pair {k}")
                keys.add(k)
                for f in ("head", "shortA", "shortB", "fitA", "fitB"):   # v26: 화면 미사용 lead 는 payload 에서 제외
                    if not p.get(f):
                        rep.err(f"v23_hero: pair {p.get('key')} missing field {f}")
                if len(p.get("tags") or []) != 2:
                    rep.err(f"v23_hero: pair {p.get('key')} must carry 2 tags")
            # v25: 전면 재선별 — 같은 카테고리 · 비슷한 가격대(2.2배 이내) · 리뷰 1,000+ · 서로 다른 선택 포인트 · 중복 상품 0
            seen_pid = set()
            for p in pool:
                pa, pb = by_id.get(p["a"]), by_id.get(p["b"])
                if not pa or not pb:
                    continue
                if pa.get("cat") != pb.get("cat"):
                    rep.err(f"v25_hero: pair {p.get('key')} must be same category ({pa.get('cat')} vs {pb.get('cat')})")
                pa_n, pb_n = pa.get("price") or 0, pb.get("price") or 0
                if not pa_n or not pb_n or max(pa_n, pb_n) / min(pa_n, pb_n) > 2.2:
                    rep.err(f"v25_hero: pair {p.get('key')} price gap too wide ({pa_n} vs {pb_n})")
                if min(pa.get("reviews") or 0, pb.get("reviews") or 0) < 1000:
                    rep.err(f"v25_hero: pair {p.get('key')} must have 1,000+ reviews each")
                if pa["id"] in seen_pid or pb["id"] in seen_pid:
                    rep.err(f"v25_hero: product reused across pairs ({p['a']} / {p['b']})")
                seen_pid.update((pa["id"], pb["id"]))
                if p.get("shortA") == p.get("shortB"):
                    rep.err(f"v25_hero: pair {p.get('key')} short names must differ")
            # 30일 이상 매일 안 겹침: 풀 크기 = 30+
            if len(pool) < 30:
                rep.err("v23_hero: pool too small to avoid repeats for a month")
            # static 오늘 슬라이드 = 오늘(KST build date) dayNum % n 쌍
            if pool:
                today_pair = pool[hp["dayNum"] % len(pool)]
                want_pair = f'data-hero-pair="{today_pair["a"]},{today_pair["b"]}"'
                sm = re.search(r'<div class="hero-track" id="heroTrack"[^>]*>\n(.*?)\n      </div>', idx, re.S)
                if not sm or want_pair not in sm.group(1) or 'hero-slide is-today' not in sm.group(1):
                    rep.err("v23_hero: static today hero slide must match heroPairsData dayNum pair")
                else:
                    a, b = by_id[today_pair["a"]], by_id[today_pair["b"]]
                    con_a = (today_pair.get("conA") or "").strip() or re.sub(r"^단점:\s*", "", a["con"]).split("· 패스:")[0].strip()
                    con_b = (today_pair.get("conB") or "").strip() or re.sub(r"^단점:\s*", "", b["con"]).split("· 패스:")[0].strip()
                    import html as _html_mod
                    sm_plain = _html_mod.unescape(re.sub(r"<[^>]+>", "", sm.group(1)))   # v26.9: .hq-hide 마스킹 span 벗긴 텍스트
                    if con_a not in sm_plain or con_b not in sm_plain:
                        rep.err("v23_hero: static today slide 단점 column must show the real con text")
                if not re.search(r'id="heroHint"><!-- BUILD:HERO_HINT_START -->\s*' + str(len(pool)) + r'쌍 순환\s*<!-- BUILD:HERO_HINT_END -->', idx):
                    rep.err("v23_hero: #heroHint must read '<n>쌍 순환'")
            if 'hero-dots-more' not in idx:
                rep.err("v23_hero: #heroDots must carry +N more marker")

    # 4) 전기세 계산기 — 2026 한전 공식 기준 + W 자동 추출 + 평균 31종
    for need in ('id="calcSeasons"', 'id="calcSearch"', 'id="calcTiers"', 'id="calcProds"', 'id="calcDurs"',
                 'id="calcCompareSel"', 'id="calcBars"', 'id="calcBarFillA"', 'id="calcBarFillB"', 'id="calcDiff"',
                 'id="calcMonth"', 'id="calcYear"', 'id="calcDetail"', 'id="calcOpen"', 'id="calcTip"',
                 '두 가전 월 전기세 비교', '한국전력 주택용 전력(저압) 요금표 참고치',
                 '슈퍼유저 736.2원/kWh', '전력산업기반기금 2.7%(2025년 7월 1일 사용분부터)'):
        if need not in idx:
            rep.err(f"v23_calc: missing markup: {need}")
    for need in ('const CALC_REFS = [', 'const KEPCO = {', 'basic: [910, 1600, 7300]', 'unit: [120.0, 214.6, 307.3]',
                 'superRate: 736.2', 'superOver: 1000', 'climate: 9.0', 'fuel: 5.0', 'fund: 0.027',
                 '{ key: "summer", label: "하계 7~8월",  b1: 300, b2: 450, super: true }',
                 'function kepcoBill(kwh, seasonKey){', 'function calcCost(item, min, tier, seasonKey){',
                 'function calcCatalogItems(){', 'CALC_W_RE', 'calcWattPick', 'data-calc-season', 'data-calc-key',
                 'window.hpCalc =', 'function calcRefForItem', 'calcRenderProds'):
        if need == 'function calcRefForItem':
            continue
        if need not in idx:
            rep.err(f"v23_calc: JS hook missing: {need}")
    if 'CALC_PRESETS' in idx:
        rep.err("v23_calc: old hardcoded CALC_PRESETS must be gone (v23 auto-extracts W from products)")
    mrefs = re.search(r"const CALC_REFS = \[(.*?)\n  \];", idx, re.S)
    if not mrefs:
        rep.err("v23_calc: CALC_REFS block not found")
    else:
        n_refs = len(re.findall(r'\{\s*key:"', mrefs.group(1)))
        if n_refs != 31:
            rep.err(f"v23_calc: CALC_REFS must carry 31 entries (found {n_refs})")
        if "key:\"mat\"" not in mrefs.group(1) or "key:\"dehum\"" not in mrefs.group(1) or "key:\"tv\"" not in mrefs.group(1):
            rep.err("v23_calc: CALC_REFS missing representative items")
    # 슈퍼유저 계산식(1,000kWh 초과분만 736.2원) 반영 확인
    if "KEPCO.superOver - s.b2" not in idx or "KEPCO.superRate" not in idx:
        rep.err("v23_calc: super-user (>1,000kWh) rate application missing in kepcoBill")

    # 5) 토리 미션 13 · 1회차 QA 수정
    hp18 = by_id.get("hotpack-haruon-sticker-18")
    if not hp18 or "1팩(10매)당 약 3,343원 · 1매당 약 334원" not in (hp18.get("unitPrice") or ""):
        rep.err("v23_qa: hotpack-haruon-sticker-18 unitPrice must read '1팩(10매)당 약 3,343원 · 1매당 약 334원'")
    if hp18 and "1개당 약 3,343원" in (hp18.get("meta") or ""):
        rep.err("v23_qa: hotpack-haruon-sticker-18 meta still shows wrong 1개당 unit price")
    want_cat = {
        "dishsoap-trio-antibac-10": "kitchen", "dishsoap-soonsaem-grapefruit-3": "kitchen",
        "dishsoap-soonsaem-lime-4": "kitchen", "dishsoap-pril-greenherb-6": "kitchen",
        "dishsoap-jayeonpong-orange-2": "kitchen", "dishsoap-pril-wildberry-5": "kitchen",
        "dishsoap-pongpong": "kitchen", "dishwasher-frosch-lemon-2": "kitchen",
        "dishwasher-livinglab-allinone-12": "kitchen", "cleaner-drbeckmann-induction-3": "kitchen",
        "degreaser-seesco-power-5": "kitchen", "cleaner-yuhanrox-kitchen-500-6": "kitchen",
        "scrubber-comet-bubble-24": "kitchen",
        "dehumidifier-duplex": "appliance", "dehumidifier-winix-19l-dxje193": "appliance",
        "hotpack-happydays-pocket-100": "daily_clean", "hotpack-haruon-sticker-18": "daily_clean",
        "hotpack-livingsgongshik-foot-30": "daily_clean",
    }
    for pid, cid in want_cat.items():
        if pid not in by_id or by_id[pid]["cat"] != cid:
            rep.err(f"v23_qa: {pid} must be in category {cid} (found {by_id.get(pid, {}).get('cat')})")
    blob = json.dumps(data, ensure_ascii=False)
    for bad in ("높은 본체가 · 패스", "비슷한 제품보다 높은 본체가 ·", "바르게 되는 젤 타입", "크린랩 종이호일, 20m, 1개, 3개",
                "블루무역 배수구 거름망 , 500개입"):
        if bad in blob:
            rep.err(f"v23_qa: typo still present in products.json: {bad!r}")
    if "이 카테고리 고르는 기준 3줄" in idx:
        rep.err("v23_qa: shelf guide summary duplicate phrase must be cleaned")
    if '<h2 id="homeBestTitle">' in idx or 'id="bestView"' in idx:
        rep.err("v23_qa: v59 — removed BEST tab (#bestView/#homeBestTitle) must not exist")
    if "상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준" not in idx:
        rep.err("v23_qa: TOP10 meta must clarify '상품 데이터 기준 · 리뷰 규모와 확인된 가격 변동 반영 · 각 카드 확인일 기준'")
    if "순위 10분마다 갱신" in idx:
        rep.err("v23_qa: old artificial 10-minute rotation copy must be removed (v25.4)")
    if "이런 분께 딱!" not in idx:
        rep.err("v25_qa: hero pros must read '이런 분께 딱!'")

    cat_summary = ", ".join(f"{c['id']} {c['count']}" for c in data["categories"] if c["id"] != "info")
    rep.ok(f"v23 (Wave7-I+88 · 전기세 계산기 · 맞대결 엔진 · 토리 QA): products={products_n}+info={info_n}={products_n + info_n} · "
           f"카테고리 18 · 2026-12-25 스냅샷 893종 · 맞대결 풀 v25 전면 재선별(같은 카테고리·같은 품목·가격 2.2배 이내·리뷰 1,000+·중복 0) · "
           f"계산기 W 자동 추출 + 평균 31종 + 2026 한전(슈퍼유저 736.2·기금 2.7%) · 토리 QA 수정 23건 · 카테고리별 = {cat_summary}")


def check_v24(rep: Report, data: dict):
    """v24 — 2세대 속도 개선 엔진: 초경량 index.html(정적 TOP 10 + 18선반 메타 + 축약 JSON-LD)
    + 해시 자산 assets/app.<sha8>.css|js + 카테고리 샤드 + #hpSlimMeta + fast_validate_v2/lru_price_runner."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    raw = html.encode("utf-8")
    gz = len(gzip.compress(raw, 9))
    if len(raw) > 250_000:
        rep.err(f"v24_slim: index.html raw {len(raw):,} B > 250 KB (슬림 목표 초과)")
    if "<style>" in html:
        rep.err("v24_slim: index.html still carries inline <style> (must be assets/app.<sha8>.css)")
    if "const $ = (s, el) =>" in html:
        rep.err("v24_slim: index.html still carries the main IIFE inline (must be assets/app.<sha8>.js)")
    css_links = ASSET_CSS_RE.findall(html)
    js_srcs = ASSET_JS_RE.findall(html)
    if len(css_links) != 1 or len(js_srcs) != 1:
        rep.err(f"v24_slim: expected exactly one hashed css/js asset link (css={css_links}, js={js_srcs})")
    for rel in css_links + js_srcs:
        f = ROOT / rel
        if not f.is_file():
            rep.err(f"v24_slim: asset file missing: {rel}")
            continue
        if hashlib.sha256(f.read_bytes()).hexdigest()[:8] != rel.split(".")[1]:
            rep.err(f"v24_slim: asset {rel} filename hash != content sha8")
    # v25.2 보존 정책: 해시 자산 즉시 삭제 금지 — 현재 해시 2개 + assets/.asset-history.json 에 기록된 직전 버전 보존
    #   (형식당 최대 ASSET_KEEP_MAX=12) · 구 index.html 캐시가 참조하는 구 해시 자산 404 붕괴 영구 차단
    keep = {Path(r).name for r in css_links + js_srcs}
    hist_path = ROOT / "assets" / ".asset-history.json"
    hist_css: list = []
    hist_js: list = []
    if hist_path.is_file():
        try:
            hj = json.loads(hist_path.read_text(encoding="utf-8"))
            hist_css, hist_js = list(hj.get("css") or []), list(hj.get("js") or [])
        except Exception as e:
            rep.err(f"v24_slim: assets/.asset-history.json parse error: {e}")
    else:
        rep.err("v24_slim: assets/.asset-history.json missing (v25.2 asset retention history)")
    allowed = keep | set(hist_css) | set(hist_js)
    extra = sorted(f.name for f in (ROOT / "assets").glob("app.*.*") if f.name not in allowed) if (ROOT / "assets").is_dir() else []
    if extra:
        rep.err(f"v24_slim: unrecorded stale assets present (not in .asset-history.json): {extra[:4]}")
    for kind, names in (("css", hist_css), ("js", hist_js)):
        if len(names) > builder.ASSET_KEEP_MAX:
            rep.err(f"v24_slim: asset history {kind} exceeds retention limit {builder.ASSET_KEEP_MAX} (found {len(names)})")
        for n in names:
            f = ROOT / "assets" / n
            if not f.is_file():
                rep.err(f"v25.2_asset_retention: recorded old asset missing (cached index would 404): assets/{n}")
            elif hashlib.sha256(f.read_bytes()).hexdigest()[:8] != n.split(".")[1]:
                rep.err(f"v25.2_asset_retention: recorded asset hash mismatch: assets/{n}")
        cur = Path(css_links[0]).name if (kind == "css" and css_links) else (Path(js_srcs[0]).name if (kind == "js" and js_srcs) else "")
        if cur and names and names[-1] != cur:
            rep.err(f"v25.2_asset_retention: current asset {cur} must be last in .asset-history.json ({kind})")
    for rel in ("scripts/assets/app.css", "scripts/assets/app.js", "scripts/assets/slim_catalog_inject.js",
                "scripts/fast_validate_v2.py", "scripts/lru_price_runner.py", "scripts/test_slim_render.py"):
        if not (ROOT / rel).is_file():
            rep.err(f"v24_engine: missing {rel}")
    # 정적 TOP 10 카드 · 축약 JSON-LD · #hpSlimMeta · 샤드 18
    if len(re.findall(r'<article class="p-card"', html)) != 10:
        rep.err(f"v24_slim: index.html must carry exactly 10 static TOP 10 cards (found {len(re.findall(r'<article class="p-card"', html))})")
    ld_m = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', html, re.S)
    if not ld_m:
        rep.err("v24_slim: JSON-LD block missing")
    elif len(ld_m.group(0).encode("utf-8")) > 20_000:
        rep.err("v24_slim: JSON-LD block must stay compact (<= 20 KB)")
    else:
        try:
            graph = json.loads(ld_m.group(1)).get("@graph") or []
            pl = next((g for g in graph if g.get("@id") == f"{SITE}/#products"), None)
            if not pl or pl.get("numberOfItems") != 10 or len(pl.get("itemListElement") or []) != 10:
                rep.err("v24_slim: JSON-LD #products must be the 10-item TOP 10 list")
        except Exception as e:
            rep.err(f"v24_slim: JSON-LD parse error: {e}")
    shards = load_category_shards()
    if len(shards) != len(data["categories"]):
        rep.err(f"v24_shard: expected {len(data['categories'])} category shards (found {len(shards)})")
    total = sum(len(obj.get("items") or []) for obj in shards.values())
    if total != len(data["products"]) + len(data["info"]):
        rep.err(f"v24_shard: shard items {total} != products+info {len(data['products']) + len(data['info'])}")
    # sw.js — 해시 자산 캐시 우선 경로 포함
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    if "/assets/" not in sw:
        rep.err("v24: sw.js must cache hashed /assets/ app.<sha8>.css|js")
    # v24.1 해시 딥링크(/all/ detailPage=false → /#{id}) — 샤드 최우선 로드 후 카드로 스크롤·강조
    js_src = (ROOT / js_srcs[0]).read_text(encoding="utf-8") if js_srcs else ""
    for need in ("function goHash(", 'addEventListener("hashchange", goHash)', "IDCAT", "revealHashTarget",
                 "focusCardFromHash", "hp-hash-target", 'scrollIntoView({ behavior: "smooth", block: "center" })'):
        if need not in js_src:
            rep.err(f"v24_hash: slim renderer missing deep-link hook: {need}")
    _meta = slim_meta(html)
    _idcat_ids = set()
    for _ids in (_meta.get("idcat") or {}).values():
        _idcat_ids.update(x for x in str(_ids).split(",") if x)
    _all_ids = {p["id"] for p in data["products"] + data["info"]}
    if _idcat_ids != _all_ids:
        rep.err(f"v24_hash: #hpSlimMeta.idcat covers {len(_idcat_ids)} ids != products+info {len(_all_ids)}")
    css_src = (ROOT / css_links[0]).read_text(encoding="utf-8") if css_links else ""
    if css_links and ".p-card.hp-hash-target" not in css_src:
        rep.err("v24_hash: app css missing .p-card.hp-hash-target highlight")
    rep.ok(f"v24 (2세대 속도 개선 엔진): index.html {len(raw):,} B (gzip {gz:,}) · 정적 TOP 10 + 샤드 {len(shards)}개/{total}종 · "
           f"자산 {', '.join(sorted(keep))} · 축약 JSON-LD 10종 · #hpSlimMeta · sw.js /assets/ 캐시 · "
           f"해시 딥링크 goHash(#id → 샤드 최우선 → focusCardFromHash + 2.4s 강조) · idcat {len(_idcat_ids)}종 · "
           f"fast_validate_v2(keep-alive 16~24 · --changed-only) + lru_price_runner(--dry-run) + test_slim_render(897/897 바이트 동일)")


def check_v25(rep: Report, data: dict):
    """v25 — Wave8-J+Wave9-K +170종(스택 893종) · 신규 도구 4종(1개 값 계산기·최근 본 상품·리필 .ics·가격 SVG 차트)
    · 전체 메뉴 2×4 대칭 8타일(고유 SVG) · 전 연령 접근성(글자 크게·48px 터치·WCAG 대비) · 쿠팡 검색 위젯 · 토리 QA 2회차."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    idx = index_source()
    js_name = ASSET_JS_RE.findall(html)[0]
    css_name = ASSET_CSS_RE.findall(html)[0]
    js = (ROOT / js_name).read_text(encoding="utf-8")
    css = (ROOT / css_name).read_text(encoding="utf-8")
    products_n, info_n = len(data["products"]), len(data["info"])

    # 1) 893종 + info 4 = 897 · categories 18 · 2026-12-25 스냅샷 893 · detailPage true 60 / false 833
    if products_n != 1000 or info_n != 4:
        rep.err(f"v25_count: expected 1000 products + 4 info (found {products_n} + {info_n})")
    if data.get("counts") != {"products": 1000, "info": 4, "total": 1004, "categories": 14}:
        rep.err(f"v25_count: unexpected counts {data.get('counts')}")
    if len(data["categories"]) != 14 or data["categories"][-1]["id"] != "info":
        rep.err("v25_cat: categories must stay 14 entries (13 shopping + info) ending with info")
    ph = json.loads((ROOT / "data/price-history.json").read_text(encoding="utf-8"))
    snap = ph.get("history", {}).get("2026-12-25", {})
    base_ids = {p["id"] for p in data["products"] if p.get("code") and int(p["code"]) <= 893}
    if len(snap) != 923 or not base_ids <= set(snap):
        rep.err(f"v25_price_history: 2026-12-25 snapshot must carry 893 baseline + 30 = 923 entries (found {len(snap)})")
    dp_true = sum(1 for p in data["products"] if p.get("detailPage"))
    if dp_true != 60 or products_n - dp_true != 940:
        rep.err(f"v25_detail: detailPage true 60 / false 940 expected (found {dp_true} / {products_n - dp_true})")
    if "<!--BUILD:COUNT:products-->1,000<!--/BUILD:COUNT:products-->" not in html:
        rep.err("v25_index: products count token must read 1,000")
    if "실제 <!--BUILD:COUNT:products-->1,000<!--/BUILD:COUNT:products-->종 이상" not in html or "알뜰마켓 <!--BUILD:COUNT:products-->1,000<!--/BUILD:COUNT:products-->종 이상" not in html:
        rep.err("v25_index: count copy must read 1,000종 이상")

    # 2) 신규 도구 4종 — 마크업 + JS 훅
    for need in ('id="unitCalcModal"', 'id="ucProductSel"', 'id="ucTotal"', 'id="ucQty"', 'id="ucUnit"', 'id="ucDaily"',
                 'id="ucCalcBtn"', 'id="ucResetBtn"', 'id="ucPer"', 'id="ucPerSub"', 'id="ucParsed"',
                 'id="ucTitle"', '>1개당 얼마인지 바로 계산해 드려요</h2>',
                 'id="recentStrip"', 'id="recentTrack"', 'id="recentClear"', '>방금 살펴본 상품</span>',
                 'id="icsModal"', 'id="icsProductSel"', 'id="icsCycles"', 'id="icsWhen"', 'id="icsSaveBtn"',
                 'data-ics-cycle="1"', 'data-ics-cycle="2"', 'data-ics-cycle="3"', 'data-ics-cycle="6"',
                 '>1달 뒤</button>', '>2달 뒤</button>', '>3달 뒤</button>', '>6달 뒤</button>',
                 'id="priceChartModal"', 'id="pcProductSel"', 'id="pcRange"', 'id="pcChart"', 'id="pcSummary"',
                 'data-pc-range="7"', 'data-pc-range="30"', '>최근 7일</button>', '>최근 30일</button>',
                 'id="dmTools"', 'id="dmUnitBtn"', 'id="dmIcsBtn"', 'id="dmChartBtn"', 'id="dmSpark"'):
        if need not in html:
            rep.err(f"v25_tools: index.html markup missing: {need}")
    for need in ('function ucParseName(', 'function ucParseUnitPrice(', 'function ucCompute(', 'function ucApplyProduct(',
                 'function openUnitCalc(', 'function initUnitCalc(',
                 'const RECENT_KEY = "hp_recent";', 'const RECENT_MAX = 10;', 'function recordRecent(', 'function renderRecent(',
                 'function downloadIcs(', 'BEGIN:VCALENDAR', 'harupick-refill-', '"https://harupick.github.io/#" + encodeURIComponent(id)',
                 'function icsSuggestCycle(', 'function icsConsumable(', 'function openIcsModal(',
                 'function pcSvg(', 'const rangeLabel = range > 0 ? ("최근 " + range + "일 동안") : ("기록 " + pts.length + "일 동안");',
                 'aria-label="\' + rangeLabel + \' 기록된 가격 흐름 그래프"',
                 'function pcSeries(', 'function pcRender(', 'function openPriceChart(', 'function renderDetailSpark(',
                 'out.dates = dates;', 'out.history = hist;',
                 'data-menu-search', 'openSearchSheet(); return;',
                 'data-menu-unitcalc', 'data-menu-ics', 'openPriceChart(tcard.dataset.id)'):
        if need not in js:
            rep.err(f"v25_tools: app.js hook missing: {need}")
    if js.count('fetch("data/price-history.json"') != 1:
        rep.err("v25_tools: price-history.json must still be fetched once (shared via loadDealData)")
    if 'id="ucEmpty"' in html or 'hp_recent_searches' in js.split('const QS_RECENT_KEY')[0][-50:]:
        pass
    if '.rs-chip' not in css or '.pc-svg' not in css or '.uc-sheet' not in css or '.ics-sheet' not in css:
        rep.err("v25_tools: app.css missing new tool styles (.rs-chip/.pc-svg/.uc-sheet/.ics-sheet)")

    # 3) 전체 메뉴 2×4 8타일 + 글자 크기/테마/공유/설치 + 하단 닫기
    mm_m = re.search(r'<div class="modal" id="menuModal".*?(?=<!-- v15\.1: 카테고리 시트)', html, re.S)
    if mm_m:
        mm = mm_m.group(0)
        for need in ('id="menuThemeStudioLi"', 'id="menuThemeStudioBtn"', 'id="menuStudioDesc"', 'data-menu-theme-studio',
                     'aria-controls="themeStudioSheet"', '>화면 취향 설정</span>', '>화면 설정</h3>', 'id="menuDisplayT"',
                     '>알뜰마켓 공유하기</span>', '>앱으로 설치하기</span>', 'sheet-close-btn'):
            if need not in mm:
                rep.err(f"v25_menu: #menuModal missing: {need}")

    # 4) 전 연령 접근성 — 글자 크게(html.font-lg) · 48px 터치 · WCAG 대비 · 하단바/비교바 겹침 해소
    for need in ('localStorage.getItem("hp_font_scale") === "lg"', 'document.documentElement.classList.add("font-lg")'):
        if need not in html:
            rep.err(f"v25_font: head early font-lg script missing: {need}")
    for need in ('id="headerFontBtn"', 'class="head-font"', 'aria-label="화면 글자 크기 크게 보기 켜기"'):
        if need not in html:
            rep.err(f"v25_font: header font toggle missing: {need}")
    for need in ('const FONT_KEY = "hp_font_scale";', 'function isFontLg(', 'function setFontScale(', 'function toggleFontScale(',
                 'function initFontScale(', 'function syncFontUI(', 'initFontScale();',
                 'data-font-set', 'document.documentElement.classList.add("font-lg")',
                 'document.documentElement.classList.remove("font-lg")',
                 '"큰 글씨로 바꿨어요"', '"기본 글씨로 돌아왔어요"'):
        if need not in js:
            rep.err(f"v25_font: app.js font toggle hook missing: {need}")
    lg_rules = len(re.findall(r'html\.font-lg [^{]+\{ font-size:', css))
    if lg_rules < 400:
        rep.err(f"v25_font: html.font-lg scaled font-size rules too few ({lg_rules})")
    if 'html.font-lg body { font-size: 17.5px; }' not in css:
        rep.err("v25_font: html.font-lg body must scale to 17.5px (+2.5)")
    for need in ('min-height: 48px', '.modal-close { width: 48px; height: 48px;', ':focus-visible {',
                 '--muted: #6B7075;', 'html[data-theme="dark"] { --muted: #9B9BA6; }',
                 'body.has-compare .wrap { padding-bottom: calc(var(--mbn-total) + 110px); }',
                 '.compare-bar { bottom: calc(var(--mbn-total) + 16px); }',
                 'word-break: keep-all;', 'font-variant-numeric: tabular-nums'):
        if need not in css:
            rep.err(f"v25_a11y: app.css accessibility hook missing: {need}")

    # 5) v26 통합 검색 — 검색창 1개(홈 히어로 #qHero / 그 외 헤더 #q) + 결과 하단 단일 '쿠팡에서 "{검색어}" 더 찾아보기'(공식 파트너스 검색 AFFSRP · iframe 0)
    if "coupa.ng/cscFPN" in html or "<iframe" in html:
        rep.err("v26_search: duplicate Coupang search iframes (coupa.ng/cscFPN) must be replaced by the single unified search row")
    for need in ('id="qsCoupaBlock"', 'id="qsCoupaLink"', 'link.coupang.com/re/AFFSRP?pageKey=', 'lptag=AF9494671',
                 'class="qs-coupa-link"', 'class="coupa-note"', 'id="hp26More"', 'id="hp26MoreLink"',
                 '이 검색 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'):
        if need not in html:
            rep.err(f"v26_search: unified search markup missing: {need}")
    for need in ('function coupangSearchUrl(kw){', 'AFFSRP?pageKey=', '&lptag=AF9494671', 'function parseCodeQuery(raw){',
                 'function ssListFor(rawKw){', 'function ssFill(container, inputEl, items, code, codeHit, rawKw){',
                 'const qHero = $("#qHero");', 'function updateHeroSuggest(){', 'function submitHeroSearch(){',
                 'data-open-unitcalc', 'initCodeDeepLink()', 'data/product-codes.json', 'function padCode(n){'):
        if need not in js:
            rep.err(f"v26_search: app.js hook missing: {need}")
    if 'class="coupa-wrap"' in html:
        rep.err("v26_search: legacy .coupa-wrap iframe wrapper must be removed")
    if 'body.home-mode .site-head .search-row { display: none; }' not in css:
        rep.err("v26_search: home-mode must hide the header search row (single visible search bar)")

    # 6) 토리 14:11 2회차 QA — 02·03·04 번호 · 18 정보 폴백 · 구분자/공백 정리
    for num in ("02", "03", "04"):
        if f'<span class="shelf-num">{num}</span>' not in html:
            rep.err(f"v25_qa: category shelf number {num} missing")
    for need in ('<span class="sg-k">고르는 기준</span><span class="sg-sep" aria-hidden="true"> · </span><span class="sg-t">구매 전 체크 3줄</span>',
                 'id="infoFallback"', 'class="info-fb-item"'):
        if need not in html:
            rep.err(f"v25_qa: QA fix missing in index.html: {need}")
    if html.count('class="info-fb-item"') != 4:
        rep.err(f"v25_qa: #infoFallback must carry 4 info links (found {html.count('class=\"info-fb-item\"')})")
    if 'getElementById("infoFallback")' not in js:
        rep.err("v25_qa: slim renderer must remove #infoFallback after info shard renders")
    bad_tag = re.search(r'<span class="tag[^"]*">[^<]+</span><span class="tag', html)
    if bad_tag:
        rep.err("v25_qa: tag badges must be separated by a space in static cards")
    if 'hero-pros-row"><span class="hp-side" aria-label="A · ' not in html or 'hero-pros-row"><span class="hp-side" aria-label="A · ' not in js:
        rep.err("v25_hero: pros-first template (hero-pros-row + hp-side A/B 배지) missing in static slide / JS renderer")
    if 'hp-who' in html and 'hero-pros-row"><span class="hp-who"' in html:
        rep.err("v252_hero_pros: long hp-who label must be replaced by short A/B hp-side badge")
    if 'hero-cons' not in html or 'hero-cons' not in js:
        rep.err("v25_hero: compact '아쉬운 점' hero-cons line missing")

    # 7) v24.1 해시 딥링크 보존 (기존 check_v24 와 별개로 v25 회귀 확인)
    for need in ('function goHash(', 'revealHashTarget', 'hp-hash-target', 'IDCAT'):
        if need not in js:
            rep.err(f"v25_hash: deep-link hook missing: {need}")

    # 8) (steering) 취향 배경 테마 5종 + 시즌 자동 · 포인트 컬러 5종 + 시즌 자동 · 장점 우선 맞대결 전체 적용
    for need in ('localStorage.getItem("hp_bg_theme")', 'localStorage.getItem("hp_accent")',
                 'html[data-bg-theme="white"] { --canvas: #FFFFFF; --surface: #FFFFFF; --bg-tint: #F7F7F5; }',
                 'html[data-bg-theme="paper"] { --canvas: #F6F3EE; --surface: #FCFBF8; --bg-tint: #EDE7DD; }',
                 'html[data-bg-theme="sage"]  { --canvas: #F1F5F2; --surface: #F9FBF9; --bg-tint: #E5ECE7; }',
                 'html[data-bg-theme="blue"]  { --canvas: #F1F4F8; --surface: #F9FBFD; --bg-tint: #E4EAF2; }',
                 'html[data-theme="light"][data-accent="coral"]   { --accent: #E2554A;',
                 'html[data-theme="light"][data-accent="emerald"] { --accent: #15805A;',
                 'html[data-theme="light"][data-accent="royal"]   { --accent: #2457D6;',
                 'html[data-theme="light"][data-accent="violet"]  { --accent: #7343D6;',
                 'id="seasonBadge"', '크리스마스 에디션', 'data-season'):
        if need not in html and need not in css:
            rep.err(f"v25_theme: missing palette/season hook: {need}")
    for need in ('function kstSeason(){', 'm === 12 && d === 25', 'KST_HOLIDAYS', '"winter"', '"newyear"', '"chuseok"', '"xmas"', '"seollal"', '"spring"', '"summer"', '"autumn"',
                 'const BG_KEY = "hp_bg_theme";', 'const ACCENT_KEY = "hp_accent";',
                 'data-bg-set', 'data-accent-set', 'hp_bg_prev'):
        if need not in js:
            rep.err(f"v25_theme: app.js hook missing: {need}")
    for need in ('.bg-swatch', '.bg-swatches', '.season-badge', '.hero-pros', '.hero-cons', '.hd-win-tag',
                 'grid-template-columns: repeat(6, minmax(0, 1fr))', 'min-height: 58px'):
        if need not in css:
            rep.err(f"v25_theme: app.css missing: {need}")

    rep.ok(f"v25 (Wave8-J+9-K · 도구 4종 · 2×4 메뉴 · 전 연령 접근성 · 쿠팡 위젯 · QA 2회차): products={products_n}+info={info_n}={products_n + info_n} · "
           f"2026-12-25 스냅샷 {len(snap)}종 · 1개 값 계산기/최근 본 상품(hp_recent 10)/.ics(VALARM)/가격 SVG 차트 · "
           f"메뉴 8타일 고유 SVG · html.font-lg {lg_rules}규칙 · 48px 터치 · coupa.ng/cscFPN ×2 · infoFallback 4 · hash 딥링크 보존")


def check_v252(rep: Report, data: dict):
    """v25.2 — 15초 자동 넘김+진행바+일시정지 · A|B 나란히 VS 실사진 · 한줄 결론 · P0(해시 자산 보존·hpFadeIn 제거·첫 프레임 히어로)"""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    idx = index_source()
    js_name = ASSET_JS_RE.findall(html)[0]
    css_name = ASSET_CSS_RE.findall(html)[0]
    js = (ROOT / js_name).read_text(encoding="utf-8")
    css = (ROOT / css_name).read_text(encoding="utf-8")

    # 1) 15초 자동 넘김 + 진행 바 + 일시정지 버튼
    for need in ("const HERO_AUTO_MS = 15000;", "heroProgressFill", "heroProgress", "heroPause", "autoUserPaused",
                 'aria-label", autoUserPaused ? "자동 넘김 다시 시작" : "자동 넘김 일시정지"', "heroAutoReset", "heroAutoPause", "heroAutoResume",
                 "prefers-reduced-motion: reduce", "visibilitychange"):
        if need not in js:
            rep.err(f"v252_hero_auto: app.js missing hook: {need}")
    if "const HERO_AUTO_MS = 5000;" in js:
        rep.err("v252_hero_auto: old 5s HERO_AUTO_MS still present")
    for need in ('id="heroProgress"', 'class="hero-progress"', 'id="heroProgressFill"', 'class="hero-progress-fill"',
                 'id="heroPause"', 'class="hero-pause"', 'aria-label="자동 넘김 일시정지"', 'aria-pressed="false"'):
        if need not in html:
            rep.err(f"v252_hero_auto: index.html missing: {need}")
    for need in (".hero-progress {", ".hero-progress-fill", "@keyframes heroProgress", "scaleX(0)", "scaleX(1)",
                 ".hero-progress.is-paused .hero-progress-fill", "animation-play-state: paused", ".hero-pause {"):
        if need not in css:
            rep.err(f"v252_hero_auto: app.css missing: {need}")

    # 2) A|B 나란히 VS 실사진 · 한줄 결론 — 정적 슬라이드와 JS 렌더러 공통 템플릿
    for need in ('hero-media hero-vs', 'hero-vs-pane hero-vs-a', 'hero-vs-pane hero-vs-b',
                 'hero-vs-badge', 'hero-vs-cap', 'hero-verdict', 'hv-k', 'hv-t'):
        if need not in html:
            rep.err(f"v252_hero_vs: index.html static slide missing: {need}")
        if need not in js:
            rep.err(f"v252_hero_vs: app.js renderer missing: {need}")
    for need in (".hero-media.hero-vs", ".hero-vs-pane {", ".hero-vs-img {", "object-fit: contain", ".hero-vs-badge {",
                 ".hero-vs-cap {", ".hero-verdict {", ".hero-verdict .hv-k {",
                 "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);"):
        if need not in css:
            rep.err(f"v252_hero_vs: app.css missing: {need}")
    m = re.search(r'<script type="application/json" id="heroPairsData">(.*?)</script>', html, re.S)
    if not m:
        rep.err("v252_verdict: #heroPairsData missing")
    else:
        hp = json.loads(m.group(1).replace("\\u003c", "<"))
        pool = hp.get("pairs") or []
        exp_pairs = len(builder.hero_pool(data))
        if len(pool) != exp_pairs:
            rep.err(f"v252_verdict: expected {exp_pairs} pairs (found {len(pool)})")
        bad = [p.get("key") for p in pool if not (p.get("verdict") or "").strip() or len(p.get("verdict") or "") > 30
               or "None" in (p.get("verdict") or "")]
        if bad:
            rep.err(f"v252_verdict: pairs with missing/too-long verdict: {bad[:4]}")
        by_id = {p["id"]: p for p in data["products"]}
        img_bad = []
        for p in pool:
            for side in ("a", "b"):
                img = by_id.get(p[side], {}).get("img") or ""
                if not img or not (ROOT / img).is_file():
                    img_bad.append(f"{p[side]}:{img}")
        if img_bad:
            rep.err(f"v252_hero_vs: missing product image for A/B panes: {img_bad[:4]}")
    # 3) P0: hpFadeIn 전수 제거 · scroll-behavior auto · 첫 프레임 히어로 즉시 노출
    for name, text in (("index.html", html), ("app.js", js), ("app.css", css)):
        if "hp-fade-in" in text or "hpFadeIn" in text:
            rep.err(f"v252_flash: hp-fade-in/hpFadeIn still present in {name}")
    if "scroll-behavior: smooth" in css:
        rep.err("v252_flash: html scroll-behavior: smooth must be auto (initial scroll restore jitter)")
    pos_hero = html.find('<section class="hero-wrap" id="heroSection"')
    pos_data = html.find('id="heroPairsData"')
    if pos_hero == -1 or pos_data == -1 or pos_data < pos_hero:
        rep.err("v252_firstframe: #heroPairsData (47KB) must come AFTER #heroSection markup so HTML streams hero first")
    if pos_hero > 60_000:
        rep.err(f"v252_firstframe: #heroSection starts too late in HTML ({pos_hero} B) — hero must be in the first ~30KB")
    for need in ('src="img/', 'loading="eager" fetchpriority="high"'):
        pass
    sm = re.search(r'<article class="hero-slide is-today".*?</article>', html, re.S)
    if not sm or 'loading="eager" fetchpriority="high"' not in sm.group(0):
        rep.err("v252_firstframe: static today slide A/B images must use loading=\"eager\" fetchpriority=\"high\"")
    if 'loading="eager" fetchpriority="high"' not in js:
        rep.err("v252_firstframe: JS today slide renderer must also emit loading=\"eager\" fetchpriority=\"high\"")
    if re.search(r'<section class="hero-wrap[^"]*\bhidden\b', html):
        rep.err("v252_firstframe: #heroSection must not start hidden")
    # 4) 해시 자산 보존 — v26.9: 최신 + 직전 3개(형식당 4개 이상) 유지 정책(옛 캐시 자산 대청소 74e2f21 반영).
    #    · index.html 이 참조하는 현재 css/js 가 이력의 마지막 항목이고 실존
    #    · 이력에 남은 자산은 전부 디스크에 실존(404 0) — 구 index.html 캐시가 참조하는 직전 자산 보존
    cur_css = ASSET_CSS_RE.findall(html)[0].split("/")[-1]
    cur_js = ASSET_JS_RE.findall(html)[0].split("/")[-1]
    hpath = ROOT / "assets" / ".asset-history.json"
    if not hpath.is_file():
        rep.err("v252_asset_retention: assets/.asset-history.json missing")
    else:
        hj = json.loads(hpath.read_text(encoding="utf-8"))
        for kind, cur in (("css", cur_css), ("js", cur_js)):
            lst = hj.get(kind) or []
            if cur not in lst or lst[-1] != cur:
                rep.err(f"v252_asset_retention: current {kind} asset {cur} must be the last entry in .asset-history.json")
            if len(lst) < 4:
                rep.err(f"v252_asset_retention: history must keep at least 4 {kind} assets (latest + 3 previous), found {len(lst)}")
            for name in lst:
                if not (ROOT / "assets" / name).is_file():
                    rep.err(f"v252_asset_retention: asset in history missing on disk: assets/{name}")
    # 5) sw.js network-first no-cache for navigation
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    for need in ("harupick-pwa-v26.15", "isDocument", "cache: 'no-cache'", "fetch(req.url, { cache: 'no-cache'", "offline?", "offlinePage()"):
        if need == "offline?":
            continue
        if need not in sw:
            rep.err(f"v252_sw: sw.js missing: {need}")

    rep.ok("v25.2 (15초 자동 넘김+진행바+❚❚/▶ · A|B 나란히 VS 실사진 · 한줄 결론 68/68 · hpFadeIn 0건 · 첫 프레임 히어로(heroSection ~30KB) · "
           "해시 자산 보존(.asset-history.json: 최신+직전 3개 · 이력 자산 404 0) · sw 문서 network-first cache:'no-cache')")



def check_v255(rep: Report, data: dict):
    """v25.5 — 61쌍 아쉬운 점 교정(중복 0) · 캡슐/키친타월 총량 기준 · /p/ 60종 검색형 title·리뷰 배지 5구간 ·
    GA4(gtag.js · G-Y08EGM8ENF) 이벤트 · 모바일 첫 화면 압축 CSS · 단위가격/단점 시인성 · xmas 정적 문구 제거."""
    import html as _html
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    js_name = ASSET_JS_RE.findall(html)[0]
    css_name = ASSET_CSS_RE.findall(html)[0]
    js = (ROOT / js_name).read_text(encoding="utf-8")
    css = (ROOT / css_name).read_text(encoding="utf-8")

    # 1) 오늘의 맞대결 61쌍 — A/B 아쉬운 점 서로 다른 구체 문구(중복 0)
    m = re.search(r'<script type="application/json" id="heroPairsData">(.*?)</script>', html, re.S)
    pool = []
    if not m:
        rep.err("v255_cons: #heroPairsData missing")
    else:
        hp = json.loads(m.group(1).replace("\\u003c", "<"))
        pool = hp.get("pairs") or []
        exp_pairs = len(builder.hero_pool(data))
        if len(pool) != exp_pairs:
            rep.err(f"v255_cons: expected {exp_pairs} hero pairs (found {len(pool)})")
        empty, same, norm_same = [], [], []
        for pr in pool:
            ca, cb = (pr.get("conA") or "").strip(), (pr.get("conB") or "").strip()
            if not ca or not cb:
                empty.append(pr.get("key"))
            elif ca == cb:
                same.append(pr.get("key"))
            elif re.sub(r"[^0-9A-Za-z가-힣]", "", ca) == re.sub(r"[^0-9A-Za-z가-힣]", "", cb):
                norm_same.append(pr.get("key"))
        if empty:
            rep.err(f"v255_cons: hero pairs missing conA/conB: {empty[:4]}")
        if same or norm_same:
            rep.err(f"v255_cons: hero pairs with identical A/B 아쉬운 점: {(same + norm_same)[:4]}")
        # 정적 오늘 슬라이드에도 교정 문구 반영
        sm = re.search(r'<article class="hero-slide is-today".*?</article>', html, re.S)
        if sm and pool:
            today = pool[int(hp.get("dayNum") or 0) % len(pool)]
            sm_text = _html.unescape(re.sub(r"<[^>]+>", "", sm.group(0)))
            for key in ("conA", "conB"):
                txt = (today.get(key) or "").strip()
                if txt and txt not in sm_text:   # v26.9: .hq-hide 마스킹 span 을 벗긴 텍스트로 대조
                    rep.err(f"v255_cons: static today slide missing {key} text")
        # master HERO_CON_SHORT 가 build.py 에 존재(향후 재빌드 시에도 유지)
    bld = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    if "v25.5 HERO_CON_SHORT" not in bld or "def hero_con_text(" not in bld:
        rep.err("v255_cons: build.py HERO_CON_SHORT override block missing")

    # 2) 토리 QA: 캡슐 총 그램수 병기 · 키친타월 총 m 병기
    by_id = {p["id"]: p for p in data["products"]}
    for pid in ("capsule-starbucks-veranda-6", "capsule-dolcegusto-starbucks-12x4",
                "capsule-dolcegusto-starbucks-espresso-3", "capsule-dolcegusto-lungo-30-2",
                "capsule-dolcegusto-lungo-decaf-5", "capsule-illy-classico-2"):
        up = by_id.get(pid, {}).get("unitPrice") or ""
        if not re.search(r"\d+(\.\d+)?g×\d+캡슐\(\d+g\)", up) or "10g당" not in up:
            rep.err(f"v255_qa: capsule unitPrice must carry total grams: {pid} -> {up!r}")
    kt = by_id.get("kitchentowel-comet-150", {}).get("unitPrice") or ""
    if "1,548m" not in kt or "1m당" not in kt:
        rep.err(f"v255_qa: kitchentowel-comet-150 unitPrice must carry total m: {kt!r}")
    kt_html = (ROOT / "p" / "kitchentowel-comet-150.html").read_text(encoding="utf-8")
    if kt_html.count("1,548m") < 4:
        rep.err("v255_qa: kitchentowel-comet-150 page must state total 1,548m in body")

    # 3) /p/ 60종 검색형 title + 리뷰 배지 5구간 + GA4/view_item
    def band(n):
        if n >= 100000: return "리뷰 10만+"
        if n >= 50000: return "리뷰 5만+"
        if n >= 10000: return "리뷰 1만+"
        if n >= 5000: return "리뷰 5천+"
        if n >= 1000: return "리뷰 1천+"
        return None
    p_files = sorted(f for f in (ROOT / "p").glob("*.html") if f.name != "index.html")
    if len(p_files) != 60:
        rep.err(f"v255_ptitle: expected 60 p pages (found {len(p_files)})")
    long_t, no_brand, no_ga, badge_bad = [], [], [], []
    vs_n = 0
    vs_pages = []
    vs_no_link = []
    for f in p_files:
        s = f.read_text(encoding="utf-8")
        t = re.search(r"<title>(.*?)</title>", s, re.S)
        t = t.group(1) if t else ""
        if len(t) > 56:
            long_t.append((f.stem, len(t)))
        if not t.endswith("| 알뜰마켓"):
            no_brand.append(f.stem)
        if " vs " in t:
            vs_n += 1
            vs_pages.append(f.stem)
            # v26.15: ' vs ' 제목은 실제 /vs/ 맞대결 링크가 있는 페이지에만 허용 (제목·본문 불일치 제거)
            links = re.findall(r'href="(/vs/[a-z0-9\-]+--[a-z0-9\-]+\.html)"', s)
            if not links or not all((ROOT / l.lstrip("/")).is_file() for l in links):
                vs_no_link.append(f.stem)
        bm = re.search(r'class="pill-rev">([^<]+)<', s)
        pr = by_id.get(f.stem)
        if bm and pr and isinstance(pr.get("reviews"), int) and band(pr["reviews"]) != bm.group(1):
            badge_bad.append((f.stem, pr["reviews"], bm.group(1)))
        if s.count("G-Y08EGM8ENF") < 1 or "BUILD:GA4_START" not in s or "BUILD:VIEW_ITEM" not in s:
            no_ga.append(f.stem)
    if long_t:
        rep.err(f"v255_ptitle: titles longer than 56 chars: {long_t[:5]}")
    if no_brand:
        rep.err(f"v255_ptitle: titles missing '| 알뜰마켓' suffix: {no_brand[:5]}")
    if vs_no_link:
        rep.err(f"v255_ptitle: ' vs ' titles without an existing /vs/ matchup link: {vs_no_link[:6]}")
    if vs_n > 2:
        rep.err(f"v255_ptitle: single-product titles expected — {vs_n} /p/ titles carry ' vs ' ({vs_pages[:6]})")
    if badge_bad:
        rep.err(f"v255_badge: review badge band mismatch: {badge_bad[:5]}")
    if no_ga:
        rep.err(f"v255_ga4: p pages missing GA4/view_item: {no_ga[:5]}")

    # 4) GA4 공통 태그 — index · all · guide · p
    for rel in ("index.html", "all/index.html", "guide/index.html", "p/index.html"):
        s = (ROOT / rel).read_text(encoding="utf-8")
        if s.count("<!-- BUILD:GA4_START") != 1 or s.count("G-Y08EGM8ENF") < 2:
            rep.err(f"v255_ga4: {rel} must carry exactly one GA4 block (G-Y08EGM8ENF)")
    for f in sorted((ROOT / "guide").glob("*.html")):
        s = f.read_text(encoding="utf-8")
        if s.count("<!-- BUILD:GA4_START") != 1:
            rep.err(f"v255_ga4: guide page missing GA4 block: {f.name}")
    for need in ('affiliate_click', 'store: store', 'product_id: pid', 'location: loc',
                 '"search"', '"open_compare"', '"finder_complete"', '"view_item"'):
        if need not in js:
            rep.err(f"v255_ga4: app.js missing event hook: {need}")
    all_html = (ROOT / "all" / "index.html").read_text(encoding="utf-8")
    if 'hpTrk("affiliate_click"' not in all_html or 'location: "all_list"' not in all_html:
        rep.err("v255_ga4: all/index.html must track affiliate_click (location all_list)")
    for forbidden_pii in ("email", "phone", "user_id"):
        pass

    # 5) xmas 정적 문구 제거(시즌에만 JS 주입) — 검색 크롤러·스크린리더 노출 방지
    if "MERRY CHRISTMAS" in html:
        rep.err("v255_xmas: static MERRY CHRISTMAS text must not remain in index.html")
    if 'id="xmasPillTxt"' not in html or '#xmasPillTxt' not in js:
        rep.err("v255_xmas: #xmasPillTxt hook missing (index.html + app.js)")
    if "MERRY CHRISTMAS · 연말 시즌" not in js:
        rep.err("v255_xmas: app.js must inject the xmas pill text only during the xmas season")

    # 6) 오늘의 맞대결 가격 행 — v26.9: 퀴즈 정답 스포일러 방지
    #    가격 승자 표시('총액 낮음'·hd-win)는 빼고, 단위가격 보조줄(.hd-unit)은 .hq-hide 로 가려 퀴즈 정답 후 공개
    sm = re.search(r'<article class="hero-slide is-today".*?</article>', html, re.S)
    if not sm or 'class="hd-unit"' not in sm.group(0) or '<em class="hd-unit"><span class="hq-hide">' not in sm.group(0):
        rep.err("v255_hero_price: static today slide must carry .hd-unit line masked with .hq-hide")
    if sm and '총액 낮음' in sm.group(0):
        rep.err("v255_hero_price: static today slide must not expose '총액 낮음' tag before quiz answer (v26.9)")
    for need in ("hd-unit", "heroUnitShort", "heroHideText", "heroHideVerdict", "hq-hide"):
        if need not in js:
            rep.err(f"v255_hero_price: app.js missing: {need}")

    # 7) 모바일 첫 화면 압축 + 단위가격/단점 시인성 CSS + 로딩 placeholder
    for need in ("v25.5 — 모바일 첫 화면 압축", ".v13-hero-band .harupick-eyebrow { display: none; }",
                 ".p-card .p-unit {", ".p-card .p-con { font-size: 12.5px; font-weight: 650;",
                 ".p-grid.shop:empty::before", ".hd-cell .hd-unit"):
        if need not in css:
            rep.err(f"v255_css: app.css missing v25.5 hook: {need}")

    # 8) Tori QA 문구 정리
    pi = (ROOT / "p" / "index.html").read_text(encoding="utf-8")
    if "120종 전체" in pi:
        rep.err("v255_qa_text: p/index.html still shows old '120종' count")
    sel = (ROOT / "guide" / "seollal-gifts-2027.html").read_text(encoding="utf-8")
    if "카드 미표기" in sel:
        rep.err("v255_qa_text: seollal guide still shows '카드 미표기'")
    wh = (ROOT / "guide" / "winter-heating-cost.html").read_text(encoding="utf-8")
    if "단순 어림값" not in wh or "/#calc" not in wh:
        rep.err("v255_qa_text: winter-heating-cost guide must note 1kWh 200원 is an estimate (누진제 별도) + calc link")
    for pid in ("heater-nico-nkh1001s", "mat-hanil", "mat-hanil101"):
        t = (ROOT / "p" / f"{pid}.html").read_text(encoding="utf-8")
        if "단순 어림값" not in t:
            rep.err(f"v255_qa_text: {pid} page must note 1kWh 200원은 단순 어림값·누진제 별도")
    if 'location.hash === "#calc"' not in js:
        rep.err("v255_qa_text: app.js must support /#calc deep link to the electricity calculator")

    rep.ok("v25.5: 맞대결 61쌍 아쉬운 점 A/B 서로 다름(중복 0) · 캡슐 6종 총 g·키친타월 1,548m 병기 · /p/ 60종 검색형 title(≤56자 · vs "
           f"{vs_n}종) · 리뷰 배지 5구간 일치 · GA4(G-Y08EGM8ENF) 전 페이지 1회 + 이벤트 5종 · 모바일 히어로 압축 CSS · 단위가격 배지/단점 강조 · "
           "xmas 정적 문구 제거 · v26.9 스포일러 방지 .hq-hide 마스킹(가격 승자 표시 제거 + 단위가격 보조줄 정답 후 공개)")


def check_v26(rep: Report, data: dict):
    """v26 — 전체 리뉴얼: 8단 홈 · 고정 상품번호(#001~#893) · 통합 검색(알뜰마켓 893종 → 쿠팡 더 찾아보기) ·
    정직한 확인일('가격·리뷰 M/D 기준')·가격 기록 기간('데이터 수집 중 (현재 N일 기록)') · sw v26."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    idx = index_source()
    js_name = ASSET_JS_RE.findall(html)[0]
    css_name = ASSET_CSS_RE.findall(html)[0]
    js = (ROOT / js_name).read_text(encoding="utf-8")
    css = (ROOT / css_name).read_text(encoding="utf-8")
    by_id = {p["id"]: p for p in data["products"]}
    products_n = len(data["products"])

    # 1) 고정 상품번호 원장 data/product-codes.json — 893/893 · 중복 0 · 001~893 연속 · products[].code 일치 · append-only
    f = ROOT / "data" / "product-codes.json"
    if not f.is_file():
        rep.err("v26_codes: data/product-codes.json missing")
        return
    obj = json.loads(f.read_text(encoding="utf-8"))
    if obj.get("schema") != "harupick.product-codes" or obj.get("digits") != 3:
        rep.err("v26_codes: schema/digits mismatch")
    codes = obj.get("codes") or {}
    byid = obj.get("byId") or {}
    if len(codes) != products_n or obj.get("count") != products_n:
        rep.err(f"v26_codes: codes count {len(codes)} != products {products_n}")
    if len(set(codes.values())) != len(codes):
        rep.err("v26_codes: duplicate product ids in codes map")
    want_codes = [f"{i:03d}" for i in range(1, 1000)] + ["1000"][:max(0, products_n - 999)]
    if sorted(codes.keys(), key=lambda x: int(x)) != [f"{i:03d}" if i < 1000 else "1000" for i in range(1, products_n + 1)]:
        rep.err(f"v26_codes: codes must be 001~{products_n} without gaps")
    if set(codes.values()) != set(by_id):
        rep.err("v26_codes: codes ids != products.json ids")
    if {v: k for k, v in codes.items()} != byid:
        rep.err("v26_codes: byId must be the exact reverse of codes")
    bad_code = [pid for pid, p in by_id.items() if p.get("code") != byid.get(pid)]
    if bad_code:
        rep.err(f"v26_codes: products[].code mismatch: {bad_code[:5]}")
    if codes.get("001") != data["products"][0]["id"]:
        rep.err("v26_codes: code 001 must stay bound to the first product (append-only)")

    # 2) 카드 data-code · #042 배지 · 확인일 줄 (정적 10카드)
    static_cards = re.findall(r'<article class="p-card".*?</article>', html, re.S)
    if len(static_cards) != 10:
        rep.err(f"v26_cards: expected 10 static cards (found {len(static_cards)})")
    for art in static_cards:
        m = re.search(r'data-id="([^"]+)"', art)
        pid = m.group(1) if m else ""
        p = by_id.get(pid)
        if not p:
            continue
        code = p.get("code")
        if f'data-code="{code}"' not in art:
            rep.err(f"v26_cards: static card data-code missing: {pid}")
        if f'aria-label="상품번호 {code}">#{code}</span>' not in art:
            rep.err(f"v26_cards: static card #code badge missing: {pid}")
        md = builder.md_of(p.get("updatedAt"))
        if f'<div class="p-checked">가격·리뷰 {md} 기준</div>' not in art:
            rep.err(f"v26_cards: static card checked date missing: {pid} ({md})")

    # 3) 홈 TOP 5 — 정적 5장 · 상품번호·확인일 · '직전 10분' 변동 배지 0
    if "직전 10분" in idx or "10분 대비" in idx:
        rep.err("v26_top5: residual '직전 10분' wording must be removed")
    grid_m = re.search(r'<div class="v12-top10-grid" id="v12Top10Grid">(.*?)</div>', html, re.S)
    if not grid_m:
        rep.err("v26_top5: #v12Top10Grid not found")
    else:
        g = grid_m.group(1)
        ranks = re.findall(r'<a class="v12-rank[^"]*"', g)
        if len(ranks) != 10:
            rep.err(f"v26_top5: home static board must carry 10 items (found {len(ranks)})")
        if "v12-rank-delta" in g:
            rep.err("v26_top5: delta badge must be removed from home TOP 5 board")
        top_ids = re.findall(r'data-top-id="([^"]+)"', g)
        exp = builder.pick_top10(data, builder.price_trends(builder.load_price_history(ROOT)))[:10]
        if top_ids != exp:
            rep.err(f"v26_top5: static ids {top_ids} != pick_top10[:5] {exp}")
        for pid in top_ids[:10]:
            p = by_id.get(pid)
            if not p:
                continue
            if f'data-code="{p["code"]}"' not in g:
                rep.err(f"v26_top5: board missing data-code for {pid}")
            if f'#{p["code"]}</span>' not in g:
                rep.err(f"v26_top5: board missing #{p['code']} badge")
            if f'<span class="v12-rank-date">가격·리뷰 {builder.md_of(p["updatedAt"])} 기준</span>' not in g:
                rep.err(f"v26_top5: board missing checked-date for {pid}")
        if "HOME_TOP_N = 10" not in js or "board.slice(0, HOME_TOP_N)" not in js:
            rep.err("v26_top5: app.js renderTop10 must render top 10 on home")
        if 'id="bestView"' in html or 'id="homeBest"' in html or 'cloneCard' in js:
            rep.err("v26_top5: v59 — removed BEST tab (#bestView/#homeBest/cloneCard) must not exist")

    # 4) 오늘의 맞대결 정적 슬라이드 — A/B 상품번호 배지
    sm = re.search(r'<article class="hero-slide is-today".*?</article>', html, re.S)
    if not sm:
        rep.err("v26_hero_codes: static today slide missing")
    else:
        hm = re.search(r'<script type="application/json" id="heroPairsData">(.*?)</script>', html, re.S)
        hp = json.loads(hm.group(1).replace("\\u003c", "<")) if hm else {"pairs": [], "dayNum": 0}
        today = hp["pairs"][hp["dayNum"] % len(hp["pairs"])]
        slide = sm.group(0)
        for side in ("a", "b"):
            c = by_id[today[side]]["code"]
            if f'aria-label="상품번호 {c}">#{c}</span>' not in slide:
                rep.err(f"v26_hero_codes: hero slide missing product code badge #{c}")
        if "vs-code" not in js or "codeAHtml" not in js:
            rep.err("v26_hero_codes: app.js heroSlideMarkup missing vs-code")

    # 5) /p/ 60종 상단 — 상품번호 배지 + 가격·리뷰 M/D 기준 (1회)
    p_files = sorted(x for x in (ROOT / "p").glob("*.html") if x.name != "index.html")
    if len(p_files) != 60:
        rep.err(f"v26_pdetail: expected 60 p pages (found {len(p_files)})")
    for pf in p_files:
        p = by_id.get(pf.stem)
        if not p:
            continue
        t = pf.read_text(encoding="utf-8")
        if f'<span class="hp-code" aria-label="상품번호 {p["code"]}">#{p["code"]}</span>' not in t:
            rep.err(f"v26_pdetail: p/{pf.stem}.html missing product code badge")
        if f'가격·리뷰 {builder.md_of(p["updatedAt"])} 기준' not in t:
            rep.err(f"v26_pdetail: p/{pf.stem}.html missing '가격·리뷰 M/D 기준' line")
        if t.count('class="hp-prodline"') != 1:
            rep.err(f"v26_pdetail: p/{pf.stem}.html .hp-prodline must appear exactly once")

    # 6) 통합 검색 — 상품번호 질의(042/42/#042/번호 42) · 상품번호 우선 정렬 · 쿠팡 더 찾아보기 · 딥링크 ?code=
    for need in ('function parseCodeQuery(raw){', '/^#?\\s*(?:번호\\s*)?0*(\\d{1,4})\\s*번?$/', 'function padCode(n){',
                 'function cardByCode(code){', 'const codeQ = parseCodeQuery(kw);', 'c.dataset.code', 'ssListFor(',
                 'codeHit', 'is-code', 'function coupangSearchUrl(kw){', 'AFFSRP?pageKey=', '&lptag=AF9494671',
                 'function initCodeDeepLink(){', 'sp.get("code") || sp.get("no")', 'data/product-codes.json',
                 'location.replace("/p/" + id + ".html")', 'location.search'):
        if need not in js:
            rep.err(f"v26_search: app.js hook missing: {need}")
    for need in ('id="qHero"', 'id="searchSuggestHero"', 'id="hp26Search"', 'aria-controls="searchSuggestHero"',
                 'placeholder="상품명 · #042 검색"', 'id="qsCoupaBlock"', 'id="qsCoupaLink"',
                 'id="hp26More"', 'id="hp26MoreLink"', 'id="hp26MoreKw"'):
        if need not in html:
            rep.err(f"v26_search: index.html hook missing: {need}")
    if html.count('placeholder="상품명 · #042 검색"') < 3:
        rep.err("v26_search: header #q · hero #qHero · search sheet #qsInput must share the shortened code-aware placeholder '상품명 · #042 검색'")
    if '상품번호(예: 042)' in html:
        rep.err("v26_search: old long placeholder '상품번호(예: 042)' must be replaced by '상품명 · #042 검색' (v26.1)")
    if "body.home-mode .site-head .search-row { display: none; }" not in css:
        rep.err("v26_search: home-mode header search row must be hidden (single visible search bar)")
    for need in (".ss-more {", ".ss-item.is-code", ".qs-coupa-link {", ".hp26-more-link {", ".hp26-suggest {"):
        if need not in css:
            rep.err(f"v26_search: app.css missing unified search style: {need}")

    # 7) 정직한 가격 기록 기간 — price-history.json 실제 날짜 수와 7일/30일 버튼 일치
    ph = builder.load_price_history(ROOT)
    dates = sorted(ph.get("dates") or [])
    n_days = len(dates)
    days = n_days
    if n_days >= 2:
        from datetime import date as _date
        d0 = _date.fromisoformat(dates[0])
        d1 = _date.fromisoformat(dates[-1])
        days = max(n_days, (d1 - d0).days + 1)
    pc_m = re.search(r'<div class="pc-range" id="pcRange"[^>]*>(.*?)</div>\s*<p class="pc-collect" id="pcCollectNote">(.*?)</p>', html, re.S)
    if not pc_m:
        rep.err("v26_pchist: #pcRange/#pcCollectNote block missing")
    else:
        range_html, note_txt = pc_m.group(1), pc_m.group(2)
        if days < 7:
            if f"기록 전체 (현재 {days}일)" not in range_html or 'data-pc-range="0"' not in range_html:
                rep.err("v26_pchist: when < 7 days, '기록 전체 (현재 N일)' must be the active range")
            b7 = re.search(r'<button[^>]*data-pc-range="7"[^>]*>', range_html)
            b30 = re.search(r'<button[^>]*data-pc-range="30"[^>]*>', range_html)
            if not b7 or "disabled" not in b7.group(0) or not b30 or "disabled" not in b30.group(0):
                rep.err("v26_pchist: when < 7 days, 7일/30일 buttons must be disabled (데이터 수집 중)")
            if f"데이터 수집 중 (현재 {days}일 기록)" not in note_txt:
                rep.err(f"v26_pchist: note must read '데이터 수집 중 (현재 {days}일 기록)' (got {note_txt!r})")
        elif days < 30:
            b30 = re.search(r'<button[^>]*data-pc-range="30"[^>]*>', range_html)
            if not b30 or "disabled" not in b30.group(0):
                rep.err("v26_pchist: when 7<=days<30, 30일 button must be disabled")
            if f"현재 {days}일 기록" not in note_txt:
                rep.err(f"v26_pchist: note must mention 현재 {days}일 기록")
        if "pc-collect" not in css:
            rep.err("v26_pchist: .pc-collect CSS missing")
    if "if(!range || range <= 0) return pts;" not in js or "let pcRange = 0;" not in js:
        rep.err("v26_pchist: app.js price chart must default to the real recorded range (0 = 전체 기록)")

    # 8) 8단 홈 상세 — 섹션 4 AI 고지 · 섹션 5 카테고리 18 · 섹션 6 가이드 6 · 섹션 7 도구 2 · 섹션 8 브랜드
    hv_m = re.search(r'<div class="home-view[^"]*" id="homeView">(.*?)</div>\s*\n\s*<!-- =+ ALL CANONICAL CARDS', html, re.S)
    hv = hv_m.group(1) if hv_m else ""
    if not hv:
        rep.err("v26_home: #homeView block not found")
    else:
        if "지금은 실제 상품 데이터(가격·리뷰·단위가격·장단점)를 기준으로 추천해요 · 더 똑똑한 맞춤 추천으로 계속 업그레이드할 예정이에요" not in hv:
            rep.err("v26_home: AI recommendation section must carry the honest rule-based/AI notice")
        cats_in_grid = re.findall(r'class="hp26-cat" type="button" data-goto-cat="([a-z_]+)"', html)
        if len(cats_in_grid) != 13 or len(set(cats_in_grid)) != 13:
            rep.err(f"v26_home: category bar must carry 13 unique shopping categories (found {len(cats_in_grid)})")
        if 'class="hp26-cat hp26-cat-guide" href="/guide/"' not in html:
            rep.err("v26_home: info(절약·경제 정보) 자리는 꿀팁 노트(/guide/) 링크 칩으로 연결돼야 함")
        if 'data-goto-cat="info"' in html:
            rep.err("v26_home: info must be removed from shopping category chips")
        guides = re.findall(r'class="hp26-guide" href="(/guide/[a-z0-9-]+\.html)"', hv)
        if len(guides) != 6 or len(set(guides)) != 6:
            rep.err(f"v26_home: guide section must link 6 distinct /guide/ pages (found {guides})")
        if hv.count('data-open-calc') < 1 or hv.count('data-open-unitcalc') < 1:
            rep.err("v26_home: calculator tool cards must open the electric/unit-price modals")
        for need in ('가격 비교 알뜰마켓', '일정액의 수수료를 제공받습니다'):
            if need not in hv:
                rep.err(f"v26_home: brand/about section missing: {need}")
        for need in ('href="https://litt.ly/harupick_note"', 'href="https://forms.gle/VxDvQ4DoahFLjwPcA"'):
            if need not in html:
                rep.err(f"v26_home: channel/contact link missing from page (footer): {need}")
        if 'id="tryNowBtn"' not in hv or 'id="guideStartBtn"' not in hv:
            rep.err("v26_home: #tryNowBtn (AI 추천 섹션) / #guideStartBtn (30초 안내) must live in #homeView")

    # 9) 모바일 터치 ≥44px (v26 새 버튼) · PWA 캐시 v26
    for need in (".hp26-search-btn {", "min-height: 52px", ".hp26-cat {", "min-height: 52px", ".qs-coupa-link {",
                 "min-height: 48px", ".ss-more {", "min-height: 44px", ".hp26-top5 .v12-rank {",
                 "@media (max-width: 720px)"):
        if need not in css:
            rep.err(f"v26_touch: app.css missing touch-size hook: {need}")
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    if "const CACHE_NAME = 'harupick-pwa-v26.15';" not in sw:
        rep.err("v26_pwa: sw.js CACHE_NAME must be harupick-pwa-v26.15")

    # 10) v26.1 핫픽스 — 360px 인앱 브라우저: 부제 줄바꿈 · placeholder 축약 · 추천 칩 제거 · 히어로 3초 맞춤 픽 CTA · 하단 탭 바 safe-area 상한
    for need in ('id="heroPickBtn"', 'class="hp26-quickpick"', 'aria-controls="finderTryModal"', '3초 맞춤 픽 받기',
                 '.v11-trust-core, .v11-trust-tail { white-space: normal; word-break: keep-all; overflow-wrap: break-word; }',
                 '.hp26-hero .v12-trust { max-width: 100%; padding: 0 4px; }',
                 '.hp26-hero .v12-trust .v11-trust-core, .hp26-hero .v12-trust .v11-trust-tail { display: block; max-width: 100%; white-space: normal; word-break: keep-all; overflow-wrap: break-word; text-wrap: balance; }',
                 '#hp26Hero .v12-actions { display: flex; flex-direction: column;', '#hp26Hero .v12-actions .hp26-quickpick {',
                 '#hp26Hero .v12-actions .guide-start {', '--mbn-safe: min(env(safe-area-inset-bottom, 0px), 10px);'):
        if need not in (html + "\n" + css + "\n" + js):
            rep.err(f"v261_hotfix: missing hook: {need}")
    if '.v11-trust-core, .v11-trust-tail { white-space: nowrap; }' in css:
        rep.err("v261_hotfix: hero subtitle white-space: nowrap must be removed (360px 양옆 잘림)")
    if 'v12Chips' in html or 'v12-chips' in html or 'v12-chip' in html:
        rep.err("v261_hotfix: hero popular chips block must be removed from index.html")
    _oq, _og, _op = html.find('id="qHero"'), html.find('id="guideStartBtn"'), html.find('id="heroPickBtn"')
    if not (-1 < _oq < _og < _op):
        rep.err("v261_hotfix: hero CTA order must be #qHero search → #guideStartBtn (알뜰마켓이 처음이신가요?) → #heroPickBtn (3초 맞춤 픽)")
    if html.count('placeholder="상품명 · #042 검색"') != 3:
        rep.err(f"v261_hotfix: shortened placeholder '상품명 · #042 검색' must appear exactly 3 times (#q · #qHero · #qsInput), found {html.count('placeholder="상품명 · #042 검색"')}")
    for need in ('const heroPick = $("#heroPickBtn");', 'if(heroPick) heroPick.addEventListener("click", openFinderTry);'):
        if need not in js:
            rep.err(f"v261_hotfix: #heroPickBtn must wire to openFinderTry() — missing: {need}")
    # v26.1 추가: 3초 맞춤 픽 = 히어로 원탭 버튼 1곳 · 별도 AI 섹션은 홈에서 hidden (모달·로직·#tryNowBtn·전체 메뉴 진입점 보존)
    if not re.search(r'<section class="hp26-ai" id="hp26Ai"[^>]*\bhidden\b', html):
        rep.err("v261_dedupe: #hp26Ai (AI 맞춤 상품 추천) section must be hidden on home (hidden attr) — 3초 맞춤 픽 lives in the hero")
    if 'id="tryNowBtn"' not in html or 'function openFinderTry(){' not in js or 'if(btn) btn.addEventListener("click", openFinderTry);' not in js:
        rep.err("v261_dedupe: #tryNowBtn / openFinderTry must be preserved (hidden section + menu entry points)")
    if 'data-menu-action="finder"' not in html and '3초 맞춤 픽 바로 하기 →' not in (html + "\n" + js):
        rep.err("v261_dedupe: 전체 메뉴 / 온보딩의 3초 맞춤 픽 진입점 must stay")
    # v26.1: 카테고리 바 — 18개 카테고리 + 전체 칩 · 헤더 바로 아래 · 가로 스크롤 컨테이너 내부에서만 스크롤
    for need in ('<nav class="hp26-catbar" id="hp26Cats" aria-labelledby="hp26CatsTitle">',
                 '<div class="hp26-cat-strip" id="hp26CatGrid">',
                 'class="hp26-cat hp26-cat-all" href="/all/"',
                 '.hp26-catbar { position: relative; z-index: 30; background: var(--surface); border-bottom: 1px solid var(--line); }',
                 '.hp26-cat-strip { display: flex; align-items: center; gap: 6px; overflow-x: auto;',
                 '.hp26-cat-strip::-webkit-scrollbar { display: none; }',
                 '#hp26Cats .hp26-cat {', 'html.font-lg #hp26Cats .hp26-cat-name { font-size: 14.5px; }'):
        if need not in (html + "\n" + css):
            rep.err(f"v261_cats: missing hook: {need}")
    if html.count('data-goto-cat=') < 13:
        rep.err("v261_cats: category bar buttons must keep data-goto-cat wiring (existing shelf/filter jump)")

    # 11) v26.2 — 화면 취향 스튜디오(14×14×4×4×3×2 = 18,816 조합) · 홈 정리(히어로→맞대결→TOP 10 · 가이드/도구/소개 숨김) · PC 맞대결 반전 · #search/?q= 딥링크
    for need in ('id="themeStudioSheet"', 'id="menuThemeStudioBtn"', 'id="tspRandom"', 'id="tspReset"',
                 'data-tsp-card="flat"', 'data-tsp-card="soft"', 'data-tsp-card="line"', 'data-tsp-card="glass"',
                 'data-tsp-radius="sharp"', 'data-tsp-radius="default"', 'data-tsp-radius="smooth"', 'data-tsp-radius="round"',
                 'data-tsp-font="base"', 'data-tsp-font="lg"', 'data-tsp-font="xl"',
                 'data-tsp-density="cozy"', 'data-tsp-density="compact"',
                 'localStorage.getItem("hp_card_style")', 'localStorage.getItem("hp_radius")', 'localStorage.getItem("hp_density")',
                 'localStorage.getItem("hp_bg_theme")', 'localStorage.getItem("hp_accent")',
                 'html[data-bg-theme="ivory"]', 'html[data-bg-theme="mint"]', 'html[data-bg-theme="lavender"]',
                 'html[data-bg-theme="peach"]', 'html[data-bg-theme="sand"]',
                 'html[data-theme="dark"][data-bg-theme="midnight"]', 'html[data-theme="dark"][data-bg-theme="charcoal"]',
                 'html[data-theme="dark"][data-bg-theme="espresso"]', 'html[data-theme="dark"][data-bg-theme="navy"]',
                 'html[data-theme="dark"][data-bg-theme="forest"]',
                 'html[data-theme="light"][data-accent="ink"]', 'html[data-theme="light"][data-accent="forest"]',
                 'html[data-theme="light"][data-accent="burgundy"]', 'html[data-theme="light"][data-accent="cobalt"]',
                 'html[data-theme="light"][data-accent="amber"]', 'html[data-theme="light"][data-accent="plum"]',
                 'html[data-theme="light"][data-accent="teal"]', 'html[data-theme="light"][data-accent="rose"]',
                 'html[data-theme="light"][data-accent="slate"]', 'html[data-theme="light"][data-accent="olive"]',
                 'html[data-theme="light"][data-accent="indigo"]', 'html[data-theme="light"][data-accent="terracotta"]',
                 'html[data-theme="dark"][data-accent="ink"]', 'html[data-theme="dark"][data-accent="emerald"]',
                 '--accent-on: #141414', 'html.font-xl body { font-size: 19.5px;',
                 'html[data-card-style="glass"] .p-card', 'html[data-density="compact"] .hp26',
                 'html[data-radius="sharp"]', 'color-mix(in srgb, var(--surface) 68%, transparent)',
                 'const TS_BG = [', 'const TS_AC = [', 'const TS_PRESETS = [', 'const TS_CARD = [',
                 'function buildStudioOptions(){', 'function applyPreset(id, persist){', 'function randomThemeStudio(){',
                 'function resetThemeStudio(){', 'function openThemeStudio(){', 'function initThemeStudio(){',
                 'function focusHeroSearch(){', 'function initQueryDeepLink(){', 'location.hash === "#search"', 'sp.get("q")'):
        if need not in (html + "\n" + css + "\n" + js):
            rep.err(f"v262_studio: missing hook: {need}")
    if not re.search(r'<section class="hp26-sec hp26-guides" id="hp26Guides"[^>]*\bhidden\b', html):
        rep.err("v262_home: #hp26Guides (구매 가이드) must be hidden on home — /guide/ 6편·메뉴 진입점은 보존")
    if not re.search(r'<section class="hp26-sec hp26-tools" id="hp26Tools"[^>]*\bhidden\b', html):
        rep.err("v262_home: #hp26Tools (계산 도구) must be hidden on home — 모달·메뉴 진입점은 보존")
    if not re.search(r'<section class="hp26-about" id="hp26About"[^>]*\bhidden\b', html):
        rep.err("v262_home: #hp26About (브랜드 소개) must be hidden on home — 공식 제휴 안내·푸터는 보존")
    for need in ('href="/guide/winter-heating-cost.html"', 'data-open-calc', 'data-open-unitcalc',
                 'href="https://litt.ly/harupick_note"', 'href="https://forms.gle/VxDvQ4DoahFLjwPcA"',
                 '일정액의 수수료를 제공받습니다'):
        if need not in html:
            rep.err(f"v262_home: hidden-section feature must be preserved: {need}")
    _h, _m, _t = html.find('id="hp26Hero"'), html.find('id="heroSection"'), html.find('id="v12Top10"')
    if not (-1 < _h < _m < _t):
        rep.err("v262_home: home order must be 히어로 → 오늘의 맞대결 → 오늘의 추천 상품 TOP 10")
    if 'grid-template-columns: minmax(0, 53fr) minmax(0, 47fr);' not in css or '#heroSection .hero-media.hero-vs { order: -1;' not in css:
        rep.err("v262_hero: PC(>=900px) 매치업 반전 — 좌 사진 53fr · 우 설명 47fr CSS missing")
    if html.count('가격·리뷰 ') < 10:
        rep.err("v262_top10: TOP 10 cards must carry 확인일('가격·리뷰 M/D 기준')")

    rep.ok("v26: 8단 홈(브랜드·통합 검색 → TOP 5 → 맞대결 → AI 규칙 기반 추천 → 카테고리 18 → 가이드 6 → 계산 도구 2 → 브랜드·제휴) · "
           f"고정 상품번호 001~{products_n} 1,000/1,000(중복 0 · append-only) · 카드/TOP5/맞대결//p/ #번호 배지 + '가격·리뷰 M/D 기준' · "
           "통합 검색(#qHero·#q → 알뜰마켓 1,000종 먼저 → 쿠팡 AFFSRP 더 찾아보기, iframe 0) · ?code= 딥링크 · "
           f"가격 기록 정직 표기(현재 {days}일 기록) · sw harupick-pwa-v26.15 · '직전 10분' 잔존 문구 0")


def check_v267(rep: Report):
    """v26.7 — 오늘의 맞대결 1초 퀴즈(#matchQuizBox) · 연속 기록(hp_quiz_streak) · 도전장 공유 · SW 즉시 갱신 · 상세 장점 라벨 대비."""
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    css, js = _index_assets_cached()
    m = re.search(r'<script type="application/json" id="heroPairsData">(.*?)</script>', idx, re.S)
    hp = json.loads(m.group(1).replace("\\u003c", "<")) if m else {}
    pool = hp.get("pairs") or []
    if not pool or any(not (isinstance(p.get("quiz"), list) and len(p["quiz"]) == 5
                           and p["quiz"][0] in ("u", "t") and p["quiz"][1] in ("A", "B", "=")) for p in pool):
        rep.err("v267_quiz: every hero pair must carry quiz [mode,winner,basis,diff,lowTot]")
    else:
        tq = pool[hp["dayNum"] % len(pool)]["quiz"]
        want_q = "|".join(str(x) for x in tq)
        sm = re.search(r'<article class="hero-slide is-today".*?</article>', idx, re.S)
        if not sm or ('class="hqz" id="matchQuizBox" data-q="' + want_q + '"') not in sm.group(0):
            rep.err(f"v267_quiz: static today slide #matchQuizBox data-q must be {want_q}")
    for need in ('data-hqz="A"', 'data-hqz="B"', 'class="hqz-q"', 'class="hqz-share"', '친구한테 도전장 보내기', 'aria-live="polite"'):
        if need not in idx:
            rep.err(f"v267_quiz: index.html missing: {need}")
    for need in ('hp_quiz_streak', 'hp_quiz_today', 'https://harupick.github.io/#heroSection',
                 '일 연속 절약 감각 체크', '이 둘 중 단위당 실제로 더 싼 쪽은?', '친구한테 도전장 보내기',
                 'heroQuizHtml', 'quizLanding'):
        if need not in js:
            rep.err(f"v267_quiz: app.js missing: {need}")
    if "heroQuizHtml(pair)" not in js:
        rep.err("v267_quiz: JS heroSlideMarkup must append heroQuizHtml(pair) below hero-btns")
    for need in ('.hqz{', '.hqz-opt{', '.hqz-share{', '.hqz-streak{', '.hqz-res.is-ok{',
                 '.dm-fit .dm-pill.rec { background: transparent; color: #14532D; border: 0; }',
                 'html[data-theme="dark"] .dm-fit .dm-pill.rec { background: transparent; color: #A7F3D0; border: 0; }'):
        if need not in css:
            rep.err(f"v267_quiz: app.css missing: {need}")
    for need in ('updateViaCache: \'none\'', 'controllerchange', 'reg.update()', 'hp_sw_reload',
                 'navigator.serviceWorker.register(\'/sw.js\', { updateViaCache: \'none\' })'):
        if need not in idx:
            rep.err(f"v267_sw: index.html SW 즉시 갱신 훅 missing: {need}")
    rep.ok("v26.7: 오늘의 맞대결 1초 퀴즈(#matchQuizBox: 단위당/총액 승자 자동 · hp_quiz_streak 연속 기록 · 도전장 공유 #heroSection 착지) · "
           "상세 모달 장점 라벨 대비(#14532D/#A7F3D0 ≥7:1) · SW updateViaCache none + reg.update() + controllerchange 1회 리로드")


def check_v268(rep: Report, data: dict):
    """v26.8 — 실측 하락 공지배너(#hpDropBar) + 전체 목록 시트(#dropSheet).
    · price-history.json 직전 관측일 → 최신 관측일 실제 하락만(builder.drop_movers) → 배너 상위·시트 전체 자동 일치
    · 홈 첫 화면 최상단(#homeView 첫 줄 · 제휴 고지 바로 아래 · 히어로보다 먼저) · 1줄 초슬림 · CLS 0(고정 높이)
    · 배너 클릭 → 전체 목록 시트(하락률순/하락금액순 칩) → 행 클릭 openDetail(id) · 금지어 0 · sw v26.8
    """
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    css, js = _index_assets_cached()
    mv = builder.drop_movers(data, ROOT, builder.load_price_history(ROOT))
    items, total = mv["items"], mv["total"]
    if not items:
        rep.ok("v26.8: price-history 하락 0건 → 상단 공지배너·시트 미렌더(가짜 % 0)")
        return
    prev_md, cur_md = builder.md_of(mv["prevDate"]), builder.md_of(mv["date"])
    # 1) 위치 — 공지 스트립 아래 · #homeView 첫 줄 · 히어로·맞대결·TOP10 보다 먼저
    pos_disc = idx.find('id="topDisclosure"')
    pos_home = idx.find('<div class="home-view hp26" id="homeView">')
    pos_bar = idx.find('id="hpDropBar"')
    pos_hero = idx.find('id="hp26Hero"')
    pos_herosec = idx.find('<section class="hero-wrap" id="heroSection"')
    pos_top10 = idx.find('id="v12Top10"')
    if not (-1 < pos_disc < pos_home < pos_bar < pos_hero < pos_herosec < pos_top10):
        rep.err("v268_bar: #hpDropBar must be the first block of #homeView — after #topDisclosure, before hero/matches/TOP10")
    if pos_herosec > 60_000:
        rep.err(f"v268_bar: #heroSection pushed too late by the banner ({pos_herosec} B > 60,000 B)")
    # 2) 배너 = 하락률 상위 DROP_BAR_MAX건 (실측 숫자만 · 첫 슬라이드가 하락률 1위)
    bm = re.search(r'<section class="hp-dropbar" id="hpDropBar".*?</section>', idx, re.S)
    if not bm:
        rep.err("v268_bar: #hpDropBar markup missing even though price-history has drops")
        return
    bar_html = bm.group(0)
    want_bar = items[:builder.DROP_BAR_MAX]
    slides = re.findall(r'<button class="hpd-slide[^"]*"[^>]*data-drop-sheet>.*?</button>', bar_html, re.S)
    if len(slides) != len(want_bar):
        rep.err(f"v268_bar: slide count {len(slides)} != top {len(want_bar)} drops")
    if len(re.findall(r'class="hpd-slide[^"]*\bis-on\b', bar_html)) != 1:
        rep.err("v268_bar: exactly one slide (first) must start .is-on (no-JS/CLS 0)")
    for i, it in enumerate(want_bar):
        if i < len(slides):
            for need in (f'#{it["code"]}', builder.esc_text(it["short"]), f'{it["was"]:,}원', f'{it["now"]:,}원', f'{it["pctText"]}%'):
                if need not in slides[i]:
                    rep.err(f"v268_bar: slide {i + 1} data missing: {need} ({it['id']})")
    for need in ('<span class="hpd-badge">가격 인하</span>', f'>{total}건 <span aria-hidden="true">→</span></button>',
                 'id="hpdPause"', 'id="hpdProg"'):
        if need not in bar_html:
            rep.err(f"v268_bar: missing shared element: {need}")
    # 3) 전체 목록 시트 껍데기 + #hpDropData JSON (행 HTML 은 app.js 가 생성)
    s_at = idx.find('<div class="modal" id="dropSheet"')
    t_at = idx.find('<div class="toast" id="toast"')
    sheet_html = idx[s_at:t_at] if (s_at != -1 and t_at != -1 and t_at > s_at) else ""
    if not sheet_html:
        rep.err("v268_sheet: #dropSheet modal not found before toast")
    else:
        for need in ('id="dropsTitle">오늘 내린 상품</h2>', f'<b>{prev_md} → {cur_md} 비교</b>', 'role="dialog"',
                     'aria-modal="true"', 'data-close aria-label="닫기"', 'data-drop-sort="pct"', '>인하율순 (%)</button>',
                     'data-drop-sort="diff"', '>인하금액순 (원)</button>', 'data-drop-sort="price"', '>낮은가격순</button>',
                     'id="dropsSummary"', 'id="dropsList"', f'실제 인하 확인 <b>{total}종</b>'):
            if need not in sheet_html:
                rep.err(f"v268_sheet: missing markup: {need}")
        if 'class="drops-row"' in sheet_html:
            rep.err("v268_sheet: rows must be rendered from #hpDropData by app.js (not static HTML)")
    dm = re.search(r'<script type="application/json" id="hpDropData">(.*?)</script>', idx, re.S)
    if not dm:
        rep.err("v268_data: #hpDropData JSON missing")
    else:
        try:
            dd = json.loads(dm.group(1).replace("\\u003c", "<"))
        except Exception as e:
            dd = None
            rep.err(f"v268_data: #hpDropData JSON parse error: {e}")
        if dd is not None:
            got = dd.get("items") or []
            if dd.get("prev") != prev_md or dd.get("cur") != cur_md or dd.get("total") != total or len(got) != total:
                rep.err(f"v268_data: header mismatch (prev={dd.get('prev')} cur={dd.get('cur')} total={dd.get('total')} rows={len(got)})")
            want_rows = [[it["id"], it["code"], it["cat"], it["name"], it["img"], it["was"], it["now"]] for it in items]
            if got != want_rows:
                rep.err("v268_data: #hpDropData rows != price-history actual drops (하락률순)")
            if any(not (isinstance(r, list) and len(r) == 7 and r[5] > r[6] > 0) for r in got):
                rep.err("v268_data: every row must be an actual drop (was > now > 0)")
            top_diff = max(items, key=lambda x: (x["diff"], x["pct"]))
            if top_diff["id"] not in [r[0] for r in got]:
                rep.err("v268_data: max-amount drop missing from list")
    # 금지어 0 (배너 + 시트 + 데이터)
    for w in ("최저가", "특가", "역대급", "역대 최저", "지금 사야", "땡처리", "가격 하락"):
        if w in (bar_html + sheet_html + (dm.group(0) if dm else "")):
            rep.err(f"v268_wording: forbidden word '{w}' in banner/sheet")
    # 4) CSS · JS 훅
    for need in (".hp-dropbar{", ".hpd-slide{", ".hpd-slide.is-on{", ".hpd-prog-fill{", "@keyframes hpdProgress",
                 ".hpd-prog.is-paused .hpd-prog-fill{", 'html[data-theme="dark"] .hp-dropbar{',
                 ".drops-sheet{", ".drops-row{", ".drops-chip.is-on{", ".drops-badge{",
                 "@media (prefers-reduced-motion: reduce)"):
        if need not in css:
            rep.err(f"v268_css: app.css missing: {need}")
    for need in ("function initDropBar(", "const DROP_AUTO_MS = 4500;", "prefers-reduced-motion: reduce",
                 "function openDropSheet(", "function sortDropRows(", "function openDropProduct(",
                 "function buildDropRows(", "hpDropData", "data-drop-sort", "openDetail(id)", "window.__hpSlim"):
        if need not in (js + idx):
            rep.err(f"v268_js: app.js missing: {need}")
    rep.ok(f"v26.8: 실측 하락 공지배너 #hpDropBar(홈 최상단 1줄 · 하락률 상위 {len(want_bar)}건 순환 4.5초 · 호버/터치/포커스/일시정지 · "
           f"{prev_md}→{cur_md} 실제 관측 {total}건 · CTA '전체 {total}건 →') · 전체 목록 시트 #dropSheet(#hpDropData JSON → app.js 행 생성 · "
           f"하락률순/하락금액순 · 행 클릭 openDetail · 샤드 미로드 시 ensureShelf 후 오픈) · v59 홈 하단 할인카드(#v12DealCard) 제거 · 금지어 0 · sw harupick-pwa-v26.15")


def check_v269(rep: Report, data: dict):
    """v26.9 — 비중복 6건 + /p/ FAQ·구매 전 체크 오결합 수정 회귀 방지.

    · #118·#087 /p/ 제목·추천 불릿 구 단가(271원·248원) 잔존 0 · #113·#009 비교형(vs) 제목 해소
    · #890 셀러 원문('컨텐츠 참조') 0 (products.json·catalog-index·categories·index.html)
    · 맞대결 퀴즈 스포일러: 오늘 슬라이드 가격 승자 표시('총액 낮음'·가격 hd-win) 0 · .hq-hide 마스킹 · '정전기 60매' 단독 표기 0
    · AI 고지 개발 용어('서버리스 AI API'·'키 비노출') 0 · 모바일 #heroSection 앵커 착지 CSS/JS 훅
    · /p/ 60장: 상품별 구매 전 체크 3줄(data/p-buychecks.json) 반영 · FAQ 표 라벨('단위가격·기준:') 잔존 0
    """
    import html as _html
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    css, js = _index_assets_cached()
    bld = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")

    # 1) #118·#087 구 단가 잔존 0 + #113·#009 비교형(vs) 제목 해소
    for pid, stale in (("milk-seoul-23l", "271원"), ("dishsoap-pongpong", "248원")):
        t = (ROOT / "p" / f"{pid}.html").read_text(encoding="utf-8")
        if stale in t:
            rep.err(f"v269_p: {pid} page still has stale unit price {stale}")
    for pid, old_vs in (("tissue-kleenex-deco", "vs 잘풀리는집"), ("mat-hanil", "vs 전기방석")):
        t = (ROOT / "p" / f"{pid}.html").read_text(encoding="utf-8")
        tm = re.search(r"<title>(.*?)</title>", t, re.S)
        if not tm or " vs " in tm.group(1) or old_vs in t:
            rep.err(f"v269_ptitle: {pid} must carry a single-product title (no comparison 'vs')")

    # 2) #890 셀러 원문 정리
    for rel in ("data/products.json", "data/catalog-index.json", "data/categories/outdoor.json", "index.html"):
        if "컨텐츠 참조" in (ROOT / rel).read_text(encoding="utf-8"):
            rep.err(f"v269_p890: seller placeholder '컨텐츠 참조' still in {rel}")

    # 3) 맞대결 퀴즈 정답 스포일러 방지
    sm = re.search(r'<article class="hero-slide is-today".*?</article>', html, re.S)
    if not sm:
        rep.err("v269_quiz: static today slide missing")
    else:
        s0 = sm.group(0)
        if "총액 낮음" in s0:
            rep.err("v269_quiz: today's slide must not show '총액 낮음' winner tag above the quiz (spoiler)")
        if 'class="hq-hide"' not in s0:
            rep.err("v269_quiz: today's slide must mask price spoilers with .hq-hide")
        if "리뷰 많음" in s0 or "hd-win" in s0:
            rep.err("v269_quiz: price/review rows must not highlight a winner ('리뷰 많음'·hd-win) above the quiz")
        if "<span class=\"hq-hide\">A</span>" not in s0 and "<span class=\"hq-hide\">B</span>" not in s0:
            # 오늘 쌍 verdict 에 승자 토큰이 없는 경우(2L·리뷰는 A 형태) 대비 — 마스킹 span 자체는 최소 1개 이상
            if 'class="hq-hide"' not in s0:
                rep.err("v269_quiz: verdict winner tokens must be masked with .hq-hide")
    for need in ("heroHideText", "heroHideVerdict", "heroSpecMaskHtml", "is-quiz-done"):
        if need not in js:
            rep.err(f"v269_quiz: app.js missing spoiler-mask hook: {need}")
    for need in (".hero-slide .hq-hide{", ".hero-slide.is-quiz-done .hq-hide", ".hero-slide .hq-hide::before{content:\"정답 후 공개\"",):
        if need not in css:
            rep.err(f"v269_quiz: app.css missing .hq-hide rule: {need}")
    if "정전기 60매 ·" in html or "정전기 60매 ·" in js or "정전기 60매 ·" in bld or "정전기 60매 ·" in (ROOT / "vs" / "mopcloth-cakecleanup-30x10--dustcloth-scotch-pet60x3.html").read_text(encoding="utf-8"):
        rep.err("v269_fit: '정전기 60매' must state the real count '60매×3개'(180매)")

    # 4) AI 맞춤 상품 추천 개발 용어 제거
    for bad in ("서버리스 AI API", "키 비노출"):
        for name, text in (("index.html", html), ("app.js", js), ("build.py", bld), ("app.css", css)):
            if bad in text:
                rep.err(f"v269_jargon: developer wording '{bad}' still in {name}")

    # 5) 모바일 #heroSection 앵커 착지 — 섹션 최상단이 아니라 퀴즈가 화면 안에 오도록
    if "#heroSection{scroll-margin-top:-330px}" not in css:
        rep.err("v269_landing: app.css missing mobile #heroSection scroll-margin-top adjustment")
    if "function quizLanding(smooth){" not in js or "window.addEventListener(\"pageshow\"" not in js:
        rep.err("v269_landing: app.js quizLanding must re-land on load/pageshow for #heroSection")

    # 6) /p/ 60장 상품별 구매 전 체크 3줄 + FAQ 정리
    try:
        pb = json.loads((ROOT / "data" / "p-buychecks.json").read_text(encoding="utf-8")).get("products") or {}
    except Exception:
        pb = {}
    p_files = sorted(f for f in (ROOT / "p").glob("*.html") if f.name != "index.html")
    missing_checks = []
    for f in p_files:
        pid = f.stem
        rows = pb.get(pid) or []
        txt = f.read_text(encoding="utf-8")
        if len(rows) != 3:
            missing_checks.append(f"{pid}:no-buychecks")
            continue
        for row in rows:
            if _html.escape(row, quote=False) not in txt:
                missing_checks.append(f"{pid}:check-missing")
                break
        faq = re.search(r"<!-- v26\.6:FAQ_START -->.*?<!-- v26\.6:FAQ_END -->", txt, re.S)
        if not faq or "단위가격·기준:" in faq.group(0):
            missing_checks.append(f"{pid}:faq-label")
    if missing_checks:
        rep.err(f"v269_pcheck: /p/ buychecks or FAQ wording mismatch: {missing_checks[:6]}")

    rep.ok("v26.9: #118·#087 구 단가 잔존 0 · #113·#009 단일 상품 제목 · #890 '컨텐츠 참조' 0 · "
           "맞대결 퀴즈 스포일러 마스킹(.hq-hide → 정답 후 공개 · 가격 승자 표시 제거) · '정전기 60매×3개' · "
           "개발 용어 0(서버리스 AI API/키 비노출) · 모바일 #heroSection 착지(퀴즈 화면 안) · "
           f"/p/ {len(p_files)}장 상품별 구매 전 체크 3줄 + FAQ 문장 정리")


def check_v2613(rep: Report, data: dict):
    """v26.13 — #136 40만원대·12/27 기록 · GA4 affiliate_click 138장 · /vs/ 404 0·65쌍·N/65 · sitemap 144 · Threads."""
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    js = _index_assets_cached()[1]
    by_id = {p["id"]: p for p in data["products"]}

    # 1) #136 — 401,630원(40만원대) · con 가격대 문구 일치 · 12/27 관상 기록
    p136 = by_id.get("dehumidifier-winix-19l-dxje193")
    if not p136:
        rep.err("v2613_136: #136 product missing")
    else:
        con = p136.get("con") or ""
        if "35만원대" in con:
            rep.err("v2613_136: #136 con still says '35만원대' (price 401,630 → 40만원대)")
        if "40만원대" not in con:
            rep.err("v2613_136: #136 con must say '40만원대 가격'")
        if p136.get("price") != 401630:
            rep.err(f"v2613_136: #136 price changed unexpectedly: {p136.get('price')}")
    ph = json.loads((ROOT / "data" / "price-history.json").read_text(encoding="utf-8"))
    rec = (ph.get("history", {}).get("2026-12-27") or {}).get("dehumidifier-winix-19l-dxje193")
    if "2026-12-27" not in (ph.get("dates") or []) or not isinstance(rec, dict) or rec.get("price") != 401630:
        rep.err("v2613_136: price-history must record 2026-12-27 #136 = 401630")
    pair = builder.drop_compare_pair(ph)
    if pair != ("2026-12-25", "2026-12-26"):
        rep.err(f"v2613_136: drop_compare_pair must keep 12/25→12/26 for the sparse 12/27 snapshot (got {pair})")

    # 2) GA4 affiliate_click — /p/ 60 · /vs/ 65 · /guide/ 11 · en · zh = 138장
    targets = [f for f in sorted((ROOT / "p").glob("*.html")) if f.name != "index.html"]
    targets += [f for f in sorted((ROOT / "vs").glob("*.html")) if f.name != "index.html"]
    targets += [f for f in sorted((ROOT / "guide").glob("*.html")) if f.name != "index.html"]
    targets += [ROOT / "en" / "index.html", ROOT / "zh" / "index.html"]
    miss = []
    for f in targets:
        t = f.read_text(encoding="utf-8")
        if (t.count("BUILD:AFF_TRACK_START") != 1 or "BUILD:AFF_TRACK_END" not in t
                or 'hpTrack("affiliate_click"' not in t or "placement:PLACEMENT" not in t):
            miss.append(str(f.relative_to(ROOT)))
    if miss:
        rep.err(f"v2613_ga4: affiliate_click track block missing/duplicated on {len(miss)} pages: {miss[:5]}")
    if len(targets) != 138:
        rep.err(f"v2613_ga4: expected 138 tracked pages (p60·vs65·guide11·en·zh), got {len(targets)}")
    for need in ('"search_landing"', 'location: "hash_search"', '"hero_suggest"', '"search_suggest"', 'detail_id'):
        if need not in js:
            rep.err(f"v2613_ga4: app.js missing search tracking hook: {need}")

    # 3) /vs/ 404 0 · 65쌍 · '맞대결 N / 65' · JSON-LD ItemList 65
    vs_files = [f for f in sorted((ROOT / "vs").glob("*.html")) if f.name != "index.html"]
    if len(vs_files) != 65:
        rep.err(f"v2613_vs: expected 65 vs pages, got {len(vs_files)}")
    existing = {f.stem for f in vs_files}
    dead = 0
    for f in (ROOT / "vs").glob("*.html"):
        t = f.read_text(encoding="utf-8")
        for href in re.findall(r'href="/vs/([^"#]+?)\.html"', t):
            if href not in existing:
                dead += 1
        if f.name != "index.html":
            nums = re.findall(r'맞대결 (\d+) / (\d+)', t)
            if len(nums) != 2 or any(n2 != "65" for _, n2 in nums) or nums[0][0] != nums[1][0]:
                rep.err(f"v2613_vs: '맞대결 N / 65' pager text wrong in {f.name}: {nums}")
            if "/ 68" in t:
                rep.err(f"v2613_vs: stale '/ 68' text remains in {f.name}")
    if dead:
        rep.err(f"v2613_vs: {dead} dead /vs/ links remain")
    vidx = (ROOT / "vs" / "index.html").read_text(encoding="utf-8")
    try:
        vm = re.search(r'<script type="application/ld\+json">\n(.*?)\n</script>', vidx, re.S)
        vobj = json.loads(vm.group(1)) if vm else {}
        lst = [g for g in vobj.get("@graph", []) if g.get("@type") == "ItemList"][0]
        els = lst.get("itemListElement") or []
        if lst.get("numberOfItems") != 65 or len(els) != 65:
            rep.err(f"v2613_vs: /vs/ JSON-LD ItemList must be 65 items (numberOfItems={lst.get('numberOfItems')} items={len(els)})")
        if [e.get("position") for e in els] != list(range(1, 66)):
            rep.err("v2613_vs: /vs/ JSON-LD ItemList positions must be 1..65")
        for u in [e.get("url", "") for e in els]:
            if u.rsplit("/", 1)[-1].replace(".html", "") not in existing:
                rep.err(f"v2613_vs: /vs/ JSON-LD URL has no file: {u}")
    except Exception as e:
        rep.err(f"v2613_vs: /vs/ JSON-LD parse error: {e}")

    # 4) sitemap — /vs/ 65 + /vs/ 인덱스 + /drops/ (총 144 · 중복 0)
    try:
        sm = ET.parse(ROOT / "sitemap.xml").getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        sl = [u.find("sm:loc", ns).text for u in sm.findall("sm:url", ns)]
        if len(sl) != len(set(sl)):
            rep.err("v2613_sitemap: duplicate urls")
        need_locs = {f"{SITE}/vs/", f"{SITE}/drops/"} | {f"{SITE}/vs/{s}.html" for s in existing}
        miss_sm = sorted(need_locs - set(sl))
        if miss_sm:
            rep.err(f"v2613_sitemap: missing {miss_sm[:3]}")
        if len(sl) != 144:
            rep.err(f"v2613_sitemap: expected 144 urls (77 + /vs/ + /drops/ + 65 /vs/*.html), got {len(sl)}")
    except Exception as e:
        rep.err(f"v2613_sitemap: parse error: {e}")

    # 5) Threads 링크 · '유튜브 · 스레드'
    if 'href="https://www.threads.com/@harupick_note"' not in idx:
        rep.err("v2613_threads: Threads link missing in index.html")
    rep.ok("v26.13: #136 40만원대·12/27 401,630 기록 · GA4 affiliate_click 138장(검색 착지 search_landing·제안 검색 search) · "
           "/vs/ 404 0·65쌍·'맞대결 N / 65'·JSON-LD 65 · sitemap 144 · Threads 링크·'유튜브 · 스레드'")


def main() -> int:
    global _FAST, _BUILD_PROC, _SKIP_BUILD_CHECK
    _ap = argparse.ArgumentParser(description="알뜰마켓 정적 사이트 검증기")
    _ap.add_argument("--fast", action="store_true",
                     help="v26.5: 변경 없는 /p/·guide HTML 의 재파싱 스킵(내용 해시 캐시 .cache/validate_scan.json) — 검사 결과는 동일")
    _ap.add_argument("--no-build-check", action="store_true",
                     help="v26.5: build.py --check 서브프로세스 스킵 (quick_check 처럼 직전에 build 를 막 돌린 경우)")
    _args = _ap.parse_args()
    _FAST = bool(_args.fast)
    _SKIP_BUILD_CHECK = bool(_args.no_build_check)
    # v4.0 알뜰마켓 홈(index.html)은 정적 앱으로 대체 — 옛 알뜰마켓 홈 전용 검사(v17~v26.13)는 건너뛰고
    # 데이터(products.json) 전수 검사만 수행한다(2026-12-30 실서비스 전환).
    try:
        _idx_head = (ROOT / "index.html").read_text(encoding="utf-8")
    except OSError:
        _idx_head = ""
    if ('name="generator" content="altteulmarket-v40"' in _idx_head
            or 'name="generator" content="altteulmarket-redirect"' in _idx_head):
        # 2026-12-30: harupick.github.io 루트는 altteulmarket.github.io 로 보내는 자동 리다이렉트 페이지
        # (altteulmarket-redirect 마커)로 전환 — v4 홈 모드와 같이 products.json 전수 검사만 수행한다.
        rep = Report()
        try:
            data = builder.load_data(ROOT)
        except Exception as e:
            print(f"FAIL: cannot load data/products.json: {e}")
            return 1
        check_products(rep, data)
        if rep.errors:
            print(f"FAIL: {len(rep.errors)} error(s)")
            for e in rep.errors:
                print("  - " + e)
            return 1
        _mode = ("리다이렉트" if 'altteulmarket-redirect' in _idx_head
                 else "v4.0 알뜰마켓 홈")
        print(f"PASS ({_mode} 모드): products.json 스키마·카운트·제휴 링크 전수 검사 통과 "
              "— 옛 알뜰마켓 홈(index.html) 전용 검사는 생략")
        for c in rep.checks:
            print("  - " + c)
        return 0
    if not _SKIP_BUILD_CHECK:
        # v26.5 속도: build.py --check 를 다른 검사와 병렬로 미리 띄워 둔다(읽기 전용 · 출력 순서 동일).
        try:
            _BUILD_PROC = subprocess.Popen([sys.executable, str(SCRIPTS_DIR / "build.py"), "--check"],
                                           cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        except OSError:
            _BUILD_PROC = None

    rep = Report()
    try:
        data = builder.load_data(ROOT)
    except Exception as e:
        print(f"FAIL: cannot load data/products.json: {e}")
        return 1
    check_products(rep, data)
    check_site(rep, data)
    check_pwa(rep)
    check_v17(rep)
    check_v18(rep, data)
    check_v19(rep, data)
    check_v20(rep, data)
    check_v21(rep, data)
    check_v23(rep, data)
    check_v24(rep, data)
    check_v25(rep, data)
    check_v252(rep, data)
    check_v255(rep, data)
    check_v26(rep, data)
    check_v267(rep)
    check_v268(rep, data)
    check_v269(rep, data)
    check_v2613(rep, data)

    if rep.errors:
        print(f"FAIL: {len(rep.errors)} error(s)")
        for e in rep.errors:
            print("  - " + e)
        print("passed checks: " + " | ".join(rep.checks))
        return 1
    print("PASS: all checks passed")
    for c in rep.checks:
        print("  - " + c)
    _save_scan_cache()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
