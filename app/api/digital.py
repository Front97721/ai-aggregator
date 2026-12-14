"""数字人链路：形象克隆 → 声音克隆 → 文案 → 数字人视频合成（真实模型 + 本地合成）。"""
from __future__ import annotations

import asyncio
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.config import get_settings
from app.database import get_db
from app.domain.billing.quota import check_and_reserve
from app.domain.notifications.service import CATEGORY_TASK, notify
from app.models import Asset, DigitalAvatar, DigitalHumanJob, DigitalVoice, UserQuota
from app.providers.audio.siliconflow_voice import clone_voice
from app.providers.base import ProviderError, ProviderInput
from app.providers.registry import get_provider
from app.providers.storage import (
    file_key_bytes, file_url, local_file_path, new_generated_path, public_url,
    url_to_local_path,
)
from app.schemas import (
    CreateAvatarRequest, CreateDigitalHumanRequest, CreateDigitalHumanVoiceRequest,
    CreateVoiceRequest, DigitalAvatarView, DigitalHumanJobView, DigitalVoiceView,
    SuccessResponse,
)

router = APIRouter(prefix="/digital", tags=["数字人"])

AVATAR_CAP = "image.avatar_clone"
VOICE_CAP = "audio.voice_clone"
HUMAN_CAP = "video.digital_human"

# 视频拍摄规范：与前端「视频拍摄要求」面板、上传限制保持一致
_VIDEO_EXTS = (".mp4", ".mov")
_VIDEO_MIN_SECONDS = 30
_VIDEO_MAX_SECONDS = 6 * 60
_VIDEO_MIN_SHORT_EDGE = 360      # 分辨率不低于 360p
_VIDEO_MAX_LONG_EDGE = 3840      # 分辨率不高于 4K
_FACE_MIN_WIDTH_RATIO = 0.25     # 人脸宽度至少占画面宽度 1/4

_AVATAR_PROMPT = (
    "将视频截图中的人物转换为专业数字人形象照：保持人物五官与身份特征不变，"
    "正面半身构图，身体居中，干净的浅色纯色背景，均匀柔和的光线，高清写实，"
    "适合作为数字人视频的形象素材，不要出现文字与水印。"
)

# 语音驱动录音规范：H5 录音统一转 16k WAV，上传支持常见压缩格式
_DRIVE_AUDIO_EXTS = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".webm")
_DRIVE_MIN_SECONDS = 2
_DRIVE_MAX_SECONDS = 60

_DURATION_RE = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_VIDEO_STREAM_RE = re.compile(r"Stream #\d+:\d+.*?: Video: (.+)")
_SIZE_RE = re.compile(r"(\d{2,5})x(\d{2,5})")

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
    return DigitalAvatarView(
        id=a.id, name=a.name, imageUrl=a.image_url,
        videoUrl=a.video_url or "", durationSeconds=a.duration_seconds or 0,
        createdAt=a.created_at,
    )


def _voice_view(v: DigitalVoice) -> DigitalVoiceView:
    return DigitalVoiceView(id=v.id, name=v.name, voiceUri=v.voice_uri, createdAt=v.created_at)


# ---------- 形象克隆（输入：正面拍摄视频） ----------
def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise ProviderError("缺少视频处理组件 ffmpeg", "PROVIDER_NOT_CONFIGURED") from exc


def _probe_video(path: Path) -> tuple[float, int, int]:
    """读取视频时长与分辨率：ffmpeg 以 -i 单输入运行时会打印 metadata 到 stderr。"""
    proc = subprocess.run(
        [_ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True, timeout=120,
    )
    text = (proc.stderr or b"").decode("utf-8", errors="ignore")
    duration_match = _DURATION_RE.search(text)
    stream_match = _VIDEO_STREAM_RE.search(text)
    size_match = _SIZE_RE.search(stream_match.group(1)) if stream_match else None
    if not duration_match or not size_match:
        raise AppError("INVALID_PARAMS", "无法读取视频信息，请换一段 MP4/MOV 重试")
    hours, minutes, seconds = duration_match.groups()
    duration = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    return duration, int(size_match.group(1)), int(size_match.group(2))


def _validate_video(path: Path, file_key: str) -> tuple[float, int, int]:
    """按拍摄规范校验：格式、大小、时长、分辨率。"""
    if Path(file_key).suffix.lower() not in _VIDEO_EXTS:
        raise AppError("INVALID_PARAMS", "视频格式需为 MP4 或 MOV")
    if not path.exists():
        raise AppError("INVALID_PARAMS", "视频文件不存在，请重新上传")
    if path.stat().st_size > get_settings().video_upload_max_bytes:
        raise AppError("FILE_TOO_LARGE", "视频大小不能超过 300M")
    duration, width, height = _probe_video(path)
    if not (_VIDEO_MIN_SECONDS <= duration <= _VIDEO_MAX_SECONDS):
        raise AppError("INVALID_PARAMS", "视频时长需在 30 秒至 6 分钟之间")
    short_edge, long_edge = min(width, height), max(width, height)
    if short_edge < _VIDEO_MIN_SHORT_EDGE or long_edge > _VIDEO_MAX_LONG_EDGE:
        raise AppError("INVALID_PARAMS", "视频分辨率需介于 360p 与 4K 之间")
    return duration, width, height


def _probe_audio(path: Path) -> float:
    """读取音频时长：ffmpeg 以 -i 单输入运行时会把 metadata 打印到 stderr。"""
    proc = subprocess.run(
        [_ffmpeg_exe(), "-hide_banner", "-i", str(path)],
        capture_output=True, timeout=120,
    )
    text = (proc.stderr or b"").decode("utf-8", errors="ignore")
    match = _DURATION_RE.search(text)
    if not match:
        raise AppError("INVALID_PARAMS", "无法读取音频信息，请换一段 WAV / MP3 / M4A 重试")
    hours, minutes, seconds = match.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def _validate_drive_audio(path: Path, file_key: str) -> float:
    """语音驱动的录音/上传音频校验：格式、大小、时长。"""
    if Path(file_key).suffix.lower() not in _DRIVE_AUDIO_EXTS:
        raise AppError("INVALID_PARAMS", "音频格式需为 WAV / MP3 / M4A / AAC / OGG")
    if not path.exists():
        raise AppError("INVALID_PARAMS", "音频文件不存在，请重新录制或上传")
    if path.stat().st_size > get_settings().oss_upload_max_bytes:
        raise AppError("FILE_TOO_LARGE", "音频大小不能超过 50M")
    duration = _probe_audio(path)
    if not (_DRIVE_MIN_SECONDS <= duration <= _DRIVE_MAX_SECONDS):
        raise AppError(
            "INVALID_PARAMS",
            f"音频时长需在 {_DRIVE_MIN_SECONDS} 秒至 {_DRIVE_MAX_SECONDS} 秒之间",
        )
    return duration


def _extract_frame(video: Path, at: float, out: Path) -> bool:
    proc = subprocess.run(
        [_ffmpeg_exe(), "-hide_banner", "-y", "-ss", f"{at:.2f}", "-i", str(video),
         "-frames:v", "1", "-q:v", "2", str(out)],
        capture_output=True, timeout=180,
    )
    return proc.returncode == 0 and out.exists() and out.stat().st_size > 0


def _detect_faces(frame: Path) -> list[tuple[int, int, int, int]]:
    """本地人脸检测（OpenCV Haar），返回 (x, y, w, h) 列表。"""
    import cv2

    image = cv2.imread(str(frame))
    if image is None:
        return []
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape[:2]
    cascade = cv2.CascadeClassifier(
        str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
    )
    if cascade.empty():
        raise ProviderError("人脸检测组件加载失败", "PROVIDER_NOT_CONFIGURED")
    faces = cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=6,
        minSize=(max(24, width // 16), max(24, height // 16)),
    )
    return [(int(x), int(y), int(w), int(h)) for x, y, w, h in faces]


def _pick_reference_frame(video: Path, duration: float, user_id: int) -> tuple[str, float]:
    """抽 3 帧校验「单人正面 + 人脸占比」，把最适合的帧存为形象照参考图。"""
    import cv2

    with tempfile.TemporaryDirectory(prefix="avatar-") as tmp:
        best: tuple[Path, tuple[int, int, int, int]] | None = None
        for index, mark in enumerate((duration * 0.15, duration * 0.5, duration * 0.85)):
            frame = Path(tmp) / f"frame-{index}.png"
            if not _extract_frame(video, mark, frame):
                continue
            faces = _detect_faces(frame)
            if len(faces) > 1:
                raise AppError("INVALID_PARAMS", "视频需为单人正面出镜，请勿出现多人画面")
            if not faces:
                continue
            if best is None or faces[0][2] > best[1][2]:
                best = (frame, faces[0])
        if best is None:
            raise AppError("INVALID_PARAMS", "未识别到正面人脸，请正对镜头、脸部无遮挡后重拍")

        frame, face = best
        image = cv2.imread(str(frame))
        frame_width = image.shape[1] if image is not None else 0
        ratio = face[2] / frame_width if frame_width else 0.0
        if ratio < _FACE_MIN_WIDTH_RATIO:
            raise AppError("INVALID_PARAMS", "人脸宽度需不小于画面宽度的 1/4，请靠近镜头重拍")

        key = f"{user_id}/{uuid.uuid4().hex}.png"
        dest = get_settings().upload_dir / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(frame.read_bytes())
        return key, ratio


@router.get("/avatars", response_model=list[DigitalAvatarView], summary="我的数字形象")
def list_avatars(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(DigitalAvatar).where(DigitalAvatar.user_id == user.id)
        .order_by(DigitalAvatar.id.desc())
    ).scalars().all()
    return [_avatar_view(a) for a in rows]


@router.post("/avatars", response_model=DigitalAvatarView, summary="上传拍摄视频克隆数字形象")
async def create_avatar(
    req: CreateAvatarRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        video_path = local_file_path(req.fileKey)
    except ValueError as exc:
        raise AppError("INVALID_PARAMS", "视频文件路径不合法") from exc
    # 先做硬性规范校验（格式/大小/时长/分辨率），不通过不扣配额
    duration, _, _ = await asyncio.to_thread(_validate_video, video_path, req.fileKey)

    charge = check_and_reserve(db, user.id, AVATAR_CAP, 1)
    db.commit()
    try:
        frame_key, _ = await asyncio.to_thread(
            _pick_reference_frame, video_path, duration, user.id
        )
        provider = get_provider("provider-sf-image-edit-2509", AVATAR_CAP)
        out = await provider.execute(ProviderInput(prompt=_AVATAR_PROMPT, files=[frame_key]))
        if not out.files:
            raise ProviderError("形象克隆未返回图片")
        video_url = file_url(req.fileKey)
        row = DigitalAvatar(
            user_id=user.id, name=req.name.strip()[:64], image_url=out.files[0],
            video_url=video_url, duration_seconds=int(round(duration)),
        )
        db.add(row)
        db.flush()
        db.add(Asset(
            user_id=user.id, capability=AVATAR_CAP, type="video",
            title=f"形象拍摄视频·{row.name}", url=video_url, source="upload",
        ))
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
    ffmpeg = _ffmpeg_exe()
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
        notify(
            db, user.id, CATEGORY_TASK, "数字人视频已生成",
            f"形象「{avatar.name}」的数字人视频已完成，可在本页记录中查看与下载。",
            "/pages/digital/human",
        )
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


@router.post("/human/voice", response_model=DigitalHumanJobView, summary="语音驱动生成数字人视频")
async def create_digital_human_by_voice(
    req: CreateDigitalHumanVoiceRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """语音驱动：录音/上传的音频既是口播内容也是音色来源，驱动已选形象出片。"""
    avatar = db.get(DigitalAvatar, req.avatarId)
    if not avatar or avatar.user_id != user.id:
        raise AppError("INVALID_PARAMS", "请先选择自己的数字形象")
    try:
        audio_path = local_file_path(req.audioFileKey)
    except ValueError as exc:
        raise AppError("INVALID_PARAMS", "音频文件路径不合法") from exc
    # 先做硬性规范校验（格式/大小/时长），不通过不扣配额
    await asyncio.to_thread(_validate_drive_audio, audio_path, req.audioFileKey)

    charge = check_and_reserve(db, user.id, HUMAN_CAP, 2)
    db.commit()
    try:
        # 1) 真实语音识别模型：把这段音频转成口播文案（结果入库，记录里可直接看到说了什么）
        asr = get_provider("provider-sf-asr", "audio.asr")
        heard = await asr.execute(ProviderInput(files=[req.audioFileKey]))
        script = (heard.text or "").strip()
        if not script:
            raise ProviderError("没有识别到语音内容，请重新录制或换一段音频")
        # 2) 真实音色复刻：用这段音频零样本克隆音色，再用克隆音色合成同一段口播
        raw = await file_key_bytes(req.audioFileKey, timeout=120)
        slug = f"u{user.id}_{uuid.uuid4().hex[:10]}"
        voice_uri = await clone_voice(raw, req.audioFileKey.split("/")[-1], script, slug)
        audio_url = await _tts(script, voice_uri)
        # 3) 静态形象 + 驱动音频合成 MP4
        image_path = url_to_local_path(avatar.image_url)
        out_path = new_generated_path(".mp4")
        await asyncio.to_thread(_compose_video, image_path, url_to_local_path(audio_url), out_path)
        video_url = public_url(f"generated/{out_path.name}")

        job = DigitalHumanJob(
            user_id=user.id, avatar_id=avatar.id, voice_name="录音驱动·我的音色",
            voice_uri=voice_uri, script=script,
            audio_url=audio_url, video_url=video_url, status="succeeded",
        )
        db.add(job)
        db.flush()
        db.add(Asset(
            user_id=user.id, capability=HUMAN_CAP, type="video",
            title=f"数字人·{avatar.name}·语音驱动", url=video_url, source="generated",
        ))
        notify(
            db, user.id, CATEGORY_TASK, "数字人视频已生成",
            f"形象「{avatar.name}」的语音驱动视频已完成，可在本页记录中查看与下载。",
            "/pages/digital/human",
        )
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
