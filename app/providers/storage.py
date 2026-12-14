"""生成产物的持久化：把供应商返回的临时图片 URL / base64 落到本机可访问目录。

为什么要落盘：硅基流动 /images/generations 返回的 URL 是带有效期的临时链接，
直接透传给前端会导致「刚生成能看、过一会儿 404」。这里下载/解码后写入
uploads/generated/，再用 public_base_url 拼成稳定绝对地址；配置了阿里云 OSS
时同理可改为 put_object（见 api/files.py 的实现）。

原则：绝不伪造地址。下载失败时保留上游返回的真实 URL，并明确标记来源。
"""
from __future__ import annotations

import base64
import binascii
import logging
import uuid
from pathlib import Path

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_SUBDIR = "generated"


def public_url(relative_key: str) -> str:
    """把 uploads/ 下的相对 key 拼成前端可直接加载的绝对 URL。"""
    base = get_settings().public_base_url.rstrip("/")
    return f"{base}/static/{relative_key}"


def file_url(file_key: str) -> str:
    """上传文件（Original fileKey）对应的可访问地址：OSS 单桶直链或本地 /static。"""
    settings = get_settings()
    if settings.oss_bucket and settings.oss_access_key_id:
        if settings.oss_cdn_domain:
            return f"https://{settings.oss_cdn_domain}/{file_key}"
        return f"https://{settings.oss_bucket}.{settings.oss_endpoint}/{file_key}"
    return public_url(file_key)


def _write(content: bytes, suffix: str = ".png") -> str:
    settings = get_settings()
    key = f"{_SUBDIR}/{uuid.uuid4().hex}{suffix}"
    dest: Path = settings.upload_dir / key
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return public_url(key)


def _safe_suffix(filename: str) -> str:
    """只保留白名单扩展名，避免路径穿越与任意后缀写入。"""
    ext = Path(filename or "").suffix.lower()
    return ext if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp3", ".wav", ".m4a", ".mp4", ".pdf") else ".bin"


def persist_bytes(content: bytes, filename: str = "output.bin") -> str:
    """把二进制产物（图片/音频/视频）落盘并返回持久绝对地址。"""
    return _write(content, _safe_suffix(filename))


def local_file_path(file_key: str) -> Path:
    """把 uploads/ 相对 key 解析为本机绝对路径（防路径穿越）。"""
    settings = get_settings()
    base = settings.upload_dir.resolve()
    path = (base / file_key.replace("uploads/", "", 1)).resolve()
    if base not in path.parents and path != base:
        raise ValueError("非法的文件路径")
    return path


def url_to_local_path(url: str) -> Path:
    """把 /static/ 公开地址还原成本地文件路径（用于数字人视频合成）。"""
    marker = "/static/"
    if marker not in url:
        raise ValueError("仅支持本地持久化文件")
    return local_file_path(url.split(marker, 1)[1])


def new_generated_path(suffix: str = ".mp4") -> Path:
    """生成本地产物落盘路径（uploads/generated/<uuid><suffix>）。"""
    settings = get_settings()
    path = settings.upload_dir / _SUBDIR / f"{uuid.uuid4().hex}{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


async def file_key_bytes(file_key: str, timeout: float = 30.0) -> bytes:
    """读取已上传文件的字节：本地 uploads/ 或 http(s) 地址。"""
    if file_key.startswith(("http://", "https://")):
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(file_key)
        if resp.status_code != 200 or not resp.content:
            raise ValueError(f"下载文件失败（{resp.status_code}）")
        return resp.content
    return local_file_path(file_key).read_bytes()


async def file_key_to_data_uri(file_key: str, timeout: float = 30.0) -> str:
    """把上传文件或远程地址转成 data URI，供图像编辑/视频首帧接口使用。"""
    raw = await file_key_bytes(file_key, timeout)
    suffix = _safe_suffix(file_key.split("?")[0])
    mime = {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".webp": "image/webp", ".gif": "image/gif",
    }.get(suffix, "image/png")
    return f"data:{mime};base64,{base64.b64encode(raw).decode()}"


def _decode_data_uri(uri: str) -> tuple[bytes, str] | None:
    """解析 data:image/png;base64,xxx，返回 (字节, 扩展名)。"""
    if not uri.startswith("data:") or "," not in uri:
        return None
    head, payload = uri.split(",", 1)
    mime = head[5:].split(";", 1)[0].lower()
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw:
        return None
    ext = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }.get(mime, ".png")
    return raw, ext


def _sniff_ext(content: bytes) -> str:
    """部分 CDN 返回 application/octet-stream，用文件头识别真实类型。"""
    if len(content) >= 12 and content[4:8] == b"ftyp":
        return ".mp4"
    if content.startswith(b"\x89PNG"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"ID3") or content[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return ".mp3"
    if content[:4] == b"RIFF" and content[8:12] == b"WAVE":
        return ".wav"
    return ".png"


async def persist_generated(files: list[str], timeout: float = 30.0) -> list[str]:
    """把供应商产物转为持久可访问 URL；失败时返回上游真实 URL（不伪造）。"""
    out: list[str] = []
    for item in files:
        decoded = _decode_data_uri(item)
        if decoded:
            raw, ext = decoded
            out.append(_write(raw, ext))
            continue
        if not item.startswith(("http://", "https://")):
            # 无法识别的来源：原样返回，不猜测、不伪造
            out.append(item)
            continue
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                resp = await client.get(item)
            if resp.status_code != 200 or not resp.content:
                raise ValueError(f"download status {resp.status_code}")
            ctype = (resp.headers.get("content-type") or "").split(";", 1)[0].lower()
            ext = {
                "image/png": ".png",
                "image/jpeg": ".jpg",
                "image/webp": ".webp",
                "audio/mpeg": ".mp3",
                "audio/mp3": ".mp3",
                "audio/wav": ".wav",
                "video/mp4": ".mp4",
            }.get(ctype) or _sniff_ext(resp.content)
            out.append(_write(resp.content, ext))
        except (httpx.RequestError, ValueError) as exc:
            # 保留上游真实地址，保证结果不是假数据；仅记录可诊断信息
            logger.warning("生成图片落盘失败，改用上游原始地址：%s", type(exc).__name__)
            out.append(item)
    return out
