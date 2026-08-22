import os
import psycopg2
from langchain_core.tools import tool
from dotenv import load_dotenv

load_dotenv()

@tool
def execute_sql(query: str) -> str:
    """
    این ابزار کوئری SQL را در دیتابیس ecommerce اجرا می‌کند.
    فقط از دستورات SELECT استفاده کن. هرگز از DROP, DELETE, UPDATE استفاده نکن.
    """
    # ۱. بررسی امنیتی (جلوگیری از دستورات مخرب)
    query_lower = query.lower()
    forbidden_keywords = ['drop', 'delete', 'update', 'insert', 'alter', 'truncate']
    if any(keyword in query_lower for keyword in forbidden_keywords):
        return "Error: Security Alert! Only SELECT queries are allowed."

    try:
        # ۲. اتصال به دیتابیس
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT")
        )
        cur = conn.cursor()
        
        # ۳. اجرای کوئری
        cur.execute(query)
        records = cur.fetchall()
        colnames = [desc[0] for desc in cur.description] # نام ستون‌ها
        
        # ۴. تبدیل نتیجه به متن برای هوش مصنوعی
        if not records:
            return "Result: No data found for this query."
        
        # محدود کردن به ۵۰ رکورد اول تا حافظه هوش مصنوعی پر نشود
        result_str = f"Columns: {colnames}\nData (First 50 rows):\n"
        for row in records[:50]: 
            result_str += str(row) + "\n"
            
        if len(records) > 50:
            result_str += f"\n... and {len(records) - 50} more rows."
            
        return result_str

    except Exception as e:
        # 🌟 جادوی خوداصلاحی: ارور را برمی‌گردانیم تا ایجنت آن را بخواند و کوئری را اصلاح کند
        return f"Database Error: {str(e)}"
        
    finally:
        # بستن اتصال
        if 'conn' in locals() and conn:
            cur.close()
            conn.close()

# لیست ابزارهایی که به ایجنت SQL می‌دهیم
sql_tools = [execute_sql]