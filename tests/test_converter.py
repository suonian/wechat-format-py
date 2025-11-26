from __future__ import annotations

import base64
from pathlib import Path

from wechat_format_py import ConversionOptions, convert_path


def _create_sample_md(tmp_path: Path, filename: str = "article.md") -> Path:
    folder = f"{Path(filename).stem}_images"
    media = tmp_path / folder
    media.mkdir(exist_ok=True)
    img_path = media / "demo.png"
    png_bytes = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAYAAACNMs+9AAAAHElEQVQoU2NkYGD4z0ACwDiqBgwGjIYBhiIAAAL2AgGdWAr1AAAAAElFTkSuQmCC"
    )
    img_path.write_bytes(png_bytes)
    md = tmp_path / filename
    md.write_text(
        f"""---
title: 测试文章
summary: 摘要
tags: [AI, 工具]
---
# 标题
段落内容。

![图示]({folder}/demo.png "作者@A")

## 小节
更多内容。
""",
        encoding="utf-8",
    )
    return md


def test_convert_single_markdown(tmp_path):
    md_file = _create_sample_md(tmp_path)
    output_dir = tmp_path / "dist"
    image_dir = output_dir / "assets"
    options = ConversionOptions(
        input_path=md_file,
        output_dir=output_dir,
        image_dir=image_dir,
        recursive=False,
        toc=True,
        output_formats=("html", "markdown"),
    )
    options.resolve_paths()

    results = convert_path(options)
    assert len(results) == 1
    html_file = output_dir / "article.html"
    assert html_file.exists()
    html = html_file.read_text(encoding="utf-8")
    assert "测试文章" in html
    assert "资料来源" in html or "小节" in html
    assert "assets/article/demo.png" in results[0].lint.get("image_outputs", [])


def test_convert_directory(tmp_path):
    articles = tmp_path / "articles"
    articles.mkdir()
    first = _create_sample_md(articles, "first.md")
    second = _create_sample_md(articles, "second.md")
    second.write_text("# second\n", encoding="utf-8")

    output_dir = tmp_path / "dist"
    options = ConversionOptions(
        input_path=articles,
        output_dir=output_dir,
        recursive=False,
        toc=False,
    )
    options.resolve_paths()

    results = convert_path(options)
    assert len(results) == 2
    assert all(result.outputs[0].exists() for result in results)

