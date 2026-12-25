#!/usr/bin/env python3
"""하루픽 1,000종 속도 개선 엔진 공통 상수·헬퍼.

split_catalog.py · fast_validate.py · lru_queue.py · merge_wave.py 가 함께 쓴다.
(표준 라이브러리만 사용 — Python 3.12)

규칙 출처(읽기 전용 참조): work/harupick-shop-git/scripts/validate.py
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

KST = timezone(timedelta(hours=9))
SITE = "https://harupick.github.io"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
COUPANG_RE = re.compile(r"^https://link\.coupang\.com/a/[A-Za-z0-9]+$")
COUPANG_PRODUCT_RE = re.compile(r"coupang\.com/(?:vp/)?products/(\d+)")
PHONE_RE = re.compile(r"(?<!\d)01[016789][-.\s]\d{3,4}[-.\s]\d{4}(?!\d)")

# validate.py HARD_FORBIDDEN 과 동일 + Wave 1 지침의 추가 금지어
HARD_FORBIDDEN = ["최저가", "역대 최저", "땡처리", "가격 오류", "수수료 1%"]
WAVE_FORBIDDEN = ["가격 하락", "안 사면 후회"]
ALL_FORBIDDEN = HARD_FORBIDDEN + WAVE_FORBIDDEN
PERSONAL = ["rjsdn0529", "김범준", "010-"]

PASS_TAGS = ("noise", "consumables", "app", "space", "clean")
SITUATIONS = ("studio", "parents", "desk", "camping")
TOSS_HOSTS = ("toss.im", "toss.shopping", "tossplace.com")

# 금지 상품(제휴 규정): 스마트폰 본체(1%), 기프트카드·상품권(0%), 유상보증(0%)
BANNED_ITEM_PATTERNS = [
    (re.compile(r"기프트\s*카드|기프트카드|상품권|금액권|e-?쿠폰", re.I), "giftcard"),
    (re.compile(r"유상\s*보증|연장\s*보증|보증\s*연장|케어\s*플러스|애플\s*케어|삼성\s*케어", re.I), "warranty"),
    (re.compile(r"아이폰\s*\d|iphone\s*\d|갤럭시\s*(?:S|Z)\s*\d|갤럭시\s*(?:울트라|플립|폴드)|스마트폰\s*본체", re.I), "smartphone"),
]

# validate.py AD_FIELDS — 병합 결과가 100% 갖춰야 하는 상품 필드
AD_FIELDS = [
    "id", "cat", "catLabel", "kind", "name", "link", "img", "imgUrl", "search",
    "priceText", "meta", "badges", "buttons", "imgAlt", "detailPage",
    "brand", "price", "unitPrice", "reviews", "fit", "con", "updatedAt",
    "tags", "tagStyles", "band", "priceClass", "passTags", "situations",
]


def now_kst() -> datetime:
    return datetime.now(KST)


def today_kst() -> str:
    return now_kst().strftime("%Y-%m-%d")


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


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def read_json(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


# ---------------------------------------------------------------------------
# 상품/텍스트 정규화
# ---------------------------------------------------------------------------
def normalize_title(title: str) -> str:
    """제목 비교용 키: NFKC · 소문자 · 괄호 제거 · 영숫자/한글만."""
    if not isinstance(title, str):
        return ""
    s = unicodedata.normalize("NFKC", title).lower()
    s = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", s)
    s = re.sub(r"[^0-9a-z가-힣]+", "", s)
    return s


def core_title(title: str) -> str:
    """옵션 꼬리(첫 쉼표 이후)를 떼어낸 핵심 제목 키.

    예) '코멧 홈 와이어 리빙박스 66L, 그레이, 6개' → '코멧홈와이어리빙박스66l'
    같은 상품의 옵션만 다른 중복 후보를 잡기 위한 보조 키.
    """
    if not isinstance(title, str):
        return ""
    head = re.split(r"[,，]", title, 1)[0]
    return normalize_title(head)


def check_forbidden(text: str) -> list[dict]:
    """금지어·개인정보 토큰 검사. [{kind, token}] 반환."""
    hits: list[dict] = []
    if not text:
        return hits
    for w in ALL_FORBIDDEN:
        if w in text:
            hits.append({"kind": "forbidden", "token": w})
    for w in PERSONAL:
        if w.lower() in text.lower():
            hits.append({"kind": "personal", "token": w})
    for m in PHONE_RE.finditer(text):
        hits.append({"kind": "personal", "token": m.group(0)})
    return hits


def banned_item_reason(name: str) -> str | None:
    for pat, tag in BANNED_ITEM_PATTERNS:
        if pat.search(name or ""):
            return tag
    return None


def extract_coupang_ids(url: str | None) -> tuple[str | None, str | None]:
    """쿠팡 상품 URL(또는 query 가 붙은 리다이렉트 URL)에서 (productId, itemId)."""
    if not isinstance(url, str) or not url:
        return None, None
    pid = iid = None
    m = COUPANG_PRODUCT_RE.search(url)
    if m:
        pid = m.group(1)
    try:
        qs = parse_qs(urlparse(url).query)
    except Exception:
        qs = {}
    if qs.get("itemId"):
        iid = qs["itemId"][0]
    if qs.get("productId"):
        pid = qs["productId"][0]
    return pid, iid


# ---------------------------------------------------------------------------
# verify_cache.json (fast_validate.py 가 생성) 로더
# ---------------------------------------------------------------------------
def load_verify_cache(path: Path) -> dict:
    """{url: {checked_at, status, ok, location_pid, location_iid, lptag, ...}}"""
    d = read_json(path, None)
    if not isinstance(d, dict):
        return {}
    entries = d.get("entries")
    if isinstance(entries, dict):
        return entries
    # 맨몸 dict 형태도 허용
    if all(isinstance(v, dict) for v in d.values()):
        return {k: v for k, v in d.items() if isinstance(v, dict)}
    return {}


def resolve_identity_from_cache(link: str | None, cache: dict, item: dict | None = None) -> dict:
    """상품의 (productId, itemId) 를 필드 → coupangSourceUrl → verify_cache 순으로 해석."""
    out = {"productId": None, "itemId": None, "source": None}
    if isinstance(item, dict):
        for k in ("productId", "pid"):
            if item.get(k):
                out["productId"] = str(item[k])
                out["source"] = "field"
                break
        for k in ("itemId", "iid"):
            if item.get(k):
                out["itemId"] = str(item[k])
                out["source"] = out["source"] or "field"
                break
        for k in ("coupangSourceUrl", "sourceUrl"):
            if item.get(k):
                p, i = extract_coupang_ids(item[k])
                if p and not out["productId"]:
                    out["productId"] = p
                    out["source"] = "sourceUrl"
                if i and not out["itemId"]:
                    out["itemId"] = i
                    out["source"] = out["source"] or "sourceUrl"
    if link and isinstance(cache, dict):
        ent = cache.get(link)
        if isinstance(ent, dict):
            if ent.get("location_pid") and not out["productId"]:
                out["productId"] = str(ent["location_pid"])
                out["source"] = out["source"] or "verify_cache"
            if ent.get("location_iid") and not out["itemId"]:
                out["itemId"] = str(ent["location_iid"])
                out["source"] = out["source"] or "verify_cache"
    return out


def load_existing_identities(repo: Path, data: dict, cache: dict, work_dir: Path | None = None) -> dict:
    """기존 products.json 상품의 중복 판정용 신원 집합.

    - ids / links / titles / core_titles: products.json(정보 글 포함)에서 직접
    - pids / iids: 상품 필드(productId/itemId) + coupangSourceUrl +
      verify_cache 리다이렉트 해석 + work/.scratch_existing_pids.json +
      work/link-audit-20261223/results.json (있으면)
    """
    ids = set()
    links = set()
    titles = set()
    core_titles = set()
    pids = set()
    iids = set()
    link_to_id = {}
    for it in data.get("products", []) + data.get("info", []):
        if isinstance(it.get("id"), str):
            ids.add(it["id"])
        link = it.get("link")
        if isinstance(link, str):
            links.add(link)
            link_to_id[link] = it.get("id")
        if it.get("name"):
            titles.add(normalize_title(it["name"]))
            ct = core_title(it["name"])
            if ct:
                core_titles.add(ct)
        if it.get("kind") == "ad":
            ident = resolve_identity_from_cache(link, cache, it)
            if ident["productId"]:
                pids.add(ident["productId"])
            if ident["itemId"]:
                iids.add(ident["itemId"])

    if work_dir is not None:
        scratch = work_dir / ".scratch_existing_pids.json"
        if scratch.is_file():
            try:
                for p in json.loads(scratch.read_text(encoding="utf-8")):
                    pids.add(str(p))
            except Exception:
                pass
        audit = work_dir / "link-audit-20261223" / "results.json"
        if audit.is_file():
            try:
                for r in json.loads(audit.read_text(encoding="utf-8")):
                    if isinstance(r, dict) and r.get("loc"):
                        p, i = extract_coupang_ids(r["loc"])
                        if p:
                            pids.add(p)
                        if i:
                            iids.add(i)
            except Exception:
                pass
    return {
        "ids": ids, "links": links, "titles": titles, "core_titles": core_titles,
        "pids": pids, "iids": iids, "link_to_id": link_to_id,
    }


def toss_url_of(p: dict | None) -> str | None:
    if not isinstance(p, dict):
        return None
    t = p.get("toss")
    if isinstance(t, dict) and isinstance(t.get("url"), str) and t["url"]:
        return t["url"]
    return None


def checked_date_of(p: dict) -> str | None:
    """상품의 '마지막 확인일'. updatedAt 과 toss.checkedDate 중 더 오래된 날짜(점검 시급도 기준)."""
    vals = []
    if valid_date(p.get("updatedAt")):
        vals.append(p["updatedAt"])
    t = p.get("toss")
    if isinstance(t, dict) and valid_date(t.get("checkedDate")):
        vals.append(t["checkedDate"])
    return min(vals) if vals else None


def price_trends(hist: dict) -> dict:
    """build.py 와 같은 규칙: 날짜 2일 이상 + 직전 기록 대비 변동 시 {id: delta}."""
    dates = sorted(d for d in (hist.get("dates") or []) if isinstance(d, str)) if isinstance(hist, dict) else []
    if len(dates) < 2:
        return {}, None
    history = hist.get("history") or {}
    latest = dates[-1]
    prev = dates[-2]
    out = {}
    for pid, rec in (history.get(latest) or {}).items():
        prow = (history.get(prev) or {}).get(pid)
        p_new = rec.get("price") if isinstance(rec, dict) else None
        p_old = prow.get("price") if isinstance(prow, dict) else None
        if isinstance(p_new, (int, float)) and not isinstance(p_new, bool) and \
           isinstance(p_old, (int, float)) and not isinstance(p_old, bool) and p_new != p_old:
            out[pid] = p_new - p_old
    return out, latest


def sync_counts(data: dict) -> dict:
    """build.py 의 sync_counts 와 동일: counts·categories[].count 재계산."""
    products = data.get("products", [])
    info = data.get("info", [])
    cats = data.get("categories", [])
    cc = {c["id"]: 0 for c in cats}
    for it in products + info:
        if it.get("cat") in cc:
            cc[it["cat"]] += 1
    data["counts"] = {
        "products": len(products),
        "info": len(info),
        "total": len(products) + len(info),
        "categories": len(cats),
    }
    for c in cats:
        c["count"] = cc[c["id"]]
    return data
