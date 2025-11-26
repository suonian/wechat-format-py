from __future__ import annotations

import base64
import fnmatch
import json
import mimetypes
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin
from mdit_py_plugins.tasklists import tasklists_plugin
try:
    from PIL import Image
except ImportError:  # pragma: no cover - optional dependency
    Image = None

from .config import ConversionOptions

TEMPLATE_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    autoescape=select_autoescape(["html", "xml"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

THEMES_DIR = Path(__file__).parent / "themes"


@dataclass(slots=True)
class ReferenceItem:
    text: str
    url: str


@dataclass(slots=True)
class TocItem:
    id: str
    text: str
    level: int


@dataclass(slots=True)
class ConversionResult:
    input_path: Path
    outputs: List[Path]
    warnings: List[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    lint: dict = field(default_factory=dict)
    references: List[ReferenceItem] = field(default_factory=list)
    toc: List[TocItem] = field(default_factory=list)

    @property
    def primary_output(self) -> Path:
        return self.outputs[0]

    def model_dump(self) -> dict:
        return {
            "input": str(self.input_path),
            "outputs": [str(p) for p in self.outputs],
            "warnings": self.warnings,
            "metadata": self.metadata,
            "lint": self.lint,
            "references": [ref.__dict__ for ref in self.references],
            "toc": [toc.__dict__ for toc in self.toc],
        }


def convert_path(options: ConversionOptions) -> List[ConversionResult]:
    files = _collect_files(options)
    options.output_dir.mkdir(parents=True, exist_ok=True)
    if options.image_dir:
        options.image_dir.mkdir(parents=True, exist_ok=True)

    results: List[ConversionResult] = []
    for file_path in files:
        results.append(_convert_file(file_path, options))
    return results


def _collect_files(options: ConversionOptions) -> List[Path]:
    path = options.input_path
    if path.is_file():
        return [path]

    patterns = options.include_patterns
    excludes = options.exclude_patterns
    files: List[Path] = []
    for root, _, filenames in os.walk(path):
        for name in filenames:
            file_path = Path(root) / name
            if not any(fnmatch.fnmatch(name, pat) for pat in patterns):
                continue
            if any(fnmatch.fnmatch(name, pat) for pat in excludes):
                continue
            files.append(file_path)
        if not options.recursive:
            break
    return sorted(files)


def _convert_file(path: Path, options: ConversionOptions) -> ConversionResult:
    text = path.read_text(encoding="utf-8")
    front_matter, markdown_content = _split_front_matter(text)

    md = (
        MarkdownIt("commonmark", {"linkify": True, "typographer": True})
        .use(tasklists_plugin)
        .use(footnote_plugin)
    )
    md.enable("table")
    html = md.render(markdown_content)
    soup = BeautifulSoup(html, "html.parser")

    toc_items: List[TocItem] = []
    if options.toc:
        toc_items = _build_toc(soup)

    references = _collect_references(soup)
    warnings: List[str] = []
    lint_report = {}
    slug = front_matter.get("slug") or _slugify(path.stem)

    # handle images
    _process_images(
        soup=soup,
        article_slug=slug,
        src_root=path.parent,
        options=options,
        warnings=warnings,
        lint_report=lint_report,
    )

    summary = front_matter.get("summary") or _extract_summary(soup)
    title = options.title or front_matter.get("title") or _extract_title(soup) or path.stem
    meta = {
        k: v
        for k, v in front_matter.items()
        if k not in {"title", "summary", "slug"}
    }

    template = TEMPLATE_ENV.get_template("article.html")
    theme_css = _load_theme(options.theme)
    rendered_html = template.render(
        lang=options.language,
        style=theme_css,
        title=title,
        summary=summary,
        meta=meta,
        platform=options.platform,
        content=str(soup),
        toc=toc_items if options.toc else None,
        references=references,
    )

    outputs: List[Path] = []
    html_path = options.output_dir / f"{slug}.html"
    html_path.write_text(rendered_html, encoding="utf-8")
    outputs.append(html_path)

    if "markdown" in options.output_formats:
        md_path = options.output_dir / f"{slug}.md"
        md_path.write_text(markdown_content, encoding="utf-8")
        outputs.append(md_path)

    if "pdf" in options.output_formats:
        pdf_path = options.output_dir / f"{slug}.pdf"
        _render_pdf(rendered_html, pdf_path)
        outputs.append(pdf_path)

    # lint
    lint_report.update(
        {
            "missing_refs": [ref.text for ref in references if not ref.url],
            "sensitive_hits": _detect_sensitive(markdown_content, options.sensitive_words),
        }
    )

    return ConversionResult(
        input_path=path,
        outputs=outputs,
        warnings=warnings,
        metadata={"title": title, "slug": slug},
        lint=lint_report,
        references=references,
        toc=toc_items,
    )


def _split_front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    _, yaml_block, rest = parts
    try:
        import yaml

        data = yaml.safe_load(yaml_block) or {}
        return data, rest.strip()
    except Exception:
        return {}, text


def _build_toc(soup: BeautifulSoup) -> List[TocItem]:
    toc_items: List[TocItem] = []
    for header in soup.find_all(["h2", "h3", "h4"]):
        text = header.get_text(strip=True)
        if not text:
            continue
        slug = header.get("id") or _slugify(text)
        header["id"] = slug
        toc_items.append(TocItem(id=slug, text=text, level=int(header.name[1])))
    return toc_items


def _collect_references(soup: BeautifulSoup) -> List[ReferenceItem]:
    refs: dict[str, ReferenceItem] = {}
    for link in soup.find_all("a"):
        href = link.get("href")
        if not href or not href.startswith(("http://", "https://")):
            continue
        text = link.get_text(strip=True) or href
        if href not in refs:
            refs[href] = ReferenceItem(text=text, url=href)
    return list(refs.values())


def _process_images(
    soup: BeautifulSoup,
    article_slug: str,
    src_root: Path,
    options: ConversionOptions,
    warnings: List[str],
    lint_report: dict,
) -> None:
    images = soup.find_all("img")
    missing: List[str] = []
    outputs: List[str] = []
    assets_root = options.image_dir or (options.output_dir / "assets")

    for index, img in enumerate(images, start=1):
        src = img.get("src")
        if not src or src.startswith(("http://", "https://", "data:")):
            continue
        source_path = (src_root / src).expanduser()
        if not source_path.exists():
            missing.append(src)
            warnings.append(f"图片不存在: {src}")
            continue

        if options.image_mode == "base64":
            mime = mimetypes.guess_type(source_path.name)[0] or "application/octet-stream"
            data = base64.b64encode(source_path.read_bytes()).decode("ascii")
            img["src"] = f"data:{mime};base64,{data}"
            outputs.append("embedded")
            continue

        target_dir = assets_root / article_slug
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / source_path.name
        _copy_image(source_path, target_path, quality=options.image_quality)

        relative_src = os.path.relpath(target_path, options.output_dir)
        img["src"] = relative_src.replace("\\", "/")
        outputs.append(relative_src)

    if missing:
        lint_report["missing_images"] = missing
    if outputs:
        lint_report["image_outputs"] = outputs


def _copy_image(source: Path, target: Path, quality: int = 85) -> None:
    suffix = source.suffix.lower()
    if Image is None or suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        shutil.copy2(source, target)
        return

    with Image.open(source) as img:
        if suffix in {".jpg", ".jpeg"}:
            img.save(target, format="JPEG", quality=quality, optimize=True)
        elif suffix == ".png":
            img.save(target, format="PNG", optimize=True)
        else:
            img.save(target, format="WEBP", quality=quality)


def _extract_summary(soup: BeautifulSoup) -> str | None:
    first_para = soup.find("p")
    return first_para.get_text(strip=True) if first_para else None


def _extract_title(soup: BeautifulSoup) -> str | None:
    first_header = soup.find(["h1", "h2"])
    return first_header.get_text(strip=True) if first_header else None


def _load_theme(theme_name: str) -> str:
    css_path = THEMES_DIR / f"{theme_name}.css"
    if not css_path.exists():
        css_path = THEMES_DIR / "wechat.css"
    return css_path.read_text(encoding="utf-8")


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fa5]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "article"


def _detect_sensitive(content: str, words: Iterable[str]) -> List[str]:
    hits = []
    for word in words:
        if not word:
            continue
        if word.lower() in content.lower():
            hits.append(word)
    return hits


def _render_pdf(html: str, path: Path) -> None:
    try:
        from weasyprint import HTML

        HTML(string=html).write_pdf(path)
    except Exception as exc:
        path.write_text("PDF 渲染失败:\n" + str(exc), encoding="utf-8")

