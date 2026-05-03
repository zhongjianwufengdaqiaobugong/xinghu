import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
import os
from app.config import settings
from app.database import MasterBase, master_engine
from app.rate_limit import limiter
from app.routers import admin, mobile, assessment, profile

# Disable Swagger docs in production
docs_kwargs = {} if settings.DEBUG else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="星护", description="公益儿童成长数字档案平台", version="1.0.0", **docs_kwargs)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.BASE_URL,              # https://starguard.upnow.ltd
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# Security response headers
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# Mount upload directory
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Static assets directory (CSS/JS for website)
_static_dir = Path(__file__).resolve().parent.parent / "static"

# Include routers
app.include_router(admin.router)
app.include_router(mobile.router)
app.include_router(assessment.router)
app.include_router(profile.router)


# 官网首页
@app.get("/", response_class=HTMLResponse)
async def serve_homepage():
    return HTMLResponse(content=(_static_dir / "index.html").read_text(encoding="utf-8"))


# 隐私政策页面
@app.get("/privacy", response_class=HTMLResponse)
async def serve_privacy_page():
    return HTMLResponse(content=(_static_dir / "privacy.html").read_text(encoding="utf-8"))


# 挂载静态资源（CSS/JS），放在路由之后避免冲突
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="site-static")

@app.on_event("startup")
async def startup():
    """Create master database tables on startup, and ensure tenant databases have latest schema."""
    if not settings.SECRET_KEY or len(settings.SECRET_KEY) < 16:
        raise RuntimeError("SECRET_KEY 未配置或长度不足，请在 .env 中设置至少16位的密钥")

    from sqlalchemy import text
    with master_engine.connect() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{settings.MASTER_DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
        conn.commit()
    MasterBase.metadata.create_all(bind=master_engine)

    # 为已有租户自动创建新增的表（create_all是幂等的，已存在的表不受影响）
    from app.database import TenantBase, get_tenant_engine, MasterSessionLocal
    from app.models.master import Organization
    import logging
    _logger = logging.getLogger(__name__)
    try:
        master_session = MasterSessionLocal()
        orgs = master_session.query(Organization).filter(Organization.status == 1).all()
        for org in orgs:
            try:
                tenant_engine = get_tenant_engine(org.db_name)
                TenantBase.metadata.create_all(bind=tenant_engine)
                # 为已有表补充新列（ALTER TABLE 是幂等的，列已存在时忽略错误）
                _alter_stmts = [
                    "ALTER TABLE assessment_records ADD COLUMN ai_suggestion TEXT COMMENT 'AI生成的干预建议'",
                    "ALTER TABLE student_risk_profiles ADD COLUMN warning_dimensions TEXT COMMENT '预警维度JSON数组'",
                    "ALTER TABLE assessment_items ADD COLUMN source VARCHAR(20) DEFAULT 'observer' COMMENT 'observer=评估人观察 interactive=孩子互动'",
                    # 列重命名: appearance_features → hobbies, birth_order → personality
                    "ALTER TABLE student_profiles CHANGE COLUMN appearance_features hobbies TEXT COMMENT '兴趣爱好'",
                    "ALTER TABLE student_profiles CHANGE COLUMN birth_order personality VARCHAR(200) COMMENT '性格特征'",
                    "ALTER TABLE family_backgrounds ADD COLUMN raw_observation TEXT COMMENT '狮友现场观察原始描述'",
                    "ALTER TABLE student_photos ADD COLUMN photo_type VARCHAR(20) DEFAULT 'child' COMMENT '照片类型: child=孩子近照 environment=居住环境'",
                    # 核心题 + 完成模式
                    "ALTER TABLE assessment_items ADD COLUMN is_core INTEGER DEFAULT 0 COMMENT '1=核心必做题 0=扩展题'",
                    "ALTER TABLE assessment_records ADD COLUMN completion_mode VARCHAR(20) DEFAULT 'full' COMMENT 'core_only=仅核心题 / full=完整评估'",
                    # 家访记录4大类合并字段
                    "ALTER TABLE family_backgrounds ADD COLUMN cat_family_living TEXT COMMENT '家庭与生活'",
                    "ALTER TABLE family_backgrounds ADD COLUMN cat_economy TEXT COMMENT '经济与就业'",
                    "ALTER TABLE family_backgrounds ADD COLUMN cat_health_safety TEXT COMMENT '健康与安全'",
                    "ALTER TABLE family_backgrounds ADD COLUMN cat_education_support TEXT COMMENT '教育与支持'",
                    "ALTER TABLE inventory_records ADD COLUMN photo_env_path VARCHAR(500) COMMENT '家庭环境照片路径'",
                    # 学生档案新增字段
                    "ALTER TABLE student_profiles ADD COLUMN favorite_subjects TEXT COMMENT '喜欢/擅长的学科'",
                    "ALTER TABLE student_profiles ADD COLUMN weak_subjects TEXT COMMENT '薄弱学科'",
                    "ALTER TABLE student_profiles ADD COLUMN academic_performance VARCHAR(200) COMMENT '学习成绩情况'",
                    "ALTER TABLE student_profiles ADD COLUMN dream TEXT COMMENT '理想/愿望'",
                    "ALTER TABLE student_profiles ADD COLUMN health_condition TEXT COMMENT '健康状况'",
                    "ALTER TABLE student_profiles ADD COLUMN special_needs TEXT COMMENT '特殊需求/备注'",
                ]
                with tenant_engine.connect() as tconn:
                    for stmt in _alter_stmts:
                        try:
                            tconn.execute(text(stmt))
                            tconn.commit()
                        except Exception:
                            pass  # 列已存在，忽略
                # 数据迁移: 为已有题目标记 source='interactive' 和 is_core=1
                try:
                    from app.utils.assessment_presets import DEFAULT_DIMENSIONS, CORE_ITEM_MAP
                    interactive_questions = []
                    for _code, _name, _cat, _w, _desc, _items in DEFAULT_DIMENSIONS:
                        for item_tuple in _items:
                            q, src = item_tuple[0], item_tuple[1]
                            if src == "interactive":
                                interactive_questions.append(q)
                    if interactive_questions:
                        placeholders = ",".join([f":q{i}" for i in range(len(interactive_questions))])
                        params = {f"q{i}": q for i, q in enumerate(interactive_questions)}
                        with tenant_engine.connect() as tconn2:
                            tconn2.execute(
                                text(f"UPDATE assessment_items SET source='interactive' WHERE question IN ({placeholders})"),
                                params
                            )
                            tconn2.commit()
                    # 核心题迁移: 按 dimension.code + item.sort_order 设置 is_core=1
                    with tenant_engine.connect() as tconn3:
                        for dim_code, sort_orders in CORE_ITEM_MAP.items():
                            for so in sort_orders:
                                tconn3.execute(
                                    text("UPDATE assessment_items SET is_core=1 WHERE dimension_id IN "
                                         "(SELECT id FROM assessment_dimensions WHERE code=:dc) AND sort_order=:so"),
                                    {"dc": dim_code, "so": so}
                                )
                            tconn3.commit()
                except Exception:
                    pass  # 数据迁移失败不阻塞启动
            except Exception as e:
                _logger.warning(f"租户 {org.code} 表迁移失败: {e}")
        master_session.close()
    except Exception as e:
        _logger.warning(f"租户表自动迁移失败: {e}")
        try:
            master_session.close()
        except Exception:
            pass

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "星护"}
