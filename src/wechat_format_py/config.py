from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional


@dataclass(slots=True)
class ConversionOptions:
    input_path: Path
    output_dir: Path
    theme: str = "wechat"
    recursive: bool = False
    toc: bool = False
    title: Optional[str] = None
    image_dir: Optional[Path] = None
    image_mode: str = "copy"  # copy | base64
    image_quality: int = 85
    generate_pdf: bool = False
    lint: bool = True
    report_path: Optional[Path] = None
    extra_assets: List[Path] = field(default_factory=list)
    post_hook: Optional[str] = None
    sensitive_words: Iterable[str] = field(default_factory=list)
    platform: str = "wechat"  # 影响某些模板提示
    language: str = "zh-CN"
    include_patterns: Iterable[str] = field(default_factory=lambda: ("*.md",))
    exclude_patterns: Iterable[str] = field(default_factory=tuple)
    output_formats: Iterable[str] = field(default_factory=lambda: ("html",))
    enable_watch: bool = False

    def resolve_paths(self) -> None:
        self.input_path = self.input_path.expanduser().resolve()
        self.output_dir = self.output_dir.expanduser().resolve()
        if self.image_dir:
            self.image_dir = self.image_dir.expanduser().resolve()
        if self.report_path:
            self.report_path = self.report_path.expanduser().resolve()
        self.extra_assets = [p.expanduser().resolve() for p in self.extra_assets]

