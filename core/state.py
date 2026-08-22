from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class AnalystState(TypedDict):
    # تاریخچه چت بین کاربر و ایجنت‌ها
    messages: Annotated[list, add_messages]
    
    # کوئری SQL که ایجنت SQL تولید کرده
    sql_query: str 
    
    # نتیجه‌ای که دیتابیس برگردونده (داده‌های خام)
    sql_result: str 
    
    # دستور مدیر برای مسیریابی (مثلاً: SQL_AGENT, ANALYST, FINISH)
    next: str 