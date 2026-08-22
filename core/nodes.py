import os
from typing import Literal
from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from dotenv import load_dotenv

# وارد کردن State و ابزارها از فایل‌های همسایه
from .state import AnalystState
from .tools import sql_tools

load_dotenv()

# ==========================================
# ۱. راه‌اندازی مدل زبانی (مغز خام)
# ==========================================
llm = ChatOpenAI(
    model=os.getenv("LLM_MODEL_NAME", "llama3"),
    base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
    api_key=os.getenv("LLM_API_KEY", "not-needed"),
    temperature=float(os.getenv("LLM_TEMPERATURE", 0))
)

# ==========================================
# ۲. تعریف دانش (Schema) برای ایجنت SQL
# ==========================================
# این مهم‌ترین بخش برای یک Text-to-SQL Agent است!
DB_SCHEMA = """
شما به یک دیتابیس PostgreSQL فروشگاه اینترنتی دسترسی دارید. ساختار جداول به شرح زیر است:

جدول users (مشتریان):
- user_id (INT, کلید اصلی)
- full_name (VARCHAR, نام و نام خانوادگی)
- city (VARCHAR, شهر محل سکونت)
- registration_date (DATE, تاریخ ثبت‌نام)
- age (INT, سن)

جدول orders (سفارشات):
- order_id (INT, کلید اصلی)
- user_id (INT, کلید خارجی به جدول users)
- product_name (VARCHAR, نام محصول)
- category (VARCHAR, دسته‌بندی: الکترونیک، پوشاک، لوازم خانگی، کتاب، زیبایی و سلامت، ورزشی)
- amount (INT, مبلغ خرید به تومان)
- order_date (TIMESTAMP, تاریخ خرید)
- status (VARCHAR, وضعیت: تکمیل شده، لغو شده، در حال پردازش، مرجوعی)
"""

# ==========================================
# ۳. ساخت نودها (ایجنت‌ها)
# ==========================================

# الف) ایجنت مهندس داده (SQL Agent)
def sql_agent_node(state: AnalystState):
    """این ایجنت کوئری SQL می‌نویسد و اجرا می‌کند."""
    system_prompt = f"""
    تو یک مهندس ارشد دیتابیس PostgreSQL هستی. وظیفه تو نوشتن کوئری SQL برای پاسخ به سوالات مدیران است.
    
    ⚠️ قوانین حیاتی و غیرقابل نقض:
    ۱. تو هیچ دانشی از داده‌ها نداری. هرگز اسم شهرها، اعداد یا نتایج را حدس نزن. برای هر سوالی، ابتدا MUST (باید) کوئری بزنی.
    ۲. فقط و فقط از ستون‌هایی استفاده کن که در Schema زیر تعریف شده‌اند. (مثلاً برای مبلغ فقط از 'amount' استفاده کن، نه price).
    ۳. سینتکس کوئری باید دقیقاً استاندارد PostgreSQL باشد. (هرگز از توابع SQLite مثل julianday استفاده نکن).
    ۴. برای اجرای کوئری، حتماً باید از ابزار `execute_sql` استفاده کنی. 
    ۵. به هیچ وجه تگ‌های <tool_call>، XML یا بلوک‌های کد ```sql را در متن پاسخ خود ننویس. فقط ابزار را صدا بزن.

    ساختار دیتابیس:
    {DB_SCHEMA}
    """
    
    llm_with_tools = llm.bind_tools(sql_tools)
    messages = [SystemMessage(content=system_prompt)] + state['messages']
    response = llm_with_tools.invoke(messages)
    response.name = "SQL_Agent"
    return {"messages": [response]}

# ب) ایجنت تحلیلگر کسب‌وکار (Analyst Agent)
def analyst_agent_node(state: AnalystState):
    """این ایجنت داده‌های خام را به گزارش مدیریتی تبدیل می‌کند."""
    system_prompt = """
    تو یک تحلیلگر ارشد کسب‌وکار هستی. 
    مهندس دیتابیس (SQL_Agent) داده‌های خام را از دیتابیس استخراج کرده و در پیام قبلی قرار داده است.
    
    وظیفه تو:
    ۱. داده‌های خام ارائه شده را تحلیل کن.
    ۲. یک گزارش مدیریتی، حرفه‌ای و به زبان فارسی بنویس.
    ۳. روندها، اعداد مهم و نکات کلیدی را برجسته کن.
    ۴. از لحن رسمی و محترمانه استفاده کن.
    """
    
    # این ایجنت نیازی به ابزار ندارد، فقط تحلیل می‌کند
    messages = [SystemMessage(content=system_prompt)] + state['messages']
    response = llm.invoke(messages)
    response.name = "Analyst"
    return {"messages": [response]}

# ==========================================
# ۴. مغز متفکر تیم (Supervisor / Router)
# ==========================================
class SupervisorDecision(BaseModel):
    next: Literal["SQL_AGENT", "ANALYST", "FINISH"]

supervisor_llm = llm.with_structured_output(SupervisorDecision)

def supervisor_node(state: AnalystState):
    """مدیر تصمیم می‌گیرد نوبت چه کسی است."""
    prompt = """
    تو مدیر یک تیم تحلیل داده هستی. این یک مکالمه چندمرحله‌ای (Multi-turn) است.
    همیشه به آخرین پیام کاربر (Human) دقت کن. 
    
    قوانین مسیریابی:
    ۱. اگر کاربر سوال جدیدی پرسیده و هنوز برای "این سوال خاص" کوئری زده نشده: "SQL_AGENT"
    ۲. اگر SQL_Agent داده‌های مربوط به سوال اخیر را استخراج کرده: "ANALYST"
    ۳. اگر Analyst گزارش نهایی برای سوال اخیر را نوشته است: "FINISH"
    
    ⚠️ هشدار بسیار مهم: 
    اگر کاربر سوال جدیدی پرسیده است، به هیچ وجه به گزارش‌های قدیمی Analyst در پیام‌های قبلی توجه نکن! 
    برای سوال جدید، حتماً باید ابتدا به SQL_AGENT بروی.
    """
    messages = [SystemMessage(content=prompt)] + state['messages']
    response = supervisor_llm.invoke(messages)
    return {"next": response.next}