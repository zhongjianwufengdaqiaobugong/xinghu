"""学生档案路由 — 基本信息(模块一)与家访记录(模块二)的CRUD"""

from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database import get_master_db, get_tenant_session
from app.models.master import Organization
from app.models.tenant import Asset, StudentProfile, FamilyBackground, StudentPhoto
from app.schemas.schemas import (
    StudentProfileUpdate, StudentProfileResponse,
    FamilyBackgroundCreate, FamilyBackgroundUpdate, FamilyBackgroundResponse,
)
from app.utils.auth import get_current_admin, verify_org_access
from app.utils.audit_log import write_audit, get_client_ip
from app.utils.file_handler import save_upload_image
from typing import Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/profile", tags=["学生档案"])


# ===== 工具函数 =====

def _get_org_and_db(org_code: str, master_db: Session, admin: dict):
    """管理端：验证权限 + 获取租户数据库"""
    verify_org_access(org_code, admin)
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在或已禁用")
    return org, get_tenant_session(org.db_name)()


def _get_org_db_public(org_code: str, master_db: Session):
    """移动端：仅验证org_code有效性，无需admin认证"""
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在")
    return org, get_tenant_session(org.db_name)()


def _calc_age(birth_date):
    """从出生日期计算年龄"""
    if not birth_date:
        return None
    today = date.today()
    age = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        age -= 1
    return age


def _profile_to_dict(profile, asset):
    """将StudentProfile + Asset组装为响应字典"""
    result = {
        "asset_id": asset.id,
        "name": asset.name,
        "asset_code": asset.asset_code,
        "photo_path": asset.photo_path,
        "gender": None, "birth_date": None, "age": None,
        "height": None, "hobbies": None, "personality": None,
        "dream": None, "health_condition": None,
        "grade": None, "school_name": None, "is_enrolled": None,
        "favorite_subjects": None, "weak_subjects": None, "academic_performance": None,
        "residence": None, "contact_info": None,
        "family_members": None,
        "first_aid_date": None, "aid_years": None, "aid_status": None,
        "special_needs": None,
    }
    if profile:
        for field in [
            "gender", "birth_date", "height", "hobbies", "personality",
            "dream", "health_condition",
            "grade", "school_name", "is_enrolled",
            "favorite_subjects", "weak_subjects", "academic_performance",
            "residence", "contact_info", "family_members",
            "first_aid_date", "aid_years", "aid_status",
            "special_needs",
        ]:
            val = getattr(profile, field, None)
            if val is not None and isinstance(val, date) and not isinstance(val, datetime):
                result[field] = val.isoformat()
            else:
                result[field] = val
        result["age"] = _calc_age(profile.birth_date)
    return result


def _bg_to_dict(bg):
    """将FamilyBackground转为响应字典"""
    return {
        "id": bg.id,
        "asset_id": bg.asset_id,
        "task_id": bg.task_id,
        "recorder_name": bg.recorder_name,
        "visit_date": bg.visit_date.isoformat() if bg.visit_date else None,
        "family_structure": bg.family_structure,
        "parents_occupation": bg.parents_occupation,
        "economic_status": bg.economic_status,
        "main_difficulties": bg.main_difficulties,
        "health_issues": bg.health_issues,
        "emergencies": bg.emergencies,
        "housing": bg.housing,
        "caregiver": bg.caregiver,
        "family_support": bg.family_support,
        "siblings_info": bg.siblings_info,
        "family_education": bg.family_education,
        "cat_family_living": getattr(bg, 'cat_family_living', None),
        "cat_economy": getattr(bg, 'cat_economy', None),
        "cat_health_safety": getattr(bg, 'cat_health_safety', None),
        "cat_education_support": getattr(bg, 'cat_education_support', None),
        "raw_observation": getattr(bg, 'raw_observation', None),
        "created_at": bg.created_at.isoformat() if bg.created_at else None,
    }


def _upsert_profile(tenant_db, asset, data: StudentProfileUpdate):
    """创建或更新学生基本档案"""
    profile = tenant_db.query(StudentProfile).filter(StudentProfile.asset_id == asset.id).first()
    update_data = data.model_dump(exclude_unset=True)
    if profile:
        for k, v in update_data.items():
            setattr(profile, k, v)
    else:
        profile = StudentProfile(asset_id=asset.id, **update_data)
        tenant_db.add(profile)
    tenant_db.commit()
    tenant_db.refresh(profile)
    return profile


# ===== 管理端端点（需admin认证） =====

@router.get("/{org_code}/students/{asset_id}/profile", summary="获取学生基本信息")
def get_profile(org_code: str, asset_id: int,
                master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        profile = tenant_db.query(StudentProfile).filter(StudentProfile.asset_id == asset_id).first()
        return _profile_to_dict(profile, asset)
    finally:
        tenant_db.close()


@router.put("/{org_code}/students/{asset_id}/profile", summary="创建或更新学生基本信息")
def update_profile(org_code: str, asset_id: int, data: StudentProfileUpdate, request: Request,
                   master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not asset.is_active:
            raise HTTPException(status_code=400, detail="该学生已变更，无法编辑")
        profile = _upsert_profile(tenant_db, asset, data)
        write_audit(org_code, admin.get("username", "admin"), "更新学生档案",
                    f"学生: {asset.name}({asset.asset_code})", get_client_ip(request))
        return _profile_to_dict(profile, asset)
    finally:
        tenant_db.close()


@router.get("/{org_code}/students/{asset_id}/family-backgrounds", summary="获取家访记录列表")
def list_family_backgrounds(org_code: str, asset_id: int,
                            master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        records = tenant_db.query(FamilyBackground).filter(
            FamilyBackground.asset_id == asset_id
        ).order_by(FamilyBackground.created_at.desc()).all()
        return {"total": len(records), "records": [_bg_to_dict(r) for r in records]}
    finally:
        tenant_db.close()


@router.post("/{org_code}/students/{asset_id}/family-backgrounds", summary="新增家访记录快照")
def create_family_background(org_code: str, asset_id: int, data: FamilyBackgroundCreate, request: Request,
                             master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not asset.is_active:
            raise HTTPException(status_code=400, detail="该学生已变更，无法编辑")
        bg = FamilyBackground(
            asset_id=asset_id,
            task_id=data.task_id,
            recorder_name=data.recorder_name,
            visit_date=data.visit_date or date.today(),
            family_structure=data.family_structure,
            parents_occupation=data.parents_occupation,
            economic_status=data.economic_status,
            main_difficulties=data.main_difficulties,
            health_issues=data.health_issues,
            emergencies=data.emergencies,
            housing=data.housing,
            caregiver=data.caregiver,
            family_support=data.family_support,
            siblings_info=data.siblings_info,
            family_education=data.family_education,
            cat_family_living=data.cat_family_living,
            cat_economy=data.cat_economy,
            cat_health_safety=data.cat_health_safety,
            cat_education_support=data.cat_education_support,
            raw_observation=data.raw_observation,
        )
        tenant_db.add(bg)
        tenant_db.commit()
        tenant_db.refresh(bg)
        write_audit(org_code, admin.get("username", "admin"), "新增家访记录",
                    f"学生: {asset.name}({asset.asset_code}), 记录人: {data.recorder_name}", get_client_ip(request))
        return _bg_to_dict(bg)
    finally:
        tenant_db.close()


@router.put("/{org_code}/students/{asset_id}/family-backgrounds/{bg_id}", summary="修改家访记录记录")
def update_family_background(org_code: str, asset_id: int, bg_id: int, data: FamilyBackgroundUpdate, request: Request,
                             master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        bg = tenant_db.query(FamilyBackground).filter(
            FamilyBackground.id == bg_id, FamilyBackground.asset_id == asset_id
        ).first()
        if not bg:
            raise HTTPException(status_code=404, detail="记录不存在")
        update_data = data.model_dump(exclude_unset=True)
        for k, v in update_data.items():
            setattr(bg, k, v)
        tenant_db.commit()
        tenant_db.refresh(bg)
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        write_audit(org_code, admin.get("username", "admin"), "修改家访记录",
                    f"学生: {asset.name if asset else asset_id}, 记录ID: {bg_id}", get_client_ip(request))
        return _bg_to_dict(bg)
    finally:
        tenant_db.close()


# ===== 移动端端点（无需admin认证） =====

@router.get("/{org_code}/mobile/students/{asset_id}/profile", summary="移动端获取学生基本信息")
def mobile_get_profile(org_code: str, asset_id: int, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        profile = tenant_db.query(StudentProfile).filter(StudentProfile.asset_id == asset_id).first()
        return _profile_to_dict(profile, asset)
    finally:
        tenant_db.close()


@router.put("/{org_code}/mobile/students/{asset_id}/profile", summary="移动端更新学生基本信息")
def mobile_update_profile(org_code: str, asset_id: int, data: StudentProfileUpdate, request: Request,
                          master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not asset.is_active:
            raise HTTPException(status_code=400, detail="该学生已变更，无法编辑")
        profile = _upsert_profile(tenant_db, asset, data)
        write_audit(org_code, "移动端用户", "更新学生档案",
                    f"学生: {asset.name}({asset.asset_code})", get_client_ip(request))
        return _profile_to_dict(profile, asset)
    finally:
        tenant_db.close()


@router.get("/{org_code}/mobile/students/{asset_id}/family-backgrounds", summary="移动端获取家访记录列表")
def mobile_list_family_backgrounds(org_code: str, asset_id: int,
                                   master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        records = tenant_db.query(FamilyBackground).filter(
            FamilyBackground.asset_id == asset_id
        ).order_by(FamilyBackground.created_at.desc()).all()
        return {"total": len(records), "records": [_bg_to_dict(r) for r in records]}
    finally:
        tenant_db.close()


@router.post("/{org_code}/mobile/students/{asset_id}/family-backgrounds", summary="移动端新增家访记录快照")
def mobile_create_family_background(org_code: str, asset_id: int, data: FamilyBackgroundCreate, request: Request,
                                    master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not asset.is_active:
            raise HTTPException(status_code=400, detail="该学生已变更，无法编辑")
        bg = FamilyBackground(
            asset_id=asset_id,
            task_id=data.task_id,
            recorder_name=data.recorder_name,
            visit_date=data.visit_date or date.today(),
            family_structure=data.family_structure,
            parents_occupation=data.parents_occupation,
            economic_status=data.economic_status,
            main_difficulties=data.main_difficulties,
            health_issues=data.health_issues,
            emergencies=data.emergencies,
            housing=data.housing,
            caregiver=data.caregiver,
            family_support=data.family_support,
            siblings_info=data.siblings_info,
            family_education=data.family_education,
            cat_family_living=data.cat_family_living,
            cat_economy=data.cat_economy,
            cat_health_safety=data.cat_health_safety,
            cat_education_support=data.cat_education_support,
            raw_observation=data.raw_observation,
        )
        tenant_db.add(bg)
        tenant_db.commit()
        tenant_db.refresh(bg)
        write_audit(org_code, data.recorder_name, "新增家访记录",
                    f"学生: {asset.name}({asset.asset_code})", get_client_ip(request))
        return _bg_to_dict(bg)
    finally:
        tenant_db.close()


@router.put("/{org_code}/mobile/students/{asset_id}/family-backgrounds/{bg_id}", summary="移动端修改家访记录记录")
def mobile_update_family_background(org_code: str, asset_id: int, bg_id: int,
                                    data: FamilyBackgroundUpdate, request: Request,
                                    master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        bg = tenant_db.query(FamilyBackground).filter(
            FamilyBackground.id == bg_id, FamilyBackground.asset_id == asset_id
        ).first()
        if not bg:
            raise HTTPException(status_code=404, detail="记录不存在")
        update_data = data.model_dump(exclude_unset=True)
        for k, v in update_data.items():
            setattr(bg, k, v)
        tenant_db.commit()
        tenant_db.refresh(bg)
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        write_audit(org_code, "移动端用户", "修改家访记录",
                    f"学生: {asset.name if asset else asset_id}, 记录ID: {bg_id}", get_client_ip(request))
        return _bg_to_dict(bg)
    finally:
        tenant_db.close()


# ===== 照片时间轴端点 =====

def _photo_to_dict(p):
    return {
        "id": p.id, "asset_id": p.asset_id, "photo_path": p.photo_path,
        "photo_type": getattr(p, 'photo_type', None) or "child",
        "taken_date": p.taken_date.isoformat() if p.taken_date else None,
        "uploader_name": p.uploader_name, "notes": p.notes,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


@router.get("/{org_code}/students/{asset_id}/photos", summary="获取学生照片列表")
def list_photos(org_code: str, asset_id: int,
                master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        photos = tenant_db.query(StudentPhoto).filter(
            StudentPhoto.asset_id == asset_id
        ).order_by(StudentPhoto.taken_date.is_(None), StudentPhoto.taken_date.desc(), StudentPhoto.created_at.desc()).all()
        return {"total": len(photos), "photos": [_photo_to_dict(p) for p in photos]}
    finally:
        tenant_db.close()


@router.post("/{org_code}/students/{asset_id}/photos", summary="上传学生照片")
async def upload_photo(org_code: str, asset_id: int, request: Request,
                       photo: UploadFile = File(...),
                       taken_date: Optional[str] = Form(None),
                       uploader_name: str = Form(...),
                       photo_type: Optional[str] = Form("child"),
                       notes: Optional[str] = Form(None),
                       master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        try:
            photo_path = await save_upload_image(photo, f"photos/{org_code}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        td = None
        if taken_date:
            try:
                td = date.fromisoformat(taken_date)
            except ValueError:
                pass
        record = StudentPhoto(
            asset_id=asset_id, photo_path=photo_path, photo_type=photo_type or "child",
            taken_date=td, uploader_name=uploader_name, notes=notes,
        )
        tenant_db.add(record)
        tenant_db.commit()
        tenant_db.refresh(record)
        write_audit(org_code, admin.get("username", "admin"), "上传学生照片",
                    f"学生: {asset.name}({asset.asset_code})", get_client_ip(request))
        return _photo_to_dict(record)
    finally:
        tenant_db.close()


@router.get("/{org_code}/mobile/students/{asset_id}/photos", summary="移动端获取学生照片列表")
def mobile_list_photos(org_code: str, asset_id: int, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        photos = tenant_db.query(StudentPhoto).filter(
            StudentPhoto.asset_id == asset_id
        ).order_by(StudentPhoto.taken_date.is_(None), StudentPhoto.taken_date.desc(), StudentPhoto.created_at.desc()).all()
        return {"total": len(photos), "photos": [_photo_to_dict(p) for p in photos]}
    finally:
        tenant_db.close()


@router.post("/{org_code}/mobile/students/{asset_id}/photos", summary="移动端上传学生照片")
async def mobile_upload_photo(org_code: str, asset_id: int, request: Request,
                              photo: UploadFile = File(...),
                              taken_date: Optional[str] = Form(None),
                              uploader_name: str = Form(...),
                              photo_type: Optional[str] = Form("child"),
                              notes: Optional[str] = Form(None),
                              master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_db_public(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        try:
            photo_path = await save_upload_image(photo, f"photos/{org_code}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        td = None
        if taken_date:
            try:
                td = date.fromisoformat(taken_date)
            except ValueError:
                pass
        record = StudentPhoto(
            asset_id=asset_id, photo_path=photo_path, photo_type=photo_type or "child",
            taken_date=td, uploader_name=uploader_name, notes=notes,
        )
        tenant_db.add(record)
        tenant_db.commit()
        tenant_db.refresh(record)
        write_audit(org_code, uploader_name, "移动端上传学生照片",
                    f"学生: {asset.name}({asset.asset_code})", get_client_ip(request))
        return _photo_to_dict(record)
    finally:
        tenant_db.close()


# ===== AI 观察记录整理 =====

@router.post("/{org_code}/mobile/students/{asset_id}/process-observation", summary="AI整理现场观察描述")
def process_observation(org_code: str, asset_id: int, body: dict,
                        master_db: Session = Depends(get_master_db)):
    """将狮友口语化的现场观察描述，通过AI整理为结构化的家访记录字段"""
    from app.utils.ai_helper import process_observation_text
    raw_text = body.get("raw_text", "").strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="请输入观察描述")
    if len(raw_text) > 2000:
        raise HTTPException(status_code=400, detail="描述文字不超过2000字")
    result = process_observation_text(raw_text)
    return {"fields": result}
