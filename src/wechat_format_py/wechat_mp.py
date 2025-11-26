"""
微信公众平台发布相关的辅助模块（可选使用）。

本模块仅封装了常用接口的调用流程，方便在自动化流水线中对接公众号后台：
- 获取 access_token
- 创建草稿（draft）
- 提交发布（freepublish）

出于安全考虑：
- 不负责管理或保存密钥，仅从环境变量或函数参数中读取；
- 不自动重试或做复杂的错误恢复，交由上层脚本控制。

参考官方文档：
https://developers.weixin.qq.com/doc/offiaccount/Getting_Started/Overview.html
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional
import os

try:  # 可选依赖
    import requests
except ImportError:  # pragma: no cover
    requests = None


WECHAT_API_BASE = "https://api.weixin.qq.com"


class WechatMpError(RuntimeError):
    """公众号接口调用异常。"""


@dataclass
class WechatMpConfig:
    appid: str
    secret: str

    @classmethod
    def from_env(cls) -> "WechatMpConfig":
        """从环境变量读取配置。

        需要提前在 shell 或 CI 中设置：
        - WECHAT_APPID
        - WECHAT_SECRET
        """
        appid = os.environ.get("WECHAT_APPID")
        secret = os.environ.get("WECHAT_SECRET")
        if not appid or not secret:
            raise WechatMpError("缺少 WECHAT_APPID / WECHAT_SECRET 环境变量")
        return cls(appid=appid, secret=secret)


def _ensure_requests() -> None:
    if requests is None:
        raise WechatMpError("需要安装 requests 库才能使用 wechat_mp 模块，请执行：pip install wechat-format-py[wechat]")


def get_access_token(config: Optional[WechatMpConfig] = None) -> str:
    """获取公众号 access_token。

    官方接口：GET /cgi-bin/token?grant_type=client_credential&appid=APPID&secret=APPSECRET
    """
    _ensure_requests()
    cfg = config or WechatMpConfig.from_env()
    url = f"{WECHAT_API_BASE}/cgi-bin/token"
    resp = requests.get(
        url,
        params={
            "grant_type": "client_credential",
            "appid": cfg.appid,
            "secret": cfg.secret,
        },
        timeout=10,
    )
    data: Dict[str, Any] = resp.json()
    if "access_token" not in data:
        raise WechatMpError(f"获取 access_token 失败: {data}")
    return str(data["access_token"])


def create_draft(access_token: str, html_content: str, title: str, author: str = "") -> Dict[str, Any]:
    """创建图文草稿。

    官方接口：POST /cgi-bin/draft/add
    这里仅提供最简用法：单条图文，内容使用 convert 后的 HTML。
    """
    _ensure_requests()
    url = f"{WECHAT_API_BASE}/cgi-bin/draft/add"
    payload: Dict[str, Any] = {
        "articles": [
            {
                "title": title,
                "author": author,
                "content": html_content,
                "show_cover_pic": 0,
            }
        ]
    }
    resp = requests.post(url, params={"access_token": access_token}, json=payload, timeout=15)
    data: Dict[str, Any] = resp.json()
    if "media_id" not in data:
        raise WechatMpError(f"创建草稿失败: {data}")
    return data


def publish_draft(access_token: str, media_id: str) -> Dict[str, Any]:
    """提交草稿发布。

    官方接口：POST /cgi-bin/freepublish/submit
    """
    _ensure_requests()
    url = f"{WECHAT_API_BASE}/cgi-bin/freepublish/submit"
    payload = {"media_id": media_id}
    resp = requests.post(url, params={"access_token": access_token}, json=payload, timeout=15)
    data: Dict[str, Any] = resp.json()
    if data.get("errcode", 0) != 0:
        raise WechatMpError(f"发布草稿失败: {data}")
    return data


