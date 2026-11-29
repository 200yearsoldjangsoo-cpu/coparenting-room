"""원고 조립기: 작가 에이전트가 쓴 '원고 JSON'을 Uplika 네이버 블로그 마크다운으로 바꾼다.

- 서식(글씨 크기·강조색·구분선·표 머리 색)은 data/style.json 한 곳에서 관리
- 관련 글 내부 링크 자동 추천(기존 글 제목·태그와 키워드 겹침 기준)
- 브랜드커넥트/쇼핑커넥트 링크 블록 + 경제적 이해관계 표기 자동 삽입
- 크리에이터샵(육아템 모음) 유도 블록 삽입

원고 JSON 형식은 templates/draft_example.json 참고.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_STYLE = {
    "point": "{.size=19 .color=#2f6b52}",      # 강조 문장(핵심 한 줄)
    "divider": "--- {.line4}",
    "table": "{.table1 .headbg=#eeeeee}",
    "caption": "{.size=13 .color=#888888}",
    "disclosure": "{.size=13 .color=#888888}",
}
ZW = "​"  # 스마트에디터 빈 줄


def related_posts(keywords: list[str], history: list[dict], k: int = 2, exclude_title: str = "") -> list[dict]:
    scored = []
    kws = [w for w in keywords if w]
    for h in history:
        if h.get("title") == exclude_title or not h.get("url"):
            continue
        hay = h.get("title", "") + " " + " ".join(h.get("tags", []))
        s = sum(2 if w in h.get("title", "") else 1 for w in kws if w in hay)
        if s:
            scored.append((s, h))
    scored.sort(key=lambda x: -x[0])
    return [h for _, h in scored[:k]]


def build(draft: dict, history: list[dict] | None = None, style: dict | None = None, shop: dict | None = None) -> str:
    st = {**DEFAULT_STYLE, **(style or {})}
    L: list[str] = []

    def blank():
        L.append(ZW)

    if draft.get("cover"):
        L.append(f"![](media:{draft['cover']})")
        blank()
    for line in draft.get("intro", []):
        L.append(line)
    blank()
    if draft.get("point"):
        L.append(f"{draft['point']} {st['point']}")
        blank()

    rel = related_posts(draft.get("keywords", []), history or [], k=2, exclude_title=draft.get("title", ""))
    for i, sec in enumerate(draft.get("sections", [])):
        L.append(st["divider"])
        L.append(f"### {sec['heading']}")
        blank()
        for blk in sec.get("blocks", []):
            t = blk.get("type")
            if t == "text":
                L.extend(blk["lines"])
                blank()
            elif t == "point":
                L.append(f"{blk['text']} {st['point']}")
                blank()
            elif t == "photo":
                L.append(f"![](media:{blk['id']})")
                if blk.get("caption"):
                    L.append(f"{blk['caption']} {st['caption']}")
                blank()
            elif t == "photos":
                L.append("@group(" + ", ".join(f"media:{x}" for x in blk["ids"]) + ")")
                if blk.get("caption"):
                    L.append(f"{blk['caption']} {st['caption']}")
                blank()
            elif t == "table":
                if blk.get("title"):
                    L.append(blk["title"])
                L.append("| " + " | ".join(blk["head"]) + " |")
                L.append("|" + "---|" * len(blk["head"]))
                for r in blk["rows"]:
                    L.append("| " + " | ".join(r) + " |")
                L.append(st["table"])
                blank()
            elif t == "brand":  # 브랜드커넥트·쇼핑커넥트 상품 링크
                L.append(f"[{blk['label']}]({blk['url']})")
                blank()
        # 관련 글은 본문 중간(두 번째 섹션 끝)에 문맥 링크로 1개
        if i == 1 and rel:
            h = rel[0]
            L.append(f"{draft.get('related_lead', '같이 보면 좋은 글')}: [{h['title']}]({h['url']})")
            blank()

    L.append(st["divider"])
    for line in draft.get("outro", []):
        L.append(line)
    blank()
    if len(rel) > 1:
        L.append(f"[{rel[1]['title']}]({rel[1]['url']})")
        blank()
    if shop and shop.get("url") and draft.get("shop_cta", True):
        L.append(shop.get("cta", "단이한테 실제로 써보고 남긴 것만 모아둔 곳이에요"))
        L.append(f"[{shop.get('label', '리얼맘픽 육아템 모음')}]({shop['url']})")
        blank()
    has_paid = any(b.get("type") == "brand" for s in draft.get("sections", []) for b in s.get("blocks", [])) or bool(shop and shop.get("url") and draft.get("shop_cta", True))
    if has_paid:
        L.append(f"{draft.get('disclosure', '이 글의 일부 링크로 구매하시면 판매처로부터 소정의 수수료를 받을 수 있어요. 제품은 직접 구매해서 썼어요.')} {st['disclosure']}")
    if draft.get("sponsored"):
        L.insert(0, f"{draft['sponsored']} {st['disclosure']}")
    return "\n".join(L)


def run(draft_path: str, out_path: str, history_path: str = "", style_path: str = "", shop_path: str = "") -> str:
    draft = json.loads(Path(draft_path).read_text(encoding="utf-8"))
    hist = json.loads(Path(history_path).read_text(encoding="utf-8")) if history_path else []
    style = json.loads(Path(style_path).read_text(encoding="utf-8")) if style_path else None
    shop = json.loads(Path(shop_path).read_text(encoding="utf-8")) if shop_path else None
    md = build(draft, hist, style, shop)
    meta = f"title: {draft.get('title','')}\nmain_kw: {draft.get('main_kw','')}\ntags: {', '.join(draft.get('tags', []))}\n---\n"
    Path(out_path).write_text(meta + md, encoding="utf-8")
    return md
