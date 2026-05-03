"""AI 干预建议生成 — 调用 DeepSeek 为贫困儿童评估生成可操作的干预建议"""

import json
import logging
import httpx
from app.config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一位专业的儿童成长评估师，服务于贫困地区困境儿童关爱项目。
你的服务对象是留守儿童、单亲家庭儿童、孤儿等困境儿童，年龄从小学到高中。
你的任务是根据评估数据，为一线社工/志愿者提供具体、可操作的干预建议。

输出要求：
- 生成2-3条干预建议，直接输出建议内容
- 每条建议格式：【问题识别】具体问题 →【建议行动】可执行的行动 →【预期效果】可观察的改善
- 建议必须考虑贫困家庭的实际条件，避免需要大量经济投入的方案
- 重点关注：心理韧性、安全感、亲子关系修复、学业支持、社区资源链接
- 语言简洁实用，一线工作者能直接执行
- 不要输出多余的开头或结尾寒暄"""


def _build_user_prompt(scores_info: dict, family_info: dict, history_info: dict) -> str:
    """构造用户提示词"""
    parts = []

    # 评估得分
    level_map = {"low": "低风险", "medium": "中风险", "high": "高风险", "critical": "极高风险"}
    level = scores_info.get("risk_level", "unknown")
    parts.append(f"风险等级：{level_map.get(level, level)}")
    parts.append(f"综合得分：{scores_info.get('composite', '-')}")
    parts.append(f"风险分：{scores_info.get('risk_score', '-')}  韧性分：{scores_info.get('protective_score', '-')}")

    # 各维度得分（dimensions 是 {dim_code: score} 字典）
    dims = scores_info.get("dimensions", {})
    if dims and isinstance(dims, dict):
        parts.append("各维度得分(0-100)：")
        for code, score in dims.items():
            parts.append(f"  {code}: {score}")

    # 家访记录
    if family_info:
        parts.append("\n家访记录：")
        # 优先使用新版4大类字段
        new_fields = {
            "cat_family_living": "家庭与生活", "cat_economy": "经济与就业",
            "cat_health_safety": "健康与安全", "cat_education_support": "教育与支持",
        }
        has_new = any(family_info.get(k) for k in new_fields)
        if has_new:
            for k, label in new_fields.items():
                v = family_info.get(k)
                if v:
                    parts.append(f"  {label}: {v}")
        else:
            # 兼容旧版11字段
            old_fields = {
                "family_structure": "家庭结构", "economic_status": "经济状况",
                "main_difficulties": "主要困难", "caregiver": "照顾者",
                "health_issues": "健康问题", "emergencies": "突发变故",
                "housing": "住房", "parents_occupation": "父母职业",
            }
            for k, label in old_fields.items():
                v = family_info.get(k)
                if v:
                    parts.append(f"  {label}: {v}")

    # 历史趋势
    count = history_info.get("assessment_count", 0)
    if count and count > 1:
        parts.append(f"\n累计评估次数：{count}")
        warnings = history_info.get("warning_dimensions", [])
        if warnings:
            parts.append(f"连续恶化维度：{', '.join(warnings)}")

    return "\n".join(parts)


def generate_intervention_suggestion(scores_info: dict, family_info: dict, history_info: dict) -> str:
    """同步调用 DeepSeek 生成干预建议。失败返回空字符串，不抛异常。"""
    if not settings.DEEPSEEK_API_KEY:
        logger.info("DEEPSEEK_API_KEY 未配置，跳过AI建议生成")
        return ""

    user_prompt = _build_user_prompt(scores_info, family_info, history_info)

    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            resp = client.post(
                f"{settings.DEEPSEEK_BASE_URL}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": False,
                    "temperature": 0.5,
                    "max_tokens": 800,
                },
            )
            if resp.status_code != 200:
                logger.warning("DeepSeek API 返回 %d: %s", resp.status_code, resp.text[:200])
                return ""
            data = resp.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return content.strip()
    except httpx.TimeoutException:
        logger.warning("DeepSeek API 调用超时")
        return ""
    except Exception:
        logger.warning("DeepSeek API 调用异常", exc_info=True)
        return ""


# ===== 观察记录结构化 =====

OBSERVATION_SYSTEM_PROMPT = """你是一位儿童福利项目的记录整理助手。
志愿者在家访时会用口语描述现场看到的情况，你需要把这段口语化的描述整理成书面语言，并分类填入以下4个大类。

字段说明：
- cat_family_living: 家庭与生活——包括家庭结构（单亲/留守/重组等）、照顾者、兄弟姐妹、住房情况等
- cat_economy: 经济与就业——包括经济状况、父母职业、主要困难等
- cat_health_safety: 健康与安全——包括重大疾病/残障、突发变故等
- cat_education_support: 教育与支持——包括家庭教育水平、家庭支持（奖状、邻里互助等正面信息）等

输出要求：
- 严格输出JSON格式，key为上述英文字段名，value为整理后的书面语句
- 每个分类可包含多方面信息，用简洁的书面语整合
- 只填有信息的字段，没提到的字段不要输出（不要编造）
- 把口语转为简洁的书面表达，保留关键细节
- 不要输出JSON以外的任何内容"""


def process_observation_text(raw_text: str) -> dict:
    """将狮友口语化的现场观察描述，通过AI整理为结构化的家访记录字段。"""
    if not settings.DEEPSEEK_API_KEY:
        logger.info("DEEPSEEK_API_KEY 未配置，跳过AI整理")
        return {}

    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=10.0)) as client:
            resp = client.post(
                f"{settings.DEEPSEEK_BASE_URL}/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.DEEPSEEK_MODEL,
                    "messages": [
                        {"role": "system", "content": OBSERVATION_SYSTEM_PROMPT},
                        {"role": "user", "content": raw_text},
                    ],
                    "stream": False,
                    "temperature": 0.3,
                    "max_tokens": 600,
                },
            )
            if resp.status_code != 200:
                logger.warning("DeepSeek observation API 返回 %d: %s", resp.status_code, resp.text[:200])
                return {}
            content = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "").strip()
            # 提取JSON（兼容被markdown包裹的情况）
            if "```" in content:
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            return json.loads(content)
    except json.JSONDecodeError:
        logger.warning("AI观察整理返回非JSON: %s", content[:200] if 'content' in dir() else "N/A")
        return {}
    except httpx.TimeoutException:
        logger.warning("AI观察整理调用超时")
        return {}
    except Exception:
        logger.warning("AI观察整理调用异常", exc_info=True)
        return {}
