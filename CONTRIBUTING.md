# 하루픽 사이트 기여 가이드 (리코·코코 공통)

하루픽 사이트는 **단일 원본(`data/products.json`) → 자동 빌드(`scripts/build.py`) → 검증(`scripts/validate.py`)** 흐름으로 운영합니다.

## 상품 추가·가격 수정 흐름

1. `index.html`을 직접 고치지 말고 `data/products.json`만 수정합니다.
   - 광고 상품은 `products[]`, 정보 글은 `info[]`, 카테고리는 `categories[]`에 넣습니다.
   - 상품 필드 예: `id`, `cat`, `name`, `brand`, `price`, `priceText`, `reviews`, `fit`, `con`, `link`(쿠팡 단축 링크), `img`, `tags`, `meta`, `search`, `badges`, `buttons`, `detailPage` 등.
   - 새 상품에 `/p/{id}.html` 단독 페이지를 함께 만들면 `detailPage: true`로 표시합니다. (홈 카드·가이드에 `상세 비교` 링크가 자동 연결됩니다.)
2. `python3 scripts/build.py`를 실행합니다. (Python 3 표준 라이브러리만 사용, 외부 패키지 없음)
   - `index.html`의 상품 선반·JSON-LD·카운트·상단/하단 제휴 고지, `sitemap.xml`, `guide/*.html`의 `/p/` 상세 링크, `data/products.json`의 `counts`를 다시 계산해 기록합니다.
   - 두 번 돌려도 결과가 같습니다(멱등). `python3 scripts/build.py --check`로 최신 상태인지 확인할 수 있습니다.
3. `python3 scripts/validate.py`로 검증합니다. 통과(exit 0)해야 PR을 올립니다.
   - CI(`.github/workflows/validate.yml`)가 `push`/`pull_request`마다 같은 검증을 자동 실행합니다.
4. 브랜치에 커밋 → PR 작성 → 검증 통과 후 머지합니다. (main 직접 푸시보다 PR 권장)

## 반드시 지킬 것

- `index.html` 직접 편집 금지 — 표시는 `data/products.json`에서 바꾸고 `build.py`로 재생성합니다. (예외: `scripts/build.py`가 다루지 않는 레이아웃·JS 수정은 가능하지만 BUILD 마커와 보호 요소는 유지)
- 보호 대상 삭제·훼손 금지: `google1e5d11ba7a3a1269.html`, `naver154840d21e8ed106ba0238bd2286e79d.html`, `robots.txt`, `.nojekyll`, `img/`, `en/index.html`, `zh/index.html`.
- 상단 `#topDisclosure`, 고객센터 `#support`(`https://forms.gle/VxDvQ4DoahFLjwPcA`), `color-scheme: light only`, `og-cover.png?v=4`, v9 디자인(이모지 0, `#141414`/`#E6E6E2`/`#2C4A6E`, `tabular-nums`, `#qClear`, `↑`) 유지.
- 금지어: `최저가`, `역대 최저`, `땡처리`, `가격 오류`, `수수료 1%`. 개인정보(`rjsdn0529`, `김범준`, `010-`) 노출 금지.
- 쿠팡 링크는 기존 고유 링크를 그대로 보존합니다. `https://link.coupang.com/a/...` 형식, 중복 URL 금지.
- JSON-LD의 `brand`·`description`(`fit + " " + con`)·`offers.availability: InStock` 유지. 없는 평점·리뷰·배송/반품 정책은 지어내지 않습니다.
- `en/index.html`, `zh/index.html`은 이 파이프라인 범위 밖입니다(건드리지 않음).

## 토스쇼핑 쉐어링크(멀티 스토어) 붙일 때

- `data/products.json`의 해당 상품에 `"toss": {"url": "https://toss.im/...", "price": 18900, "checkedDate": "2026-12-24"}` 한 줄만 추가하고 `python3 scripts/build.py` → `python3 scripts/validate.py`를 돌리면 됩니다.
- 선택값 `"shippingFee": 0`, `"delivery": "무료배송"`을 함께 넣으면 단순 상품가가 아니라 실결제 체감가(`price + shippingFee`) 기준으로 `더 저렴` 배지가 붙고 짧은 배송 라벨이 표시됩니다.
- 토스 링크가 1개 이상 생기면 상·하단 제휴 고지가 자동으로 "쿠팡 파트너스·토스쇼핑 쉐어링크"로 바뀝니다. 실제 링크·가격 확인 전에는 절대 가짜 URL/가격을 넣지 마세요. `toss`는 없거나 `null`이면 기존 쿠팡 버튼만 렌더링됩니다.

## 가격 변동 시그널

- `data/price-history.json`은 매일 `history["YYYY-MM-DD"]` 스냅샷을 추가하는 방식입니다. 날짜 기록이 2일 이상 쌓이고 직전 기록과 가격이 다르면 카드에 `이전 대비 ▼N원` / `▲N원`이 자동 표시됩니다. Day-1뿐이면 아무것도 표시되지 않습니다.
