from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langchain_core.messages import SystemMessage, AIMessage


from .state import AnalystState
from .nodes import supervisor_node, sql_agent_node, analyst_agent_node
from .tools import sql_tools


# ==========================================
# ۱. ساخت ToolNode برای اجرای ابزارهای SQL
# ==========================================

sql_tool_node = ToolNode(sql_tools)


# ==========================================
# ۲. Router بعد از SQL_Agent
# ==========================================


def sql_agent_router(state: AnalystState):
    last_message = state["messages"][-1]

    # حالت استاندارد: مدل از ابزار JSON استفاده کرده است
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "SQL_TOOLS"

    # 🌟 حالت لجبازی مدل لوکال: مدل کوئری را در متن نوشته است
    content = last_message.content.upper() if isinstance(last_message.content, str) else ""
    if "SELECT" in content and "FROM" in content:
        print("⚠️ [Router]: مدل به جای ابزار، کوئری را در متن نوشت. در حال اصلاح...")
        # یک پیام تنبیهی به حافظه اضافه می‌کنیم تا مدل مجبور شود از ابزار استفاده کند
        correction_msg = SystemMessage(content="⚠️ ERROR: You printed the SQL query in the text instead of using the `execute_sql` tool. You MUST call the `execute_sql` tool with your query. Do not output XML or text.")
        
        # پیام تنبیهی را به State اضافه می‌کنیم و دوباره به SQL_AGENT می‌فرستیم
        state["messages"].append(correction_msg)
        return "SQL_AGENT"

    # حالت عادی: کار تمام شده
    return "SUPERVISOR"

# ==========================================
# ۳. Router بعد از Supervisor
# ==========================================

def supervisor_router(state: AnalystState):
    """
    این Router تصمیم Supervisor را به مسیر واقعی گراف تبدیل می‌کند.
    دارای قوانین قطعی برای جلوگیری از گیج شدن مدل در مکالمات طولانی.
    """
    last_message = state["messages"][-1]

    # 🌟 قانون قطعی ۱: اگر آخرین پیام از طرف کاربر (Human) است، 
    # یعنی سوال جدیدی پرسیده شده و حتماً باید برویم سراغ دیتابیس.
    if getattr(last_message, "type", "") == "human":
        return "SQL_AGENT"

    # قانون قطعی ۲: اگر SQL_Agent کارش را کرده، برو پیش Analyst
    if getattr(last_message, "name", "") == "SQL_Agent":
        return "ANALYST"

    # قانون قطعی ۳: اگر Analyst گزارش داده، کار تمام است
    if getattr(last_message, "name", "") == "Analyst":
        return "FINISH"

    # در غیر این صورت به تصمیم هوش مصنوعی اعتماد کن
    return state.get("next", "SQL_AGENT")

# ==========================================
# ۴. ساخت گراف
# ==========================================

workflow = StateGraph(AnalystState)


# ==========================================
# ۵. اضافه کردن نودها
# ==========================================

workflow.add_node("SUPERVISOR", supervisor_node)
workflow.add_node("SQL_AGENT", sql_agent_node)
workflow.add_node("SQL_TOOLS", sql_tool_node)
workflow.add_node("ANALYST", analyst_agent_node)


# ==========================================
# ۶. تعریف مسیرها / Edges
# ==========================================

# شروع همیشه از Supervisor است
workflow.add_edge(START, "SUPERVISOR")


# Supervisor تصمیم می‌گیرد کدام ایجنت وارد عمل شود
workflow.add_conditional_edges(
    "SUPERVISOR",
    supervisor_router,
    {
        "SQL_AGENT": "SQL_AGENT",
        "ANALYST": "ANALYST",
        "FINISH": END,
    }
)


# بعد از SQL_Agent:
# یا باید ابزار SQL اجرا شود
# یا اگر ابزار لازم نبود، برگردد پیش Supervisor
workflow.add_conditional_edges(
    "SQL_AGENT",
    sql_agent_router,
    {
        "SQL_TOOLS": "SQL_TOOLS",
        "SUPERVISOR": "SUPERVISOR",
    }
)


# بعد از اجرای ابزار SQL، نتیجه باید برگردد پیش SQL_Agent
# تا SQL_Agent نتیجه دیتابیس را بخواند و خلاصه کند
workflow.add_edge("SQL_TOOLS", "SQL_AGENT")


# بعد از Analyst، دوباره برمی‌گردیم پیش Supervisor
# Supervisor می‌بیند Analyst گزارش داده و مسیر را FINISH می‌کند
workflow.add_edge("ANALYST", "SUPERVISOR")


# ==========================================
# ۷. کامپایل گراف
# ==========================================

app = workflow.compile()