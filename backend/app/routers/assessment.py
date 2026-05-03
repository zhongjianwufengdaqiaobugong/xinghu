"""评估系统路由 — 风险与韧性因素评估、成长档案、预警机制"""

import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import func as sa_func
from app.database import get_master_db
from app.models.master import Organization
from app.models.tenant import (
    AssessmentDimension, AssessmentItem, AssessmentRecord,
    AssessmentAnswer, StudentRiskProfile, RiskLevelAdjustment,
    Asset, Room, Area, StudentProfile, FamilyBackground,
)
from app.schemas.schemas import (
    DimensionCreate, DimensionResponse, ItemCreate, ItemUpdate, ItemResponse,
    AssessmentSubmit, AssessmentRecordResponse, AssessmentDetailResponse,
    RiskProfileResponse, RiskLevelAdjust, RiskDashboardResponse,
    GrowthArchiveResponse,
)
from app.utils.auth import get_current_admin, verify_org_access
from app.utils.audit_log import write_audit, get_client_ip
from app.utils.ai_helper import generate_intervention_suggestion
from typing import Optional
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assessment", tags=["评估系统"])


def _get_org_and_db(org_code: str, master_db: Session, admin: dict):
    """复用现有的租户数据库获取模式"""
    verify_org_access(org_code, admin)
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在或已禁用")
    from app.database import get_tenant_session
    TenantSession = get_tenant_session(org.db_name)
    return org, TenantSession()


# ===== 评分计算引擎 =====

def _calculate_scores(answers_data, tenant_db):
    """计算风险/韧性因素得分和综合得分。
    answers_data: List[{item_id, score}]
    返回: (risk_score, protective_score, composite_score, risk_level, dimension_scores)
    """
    item_ids = [a["item_id"] for a in answers_data]
    items = tenant_db.query(AssessmentItem).filter(
        AssessmentItem.id.in_(item_ids), AssessmentItem.status == 1
    ).all()
    item_map = {i.id: i for i in items}

    dim_ids = list(set(i.dimension_id for i in items))
    dims = tenant_db.query(AssessmentDimension).filter(
        AssessmentDimension.id.in_(dim_ids), AssessmentDimension.status == 1
    ).all()
    dim_map = {d.id: d for d in dims}

    # 按维度分组计算
    dim_scores_raw = {}  # dim_id -> {total_effective, count, max_possible}
    effective_scores = {}  # item_id -> effective_score

    for ans in answers_data:
        item = item_map.get(ans["item_id"])
        if not item:
            continue
        score = ans["score"]
        if item.is_reverse:
            effective = item.score_max + item.score_min - score
        else:
            effective = float(score)
        effective_scores[ans["item_id"]] = effective

        if item.dimension_id not in dim_scores_raw:
            dim_scores_raw[item.dimension_id] = {"total": 0, "count": 0, "max_possible": 0}
        dim_scores_raw[item.dimension_id]["total"] += effective
        dim_scores_raw[item.dimension_id]["count"] += 1
        dim_scores_raw[item.dimension_id]["max_possible"] += item.score_max

    # 归一化维度得分(0-100)并加权
    # 统一方向：所有维度分数越高越好（风险维度翻转为"安全程度"）
    risk_weighted_sum = 0.0
    risk_weight_total = 0.0
    protective_weighted_sum = 0.0
    protective_weight_total = 0.0
    dimension_scores = []

    for dim_id, raw in dim_scores_raw.items():
        dim = dim_map.get(dim_id)
        if not dim or raw["max_possible"] == 0:
            continue
        raw_ratio = raw["total"] / raw["max_possible"]
        if dim.category == "risk":
            # 风险维度翻转：原始高分=高风险 → 翻转后高分=高安全
            normalized = (1 - raw_ratio) * 100
        else:
            normalized = raw_ratio * 100
        dimension_scores.append({
            "dimension_id": dim_id,
            "dimension_name": dim.name,
            "dimension_code": dim.code,
            "category": dim.category,
            "score": round(normalized, 1),
            "weight": dim.weight,
        })
        if dim.category == "risk":
            risk_weighted_sum += normalized * dim.weight
            risk_weight_total += dim.weight
        else:
            protective_weighted_sum += normalized * dim.weight
            protective_weight_total += dim.weight

    risk_score = round(risk_weighted_sum / risk_weight_total, 1) if risk_weight_total > 0 else 0
    protective_score = round(protective_weighted_sum / protective_weight_total, 1) if protective_weight_total > 0 else 0
    # 综合安全分 = 两项平均，0-100，越高越安全
    composite = round((risk_score + protective_score) / 2, 1)

    # 等级阈值：综合安全分越高越安全
    if composite >= 80:
        risk_level = "low"
    elif composite >= 60:
        risk_level = "medium"
    elif composite >= 40:
        risk_level = "high"
    else:
        risk_level = "critical"

    return risk_score, protective_score, composite, risk_level, dimension_scores, effective_scores


def _update_risk_profile(tenant_db, asset_id, record):
    """更新学生风险画像汇总表，并计算维度趋势预警"""
    profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
    if not profile:
        profile = StudentRiskProfile(asset_id=asset_id)
        tenant_db.add(profile)

    profile.latest_risk_score = record.risk_total_score
    profile.latest_protective_score = record.protective_total_score
    profile.latest_composite_score = record.composite_score
    profile.latest_record_id = record.id
    profile.assessment_count = (profile.assessment_count or 0) + 1
    profile.last_assessed_at = record.created_at or datetime.now()
    if not profile.is_manually_adjusted:
        profile.current_risk_level = record.auto_risk_level

    # 趋势预警：连续2次评估中某维度恶化≥8分则标记
    # 风险维度已翻转（高分=安全），所以"恶化"= 分数下降
    try:
        recent_records = tenant_db.query(AssessmentRecord).filter(
            AssessmentRecord.asset_id == asset_id, AssessmentRecord.is_active == 1
        ).order_by(AssessmentRecord.created_at.desc()).limit(2).all()

        if len(recent_records) >= 2:
            def _calc_dim_scores(rec):
                answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == rec.id).all()
                dim_raw = {}
                for a in answers:
                    item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == a.item_id).first()
                    if not item:
                        continue
                    dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == item.dimension_id).first()
                    if not dim or dim.category != "risk":
                        continue
                    if dim.code not in dim_raw:
                        dim_raw[dim.code] = {"total": 0, "max": 0}
                    dim_raw[dim.code]["total"] += a.effective_score
                    dim_raw[dim.code]["max"] += item.score_max
                # 翻转：高分=安全
                return {k: round((1 - v["total"] / v["max"]) * 100, 1) if v["max"] > 0 else 0 for k, v in dim_raw.items()}

            latest_dims = _calc_dim_scores(recent_records[0])
            prev_dims = _calc_dim_scores(recent_records[1])

            warnings = []
            for dim_code, latest_val in latest_dims.items():
                prev_val = prev_dims.get(dim_code)
                # 分数下降≥8分 = 恶化（翻转后方向统一）
                if prev_val is not None and (prev_val - latest_val) >= 8:
                    warnings.append(dim_code)
            profile.warning_dimensions = json.dumps(warnings) if warnings else None
        else:
            profile.warning_dimensions = None
    except Exception:
        logger.warning("趋势预警计算失败，不影响档案更新", exc_info=True)
    # commit 由调用方负责，保持事务原子性


# ===== 管理端 API =====

@router.get("/{org_code}/dimensions", summary="获取所有评估维度")
def list_dimensions(org_code: str, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        dims = tenant_db.query(AssessmentDimension).order_by(AssessmentDimension.category, AssessmentDimension.sort_order).all()
        result = []
        for d in dims:
            count = tenant_db.query(sa_func.count(AssessmentItem.id)).filter(
                AssessmentItem.dimension_id == d.id, AssessmentItem.status == 1
            ).scalar()
            result.append({
                "id": d.id, "name": d.name, "code": d.code, "category": d.category,
                "description": d.description, "weight": d.weight,
                "is_predefined": d.is_predefined, "sort_order": d.sort_order,
                "status": d.status, "item_count": count,
            })
        return result
    finally:
        tenant_db.close()


@router.post("/{org_code}/dimensions", summary="新增自定义维度")
def create_dimension(org_code: str, req: DimensionCreate, request: Request,
                     master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        existing = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.code == req.code).first()
        if existing:
            raise HTTPException(status_code=400, detail="维度代码已存在")
        max_order = tenant_db.query(sa_func.max(AssessmentDimension.sort_order)).scalar() or 0
        dim = AssessmentDimension(
            name=req.name, code=req.code, category=req.category,
            description=req.description, weight=req.weight or 1.0,
            is_predefined=0, sort_order=max_order + 1, status=1
        )
        tenant_db.add(dim)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", ""), "新增评估维度", f"{req.name}({req.code})", get_client_ip(request))
        return {"id": dim.id, "message": "创建成功"}
    finally:
        tenant_db.close()


@router.get("/{org_code}/dimensions/{dim_id}/items", summary="获取某维度下的题目")
def list_items(org_code: str, dim_id: int, master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        items = tenant_db.query(AssessmentItem).filter(
            AssessmentItem.dimension_id == dim_id
        ).order_by(AssessmentItem.sort_order).all()
        return [ItemResponse.model_validate(i) for i in items]
    finally:
        tenant_db.close()


@router.post("/{org_code}/items", summary="新增自定义题目")
def create_item(org_code: str, req: ItemCreate, request: Request,
                master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == req.dimension_id).first()
        if not dim:
            raise HTTPException(status_code=404, detail="维度不存在")
        max_order = tenant_db.query(sa_func.max(AssessmentItem.sort_order)).filter(
            AssessmentItem.dimension_id == req.dimension_id
        ).scalar() or 0
        item = AssessmentItem(
            dimension_id=req.dimension_id, question=req.question,
            description=req.description, score_min=req.score_min or 1,
            score_max=req.score_max or 5, score_labels=req.score_labels,
            is_reverse=req.is_reverse or 0, is_predefined=0,
            sort_order=max_order + 1, status=1
        )
        tenant_db.add(item)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", ""), "新增评估题目", f"维度:{dim.name} 题目:{req.question[:30]}", get_client_ip(request))
        return {"id": item.id, "message": "创建成功"}
    finally:
        tenant_db.close()


@router.put("/{org_code}/items/{item_id}", summary="修改题目")
def update_item(org_code: str, item_id: int, req: ItemUpdate, request: Request,
                master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="题目不存在")
        for field in ["question", "description", "score_labels", "is_reverse", "sort_order", "status"]:
            val = getattr(req, field, None)
            if val is not None:
                setattr(item, field, val)
        tenant_db.commit()
        write_audit(org_code, admin.get("username", ""), "修改评估题目", f"ID:{item_id}", get_client_ip(request))
        return {"message": "修改成功"}
    finally:
        tenant_db.close()


@router.post("/{org_code}/records", summary="管理员提交评估")
def admin_submit_assessment(org_code: str, req: AssessmentSubmit, request: Request,
                            master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == req.asset_id, Asset.is_active == 1).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not req.answers:
            raise HTTPException(status_code=400, detail="答题数据不能为空")

        answers_data = [{"item_id": a.item_id, "score": a.score} for a in req.answers]

        # 核心题阈值检查
        answered_item_ids = {a.item_id for a in req.answers}
        core_items = tenant_db.query(AssessmentItem.id).filter(
            AssessmentItem.is_core == 1, AssessmentItem.status == 1
        ).all()
        core_item_ids = {r[0] for r in core_items}
        core_answered = len(answered_item_ids & core_item_ids)
        core_total = len(core_item_ids)
        is_score_valid = core_total > 0 and core_answered >= core_total

        risk_score, prot_score, composite, risk_level, dim_scores, eff_scores = _calculate_scores(answers_data, tenant_db)
        effective_risk_level = risk_level if is_score_valid else "insufficient"
        completion_mode = getattr(req, 'completion_mode', None) or ("core_only" if len(req.answers) <= core_total else "full")

        record = AssessmentRecord(
            asset_id=req.asset_id, task_id=req.task_id,
            assessor_name=admin.get("username", req.assessor_name),
            assessor_role="admin", assessment_type=req.assessment_type,
            risk_total_score=risk_score, protective_total_score=prot_score,
            composite_score=composite, auto_risk_level=effective_risk_level,
            notes=req.notes, total_items=req.total_items,
            answered_count=len(req.answers), completion_mode=completion_mode,
            is_active=1,
        )
        tenant_db.add(record)
        tenant_db.flush()

        for ans in req.answers:
            answer = AssessmentAnswer(
                record_id=record.id, item_id=ans.item_id,
                score=ans.score, effective_score=eff_scores.get(ans.item_id, float(ans.score))
            )
            tenant_db.add(answer)

        if is_score_valid:
            _update_risk_profile(tenant_db, req.asset_id, record)
        tenant_db.commit()

        # AI 干预建议（仅分数有效时）
        ai_suggestion = ""
        if is_score_valid:
            try:
                scores_info = {"risk_level": effective_risk_level, "composite": composite, "risk_score": risk_score, "protective_score": prot_score, "dimensions": {ds["dimension_code"]: ds["score"] for ds in dim_scores}}
                family_bg = tenant_db.query(FamilyBackground).filter(FamilyBackground.asset_id == req.asset_id).order_by(FamilyBackground.created_at.desc()).first()
                family_info = {}
                if family_bg:
                    for fld in ("cat_family_living", "cat_economy", "cat_health_safety", "cat_education_support",
                                "family_structure", "economic_status", "main_difficulties", "caregiver", "health_issues", "emergencies", "housing", "parents_occupation"):
                        v = getattr(family_bg, fld, None)
                        if v:
                            family_info[fld] = v
                rp = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == req.asset_id).first()
                history_info = {"assessment_count": rp.assessment_count if rp else 1, "warning_dimensions": json.loads(rp.warning_dimensions) if rp and rp.warning_dimensions else []}
                ai_suggestion = generate_intervention_suggestion(scores_info, family_info, history_info)
                if ai_suggestion:
                    record.ai_suggestion = ai_suggestion
                    tenant_db.commit()
            except Exception:
                logger.warning("AI建议生成失败", exc_info=True)

        write_audit(org_code, admin.get("username", ""), "提交评估",
                    f"学生ID:{req.asset_id} 风险等级:{effective_risk_level} 模式:{completion_mode}", get_client_ip(request))
        return {"record_id": record.id, "risk_level": effective_risk_level, "composite_score": composite,
                "risk_score": risk_score, "protective_score": prot_score, "dimension_scores": dim_scores,
                "ai_suggestion": ai_suggestion, "is_score_valid": is_score_valid,
                "core_answered": core_answered, "core_total": core_total}
    finally:
        tenant_db.close()


@router.get("/{org_code}/records", summary="查询评估记录")
def list_records(org_code: str, asset_id: Optional[int] = None, room_id: Optional[int] = None,
                 risk_level: Optional[str] = None, page: int = 1, page_size: int = 20,
                 master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        q = tenant_db.query(AssessmentRecord).filter(AssessmentRecord.is_active == 1)
        if asset_id:
            q = q.filter(AssessmentRecord.asset_id == asset_id)
        if risk_level:
            q = q.filter(AssessmentRecord.auto_risk_level == risk_level)
        if room_id:
            asset_ids = [a.id for a in tenant_db.query(Asset.id).filter(Asset.room_id == room_id, Asset.is_active == 1).all()]
            q = q.filter(AssessmentRecord.asset_id.in_(asset_ids)) if asset_ids else q.filter(False)

        total = q.count()
        records = q.order_by(AssessmentRecord.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

        result = []
        for r in records:
            asset = tenant_db.query(Asset).filter(Asset.id == r.asset_id).first()
            room = tenant_db.query(Room).filter(Room.id == asset.room_id).first() if asset else None
            result.append({
                "id": r.id, "asset_id": r.asset_id,
                "asset_name": asset.name if asset else None,
                "room_number": (room.name or room.number) if room else None,
                "assessor_name": r.assessor_name, "assessor_role": r.assessor_role,
                "assessment_type": r.assessment_type,
                "risk_total_score": r.risk_total_score, "protective_total_score": r.protective_total_score,
                "composite_score": r.composite_score, "auto_risk_level": r.auto_risk_level,
                "notes": r.notes, "created_at": r.created_at.isoformat() if r.created_at else None,
                "total_items": r.total_items, "answered_count": r.answered_count,
            })
        return {"total": total, "records": result}
    finally:
        tenant_db.close()


@router.get("/{org_code}/records/{record_id}", summary="评估记录详情")
def get_record_detail(org_code: str, record_id: int,
                      master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        record = tenant_db.query(AssessmentRecord).filter(AssessmentRecord.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")
        asset = tenant_db.query(Asset).filter(Asset.id == record.asset_id).first()
        room = tenant_db.query(Room).filter(Room.id == asset.room_id).first() if asset else None

        answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == record_id).all()
        answers_list = []
        dim_scores_map = {}
        for a in answers:
            item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == a.item_id).first()
            dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == item.dimension_id).first() if item else None
            answers_list.append({
                "item_id": a.item_id, "question": item.question if item else "",
                "score": a.score, "effective_score": a.effective_score,
                "dimension_name": dim.name if dim else "", "dimension_category": dim.category if dim else "",
            })
            if dim:
                if dim.id not in dim_scores_map:
                    dim_scores_map[dim.id] = {"name": dim.name, "code": dim.code, "category": dim.category,
                                              "total": 0, "max_possible": 0, "count": 0}
                dim_scores_map[dim.id]["total"] += a.effective_score
                dim_scores_map[dim.id]["max_possible"] += (item.score_max if item else 5)
                dim_scores_map[dim.id]["count"] += 1

        dim_scores = []
        for did, ds in dim_scores_map.items():
            if ds["max_possible"] > 0:
                raw_ratio = ds["total"] / ds["max_possible"]
                # 与 _calculate_scores 保持一致：风险维度翻转方向
                if ds["category"] == "risk":
                    normalized = round((1 - raw_ratio) * 100, 1)
                else:
                    normalized = round(raw_ratio * 100, 1)
            else:
                normalized = 0
            dim_scores.append({"dimension_name": ds["name"], "dimension_code": ds["code"],
                               "category": ds["category"], "score": normalized})

        return {
            "record": {
                "id": record.id, "asset_id": record.asset_id,
                "asset_name": asset.name if asset else None,
                "room_number": (room.name or room.number) if room else None,
                "assessor_name": record.assessor_name, "assessor_role": record.assessor_role,
                "assessment_type": record.assessment_type,
                "risk_total_score": record.risk_total_score, "protective_total_score": record.protective_total_score,
                "composite_score": record.composite_score, "auto_risk_level": record.auto_risk_level,
                "notes": record.notes, "created_at": record.created_at.isoformat() if record.created_at else None,
                "total_items": record.total_items, "answered_count": record.answered_count,
            },
            "answers": answers_list,
            "dimension_scores": dim_scores,
        }
    finally:
        tenant_db.close()


@router.get("/{org_code}/students/{asset_id}/growth-archive", summary="学生成长档案")
def get_growth_archive(org_code: str, asset_id: int,
                       master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        room = tenant_db.query(Room).filter(Room.id == asset.room_id).first()
        area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()

        student_info = {
            "id": asset.id, "name": asset.name, "asset_code": asset.asset_code,
            "room_number": room.number if room else None, "room_name": room.name if room else None,
            "area_name": area.name if area else None,
            "current_risk_level": profile.current_risk_level if profile else "unknown",
            "is_manually_adjusted": profile.is_manually_adjusted if profile else 0,
            "assessment_count": profile.assessment_count if profile else 0,
            "warning_dimensions": json.loads(profile.warning_dimensions) if profile and profile.warning_dimensions else [],
        }

        # 嵌入学生基本档案信息
        stu_profile = tenant_db.query(StudentProfile).filter(StudentProfile.asset_id == asset_id).first()
        if stu_profile:
            from datetime import date as _date
            def _calc_age(bd):
                if not bd:
                    return None
                today = _date.today()
                age = today.year - bd.year
                if (today.month, today.day) < (bd.month, bd.day):
                    age -= 1
                return age
            student_info["profile"] = {
                "gender": stu_profile.gender,
                "birth_date": stu_profile.birth_date.isoformat() if stu_profile.birth_date else None,
                "age": _calc_age(stu_profile.birth_date),
                "height": stu_profile.height,
                "hobbies": stu_profile.hobbies,
                "grade": stu_profile.grade,
                "school_name": stu_profile.school_name,
                "is_enrolled": stu_profile.is_enrolled,
                "residence": stu_profile.residence,
                "contact_info": stu_profile.contact_info,
                "family_members": stu_profile.family_members,
                "personality": stu_profile.personality,
                "first_aid_date": stu_profile.first_aid_date.isoformat() if stu_profile.first_aid_date else None,
                "aid_years": stu_profile.aid_years,
                "aid_status": stu_profile.aid_status,
            }
        else:
            student_info["profile"] = None
        student_info["family_background_count"] = tenant_db.query(FamilyBackground).filter(
            FamilyBackground.asset_id == asset_id
        ).count()

        records = tenant_db.query(AssessmentRecord).filter(
            AssessmentRecord.asset_id == asset_id, AssessmentRecord.is_active == 1
        ).order_by(AssessmentRecord.created_at.desc()).all()

        history = []
        for r in records:
            # 获取每条记录的维度得分
            answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == r.id).all()
            dim_scores = {}
            for a in answers:
                item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == a.item_id).first()
                if not item:
                    continue
                dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == item.dimension_id).first()
                if not dim:
                    continue
                if dim.code not in dim_scores:
                    dim_scores[dim.code] = {"name": dim.name, "category": dim.category, "total": 0, "max": 0}
                dim_scores[dim.code]["total"] += a.effective_score
                dim_scores[dim.code]["max"] += item.score_max

            dim_list = {}
            for k, v in dim_scores.items():
                if v["max"] <= 0:
                    dim_list[k] = 0
                elif v["category"] == "risk":
                    dim_list[k] = round((1 - v["total"] / v["max"]) * 100, 1)
                else:
                    dim_list[k] = round(v["total"] / v["max"] * 100, 1)
            history.append({
                "id": r.id, "assessor_name": r.assessor_name, "assessor_role": r.assessor_role,
                "assessment_type": r.assessment_type,
                "risk_total_score": r.risk_total_score, "protective_total_score": r.protective_total_score,
                "composite_score": r.composite_score, "auto_risk_level": r.auto_risk_level,
                "dimension_scores": dim_list,
                "total_items": r.total_items, "answered_count": r.answered_count,
                "ai_suggestion": r.ai_suggestion or "",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })

        adjustments = tenant_db.query(RiskLevelAdjustment).filter(
            RiskLevelAdjustment.asset_id == asset_id
        ).order_by(RiskLevelAdjustment.created_at.desc()).all()
        adj_list = [{
            "adjusted_by": a.adjusted_by, "old_level": a.old_level, "new_level": a.new_level,
            "reason": a.reason, "created_at": a.created_at.isoformat() if a.created_at else None,
        } for a in adjustments]

        return {"student_info": student_info, "assessment_history": history, "adjustments": adj_list}
    finally:
        tenant_db.close()


@router.get("/{org_code}/students/{asset_id}/adjustment-context", summary="风险等级调整决策辅助")
def get_adjustment_context(org_code: str, asset_id: int,
                           master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    """提供调整风险等级时所需的决策上下文：最新评分、趋势、家访记录、AI建议"""
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="该学生尚无评估记录")

        # 最新评估记录及其维度得分
        latest_record = tenant_db.query(AssessmentRecord).filter(
            AssessmentRecord.asset_id == asset_id, AssessmentRecord.is_active == 1
        ).order_by(AssessmentRecord.created_at.desc()).first()

        latest_scores = {}
        if latest_record:
            answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == latest_record.id).all()
            dim_raw = {}
            for a in answers:
                item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == a.item_id).first()
                if not item:
                    continue
                dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == item.dimension_id).first()
                if not dim:
                    continue
                if dim.code not in dim_raw:
                    dim_raw[dim.code] = {"name": dim.name, "category": dim.category, "total": 0, "max": 0}
                dim_raw[dim.code]["total"] += a.effective_score
                dim_raw[dim.code]["max"] += item.score_max
            latest_scores = {}
            for k, v in dim_raw.items():
                if v["max"] <= 0:
                    sc = 0
                elif v["category"] == "risk":
                    sc = round((1 - v["total"] / v["max"]) * 100, 1)
                else:
                    sc = round(v["total"] / v["max"] * 100, 1)
                latest_scores[k] = {"name": v["name"], "category": v["category"], "score": sc}

        # 最近3次综合分趋势
        recent_records = tenant_db.query(AssessmentRecord).filter(
            AssessmentRecord.asset_id == asset_id, AssessmentRecord.is_active == 1
        ).order_by(AssessmentRecord.created_at.desc()).limit(3).all()
        score_trend = [{"composite": r.composite_score, "risk_level": r.auto_risk_level, "date": r.created_at.isoformat() if r.created_at else None} for r in recent_records]

        # 最新家访记录摘要
        family_bg = tenant_db.query(FamilyBackground).filter(FamilyBackground.asset_id == asset_id).order_by(FamilyBackground.created_at.desc()).first()
        family_summary = {}
        if family_bg:
            for fld in ("family_structure", "economic_status", "main_difficulties", "caregiver", "health_issues", "emergencies"):
                v = getattr(family_bg, fld, None)
                if v:
                    family_summary[fld] = v

        return {
            "current_level": profile.current_risk_level,
            "is_manually_adjusted": profile.is_manually_adjusted,
            "auto_level": latest_record.auto_risk_level if latest_record else None,
            "composite_score": profile.latest_composite_score,
            "warning_dimensions": json.loads(profile.warning_dimensions) if profile.warning_dimensions else [],
            "latest_dimension_scores": latest_scores,
            "score_trend": score_trend,
            "family_summary": family_summary,
            "latest_ai_suggestion": latest_record.ai_suggestion if latest_record else "",
            "assessment_count": profile.assessment_count,
        }
    finally:
        tenant_db.close()


@router.put("/{org_code}/students/{asset_id}/risk-level", summary="手动调整风险等级")
def adjust_risk_level(org_code: str, asset_id: int, req: RiskLevelAdjust, request: Request,
                      master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    if req.new_level not in ("low", "medium", "high", "critical"):
        raise HTTPException(status_code=400, detail="无效的风险等级")
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
        if not profile:
            raise HTTPException(status_code=404, detail="该学生尚无评估记录")

        old_level = profile.current_risk_level
        adj = RiskLevelAdjustment(
            asset_id=asset_id, adjusted_by=admin.get("username", ""),
            old_level=old_level, new_level=req.new_level, reason=req.reason
        )
        tenant_db.add(adj)
        profile.current_risk_level = req.new_level
        profile.is_manually_adjusted = 1
        tenant_db.commit()
        write_audit(org_code, admin.get("username", ""), "调整风险等级",
                    f"学生ID:{asset_id} {old_level}->{req.new_level} 理由:{req.reason[:50]}", get_client_ip(request))
        return {"message": "调整成功", "old_level": old_level, "new_level": req.new_level}
    finally:
        tenant_db.close()


@router.get("/{org_code}/risk-dashboard", summary="风险预警仪表盘")
def risk_dashboard(org_code: str, area_id: Optional[int] = None,
                   master_db: Session = Depends(get_master_db), admin=Depends(get_current_admin)):
    org, tenant_db = _get_org_and_db(org_code, master_db, admin)
    try:
        # 只统计有评估记录的活跃学生
        profiles = tenant_db.query(StudentRiskProfile).all()
        active_asset_ids = set(
            a.id for a in tenant_db.query(Asset.id).filter(Asset.is_active == 1, Asset.status == "approved").all()
        )

        counts = {"low": 0, "medium": 0, "high": 0, "critical": 0, "unknown": 0}
        high_risk = []
        for p in profiles:
            if p.asset_id not in active_asset_ids:
                continue
            level = p.current_risk_level or "unknown"
            counts[level] = counts.get(level, 0) + 1
            if level in ("high", "critical"):
                asset = tenant_db.query(Asset).filter(Asset.id == p.asset_id).first()
                room = tenant_db.query(Room).filter(Room.id == asset.room_id).first() if asset else None
                area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
                if area_id and area and area.id != area_id:
                    continue
                high_risk.append({
                    "asset_id": p.asset_id, "name": asset.name if asset else "",
                    "room_name": (room.name or room.number) if room else "", "area_name": area.name if area else "",
                    "risk_level": level, "composite_score": p.latest_composite_score,
                    "assessment_count": p.assessment_count,
                    "last_assessed_at": p.last_assessed_at.isoformat() if p.last_assessed_at else None,
                })

        # 未评估的活跃学生计入 unknown
        assessed_ids = set(p.asset_id for p in profiles)
        unassessed = len(active_asset_ids - assessed_ids)
        counts["unknown"] += unassessed

        high_risk.sort(key=lambda x: x.get("composite_score") or 0, reverse=True)

        # 趋势预警学生：有 warning_dimensions 的活跃学生
        warning_students = []
        for p in profiles:
            if p.asset_id not in active_asset_ids:
                continue
            if not p.warning_dimensions:
                continue
            try:
                dims = json.loads(p.warning_dimensions)
            except (json.JSONDecodeError, TypeError):
                continue
            if not dims:
                continue
            asset = tenant_db.query(Asset).filter(Asset.id == p.asset_id).first()
            room = tenant_db.query(Room).filter(Room.id == asset.room_id).first() if asset else None
            area = tenant_db.query(Area).filter(Area.id == room.area_id).first() if room else None
            if area_id and area and area.id != area_id:
                continue
            warning_students.append({
                "asset_id": p.asset_id, "name": asset.name if asset else "",
                "room_name": (room.name or room.number) if room else "", "area_name": area.name if area else "",
                "risk_level": p.current_risk_level or "unknown",
                "warning_dimensions": dims,
                "composite_score": p.latest_composite_score,
                "last_assessed_at": p.last_assessed_at.isoformat() if p.last_assessed_at else None,
            })

        return {
            "low_count": counts["low"], "medium_count": counts["medium"],
            "high_count": counts["high"], "critical_count": counts["critical"],
            "unknown_count": counts["unknown"], "high_risk_students": high_risk[:50],
            "warning_students": warning_students,
        }
    finally:
        tenant_db.close()


# ===== 移动端 API =====

@router.get("/{org_code}/mobile/items", summary="移动端获取评估题目")
def mobile_list_items(org_code: str, source: Optional[str] = None, master_db: Session = Depends(get_master_db)):
    """不需要管理员认证，但需要有效的org_code。
    source 可选值: observer / interactive / 不传则返回全部。
    """
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在")
    from app.database import get_tenant_session
    tenant_db = get_tenant_session(org.db_name)()
    try:
        dims = tenant_db.query(AssessmentDimension).filter(
            AssessmentDimension.status == 1
        ).order_by(AssessmentDimension.category, AssessmentDimension.sort_order).all()

        result = []
        for d in dims:
            q = tenant_db.query(AssessmentItem).filter(
                AssessmentItem.dimension_id == d.id, AssessmentItem.status == 1
            )
            if source in ("observer", "interactive"):
                q = q.filter(AssessmentItem.source == source)
            items = q.order_by(AssessmentItem.sort_order).all()
            if not items:
                continue  # 按 source 过滤后无题目的维度不返回
            result.append({
                "dimension_id": d.id, "dimension_name": d.name, "dimension_code": d.code,
                "category": d.category, "description": d.description,
                "items": [{
                    "id": i.id, "question": i.question, "description": i.description,
                    "score_min": i.score_min, "score_max": i.score_max,
                    "score_labels": json.loads(i.score_labels) if i.score_labels else None,
                    "is_reverse": i.is_reverse, "source": i.source or "observer",
                    "is_core": i.is_core or 0,
                } for i in items],
            })
        return result
    finally:
        tenant_db.close()


@router.post("/{org_code}/mobile/records", summary="移动端提交评估")
def mobile_submit_assessment(org_code: str, req: AssessmentSubmit, request: Request,
                             master_db: Session = Depends(get_master_db)):
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在")
    from app.database import get_tenant_session
    tenant_db = get_tenant_session(org.db_name)()
    try:
        asset = tenant_db.query(Asset).filter(Asset.id == req.asset_id, Asset.is_active == 1).first()
        if not asset:
            raise HTTPException(status_code=404, detail="学生不存在")
        if not req.answers:
            raise HTTPException(status_code=400, detail="答题数据不能为空")

        answers_data = [{"item_id": a.item_id, "score": a.score} for a in req.answers]

        # 核心题阈值检查
        answered_item_ids = {a.item_id for a in req.answers}
        core_items = tenant_db.query(AssessmentItem.id).filter(
            AssessmentItem.is_core == 1, AssessmentItem.status == 1
        ).all()
        core_item_ids = {r[0] for r in core_items}
        core_answered = len(answered_item_ids & core_item_ids)
        core_total = len(core_item_ids)
        is_score_valid = core_total > 0 and core_answered >= core_total

        risk_score, prot_score, composite, risk_level, dim_scores, eff_scores = _calculate_scores(answers_data, tenant_db)

        # 核心题未答完 -> 标记 insufficient
        effective_risk_level = risk_level if is_score_valid else "insufficient"
        completion_mode = getattr(req, 'completion_mode', None) or ("core_only" if len(req.answers) <= core_total else "full")

        record = AssessmentRecord(
            asset_id=req.asset_id, task_id=req.task_id,
            assessor_name=req.assessor_name, assessor_role="employee",
            assessment_type=req.assessment_type,
            risk_total_score=risk_score, protective_total_score=prot_score,
            composite_score=composite, auto_risk_level=effective_risk_level,
            notes=req.notes, total_items=req.total_items,
            answered_count=len(req.answers), completion_mode=completion_mode,
            is_active=1,
        )
        tenant_db.add(record)
        tenant_db.flush()

        for ans in req.answers:
            answer = AssessmentAnswer(
                record_id=record.id, item_id=ans.item_id,
                score=ans.score, effective_score=eff_scores.get(ans.item_id, float(ans.score))
            )
            tenant_db.add(answer)

        # 仅在分数有效时更新风险画像
        if is_score_valid:
            _update_risk_profile(tenant_db, req.asset_id, record)
        tenant_db.commit()

        # AI 干预建议（仅分数有效时生成）
        ai_suggestion = ""
        if is_score_valid:
            try:
                scores_info = {"risk_level": effective_risk_level, "composite": composite, "risk_score": risk_score, "protective_score": prot_score, "dimensions": {ds["dimension_code"]: ds["score"] for ds in dim_scores}}
                family_bg = tenant_db.query(FamilyBackground).filter(FamilyBackground.asset_id == req.asset_id).order_by(FamilyBackground.created_at.desc()).first()
                family_info = {}
                if family_bg:
                    for fld in ("cat_family_living", "cat_economy", "cat_health_safety", "cat_education_support",
                                "family_structure", "economic_status", "main_difficulties", "caregiver", "health_issues", "emergencies", "housing", "parents_occupation"):
                        v = getattr(family_bg, fld, None)
                        if v:
                            family_info[fld] = v
                rp = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == req.asset_id).first()
                history_info = {"assessment_count": rp.assessment_count if rp else 1, "warning_dimensions": json.loads(rp.warning_dimensions) if rp and rp.warning_dimensions else []}
                ai_suggestion = generate_intervention_suggestion(scores_info, family_info, history_info)
                if ai_suggestion:
                    record.ai_suggestion = ai_suggestion
                    tenant_db.commit()
            except Exception:
                logger.warning("移动端AI建议生成失败", exc_info=True)

        write_audit(org_code, req.assessor_name, "移动端提交评估",
                    f"学生ID:{req.asset_id} 风险等级:{effective_risk_level} 模式:{completion_mode}", get_client_ip(request))
        return {"record_id": record.id, "risk_level": effective_risk_level, "composite_score": composite,
                "risk_score": risk_score, "protective_score": prot_score, "dimension_scores": dim_scores,
                "ai_suggestion": ai_suggestion, "is_score_valid": is_score_valid,
                "core_answered": core_answered, "core_total": core_total,
                "completion_mode": completion_mode}
    finally:
        tenant_db.close()


@router.get("/{org_code}/mobile/students/{asset_id}/summary", summary="学生最新评估摘要")
def mobile_student_summary(org_code: str, asset_id: int, master_db: Session = Depends(get_master_db)):
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在")
    from app.database import get_tenant_session
    tenant_db = get_tenant_session(org.db_name)()
    try:
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
        if not profile:
            return {"has_assessment": False}
        return {
            "has_assessment": True,
            "current_risk_level": profile.current_risk_level,
            "latest_risk_score": profile.latest_risk_score,
            "latest_protective_score": profile.latest_protective_score,
            "latest_composite_score": profile.latest_composite_score,
            "assessment_count": profile.assessment_count,
            "last_assessed_at": profile.last_assessed_at.isoformat() if profile.last_assessed_at else None,
        }
    finally:
        tenant_db.close()


@router.get("/{org_code}/mobile/students/{asset_id}/growth-summary", summary="移动端学生成长档案摘要")
def mobile_growth_summary(org_code: str, asset_id: int, master_db: Session = Depends(get_master_db)):
    """无需管理员认证，返回近3期评估摘要 + 趋势 + 维度得分，供扫码快速查看。"""
    org = master_db.query(Organization).filter(Organization.code == org_code, Organization.status == 1).first()
    if not org:
        raise HTTPException(status_code=404, detail="单位不存在")
    from app.database import get_tenant_session
    tenant_db = get_tenant_session(org.db_name)()
    try:
        profile = tenant_db.query(StudentRiskProfile).filter(StudentRiskProfile.asset_id == asset_id).first()
        has_stu_profile = tenant_db.query(StudentProfile).filter(StudentProfile.asset_id == asset_id).first() is not None
        if not profile:
            return {"has_assessment": False, "has_profile": has_stu_profile}

        # 最近3条有效评估记录
        records = tenant_db.query(AssessmentRecord).filter(
            AssessmentRecord.asset_id == asset_id, AssessmentRecord.is_active == 1
        ).order_by(AssessmentRecord.created_at.desc()).limit(3).all()

        # 查询所有启用维度的元信息
        dims = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.status == 1).all()
        dimension_meta = {d.code: {"name": d.name, "category": d.category} for d in dims}

        recent = []
        for r in records:
            # 计算维度归一化得分（风险维度翻转：高分=安全）
            answers = tenant_db.query(AssessmentAnswer).filter(AssessmentAnswer.record_id == r.id).all()
            dim_scores_raw = {}
            for a in answers:
                item = tenant_db.query(AssessmentItem).filter(AssessmentItem.id == a.item_id).first()
                if not item:
                    continue
                dim = tenant_db.query(AssessmentDimension).filter(AssessmentDimension.id == item.dimension_id).first()
                if not dim:
                    continue
                if dim.code not in dim_scores_raw:
                    dim_scores_raw[dim.code] = {"category": dim.category, "total": 0, "max": 0}
                dim_scores_raw[dim.code]["total"] += a.effective_score
                dim_scores_raw[dim.code]["max"] += item.score_max

            dim_scores = {}
            for k, v in dim_scores_raw.items():
                if v["max"] <= 0:
                    dim_scores[k] = 0
                elif v["category"] == "risk":
                    dim_scores[k] = round((1 - v["total"] / v["max"]) * 100, 1)
                else:
                    dim_scores[k] = round(v["total"] / v["max"] * 100, 1)

            recent.append({
                "assessment_type": r.assessment_type,
                "assessor_name": r.assessor_name,
                "risk_total_score": r.risk_total_score,
                "protective_total_score": r.protective_total_score,
                "composite_score": r.composite_score,
                "auto_risk_level": r.auto_risk_level,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "dimension_scores": dim_scores,
            })

        # 计算趋势（比较最近两条记录）
        def _trend(newer, older):
            if newer is None or older is None:
                return "stable"
            diff = (newer or 0) - (older or 0)
            if abs(diff) < 2:
                return "stable"
            return "up" if diff > 0 else "down"

        if len(recent) >= 2:
            n, o = recent[0], recent[1]
            score_trends = {
                "risk": _trend(n["risk_total_score"], o["risk_total_score"]),
                "protective": _trend(n["protective_total_score"], o["protective_total_score"]),
                "composite": _trend(n["composite_score"], o["composite_score"]),
            }
        else:
            score_trends = {"risk": "stable", "protective": "stable", "composite": "stable"}

        return {
            "has_assessment": True,
            "has_profile": has_stu_profile,
            "current_risk_level": profile.current_risk_level,
            "is_manually_adjusted": profile.is_manually_adjusted,
            "assessment_count": profile.assessment_count,
            "last_assessed_at": profile.last_assessed_at.isoformat() if profile.last_assessed_at else None,
            "recent_assessments": recent,
            "score_trends": score_trends,
            "dimension_meta": dimension_meta,
        }
    finally:
        tenant_db.close()