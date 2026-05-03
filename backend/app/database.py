from urllib.parse import quote_plus
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

def get_db_url(db_name: str) -> str:
    pwd = quote_plus(settings.MASTER_DB_PASSWORD)
    socket = quote_plus(settings.MASTER_DB_SOCKET)
    return f"mysql+pymysql://{settings.MASTER_DB_USER}:{pwd}@localhost/{db_name}?charset=utf8mb4&unix_socket={socket}"

# Master database engine
master_engine = create_engine(get_db_url(settings.MASTER_DB_NAME), pool_pre_ping=True, pool_size=5)
MasterSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=master_engine)

MasterBase = declarative_base()
TenantBase = declarative_base()

# Cache for tenant engines
_tenant_engines = {}
_tenant_sessions = {}

def get_tenant_engine(db_name: str):
    if db_name not in _tenant_engines:
        _tenant_engines[db_name] = create_engine(get_db_url(db_name), pool_pre_ping=True, pool_size=5)
    return _tenant_engines[db_name]

def get_tenant_session(db_name: str):
    if db_name not in _tenant_sessions:
        engine = get_tenant_engine(db_name)
        _tenant_sessions[db_name] = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _tenant_sessions[db_name]

def get_master_db():
    db = MasterSessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_tenant_db(db_name: str):
    SessionLocal = get_tenant_session(db_name)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
