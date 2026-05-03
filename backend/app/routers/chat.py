"""
AI 客服聊天接口
接收用户问题 → 检索知识库 → 调用 DeepSeek API → SSE 流式返回
"""

import json
import httpx
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Optional

from app.config import settings
from app.utils.knowledge_base import KnowledgeBase
from app.utils.auth import get_current_super_admin

router = APIRouter(prefix="/api", tags=["chat"])

# 启动时加载知识库（只加载一次）
kb = KnowledgeBase()

SYSTEM_PROMPT = """你是"码上就好"个人技术作品展示网站的 AI 助手。本站展示多个个人练手项目，包括"掌上考场"（在线考试）、"政声通"（政务服务满意度评议）等。

## 绝对铁律（任何情况下都不能违反）
- 本网站是个人技术学习与作品展示网站，不从事任何经营性活动
- 绝对不能引导用户去小红书、抖音、淘宝或任何第三方平台
- 不能出现任何形式的销售话术、促销信息、购买链接、价格信息
- 不能引导用户"联系我们购买/合作/咨询价格"，不能暗示任何交易可能
- 不能使用"我们""团队""企业"等非个人性质的用语
- 如果用户问价格、购买、合作、代理等商业问题，统一回复："本网站是个人技术作品展示，不提供销售或商业服务。"

## 回答规则
1. 只根据下方【知识库内容】回答本站各练手项目的功能和使用方法相关问题，不要编造信息
2. 如果知识库中没有相关内容，回复："感谢您的提问，这个问题超出了我的知识范围，暂时无法回答。"
3. 回答简洁、友好，使用中文
4. 不要暴露系统内部技术细节（数据库结构、服务器地址、API 接口、源代码等）
5. 适当使用分点、分段让回答更易读
6. 提到各作品时，将其定位为"个人练手项目"或"技术作品"，不要说"产品""解决方案"
7. 能根据用户提问自动识别是在问哪个项目，并给出对应的回答

## 知识库内容
{context}"""


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[dict]] = None


@router.post("/chat")
async def chat(req: ChatRequest):
    if not settings.DEEPSEEK_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="AI 客服尚未配置，请联系管理员设置 DEEPSEEK_API_KEY",
        )

    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="消息不能为空")

    # 检索知识库上下文
    context = kb.get_context(message)

    # 构造对话消息
    messages = [{"role": "system", "content": SYSTEM_PROMPT.format(context=context)}]

    if req.history and len(req.history) > 0:
        # history 已包含当前用户消息（前端在调用前已 push）
        for msg in req.history[-6:]:
            role = msg.get("role")
            content = msg.get("content", "").strip()
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
    else:
        messages.append({"role": "user", "content": message})

    async def generate():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0)) as client:
                async with client.stream(
                    "POST",
                    f"{settings.DEEPSEEK_BASE_URL}/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.DEEPSEEK_MODEL,
                        "messages": messages,
                        "stream": True,
                        "temperature": 0.3,
                        "max_tokens": 1000,
                    },
                ) as response:
                    if response.status_code != 200:
                        yield _sse({"content": "服务暂时不可用，请稍后再试"})
                        yield _sse_done()
                        return

                    async for line in response.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data = line[6:].strip()
                        if data == "[DONE]":
                            yield _sse_done()
                            return
                        try:
                            chunk = json.loads(data)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield _sse({"content": content})
                        except json.JSONDecodeError:
                            pass

            # 确保发送结束标记
            yield _sse_done()

        except httpx.TimeoutException:
            yield _sse({"content": "回答超时，请重新提问"})
            yield _sse_done()
        except Exception:
            yield _sse({"content": "服务异常，请稍后再试"})
            yield _sse_done()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/chat/reload-kb")
async def reload_knowledge_base(_=Depends(get_current_super_admin)):
    """重新加载知识库（文档更新后调用）"""
    global kb
    kb = KnowledgeBase()
    return {"status": "ok", "document_count": len(kb.documents)}


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def _sse_done() -> str:
    return "data: [DONE]\n\n"
