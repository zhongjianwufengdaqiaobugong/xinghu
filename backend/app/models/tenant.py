from sqlalchemy import Column, Integer, String, DateTime, Date, Text, Float, ForeignKey, func, UniqueConstraint
from app.database import TenantBase

class Admin(TenantBase):
    """Tenant admin"""
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    real_name = Column(String(50), comment="真实姓名")
    role = Column(String(20), default="admin", comment="admin/reviewer")
    status = Column(Integer, default=1, comment="1启用 0禁用")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Area(TenantBase):
    """Service Team (服务队)"""
    __tablename__ = "areas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="服务队名称")
    sort_order = Column(Integer, default=0, comment="排序")
    status = Column(Integer, default=1, comment="1启用 0禁用")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Room(TenantBase):
    """Group (小组)"""
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    area_id = Column(Integer, ForeignKey("areas.id"), nullable=False, comment="所属服务队")
    number = Column(String(50), nullable=False, comment="小组编号")
    name = Column(String(100), comment="小组名称")
    floor = Column(Integer, comment="年级")
    sort_order = Column(Integer, default=0)
    status = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Employee(TenantBase):
    """Lion member assigned to a service team"""
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False, comment="狮友姓名")
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, comment="所属小组")
    status = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class AssetCategory(TenantBase):
    """Asset category (predefined + custom)"""
    __tablename__ = "asset_categories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="类别名称 如:小学低年级")
    code_prefix = Column(String(10), nullable=False, comment="编号前缀 如:PC")
    parent_id = Column(Integer, comment="父类别ID，NULL表示一级类别")
    is_predefined = Column(Integer, default=1, comment="1预设 0自定义")
    sort_order = Column(Integer, default=0)
    status = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())

class Task(TenantBase):
    """Task: first-time registration or periodic inventory"""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), nullable=False, comment="任务标题")
    task_type = Column(String(20), nullable=False, comment="register(首次建档) / inventory(家访)")
    public_password = Column(String(100), nullable=False, comment="公共密码")
    need_review = Column(Integer, default=0, comment="是否需要复核: 0不需要 1需要")
    reviewer_id = Column(Integer, comment="复核人ID(狮友ID)")
    status = Column(String(20), default="active", comment="active/completed/cancelled")
    qr_code_path = Column(String(500), comment="任务二维码路径")
    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime, comment="完成时间")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Asset(TenantBase):
    """Registered fixed asset
    【铁律】绝对不能物理删除(DELETE)资产记录，只能软删除(is_active=0)。
    二维码中编码了 asset_id，物理删除会导致已贴好的二维码永久失效。
    """
    __tablename__ = "assets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, comment="来源任务ID")
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False, comment="所在小组")
    category_id = Column(Integer, ForeignKey("asset_categories.id"), nullable=False, comment="学生类别")
    asset_code = Column(String(50), unique=True, comment="资产编号 如:PC-001")
    name = Column(String(200), nullable=False, comment="资产名称")
    custom_name = Column(String(200), comment="自定义名称(当类别列表无合适选项时)")
    photo_path = Column(String(500), comment="建档照片路径")
    qr_code_path = Column(String(500), comment="二维码图片路径")
    registered_by = Column(String(50), comment="建档人(狮友姓名)")
    used_by = Column(String(50), comment="监护人")
    status = Column(String(20), default="pending", comment="pending/reviewed/approved/rejected")
    review_status = Column(String(20), comment="复核状态: pending/approved/rejected")
    reviewer_name = Column(String(50), comment="复核人")
    review_comment = Column(Text, comment="复核意见")
    reviewed_at = Column(DateTime)
    approved_by = Column(String(50), comment="审核人(管理员)")
    approved_at = Column(DateTime)
    is_active = Column(Integer, default=1, comment="1在用 0已变更/移除")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class InventoryRecord(TenantBase):
    """Inventory check record"""
    __tablename__ = "inventory_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, comment="家访任务ID")
    asset_id = Column(Integer, ForeignKey("assets.id"), comment="资产ID(缺失/已有资产)")
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False)
    employee_name = Column(String(50), nullable=False, comment="家访人")
    photo_path = Column(String(500), comment="本次拍照路径(孩子近照)")
    photo_env_path = Column(String(500), comment="家庭环境照片路径")
    status = Column(String(20), default="confirmed", comment="confirmed/missing/new_found")
    new_asset_name = Column(String(200), comment="新发现学生姓名(status=new_found时)")
    new_asset_category = Column(String(100), comment="新发现学生类别")
    review_status = Column(String(20), comment="复核状态")
    review_comment = Column(String(500), comment="复核备注")
    reviewer_name = Column(String(50), comment="复核人")
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class TaskRoomStatus(TenantBase):
    """Room completion status for tasks"""
    __tablename__ = "task_room_status"
    __table_args__ = (
        UniqueConstraint('task_id', 'room_id', name='uq_task_room'),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    room_id = Column(Integer, nullable=False)
    status = Column(String(20), default="completed", comment="completed/inventoried(待复核)/rejected(驳回)")
    completed_by = Column(String(50))
    reviewed_by = Column(String(50), comment="复核人姓名")
    reviewed_at = Column(DateTime, comment="复核完成时间")
    reject_reason = Column(String(500), comment="驳回原因")
    created_at = Column(DateTime, server_default=func.now())

class AssetDisposal(TenantBase):
    """学生变更记录（毕业/转出/退出等）
    【铁律】变更后学生设 is_active=0，但记录永久保留，二维码不失效。
    """
    __tablename__ = "asset_disposals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, comment="学生ID")
    disposal_type = Column(String(20), nullable=False, comment="变更类型: scrap(毕业)/sale(转出)/transfer(退出)/donate(其他)")
    reason = Column(String(500), comment="变更原因")
    disposed_by = Column(String(50), nullable=False, comment="操作人")
    asset_code = Column(String(50), comment="学生编号(冗余存储)")
    asset_name = Column(String(200), comment="学生名称(冗余存储)")
    category_name = Column(String(100), comment="类别(冗余存储)")
    room_number = Column(String(50), comment="原小组(冗余存储)")
    area_name = Column(String(100), comment="原服务队(冗余存储)")
    registered_by = Column(String(50), comment="原负责人(冗余存储)")
    created_at = Column(DateTime, server_default=func.now())

# ===== 评估系统 (风险与韧性因素) =====

class AssessmentDimension(TenantBase):
    """评估维度 (风险因素/韧性因素)"""
    __tablename__ = "assessment_dimensions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="维度名称")
    code = Column(String(50), unique=True, nullable=False, comment="维度代码")
    category = Column(String(20), nullable=False, comment="risk=风险因素 / protective=韧性因素")
    description = Column(Text, comment="维度说明")
    weight = Column(Float, default=1.0, comment="评分权重")
    is_predefined = Column(Integer, default=1, comment="1=系统预设 0=自定义")
    sort_order = Column(Integer, default=0)
    status = Column(Integer, default=1, comment="1启用 0禁用")
    created_at = Column(DateTime, server_default=func.now())

class AssessmentItem(TenantBase):
    """评估题目"""
    __tablename__ = "assessment_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    dimension_id = Column(Integer, ForeignKey("assessment_dimensions.id"), nullable=False, comment="所属维度")
    question = Column(String(500), nullable=False, comment="题目内容")
    description = Column(String(500), comment="指导语")
    score_min = Column(Integer, default=1, comment="最低分")
    score_max = Column(Integer, default=5, comment="最高分")
    score_labels = Column(String(500), comment="评分标签JSON")
    is_reverse = Column(Integer, default=0, comment="1=反向计分")
    source = Column(String(20), default="observer", comment="observer=评估人观察 interactive=孩子互动")
    is_core = Column(Integer, default=0, comment="1=核心必做题 0=扩展题")
    is_predefined = Column(Integer, default=1, comment="1=系统预设 0=自定义")
    sort_order = Column(Integer, default=0)
    status = Column(Integer, default=1, comment="1启用 0禁用")
    created_at = Column(DateTime, server_default=func.now())

class AssessmentRecord(TenantBase):
    """评估记录（一次完整评估）"""
    __tablename__ = "assessment_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, comment="学生ID")
    task_id = Column(Integer, ForeignKey("tasks.id"), comment="关联家访任务ID，独立评估时为NULL")
    assessor_name = Column(String(50), nullable=False, comment="评估人")
    assessor_role = Column(String(20), default="employee", comment="employee=狮友 / admin=管理员")
    assessment_type = Column(String(20), nullable=False, comment="home_visit=家访中 / standalone=独立评估")
    risk_total_score = Column(Float, comment="风险因素总分")
    protective_total_score = Column(Float, comment="韧性因素总分")
    composite_score = Column(Float, comment="综合得分")
    auto_risk_level = Column(String(20), comment="自动判定等级: low/medium/high/critical")
    notes = Column(Text, comment="评估备注")
    ai_suggestion = Column(Text, comment="AI生成的干预建议")
    total_items = Column(Integer, comment="该次评估总题目数")
    answered_count = Column(Integer, comment="实际回答题数")
    completion_mode = Column(String(20), default="full", comment="core_only=仅核心题 / full=完整评估")
    is_active = Column(Integer, default=1, comment="1有效 0作废")
    created_at = Column(DateTime, server_default=func.now())

class AssessmentAnswer(TenantBase):
    """评估答题明细"""
    __tablename__ = "assessment_answers"
    __table_args__ = (
        UniqueConstraint('record_id', 'item_id', name='uq_record_item'),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(Integer, ForeignKey("assessment_records.id"), nullable=False, comment="评估记录ID")
    item_id = Column(Integer, ForeignKey("assessment_items.id"), nullable=False, comment="题目ID")
    score = Column(Integer, nullable=False, comment="原始评分")
    effective_score = Column(Float, nullable=False, comment="有效得分（考虑反向计分后）")
    created_at = Column(DateTime, server_default=func.now())

class StudentRiskProfile(TenantBase):
    """学生风险画像汇总（每个学生一条，随评估更新）"""
    __tablename__ = "student_risk_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), unique=True, nullable=False, comment="学生ID")
    current_risk_level = Column(String(20), default="unknown", comment="当前风险等级")
    is_manually_adjusted = Column(Integer, default=0, comment="是否手动调整过")
    latest_risk_score = Column(Float, comment="最新风险总分")
    latest_protective_score = Column(Float, comment="最新韧性总分")
    latest_composite_score = Column(Float, comment="最新综合得分")
    latest_record_id = Column(Integer, ForeignKey("assessment_records.id"), comment="最新评估记录ID")
    assessment_count = Column(Integer, default=0, comment="累计评估次数")
    last_assessed_at = Column(DateTime, comment="最近评估时间")
    warning_dimensions = Column(Text, comment="预警维度JSON数组")
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class RiskLevelAdjustment(TenantBase):
    """风险等级手动调整记录（审计用）"""
    __tablename__ = "risk_level_adjustments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, comment="学生ID")
    adjusted_by = Column(String(50), nullable=False, comment="调整人(管理员)")
    old_level = Column(String(20), nullable=False, comment="调整前等级")
    new_level = Column(String(20), nullable=False, comment="调整后等级")
    reason = Column(Text, nullable=False, comment="调整理由")
    created_at = Column(DateTime, server_default=func.now())

# ===== 学生档案扩展 =====

class StudentProfile(TenantBase):
    """学生基本档案信息（每个学生一条，与Asset 1:1）"""
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), unique=True, nullable=False, comment="学生ID")
    gender = Column(String(10), comment="性别")
    birth_date = Column(Date, comment="出生日期")
    height = Column(String(20), comment="身高")
    hobbies = Column(Text, comment="兴趣爱好")
    personality = Column(String(200), comment="性格特征")
    dream = Column(Text, comment="理想/愿望")
    health_condition = Column(Text, comment="健康状况")
    grade = Column(String(50), comment="年级")
    school_name = Column(String(200), comment="学校名称")
    is_enrolled = Column(String(20), comment="是否在读")
    favorite_subjects = Column(Text, comment="喜欢/擅长的学科")
    weak_subjects = Column(Text, comment="薄弱学科")
    academic_performance = Column(String(200), comment="学习成绩情况")
    residence = Column(String(500), comment="户籍/居住地")
    contact_info = Column(Text, comment="联系人信息(电话/微信)")
    family_members = Column(Text, comment="家庭成员构成")
    first_aid_date = Column(Date, comment="首次资助时间")
    aid_years = Column(String(20), comment="资助年限")
    aid_status = Column(String(50), comment="当前资助状态")
    special_needs = Column(Text, comment="特殊需求/备注")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class FamilyBackground(TenantBase):
    """家访记录快照（每次家访创建一条，保留历史）"""
    __tablename__ = "family_backgrounds"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, comment="学生ID")
    task_id = Column(Integer, ForeignKey("tasks.id"), comment="关联家访任务ID")
    recorder_name = Column(String(50), nullable=False, comment="记录人")
    visit_date = Column(Date, comment="家访日期")
    family_structure = Column(Text, comment="家庭结构")
    parents_occupation = Column(Text, comment="父母职业")
    economic_status = Column(Text, comment="家庭经济情况")
    main_difficulties = Column(Text, comment="主要困难")
    health_issues = Column(Text, comment="重大疾病/残障")
    emergencies = Column(Text, comment="突发变故")
    housing = Column(Text, comment="住房情况")
    caregiver = Column(Text, comment="照顾者")
    family_support = Column(Text, comment="家庭支持")
    siblings_info = Column(Text, comment="兄弟姐妹情况")
    family_education = Column(Text, comment="家庭教育水平")
    # 合并后的4大类（新版表单使用）
    cat_family_living = Column(Text, comment="家庭与生活（家庭结构/照顾者/兄弟姐妹/住房）")
    cat_economy = Column(Text, comment="经济与就业（经济情况/父母职业/主要困难）")
    cat_health_safety = Column(Text, comment="健康与安全（疾病残障/突发变故）")
    cat_education_support = Column(Text, comment="教育与支持（家庭教育/家庭支持）")
    raw_observation = Column(Text, comment="狮友现场观察原始描述")
    created_at = Column(DateTime, server_default=func.now())

class StudentPhoto(TenantBase):
    """学生成长照片（每次家访可上传，形成时间轴）"""
    __tablename__ = "student_photos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    asset_id = Column(Integer, ForeignKey("assets.id"), nullable=False, index=True, comment="学生ID")
    photo_path = Column(String(500), nullable=False, comment="照片路径")
    photo_type = Column(String(20), server_default="child", comment="照片类型: child=孩子近照 environment=居住环境")
    taken_date = Column(Date, comment="拍摄日期")
    uploader_name = Column(String(50), nullable=False, comment="上传人")
    notes = Column(Text, comment="备注")
    created_at = Column(DateTime, server_default=func.now())
