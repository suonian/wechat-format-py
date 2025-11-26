from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .config import ConversionOptions
from .converter import convert_path

console = Console()
app = typer.Typer(add_completion=False, help="Markdown → 微信/自媒体 排版工具")


def _parse_list(value: Optional[str]) -> tuple[str, ...]:
    if not value:
        return tuple()
    return tuple(v.strip() for v in value.split(",") if v.strip())


@app.command()
def run(
    input_path: Path = typer.Argument(..., help="Markdown 文件或目录"),
    output_dir: Path = typer.Option("./dist", "--output", "-o", help="输出根目录"),
    theme: str = typer.Option("wechat", help="排版主题"),
    recursive: bool = typer.Option(False, "--recursive/--no-recursive", help="目录模式是否递归"),
    toc: bool = typer.Option(True, "--toc/--no-toc", help="自动生成目录"),
    title: Optional[str] = typer.Option(None, help="覆盖文章标题"),
    image_dir: Optional[Path] = typer.Option(None, help="图片输出目录（默认 dist/assets）"),
    image_mode: str = typer.Option("copy", help="图片处理模式：copy/base64"),
    image_quality: int = typer.Option(85, min=10, max=100, help="JPG 压缩质量"),
    report: Optional[Path] = typer.Option(None, help="输出分析报告 JSON"),
    sensitive_words: Optional[str] = typer.Option(None, help="敏感词列表，逗号分隔"),
    platform: str = typer.Option("wechat", help="平台标签"),
    language: str = typer.Option("zh-CN", help="语言代码"),
    include: Optional[str] = typer.Option(None, help="包含模式，逗号分隔 (*.md,*.markdown)"),
    exclude: Optional[str] = typer.Option(None, help="排除模式，逗号分隔"),
    output_formats: str = typer.Option("html", help="输出格式，逗号分隔：html,markdown,pdf"),
    post_hook: Optional[str] = typer.Option(None, help="转换完成后执行的命令，{file}={输出路径}"),
) -> None:
    """
    将 Markdown 或目录中的内容渲染为自媒体友好的 HTML。
    """

    options = ConversionOptions(
        input_path=input_path,
        output_dir=output_dir,
        theme=theme,
        recursive=recursive,
        toc=toc,
        title=title,
        image_dir=image_dir,
        image_mode=image_mode,
        image_quality=image_quality,
        report_path=report,
        sensitive_words=_parse_list(sensitive_words),
        platform=platform,
        language=language,
        include_patterns=_parse_list(include) or ("*.md",),
        exclude_patterns=_parse_list(exclude),
        output_formats=_parse_list(output_formats) or ("html",),
        post_hook=post_hook,
    )
    options.resolve_paths()

    results = convert_path(options)

    table = Table(title="转换结果", show_lines=True)
    table.add_column("输入", overflow="fold")
    table.add_column("输出", overflow="fold")
    table.add_column("警告", justify="center")

    for result in results:
        warning = ",".join(result.warnings) if result.warnings else "-"
        table.add_row(str(result.input_path), "\n".join(str(p) for p in result.outputs), warning)

    console.print(table)

    if options.report_path:
        with options.report_path.open("w", encoding="utf-8") as fp:
            json.dump([r.model_dump() for r in results], fp, ensure_ascii=False, indent=2)
        console.print(f"[green]报告写入[/green] {options.report_path}")

    if options.post_hook:
        for result in results:
            env = {**dict(file=str(result.primary_output))}  # minimal placeholder
            cmd = options.post_hook.format(**env)
            console.print(f"[cyan]执行钩子[/cyan]: {cmd}")
            subprocess.run(cmd, shell=True, check=False)


def main() -> None:
    try:
        app()
    except KeyboardInterrupt:
        console.print("[yellow]已取消[/yellow]")
        sys.exit(1)


if __name__ == "__main__":
    main()

