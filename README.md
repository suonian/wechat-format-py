# wechat-format-py

> Python 版本的微信/自媒体图文排版流水线工具，支持多稿批量转换、图片处理、主题切换、发布钩子等场景。

## ✨ 功能亮点
- Markdown → 微信/头条/小红书 等平台 HTML，内置多套主题。
- 支持单文件/目录批量处理，自动生成输出清单。
- 解析 Front Matter、生成目录 (TOC)、引用/脚注列表。
- 自动处理本地图片：复制到 `assets/`、可选压缩/转 Base64。
- 内容健康检查：缺失图片、空链接、过长段落、敏感词告警。
- 输出 HTML/Markdown/PDF，多渠道复用。
- CLI + Python API + 可配置钩子，方便融入 CI/CD。

## 🚀 安装与使用

```bash
cd wechat-format-py
pip install -e .

# 基本用法
wechat-format-py article.md -o dist --theme wechat

# 批量转换并生成列表
wechat-format-py ./articles --recursive --image-dir dist/assets --toc --report report.json
```

### （可选）自动发布到微信公众号

> ⚠️ 仅在你已拥有合法的公众号后台权限时使用。请勿在仓库中提交任何密钥。

```bash
# 安装带 wechat 支持的依赖
pip install -e .[wechat]

export WECHAT_APPID="你的公众号 appid"
export WECHAT_SECRET="你的公众号 app secret"
```

在 Python 代码或额外脚本中：

```python
from wechat_format_py import convert_path, ConversionOptions
from wechat_format_py.wechat_mp import get_access_token, create_draft, publish_draft

options = ConversionOptions(
    input_path=Path("article.md"),
    output_dir=Path("dist"),
)
options.resolve_paths()
result = convert_path(options)[0]
html = result.primary_output.read_text(encoding="utf-8")

token = get_access_token()
draft = create_draft(token, html_content=html, title="测试文章")
publish_info = publish_draft(token, media_id=draft["media_id"])
```

## 📦 目录结构
```
wechat-format-py
├── pyproject.toml
├── README.md
├── src/wechat_format_py/
│   ├── cli.py
│   ├── converter.py
│   ├── config.py
│   ├── themes/
│   │   ├── wechat.css
│   │   └── xhs.css
│   └── templates/
│       └── article.html
└── tests/
```

## ✅ 状态 & TODO
- [x] CLI / API
- [x] 图片与素材复制
- [x] TOC / 引用
- [x] Lint 报告
- [x] 微信公众号后台 API 对接骨架（wechat_mp，可选）
- [ ] 扩展更多平台主题（欢迎 PR）

## 📄 许可证

[MIT](./LICENSE)

