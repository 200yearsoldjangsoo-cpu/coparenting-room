"""사진 정리기: 수십 장을 받아 자동 분류·중복 제거·개인정보 제거·리사이즈.

1) EXIF 촬영시각으로 정렬하고, 30분 이상 간격이 나면 다른 장면(그룹)으로 나눈다.
2) 평균해시(aHash)로 거의 같은 사진(연사)을 찾아 대표 1장만 남긴다.
3) GPS 등 EXIF를 지운 사본을 만든다(아이 사진 위치 노출 방지, 네이버 업로드용).
4) 그룹별 밀착 인화(contact sheet) 이미지를 만든다 → 사진 에이전트(Claude)가 보고 장면 설명·캡션 작성.

사용: python -m blogkit photos ~/Desktop/오늘사진 --out work/0601_키즈카페
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps, ExifTags

EXTS = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
TAGS = {v: k for k, v in ExifTags.TAGS.items()}


def _taken(img: Image.Image, path: Path) -> datetime:
    try:
        exif = img.getexif()
        raw = exif.get(TAGS["DateTimeOriginal"]) or exif.get_ifd(0x8769).get(TAGS["DateTimeOriginal"]) or exif.get(TAGS["DateTime"])
        if raw:
            return datetime.strptime(str(raw), "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass
    return datetime.fromtimestamp(path.stat().st_mtime)


def ahash(img: Image.Image, size: int = 8) -> int:
    g = img.convert("L").resize((size, size))
    px = list(g.getdata())
    avg = sum(px) / len(px)
    return sum(1 << i for i, p in enumerate(px) if p > avg)


def _ham(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def organize(src: str, out: str, gap_min: int = 30, max_side: int = 1600, dup_dist: int = 5) -> dict:
    srcp, outp = Path(src), Path(out)
    (outp / "clean").mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(srcp.iterdir()):
        if p.suffix.lower() not in EXTS:
            continue
        try:
            im = Image.open(p)
            im = ImageOps.exif_transpose(im)
        except Exception as e:
            print("건너뜀:", p.name, e)
            continue
        items.append({"path": p, "img": im, "taken": _taken(im, p), "hash": ahash(im)})
    items.sort(key=lambda x: x["taken"])

    # 중복 제거(가장 해상도 높은 것 유지)
    kept = []
    for it in items:
        dup = next((k for k in kept if _ham(k["hash"], it["hash"]) <= dup_dist), None)
        if dup:
            dup.setdefault("dups", []).append(it["path"].name)
            if it["img"].size[0] * it["img"].size[1] > dup["img"].size[0] * dup["img"].size[1]:
                it["dups"] = dup.get("dups", []) + [dup["path"].name]
                kept[kept.index(dup)] = it
        else:
            kept.append(it)

    # 장면 그룹
    groups, cur, last = [], [], None
    for it in kept:
        if last and (it["taken"] - last).total_seconds() > gap_min * 60:
            groups.append(cur)
            cur = []
        cur.append(it)
        last = it["taken"]
    if cur:
        groups.append(cur)

    manifest = {"source": str(srcp), "total": len(items), "kept": len(kept), "groups": []}
    n = 0
    for gi, g in enumerate(groups, 1):
        names = []
        for it in g:
            n += 1
            name = f"{n:02d}_g{gi}.jpg"
            im = it["img"].convert("RGB")
            im.thumbnail((max_side, max_side))
            im.save(outp / "clean" / name, "JPEG", quality=88)  # EXIF 미포함 저장 = GPS 제거
            names.append({"file": name, "orig": it["path"].name, "taken": it["taken"].isoformat(timespec="minutes"),
                          "dups_removed": it.get("dups", []), "caption": "", "section": ""})
        sheet = outp / f"sheet_g{gi}.jpg"
        contact_sheet([outp / "clean" / x["file"] for x in names], sheet)
        manifest["groups"].append({"group": gi, "start": names[0]["taken"], "end": names[-1]["taken"],
                                   "count": len(names), "sheet": sheet.name, "photos": names, "scene": ""})
    (outp / "photos.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


def contact_sheet(files: list[Path], out: Path, cols: int = 4, cell: int = 360) -> None:
    from PIL import ImageDraw
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 24)), "white")
    d = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        im = Image.open(f)
        im.thumbnail((cell - 8, cell - 8))
        x, y = (i % cols) * cell, (i // cols) * (cell + 24)
        sheet.paste(im, (x + 4, y + 4))
        d.text((x + 6, y + cell), f.name, fill="black")
    sheet.save(out, "JPEG", quality=80)
