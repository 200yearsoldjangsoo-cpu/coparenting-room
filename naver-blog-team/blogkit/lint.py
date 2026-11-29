"""발행 전 검수기: 노출 위험 요소 + AI 말투 + 내 말투 이탈을 잡는다.

사용: python -m blogkit lint draft.md --voice data/voice_profile.json --history data/real_mompick.json
결과가 '차단' 1개라도 있으면 발행하지 않는다.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

# AI가 쓴 티가 나는 표현(한국어 블로그 기준). 필요하면 계속 추가.
AI_PHRASES = [
    "결론부터 말씀드리면", "결론부터 말하면", "정리하자면", "요약하자면", "한눈에 정리", "총정리",
    "도움이 되셨길", "도움이 되었으면", "도움이 되시길", "참고하시길 바랍니다", "참고하세요",
    "이 글에서는", "이번 포스팅에서는", "이 글에서 볼 수 있는 것", "알아보겠습니다", "살펴보겠습니다",
    "알아볼게요", "살펴볼게요", "소개해 드릴게요", "소개해드리겠습니다",
    "다양한", "효과적인", "중요한 점은", "핵심은", "꿀팁", "필수템", "강력 추천", "적극 추천",
    "~라고 할 수 있습니다", "라고 할 수 있어요", "것이 좋습니다", "하는 것이 중요합니다",
    "마무리하며", "마치며", "결론적으로", "종합적으로", "전반적으로", "무엇보다도",
    "첫째,", "둘째,", "셋째,", "고민이라면", "고민 중이라면", "고민하고 계신", "궁금하셨죠",
    "여러분", "많은 분들이", "누구나", "완벽한", "최고의", "놓치지 마세요",
]
# 의료·효능 단정(육아 블로그에서 특히 위험)
CLAIM_PHRASES = ["완치", "치료됩니다", "효과 보장", "100% 안전", "부작용 없", "반드시 좋아", "의사도 추천"]
# 노출 위험(외부 수익 링크·연락 유도·도배)
RISKY_LINK = re.compile(r"link\.coupang\.com|coupa\.ng|ali\.ski|aliexpress|bit\.ly|han\.gl|me2\.do", re.I)
CONTACT = re.compile(r"카톡\s*아이디|오픈채팅|010-?\d{4}-?\d{4}|문의\s*주세요")


def _strip_md(md: str) -> str:
    md = re.sub(r"\A(?:[a-z_]+:.*\n)+---\n", "", md)  # 머리 메타(title/main_kw/tags) 제거
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    md = re.sub(r"@group\([^)]*\)", "", md)
    md = re.sub(r"\{[^}]*\}", "", md)
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", "", md)  # 링크 문구는 본문 분량·키워드에서 제외
    md = re.sub(r"^[#>\-|].*$", lambda m: m.group(0).lstrip("#>- "), md, flags=re.M)
    return md.replace("​", "")


def lint(md: str, title: str = "", main_kw: str = "", voice: dict | None = None,
         history: list[dict] | None = None) -> list[tuple[str, str]]:
    """(등급, 메시지). 등급: 차단 / 경고 / 참고"""
    out: list[tuple[str, str]] = []
    text = _strip_md(md)
    plain = re.sub(r"\s", "", text)

    # 1) AI 말투
    hits = [p for p in AI_PHRASES if p.replace("~", "") in text]
    if len(hits) >= 3:
        out.append(("차단", f"AI 말투 표현 {len(hits)}개: {', '.join(hits[:8])}"))
    elif hits:
        out.append(("경고", f"AI 말투 표현: {', '.join(hits)}"))
    # 같은 종결 반복(문장 끝 3글자)
    ends = [s.strip()[-3:] for s in re.split(r"[\n.!?]", text) if len(s.strip()) > 8]
    if ends:
        e, n = Counter(ends).most_common(1)[0]
        if n / len(ends) > 0.35 and n >= 6:
            out.append(("경고", f"같은 문장 끝 '{e}' 반복 {n}/{len(ends)}"))
    # 소제목이 전부 질문형(AI 템플릿 흔적)
    heads = re.findall(r"^#{2,3}\s*(.+)$", md, re.M)
    if len(heads) >= 3 and sum(h.strip().endswith("?") for h in heads) / len(heads) >= 0.8:
        out.append(("경고", "소제목이 거의 모두 질문형 → 일부는 평서·감탄·내 경험형으로"))

    # 2) 효능 단정
    claims = [p for p in CLAIM_PHRASES if p in text]
    if claims:
        out.append(("차단", f"효능·안전 단정 표현: {', '.join(claims)}"))

    # 3) 링크
    links = re.findall(r"https?://[^\s)\]]+", md)
    bad = [l for l in links if RISKY_LINK.search(l)]
    if bad:
        out.append(("차단", f"외부 수익·단축 링크 {len(bad)}개(쿠팡·단축URL 등): 회복 기간 사용 금지"))
    ext = [l for l in links if "naver.com" not in l and "naver.me" not in l]
    if len(ext) > 2:
        out.append(("경고", f"외부 링크 {len(ext)}개 → 2개 이하"))
    if CONTACT.search(text):
        out.append(("차단", "연락처·오픈채팅 유도 문구"))
    paid = any(k in md for k in ["브랜드커넥트", "쇼핑커넥트", "크리에이터샵", "naver.me", "협찬", "제공받"])
    if paid and not re.search(r"(수수료|대가|제공받|협찬|경제적 이해관계|광고)", text):
        out.append(("차단", "수익·협찬 링크가 있는데 경제적 이해관계 표기가 없음(추천·보증 심사지침)"))

    # 4) 분량·사진·키워드
    imgs = len(re.findall(r"media:|!\[", md))
    if imgs < 5:
        out.append(("경고", f"사진 {imgs}장 → 직접 찍은 사진 8장 이상 권장"))
    if len(plain) < 1200:
        out.append(("경고", f"본문 {len(plain)}자 → 1,500자 이상 권장"))
    if main_kw:
        kw = main_kw.replace(" ", "")
        cnt = plain.count(kw)
        dens = cnt * len(kw) / max(len(plain), 1)
        if cnt > 8 or dens > 0.035:
            out.append(("차단", f"키워드 '{main_kw}' {cnt}회(밀도 {dens:.1%}) → 키워드 도배"))
        elif cnt < 2:
            out.append(("참고", f"키워드 '{main_kw}' {cnt}회 → 도입부·소제목 1곳에 자연스럽게"))
        if title and main_kw.split()[0] not in title:
            out.append(("경고", "제목에 메인 키워드가 없음"))
    if title:
        if len(title) > 40:
            out.append(("경고", f"제목 {len(title)}자 → 25~35자"))
        if title.count("·") >= 2 or "｜" in title:
            out.append(("경고", "제목 꼬리 키워드 나열(｜A·B·C) → 템플릿 제목으로 보임"))

    # 5) 기존 글과 중복
    if main_kw and history:
        core = [w for w in main_kw.split() if len(w) >= 2 and w not in ("아기", "아이", "돌아기", "후기", "울산")]
        same = [h["title"] for h in history if core and all(w in h.get("title", "").replace(" ", "") for w in core)]
        if len(same) >= 2:
            out.append(("경고", f"같은 주제 기존 글 {len(same)}개: {' / '.join(t[:25] for t in same[:3])} → 새 정보가 없으면 주제 변경"))
        elif same:
            out.append(("참고", f"같은 주제 기존 글 1개: {same[0][:40]} → 내부 링크로 연결하고 각도를 다르게"))
    for h in history or []:
        r = SequenceMatcher(None, title, h.get("title", "")).ratio() if title else 0
        if r >= 0.72:
            out.append(("차단", f"기존 글과 제목 유사 {r:.2f}: {h.get('title')}"))
        ht = h.get("text") or ""
        if len(ht) > 300 and len(text) > 300:
            br = SequenceMatcher(None, text[:1500], ht[:1500]).ratio()
            if br >= 0.5:
                out.append(("차단", f"기존 글과 본문 유사 {br:.2f}: {h.get('title')}"))

    # 6) 내 말투 이탈
    if voice:
        out += voice_check(text, voice)
    return out


def voice_check(text: str, voice: dict) -> list[tuple[str, str]]:
    out = []
    ends = voice.get("top_endings", {})
    if ends:
        mine = Counter(re.findall(r"([가-힣]{2})[.!?~ㅎㅋㅠ\s]*(?:\n|$)", text))
        total = sum(mine.values()) or 1
        covered = sum(v for k, v in mine.items() if k in ends) / total
        if covered < 0.35:
            out.append(("경고", f"평소 종결어미와 일치율 {covered:.0%} → 내 말투에서 벗어남"))
    for k, v in voice.get("markers_per_1k", {}).items():
        cur = text.count(k) / max(len(text), 1) * 1000
        if v >= 1.0 and cur < v * 0.3:
            out.append(("참고", f"평소 자주 쓰는 '{k}'가 거의 없음(평소 {v:.1f}/천자, 지금 {cur:.1f})"))
    for w in voice.get("never_use", []):
        if w in text:
            out.append(("경고", f"평소 안 쓰는 표현 '{w}'"))
    return out


def run(path: str, title: str = "", kw: str = "", voice_path: str = "", history_path: str = "") -> int:
    md = Path(path).read_text(encoding="utf-8")
    voice = json.loads(Path(voice_path).read_text(encoding="utf-8")) if voice_path else None
    hist = json.loads(Path(history_path).read_text(encoding="utf-8")) if history_path else None
    if not title:
        m = re.search(r"^title:\s*(.+)$", md, re.M)
        title = m.group(1).strip() if m else ""
    res = lint(md, title, kw, voice, hist)
    order = {"차단": 0, "경고": 1, "참고": 2}
    for g, msg in sorted(res, key=lambda x: order[x[0]]):
        print(f"[{g}] {msg}")
    blocked = any(g == "차단" for g, _ in res)
    print("\n결과:", "발행 불가(차단 항목 수정 필요)" if blocked else "발행 가능")
    return 1 if blocked else 0
