"""오프라인 테스트: python -m pytest tests -q  (또는 python tests/test_blogkit.py)"""
import json, sys, tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blogkit.lint import lint
from blogkit.schedule import plan, validate
from blogkit.analyze import analyze, findings
from blogkit.reader import Post, parse_rss, parse_blog_id
from blogkit.voice import build
from blogkit.photos import organize

def test_lint_blocks_ai_and_coupang():
    md = "결론부터 말씀드리면 정말 좋아요. 이번 포스팅에서는 알아보겠습니다. 도움이 되셨길 바래요.\n[구매](https://link.coupang.com/a/x)"
    res = lint(md, title="테스트 후기", main_kw="")
    grades = [g for g, _ in res]
    assert grades.count("차단") >= 2

def test_lint_disclosure_required():
    md = "좋았어요\n[크리에이터샵](https://naver.me/abc)"
    assert any("경제적 이해관계" in m for g, m in lint(md) if g == "차단")
    md2 = md + "\n소정의 수수료를 받을 수 있어요"
    assert not any("경제적 이해관계" in m for g, m in lint(md2))

def test_lint_duplicate_title():
    hist = [{"title": "줄라이카 미니바이크 당근 1만원, 17개월 단이 3주 타보니", "text": ""}]
    res = lint("본문", title="줄라이카 미니바이크 당근 1만원, 17개월 단이 3주 타보니", history=hist)
    assert any("제목 유사" in m for _, m in res)

def test_schedule_rules():
    ts = plan(10, start=datetime(2026, 12, 1), seed=3)
    assert validate(ts) == []
    bad = [datetime(2026, 12, 1, 9, 0), datetime(2026, 12, 1, 9, 1)]
    assert validate(bad)

def test_analyze_detects_burst_and_dup():
    posts = [Post("b", str(i), f"줄라이카 미니바이크 후기 {i%2}", "", f"2026-11-05T02:3{i}:00") for i in range(4)]
    m = analyze(posts)
    sev = [f[1] for f in findings(m)]
    assert any("몰아 발행" in s for s in sev) and m["duplicates"]

def test_rss_and_id():
    xml = """<rss><channel><item><title>제목</title><link>https://blog.naver.com/abc/224000000001?fromRss=true</link>
    <pubDate>Mon, 03 Nov 2026 15:00:00 +0900</pubDate><category>육아</category><tag>a,b</tag></item></channel></rss>"""
    p = parse_rss(xml, "abc")[0]
    assert p.log_no == "224000000001" and p.tags == ["a", "b"]
    assert parse_blog_id("https://m.blog.naver.com/PostView.naver?blogId=real_mompick&logNo=1") == "real_mompick"

def test_voice():
    prof = build(["오늘 단이랑 카페 갔어요 ㅎㅎ\n라떼가 진하더라구요!\n다음엔 케이크도 먹어볼래요~"])
    assert prof["honorific"] == "해요체" and prof["top_endings"]

def test_photos_groups_and_dedupe():
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "src"; src.mkdir()
        for i, c in enumerate([(255, 0, 0), (250, 0, 0), (0, 0, 255)]):
            im = Image.new("RGB", (400, 300), c)
            for x in range(0, 200 if i < 2 else 400, 2):
                im.putpixel((x, 10), (255, 255, 255))
            im.save(src / f"{i}.jpg")
        m = organize(str(src), str(Path(d) / "out"))
        assert m["total"] == 3 and m["kept"] <= 3
        assert (Path(d) / "out" / "photos.json").exists()

if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"):
            v(); print("ok", k)
