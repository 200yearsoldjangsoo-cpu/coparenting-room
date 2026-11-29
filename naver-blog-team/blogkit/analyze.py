"""블로그 진단·비교 엔진.

입력: reader.Post 목록(내 블로그, 비교 블로그)
출력: 지표 dict + 마크다운 보고서(문제점·개선점)

지표는 네이버가 공개한 점수가 아니라 이 도구의 자체 기준이다. 기준값은 THRESHOLDS 에서 조정한다.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from statistics import median

from .reader import Post

THRESHOLDS = {
    "burst_window_min": 60,      # 이 시간(분) 안에
    "burst_count": 3,            # 이 개수 이상 발행하면 '몰아 발행'
    "max_posts_per_day": 2,
    "dup_title_ratio": 0.72,     # 제목 유사도 이 이상이면 중복 의심
    "min_images": 8,
    "min_chars": 1500,
    "affiliate_max_ratio": 0.15, # 제휴 링크 포함 글 비율 상한
}

AFFILIATE_PAT = re.compile(r"link\.coupang\.com|coupa\.ng|ali\.ski|s\.click\.aliexpress|naver\.me|brandconnect|smartstore\.naver\.com|adcr\.naver\.com", re.I)
COUPANG_PAT = re.compile(r"link\.coupang\.com|coupa\.ng", re.I)
INTENT_WORDS = ["후기", "가격", "비교", "추천", "방법", "언제", "시기", "사이즈", "차이", "정리", "준비물", "주의", "효과", "증상", "몇", "어떻게", "왜"]


def _dt(s: str) -> datetime | None:
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def title_skeleton(t: str) -> str:
    """제목 골격: 숫자→#, 한글 단어→가, 구분기호 유지. 같은 골격이 반복되면 템플릿 제목."""
    t = re.sub(r"\d+[,\d]*", "#", t)
    t = re.sub(r"[가-힣A-Za-z]+", "가", t)
    return re.sub(r"\s+", " ", t).strip()


def cadence(posts: list[Post]) -> dict:
    ts = sorted(d for d in (_dt(p.published) for p in posts) if d)
    if len(ts) < 2:
        return {"posts": len(ts)}
    span_days = max((ts[-1] - ts[0]).total_seconds() / 86400, 1)
    per_day = Counter(d.date().isoformat() for d in ts)
    bursts = []
    w = timedelta(minutes=THRESHOLDS["burst_window_min"])
    i = 0
    for j in range(len(ts)):
        while ts[j] - ts[i] > w:
            i += 1
        if j - i + 1 >= THRESHOLDS["burst_count"]:
            bursts.append((ts[i].isoformat(), j - i + 1))
    # 동일 시각(분 단위) 반복 = 예약 자동발행 흔적
    minute_of_day = Counter(d.strftime("%H:%M") for d in ts)
    gaps_h = [(b - a).total_seconds() / 3600 for a, b in zip(ts, ts[1:])]
    return {
        "posts": len(ts),
        "span_days": round(span_days, 1),
        "posts_per_month": round(len(ts) / span_days * 30, 1),
        "max_per_day": max(per_day.values()),
        "days_over_limit": sorted(d for d, c in per_day.items() if c > THRESHOLDS["max_posts_per_day"]),
        "bursts": _merge_bursts(bursts),
        "same_minute_top": minute_of_day.most_common(3),
        "median_gap_h": round(median(gaps_h), 1),
    }


def _merge_bursts(bursts):
    out = {}
    for start, n in bursts:
        key = start[:13]
        out[key] = max(out.get(key, 0), n)
    return [{"hour": k, "count": v} for k, v in sorted(out.items())]


def duplicates(posts: list[Post]) -> list[dict]:
    res = []
    for a in range(len(posts)):
        for b in range(a + 1, len(posts)):
            ta, tb = posts[a].title, posts[b].title
            r = SequenceMatcher(None, ta, tb).ratio()
            body_r = 0.0
            if posts[a].text and posts[b].text and len(posts[a].text) > 200 and len(posts[b].text) > 200:
                body_r = SequenceMatcher(None, posts[a].text[:1500], posts[b].text[:1500]).ratio()
            if r >= THRESHOLDS["dup_title_ratio"] or body_r >= 0.6:
                res.append({"a": ta, "b": tb, "title_sim": round(r, 2), "body_sim": round(body_r, 2),
                            "a_date": posts[a].published[:16], "b_date": posts[b].published[:16]})
    return res


def content_stats(posts: list[Post]) -> dict:
    with_body = [p for p in posts if p.char_count]
    aff = [p for p in posts if any(AFFILIATE_PAT.search(l) for l in p.links)]
    coup = [p for p in posts if any(COUPANG_PAT.search(l) for l in p.links)]
    skel = Counter(title_skeleton(p.title) for p in posts)
    top_skel, top_n = skel.most_common(1)[0] if skel else ("", 0)
    intent = sum(1 for p in posts if any(w in p.title for w in INTENT_WORDS))
    sep_titles = sum(1 for p in posts if re.search(r"[｜|]", p.title))
    return {
        "with_body": len(with_body),
        "median_chars": int(median([p.char_count for p in with_body])) if with_body else None,
        "median_images": int(median([p.image_count for p in with_body])) if with_body else None,
        "low_image_posts": sum(1 for p in with_body if p.image_count < THRESHOLDS["min_images"]),
        "affiliate_ratio": round(len(aff) / len(posts), 2) if posts else 0,
        "coupang_posts": len(coup),
        "title_template_top": top_skel,
        "title_template_share": round(top_n / len(posts), 2) if posts else 0,
        "pipe_title_share": round(sep_titles / len(posts), 2) if posts else 0,
        "intent_title_share": round(intent / len(posts), 2) if posts else 0,
        "avg_title_len": round(sum(len(p.title) for p in posts) / len(posts), 1) if posts else 0,
        "categories": Counter(p.category for p in posts).most_common(),
        "avg_tags": round(sum(len(p.tags) for p in posts) / len(posts), 1) if posts else 0,
        "internal_link_posts": sum(1 for p in posts if any(f"blog.naver.com/{p.blog_id}" in l for l in p.links)),
    }


def analyze(posts: list[Post]) -> dict:
    return {"blog_id": posts[0].blog_id if posts else "", "cadence": cadence(posts),
            "content": content_stats(posts), "duplicates": duplicates(posts)}


def findings(m: dict) -> list[tuple[str, str, str]]:
    """(심각도, 문제, 개선책) 목록."""
    out = []
    c, s, d = m["cadence"], m["content"], m["duplicates"]
    if c.get("bursts"):
        b = ", ".join(f"{x['hour']}시대 {x['count']}건" for x in c["bursts"][:5])
        out.append(("높음", f"단시간 몰아 발행 흔적: {b}",
                    "하루 1건, 발행 시각을 사람 생활 패턴(예: 21~23시 사이 매번 다르게)으로 분산. 예약 대량 발행 중단."))
    if c.get("days_over_limit"):
        out.append(("높음", f"하루 {THRESHOLDS['max_posts_per_day']}건 초과 발행일 {len(c['days_over_limit'])}일: {', '.join(c['days_over_limit'][:6])}",
                    "회복 기간(최소 2~4주)에는 하루 1건 이하."))
    if d:
        out.append(("높음", f"제목·본문 유사 글 {len(d)}쌍 (예: '{d[0]['a'][:30]}' ↔ '{d[0]['b'][:30]}')",
                    "같은 주제·같은 사진 재발행 금지. 삭제 후 재발행 금지. 후속 글은 '새 정보(기간 경과·비교 대상 추가)'가 있을 때만."))
    if s["coupang_posts"]:
        out.append(("중간", f"쿠팡 파트너스 링크 포함 글 {s['coupang_posts']}건",
                    "회복 전까지 쿠팡 링크 제거 또는 중단. 수익 링크는 네이버 내부(브랜드커넥트·쇼핑커넥트)로 한정하고 경제적 이해관계 표기."))
    if s["affiliate_ratio"] > THRESHOLDS["affiliate_max_ratio"]:
        out.append(("중간", f"제휴·수익 링크 포함 글 비율 {int(s['affiliate_ratio']*100)}%",
                    f"{int(THRESHOLDS['affiliate_max_ratio']*100)}% 이하로. 정보·일상 글 비중을 늘린다."))
    if s["title_template_share"] >= 0.3 or s["pipe_title_share"] >= 0.5:
        out.append(("중간", f"제목 틀이 획일적(같은 골격 {int(s['title_template_share']*100)}%, '｜' 구분 제목 {int(s['pipe_title_share']*100)}%)",
                    "제목은 '검색어 + 내 경험 한 마디'로 짧게(25~35자). 골격을 매번 바꾼다. 키워드 나열형 꼬리(A·B·C) 제거."))
    if s["median_images"] is not None and s["median_images"] < THRESHOLDS["min_images"]:
        out.append(("중간", f"사진 중앙값 {s['median_images']}장", f"직접 찍은 사진 {THRESHOLDS['min_images']}~15장, 중복 사진 재사용 금지."))
    if s["median_chars"] is not None and s["median_chars"] < THRESHOLDS["min_chars"]:
        out.append(("낮음", f"본문 글자 수 중앙값 {s['median_chars']}자", "1,500~2,500자. 억지로 늘리지 말고 경험 디테일로 채운다."))
    if s["internal_link_posts"] == 0 and s["with_body"]:
        out.append(("낮음", "관련 글 내부 링크 없음", "글마다 같은 주제 내 글 1~2개를 문맥 속 링크로."))
    if s["intent_title_share"] < 0.3:
        out.append(("낮음", f"검색 의도어 포함 제목 {int(s['intent_title_share']*100)}%", "후기·가격·시기·사이즈·차이 등 검색 의도어를 제목 앞쪽에."))
    return out


def compare(mine: dict, other: dict) -> list[tuple[str, str, str, str]]:
    """(항목, 내 블로그, 비교 블로그, 해석)"""
    rows = []
    def g(m, a, b):
        return m[a].get(b)
    pairs = [
        ("월 발행 수", "cadence", "posts_per_month"),
        ("하루 최대 발행", "cadence", "max_per_day"),
        ("발행 간격 중앙값(시간)", "cadence", "median_gap_h"),
        ("본문 글자 수 중앙값", "content", "median_chars"),
        ("사진 수 중앙값", "content", "median_images"),
        ("제휴 링크 글 비율", "content", "affiliate_ratio"),
        ("제목 템플릿 반복률", "content", "title_template_share"),
        ("검색 의도어 제목 비율", "content", "intent_title_share"),
        ("평균 제목 길이", "content", "avg_title_len"),
        ("평균 태그 수", "content", "avg_tags"),
        ("내부 링크 글 수", "content", "internal_link_posts"),
    ]
    for label, sec, key in pairs:
        a, b = g(mine, sec, key), g(other, sec, key)
        note = ""
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b:
            diff = (a - b) / b
            if abs(diff) >= 0.3:
                note = "내가 더 많음" if diff > 0 else "내가 더 적음"
        rows.append((label, str(a), str(b), note))
    rows.append(("유사 글 쌍", str(len(mine["duplicates"])), str(len(other["duplicates"])), ""))
    return rows


def report_md(mine: dict, other: dict | None = None) -> str:
    L = [f"# 블로그 진단 보고서: {mine['blog_id']}", ""]
    L += ["## 1. 결론(우선순위 순 개선 과제)", "", "| 심각도 | 문제 | 개선책 |", "|---|---|---|"]
    for sev, prob, fix in findings(mine):
        L.append(f"| {sev} | {prob} | {fix} |")
    c, s = mine["cadence"], mine["content"]
    L += ["", "## 2. 발행 패턴", "", "| 항목 | 값 |", "|---|---|"]
    for k in ["posts", "span_days", "posts_per_month", "max_per_day", "median_gap_h"]:
        L.append(f"| {k} | {c.get(k)} |")
    L.append(f"| 몰아 발행 | {c.get('bursts')} |")
    L.append(f"| 같은 시각 반복 | {c.get('same_minute_top')} |")
    L += ["", "## 3. 콘텐츠 지표", "", "| 항목 | 값 |", "|---|---|"]
    for k, v in s.items():
        L.append(f"| {k} | {v} |")
    if mine["duplicates"]:
        L += ["", "## 4. 유사·중복 글", "", "| 글 A | 글 B | 제목 유사도 | 본문 유사도 |", "|---|---|---|---|"]
        for x in mine["duplicates"][:30]:
            L.append(f"| {x['a_date']} {x['a']} | {x['b_date']} {x['b']} | {x['title_sim']} | {x['body_sim']} |")
    if other:
        L += ["", f"## 5. 비교: {mine['blog_id']} vs {other['blog_id']}", "", "| 항목 | 내 블로그 | 비교 블로그 | 해석 |", "|---|---|---|---|"]
        for r in compare(mine, other):
            L.append("| " + " | ".join(r) + " |")
        L += ["", "### 비교 블로그에서 가져올 점", ""]
        if (other["content"].get("median_images") or 0) > (s.get("median_images") or 0):
            L.append(f"- 사진 수: 비교 블로그 중앙값 {other['content']['median_images']}장")
        if (other["content"].get("median_chars") or 0) > (s.get("median_chars") or 0):
            L.append(f"- 본문 길이: 비교 블로그 중앙값 {other['content']['median_chars']}자")
        if other["content"]["intent_title_share"] > s["intent_title_share"]:
            L.append(f"- 검색 의도어 제목 비율 {int(other['content']['intent_title_share']*100)}%")
        if (other["cadence"].get("max_per_day") or 0) < (c.get("max_per_day") or 0):
            L.append(f"- 발행 절제: 하루 최대 {other['cadence']['max_per_day']}건")
    L += ["", "> 지표 기준은 이 도구의 자체 기준이며 네이버 공식 점수가 아님."]
    return "\n".join(L)
