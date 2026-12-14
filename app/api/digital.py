"""数字人链路：形象克隆 → 声音克隆 → 文案 → 数字人视频合成（真实模型 + 本地合成）。"""
from __future__ import annotations

import asyncio
import subprocess
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.database import get_db
from app.domain.billing.quota import check_and_reserve
from app.models import Asset, DigitalAvatar, DigitalHumanJob, DigitalVoice, UserQuota
from app.providers.audio.siliconflow_voice import clone_voice
from app.providers.base import ProviderError, ProviderInput
from app.providers.registry import get_provider
from app.providers.storage import (
    file_key_bytes, local_file_path, new_generated_path, public_url,
    url_to_local_path,
)
from app.schemas import (
    CreateAvatarRequest, CreateDigitalHumanRequest, CreateVoiceRequest,
    DigitalAvatarView, DigitalHumanJobView, DigitalVoiceView, SuccessResponse,
)

router = APIRouter(prefix="/digital", tags=["数字人"])

AVATAR_CAP = "image.avatar_clone"
VOICE_CAP = "audio.voice_clone"
HUMAN_CAP = "video.digital_human"

_AVATAR_PROMPT = (
    "将照片中的人物转换为专业数字人形象照：保持人物五官与身份特征不变，"
    "正面半身构图，身体居中，干净的浅色纯色背景，均匀柔和的光线，高清写实，"
    "适合作为数字人视频的形象素材，不要出现文字与水印。"
)

_PRESET_VOICES = [
    {"name": "男声·沉稳", "uri": "FunAudioLLM/CosyVoice2-0.5B:alex"},
    {"name": "女声·亲和", "uri": "FunAudioLLM/CosyVoice2-0.5B:anna"},
    {"name": "男声·活力", "uri": "FunAudioLLM/CosyVoice2-0.5B:david"},
    {"name": "女声·温柔", "uri": "FunAudioLLM/CosyVoice2-0.5B:bella"},
]


def _refund(db: Session, user_id: int, capability: str, amount: int) -> None:
    q = db.execute(
        select(UserQuota).where(
            UserQuota.user_id == user_id, UserQuota.capability == capability
        )
    ).scalar_one_or_none()
    if q:
        q.remaining += amount
        db.commit()


def _avatar_view(a: DigitalAvatar) -> DigitalAvatarView:
    return DigitalAvatarView(id=a.id, name=a.name, imageUrl=a.image_url, createdAt=a.created_at)


def _voice_view(v: DigitalVoice) -> DigitalVoiceView:
    return DigitalVoiceView(id=v.id, name=v.name, voiceUri=v.voice_uri, createdAt=v.created_at)


# ---------- 形象克隆 ----------
@router.get("/avatars", response_model=list[DigitalAvatarView], summary="我的数字形象")
def list_avatars(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(DigitalAvatar).where(DigitalAvatar.user_id == user.id)
        .order_by(DigitalAvatar.id.desc())
    ).scalars().all()
    return [_avatar_view(a) for a in rows]


@router.post("/avatars", response_model=DigitalAvatarView, summary="上传照片克隆数字形象")
async def create_avatar(
    req: CreateAvatarRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    charge = check_and_reserve(db, user.id, AVATAR_CAP, 1)
    db.commit()
    try:
        provider = get_provider("provider-sf-image-edit-2509", AVATAR_CAP)
        out = await provider.execute(ProviderInput(prompt=_AVATAR_PROMPT, files=[req.fileKey]))
        if not out.files:
            raise ProviderError("形象克隆未返回图片")
        row = DigitalAvatar(user_id=user.id, name=req.name.strip()[:64], image_url=out.files[0])
        db.add(row)
        db.flush()
        db.add(Asset(
            user_id=user.id, capability=AVATAR_CAP, type="image",
            title=f"形象克隆·{row.name}", url=row.image_url, source="generated",
        ))
        db.commit()
        db.refresh(row)
        return _avatar_view(row)
    except Exception:
        _refund(db, user.id, AVATAR_CAP, charge)
        raise


# ---------- 声音克隆 ----------
@router.get("/voices", response_model=list[DigitalVoiceView], summary="我的克隆音色")
def list_voices(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(DigitalVoice).where(DigitalVoice.user_id == user.id)
        .order_by(DigitalVoice.id.desc())
    ).scalars().all()
    return [_voice_view(v) for v in rows]


@router.get("/preset-voices", summary="内置音色")
def preset_voices(user: CurrentUser = Depends(get_current_user)):
    return _PRESET_VOICES


@router.post("/voices", response_model=DigitalVoiceView, summary="上传参考音频克隆音色")
async def create_voice(
    req: CreateVoiceRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    charge = check_and_reserve(db, user.id, VOICE_CAP, 1)
    db.commit()
    try:
        raw = await file_key_bytes(req.fileKey, timeout=120)
        # SiliconFlow 音色名仅允许字母/数字/下划线/短横线，展示名单独存库
        slug = f"u{user.id}_{uuid.uuid4().hex[:10]}"
        uri = await clone_voice(
            raw, req.fileKey.split("/")[-1], req.refText.strip(), slug
        )
        row = DigitalVoice(
            user_id=user.id, name=req.name.strip()[:64],
            voice_uri=uri, ref_text=req.refText.strip(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return _voice_view(row)
    except Exception:
        _refund(db, user.id, VOICE_CAP, charge)
        raise


# ---------- 数字人视频 ----------
def _compose_video(image_path, audio_path, out_path) -> None:
    """用静态形象 + 配音合成 MP4（H.264/AAC，音轨决定时长）。"""
    try:
        import imageio_ffmpeg

        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise ProviderError("缺少视频合成组件 ffmpeg", "PROVIDER_NOT_CONFIGURED") from exc
    cmd = [
        ffmpeg, "-y",
        "-loop", "1", "-i", str(image_path),
        "-i", str(audio_path),
        "-c:v", "libx264", "-tune", "stillimage",
        "-vf", "scale=1080:-2,format=yuv420p",
        "-r", "25",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", "-movflags", "+faststart",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=240)
    if proc.returncode != 0:
        tail = (proc.stderr or b"").decode("utf-8", errors="ignore")[-500:]
        raise ProviderError(f"数字人视频合成失败：{tail}")


async def _tts(script: str, voice_uri: str) -> str:
    provider = get_provider("provider-sf-tts", "audio.tts")
    out = await provider.execute(
        ProviderInput(prompt=script, params={"voice": voice_uri})
    )
    if not out.files:
        raise ProviderError("配音生成失败")
    return out.files[0]


@router.get("/human", response_model=list[DigitalHumanJobView], summary="数字人视频记录（分页）")
def list_jobs(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=10, ge=1, le=50),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(DigitalHumanJob).where(DigitalHumanJob.user_id == user.id)
        .order_by(DigitalHumanJob.id.desc())
        .offset((page - 1) * pageSize).limit(pageSize)
    ).scalars().all()
    avatars = {
        a.id: a for a in db.execute(
            select(DigitalAvatar).where(DigitalAvatar.user_id == user.id)
        ).scalars().all()
    }
    return [
        DigitalHumanJobView(
            id=r.id, avatarId=r.avatar_id,
            avatarUrl=avatars[r.avatar_id].image_url if r.avatar_id in avatars else "",
            voiceName=r.voice_name, script=r.script, audioUrl=r.audio_url,
            videoUrl=r.video_url, status=r.status, createdAt=r.created_at,
        )
        for r in rows
    ]


@router.post("/human", response_model=DigitalHumanJobView, summary="生成数字人视频")
async def create_digital_human(
    req: CreateDigitalHumanRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    avatar = db.get(DigitalAvatar, req.avatarId)
    if not avatar or avatar.user_id != user.id:
        raise AppError("INVALID_PARAMS", "请先选择自己的数字形象")
    charge = check_and_reserve(db, user.id, HUMAN_CAP, 2)
    db.commit()
    try:
        audio_url = await _tts(req.script.strip(), req.voiceUri)
        audio_path = url_to_local_path(audio_url)
        image_path = url_to_local_path(avatar.image_url)
        out_path = new_generated_path(".mp4")
        await asyncio.to_thread(_compose_video, image_path, audio_path, out_path)
        video_url = public_url(f"generated/{out_path.name}")

        job = DigitalHumanJob(
            user_id=user.id, avatar_id=avatar.id, voice_name=req.voiceName or "自定义音色",
            voice_uri=req.voiceUri, script=req.script.strip(),
            audio_url=audio_url, video_url=video_url, status="succeeded",
        )
        db.add(job)
        db.flush()
        db.add(Asset(
            user_id=user.id, capability=HUMAN_CAP, type="video",
            title=f"数字人·{avatar.name}", url=video_url, source="generated",
        ))
        db.commit()
        db.refresh(job)
        return DigitalHumanJobView(
            id=job.id, avatarId=avatar.id, avatarUrl=avatar.image_url,
            voiceName=job.voice_name, script=job.script, audioUrl=audio_url,
            videoUrl=video_url, status=job.status, createdAt=job.created_at,
        )
    except Exception:
        _refund(db, user.id, HUMAN_CAP, charge)
        raise


@router.delete("/avatars/{avatar_id}", response_model=SuccessResponse, summary="删除数字形象")
def delete_avatar(
    avatar_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(DigitalAvatar, avatar_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "形象不存在")
    used = db.execute(
        select(func.count()).select_from(DigitalHumanJob).where(
            DigitalHumanJob.avatar_id == avatar_id
        )
    ).scalar() or 0
    if used:
        raise AppError("INVALID_PARAMS", "该形象已被数字人视频使用，不能删除")
    db.delete(row)
    db.commit()
    return SuccessResponse()


@router.delete("/voices/{voice_id}", response_model=SuccessResponse, summary="删除克隆音色")
def delete_voice(
    voice_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(DigitalVoice, voice_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "音色不存在")
    db.delete(row)
    db.commit()
    return SuccessResponse()
