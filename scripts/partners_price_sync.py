#!/usr/bin/env python3
"""partners_price_sync.py — 쿠팡 파트너스 공식 API 기반 안전한 가격·기준일 갱신기

특징
  · 환경변수 COUPANG_ACCESS_KEY / COUPANG_SECRET_KEY 가 있을 때만 실제 API 호출
  · 키가 없으면 자동으로 안내만 출력하고 종료 (--dry-run 지원)
  · API로 실제 확인된 상품만 price / priceText / updatedAt(오늘 KST) 갱신
  · 미확인 상품은 기존 값과 기존 updatedAt을 절대 덮어쓰지 않음
  · Search API 호출 제한을 지키기 위해 기본 회차당 최대 10회(--max-calls 10)
  · 시크릿은 코드·로그 어디에도 출력하지 않음

사용법
  python3 scripts/partners_price_sync.py --dry-run
  COUPANG_ACCESS_KEY=... COUPANG_SECRET_KEY=... python3 scripts/partners_price_sync.py --max-calls 10
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_PATH = ROOT / "data" / "products.json"
HISTORY_PATH = ROOT / "data" / "price-history.json"
API_DOMAIN = "https://api-gateway.coupang.com"
KST = timezone(timedelta(hours=9))


def today_kst() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


def generate_hmac(method: str, path: str, query: str, access_key: str, secret_key: str) -> str:
    signed_date = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
    message = f"{signed_date}{method}{path}{query}"
    signature = hmac.new(
        secret_key.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={signed_date}, signature={signature}"


def search_product(keyword: str, access_key: str, secret_key: str, limit: int = 10) -> list[dict]:
    path = "/v2/providers/affiliate_open_api/apis/openapi/products/search"
    query = urllib.parse.urlencode({"keyword": keyword, "limit": str(limit)})
    url = f"{API_DOMAIN}{path}?{query}"
    auth = generate_hmac("GET", path, query, access_key, secret_key)
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": auth,
            "Content-Type": "application/json;charset=UTF-8",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return (payload.get("data") or {}).get("productData") or []


def pick_oldest(products: list[dict], limit: int) -> list[dict]:
    return sorted(
        products,
        key=lambda p: (str(p.get("updatedAt") or ""), str(p.get("code") or "")),
    )[:limit]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-calls", type=int, default=10, help="회차당 최대 Search API 호출 수 (기본 10)")
    ap.add_argument("--dry-run", action="store_true", help="네트워크 호출 없이 대상 우선순위만 확인")
    ap.add_argument("--apply", action="store_true", help="실제 확인된 항목을 products.json / price-history.json에 저장")
    args = ap.parse_args()

    pd = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8"))
    products = pd.get("products", [])
    targets = pick_oldest(products, max(1, min(args.max_calls, 10)))

    print(f"[partners_price_sync] total={len(products)} today={today_kst()} targets={len(targets)}")
    for p in targets:
        print(f"  - #{p.get('code')} ({p.get('updatedAt')}) {p.get('price'):,}원 | {p.get('name', '')[:45]}")

    access_key = os.environ.get("COUPANG_ACCESS_KEY", "").strip()
    secret_key = os.environ.get("COUPANG_SECRET_KEY", "").strip()

    if args.dry_run or not access_key or not secret_key:
        if not access_key or not secret_key:
            print("[partners_price_sync] COUPANG_ACCESS_KEY / COUPANG_SECRET_KEY 미설정 — API 호출을 건너뜁니다. (기존 가격·updatedAt 유지)")
        else:
            print("[partners_price_sync] --dry-run 완료 (네트워크 0회)")
        return 0

    today = today_kst()
    updated = 0
    matched_history: dict[str, int] = {}

    for p in targets:
        kw = str(p.get("name") or "").split(",")[0].strip()
        if not kw:
            continue
        try:
            items = search_product(kw, access_key, secret_key, limit=10)
        except Exception as exc:
            print(f"  [WARN] #{p.get('code')} API 호출 실패: {type(exc).__name__}")
            continue

        pid_target = str(p.get("productId") or "")
        match = None
        if pid_target:
            match = next((x for x in items if str(x.get("productId")) == pid_target), None)
        if not match and items:
            # productId가 아직 없을 때는 동일 브랜드·이름 부분일치 시에만 보수적 채택
            brand = str(p.get("brand") or "").strip().lower()
            first = items[0]
            fname = str(first.get("productName") or "").lower()
            if brand and brand in fname and isinstance(first.get("productPrice"), int) and first["productPrice"] > 0:
                match = first

        if not match:
            print(f"  [SKIP] #{p.get('code')} 일치 상품 미확인 (기존 값 유지)")
            continue

        new_price = int(match["productPrice"])
        if new_price <= 0:
            continue
        p["price"] = new_price
        p["priceText"] = f"{new_price:,}원"
        p["updatedAt"] = today
        if match.get("productId") and not p.get("productId"):
            p["productId"] = str(match["productId"])
        matched_history[p["id"]] = new_price
        updated += 1
        print(f"  [OK] #{p.get('code')} -> {new_price:,}원 (updatedAt={today})")

    if updated > 0 and args.apply:
        pd["updatedAt"] = today
        PRODUCTS_PATH.write_text(json.dumps(pd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if HISTORY_PATH.exists():
            ph = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            ph.setdefault("history", {}).setdefault(today, {}).update(matched_history)
            ph["updatedAt"] = today
            if today not in ph.setdefault("dates", []):
                ph["dates"].append(today)
                ph["dates"].sort()
            HISTORY_PATH.write_text(json.dumps(ph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[partners_price_sync] 저장 완료: {updated}건 갱신")
    else:
        print(f"[partners_price_sync] 완료: 확인={updated}건 (저장={'아니오' if not args.apply else '갱신 0건'})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
