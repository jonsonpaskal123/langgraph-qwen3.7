import asyncio
import time
import uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

# وارد کردن گراف تحلیلگر داده از پوشه core
from core.graph import app as ai_graph

# ==========================================
# ۱. تعریف قراردادها (Pydantic Models)
# ==========================================
class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]
    model: str
    stream: Optional[bool] = False

class Choice(BaseModel):
    index: int
    message: Message
    finish_reason: str

class ChatResponse(BaseModel):
    id: str
    object: str
    created: int
    model: str
    choices: List[Choice]

# ==========================================
# ۲. راه‌اندازی سرور FastAPI
# ==========================================
api = FastAPI(title="Data Analyst AI API")

@api.get("/v1/models")
async def list_models():
    """معرفی مدل‌های ما به Open WebUI"""
    return {
        "object": "list",
        "data": [
            {
                "id": "data-analyst-team", # اسمی که در Open WebUI می‌بینید
                "object": "model",
                "created": int(time.time()),
                "owned_by": "my-company"
            }
        ]
    }

@api.post("/v1/chat/completions")
async def chat_completions(request: ChatRequest):
    print(f"\n📥 درخواست جدید از مدیر برای مدل: {request.model}")
    
    # الف) ترجمه ورودی: تبدیل پیام‌های Open WebUI به فرمت LangChain
    langchain_messages = []
    for msg in request.messages:
        if msg.role == "user": 
            langchain_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant": 
            langchain_messages.append(AIMessage(content=msg.content))
        elif msg.role == "system": 
            langchain_messages.append(SystemMessage(content=msg.content))
            
    initial_state = {"messages": langchain_messages}
    
    # ب) اجرای گراف در یک Thread جداگانه (جلوگیری از قفل شدن سرور)
    # 🌟 نکته امنیتی: recursion_limit را اینجا هم ست می‌کنیم تا در محیط Production ایمن باشیم
    config = {"recursion_limit": 25} 
    
    try:
        print("🚀 [FastAPI]: در حال اجرای تیم تحلیلگر داده...")
        final_state = await asyncio.to_thread(ai_graph.invoke, initial_state, config)
        print("🏁 [FastAPI]: کار تیم با موفقیت تمام شد!")
    except Exception as e:
        print(f"❌ [FastAPI]: خطای بزرگ در اجرای گراف: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    # ج) استخراج هوشمند جواب نهایی
    final_answer = "متاسفانه تیم نتوانست پاسخ مناسبی تولید کند."
    
    for msg in reversed(final_state['messages']):
        if getattr(msg, 'type', '') == "ai" and isinstance(msg.content, str) and msg.content.strip():
            
            # 🌟 فیلترهای امنیتی: اگر پیام حاوی کدهای خام ابزار یا کوئری بود، آن را نادیده بگیر
            content_lower = msg.content.lower()
            if "<tool_call>" in msg.content or "```sql" in content_lower or "select " in content_lower:
                print(f"⚠️ [FastAPI]: پیام حاوی کد خام تشخیص داده شد و فیلتر شد.")
                continue # برو سراغ پیام قبلی
                
            final_answer = msg.content
            sender = getattr(msg, 'name', 'Unknown')
            print(f"📝 [FastAPI]: جواب نهایی از طرف '{sender}' پیدا شد.")
            break
            
    # د) ترجمه خروجی: تبدیل جواب به فرمت استاندارد OpenAI
    response = ChatResponse(
        id=f"chatcmpl-{uuid.uuid4().hex}",
        object="chat.completion",
        created=int(time.time()),
        model=request.model,
        choices=[
            Choice(
                index=0,
                message=Message(role="assistant", content=final_answer),
                finish_reason="stop"
            )
        ]
    )
    
    return response