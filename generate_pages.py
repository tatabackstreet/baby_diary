#!/usr/bin/env python3
"""
根据 photos/ 和 videos/ 目录中的文件，自动生成相册网页：
- 每页最多显示 10 张照片，超出的会生成下一页
- 所有视频每一页都会展示
- 页面之间通过“上一页 / 下一页”按钮跳转

使用方法（在 baby_diary 目录里执行）：
    python3 generate_pages.py
"""

from __future__ import annotations

import datetime as _dt
import os
from pathlib import Path
from typing import List, Dict

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_PATH = BASE_DIR / "index_template.html"
PAGE_SIZE = 10  # 每页最多显示的照片数量


def _collect_media(
    directory: Path, exts: List[str]
) -> List[Dict[str, object]]:
    """扫描目录下的多媒体文件，按修改时间倒序排序。"""
    if not directory.exists():
        return []

    exts_lower = {e.lower() for e in exts}
    items: List[Dict[str, object]] = []

    for entry in directory.iterdir():
        if not entry.is_file():
            continue
        if entry.suffix.lower() not in exts_lower:
            continue
        stat = entry.stat()
        items.append(
            {
                "filename": entry.name,
                "mtime": stat.st_mtime,
            }
        )

    # 按时间倒序，最近的在前面
    items.sort(key=lambda x: x["mtime"], reverse=True)
    return items


def _format_date(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d")


def _render_photo_card(photo: Dict[str, object], index_in_all: int) -> str:
    date_str = _format_date(float(photo["mtime"]))
    filename = str(photo["filename"])
    alt = f"宝宝照片 {index_in_all}：{filename}"
    caption = f"第 {index_in_all} 张小照片，轻轻记录宝宝这一刻的可爱瞬间。"

    return (
        '            <article class="card photo-card">\n'
        '              <div class="media-wrapper">\n'
        f'                <img src="photos/{filename}" alt="{alt}" loading="lazy" />\n'
        "              </div>\n"
        '              <div class="card-body">\n'
        f"                <p class=\"date\">{date_str}</p>\n"
        f"                <p class=\"text\">{caption}</p>\n"
        "              </div>\n"
        "            </article>\n"
    )


def _render_video_card(video: Dict[str, object], index_in_all: int) -> str:
    date_str = _format_date(float(video["mtime"]))
    filename = str(video["filename"])
    # 这里只展示日期 + 一个简单说明，避免你还要手动写文字
    caption = f"第 {index_in_all} 个小视频，记录宝宝动起来的美好瞬间。"

    return (
        '            <article class="card video-card">\n'
        '              <div class="media-wrapper">\n'
        f'                <video src="videos/{filename}" controls preload="metadata">\n'
        "                  你的浏览器不支持视频播放。\n"
        "                </video>\n"
        "              </div>\n"
        '              <div class="card-body">\n'
        f"                <p class=\"date\">{date_str}</p>\n"
        f"                <p class=\"text\">{caption}</p>\n"
        "              </div>\n"
        "            </article>\n"
    )


def _build_pagination(current_page: int, total_pages: int) -> str:
    """构建分页导航 HTML。"""
    if total_pages <= 1:
        return ""

    parts: List[str] = []
    parts.append('          <nav class="pagination">\n')
    parts.append(
        f"            <span class=\"page-info\">第 {current_page} 页 / 共 {total_pages} 页</span>\n"
    )
    parts.append('            <div class="page-buttons">\n')

    # 上一页
    if current_page == 1:
        parts.append(
            '              <span class="page-button disabled">上一页</span>\n'
        )
    else:
        prev_name = "index.html" if current_page - 1 == 1 else f"page{current_page - 1}.html"
        parts.append(
            f'              <a class="page-button" href="{prev_name}">上一页</a>\n'
        )

    # 下一页
    if current_page == total_pages:
        parts.append(
            '              <span class="page-button disabled">下一页</span>\n'
        )
    else:
        next_name = f"page{current_page + 1}.html"
        parts.append(
            f'              <a class="page-button" href="{next_name}">下一页</a>\n'
        )

    parts.append("            </div>\n")
    parts.append("          </nav>\n")
    return "".join(parts)


def _build_photos_block(
    photos: List[Dict[str, object]],
    page_index: int,
    total_pages: int,
) -> str:
    """构建照片区域（当前页的卡片 + 分页导航）。"""
    if not photos:
        return (
            '          <p class="section-empty">'
            "当前还没有照片，请把宝宝的照片放到 "
            "<code>photos</code> 文件夹中，然后重新运行脚本。"
            "</p>\n"
        )

    start = page_index * PAGE_SIZE
    end = start + PAGE_SIZE
    page_items = photos[start:end]

    parts: List[str] = []
    parts.append('          <div class="gallery-grid">\n')

    for idx_all, photo in enumerate(page_items, start=start + 1):
        parts.append(_render_photo_card(photo, idx_all))

    parts.append("          </div>\n")
    pagination_html = _build_pagination(page_index + 1, total_pages)
    if pagination_html:
        parts.append(pagination_html)

    return "".join(parts)


def _build_videos_block(videos: List[Dict[str, object]]) -> str:
    """构建视频区域（所有视频不分页）。"""
    if not videos:
        return (
            '          <p class="section-empty">'
            "当前还没有视频，可以把宝宝的小视频放到 "
            "<code>videos</code> 文件夹中。"
            "</p>\n"
        )

    parts: List[str] = []
    parts.append('          <div class="gallery-grid">\n')

    for idx_all, video in enumerate(videos, start=1):
        parts.append(_render_video_card(video, idx_all))

    parts.append("          </div>\n")
    return "".join(parts)


def generate_pages() -> None:
    if not TEMPLATE_PATH.exists():
        raise SystemExit(f"找不到模板文件：{TEMPLATE_PATH}")

    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    photos = _collect_media(
        BASE_DIR / "photos",
        [".jpg", ".jpeg", ".png", ".gif", ".webp"],
    )
    videos = _collect_media(
        BASE_DIR / "videos",
        [".mp4", ".webm", ".ogg"],
    )

    total_photos = len(photos)
    total_pages = max(1, (total_photos + PAGE_SIZE - 1) // PAGE_SIZE) if total_photos else 1

    # 视频区域在所有页面都是一样的
    videos_block = _build_videos_block(videos)

    for page_index in range(total_pages):
        photos_block = _build_photos_block(photos, page_index, total_pages)

        html = template.replace(
            "<!-- PHOTO_CARDS_PLACEHOLDER -->",
            photos_block.rstrip() + "\n",
        ).replace(
            "<!-- VIDEO_CARDS_PLACEHOLDER -->",
            videos_block.rstrip() + "\n",
        )

        if page_index == 0:
            out_path = BASE_DIR / "index.html"
        else:
            out_path = BASE_DIR / f"page{page_index + 1}.html"

        out_path.write_text(html, encoding="utf-8")
        print(f"生成页面: {out_path.name}")


if __name__ == "__main__":
    os.chdir(BASE_DIR)
    generate_pages()

