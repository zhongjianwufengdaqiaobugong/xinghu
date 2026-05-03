from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Union
from app.database import get_master_db, get_tenant_session
from app.models.master import Organization
from app.models.tenant import Admin, Area, Room, Employee, AssetCategory, Task, Asset, InventoryRecord, TaskRoomStatus, AssetDisposal, StudentRiskProfile, StudentProfile, StudentPhoto
from app.schemas.schemas import (
    LoginRequest, TokenResponse, AreaCreate, AreaUpdate, AreaResponse,
    RoomCreate, RoomBatchCreate, RoomUpdate, RoomResponse,
    EmployeeCreate, EmployeeResponse, CategoryCreate, CategoryResponse,
    TaskCreate, TaskResponse, AssetResponse, DashboardStats, InventoryProgress, RegisterProgress
)
from app.utils.auth import hash_password, verify_password, create_access_token, get_current_admin, verify_org_access
from app.utils.qrcode_gen import generate_task_qr
from app.utils.audit_log import write_audit, get_client_ip
from app.rate_limit import limiter
import io, openpyxl
import re

router = APIRouter(prefix="/api/admin", tags=["单位管理员"])

def _clean_emp_name(name: str) -> str:
    """去除狮友姓名中的所有空格、制表符等不可见字符"""
    if not name:
        return ""
    return re.sub(r'[\s\u3000\t\r\n]+', '', name).strip()

def _get_org_and_db(org_code: str, master_db: Session, admin: dict = None):
    if admin is not None:
        verify_org_access(org_code, admin)
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在或已禁用")
    TenantSession = get_tenant_session(org.db_name)
    return org, TenantSession()

def _close_tenant(tenant_db: Session):
    tenant_db.close()

def _next_asset_code(tenant_db, cat) -> str:
    """Generate the next unique asset code for a category using MAX instead of COUNT."""
    from sqlalchemy import func as sa_func
    max_existing = tenant_db.query(sa_func.max(Asset.asset_code)).filter(
        Asset.category_id == cat.id, Asset.asset_code.isnot(None)
    ).scalar()
    if max_existing:
        try:
            last_num = int(max_existing.split('-')[-1])
        except (ValueError, IndexError):
            last_num = tenant_db.query(Asset).filter(
                Asset.category_id == cat.id, Asset.asset_code.isnot(None)
            ).count()
    else:
        last_num = 0
    return f"{cat.code_prefix}-{str(last_num + 1).zfill(3)}"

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

def _get_review_info(trs, need_review: int):
    """统一的复核状态判断（单一来源）"""
    if need_review != 1:
        return None
    if trs and trs.status == "completed" and trs.reviewed_by:
        return {"status": "reviewed", "reviewed_by": trs.reviewed_by}
    elif trs and trs.status == "inventoried":
        return {"status": "pending", "inventory_by": trs.completed_by}
    elif trs and trs.status == "rejected":
        return {"status": "rejected", "reviewed_by": trs.reviewed_by, "reject_reason": trs.reject_reason or ""}
    else:
        return {"status": "not_started"}

def _calc_inventory_progress(tenant_db, task, rooms):
    """家访进度计算（唯一来源）"""
    total = tenant_db.query(Asset).filter(Asset.is_active == 1, Asset.status == "approved").count()
    active_asset_ids = set(
        r[0] for r in tenant_db.query(Asset.id).filter(Asset.is_active == 1, Asset.status == "approved").all()
    )
    records = tenant_db.query(InventoryRecord).filter(InventoryRecord.task_id == task.id).all()
    confirmed = sum(1 for r in records if r.status == "confirmed" and r.asset_id in active_asset_ids)
    missing = sum(1 for r in records if r.status == "missing" and r.asset_id in active_asset_ids)
    new_found = sum(1 for r in records if r.status == "new_found")
    flagged = sum(1 for r in records if r.review_status == "flagged")
    done = confirmed + missing

    # Build asset_id -> room_id map (stable grouping by asset's actual room)
    asset_room_map = dict(
        tenant_db.query(Asset.id, Asset.room_id).filter(
            Asset.is_active == 1, Asset.status == "approved"
        ).all()
    )

    # Batch-load all TRS records for this task
    trs_map = {
        t.room_id: t for t in tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task.id
        ).all()
    }

    # Batch-load area names
    area_ids = set(r.area_id for r in rooms)
    area_map = {a.id: a.name for a in tenant_db.query(Area).filter(Area.id.in_(area_ids)).all()} if area_ids else {}

    room_details = []
    for room in rooms:
        room_assets = tenant_db.query(Asset).filter(
            Asset.room_id == room.id, Asset.is_active == 1, Asset.status == "approved"
        ).count()
        if room_assets == 0:
            continue
        room_records = [r for r in records if r.asset_id and asset_room_map.get(r.asset_id) == room.id]
        room_records += [r for r in records if r.status == "new_found" and r.room_id == room.id and r not in room_records]
        room_confirmed = sum(1 for r in room_records if r.status == "confirmed" and r.asset_id in active_asset_ids)
        room_missing = sum(1 for r in room_records if r.status == "missing" and r.asset_id in active_asset_ids)
        room_flagged = sum(1 for r in room_records if r.review_status == "flagged")
        room_new_found = sum(1 for r in room_records if r.status == "new_found")

        trs = trs_map.get(room.id)
        review_info = _get_review_info(trs, task.need_review)
        scan_pct = min(round((room_confirmed + room_missing) / room_assets * 100, 1), 100) if room_assets > 0 else 0
        if task.need_review == 1:
            # 扫描占50%，复核占50%
            is_reviewed = review_info and review_info.get("status") == "reviewed"
            room_pct = round(scan_pct * 0.5 + (50 if is_reviewed else 0), 1)
        else:
            room_pct = scan_pct
        room_details.append({
            "room_id": room.id, "room_number": room.number,
            "room_name": room.name or room.number,
            "area_name": area_map.get(room.area_id, ""),
            "total": room_assets, "confirmed": room_confirmed, "missing": room_missing,
            "flagged": room_flagged, "new_found": room_new_found,
            "pending": max(room_assets - room_confirmed - room_missing, 0),
            "percent": room_pct,
            "review": review_info,
        })

    # Overall percent
    if task.need_review == 1:
        reviewed_done = sum(
            rd["confirmed"] + rd["missing"]
            for rd in room_details
            if rd.get("review") and rd["review"]["status"] == "reviewed"
        )
        overall_percent = min(round((reviewed_done / total * 100), 1), 100) if total > 0 else 0
    else:
        overall_percent = min(round((done / total * 100), 1), 100) if total > 0 else 0

    return {
        "total": total, "confirmed": confirmed, "missing": missing,
        "new_found": new_found, "flagged": flagged, "pending": max(total - done, 0),
        "percent": overall_percent,
        "room_details": room_details,
    }

def _calc_register_progress(tenant_db, task, rooms):
    """建档进度计算（唯一来源）"""
    total_rooms = len(rooms)
    registered_assets = tenant_db.query(Asset).filter(
        Asset.task_id == task.id, Asset.is_active == 1
    ).count()

    # Batch-load all TRS records for this task
    trs_map = {
        t.room_id: t for t in tenant_db.query(TaskRoomStatus).filter(
            TaskRoomStatus.task_id == task.id
        ).all()
    }

    # Batch-load area names
    area_ids = set(r.area_id for r in rooms)
    area_map = {a.id: a.name for a in tenant_db.query(Area).filter(Area.id.in_(area_ids)).all()} if area_ids else {}

    completed_rooms = 0
    in_progress_rooms = 0
    room_details = []
    for room in rooms:
        trs = trs_map.get(room.id)
        room_asset_count = tenant_db.query(Asset).filter(
            Asset.task_id == task.id, Asset.room_id == room.id, Asset.is_active == 1
        ).count()

        review_info = _get_review_info(trs, task.need_review)

        room_status_text = "未开始"
        if task.need_review == 1:
            if trs and trs.status == "completed" and trs.reviewed_by:
                room_status_text = "已完成"
                completed_rooms += 1
            elif trs and trs.status == "inventoried":
                room_status_text = "待复核"
                in_progress_rooms += 1
            elif trs and trs.status == "rejected":
                room_status_text = "已驳回"
                in_progress_rooms += 1
        else:
            if trs and trs.status == "completed":
                room_status_text = "已完成"
                completed_rooms += 1
            elif trs:
                room_status_text = "进行中"
                in_progress_rooms += 1

        room_details.append({
            "room_id": room.id, "room_number": room.number,
            "room_name": room.name or room.number,
            "area_name": area_map.get(room.area_id, ""),
            "asset_count": room_asset_count,
            "status_text": room_status_text,
            "review": review_info,
        })

    percent = min(round((completed_rooms / total_rooms * 100), 1), 100) if total_rooms > 0 else 0
    return {
        "total_rooms": total_rooms, "completed_rooms": completed_rooms,
        "in_progress_rooms": in_progress_rooms,
        "pending_rooms": max(total_rooms - completed_rooms - in_progress_rooms, 0),
        "registered_assets": registered_assets,
        "percent": percent,
        "room_details": room_details,
    }

# ===== Auth =====
@router.post("/login", response_model=TokenResponse, summary="管理员登录")
@limiter.limit("5/minute")
def admin_login(request: Request, req: LoginRequest, master_db: Session = Depends(get_master_db)):
    if not req.org_code:
        raise HTTPException(status_code=400, detail="请输入单位编码")
    ip = get_client_ip(request)
    org, tenant_db = _get_org_and_db(req.org_code, master_db)
    try:
        admin = tenant_db.query(Admin).filter(Admin.username == req.username, Admin.status == 1).first()
        if not admin or not verify_password(req.password, admin.password_hash):
            write_audit(req.org_code, req.username, "登录失败", "用户名或密码错误", ip)
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        token = create_access_token({
            "sub": str(admin.id), "username": admin.username,
            "role": "admin", "org_code": org.code, "org_name": org.name, "db_name": org.db_name
        })
        write_audit(org.code, admin.username, "管理员登录", "登录成功", ip)
        return TokenResponse(access_token=token, role="admin", org_code=org.code, org_name=org.name)
    finally:
        _close_tenant(tenant_db)

# ===== Change Password =====
@router.put("/{org_code}/change-password", summary="管理员修改密码")
def change_password(org_code: str, request: Request, old_password: str = Form(...), new_password: str = Form(...),
                    master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        db_admin = tenant_db.query(Admin).filter(Admin.username == admin.get("username")).first()
        if not db_admin:
            raise HTTPException(status_code=404, detail="管理员不存在")
        if not verify_password(old_password, db_admin.password_hash):
            raise HTTPException(status_code=400, detail="原密码错误")
        if len(new_password) < 8:
            raise HTTPException(status_code=400, detail="新密码至少8位")
        if not any(c.isupper() for c in new_password) or not any(c.islower() for c in new_password) or not any(c.isdigit() for c in new_password):
            raise HTTPException(status_code=400, detail="新密码需包含大写字母、小写字母和数字")
        db_admin.password_hash = hash_password(new_password)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "修改密码", "密码修改成功", get_client_ip(request))
        return {"message": "密码修改成功"}
    finally:
        _close_tenant(tenant_db)

# ===== Dashboard =====
@router.get("/{org_code}/dashboard", response_model=DashboardStats, summary="仪表盘数据")
def get_dashboard(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        stats = DashboardStats(
            total_areas=tenant_db.query(Area).filter(Area.status == 1).count(),
            total_rooms=tenant_db.query(Room).filter(Room.status == 1).count(),
            total_employees=tenant_db.query(Employee).filter(Employee.status == 1).count(),
            total_assets=tenant_db.query(Asset).filter(Asset.is_active == 1).count(),
            active_tasks=tenant_db.query(Task).filter(Task.status == "active").count(),
            pending_approvals=tenant_db.query(Asset).filter(Asset.status == "pending", Asset.is_active == 1).count()
        )
        return stats
    finally:
        _close_tenant(tenant_db)

# ===== Area Management =====
@router.get("/{org_code}/areas", response_model=List[AreaResponse], summary="获取服务队列表")
def list_areas(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        areas = tenant_db.query(Area).filter(Area.status == 1).order_by(Area.sort_order, Area.id).all()
        result = []
        for a in areas:
            room_count = tenant_db.query(Room).filter(Room.area_id == a.id, Room.status == 1).count()
            result.append(AreaResponse(id=a.id, name=a.name, sort_order=a.sort_order, status=a.status, room_count=room_count))
        return result
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/areas", response_model=AreaResponse, summary="新增服务队")
def create_area(org_code: str, req: AreaCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        area = Area(name=req.name, sort_order=req.sort_order or 0)
        tenant_db.add(area)
        tenant_db.commit()
        tenant_db.refresh(area)
        write_audit(org_code, admin.get("username", "admin"), "新增服务队", f"服务队名: {req.name}", get_client_ip(request))
        return AreaResponse(id=area.id, name=area.name, sort_order=area.sort_order, status=area.status)
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/areas/{area_id}", summary="修改服务队")
def update_area(org_code: str, area_id: int, req: AreaUpdate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        area = tenant_db.query(Area).filter(Area.id == area_id).first()
        if not area:
            raise HTTPException(status_code=404, detail="服务队不存在")
        old_name = area.name
        if req.name is not None:
            area.name = req.name
        if req.sort_order is not None:
            area.sort_order = req.sort_order
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "修改服务队", f"服务队ID:{area_id} {old_name}->{area.name}", get_client_ip(request))
        return {"message": "更新成功"}
    finally:
        _close_tenant(tenant_db)

@router.delete("/{org_code}/areas/{area_id}", summary="删除服务队")
def delete_area(org_code: str, area_id: int, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        area = tenant_db.query(Area).filter(Area.id == area_id).first()
        if not area:
            raise HTTPException(status_code=404, detail="服务队不存在")
        room_count = tenant_db.query(Room).filter(Room.area_id == area_id, Room.status == 1).count()
        if room_count > 0:
            raise HTTPException(status_code=400, detail="该服务队下还有小组，请先删除小组")
        area_name = area.name
        area.status = 0
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "删除服务队", f"服务队: {area_name}(ID:{area_id})", get_client_ip(request))
        return {"message": "删除成功"}
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/areas/batch-delete", summary="批量删除服务队")
def batch_delete_areas(org_code: str, data: dict, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        area_ids = data.get("area_ids", [])
        skipped = []
        deleted = 0
        deleted_names = []
        for aid in area_ids:
            area = tenant_db.query(Area).filter(Area.id == aid, Area.status == 1).first()
            if not area:
                continue
            room_count = tenant_db.query(Room).filter(Room.area_id == aid, Room.status == 1).count()
            if room_count > 0:
                skipped.append(area.name)
                continue
            deleted_names.append(area.name)
            area.status = 0
            deleted += 1
        tenant_db.commit()
        msg = f"成功删除 {deleted} 个服务队"
        if skipped:
            msg += f"，跳过 {len(skipped)} 个（含小组）: {', '.join(skipped)}"
        if deleted > 0:
            write_audit(org_code, admin.get("username", "admin"), "批量删除服务队", f"删除{deleted}个: {', '.join(deleted_names)}", get_client_ip(request))
        return {"message": msg}
    finally:
        _close_tenant(tenant_db)

# ===== Room Management =====
@router.get("/{org_code}/rooms", response_model=List[RoomResponse], summary="获取小组列表")
def list_rooms(org_code: str, area_id: Optional[int] = None, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        query = tenant_db.query(Room).filter(Room.status == 1)
        if area_id:
            query = query.filter(Room.area_id == area_id)
        rooms = query.order_by(Room.area_id, Room.sort_order, Room.number).all()
        result = []
        for r in rooms:
            area = tenant_db.query(Area).filter(Area.id == r.area_id).first()
            emps = tenant_db.query(Employee).filter(Employee.room_id == r.id, Employee.status == 1).all()
            result.append(RoomResponse(
                id=r.id, area_id=r.area_id, area_name=area.name if area else "",
                number=r.number, name=r.name, floor=r.floor,
                employee_count=len(emps), employees=[e.name for e in emps], status=r.status
            ))
        return result
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/rooms", response_model=RoomResponse, summary="新增小组")
def create_room(org_code: str, req: RoomCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        room = Room(area_id=req.area_id, number=req.number, name=req.name, floor=req.floor)
        tenant_db.add(room)
        tenant_db.commit()
        tenant_db.refresh(room)
        write_audit(org_code, admin.get("username", "admin"), "新增小组", f"编号: {req.number}, 名称: {req.name or '-'}", get_client_ip(request))
        return RoomResponse(id=room.id, area_id=room.area_id, number=room.number, name=room.name, floor=room.floor, status=room.status)
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/rooms/batch", summary="批量新增小组")
def batch_create_rooms(org_code: str, req: RoomBatchCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        # Determine start number
        start = req.start_number
        if start is None:
            start = req.floor * 100 + 1  # e.g. grade 1 -> 101
        created = []
        for i in range(req.count):
            num = str(start + i)
            room = Room(area_id=req.area_id, number=num, name=None, floor=req.floor, sort_order=i)
            tenant_db.add(room)
            created.append(num)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "批量新增小组", f"创建{len(created)}个小组: {created[0]}~{created[-1]}" if created else "无", get_client_ip(request))
        return {"message": f"成功创建{len(created)}个小组", "rooms": created}
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/rooms/{room_id}", summary="修改小组")
def update_room(org_code: str, room_id: int, req: RoomUpdate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        room = tenant_db.query(Room).filter(Room.id == room_id).first()
        if not room:
            raise HTTPException(status_code=404, detail="小组不存在")
        old_number = room.number
        if req.name is not None:
            room.name = req.name
        if req.number is not None:
            room.number = req.number
        if req.floor is not None:
            room.floor = req.floor
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "修改小组", f"小组ID:{room_id} 编号:{old_number}", get_client_ip(request))
        return {"message": "更新成功"}
    finally:
        _close_tenant(tenant_db)

@router.delete("/{org_code}/rooms/{room_id}", summary="删除小组")
def delete_room(org_code: str, room_id: int, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        room = tenant_db.query(Room).filter(Room.id == room_id).first()
        if not room:
            raise HTTPException(status_code=404, detail="小组不存在")
        # 防止删除正在使用中的小组：检查是否有进行中的任务关联
        active_tasks = tenant_db.query(Task).filter(Task.status == "active").all()
        for t in active_tasks:
            trs = tenant_db.query(TaskRoomStatus).filter(
                TaskRoomStatus.task_id == t.id, TaskRoomStatus.room_id == room_id
            ).first()
            if trs:
                raise HTTPException(status_code=400, detail=f"该小组在任务「{t.title}」中有家访/建档记录，请先结束任务")
        room_number = room.number
        room.status = 0
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "删除小组", f"小组: {room_number}(ID:{room_id})", get_client_ip(request))
        return {"message": "删除成功"}
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/rooms/batch-delete", summary="批量删除小组")
def batch_delete_rooms(org_code: str, data: dict, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        room_ids = data.get("room_ids", [])
        active_tasks = tenant_db.query(Task).filter(Task.status == "active").all()
        deleted = 0
        skipped = []
        deleted_numbers = []
        for rid in room_ids:
            room = tenant_db.query(Room).filter(Room.id == rid, Room.status == 1).first()
            if not room:
                continue
            # 检查是否在进行中的任务中有记录
            in_use = False
            for t in active_tasks:
                trs = tenant_db.query(TaskRoomStatus).filter(
                    TaskRoomStatus.task_id == t.id, TaskRoomStatus.room_id == rid
                ).first()
                if trs:
                    in_use = True
                    break
            if in_use:
                skipped.append(room.number or str(rid))
            else:
                deleted_numbers.append(room.number or str(rid))
                room.status = 0
                deleted += 1
        tenant_db.commit()
        msg = f"成功删除 {deleted} 个小组"
        if skipped:
            msg += f"，跳过 {len(skipped)} 个（有进行中任务关联：{', '.join(skipped)}）"
        if deleted > 0:
            write_audit(org_code, admin.get("username", "admin"), "批量删除小组", f"删除{deleted}个: {', '.join(deleted_numbers)}", get_client_ip(request))
        return {"message": msg}
    finally:
        _close_tenant(tenant_db)

# ===== Employee Management =====
@router.get("/{org_code}/employees", response_model=List[EmployeeResponse], summary="获取狮友列表")
def list_employees(org_code: str, room_id: Optional[int] = None, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        query = tenant_db.query(Employee).filter(Employee.status == 1)
        if room_id:
            query = query.filter(Employee.room_id == room_id)
        emps = query.order_by(Employee.room_id, Employee.id).all()
        result = []
        for e in emps:
            room = tenant_db.query(Room).filter(Room.id == e.room_id).first()
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
            result.append(EmployeeResponse(
                id=e.id, name=e.name, room_id=e.room_id,
                room_number=room.number if room else None,
                room_name=room.name if room else None,
                area_name=area.name if area else None,
                status=e.status
            ))
        return result
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/employees", response_model=EmployeeResponse, summary="新增狮友")
def create_employee(org_code: str, req: EmployeeCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        emp = Employee(name=_clean_emp_name(req.name), room_id=req.room_id)
        tenant_db.add(emp)
        tenant_db.commit()
        tenant_db.refresh(emp)
        write_audit(org_code, admin.get("username", "admin"), "新增狮友", f"姓名: {emp.name}, 小组ID: {req.room_id}", get_client_ip(request))
        return EmployeeResponse(id=emp.id, name=emp.name, room_id=emp.room_id, status=emp.status)
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/employees/upload", summary="批量上传狮友(Excel)")
async def upload_employees(org_code: str, request: Request, file: UploadFile = File(...), master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """Upload Excel: columns = 编号, 狮友姓名"""
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        content = await file.read()
        wb = openpyxl.load_workbook(io.BytesIO(content))
        ws = wb.active
        created_count = 0
        errors = []
        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or not row[0] or not row[1]:
                continue
            room_number = str(row[0]).strip()
            emp_name = _clean_emp_name(str(row[1]))

            room = tenant_db.query(Room).filter(Room.number == room_number, Room.status == 1).first()
            if not room:
                errors.append(f"第{row_idx}行: 服务队{room_number}不存在")
                continue
            if not emp_name:
                continue
            emp = Employee(name=emp_name, room_id=room.id)
            tenant_db.add(emp)
            created_count += 1

        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "批量导入狮友", f"成功导入{created_count}名, 错误{len(errors)}条", get_client_ip(request))
        return {"message": f"成功导入{created_count}名狮友", "errors": errors}
    finally:
        _close_tenant(tenant_db)

@router.delete("/{org_code}/employees/{emp_id}", summary="删除狮友")
def delete_employee(org_code: str, emp_id: int, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        emp = tenant_db.query(Employee).filter(Employee.id == emp_id).first()
        if not emp:
            raise HTTPException(status_code=404, detail="狮友不存在")
        emp_name = emp.name
        emp.status = 0
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "删除狮友", f"姓名: {emp_name}(ID:{emp_id})", get_client_ip(request))
        return {"message": "删除成功"}
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/employees/batch-delete", summary="批量删除狮友")
def batch_delete_employees(org_code: str, data: dict, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        emp_ids = data.get("emp_ids", [])
        deleted = 0
        deleted_names = []
        for eid in emp_ids:
            emp = tenant_db.query(Employee).filter(Employee.id == eid, Employee.status == 1).first()
            if emp:
                deleted_names.append(emp.name)
                emp.status = 0
                deleted += 1
        tenant_db.commit()
        if deleted > 0:
            write_audit(org_code, admin.get("username", "admin"), "批量删除狮友", f"删除{deleted}名: {', '.join(deleted_names[:5])}{'...' if len(deleted_names) > 5 else ''}", get_client_ip(request))
        return {"message": f"成功删除 {deleted} 名狮友"}
    finally:
        _close_tenant(tenant_db)

@router.get("/{org_code}/import-template", summary="下载批量导入模板")
def download_import_template(org_code: str):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from fastapi.responses import StreamingResponse

    wb = Workbook()
    ws = wb.active
    ws.title = "批量导入"

    header_font = Font(name="微软雅黑", bold=True, size=11, color="FFFFFF")
    header_fill = PatternFill(start_color="003A8C", end_color="003A8C", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin"), right=Side(style="thin"),
        top=Side(style="thin"), bottom=Side(style="thin")
    )
    center = Alignment(horizontal="center", vertical="center")

    headers = ["服务队", "编号", "小组", "狮友"]
    col_widths = [15, 12, 18, 12]
    for col, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = thin_border
        cell.alignment = center
        ws.column_dimensions[chr(64 + col)].width = w

    # Example rows
    examples = [
        ["前程服务队", "QC001", "第一小组", "张三"],
        ["前程服务队", "QC002", "第二小组", "李四"],
        ["希望服务队", "QC003", "第三小组", "王五"],
    ]
    example_font = Font(name="微软雅黑", size=10, color="999999")
    for r, row_data in enumerate(examples, 2):
        for c, val in enumerate(row_data, 1):
            cell = ws.cell(row=r, column=c, value=val)
            cell.font = example_font
            cell.border = thin_border
            cell.alignment = center

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=import_template.xlsx"}
    )

@router.post("/{org_code}/batch-import", summary="批量导入(服务队+小组+狮友)")
async def batch_import(org_code: str, request: Request, file: UploadFile = File(...), master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """Upload Excel: columns = 服务队, 编号, 小组, 狮友"""
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        content = await file.read()
        wb = openpyxl.load_workbook(io.BytesIO(content))
        ws = wb.active

        area_count = 0
        room_count = 0
        emp_count = 0
        errors = []
        current_area = None
        current_area_obj = None
        current_room_number = None
        current_room_obj = None

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or len(row) < 4:
                continue

            area_name = str(row[0]).strip() if row[0] else None
            room_number = str(row[1]).strip() if row[1] else None
            # Excel reads numbers as float (e.g. 101.0), strip trailing .0 only at end
            if room_number and room_number.endswith('.0'):
                room_number = room_number[:-2]
            room_name = str(row[2]).strip().replace('\n', '').replace('\r', '') if row[2] else None
            emp_name = _clean_emp_name(str(row[3])) if row[3] else None

            # Handle area
            if area_name:
                existing_area = tenant_db.query(Area).filter(Area.name == area_name, Area.status == 1).first()
                if existing_area:
                    current_area_obj = existing_area
                else:
                    current_area_obj = Area(name=area_name, sort_order=area_count)
                    tenant_db.add(current_area_obj)
                    tenant_db.flush()
                    area_count += 1
                current_area = area_name

            if not current_area_obj:
                if emp_name:
                    errors.append(f"第{row_idx}行: 未指定服务队")
                continue

            # Handle room
            if room_number:
                existing_room = tenant_db.query(Room).filter(
                    Room.area_id == current_area_obj.id,
                    Room.number == room_number,
                    Room.status == 1
                ).first()
                if existing_room:
                    current_room_obj = existing_room
                    if room_name and not existing_room.name:
                        existing_room.name = room_name
                else:
                    current_room_obj = Room(
                        area_id=current_area_obj.id,
                        number=room_number,
                        name=room_name,
                        sort_order=room_count
                    )
                    tenant_db.add(current_room_obj)
                    tenant_db.flush()
                    room_count += 1
                current_room_number = room_number

            if not current_room_obj:
                if emp_name:
                    errors.append(f"第{row_idx}行: 未指定服务队")
                continue

            # Handle employee
            if emp_name:
                existing_emp = tenant_db.query(Employee).filter(
                    Employee.room_id == current_room_obj.id,
                    Employee.name == emp_name,
                    Employee.status == 1
                ).first()
                if not existing_emp:
                    emp = Employee(name=emp_name, room_id=current_room_obj.id)
                    tenant_db.add(emp)
                    emp_count += 1

        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "批量导入", f"服务队{area_count}个, 小组{room_count}个, 狮友{emp_count}名", get_client_ip(request))
        return {
            "message": f"导入完成：{area_count}个服务队，{room_count}个小组，{emp_count}名狮友",
            "area_count": area_count,
            "room_count": room_count,
            "emp_count": emp_count,
            "errors": errors
        }
    finally:
        _close_tenant(tenant_db)

# ===== Asset Category =====
@router.get("/{org_code}/categories", summary="获取学生类别(含子类别)")
def list_categories(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        cats = tenant_db.query(AssetCategory).filter(AssetCategory.status == 1).order_by(AssetCategory.sort_order, AssetCategory.id).all()
        # Build tree: parent categories with children
        parent_map = {}
        children_map = {}
        for c in cats:
            item = {"id": c.id, "name": c.name, "code_prefix": c.code_prefix,
                    "parent_id": c.parent_id, "is_predefined": c.is_predefined or 0,
                    "sort_order": c.sort_order or 0, "children": []}
            if c.parent_id:
                children_map.setdefault(c.parent_id, []).append(item)
            else:
                parent_map[c.id] = item
        for pid, children in children_map.items():
            if pid in parent_map:
                parent_map[pid]["children"] = children
        return list(parent_map.values())
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/categories", summary="新增学生类别")
def create_category(org_code: str, req: CategoryCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        cat = AssetCategory(name=req.name, code_prefix=req.code_prefix,
                            parent_id=req.parent_id, is_predefined=0)
        tenant_db.add(cat)
        tenant_db.commit()
        tenant_db.refresh(cat)
        write_audit(org_code, admin.get("username", "admin"), "新增学生类别", f"类别: {req.name}, 前缀: {req.code_prefix}", get_client_ip(request))
        return {"id": cat.id, "name": cat.name, "code_prefix": cat.code_prefix,
                "parent_id": cat.parent_id, "is_predefined": 0, "sort_order": cat.sort_order or 0, "children": []}
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/categories/reset", summary="重置为默认学生类别")
def reset_categories(org_code: str, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """Disable all existing categories and recreate with default student categories (小学生/初中生/高中生)."""
    DEFAULT_CATEGORIES = [("小学生", "XX"), ("初中生", "CZ"), ("高中生", "GZ")]
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        # Disable all existing categories (soft delete to avoid FK issues)
        tenant_db.query(AssetCategory).filter(AssetCategory.status == 1).update(
            {"status": 0}, synchronize_session=False
        )
        # Check if default categories already exist (by name), re-enable or create
        for i, (name, prefix) in enumerate(DEFAULT_CATEGORIES):
            existing = tenant_db.query(AssetCategory).filter(
                AssetCategory.name == name, AssetCategory.parent_id == None
            ).first()
            if existing:
                existing.status = 1
                existing.code_prefix = prefix
                existing.is_predefined = 1
                existing.sort_order = i
            else:
                cat = AssetCategory(name=name, code_prefix=prefix, is_predefined=1, sort_order=i)
                tenant_db.add(cat)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "重置学生类别", f"重置为默认类别: {', '.join(n for n, _ in DEFAULT_CATEGORIES)}", get_client_ip(request))
        return {"message": f"已重置为 {len(DEFAULT_CATEGORIES)} 个默认类别"}
    finally:
        _close_tenant(tenant_db)

# ===== Task Management =====
@router.get("/{org_code}/tasks", response_model=List[TaskResponse], summary="获取任务列表")
def list_tasks(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        tasks = tenant_db.query(Task).order_by(Task.id.desc()).all()
        rooms = tenant_db.query(Room).filter(Room.status == 1).all()
        result = []
        for t in tasks:
            progress = None
            if t.status == "active":
                if t.task_type == "inventory":
                    p = _calc_inventory_progress(tenant_db, t, rooms)
                    progress = {
                        "total": p["total"], "confirmed": p["confirmed"], "missing": p["missing"],
                        "new_found": p["new_found"], "pending": p["pending"], "percent": p["percent"]
                    }
                elif t.task_type == "register":
                    p = _calc_register_progress(tenant_db, t, rooms)
                    progress = {
                        "total_rooms": p["total_rooms"], "completed_rooms": p["completed_rooms"],
                        "pending_rooms": p["pending_rooms"], "registered_assets": p["registered_assets"],
                        "percent": p["percent"]
                    }
            result.append(TaskResponse(
                id=t.id, title=t.title, task_type=t.task_type, public_password=t.public_password,
                need_review=t.need_review, status=t.status, qr_code_path=t.qr_code_path,
                created_at=t.created_at, completed_at=t.completed_at, progress=progress
            ))
        return result
    finally:
        _close_tenant(tenant_db)

@router.post("/{org_code}/tasks", response_model=TaskResponse, summary="发布任务")
def create_task(org_code: str, req: TaskCreate, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        # 家访任务必须有已建档资产
        if req.task_type == "inventory":
            asset_count = tenant_db.query(Asset).filter(Asset.is_active == 1, Asset.status == "approved").count()
            if asset_count == 0:
                raise HTTPException(status_code=400, detail="当前没有已建档的资产，请先完成首次建档后再发起家访任务")

        # 首次建档任务不能同时存在两个进行中的
        if req.task_type == "register":
            active_register = tenant_db.query(Task).filter(
                Task.task_type == "register", Task.status == "active"
            ).first()
            if active_register:
                raise HTTPException(status_code=400, detail="已有进行中的首次建档任务，请先结束后再发布新任务")

        task = Task(title=req.title, task_type=req.task_type,
                    public_password=req.public_password, need_review=req.need_review)
        tenant_db.add(task)
        tenant_db.commit()
        tenant_db.refresh(task)

        # Generate task QR code
        qr_path = generate_task_qr(task.id, org_code)
        task.qr_code_path = qr_path
        tenant_db.commit()

        type_label = "家访" if req.task_type == "inventory" else "建档"
        write_audit(org_code, admin.get("username", "admin"), "发布任务", f"{type_label}任务: {req.title}(ID:{task.id})", get_client_ip(request))

        return TaskResponse(
            id=task.id, title=task.title, task_type=task.task_type,
            public_password=task.public_password, need_review=task.need_review,
            status=task.status, qr_code_path=task.qr_code_path, created_at=task.created_at
        )
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/tasks/{task_id}/complete", summary="结束任务")
def complete_task(org_code: str, task_id: int, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        task = tenant_db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        from datetime import datetime
        task.status = "completed"
        task.completed_at = datetime.now()
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "结束任务", f"任务: {task.title}(ID:{task_id})", get_client_ip(request))
        return {"message": "任务已结束，公共密码已失效"}
    finally:
        _close_tenant(tenant_db)

# ===== Asset Management (Admin) =====
@router.get("/{org_code}/assets", response_model=List[AssetResponse], summary="获取资产列表")
def list_assets(org_code: str, room_id: Optional[int] = None, area_id: Optional[int] = None,
                status: Optional[str] = None,
                master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        query = tenant_db.query(Asset).filter(Asset.is_active == 1)
        if room_id:
            query = query.filter(Asset.room_id == room_id)
        if area_id:
            area_room_ids = [r.id for r in tenant_db.query(Room).filter(Room.area_id == area_id, Room.status == 1).all()]
            query = query.filter(Asset.room_id.in_(area_room_ids)) if area_room_ids else query.filter(Asset.id < 0)
        if status:
            query = query.filter(Asset.status == status)
        assets = query.order_by(Asset.room_id, Asset.category_id, Asset.id).all()

        # 批量预加载关联数据，避免 N+1 查询
        asset_ids = [a.id for a in assets]
        room_ids = list(set(a.room_id for a in assets))
        cat_ids = list(set(a.category_id for a in assets))

        rooms_map = {r.id: r for r in tenant_db.query(Room).filter(Room.id.in_(room_ids)).all()} if room_ids else {}
        area_ids = list(set(r.area_id for r in rooms_map.values()))
        areas_map = {ar.id: ar for ar in tenant_db.query(Area).filter(Area.id.in_(area_ids)).all()} if area_ids else {}
        cats_map = {c.id: c for c in tenant_db.query(AssetCategory).filter(AssetCategory.id.in_(cat_ids)).all()} if cat_ids else {}
        profiles_map = {p.asset_id: p for p in tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id.in_(asset_ids)).all()} if asset_ids else {}
        sprofiles_map = {sp.asset_id: sp for sp in tenant_db.query(StudentProfile).filter(StudentProfile.asset_id.in_(asset_ids)).all()} if asset_ids else {}

        # 最新照片: 优先 student_photos 最新一条，否则用 asset.photo_path
        from sqlalchemy import desc as sa_desc, func as sa_func2
        latest_photos = {}
        if asset_ids:
            # 子查询：每个 asset_id 的最大 created_at
            subq = tenant_db.query(
                StudentPhoto.asset_id,
                sa_func2.max(StudentPhoto.created_at).label("max_created")
            ).filter(StudentPhoto.asset_id.in_(asset_ids)).group_by(StudentPhoto.asset_id).subquery()
            rows = tenant_db.query(StudentPhoto.asset_id, StudentPhoto.photo_path).join(
                subq, (StudentPhoto.asset_id == subq.c.asset_id) & (StudentPhoto.created_at == subq.c.max_created)
            ).all()
            for row in rows:
                latest_photos[row.asset_id] = row.photo_path

        # 关键特点：取最新评估中得分最高的风险维度和最低的韧性维度
        from app.models.tenant import AssessmentRecord, AssessmentAnswer, AssessmentDimension, AssessmentItem
        key_traits_map = {}
        if asset_ids:
            dims = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.status == 1).all()
            dim_map = {d.id: d for d in dims}
            all_items = tenant_db.query(AssessmentItem).filter(AssessmentItem.status == 1).all()
            items_by_dim = {}
            for item in all_items:
                items_by_dim.setdefault(item.dimension_id, []).append(item)

            for aid in asset_ids:
                rec = tenant_db.query(AssessmentRecord).filter(
                    AssessmentRecord.asset_id == aid, AssessmentRecord.is_active == 1
                ).order_by(sa_desc(AssessmentRecord.created_at)).first()
                if not rec:
                    continue
                answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == rec.id).all()
                ans_map = {a.item_id: a for a in answers}
                dim_scores = {}
                for d in dims:
                    d_items = items_by_dim.get(d.id, [])
                    if not d_items:
                        continue
                    total, mx = 0, 0
                    for it in d_items:
                        a = ans_map.get(it.id)
                        if a:
                            total += a.effective_score
                            mx += it.score_max
                    if mx > 0:
                        dim_scores[d.id] = round(total / mx * 100, 1)

                # 找出最高风险维度 + 最低韧性维度
                traits = []
                risk_dims = [(did, sc) for did, sc in dim_scores.items() if dim_map.get(did) and dim_map[did].category == "risk"]
                prot_dims = [(did, sc) for did, sc in dim_scores.items() if dim_map.get(did) and dim_map[did].category == "protective"]
                if risk_dims:
                    risk_dims.sort(key=lambda x: -x[1])
                    top = risk_dims[0]
                    if top[1] >= 50:
                        traits.append(f"⚠{dim_map[top[0]].name}{int(top[1])}")
                if prot_dims:
                    prot_dims.sort(key=lambda x: x[1])
                    low = prot_dims[0]
                    if low[1] < 50:
                        traits.append(f"↓{dim_map[low[0]].name}{int(low[1])}")
                    prot_dims.sort(key=lambda x: -x[1])
                    high = prot_dims[0]
                    if high[1] >= 70:
                        traits.append(f"✦{dim_map[high[0]].name}{int(high[1])}")
                key_traits_map[aid] = " ".join(traits[:3]) if traits else None

        from datetime import date as _date
        result = []
        for a in assets:
            room = rooms_map.get(a.room_id)
            area = areas_map.get(room.area_id) if room else None
            cat = cats_map.get(a.category_id)
            profile = profiles_map.get(a.id)
            sp = sprofiles_map.get(a.id)
            # 计算年龄
            age = None
            if sp and sp.birth_date:
                today = _date.today()
                age = today.year - sp.birth_date.year - ((today.month, today.day) < (sp.birth_date.month, sp.birth_date.day))
            result.append(AssetResponse(
                id=a.id, task_id=a.task_id, room_id=a.room_id,
                room_number=room.number if room else None, room_name=room.name if room else None,
                area_name=area.name if area else None, category_id=a.category_id,
                category_name=cat.name if cat else None, asset_code=a.asset_code,
                name=a.name, custom_name=a.custom_name, photo_path=a.photo_path,
                qr_code_path=a.qr_code_path, registered_by=a.registered_by,
                used_by=a.used_by,
                status=a.status, review_status=a.review_status, is_active=a.is_active,
                risk_level=profile.current_risk_level if profile else None,
                created_at=a.created_at,
                age=age,
                gender=sp.gender if sp else None,
                grade=sp.grade if sp else None,
                latest_photo=latest_photos.get(a.id) or a.photo_path,
                key_traits=key_traits_map.get(a.id),
            ))
        return result
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/assets/{asset_id}/approve", summary="审核通过资产")
def approve_asset(org_code: str, asset_id: int, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="资产不存在")

        from datetime import datetime
        asset.status = "approved"
        asset.approved_by = admin.get("username", "admin")
        asset.approved_at = datetime.now()

        # Auto-generate asset code if not yet assigned
        if not asset.asset_code:
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()
            if cat:
                asset.asset_code = _next_asset_code(tenant_db, cat)

        # Generate asset QR code (always, even if asset_code existed)
        if asset.asset_code and not asset.qr_code_path:
            from app.utils.qrcode_gen import generate_asset_qr
            qr_path = generate_asset_qr(asset.id, asset.asset_code, org_code)
            asset.qr_code_path = qr_path

        # 如果该小组当前是 rejected 状态，检查是否所有资产都已审核通过
        if asset.task_id and asset.room_id:
            trs = tenant_db.query(TaskRoomStatus).filter(
                TaskRoomStatus.task_id == asset.task_id,
                TaskRoomStatus.room_id == asset.room_id
            ).first()
            if trs and trs.status == "rejected":
                remaining = tenant_db.query(Asset).filter(
                    Asset.task_id == asset.task_id,
                    Asset.room_id == asset.room_id,
                    Asset.is_active == 1,
                    Asset.id != asset.id,
                    Asset.status.in_(["pending", "rejected"])
                ).count()
                if remaining == 0:
                    trs.status = "completed"
                    trs.reject_reason = ""

        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "审核通过", f"资产: {asset.name}(ID:{asset_id}) 编号:{asset.asset_code or '-'}", get_client_ip(request))
        return {"message": "审核通过", "asset_code": asset.asset_code}
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/assets/{asset_id}/reject", summary="驳回资产")
def reject_asset(org_code: str, asset_id: int, request: Request, body: dict = None, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    reason = (body or {}).get("reason", "") if body else ""
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="资产不存在")
        asset.status = "rejected"
        asset.review_comment = reason

        # 同步更新 TaskRoomStatus → 让移动端感知管理员驳回
        if asset.task_id and asset.room_id:
            trs = tenant_db.query(TaskRoomStatus).filter(
                TaskRoomStatus.task_id == asset.task_id,
                TaskRoomStatus.room_id == asset.room_id
            ).first()
            if trs:
                trs.status = "rejected"
                trs.reject_reason = f"[管理员驳回] {reason}".strip() if reason else "[管理员驳回]"
                from datetime import datetime
                trs.reviewed_at = datetime.now()

        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "驳回资产", f"资产: {asset.name}(ID:{asset_id}) 原因:{reason or '无'}", get_client_ip(request))
        return {"message": "已驳回"}
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/assets/batch-approve", summary="批量审核通过")
def batch_approve_assets(org_code: str, asset_ids: List[int], request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        from datetime import datetime
        from app.utils.qrcode_gen import generate_asset_qr
        approved = 0
        affected_rooms = set()
        for aid in asset_ids:
            asset = tenant_db.query(Asset).filter(Asset.id == aid).first()
            if asset and asset.status in ("pending", "reviewed", "rejected"):
                asset.status = "approved"
                asset.approved_by = admin.get("username", "admin")
                asset.approved_at = datetime.now()
                if not asset.asset_code:
                    cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()
                    if cat:
                        asset.asset_code = _next_asset_code(tenant_db, cat)
                        tenant_db.flush()  # flush so next iteration sees this code
                # Generate QR code if missing
                if asset.asset_code and not asset.qr_code_path:
                    qr_path = generate_asset_qr(asset.id, asset.asset_code, org_code)
                    asset.qr_code_path = qr_path
                approved += 1
                affected_rooms.add((asset.task_id, asset.room_id))

        # 检查涉及的小组：如果所有资产都已通过，恢复小组状态
        for task_id, room_id in affected_rooms:
            if not task_id or not room_id:
                continue
            trs = tenant_db.query(TaskRoomStatus).filter(
                TaskRoomStatus.task_id == task_id,
                TaskRoomStatus.room_id == room_id
            ).first()
            if trs and trs.status == "rejected":
                tenant_db.flush()
                remaining = tenant_db.query(Asset).filter(
                    Asset.task_id == task_id,
                    Asset.room_id == room_id,
                    Asset.is_active == 1,
                    Asset.status.in_(["pending", "rejected"])
                ).count()
                if remaining == 0:
                    trs.status = "completed"
                    trs.reject_reason = ""

        tenant_db.commit()
        if approved > 0:
            write_audit(org_code, admin.get("username", "admin"), "批量审核通过", f"通过{approved}项资产", get_client_ip(request))
        return {"message": f"已审核通过{approved}项资产"}
    finally:
        _close_tenant(tenant_db)

# ===== QR Code Print Page =====
@router.post("/{org_code}/assets/regenerate-qrcodes", summary="为缺失二维码的已审核资产补生成QR码")
def regenerate_missing_qrcodes(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        from app.utils.qrcode_gen import generate_asset_qr
        assets = tenant_db.query(Asset).filter(
            Asset.status == "approved", Asset.is_active == 1,
            Asset.asset_code.isnot(None),
            (Asset.qr_code_path == None) | (Asset.qr_code_path == "")
        ).all()
        count = 0
        for a in assets:
            qr_path = generate_asset_qr(a.id, a.asset_code, org_code)
            a.qr_code_path = qr_path
            count += 1
        tenant_db.commit()
        return {"message": f"已为 {count} 个学生补生成二维码", "count": count}
    finally:
        _close_tenant(tenant_db)

@router.get("/{org_code}/assets/qrcode-list", summary="获取二维码打印清单")
def get_qrcode_list(org_code: str, room_id: Optional[int] = None, area_id: Optional[int] = None,
                    master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        query = tenant_db.query(Asset).filter(Asset.status == "approved", Asset.is_active == 1)
        if room_id:
            query = query.filter(Asset.room_id == room_id)
        elif area_id:
            area_room_ids = [r.id for r in tenant_db.query(Room).filter(Room.area_id == area_id, Room.status == 1).all()]
            query = query.filter(Asset.room_id.in_(area_room_ids))
        assets = query.order_by(Asset.room_id, Asset.category_id, Asset.asset_code).all()
        # Count duplicates per room+category for sequence labels
        from collections import Counter
        group_counts = Counter((a.room_id, a.category_id) for a in assets)
        group_index = Counter()
        result = []
        for a in assets:
            key = (a.room_id, a.category_id)
            group_index[key] += 1
            room = tenant_db.query(Room).filter(Room.id == a.room_id).first()
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == a.category_id).first()
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
            total = group_counts[key]
            seq_label = f"({group_index[key]}/{total})" if total > 1 else ""
            result.append({
                "asset_code": a.asset_code,
                "name": a.name,
                "category": cat.name if cat else "",
                "area_name": area.name if area else "",
                "room_number": room.number if room else "",
                "room_name": room.name if room else "",
                "registered_by": a.registered_by or "",
                "used_by": a.used_by or "",
                "qr_code_path": a.qr_code_path,
                "seq_label": seq_label,
            })
        return result
    finally:
        _close_tenant(tenant_db)

# ===== Inventory Progress =====
@router.get("/{org_code}/tasks/{task_id}/progress", response_model=Union[RegisterProgress, InventoryProgress], summary="任务进度")
def get_inventory_progress(org_code: str, task_id: int, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        task = tenant_db.query(Task).filter(Task.id == task_id).first()
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")

        rooms = tenant_db.query(Room).filter(Room.status == 1).all()

        if task.task_type == "register":
            p = _calc_register_progress(tenant_db, task, rooms)
            return RegisterProgress(
                task_id=task.id, task_title=task.title,
                total_rooms=p["total_rooms"],
                completed_rooms=p["completed_rooms"],
                in_progress_rooms=p["in_progress_rooms"],
                pending_rooms=p["pending_rooms"],
                registered_assets=p["registered_assets"],
                progress_percent=p["percent"],
                need_review=task.need_review,
                room_details=p["room_details"]
            )
        else:
            p = _calc_inventory_progress(tenant_db, task, rooms)
            return InventoryProgress(
                task_id=task.id, task_title=task.title,
                total_assets=p["total"],
                confirmed_count=p["confirmed"], missing_count=p["missing"],
                new_found_count=p["new_found"], flagged_count=p["flagged"],
                pending_count=p["pending"],
                progress_percent=p["percent"],
                need_review=task.need_review,
                room_details=p["room_details"]
            )
    finally:
        _close_tenant(tenant_db)

# ===== Room Inventory Detail =====
@router.get("/{org_code}/tasks/{task_id}/room/{room_id}/detail", summary="小组家访明细")
def get_room_inventory_detail(org_code: str, task_id: int, room_id: int,
                              master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        room = tenant_db.query(Room).filter(Room.id == room_id).first()
        if not room:
            raise HTTPException(status_code=404, detail="小组不存在")

        # Get inventory records using helper
        assets, all_records = _get_room_inventory_records(tenant_db, task_id, room_id)
        record_map = {r.asset_id: r for r in all_records if r.asset_id}
        new_found_records = [r for r in all_records if r.status == "new_found" and r.asset_id is None]

        result = []
        for a in assets:
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == a.category_id).first()
            rec = record_map.get(a.id)
            result.append({
                "asset_id": a.id,
                "asset_code": a.asset_code or "",
                "name": a.name,
                "category": cat.name if cat else "",
                "used_by": a.used_by or "",
                "register_photo": a.photo_path or "",
                "inventory_photo": rec.photo_path if rec else "",
                "inventory_status": rec.status if rec else "pending",
                "employee_name": rec.employee_name if rec else "",
                "reviewer_name": rec.reviewer_name if rec and rec.reviewer_name else "",
                "inventory_time": rec.created_at.strftime("%Y-%m-%d %H:%M") if rec and rec.created_at else "",
                "record_id": rec.id if rec else None,
                "review_status": rec.review_status if rec else "",
                "review_comment": getattr(rec, 'review_comment', "") or "" if rec else "",
            })

        # Also include new_found records
        for rec in new_found_records:
            if rec.status == "new_found" and rec.asset_id is None:
                result.append({
                    "asset_id": None,
                    "asset_code": "",
                    "name": rec.new_asset_name or "新发现资产",
                    "category": rec.new_asset_category or "",
                    "register_photo": "",
                    "inventory_photo": rec.photo_path or "",
                    "inventory_status": "new_found",
                    "employee_name": rec.employee_name,
                    "reviewer_name": rec.reviewer_name or "",
                    "inventory_time": rec.created_at.strftime("%Y-%m-%d %H:%M") if rec.created_at else "",
                    "record_id": rec.id,
                    "review_status": rec.review_status or "",
                    "review_comment": getattr(rec, 'review_comment', "") or "",
                })

        return {"room_id": room_id, "room_number": room.number, "room_name": room.name, "assets": result}
    finally:
        _close_tenant(tenant_db)

# ===== Flag / Unflag Inventory Record =====
@router.put("/{org_code}/inventory-records/{record_id}/flag", summary="标记家访异常")
def flag_inventory_record(org_code: str, record_id: int, request: Request, comment: str = Query(...),
                          master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        from datetime import datetime
        rec = tenant_db.query(InventoryRecord).filter(InventoryRecord.id == record_id).first()
        if not rec:
            raise HTTPException(status_code=404, detail="记录不存在")
        rec.review_status = "flagged"
        rec.review_comment = comment
        rec.reviewer_name = admin.get("username", "admin")
        rec.reviewed_at = datetime.now()
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "标记关注", f"记录ID:{record_id} 备注:{comment}", get_client_ip(request))
        return {"message": "已标记"}
    finally:
        _close_tenant(tenant_db)

@router.put("/{org_code}/inventory-records/{record_id}/unflag", summary="取消家访异常标记")
def unflag_inventory_record(org_code: str, record_id: int, request: Request,
                            master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        rec = tenant_db.query(InventoryRecord).filter(InventoryRecord.id == record_id).first()
        if not rec:
            raise HTTPException(status_code=404, detail="记录不存在")
        rec.review_status = None
        rec.review_comment = None
        rec.reviewer_name = None
        rec.reviewed_at = None
        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "取消异常标记", f"记录ID:{record_id}", get_client_ip(request))
        return {"message": "已取消标记"}
    finally:
        _close_tenant(tenant_db)

# ===== 学生调组（批量修改所属小组） =====
@router.put("/{org_code}/assets/transfer-room", summary="学生调组(批量)")
def transfer_assets_room(org_code: str, data: dict, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset_ids = data.get("asset_ids", [])
        target_room_id = data.get("target_room_id")
        if not asset_ids or not target_room_id:
            raise HTTPException(status_code=400, detail="缺少参数")
        target_room = tenant_db.query(Room).filter(Room.id == target_room_id, Room.status == 1).first()
        if not target_room:
            raise HTTPException(status_code=404, detail="目标小组不存在")
        assets = tenant_db.query(Asset).filter(Asset.id.in_(asset_ids), Asset.is_active == 1).all()
        if not assets:
            raise HTTPException(status_code=404, detail="未找到学生")
        count = 0
        for a in assets:
            if a.room_id != target_room_id:
                a.room_id = target_room_id
                count += 1
        tenant_db.commit()
        area = tenant_db.query(Area).filter(Area.id == target_room.area_id).first()
        target_name = (area.name + " / " if area else "") + (target_room.name or target_room.number)
        write_audit(org_code, admin.get("username", "admin"), "学生调组",
                    f"{count}名学生调至「{target_name}」", get_client_ip(request))
        return {"message": f"已将 {count} 名学生调至「{target_name}」"}
    finally:
        _close_tenant(tenant_db)

# ===== 学生变更（毕业/转出/退出等） =====
@router.post("/{org_code}/assets/dispose", summary="学生变更(毕业/转出/退出/其他)")
def dispose_assets(org_code: str, data: dict, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset_ids = data.get("asset_ids", [])
        disposal_type = data.get("disposal_type", "scrap")
        reason = data.get("reason", "")
        if not asset_ids:
            raise HTTPException(status_code=400, detail="请选择要变更的学生")
        if disposal_type not in ("scrap", "sale", "transfer", "donate"):
            raise HTTPException(status_code=400, detail="无效的变更类型")

        changed = 0
        changed_names = []
        for aid in asset_ids:
            asset = tenant_db.query(Asset).filter(Asset.id == aid, Asset.is_active == 1).first()
            if not asset:
                continue
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()
            room = tenant_db.query(Room).filter(Room.id == asset.room_id).first()
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None

            disposal = AssetDisposal(
                asset_id=asset.id,
                disposal_type=disposal_type,
                reason=reason,
                disposed_by=admin.get("username", "admin"),
                asset_code=asset.asset_code or "",
                asset_name=asset.name,
                category_name=cat.name if cat else "",
                room_number=room.number if room else "",
                area_name=area.name if area else "",
                registered_by=asset.registered_by or "",
            )
            tenant_db.add(disposal)
            asset.is_active = 0
            changed_names.append(f"{asset.asset_code or '-'}({asset.name})")
            changed += 1

        tenant_db.commit()
        type_labels = {"scrap": "毕业", "sale": "转出", "transfer": "退出", "donate": "其他"}
        type_label = type_labels.get(disposal_type, "变更")
        if changed > 0:
            write_audit(org_code, admin.get("username", "admin"), f"学生{type_label}", f"{type_label}{changed}名: {', '.join(changed_names[:5])}{'...' if len(changed_names) > 5 else ''} 原因:{reason or '无'}", get_client_ip(request))
        return {"message": f"成功{type_label} {changed} 名学生"}
    finally:
        _close_tenant(tenant_db)

@router.get("/{org_code}/assets/disposal-records", summary="查看学生变更记录")
def get_disposal_records(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        records = tenant_db.query(AssetDisposal).order_by(AssetDisposal.created_at.desc()).all()
        type_labels = {"scrap": "毕业", "sale": "转出", "transfer": "退出", "donate": "其他"}
        result = []
        for r in records:
            result.append({
                "id": r.id,
                "asset_id": r.asset_id,
                "asset_code": r.asset_code or "",
                "asset_name": r.asset_name or "",
                "category_name": r.category_name or "",
                "room_number": r.room_number or "",
                "area_name": r.area_name or "",
                "registered_by": r.registered_by or "",
                "disposal_type": r.disposal_type,
                "disposal_type_label": type_labels.get(r.disposal_type, r.disposal_type),
                "reason": r.reason or "",
                "disposed_by": r.disposed_by or "",
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M") if r.created_at else "",
            })
        return result
    finally:
        _close_tenant(tenant_db)

# ===== Room Asset Report Export =====
@router.get("/{org_code}/export/room-assets", summary="按小组导出资产清单Excel(含二维码)")
def export_room_assets(org_code: str, request: Request, task_id: Optional[int] = None,
                       room_id: Optional[int] = None, area_id: Optional[int] = None,
                       master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    from openpyxl.drawing.image import Image as XlImage
    from openpyxl.utils import get_column_letter
    from fastapi.responses import StreamingResponse
    import os

    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        # Get rooms based on filter
        room_query = tenant_db.query(Room).filter(Room.status == 1)
        if room_id:
            room_query = room_query.filter(Room.id == room_id)
        elif area_id:
            room_query = room_query.filter(Room.area_id == area_id)
        rooms = room_query.order_by(Room.area_id, Room.number).all()
        if not rooms:
            raise HTTPException(status_code=404, detail="暂无小组数据")

        wb = Workbook()
        wb.remove(wb.active)

        header_font = Font(name="微软雅黑", bold=True, size=14, color="FFFFFF")
        header_fill = PatternFill(start_color="003A8C", end_color="003A8C", fill_type="solid")
        col_header_font = Font(name="微软雅黑", bold=True, size=11)
        col_header_fill = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
        cell_font = Font(name="微软雅黑", size=10)
        thin_border = Border(
            left=Side(style="thin"), right=Side(style="thin"),
            top=Side(style="thin"), bottom=Side(style="thin")
        )
        center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)

        for room in rooms:
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first()
            assets_query = tenant_db.query(Asset).filter(
                Asset.room_id == room.id, Asset.is_active == 1, Asset.status == "approved"
            )
            if task_id:
                assets_query = assets_query.filter(Asset.task_id == task_id)
            assets = assets_query.order_by(Asset.asset_code).all()

            if not assets:
                continue

            # Sheet name: "编号 小组名" (max 31 chars for Excel)
            sheet_name = f"{room.number} {room.name}"[:31]
            ws = wb.create_sheet(title=sheet_name)

            # Title row
            ws.merge_cells("A1:G1")
            title_cell = ws["A1"]
            area_name = area.name if area else ""
            title_cell.value = f"{area_name} {room.number} {room.name} - 档案清单"
            title_cell.font = header_font
            title_cell.fill = header_fill
            title_cell.alignment = center_align
            ws.row_dimensions[1].height = 40

            # Column headers
            headers = ["序号", "学生编号", "编号", "分类", "姓名", "监护人", "二维码"]
            col_widths = [6, 14, 10, 14, 18, 10, 14]
            for col_idx, (h, w) in enumerate(zip(headers, col_widths), 1):
                cell = ws.cell(row=2, column=col_idx, value=h)
                cell.font = col_header_font
                cell.fill = col_header_fill
                cell.border = thin_border
                cell.alignment = center_align
                ws.column_dimensions[get_column_letter(col_idx)].width = w
            ws.row_dimensions[2].height = 28

            # Data rows
            for idx, asset in enumerate(assets, 1):
                row = idx + 2
                cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()

                ws.cell(row=row, column=1, value=idx).font = cell_font
                ws.cell(row=row, column=2, value=asset.asset_code or "").font = cell_font
                ws.cell(row=row, column=3, value=room.number).font = cell_font
                ws.cell(row=row, column=4, value=cat.name if cat else "").font = cell_font
                ws.cell(row=row, column=5, value=asset.name).font = cell_font
                ws.cell(row=row, column=6, value=asset.used_by or "").font = cell_font

                for c in range(1, 8):
                    cell = ws.cell(row=row, column=c)
                    cell.border = thin_border
                    cell.alignment = center_align if c in (1, 2, 3, 6) else left_align

                # Insert QR code image
                ws.row_dimensions[row].height = 72
                if asset.qr_code_path:
                    img_path = os.path.join(os.path.dirname(settings.UPLOAD_DIR), asset.qr_code_path.lstrip("/"))
                    if os.path.exists(img_path):
                        try:
                            img = XlImage(img_path)
                            img.width = 80
                            img.height = 80
                            ws.add_image(img, f"G{row}")
                        except Exception:
                            ws.cell(row=row, column=7, value="(图片异常)").font = cell_font

            # Footer: count
            footer_row = len(assets) + 3
            ws.merge_cells(f"A{footer_row}:G{footer_row}")
            footer = ws.cell(row=footer_row, column=1)
            footer.value = f"共计 {len(assets)} 项资产"
            footer.font = Font(name="微软雅黑", size=10, italic=True, color="666666")
            footer.alignment = Alignment(horizontal="right", vertical="center")

        if len(wb.sheetnames) == 0:
            raise HTTPException(status_code=404, detail="没有可导出的资产数据")

        # ===== Add "全部资产" summary sheet at the beginning =====
        ws_all = wb.create_sheet(title="全部资产", index=0)

        # Title row
        ws_all.merge_cells("A1:H1")
        title_cell = ws_all["A1"]
        title_cell.value = f"{org.name} - 档案汇总清单"
        title_cell.font = header_font
        title_cell.fill = header_fill
        title_cell.alignment = center_align
        ws_all.row_dimensions[1].height = 40

        # Column headers
        all_headers = ["序号", "学生编号", "服务队", "编号", "分类", "姓名", "监护人", "二维码"]
        all_widths = [6, 14, 14, 10, 14, 18, 10, 14]
        for col_idx, (h, w) in enumerate(zip(all_headers, all_widths), 1):
            cell = ws_all.cell(row=2, column=col_idx, value=h)
            cell.font = col_header_font
            cell.fill = col_header_fill
            cell.border = thin_border
            cell.alignment = center_align
            ws_all.column_dimensions[get_column_letter(col_idx)].width = w
        ws_all.row_dimensions[2].height = 28

        # Collect all assets
        all_assets_query = tenant_db.query(Asset).filter(
            Asset.is_active == 1, Asset.status == "approved"
        )
        if task_id:
            all_assets_query = all_assets_query.filter(Asset.task_id == task_id)
        all_assets = all_assets_query.order_by(Asset.room_id, Asset.asset_code).all()

        for idx, asset in enumerate(all_assets, 1):
            row = idx + 2
            cat = tenant_db.query(AssetCategory).filter(AssetCategory.id == asset.category_id).first()
            rm = tenant_db.query(Room).filter(Room.id == asset.room_id).first()
            ar = tenant_db.query(Area).filter(Area.id == rm.area_id).first() if rm else None

            ws_all.cell(row=row, column=1, value=idx).font = cell_font
            ws_all.cell(row=row, column=2, value=asset.asset_code or "").font = cell_font
            ws_all.cell(row=row, column=3, value=ar.name if ar else "").font = cell_font
            ws_all.cell(row=row, column=4, value=rm.number if rm else "").font = cell_font
            ws_all.cell(row=row, column=5, value=cat.name if cat else "").font = cell_font
            ws_all.cell(row=row, column=6, value=asset.name).font = cell_font
            ws_all.cell(row=row, column=7, value=asset.used_by or "").font = cell_font

            for c in range(1, 9):
                cell = ws_all.cell(row=row, column=c)
                cell.border = thin_border
                cell.alignment = center_align if c in (1, 2, 3, 4, 7) else left_align

            # Insert QR code
            ws_all.row_dimensions[row].height = 72
            if asset.qr_code_path:
                img_path = os.path.join(os.path.dirname(settings.UPLOAD_DIR), asset.qr_code_path.lstrip("/"))
                if os.path.exists(img_path):
                    try:
                        img = XlImage(img_path)
                        img.width = 80
                        img.height = 80
                        ws_all.add_image(img, f"H{row}")
                    except Exception:
                        ws_all.cell(row=row, column=8, value="(图片异常)").font = cell_font

        # Footer
        footer_row = len(all_assets) + 3
        ws_all.merge_cells(f"A{footer_row}:H{footer_row}")
        footer = ws_all.cell(row=footer_row, column=1)
        footer.value = f"共计 {len(all_assets)} 项资产"
        footer.font = Font(name="微软雅黑", size=10, italic=True, color="666666")
        footer.alignment = Alignment(horizontal="right", vertical="center")

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        write_audit(org_code, admin.get("username", "admin"), "导出资产清单", f"导出{len(all_assets)}项资产Excel", get_client_ip(request))

        filename = f"{org_code}_room_assets.xlsx"
        return StreamingResponse(
            output,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    finally:
        _close_tenant(tenant_db)


# ===== 学生批量导入 =====

@router.post("/{org_code}/assets/batch-import", summary="批量导入学生(含分组)")
async def batch_import_assets(org_code: str, request: Request, file: UploadFile = File(...), master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """上传Excel批量导入学生。
    列: 姓名, 性别, 出生日期, 年级, 学校名称, 居住地, 联系人信息, 家庭成员构成, 身高, 是否在读, 性格特征, 兴趣爱好, 首次资助时间, 资助年限, 资助状态, 服务队, 小组
    必填: 姓名、服务队、小组。其余选填。
    """
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        content = await file.read()
        wb = openpyxl.load_workbook(io.BytesIO(content))
        ws = wb.active

        # 获取或创建一个 "批量导入" 虚拟任务
        import_task = tenant_db.query(Task).filter(Task.title == "批量导入", Task.task_type == "register").first()
        if not import_task:
            import_task = Task(title="批量导入", task_type="register", public_password="import", status="completed")
            tenant_db.add(import_task)
            tenant_db.flush()

        # 获取默认学生类别
        default_cat = tenant_db.query(AssetCategory).filter(AssetCategory.status == 1).order_by(AssetCategory.sort_order, AssetCategory.id).first()
        if not default_cat:
            raise HTTPException(status_code=400, detail="请先创建至少一个学生类别")

        # 按年级缓存类别（年级关键字 -> category）
        all_cats = tenant_db.query(AssetCategory).filter(AssetCategory.status == 1).all()
        grade_cat_map = {c.name: c for c in all_cats}

        # 动态列映射：读取表头行确定列位置
        header_row = [str(c.value).strip() if c.value else "" for c in ws[1]]
        col_map = {}
        known_cols = {
            "姓名": "name", "性别": "gender", "出生日期": "birth_date",
            "年级": "grade", "学校名称": "school_name", "学校": "school_name",
            "居住地": "residence", "联系人信息": "contact_info", "联系人": "contact_info",
            "家庭成员构成": "family_members", "家庭成员": "family_members",
            "身高": "height", "是否在读": "is_enrolled",
            "性格特征": "personality", "性格": "personality",
            "兴趣爱好": "hobbies", "爱好": "hobbies",
            "首次资助时间": "first_aid_date", "资助年限": "aid_years",
            "资助状态": "aid_status",
            "喜欢学科": "favorite_subjects", "擅长学科": "favorite_subjects",
            "薄弱学科": "weak_subjects",
            "学习成绩": "academic_performance", "成绩情况": "academic_performance",
            "理想": "dream", "愿望": "dream", "理想愿望": "dream",
            "健康状况": "health_condition", "健康": "health_condition",
            "特殊需求": "special_needs", "备注": "special_needs",
            "服务队": "area", "小组": "room",
            # 兼容旧模板
            "年龄": "age",
        }
        for idx, h in enumerate(header_row):
            if h in known_cols:
                col_map[known_cols[h]] = idx

        def cell_str(row, key):
            """安全读取单元格字符串"""
            idx = col_map.get(key)
            if idx is None or idx >= len(row):
                return None
            v = row[idx]
            return str(v).strip() if v is not None else None

        imported = 0
        skipped = 0
        errors = []

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not row or len(row) < 1:
                continue
            raw_name = cell_str(row, "name")
            if not raw_name:
                continue

            area_name = cell_str(row, "area")
            room_name = cell_str(row, "room")

            # 查找/创建 area
            area_obj = None
            if area_name:
                area_obj = tenant_db.query(Area).filter(Area.name == area_name, Area.status == 1).first()
                if not area_obj:
                    area_obj = Area(name=area_name)
                    tenant_db.add(area_obj)
                    tenant_db.flush()

            if not area_obj:
                errors.append(f"第{row_idx}行: 缺少服务队，跳过")
                skipped += 1
                continue

            # 查找/创建 room
            room_obj = None
            if room_name:
                room_obj = tenant_db.query(Room).filter(
                    Room.area_id == area_obj.id, Room.name == room_name, Room.status == 1
                ).first()
                if not room_obj:
                    max_num = tenant_db.query(func.count(Room.id)).filter(Room.area_id == area_obj.id).scalar() or 0
                    room_obj = Room(area_id=area_obj.id, number=str(max_num + 1), name=room_name)
                    tenant_db.add(room_obj)
                    tenant_db.flush()
            else:
                errors.append(f"第{row_idx}行: 缺少小组，跳过")
                skipped += 1
                continue

            # 匹配类别
            grade = cell_str(row, "grade")
            cat = default_cat
            if grade:
                for cat_name, cat_obj in grade_cat_map.items():
                    if grade in cat_name or cat_name in grade:
                        cat = cat_obj
                        break

            # 避免重复导入同名同组学生
            existing = tenant_db.query(Asset).filter(
                Asset.name == raw_name, Asset.room_id == room_obj.id, Asset.is_active == 1
            ).first()
            if existing:
                skipped += 1
                continue

            # 管理员导入直接设为 approved
            asset = Asset(
                task_id=import_task.id,
                room_id=room_obj.id,
                category_id=cat.id,
                name=raw_name,
                registered_by=admin.get("username", "admin"),
                status="approved",
                approved_by=admin.get("username", "admin"),
            )
            asset.asset_code = _next_asset_code(tenant_db, cat)
            tenant_db.add(asset)
            tenant_db.flush()

            # 构建学生档案，支持全字段
            gender = cell_str(row, "gender")
            profile_kwargs = {"asset_id": asset.id, "gender": gender, "grade": grade}

            birth_date_str = cell_str(row, "birth_date")
            if birth_date_str:
                try:
                    from datetime import date as dt_date
                    profile_kwargs["birth_date"] = dt_date.fromisoformat(birth_date_str.replace("/", "-"))
                except (ValueError, TypeError):
                    pass

            for field in ("school_name", "residence", "contact_info", "family_members",
                          "personality", "hobbies", "aid_status",
                          "favorite_subjects", "weak_subjects", "academic_performance",
                          "dream", "health_condition", "special_needs"):
                val = cell_str(row, field)
                if val:
                    profile_kwargs[field] = val

            height_str = cell_str(row, "height")
            if height_str:
                try:
                    profile_kwargs["height"] = str(int(float(height_str)))
                except (ValueError, TypeError):
                    pass

            is_enrolled_str = cell_str(row, "is_enrolled")
            if is_enrolled_str:
                profile_kwargs["is_enrolled"] = 1 if is_enrolled_str in ("是", "1", "在读", "yes", "true") else 0

            first_aid_str = cell_str(row, "first_aid_date")
            if first_aid_str:
                try:
                    from datetime import date as dt_date
                    profile_kwargs["first_aid_date"] = dt_date.fromisoformat(first_aid_str.replace("/", "-"))
                except (ValueError, TypeError):
                    pass

            aid_years_str = cell_str(row, "aid_years")
            if aid_years_str:
                try:
                    profile_kwargs["aid_years"] = int(float(aid_years_str))
                except (ValueError, TypeError):
                    pass

            # 兼容旧模板的 age 列（无 birth_date 时用 age 反推）
            if "birth_date" not in profile_kwargs:
                age_str = cell_str(row, "age")
                if age_str:
                    try:
                        from datetime import date as dt_date
                        age_val = int(float(age_str))
                        today = dt_date.today()
                        profile_kwargs["birth_date"] = today.replace(year=today.year - age_val)
                    except (ValueError, TypeError):
                        pass

            profile = StudentProfile(**profile_kwargs)
            tenant_db.add(profile)
            imported += 1

        tenant_db.commit()
        write_audit(org_code, admin.get("username", "admin"), "批量导入学生", f"导入{imported}名, 跳过{skipped}名", get_client_ip(request))
        return {
            "message": f"导入完成：新增 {imported} 名学生" + (f"，跳过 {skipped} 名" if skipped else ""),
            "imported": imported,
            "skipped": skipped,
            "errors": errors
        }
    finally:
        _close_tenant(tenant_db)


@router.get("/{org_code}/assets/grouped", summary="按分组查看学生列表")
def list_assets_grouped(org_code: str, request: Request, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """返回按服务队->小组分组的学生列表，用于分组管理界面"""
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        areas = tenant_db.query(Area).filter(Area.status == 1).order_by(Area.sort_order, Area.id).all()
        rooms = tenant_db.query(Room).filter(Room.status == 1).order_by(Room.sort_order, Room.id).all()
        assets = tenant_db.query(Asset).filter(Asset.is_active == 1).order_by(Asset.room_id, Asset.id).all()

        asset_ids = [a.id for a in assets]
        profiles = {}
        if asset_ids:
            for p in tenant_db.query(StudentProfile).filter(StudentProfile.asset_id.in_(asset_ids)).all():
                profiles[p.asset_id] = p

        result = []
        for area in areas:
            area_rooms = [r for r in rooms if r.area_id == area.id]
            area_data = {"area_id": area.id, "area_name": area.name, "rooms": []}
            for room in area_rooms:
                room_assets = [a for a in assets if a.room_id == room.id]
                room_data = {
                    "room_id": room.id,
                    "room_name": room.name or room.number,
                    "students": [{
                        "id": a.id,
                        "asset_code": a.asset_code,
                        "name": a.name,
                        "gender": profiles[a.id].gender if a.id in profiles else None,
                        "grade": profiles[a.id].grade if a.id in profiles else None,
                        "status": a.status,
                    } for a in room_assets]
                }
                area_data["rooms"].append(room_data)
            result.append(area_data)

        # 未分组学生
        valid_room_ids = {r.id for r in rooms}
        ungrouped = [a for a in assets if a.room_id not in valid_room_ids]
        if ungrouped:
            result.append({
                "area_id": 0, "area_name": "未分组",
                "rooms": [{"room_id": 0, "room_name": "未分组", "students": [{
                    "id": a.id, "asset_code": a.asset_code, "name": a.name,
                    "gender": profiles[a.id].gender if a.id in profiles else None,
                    "grade": profiles[a.id].grade if a.id in profiles else None,
                    "status": a.status,
                } for a in ungrouped]}]
            })

        return result
    finally:
        _close_tenant(tenant_db)
