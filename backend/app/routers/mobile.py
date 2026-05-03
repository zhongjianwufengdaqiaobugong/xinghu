from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from app.database import get_master_db, get_tenant_session
from app.models.master import Organization
from app.models.tenant import Task, Room, Employee, Asset, AssetCategory, InventoryRecord, TaskRoomStatus, Area, StudentRiskProfile, StudentPhoto
from app.schemas.schemas import (
    EmployeeLoginRequest, AssetCreate, AssetResponse, InventoryConfirm, InventoryRecordResponse, CategoryResponse
)
from app.utils.file_handler import save_upload_image
from app.utils.audit_log import write_audit, get_client_ip
from app.rate_limit import limiter
import re

router = APIRouter(prefix="/api/mobile", tags=["狮友移动端"])

def _clean_name(name: str) -> str:
    """去除姓名中的所有空格、制表符等不可见字符"""
    if not name:
        return ""
    return re.sub(r'[\s\u3000\t\r\n]+', '', name).strip()

def _verify_employee(tenant_db, name: str):
    """盲验证：检查姓名是否在狮友列表中（已清理空格后比对）"""
    cleaned = _clean_name(name)
    if not cleaned:
        raise HTTPException(status_code=400, detail="请输入姓名")
    emp = tenant_db.query(Employee).filter(Employee.name == cleaned, Employee.status == 1).first()
    if not emp:
        raise HTTPException(status_code=403, detail="该姓名未在系统中登记，请联系管理员")
    return cleaned

def _get_org_and_db(org_code: str, master_db: Session):
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在或已禁用")
    TenantSession = get_tenant_session(org.db_name)
    return org, TenantSession()

def _get_room_inventory_records(tenant_db, task_id: int, room_id: int):
    """获取小组的所有家访记录（按 asset_id 查询，避免 room_id 不同步问题）"""
    room_assets = tenant_db.query(Asset).filter(
        Asset.room_id == room_id, Asset.is_active == 1, Asset.status == "approved"
    ).all()
    # 家访中新发现的资产（已建 Asset 但尚未审核）
    new_discovery_assets = tenant_db.query(Asset).filter(
        Asset.room_id == room_id, Asset.is_active == 1,
        Asset.task_id == task_id, Asset.status == "pending"
    ).all()
    existing_ids = {a.id for a in room_assets}
    for a in new_discovery_assets:
        if a.id not in existing_ids:
            room_assets.append(a)

    asset_ids = [a.id for a in room_assets]
    if asset_ids:
        records = tenant_db.query(InventoryRecord).filter(
            InventoryRecord.task_id == task_id, InventoryRecord.asset_id.in_(asset_ids)
        ).all()
    else:
        records = []
    # 向后兼容：旧数据中 new_found 记录可能没有 asset_id
    new_found_legacy = tenant_db.query(InventoryRecord).filter(
        InventoryRecord.task_id == task_id, InventoryRecord.room_id == room_id,
        InventoryRecord.status == "new_found", InventoryRecord.asset_id == None
    ).all()
    all_records = list({r.id: r for r in records + new_found_legacy}.values())
    return room_assets, all_records

# ===== Room Search (fuzzy) =====
@router.get("/{org_code}/rooms/search", summary="模糊搜索小组")
def search_rooms(org_code: str, q: str = "", master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        query = tenant_db.query(Room).filter(Room.status == 1)
        if q.strip():
            keyword = f"%{q.strip()}%"
            query = query.filter(
                (Room.number.like(keyword)) | (Room.name.like(keyword))
            )
        rooms = query.order_by(Room.area_id, Room.number).limit(50).all()
        # Sort: exact number match first, then by area_id + number
        q_stripped = q.strip()
        if q_stripped:
            rooms.sort(key=lambda r: (0 if r.number == q_stripped else 1, r.area_id, r.number))
        result = []
        for r in rooms:
            area = tenant_db.query(Area).filter(Area.id == r.area_id).first()
            result.append({
                "id": r.id, "number": r.number,
                "name": r.name or "", "area_name": area.name if area else ""
            })
        return result
    finally:
        tenant_db.close()

# ===== Employee Login =====
@router.post("/{org_code}/login", summary="狮友登录(编号+公共密码)")
@limiter.limit("5/minute")
def employee_login(request: Request, org_code: str, req: EmployeeLoginRequest, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        # Find active task with matching password
        active_tasks = tenant_db.query(Task).filter(Task.status == "active").all()
        valid_task = None
        for t in active_tasks:
            if t.public_password == req.password:
                valid_task = t
                break
        if not valid_task:
            write_audit(org_code, f"小组{req.room_number or req.room_id or '?'}", "狮友登录失败", "公共密码错误", get_client_ip(request))
            raise HTTPException(status_code=401, detail="公共密码错误或任务已结束")

        # Find room by id, number, or name
        room = None
        if req.room_id:
            room = tenant_db.query(Room).filter(Room.id == req.room_id, Room.status == 1).first()
        if not room and req.room_number:
            room = tenant_db.query(Room).filter(Room.number == req.room_number, Room.status == 1).first()
        if not room and req.room_name:
            room = tenant_db.query(Room).filter(Room.name == req.room_name, Room.status == 1).first()
        if not room:
            raise HTTPException(status_code=404, detail="小组不存在，请检查编号或小组名")

        from app.utils.auth import create_access_token
        token = create_access_token({
            "sub": "room_" + str(room.id),
            "room_id": room.id, "room_number": room.number,
            "role": "employee", "org_code": org_code, "db_name": org.db_name,
            "task_id": valid_task.id, "task_type": valid_task.task_type
        })

        write_audit(org_code, f"小组{room.number}", "狮友登录", f"任务:{valid_task.title} 小组:{room.number}", get_client_ip(request))

        return {
            "access_token": token, "token_type": "bearer",
            "room_id": room.id,
            "room_number": room.number, "room_name": room.name,
            "task_id": valid_task.id, "task_type": valid_task.task_type,
            "task_title": valid_task.title, "need_review": valid_task.need_review
        }
    finally:
        tenant_db.close()

# ===== Task Info =====
@router.get("/{org_code}/tasks/{task_id}/info", summary="获取任务信息")
def get_task_info(org_code: str, task_id: int, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        task = tenant_db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        return {
            "id": task.id, "title": task.title, "task_type": task.task_type,
            "status": task.status, "need_review": task.need_review
        }
    finally:
        tenant_db.close()

# ===== Student Categories =====
@router.get("/{org_code}/categories", summary="获取学生类别(含子类别)")
def get_categories(org_code: str, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        cats = tenant_db.query(AssetCategory).filter(AssetCategory.status == 1).order_by(AssetCategory.sort_order, AssetCategory.id).all()
        parent_map = {}
        children_map = {}
        for c in cats:
            item = {"id": c.id, "name": c.name, "code_prefix": c.code_prefix, "parent_id": c.parent_id}
            if c.parent_id:
                children_map.setdefault(c.parent_id, []).append(item)
            else:
                parent_map[c.id] = item
                parent_map[c.id]["children"] = []
        for pid, children in children_map.items():
            if pid in parent_map:
                parent_map[pid]["children"] = children
        return list(parent_map.values())
    finally:
        tenant_db.close()

# ===== Employee Name Verification (盲验证) =====
@router.post("/{org_code}/verify-name", summary="验证狮友姓名")
def verify_employee_name(org_code: str, name: str = Form(...), master_db: Session = Depends(get_master_db)):
    """验证姓名是否在狮友列表中，不暴露任何狮友信息"""
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        _verify_employee(tenant_db, name)
        return {"valid": True}
    finally:
        tenant_db.close()

# ===== Employee Name Fuzzy Search =====
@router.get("/{org_code}/employees/suggest", summary="姓名模糊匹配")
def suggest_employee_name(org_code: str, q: str = "", room_id: Optional[int] = None, master_db: Session = Depends(get_master_db)):
    """根据输入的关键字模糊匹配狮友姓名，返回候选列表"""
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        keyword = _clean_name(q)
        if not keyword:
            return []
        query = tenant_db.query(Employee.name).filter(
            Employee.status == 1,
            Employee.name.like(f"%{keyword}%")
        )
        if room_id:
            query = query.filter(Employee.room_id == room_id)
        names = query.order_by(Employee.id).limit(20).all()
        return [n[0] for n in names]
    finally:
        tenant_db.close()

# ===== Asset Registration (首次建档) =====
@router.post("/{org_code}/assets/register", summary="上报资产(建档)")
async def register_asset(
    org_code: str,
    request: Request,
    task_id: int = Form(...),
    room_id: int = Form(...),
    category_id: int = Form(...),
    name: str = Form(...),
    custom_name: Optional[str] = Form(None),
    employee_name: str = Form(...),
    used_by: Optional[str] = Form(None),
    photo: UploadFile = File(...),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        task = tenant_db.query(Task).filter(Task.id == task_id, Task.status == "active").first()
        if not task:
            raise HTTPException(status_code=400, detail="任务不存在或已结束")

        cleaned_name = _verify_employee(tenant_db, employee_name)
        try:
            photo_path = await save_upload_image(photo, f"assets/{org_code}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        asset = Asset(
            task_id=task_id, room_id=room_id, category_id=category_id,
            name=name, custom_name=custom_name, photo_path=photo_path,
            registered_by=cleaned_name, used_by=_clean_name(used_by) if used_by else None,
            status="pending"
        )
        tenant_db.add(asset)
        tenant_db.commit()
        tenant_db.refresh(asset)
        write_audit(org_code, cleaned_name, "上报资产", f"资产: {name}, 小组ID:{room_id}", get_client_ip(request))
        return {"message": "资产上报成功，等待审核", "asset_id": asset.id}
    finally:
        tenant_db.close()

# ===== Update Registered Asset =====
@router.put("/{org_code}/assets/{asset_id}/update", summary="修改已建档资产")
async def update_registered_asset(
    org_code: str, asset_id: int,
    request: Request,
    category_id: int = Form(...),
    name: str = Form(...),
    employee_name: str = Form(...),
    used_by: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id, Asset.is_active == 1).first()
        if not asset:
            raise HTTPException(status_code=404, detail="资产不存在")
        cleaned_name = _verify_employee(tenant_db, employee_name)
        asset.category_id = category_id
        asset.name = name
        asset.registered_by = cleaned_name
        if used_by is not None:
            asset.used_by = _clean_name(used_by) if used_by else None
        if asset.status == "rejected":
            asset.status = "pending"
        if photo and photo.filename:
            try:
                photo_path = await save_upload_image(photo, f"assets/{org_code}")
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))
            asset.photo_path = photo_path
        tenant_db.commit()
        write_audit(org_code, cleaned_name, "修改资产", f"资产ID:{asset_id} 名称:{name}", get_client_ip(request))
        return {"message": "资产已更新"}
    finally:
        tenant_db.close()

# ===== Registration Room Complete =====
@router.post("/{org_code}/register/{task_id}/room/{room_id}/complete", summary="本小组建档完毕")
def complete_register_room(
    org_code: str, task_id: int, room_id: int,
    request: Request,
    employee_name: str = Form(...),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        cleaned_name = _verify_employee(tenant_db, employee_name)
        task = tenant_db.query(Task).filter(Task.id == task_id, Task.status == "active").first()
        if not task:
            raise HTTPException(status_code=400, detail="任务不存在或已结束")

        existing = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()

        if task.need_review == 1:
            # 状态保护：已复核完成的小组不重复提交
            if existing and existing.status == "completed":
                return {"message": "本小组建档已复核完成", "need_review": False}
            # 允许 inventoried 状态重新提交（用户关闭复核面板后新增了资产，需要重新进入复核流程）

            if existing:
                existing.status = "inventoried"
                existing.completed_by = cleaned_name
                existing.reject_reason = ""
                existing.reviewed_by = None
                existing.reviewed_at = None
            else:
                trs = TaskRoomStatus(
                    task_id=task_id, room_id=room_id,
                    status="inventoried", completed_by=cleaned_name
                )
                tenant_db.add(trs)

            # 重新提交时清除管理员审核意见
            tenant_db.query(Asset).filter(
                Asset.task_id == task_id,
                Asset.room_id == room_id,
                Asset.is_active == 1,
                Asset.review_comment != ""
            ).update({"review_comment": ""})

            tenant_db.commit()
            write_audit(org_code, cleaned_name, "建档完成提交复核", f"小组ID:{room_id} 任务ID:{task_id}", get_client_ip(request))
            return {"message": "建档已完成，请交由其他人员复核", "need_review": True}
        else:
            # 不需要复核时，已完成的小组不重复提交
            if existing and existing.status == "completed":
                return {"message": "本小组建档完毕", "need_review": False}
            if existing:
                existing.status = "completed"
                existing.completed_by = cleaned_name
            else:
                trs = TaskRoomStatus(
                    task_id=task_id, room_id=room_id,
                    status="completed", completed_by=cleaned_name
                )
                tenant_db.add(trs)
            tenant_db.commit()
            write_audit(org_code, cleaned_name, "建档完成", f"小组ID:{room_id} 任务ID:{task_id}", get_client_ip(request))
            return {"message": "本小组建档完毕", "need_review": False}
    finally:
        tenant_db.close()

# ===== Registration Room Status =====
@router.get("/{org_code}/register/{task_id}/room/{room_id}/status", summary="获取建档小组状态")
def get_register_room_status(
    org_code: str, task_id: int, room_id: int,
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        return {
            "room_status": trs.status if trs else "not_started",
            "reject_reason": trs.reject_reason if trs else ""
        }
    finally:
        tenant_db.close()

# ===== Registration Review Data =====
@router.get("/{org_code}/register/{task_id}/room/{room_id}/review-data", summary="获取建档复核数据")
def get_register_review_data(
    org_code: str, task_id: int, room_id: int,
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        register_by = trs.completed_by if trs else ""

        # Get all pending assets for this room+task
        assets = tenant_db.query(Asset).filter(
            Asset.task_id == task_id, Asset.room_id == room_id
        ).order_by(Asset.id).all()

        result = []
        for a in assets:
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == a.category_id).first()
            result.append({
                "asset_id": a.id,
                "asset_code": a.asset_code or "",
                "asset_name": a.name or "",
                "category": cat.name if cat else "",
                "photo_path": a.photo_path,
                "status": a.status,
            })
        return {"register_by": register_by, "records": result}
    finally:
        tenant_db.close()

# ===== Registration Submit Review =====
@router.post("/{org_code}/register/{task_id}/room/{room_id}/submit-review", summary="提交建档复核结果")
def submit_register_review(
    org_code: str, task_id: int, room_id: int,
    request: Request,
    reviewer_name: str = Form(...),
    action: str = Form(...),
    reject_reason: str = Form(""),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        cleaned_reviewer = _verify_employee(tenant_db, reviewer_name)

        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        if not trs:
            raise HTTPException(status_code=400, detail="该小组尚未完成建档")
        if trs.status == "completed":
            raise HTTPException(status_code=400, detail="该小组已复核完成")

        if trs.completed_by and cleaned_reviewer == _clean_name(trs.completed_by):
            raise HTTPException(status_code=400, detail="复核人必须与建档人不同，请换人复核")

        from datetime import datetime
        now = datetime.now()

        if action == "reject":
            trs.status = "rejected"
            trs.reviewed_by = cleaned_reviewer
            trs.reviewed_at = now
            trs.reject_reason = reject_reason.strip() if reject_reason else ""
            tenant_db.commit()
            write_audit(org_code, cleaned_reviewer, "建档复核驳回", f"小组ID:{room_id} 原因:{reject_reason or '无'}", get_client_ip(request))
            return {"message": "已驳回，建档人可修正后重新提交"}
        else:
            trs.status = "completed"
            trs.reviewed_by = cleaned_reviewer
            trs.reviewed_at = now
            trs.reject_reason = ""
            tenant_db.commit()
            write_audit(org_code, cleaned_reviewer, "建档复核通过", f"小组ID:{room_id}", get_client_ip(request))
            return {"message": "复核完成，已提交管理员"}
    finally:
        tenant_db.close()

# ===== Get Room Assets =====
@router.get("/{org_code}/rooms/{room_id}/assets", response_model=List[AssetResponse], summary="获取小组资产列表")
def get_room_assets(org_code: str, room_id: int, task_id: Optional[int] = None, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        query = tenant_db.query(Asset).filter(
            Asset.room_id == room_id, Asset.is_active == 1
        )
        if task_id:
            # When task_id provided, return all assets for this task+room (including pending)
            query = query.filter(Asset.task_id == task_id)
        else:
            query = query.filter(Asset.status == "approved")
        assets = query.order_by(Asset.category_id, Asset.id).all()
        result = []
        room = tenant_db.query(Room).filter(Room.id == room_id).first()
        for a in assets:
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == a.category_id).first()
            result.append(AssetResponse(
                id=a.id, task_id=a.task_id, room_id=a.room_id,
                room_number=room.number if room else None,
                category_id=a.category_id, category_name=cat.name if cat else None,
                asset_code=a.asset_code, name=a.name, photo_path=a.photo_path,
                qr_code_path=a.qr_code_path, registered_by=a.registered_by,
                used_by=a.used_by,
                status=a.status, is_active=a.is_active, created_at=a.created_at
            ))
        return result
    finally:
        tenant_db.close()

# ===== Asset Scan (for inventory) =====
@router.get("/{org_code}/assets/{asset_id}/scan", summary="扫码获取资产信息")
def scan_asset(org_code: str, asset_id: int, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="资产不存在")
        room = tenant_db.query(Room).filter(Room.id == asset.room_id).first()
        cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
        return {
            "id": asset.id, "asset_code": asset.asset_code, "name": asset.name,
            "category": cat.name if cat else "", "room_id": asset.room_id,
            "room_number": room.number if room else "", "room_name": room.name if room else "",
            "photo_path": asset.photo_path, "registered_by": asset.registered_by,
            "used_by": asset.used_by or "",
            "risk_level": profile.current_risk_level if profile else None,
        }
    finally:
        tenant_db.close()

# ===== Archive View Auth (学生二维码扫码验证) =====
from pydantic import BaseModel as _BaseModel
class ArchiveVerifyRequest(_BaseModel):
    password: str

@router.post("/{org_code}/archive-verify", summary="档案查看验证(学生二维码)")
@limiter.limit("5/minute")
def archive_verify(request: Request, org_code: str, req: ArchiveVerifyRequest, master_db: Session = Depends(get_master_db)):
    """学生二维码扫码后需输入任务公共密码才能查看档案，防止任意人扫码即可看到隐私"""
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        active_tasks = tenant_db.query(Task).filter(Task.status == "active").all()
        for t in active_tasks:
            if t.public_password == req.password:
                write_audit(org_code, "档案查看", "验证通过", f"来源IP验证档案查看权限", get_client_ip(request))
                return {"verified": True}
        write_audit(org_code, "档案查看", "验证失败", "密码错误", get_client_ip(request))
        raise HTTPException(status_code=401, detail="密码错误，请输入当前任务的公共密码")
    finally:
        tenant_db.close()

# ===== Inventory Operations =====
@router.post("/{org_code}/inventory/confirm", summary="确认家访(扫码+拍照)")
async def confirm_inventory(
    org_code: str,
    request: Request,
    task_id: int = Form(...),
    asset_id: int = Form(...),
    room_id: int = Form(...),
    employee_name: str = Form(...),
    status: str = Form("confirmed"),
    used_by: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    photo_env: Optional[UploadFile] = File(None),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        # Validate task is active
        task = tenant_db.query(Task).filter(Task.id == task_id, Task.status == "active").first()
        if not task:
            raise HTTPException(status_code=400, detail="任务不存在或已结束")
        cleaned_name = _verify_employee(tenant_db, employee_name)
        # Check if already has a record for this asset
        existing = tenant_db.query(InventoryRecord).filter(
            InventoryRecord.task_id == task_id, InventoryRecord.asset_id == asset_id
        ).first()

        photo_path = None
        photo_env_path = None
        if photo:
            try:
                photo_path = await save_upload_image(photo, f"inventory/{org_code}")
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))
        if photo_env:
            try:
                photo_env_path = await save_upload_image(photo_env, f"inventory/{org_code}")
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))

        if existing:
            # Update existing record (e.g. after rejection)
            existing.employee_name = cleaned_name
            existing.status = status
            existing.room_id = room_id
            if status == "missing":
                existing.photo_path = None
                existing.photo_env_path = None
            else:
                if photo_path:
                    existing.photo_path = photo_path
                if photo_env_path:
                    existing.photo_env_path = photo_env_path
        else:
            record = InventoryRecord(
                task_id=task_id, asset_id=asset_id, room_id=room_id,
                employee_name=cleaned_name,
                photo_path=photo_path if status != "missing" else None,
                photo_env_path=photo_env_path if status != "missing" else None,
                status=status
            )
            tenant_db.add(record)
        # Update used_by on the asset if provided
        if used_by:
            asset_obj = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
            if asset_obj:
                asset_obj.used_by = _clean_name(used_by)
        # 家访照片同步写入成长照片表，便于在学生档案中查看
        if status == "confirmed":
            from datetime import date as _date
            today = _date.today()
            if photo_path:
                tenant_db.add(StudentPhoto(asset_id=asset_id, photo_path=photo_path, photo_type="child", taken_date=today, uploader_name=cleaned_name))
            if photo_env_path:
                tenant_db.add(StudentPhoto(asset_id=asset_id, photo_path=photo_env_path, photo_type="environment", taken_date=today, uploader_name=cleaned_name))
        tenant_db.commit()
        status_label = "确认" if status == "confirmed" else "缺失"
        write_audit(org_code, cleaned_name, f"家访{status_label}", f"资产ID:{asset_id} 小组ID:{room_id}", get_client_ip(request))
        return {"message": "家访确认成功"}
    finally:
        tenant_db.close()

# mark_missing 已合并到 confirm_inventory（前端传 status=missing 即可）

@router.post("/{org_code}/inventory/new-asset", summary="家访时新增资产")
async def add_new_asset(
    org_code: str,
    request: Request,
    task_id: int = Form(...),
    room_id: int = Form(...),
    employee_name: str = Form(...),
    new_asset_name: str = Form(...),
    category_id: int = Form(...),
    photo: UploadFile = File(...),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        # Validate task is active
        task = tenant_db.query(Task).filter(Task.id == task_id, Task.status == "active").first()
        if not task:
            raise HTTPException(status_code=400, detail="任务不存在或已结束")
        cleaned_name = _verify_employee(tenant_db, employee_name)

        # Validate category
        cat = tenant_db.query(AssetCategory).filter(
            AssetCategory.id == category_id, AssetCategory.status == 1
        ).first()
        if not cat:
            raise HTTPException(status_code=400, detail="学生类别不存在")

        try:
            photo_path = await save_upload_image(photo, f"inventory/{org_code}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        # 新发现 = 新建档：先建 Asset 记录，走审批流程获得编号和二维码
        asset = Asset(
            task_id=task_id, room_id=room_id, category_id=category_id,
            name=new_asset_name, photo_path=photo_path,
            registered_by=cleaned_name, status="pending", is_active=1
        )
        tenant_db.add(asset)
        tenant_db.flush()

        record = InventoryRecord(
            task_id=task_id, asset_id=asset.id, room_id=room_id,
            employee_name=cleaned_name, photo_path=photo_path,
            status="new_found", new_asset_name=new_asset_name,
            new_asset_category=cat.name
        )
        tenant_db.add(record)
        tenant_db.commit()
        write_audit(org_code, cleaned_name, "家访新增资产", f"资产: {new_asset_name}, 小组ID:{room_id}", get_client_ip(request))
        return {"message": "新发现资产已上报，等待管理员审核"}
    finally:
        tenant_db.close()

# ===== Get inventory status for a room =====
@router.get("/{org_code}/inventory/{task_id}/room/{room_id}", summary="获取小组家访状态")
def get_room_inventory(org_code: str, task_id: int, room_id: int, master_db: Session = Depends(get_master_db)):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        # Use helper to get records
        assets, all_records = _get_room_inventory_records(tenant_db, task_id, room_id)
        record_map = {r.asset_id: r for r in all_records if r.asset_id}
        new_found_records = [r for r in all_records if r.status == "new_found" and r.asset_id is None]

        # Get room status
        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        room_status = trs.status if trs else "not_started"
        reject_reason = trs.reject_reason if trs else ""

        # 预查评估和家访记录状态
        asset_ids = [a.id for a in assets]
        assessed_ids = set()
        bg_ids = set()
        if asset_ids:
            from app.models.tenant import AssessmentRecord, FamilyBackground
            assessed_rows = tenant_db.query(AssessmentRecord.asset_id).filter(
                AssessmentRecord.asset_id.in_(asset_ids)
            ).distinct().all()
            assessed_ids = {r[0] for r in assessed_rows}
            bg_rows = tenant_db.query(FamilyBackground.asset_id).filter(
                FamilyBackground.asset_id.in_(asset_ids)
            ).distinct().all()
            bg_ids = {r[0] for r in bg_rows}

        result = []
        for a in assets:
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == a.category_id).first()
            record = record_map.get(a.id)
            result.append({
                "asset_id": a.id, "asset_code": a.asset_code, "name": a.name,
                "category": cat.name if cat else "", "photo_path": a.photo_path,
                "used_by": a.used_by or "",
                "inventory_status": record.status if record else "pending",
                "inventory_photo": record.photo_path if record else None,
                "inventory_env_photo": record.photo_env_path if record else None,
                "has_assessment": a.id in assessed_ids,
                "has_family_bg": a.id in bg_ids,
            })

        # Add new_found records
        for r in new_found_records:
            result.append({
                "asset_id": None, "asset_code": "新发现", "name": r.new_asset_name,
                "category": r.new_asset_category or "", "photo_path": r.photo_path,
                "inventory_status": "new_found", "inventory_photo": r.photo_path
            })

        return {"assets": result, "room_status": room_status, "reject_reason": reject_reason}
    finally:
        tenant_db.close()

# ===== Inventory Room Complete =====
@router.post("/{org_code}/inventory/{task_id}/room/{room_id}/complete", summary="本小组家访完毕")
def complete_inventory_room(
    org_code: str, task_id: int, room_id: int,
    request: Request,
    employee_name: str = Form(...),
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        cleaned_name = _verify_employee(tenant_db, employee_name)
        task = tenant_db.query(Task).filter(Task.id == task_id, Task.status == "active").first()
        if not task:
            raise HTTPException(status_code=400, detail="任务不存在或已结束")

        # Get existing room status (allow re-submission even if previously completed)
        existing = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()

        if task.need_review == 1:
            # 状态保护：已复核完成的小组不重复提交
            if existing and existing.status == "completed":
                return {"message": "本小组家访已复核完成", "need_review": False}

            # Need review: set status to 'inventoried', clear previous rejection info
            if existing:
                existing.status = "inventoried"
                existing.completed_by = cleaned_name
                existing.reject_reason = ""
                existing.reviewed_by = None
                existing.reviewed_at = None
            else:
                trs = TaskRoomStatus(
                    task_id=task_id, room_id=room_id,
                    status="inventoried", completed_by=cleaned_name
                )
                tenant_db.add(trs)

            # Sync room_id on all records
            _, records = _get_room_inventory_records(tenant_db, task_id, room_id)
            for r in records:
                r.room_id = room_id

            tenant_db.commit()
            write_audit(org_code, cleaned_name, "家访完成提交复核", f"小组ID:{room_id} 任务ID:{task_id}", get_client_ip(request))
            return {"message": "家访已完成，请交由其他人员复核", "need_review": True}
        else:
            # No review needed: mark as completed
            if existing and existing.status == "completed":
                return {"message": "本小组家访完毕", "need_review": False}
            if existing:
                existing.status = "completed"
                existing.completed_by = cleaned_name
            else:
                trs = TaskRoomStatus(
                    task_id=task_id, room_id=room_id,
                    status="completed", completed_by=cleaned_name
                )
                tenant_db.add(trs)
            tenant_db.commit()
            write_audit(org_code, cleaned_name, "家访完成", f"小组ID:{room_id} 任务ID:{task_id}", get_client_ip(request))
            return {"message": "本小组家访完毕", "need_review": False}
    finally:
        tenant_db.close()

# ===== Get Review Data =====
@router.get("/{org_code}/inventory/{task_id}/room/{room_id}/review-data", summary="获取复核数据")
def get_review_data(
    org_code: str, task_id: int, room_id: int,
    master_db: Session = Depends(get_master_db)
):
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        # Get the original inventory person
        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        inventory_by = trs.completed_by if trs else ""

        # Use helper to get records
        room_assets, records = _get_room_inventory_records(tenant_db, task_id, room_id)

        result = []
        for r in records:
            original_photo = None
            asset_code = None
            asset_name = r.new_asset_name if r.status == "new_found" else None

            if r.asset_id:
                asset = tenant_db.query(Asset).filter(Asset.id == r.asset_id).first()
                if asset:
                    original_photo = asset.photo_path
                    asset_code = asset.asset_code
                    asset_name = asset.name

            result.append({
                "record_id": r.id,
                "asset_id": r.asset_id,
                "asset_code": asset_code or ("新发现" if r.status == "new_found" else ""),
                "asset_name": asset_name or "",
                "status": r.status,
                "original_photo": original_photo,
                "inventory_photo": r.photo_path,
                "inventory_env_photo": r.photo_env_path,
            })

        return {"inventory_by": inventory_by, "records": result}
    finally:
        tenant_db.close()

# ===== Submit Review =====
@router.post("/{org_code}/inventory/{task_id}/room/{room_id}/submit-review", summary="提交复核结果")
def submit_review(
    org_code: str, task_id: int, room_id: int,
    request: Request,
    reviewer_name: str = Form(...),
    action: str = Form(...),
    reject_reason: str = Form(""),
    master_db: Session = Depends(get_master_db)
):
    """复核人提交复核结果: action=approve(通过) / reject(驳回)"""
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        cleaned_reviewer = _verify_employee(tenant_db, reviewer_name)

        trs = tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task_id, TaskRoomStatus.room_id == room_id
        ).first()
        if not trs:
            raise HTTPException(status_code=400, detail="该小组尚未完成家访")
        if trs.status == "completed":
            raise HTTPException(status_code=400, detail="该小组已复核完成")

        # Validate reviewer is different from inventory person
        if trs.completed_by and cleaned_reviewer == _clean_name(trs.completed_by):
            raise HTTPException(status_code=400, detail="复核人必须与家访人不同，请换人复核")

        from datetime import datetime
        now = datetime.now()

        if action == "reject":
            # Reject: set status to rejected, keep all records
            trs.status = "rejected"
            trs.reviewed_by = cleaned_reviewer
            trs.reviewed_at = now
            trs.reject_reason = reject_reason.strip() if reject_reason else ""
            tenant_db.commit()
            write_audit(org_code, cleaned_reviewer, "家访复核驳回", f"小组ID:{room_id} 原因:{reject_reason or '无'}", get_client_ip(request))
            return {"message": "已驳回，家访人可修正后重新提交"}
        else:
            # Approve: mark as completed
            trs.status = "completed"
            trs.reviewed_by = cleaned_reviewer
            trs.reviewed_at = now
            trs.reject_reason = ""
            tenant_db.commit()
            write_audit(org_code, cleaned_reviewer, "家访复核通过", f"小组ID:{room_id}", get_client_ip(request))
            return {"message": "复核完成，已提交管理员"}
    finally:
        tenant_db.close()


# ===== 学生搜索（独立评估用） =====
@router.get("/{org_code}/assets/search", summary="搜索学生（用于独立评估）")
def search_assets(org_code: str, q: str = "", master_db: Session = Depends(get_master_db)):
    if not q or len(q.strip()) < 1:
        return []
    org, tenant_db = _get_org_and_db(org_code, master_db)
    try:
        keyword = q.strip()
        assets = tenant_db.query(Asset).filter(
            Asset.is_active == 1, Asset.status == "approved"
        ).filter(
            (Asset.name.contains(keyword)) | (Asset.asset_code.contains(keyword))
        ).limit(20).all()

        result = []
        for a in assets:
            room = tenant_db.query(Room).filter(Room.id == a.room_id).first()
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
            profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == a.id).first()
            result.append({
                "id": a.id, "name": a.name, "asset_code": a.asset_code,
                "room_number": room.number if room else None,
                "area_name": area.name if area else None,
                "risk_level": profile.current_risk_level if profile else "unknown",
            })
        return result
    finally:
        tenant_db.close()
