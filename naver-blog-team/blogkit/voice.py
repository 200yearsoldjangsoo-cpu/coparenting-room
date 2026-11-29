"""내 말투 학습기(보이스 프로필).

입력: 내가 직접 쓴 글(자동 생성 전 8~10월 글, 카톡·메모 등) 텍스트 파일들 또는 reader 캐시 JSON
출력: data/voice_profile.json  → 작가 에이전트와 lint가 함께 사용

AI로 쓴 글을 학습 재료로 넣으면 AI 말투를 다시 배우게 된다. 반드시 '내가 직접 쓴 글'만 넣을 것.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

MARKERS = ["ㅎㅎ", "ㅋㅋ", "ㅠㅠ", "ㅠ", "~", "!", "...", "😂", "🥹", "♥", "👍", "ㅎ"]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?~ㅎㅋㅠ])\s+|\n+", text) if len(s.strip()) > 3]


def build(texts: list[str]) -> dict:
    full = "\n".join(texts)
    sents = _sentences(full)
    ends = Counter()
    for s in sents:
        core = re.sub(r"[\s.!?~ㅎㅋㅠ♥😂🥹👍]+$", "", s)
        m = re.search(r"([가-힣]{2})$", core)
        if m:
            ends[m.group(1)] += 1
    starts = Counter(s.split()[0] for s in sents if s.split())
    words = Counter(w for w in re.findall(r"[가-힣]{2,}", full))
    n = max(len(full), 1)
    prof = {
        "source_chars": len(full),
        "avg_sentence_len": round(sum(len(s) for s in sents) / max(len(sents), 1), 1),
        "top_endings": dict(ends.most_common(15)),
        "top_starts": dict(starts.most_common(15)),
        "markers_per_1k": {k: round(full.count(k) / n * 1000, 2) for k in MARKERS if full.count(k)},
        "signature_words": [w for w, _ in words.most_common(60)],
        "honorific": "해요체" if sum(ends[e] for e in ("어요", "아요", "해요", "에요", "이요", "죠")) > sum(ends[e] for e in ("니다",)) else "합니다체",
        # 아래 항목은 직접 채운다(가치관·금지어). 작가 에이전트가 그대로 따른다.
        "values": [
            "[직접 작성] 예: 비싼 것보다 오래 쓰는 것",
            "[직접 작성] 예: 내돈내산·솔직한 단점 먼저",
        ],
        "never_use": ["여러분", "알아보겠습니다", "도움이 되셨길"],
        "family_names": {"아이": "단이"},
    }
    return prof


def from_files(paths: list[str]) -> dict:
    texts = []
    for p in paths:
        path = Path(p)
        if path.suffix == ".json":
            for d in json.loads(path.read_text(encoding="utf-8")):
                if d.get("text"):
                    texts.append(d["text"])
        else:
            texts.append(path.read_text(encoding="utf-8"))
    return build(texts)


def style_card(prof: dict) -> str:
    """작가 에이전트 프롬프트에 붙일 짧은 말투 카드."""
    ends = ", ".join(list(prof["top_endings"])[:10])
    mk = ", ".join(f"{k}({v}/천자)" for k, v in prof["markers_per_1k"].items())
    return (f"- 문체: {prof['honorific']}, 평균 문장 {prof['avg_sentence_len']}자\n"
            f"- 자주 쓰는 문장 끝: {ends}\n- 감정 표시: {mk}\n"
            f"- 자주 쓰는 단어: {', '.join(prof['signature_words'][:25])}\n"
            f"- 가치관: {' / '.join(prof['values'])}\n- 금지 표현: {', '.join(prof['never_use'])}")
