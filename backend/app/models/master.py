from sqlalchemy import Column, Integer, String, DateTime, func
from app.database import MasterBase

class Organization(MasterBase):
    """Multi-tenant organization table"""
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, comment="单位名称")
    code = Column(String(50), unique=True, nullable=False, comment="单位编码")
    db_name = Column(String(100), unique=True, nullable=False, comment="数据库名")
    contact_name = Column(String(50), comment="联系人")
    contact_phone = Column(String(20), comment="联系电话")
    status = Column(Integer, default=1, comment="状态: 1启用 0禁用")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class SuperAdmin(MasterBase):
    """Super admin for managing all organizations"""
    __tablename__ = "super_admins"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
