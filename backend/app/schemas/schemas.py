from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date

# ===== Auth =====
class LoginRequest(BaseModel):
    username: str
    password: str
    org_code: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    org_code: Optional[str] = None
    org_name: Optional[str] = None

class EmployeeLoginRequest(BaseModel):
    org_code: str
    room_id: Optional[int] = None
    room_number: Optional[str] = None
    room_name: Optional[str] = None
    password: str

# ===== Organization =====
class OrgCreate(BaseModel):
    name: str
    code: str
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None

class OrgResponse(BaseModel):
    id: int
    name: str
    code: str
    db_name: str
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    status: int
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

# ===== Area =====
class AreaCreate(BaseModel):
    name: str
    sort_order: Optional[int] = 0

class AreaUpdate(BaseModel):
    name: Optional[str] = None
    sort_order: Optional[int] = None

class AreaResponse(BaseModel):
    id: int
    name: str
    sort_order: int
    status: int
    room_count: Optional[int] = 0
    class Config:
        from_attributes = True

# ===== Room =====
class RoomCreate(BaseModel):
    area_id: int
    number: str
    name: Optional[str] = None
    floor: Optional[int] = None

class RoomBatchCreate(BaseModel):
    area_id: int
    floor: int
    count: int
    start_number: Optional[int] = None

class RoomUpdate(BaseModel):
    name: Optional[str] = None
    number: Optional[str] = None
    floor: Optional[int] = None

class RoomResponse(BaseModel):
    id: int
    area_id: int
    area_name: Optional[str] = None
    number: str
    name: Optional[str] = None
    floor: Optional[int] = None
    employee_count: Optional[int] = 0
    employees: Optional[List[str]] = []
    status: int
    class Config:
        from_attributes = True

# ===== Employee =====
class EmployeeCreate(BaseModel):
    name: str
    room_id: int

class EmployeeResponse(BaseModel):
    id: int
    name: str
    room_id: int
    room_number: Optional[str] = None
    room_name: Optional[str] = None
    area_name: Optional[str] = None
    status: int
    class Config:
        from_attributes = True

# ===== Asset Category =====
class CategoryCreate(BaseModel):
    name: str
    code_prefix: str
    parent_id: Optional[int] = None

class CategoryResponse(BaseModel):
    id: int
    name: str
    code_prefix: str
    parent_id: Optional[int] = None
    is_predefined: int
    sort_order: Optional[int] = None
    children: list = []
    class Config:
        from_attributes = True

# ===== Task =====
class TaskCreate(BaseModel):
    title: str
    task_type: str  # register / inventory
    public_password: str
    need_review: int = 0

class TaskResponse(BaseModel):
    id: int
    title: str
    task_type: str
    public_password: str
    need_review: int
    status: str
    qr_code_path: Optional[str] = None
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: Optional[dict] = None
    class Config:
        from_attributes = True

# ===== Asset =====
class AssetCreate(BaseModel):
    category_id: int
    name: str
    custom_name: Optional[str] = None

class AssetResponse(BaseModel):
    id: int
    task_id: int
    room_id: int
    room_number: Optional[str] = None
    room_name: Optional[str] = None
    area_name: Optional[str] = None
    category_id: int
    category_name: Optional[str] = None
    asset_code: Optional[str] = None
    name: str
    custom_name: Optional[str] = None
    photo_path: Optional[str] = None
    qr_code_path: Optional[str] = None
    registered_by: Optional[str] = None
    used_by: Optional[str] = None
    status: str
    review_status: Optional[str] = None
    is_active: int
    risk_level: Optional[str] = None
    created_at: Optional[datetime] = None
    # 新增字段
    age: Optional[int] = None
    gender: Optional[str] = None
    grade: Optional[str] = None
    latest_photo: Optional[str] = None
    key_traits: Optional[str] = None
    class Config:
        from_attributes = True

# ===== Inventory =====
class InventoryConfirm(BaseModel):
    asset_id: int
    status: str = "confirmed"  # confirmed / missing
    new_asset_name: Optional[str] = None
    new_asset_category: Optional[str] = None

class InventoryRecordResponse(BaseModel):
    id: int
    task_id: int
    asset_id: Optional[int] = None
    room_id: int
    room_number: Optional[str] = None
    employee_name: str
    photo_path: Optional[str] = None
    original_photo: Optional[str] = None
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    status: str
    new_asset_name: Optional[str] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

# ===== Dashboard =====
class DashboardStats(BaseModel):
    total_areas: int = 0
    total_rooms: int = 0
    total_employees: int = 0
    total_assets: int = 0
    active_tasks: int = 0
    pending_approvals: int = 0

class InventoryProgress(BaseModel):
    task_id: int
    task_title: str
    task_type: str = "inventory"
    total_assets: int
    confirmed_count: int
    missing_count: int
    new_found_count: int
    flagged_count: int = 0
    pending_count: int
    progress_percent: float
    need_review: int = 0
    room_details: Optional[List[dict]] = []

class RegisterProgress(BaseModel):
    task_id: int
    task_title: str
    task_type: str = "register"
    total_rooms: int
    completed_rooms: int
    in_progress_rooms: int
    pending_rooms: int
    registered_assets: int
    progress_percent: float
    need_review: int = 0
    room_details: Optional[List[dict]] = []

# ===== Assessment (评估系统) =====
class DimensionCreate(BaseModel):
    name: str
    code: str
    category: str  # risk / protective
    description: Optional[str] = None
    weight: Optional[float] = 1.0

class DimensionResponse(BaseModel):
    id: int
    name: str
    code: str
    category: str
    description: Optional[str] = None
    weight: float
    is_predefined: int
    sort_order: int
    status: int
    item_count: Optional[int] = 0
    class Config:
        from_attributes = True

class ItemCreate(BaseModel):
    dimension_id: int
    question: str
    description: Optional[str] = None
    score_min: Optional[int] = 1
    score_max: Optional[int] = 5
    score_labels: Optional[str] = None
    is_reverse: Optional[int] = 0

class ItemUpdate(BaseModel):
    question: Optional[str] = None
    description: Optional[str] = None
    score_labels: Optional[str] = None
    is_reverse: Optional[int] = None
    sort_order: Optional[int] = None
    status: Optional[int] = None

class ItemResponse(BaseModel):
    id: int
    dimension_id: int
    question: str
    description: Optional[str] = None
    score_min: int
    score_max: int
    score_labels: Optional[str] = None
    is_reverse: int
    source: Optional[str] = "observer"
    is_core: Optional[int] = 0
    is_predefined: int
    sort_order: int
    status: int
    class Config:
        from_attributes = True

class AnswerItem(BaseModel):
    item_id: int
    score: int

class AssessmentSubmit(BaseModel):
    asset_id: int
    task_id: Optional[int] = None
    assessor_name: str
    assessment_type: str = "standalone"
    answers: List[AnswerItem]
    notes: Optional[str] = None
    total_items: Optional[int] = None

class AssessmentRecordResponse(BaseModel):
    id: int
    asset_id: int
    asset_name: Optional[str] = None
    room_number: Optional[str] = None
    assessor_name: str
    assessor_role: str
    assessment_type: str
    risk_total_score: Optional[float] = None
    protective_total_score: Optional[float] = None
    composite_score: Optional[float] = None
    auto_risk_level: Optional[str] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class AssessmentDetailResponse(BaseModel):
    record: AssessmentRecordResponse
    answers: List[dict] = []
    dimension_scores: List[dict] = []

class RiskProfileResponse(BaseModel):
    asset_id: int
    asset_name: Optional[str] = None
    room_number: Optional[str] = None
    current_risk_level: str
    is_manually_adjusted: int
    latest_risk_score: Optional[float] = None
    latest_protective_score: Optional[float] = None
    latest_composite_score: Optional[float] = None
    assessment_count: int
    last_assessed_at: Optional[datetime] = None

class RiskLevelAdjust(BaseModel):
    new_level: str
    reason: str

class RiskDashboardResponse(BaseModel):
    low_count: int = 0
    medium_count: int = 0
    high_count: int = 0
    critical_count: int = 0
    unknown_count: int = 0
    high_risk_students: List[dict] = []

class GrowthArchiveResponse(BaseModel):
    student_info: dict
    assessment_history: List[dict] = []
    adjustments: List[dict] = []

# ===== 学生档案扩展 =====
class StudentProfileUpdate(BaseModel):
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    height: Optional[str] = None
    hobbies: Optional[str] = None
    personality: Optional[str] = None
    dream: Optional[str] = None
    health_condition: Optional[str] = None
    grade: Optional[str] = None
    school_name: Optional[str] = None
    is_enrolled: Optional[str] = None
    favorite_subjects: Optional[str] = None
    weak_subjects: Optional[str] = None
    academic_performance: Optional[str] = None
    residence: Optional[str] = None
    contact_info: Optional[str] = None
    family_members: Optional[str] = None
    first_aid_date: Optional[date] = None
    aid_years: Optional[str] = None
    aid_status: Optional[str] = None
    special_needs: Optional[str] = None

class StudentProfileResponse(BaseModel):
    asset_id: int
    name: Optional[str] = None
    asset_code: Optional[str] = None
    photo_path: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    age: Optional[int] = None
    height: Optional[str] = None
    hobbies: Optional[str] = None
    personality: Optional[str] = None
    dream: Optional[str] = None
    health_condition: Optional[str] = None
    grade: Optional[str] = None
    school_name: Optional[str] = None
    is_enrolled: Optional[str] = None
    favorite_subjects: Optional[str] = None
    weak_subjects: Optional[str] = None
    academic_performance: Optional[str] = None
    residence: Optional[str] = None
    contact_info: Optional[str] = None
    family_members: Optional[str] = None
    first_aid_date: Optional[date] = None
    aid_years: Optional[str] = None
    aid_status: Optional[str] = None
    special_needs: Optional[str] = None

class FamilyBackgroundCreate(BaseModel):
    recorder_name: str
    task_id: Optional[int] = None
    visit_date: Optional[date] = None
    family_structure: Optional[str] = None
    parents_occupation: Optional[str] = None
    economic_status: Optional[str] = None
    main_difficulties: Optional[str] = None
    health_issues: Optional[str] = None
    emergencies: Optional[str] = None
    housing: Optional[str] = None
    caregiver: Optional[str] = None
    family_support: Optional[str] = None
    siblings_info: Optional[str] = None
    family_education: Optional[str] = None
    cat_family_living: Optional[str] = None
    cat_economy: Optional[str] = None
    cat_health_safety: Optional[str] = None
    cat_education_support: Optional[str] = None
    raw_observation: Optional[str] = None

class FamilyBackgroundUpdate(BaseModel):
    visit_date: Optional[date] = None
    family_structure: Optional[str] = None
    parents_occupation: Optional[str] = None
    economic_status: Optional[str] = None
    main_difficulties: Optional[str] = None
    health_issues: Optional[str] = None
    emergencies: Optional[str] = None
    housing: Optional[str] = None
    caregiver: Optional[str] = None
    family_support: Optional[str] = None
    siblings_info: Optional[str] = None
    family_education: Optional[str] = None
    cat_family_living: Optional[str] = None
    cat_economy: Optional[str] = None
    cat_health_safety: Optional[str] = None
    cat_education_support: Optional[str] = None
    raw_observation: Optional[str] = None

class FamilyBackgroundResponse(BaseModel):
    id: int
    asset_id: int
    task_id: Optional[int] = None
    recorder_name: str
    visit_date: Optional[date] = None
    family_structure: Optional[str] = None
    parents_occupation: Optional[str] = None
    economic_status: Optional[str] = None
    main_difficulties: Optional[str] = None
    health_issues: Optional[str] = None
    emergencies: Optional[str] = None
    housing: Optional[str] = None
    caregiver: Optional[str] = None
    family_support: Optional[str] = None
    siblings_info: Optional[str] = None
    family_education: Optional[str] = None
    cat_family_living: Optional[str] = None
    cat_economy: Optional[str] = None
    cat_health_safety: Optional[str] = None
    cat_education_support: Optional[str] = None
    raw_observation: Optional[str] = None
    created_at: Optional[datetime] = None

# ===== 学生照片 =====
class StudentPhotoResponse(BaseModel):
    id: int
    asset_id: int
    photo_path: str
    taken_date: Optional[date] = None
    uploader_name: str
    notes: Optional[str] = None
    created_at: Optional[str] = None
