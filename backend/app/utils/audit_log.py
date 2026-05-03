"""
操作审计日志模块
按月轮转的文件日志，记录所有关键操作。
"""

import os
from datetime import datetime
from pathlib import Path
from threading import Lock

# 日志目录：backend/logs/
_LOG_DIR = Path(__file__).resolve().parent.parent.parent / "logs"
_lock = Lock()


def write_audit(
    org_code: str,
    operator: str,
    action: str,
    detail: str,
    ip: str = "-",
):
    """
    写入一条审计日志。

    参数:
        org_code: 单位编码（超级管理员操作用 "super"）
        operator: 操作人（用户名/姓名）
        action:   操作类型（如 "管理员登录" "审核通过" "学生变更"）
        detail:   操作详情
        ip:       来源 IP
    """
    try:
        _LOG_DIR.mkdir(parents=True, exist_ok=True)

        now = datetime.now()
        filename = f"audit_{org_code}_{now.strftime('%Y-%m')}.log"
        filepath = _LOG_DIR / filename

        line = f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] [{org_code}] {action} | {detail} | 操作人:{operator} | IP:{ip}\n"

        with _lock:
            with open(filepath, "a", encoding="utf-8") as f:
                f.write(line)
    except Exception:
        # 审计日志写入失败不能影响主业务流程
        pass


def get_client_ip(request) -> str:
    """从 FastAPI Request 对象提取客户端 IP"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "-"
