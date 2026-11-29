"""네이버 검색 오픈API(블로그 검색) 클라이언트와 노출 순위 확인.

발급: https://developers.naver.com → 애플리케이션 등록 → '검색' API 선택
환경변수 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 에 넣어 사용한다.

한계: 오픈API 결과는 통합검색 화면(스마트블록·AI브리핑)과 순서가 다를 수 있다.
통합검색 화면 기준 노출은 Uplika의 scan_naver_blog_visibility로 교차 확인할 것.
"""
from __future__ import annotations

import html
import os
import re
import time

import requests

API = "https://openapi.naver.com/v1/search/blog.json"


def _clean(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def search_blog(query: str, display: int = 30, start: int = 1, sort: str = "sim") -> list[dict]:
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if not cid or not sec:
        raise RuntimeError("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET 환경변수가 필요합니다.")
    r = requests.get(API, params={"query": query, "display": display, "start": start, "sort": sort},
                     headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}, timeout=15)
    r.raise_for_status()
    time.sleep(0.3)
    out = []
    for i, it in enumerate(r.json().get("items", []), start=start):
        link = it.get("link", "")
        m = re.search(r"blog\.naver\.com/([^/?]+)/?(\d+)?", link)
        out.append({
            "rank": i,
            "title": _clean(it.get("title", "")),
            "blogger": it.get("bloggername", ""),
            "blog_id": m.group(1) if m else "",
            "log_no": (m.group(2) if m and m.group(2) else ""),
            "link": link,
            "postdate": it.get("postdate", ""),
            "desc": _clean(it.get("description", "")),
        })
    return out


def rank_of(query: str, blog_id: str, depth: int = 100) -> dict:
    """키워드 검색 상위 depth위 안에서 내 블로그 글의 순위를 찾는다."""
    found = []
    for start in range(1, depth + 1, 100 if depth > 100 else depth):
        for it in search_blog(query, display=min(100, depth), start=start):
            if it["blog_id"].lower() == blog_id.lower():
                found.append(it)
        break
    return {"query": query, "blog_id": blog_id, "hits": found, "best": found[0]["rank"] if found else None}


def top_competitors(query: str, n: int = 10) -> list[dict]:
    """키워드 상위 n개 글(경쟁 글) 목록. analyze compare 입력으로 쓴다."""
    return search_blog(query, display=n)
