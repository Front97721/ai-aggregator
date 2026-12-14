"""素材与作品接口：真实作品列表、收藏、文件夹、上传登记（数据持久化到 MySQL）。"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.database import get_db
from app.models import Asset, AssetFolder
from app.schemas import (
    AssetListResponse, AssetStats, AssetView, CreateAssetRequest, CreateFolderRequest,
    FolderView, SuccessResponse, UpdateAssetRequest,
)

router = APIRouter(prefix="/assets", tags=["素材"])


def _view(a: Asset) -> AssetView:
    return AssetView(
        id=a.id, type=a.type, title=a.title, url=a.url, favorite=bool(a.favorite),
        folderId=a.folder_id, source=a.source, capability=a.capability, createdAt=a.created_at,
    )


def _stats(db: Session, user_id: int) -> AssetStats:
    works = db.execute(
        select(func.count()).select_from(Asset).where(Asset.user_id == user_id)
    ).scalar() or 0
    favorites = db.execute(
        select(func.count()).select_from(Asset).where(
            Asset.user_id == user_id, Asset.favorite.is_(True)
        )
    ).scalar() or 0
    recent = db.execute(
        select(func.count()).select_from(Asset).where(
            Asset.user_id == user_id,
            Asset.created_at >= datetime.now() - timedelta(days=7),
        )
    ).scalar() or 0
    return AssetStats(works=int(works), favorites=int(favorites), recent=int(recent))


@router.get("", response_model=AssetListResponse, summary="素材列表（分页，默认每页 10 条）")
def list_assets(
    type: str | None = Query(default=None),
    favorite: bool | None = Query(default=None),
    recent: bool = Query(default=False),
    folderId: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=10, ge=1, le=50),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conds = [Asset.user_id == user.id]
    if type:
        conds.append(Asset.type == type)
    if favorite:
        conds.append(Asset.favorite.is_(True))
    if folderId is not None:
        conds.append(Asset.folder_id == folderId)

    total = db.execute(select(func.count()).select_from(Asset).where(*conds)).scalar() or 0
    stmt = (
        select(Asset).where(*conds)
        .order_by(Asset.id.desc())
        .offset((page - 1) * pageSize)
        .limit(pageSize)
    )
    rows = db.execute(stmt).scalars().all()
    return AssetListResponse(
        items=[_view(a) for a in rows],
        stats=_stats(db, user.id),
        page=page,
        pageSize=pageSize,
        hasMore=page * pageSize < int(total),
    )


@router.post("", response_model=AssetView, summary="登记上传素材")
def create_asset(
    req: CreateAssetRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    folder_id = req.folderId
    if folder_id is not None:
        folder = db.get(AssetFolder, folder_id)
        if not folder or folder.user_id != user.id:
            raise AppError("INVALID_PARAMS", "文件夹不存在")
    row = Asset(
        user_id=user.id, type=req.type, title=req.title or "上传素材",
        url=req.url, folder_id=folder_id, source="upload", favorite=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _view(row)


@router.patch("/{asset_id}", response_model=AssetView, summary="更新素材（收藏/移动文件夹/重命名）")
def update_asset(
    asset_id: int,
    req: UpdateAssetRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Asset, asset_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "素材不存在")
    if req.folderId is not None:
        folder = db.get(AssetFolder, req.folderId)
        if not folder or folder.user_id != user.id:
            raise AppError("INVALID_PARAMS", "文件夹不存在")
        row.folder_id = req.folderId
    if req.favorite is not None:
        row.favorite = req.favorite
    if req.title is not None:
        row.title = req.title
    db.commit()
    db.refresh(row)
    return _view(row)


@router.delete("/{asset_id}", response_model=SuccessResponse, summary="删除素材")
def delete_asset(
    asset_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Asset, asset_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "素材不存在")
    db.delete(row)
    db.commit()
    return SuccessResponse()


class BatchRequest(BaseModel):
    ids: list[int] = Field(min_length=1)
    folderId: int | None = None


@router.post("/batch/move", response_model=SuccessResponse, summary="批量移动到文件夹")
def batch_move(
    req: BatchRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.folderId is not None:
        folder = db.get(AssetFolder, req.folderId)
        if not folder or folder.user_id != user.id:
            raise AppError("INVALID_PARAMS", "文件夹不存在")
    rows = db.execute(
        select(Asset).where(Asset.user_id == user.id, Asset.id.in_(req.ids))
    ).scalars().all()
    for row in rows:
        row.folder_id = req.folderId
    db.commit()
    return SuccessResponse()


@router.post("/batch/delete", response_model=SuccessResponse, summary="批量删除素材")
def batch_delete(
    req: BatchRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Asset).where(Asset.user_id == user.id, Asset.id.in_(req.ids))
    ).scalars().all()
    for row in rows:
        db.delete(row)
    db.commit()
    return SuccessResponse()


# ---------- 文件夹 ----------
@router.get("/folders", response_model=list[FolderView], summary="文件夹列表")
def list_folders(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(AssetFolder).where(AssetFolder.user_id == user.id).order_by(AssetFolder.id.desc())
    ).scalars().all()
    counts = dict(db.execute(
        select(Asset.folder_id, func.count()).where(
            Asset.user_id == user.id, Asset.folder_id.isnot(None)
        ).group_by(Asset.folder_id)
    ).all())
    return [
        FolderView(id=r.id, name=r.name, count=int(counts.get(r.id, 0)), createdAt=r.created_at)
        for r in rows
    ]


@router.post("/folders", response_model=FolderView, summary="新建文件夹")
def create_folder(
    req: CreateFolderRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = req.name.strip()
    exists = db.execute(
        select(AssetFolder).where(AssetFolder.user_id == user.id, AssetFolder.name == name)
    ).scalar_one_or_none()
    if exists:
        raise AppError("INVALID_PARAMS", "同名文件夹已存在")
    row = AssetFolder(user_id=user.id, name=name)
    db.add(row)
    db.commit()
    db.refresh(row)
    return FolderView(id=row.id, name=row.name, count=0, createdAt=row.created_at)


@router.delete("/folders/{folder_id}", response_model=SuccessResponse, summary="删除文件夹（素材回到未分组）")
def delete_folder(
    folder_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(AssetFolder, folder_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "文件夹不存在")
    assets = db.execute(
        select(Asset).where(Asset.user_id == user.id, Asset.folder_id == folder_id)
    ).scalars().all()
    for a in assets:
        a.folder_id = None
    db.delete(row)
    db.commit()
    return SuccessResponse()
