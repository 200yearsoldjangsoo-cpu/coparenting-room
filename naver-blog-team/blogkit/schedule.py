"""발행 일정 생성기: 몰아 발행을 원천 차단한다.

규칙(회복 모드 기본값)
- 하루 최대 1건, 연속 발행 간격 최소 20시간
- 발행 시각은 사람이 쓰는 시간대(기본 20:30~23:30) 안에서 매번 다르게(분 단위 무작위)
- 정각·같은 분 반복 금지
- 주 1일은 쉰다
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, time


def plan(n_posts: int, start: datetime | None = None, window=(time(20, 30), time(23, 30)),
         rest_weekday: int = 6, min_gap_h: float = 20, seed: int | None = None) -> list[datetime]:
    rnd = random.Random(seed)
    day = (start or datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    out, used_minutes = [], set()
    while len(out) < n_posts:
        if day.weekday() != rest_weekday:
            lo = window[0].hour * 60 + window[0].minute
            hi = window[1].hour * 60 + window[1].minute
            for _ in range(20):
                m = rnd.randint(lo, hi)
                if m % 60 not in (0, 30) and m not in used_minutes:
                    break
            t = day + timedelta(minutes=m)
            if not out or (t - out[-1]).total_seconds() >= min_gap_h * 3600:
                out.append(t)
                used_minutes.add(m)
        day += timedelta(days=1)
    return out


def validate(times: list[datetime], max_per_day: int = 1, min_gap_h: float = 20) -> list[str]:
    errs = []
    ts = sorted(times)
    per = {}
    for t in ts:
        per[t.date()] = per.get(t.date(), 0) + 1
    errs += [f"{d}: {c}건(하루 {max_per_day}건 초과)" for d, c in per.items() if c > max_per_day]
    errs += [f"{a:%m-%d %H:%M}→{b:%m-%d %H:%M} 간격 {(b-a).total_seconds()/3600:.1f}시간" for a, b in zip(ts, ts[1:])
             if (b - a).total_seconds() < min_gap_h * 3600]
    errs += [f"{t:%m-%d %H:%M} 정각/30분 예약" for t in ts if t.minute in (0, 30)]
    return errs
