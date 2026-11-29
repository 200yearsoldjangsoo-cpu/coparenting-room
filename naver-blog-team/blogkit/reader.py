"""네이버 블로그 공개 글 수집기.

- RSS(rss.blog.naver.com/{id}.xml)로 최근 글 목록(최대 50개)을 읽는다.
- 모바일 본문(m.blog.naver.com/{id}/{logNo})에서 본문 텍스트·사진 수·링크·소제목을 뽑는다.
- 로그인이 필요 없는 공개 페이지만 읽는다. 요청 사이 간격을 두어 과도한 호출을 하지 않는다.

주의: 클라우드 컨테이너에서는 네이버 접속이 막혀 있을 수 있다. 내 PC에서 실행할 것.
"""
from __future__ import annotations

import html
import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
SLEEP = 1.5  # 요청 간격(초)


@dataclass
class Post:
    blog_id: str
    log_no: str
    title: str
    url: str
    published: str  # ISO8601
    category: str = ""
    tags: list[str] = field(default_factory=list)
    text: str = ""
    image_count: int = 0
    links: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    char_count: int = 0

    def to_dict(self):
        return asdict(self)


def parse_blog_id(s: str) -> str:
    s = s.strip()
    m = re.search(r"blogId=([A-Za-z0-9_\-]+)", s)
    if m:
        return m.group(1)
    m = re.search(r"blog\.naver\.com/([A-Za-z0-9_\-]+)", s)
    if m:
        return m.group(1)
    return s


def _get(url: str) -> str:
    r = requests.get(url, headers={"User-Agent": UA}, timeout=20)
    r.raise_for_status()
    time.sleep(SLEEP)
    return r.text


def parse_rss(xml_text: str, blog_id: str) -> list[Post]:
    root = ET.fromstring(xml_text)
    posts = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip()
        m = re.search(r"/(\d{9,})", link)
        log_no = m.group(1) if m else ""
        pub = item.findtext("pubDate") or ""
        try:
            pub_iso = parsedate_to_datetime(pub).isoformat()
        except Exception:
            pub_iso = pub
        tags = [t.strip() for t in (item.findtext("tag") or "").split(",") if t.strip()]
        posts.append(Post(
            blog_id=blog_id,
            log_no=log_no,
            title=html.unescape((item.findtext("title") or "").strip()),
            url=f"https://blog.naver.com/{blog_id}/{log_no}" if log_no else link,
            published=pub_iso,
            category=(item.findtext("category") or "").strip(),
            tags=tags,
        ))
    return posts


_TAG_RE = re.compile(r"<[^>]+>")


def parse_post_html(page: str, post: Post) -> Post:
    """스마트에디터 ONE 모바일 페이지에서 본문 요소를 뽑는다."""
    m = re.search(r'<div class="se-main-container">(.*?)<div class="(?:comment_area|post_footer|se_paragraph_end)', page, re.S)
    body = m.group(1) if m else page
    # 사진: se-image-resource 또는 data-lazy-src
    post.image_count = len(re.findall(r'class="se-image-resource', body)) or len(re.findall(r"data-lazy-src=", body))
    # 소제목: 인용구(se-quotation) 및 se-text-paragraph 중 굵은 큰 글씨는 판별 어려움 → 인용구만
    heads = re.findall(r'<div class="se-module se-module-text se-quote">(.*?)</div>', body, re.S)
    heads += re.findall(r'se-quotation-line[^>]*>(.*?)</', body, re.S)
    post.headings = [html.unescape(_TAG_RE.sub("", h)).strip() for h in heads if _TAG_RE.sub("", h).strip()]
    links = re.findall(r'href="(https?://[^"]+)"', body)
    post.links = sorted(set(links))
    paras = re.findall(r'<p class="se-text-paragraph[^"]*"[^>]*>(.*?)</p>', body, re.S)
    text = "\n".join(html.unescape(_TAG_RE.sub("", p)).replace("​", "").strip() for p in paras)
    text = re.sub(r"\n{2,}", "\n", text).strip()
    post.text = text
    post.char_count = len(re.sub(r"\s", "", text))
    return post


def fetch_blog(blog: str, limit: int = 30, with_body: bool = True, cache_dir: Path | None = None) -> list[Post]:
    blog_id = parse_blog_id(blog)
    posts = parse_rss(_get(f"https://rss.blog.naver.com/{blog_id}.xml"), blog_id)[:limit]
    if with_body:
        for p in posts:
            if not p.log_no:
                continue
            try:
                page = _get(f"https://m.blog.naver.com/{blog_id}/{p.log_no}")
                parse_post_html(page, p)
            except Exception as e:  # 본문 실패는 건너뛴다
                p.text = f"[본문 수집 실패: {e}]"
    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / f"{blog_id}.json").write_text(
            json.dumps([p.to_dict() for p in posts], ensure_ascii=False, indent=1), encoding="utf-8")
    return posts


def load_cached(path: Path) -> list[Post]:
    return [Post(**d) for d in json.loads(path.read_text(encoding="utf-8"))]
