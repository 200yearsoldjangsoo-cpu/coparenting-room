"""blogkit 명령줄.

  python -m blogkit fetch real_mompick                  # 내 블로그 수집 → data/real_mompick.json
  python -m blogkit analyze real_mompick [--vs 다른블로그] # 진단(+비교) 보고서 → reports/
  python -m blogkit rank "아기 수면조끼" real_mompick     # 오픈API 순위 확인
  python -m blogkit top "아기 수면조끼"                   # 상위 경쟁 글
  python -m blogkit voice data/my_posts/*.txt            # 말투 프로필 → data/voice_profile.json
  python -m blogkit photos <사진폴더> --out work/글이름    # 사진 분류·중복제거·GPS제거
  python -m blogkit compose draft.json out.md            # 원고 조립(서식·내부링크·커넥트·샵)
  python -m blogkit lint out.md                          # 발행 전 검수
  python -m blogkit schedule 14                          # 14건 발행 일정(몰아 발행 차단)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, REPORTS = ROOT / "data", ROOT / "reports"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="blogkit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("fetch"); a.add_argument("blog"); a.add_argument("--limit", type=int, default=30); a.add_argument("--no-body", action="store_true")
    a = sub.add_parser("analyze"); a.add_argument("blog"); a.add_argument("--vs"); a.add_argument("--refresh", action="store_true")
    a = sub.add_parser("rank"); a.add_argument("query"); a.add_argument("blog")
    a = sub.add_parser("top"); a.add_argument("query"); a.add_argument("-n", type=int, default=10)
    a = sub.add_parser("voice"); a.add_argument("files", nargs="+")
    a = sub.add_parser("photos"); a.add_argument("src"); a.add_argument("--out", required=True); a.add_argument("--gap", type=int, default=30)
    a = sub.add_parser("compose"); a.add_argument("draft"); a.add_argument("out")
    a = sub.add_parser("lint"); a.add_argument("file"); a.add_argument("--kw", default="")
    a = sub.add_parser("schedule"); a.add_argument("n", type=int); a.add_argument("--seed", type=int)
    args = ap.parse_args(argv)

    if args.cmd == "fetch":
        from .reader import fetch_blog
        posts = fetch_blog(args.blog, args.limit, not args.no_body, DATA)
        print(f"{len(posts)}개 수집 → {DATA}/{posts[0].blog_id if posts else args.blog}.json")

    elif args.cmd == "analyze":
        from .reader import fetch_blog, load_cached, parse_blog_id
        from .analyze import analyze, report_md

        def get(b):
            bid = parse_blog_id(b)
            p = DATA / f"{bid}.json"
            return load_cached(p) if p.exists() and not args.refresh else fetch_blog(b, 30, True, DATA)
        mine = analyze(get(args.blog))
        other = analyze(get(args.vs)) if args.vs else None
        REPORTS.mkdir(exist_ok=True)
        out = REPORTS / f"report_{mine['blog_id']}{'_vs_' + other['blog_id'] if other else ''}.md"
        out.write_text(report_md(mine, other), encoding="utf-8")
        print(out.read_text(encoding="utf-8")); print("\n저장:", out)

    elif args.cmd == "rank":
        from .naver_search import rank_of
        print(json.dumps(rank_of(args.query, args.blog), ensure_ascii=False, indent=1))

    elif args.cmd == "top":
        from .naver_search import top_competitors
        for it in top_competitors(args.query, args.n):
            print(f"{it['rank']:>2}. {it['title']}  ({it['blogger']}, {it['postdate']})  {it['link']}")

    elif args.cmd == "voice":
        from .voice import from_files, style_card
        prof = from_files(args.files)
        path = DATA / "voice_profile.json"
        if path.exists():  # 직접 쓴 가치관·금지어는 유지
            old = json.loads(path.read_text(encoding="utf-8"))
            for k in ("values", "never_use", "family_names"):
                prof[k] = old.get(k, prof[k])
        path.write_text(json.dumps(prof, ensure_ascii=False, indent=1), encoding="utf-8")
        print(style_card(prof)); print("\n저장:", path)

    elif args.cmd == "photos":
        from .photos import organize
        m = organize(args.src, args.out, args.gap)
        print(f"원본 {m['total']}장 → 중복 제거 후 {m['kept']}장, 장면 {len(m['groups'])}개")
        for g in m["groups"]:
            print(f"  g{g['group']}: {g['start']} ~ {g['end']} {g['count']}장 ({g['sheet']})")

    elif args.cmd == "compose":
        from .compose import run
        hist = DATA / "real_mompick.json"
        run(args.draft, args.out, str(hist) if hist.exists() else "",
            str(DATA / "style.json") if (DATA / "style.json").exists() else "",
            str(DATA / "shop.json") if (DATA / "shop.json").exists() else "")
        print("저장:", args.out)

    elif args.cmd == "lint":
        from .lint import run
        import re
        txt = Path(args.file).read_text(encoding="utf-8")
        kw = args.kw or (re.search(r"^main_kw:\s*(.+)$", txt, re.M) or [None, ""])[1]
        v = DATA / "voice_profile.json"; h = DATA / "real_mompick.json"
        sys.exit(run(args.file, "", kw.strip() if kw else "", str(v) if v.exists() else "", str(h) if h.exists() else ""))

    elif args.cmd == "schedule":
        from .schedule import plan, validate
        ts = plan(args.n, seed=args.seed)
        for t in ts:
            print(t.strftime("%Y-%m-%d (%a) %H:%M"))
        print("검증:", validate(ts) or "통과")


if __name__ == "__main__":
    main()
