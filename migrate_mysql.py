"""
Database Migration Manager - MySQL Version
Run this when you make database schema changes
Usage: python migrate.py
"""

import os
import pymysql
from pymysql.constants import ER

# MySQL Configuration
MYSQL_CONFIG = {
    'host': 'localhost',
    'user': 'mukiemir_contractmanager_user',
    'password': 'ramsVIP_3090',
    'database': 'mukiemir_contractmanager_db',
    'cursorclass': pymysql.cursors.DictCursor,
    'charset': 'utf8mb4'
}

def get_db_connection():
    """Create and return a MySQL database connection"""
    try:
        conn = pymysql.connect(**MYSQL_CONFIG)
        return conn
    except Exception as e:
        print(f"MySQL connection error: {e}")
        raise

def column_exists(cursor, table_name, column_name):
    """Check if a column exists in a MySQL table"""
    cursor.execute("""
        SELECT COUNT(*) 
        FROM information_schema.COLUMNS 
        WHERE TABLE_SCHEMA = %s 
        AND TABLE_NAME = %s 
        AND COLUMN_NAME = %s
    """, (MYSQL_CONFIG['database'], table_name, column_name))
    return cursor.fetchone()['COUNT(*)'] > 0

def migrate_expense_payment_method():
    """Add payment_method column to expenditures table without losing data"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if payment_method column exists
        if not column_exists(cursor, 'expenditures', 'payment_method'):
            # Add the column with default value
            cursor.execute('ALTER TABLE expenditures ADD COLUMN payment_method VARCHAR(50) DEFAULT "cash"')
            print("✅ Added payment_method column to expenditures table")
            
            # Update existing records to have a default payment method
            cursor.execute('UPDATE expenditures SET payment_method = "cash" WHERE payment_method IS NULL')
            conn.commit()
            print("✅ Set default payment method for existing expenses")
        else:
            print("ℹ️ payment_method column already exists in expenditures table")
    except Exception as e:
        print(f"❌ Error adding column: {e}")
        conn.rollback()
    finally:
        conn.close()

def migrate_revenue_payment_methods():
    """Add missing payment method columns to revenues table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Columns to add if missing
    new_columns = {
        'bank_name': 'VARCHAR(255)',
        'account_number': 'VARCHAR(100)',
        'transaction_reference': 'VARCHAR(255)',
        'check_number': 'VARCHAR(100)',
        'check_date': 'DATE',
        'issuing_bank': 'VARCHAR(255)',
        'mobile_provider': 'VARCHAR(100)',
        'mobile_number': 'VARCHAR(50)',
        'mobile_transaction_id': 'VARCHAR(255)',
        'notes': 'TEXT'
    }
    
    for col_name, col_type in new_columns.items():
        if not column_exists(cursor, 'revenues', col_name):
            try:
                cursor.execute(f'ALTER TABLE revenues ADD COLUMN {col_name} {col_type}')
                print(f"✅ Added column '{col_name}' to revenues table")
            except Exception as e:
                print(f"⚠️ Could not add column '{col_name}': {e}")
        else:
            print(f"ℹ️ Column '{col_name}' already exists in revenues table")
    
    conn.commit()
    conn.close()

def update_payment_method_constraint():
    """Update the ENUM constraint for payment_method in revenues table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check current column type
        cursor.execute("""
            SELECT COLUMN_TYPE 
            FROM information_schema.COLUMNS 
            WHERE TABLE_SCHEMA = %s 
            AND TABLE_NAME = 'revenues' 
            AND COLUMN_NAME = 'payment_method'
        """, (MYSQL_CONFIG['database'],))
        
        result = cursor.fetchone()
        if result:
            # MySQL doesn't support CHECK constraints like SQLite, uses ENUM instead
            # Modify the ENUM to include 'mobile_money'
            cursor.execute("""
                ALTER TABLE revenues 
                MODIFY COLUMN payment_method ENUM('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other')
            """)
            conn.commit()
            print("✅ Updated payment_method ENUM to include 'mobile_money'")
    except Exception as e:
        print(f"⚠️ Migration note: {e}")
        conn.rollback()
    finally:
        conn.close()

def migrate_user_profile_fields():
    """Add profile fields to users table if they don't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    profile_fields = {
        'first_name': 'VARCHAR(100)',
        'last_name': 'VARCHAR(100)',
        'phone': 'VARCHAR(50)',
        'profile_picture': 'VARCHAR(500)',
        'bio': 'TEXT',
        'department': 'VARCHAR(100)'
    }
    
    for col_name, col_type in profile_fields.items():
        if not column_exists(cursor, 'users', col_name):
            try:
                cursor.execute(f'ALTER TABLE users ADD COLUMN {col_name} {col_type}')
                print(f"✅ Added column '{col_name}' to users table")
            except Exception as e:
                print(f"⚠️ Could not add column '{col_name}': {e}")
        else:
            print(f"ℹ️ Column '{col_name}' already exists in users table")
    
    conn.commit()
    conn.close()

def add_settings_tables():
    """Add settings tables if they don't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # System settings table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_settings (
        id INT PRIMARY KEY AUTO_INCREMENT,
        setting_key VARCHAR(255) UNIQUE NOT NULL,
        setting_value TEXT,
        description TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    # Expense categories table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expense_categories (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) UNIQUE NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    # Payment methods table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS payment_methods (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(50) UNIQUE NOT NULL,
        requires_details BOOLEAN DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    # Project statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS project_statuses (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(50) UNIQUE NOT NULL,
        color_class VARCHAR(50) DEFAULT 'gray',
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    # Contract statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contract_statuses (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(50) UNIQUE NOT NULL,
        color_class VARCHAR(50) DEFAULT 'gray',
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    # Invoice sequences table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoice_sequences (
        id INT PRIMARY KEY AUTO_INCREMENT,
        year INT NOT NULL,
        last_number INT DEFAULT 0,
        UNIQUE KEY unique_year(year)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Settings tables verified/created")

def insert_default_data():
    """Insert default data only if tables are empty"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if expense categories are empty
        cursor.execute('SELECT COUNT(*) as count FROM expense_categories')
        count = cursor.fetchone()['count']
        if count == 0:
            default_categories = [
                ('labor', 1), ('materials', 2), ('equipment', 3), 
                ('software', 4), ('travel', 5), ('marketing', 6), 
                ('admin', 7), ('other', 8)
            ]
            for name, sort_order in default_categories:
                cursor.execute('INSERT INTO expense_categories (name, sort_order) VALUES (%s, %s)', (name, sort_order))
            print("✅ Inserted default expense categories")
        
        # Check if payment methods are empty
        cursor.execute('SELECT COUNT(*) as count FROM payment_methods')
        count = cursor.fetchone()['count']
        if count == 0:
            default_payments = [
                ('cash', 0, 1), ('bank_transfer', 1, 2), ('check', 1, 3),
                ('credit_card', 0, 4), ('mobile_money', 1, 5), ('other', 0, 6)
            ]
            for name, requires_details, sort_order in default_payments:
                cursor.execute('INSERT INTO payment_methods (name, requires_details, sort_order) VALUES (%s, %s, %s)', 
                             (name, requires_details, sort_order))
            print("✅ Inserted default payment methods")
        
        # Check if project statuses are empty
        cursor.execute('SELECT COUNT(*) as count FROM project_statuses')
        count = cursor.fetchone()['count']
        if count == 0:
            default_project_statuses = [
                ('planning', 'yellow', 1), ('in_progress', 'blue', 2),
                ('completed', 'green', 3), ('on_hold', 'red', 4)
            ]
            for name, color, sort_order in default_project_statuses:
                cursor.execute('INSERT INTO project_statuses (name, color_class, sort_order) VALUES (%s, %s, %s)', 
                             (name, color, sort_order))
            print("✅ Inserted default project statuses")
        
        # Check if contract statuses are empty
        cursor.execute('SELECT COUNT(*) as count FROM contract_statuses')
        count = cursor.fetchone()['count']
        if count == 0:
            default_contract_statuses = [
                ('draft', 'yellow', 1), ('active', 'green', 2),
                ('completed', 'blue', 3), ('cancelled', 'red', 4)
            ]
            for name, color, sort_order in default_contract_statuses:
                cursor.execute('INSERT INTO contract_statuses (name, color_class, sort_order) VALUES (%s, %s, %s)', 
                             (name, color, sort_order))
            print("✅ Inserted default contract statuses")
        
        # Check if system settings are empty
        cursor.execute('SELECT COUNT(*) as count FROM system_settings')
        count = cursor.fetchone()['count']
        if count == 0:
            default_settings = [
                ('company_name', 'Contract Manager', 'Company name displayed in reports'),
                ('currency_symbol', '$', 'Default currency symbol'),
                ('currency_code', 'USD', 'Default currency code'),
                ('invoice_prefix', 'INV', 'Prefix for invoice numbers'),
                ('date_format', '%Y-%m-%d', 'Date format for display'),
                ('items_per_page', '20', 'Number of items per page in lists')
            ]
            for key, value, description in default_settings:
                cursor.execute('INSERT INTO system_settings (setting_key, setting_value, description) VALUES (%s, %s, %s)', 
                             (key, value, description))
            print("✅ Inserted default system settings")
        
        conn.commit()
    except Exception as e:
        print(f"❌ Error inserting default data: {e}")
        conn.rollback()
    finally:
        conn.close()

def run_all_migrations():
    """Run all migrations in order"""
    print("=" * 50)
    print("Database Migration Manager - MySQL")
    print("=" * 50)
    print("Running migrations...")
    print("-" * 50)
    
    # Run migrations in order
    add_settings_tables()
    insert_default_data()
    migrate_revenue_payment_methods()
    update_payment_method_constraint()
    migrate_expense_payment_method()
    migrate_user_profile_fields()
    
    print("-" * 50)
    print("✅ All migrations completed successfully!")
    print("Your data has been preserved.")
    print("=" * 50)

if __name__ == '__main__':
    try:
        conn = get_db_connection()
        print(f"✅ Connected to database: {MYSQL_CONFIG['database']}")
        conn.close()
        
        confirm = input("This will add new columns but preserve your data. Continue? (yes/no): ")
        if confirm.lower() == 'yes':
            run_all_migrations()
        else:
            print("Migration cancelled.")
    except Exception as e:
        print(f"❌ Failed to establish database connection: {e}")
        print("Please check your MySQL configuration.")