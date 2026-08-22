import psycopg2
from faker import Faker
import random
from datetime import datetime, timedelta

# تنظیمات اتصال به دیتابیس (همان‌هایی که در داکر نوشتیم)
DB_CONFIG = {
    "dbname": "ecommerce",
    "user": "admin",
    "password": "admin123",
    "host": "localhost",
    "port": "5432"
}

# استفاده از Faker برای تولید داده‌های تصادفی
fake = Faker('fa_IR') # لوکال فارسی برای تولید نام‌ها و شهرهای ایرانی

# لیست دسته‌بندی‌ها و شهرها برای تنوع داده‌ها
CATEGORIES = ['الکترونیک', 'پوشاک', 'لوازم خانگی', 'کتاب', 'زیبایی و سلامت', 'ورزشی']
CITIES = ['تهران', 'شیراز', 'اصفهان', 'مشهد', 'تبریز', 'کرج', 'اهواز', 'قم', 'رشت', 'یزد']
STATUSES = ['تکمیل شده', 'لغو شده', 'در حال پردازش', 'مرجوعی']

def setup_database():
    print("🔌 در حال اتصال به دیتابیس...")
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # ۱. ساخت جداول
    print("📦 در حال ساخت جداول...")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id SERIAL PRIMARY KEY,
            full_name VARCHAR(100),
            city VARCHAR(50),
            registration_date DATE,
            age INT
        );
        
        CREATE TABLE IF NOT EXISTS orders (
            order_id SERIAL PRIMARY KEY,
            user_id INT REFERENCES users(user_id),
            product_name VARCHAR(150),
            category VARCHAR(50),
            amount INT,
            order_date TIMESTAMP,
            status VARCHAR(20)
        );
    """)
    conn.commit()

    # ۲. تولید کاربران (۵۰۰ نفر)
    print("👥 در حال تولید ۵۰۰ کاربر...")
    users_data = []
    for _ in range(500):
        users_data.append((
            fake.name(),
            random.choice(CITIES),
            fake.date_between(start_date='-3y', end_date='today'),
            random.randint(18, 70)
        ))
    
    cur.executemany(
        "INSERT INTO users (full_name, city, registration_date, age) VALUES (%s, %s, %s, %s)",
        users_data
    )
    conn.commit()

    # ۳. تولید سفارشات (۵۰۰۰ سفارش)
    print("🛒 در حال تولید ۵۰۰۰ سفارش...")
    orders_data = []
    for _ in range(5000):
        orders_data.append((
            random.randint(1, 500), # user_id
            fake.catch_phrase(),    # product_name
            random.choice(CATEGORIES),
            random.randint(50000, 50000000), # amount (بین ۵۰ هزار تا ۵۰ میلیون تومان)
            fake.date_time_between(start_date='-1y', end_date='now'),
            random.choices(STATUSES, weights=[70, 10, 15, 5])[0] # ۷۰٪ تکمیل شده
        ))

    cur.executemany(
        "INSERT INTO orders (user_id, product_name, category, amount, order_date, status) VALUES (%s, %s, %s, %s, %s, %s)",
        orders_data
    )
    conn.commit()

    print("✅ تولید داده با موفقیت انجام شد! دیتابیس شما آماده است.")
    cur.close()
    conn.close()

if __name__ == "__main__":
    setup_database()