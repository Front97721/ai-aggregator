"""文件上传接口：先传文件拿 fileKey，再创建任务（6.2 / 7.3）。

默认 OSS 未配置时落本地 uploads/ 便于本地联调；配置 OSS 后走阿里云对象存储。
"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.config import get_settings
from app.schemas import UploadResponse

router = APIRouter(prefix="/files", tags=["文件"])
settings = get_settings()


@router.post("/upload", response_model=UploadResponse, summary="上传文件")
async def upload_file(
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
):
    content = await file.read()
    ext = Path(file.filename or "file").suffix.lower()
    max_bytes = (
        settings.video_upload_max_bytes if ext in (".mp4", ".mov")
        else settings.oss_upload_max_bytes
    )
    if len(content) > max_bytes:
        raise AppError("FILE_TOO_LARGE")
    file_key = f"{user.id}/{uuid.uuid4().hex}{ext}"

    if settings.oss_bucket and settings.oss_access_key_id:
        import oss2
        auth = oss2.Auth(settings.oss_access_key_id, settings.oss_access_key_secret)
        bucket = oss2.Bucket(auth, f"https://{settings.oss_endpoint}", settings.oss_bucket)
        bucket.put_object(file_key, content)
        url = (
            f"https://{settings.oss_cdn_domain}/{file_key}"
            if settings.oss_cdn_domain
            else f"https://{settings.oss_bucket}.{settings.oss_endpoint}/{file_key}"
        )
    else:
        # 本地兜底：uploads/<user_id>/<uuid><ext>，与 storage.local_file_path 保持一致
        dest = settings.upload_dir / file_key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        from app.providers.storage import public_url

        url = public_url(file_key)

    return UploadResponse(fileKey=file_key, url=url)
