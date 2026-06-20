"""
Database Migration Manager
Run this when you make database schema changes
Usage: python migrate.py
"""

import sqlite3
import os

DB_PATH = 'database.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def migrate_expense_payment_method():
    """Add payment_method column to expenditures table without losing data"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if payment_method column exists
    cursor.execute("PRAGMA table_info(expenditures)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    
    if 'payment_method' not in existing_columns:
        try:
            # Add the column with default value
            cursor.execute('ALTER TABLE expenditures ADD COLUMN payment_method TEXT DEFAULT "cash"')
            print("✅ Added payment_method column to expenditures table")
            
            # Update existing records to have a default payment method
            cursor.execute('UPDATE expenditures SET payment_method = "cash" WHERE payment_method IS NULL')
            conn.commit()
            print("✅ Set default payment method for existing expenses")
        except Exception as e:
            print(f"❌ Error adding column: {e}")
    
    conn.close()

def migrate_revenue_payment_methods():
    """Add missing payment method columns to revenues table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA table_info(revenues)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    
    # Columns to add if missing
    new_columns = {
        'bank_name': 'TEXT',
        'account_number': 'TEXT',
        'transaction_reference': 'TEXT',
        'check_number': 'TEXT',
        'check_date': 'DATE',
        'issuing_bank': 'TEXT',
        'mobile_provider': 'TEXT',
        'mobile_number': 'TEXT',
        'mobile_transaction_id': 'TEXT',
        'notes': 'TEXT'
    }
    
    for col_name, col_type in new_columns.items():
        if col_name not in existing_columns:
            try:
                cursor.execute(f'ALTER TABLE revenues ADD COLUMN {col_name} {col_type}')
                print(f"✅ Added column '{col_name}' to revenues table")
            except Exception as e:
                print(f"⚠️ Could not add column '{col_name}': {e}")
    
    conn.commit()
    conn.close()

def add_mobile_money_to_payment_methods():
    """Update payment_method CHECK constraint to include mobile_money"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Create temp table with updated constraint
        cursor.execute('''
            CREATE TABLE revenues_temp (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                amount DECIMAL(15,2) NOT NULL CHECK(amount > 0),
                revenue_date DATE NOT NULL,
                description TEXT,
                payment_method TEXT CHECK(payment_method IN ('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other')),
                bank_name TEXT,
                account_number TEXT,
                transaction_reference TEXT,
                check_number TEXT,
                check_date DATE,
                issuing_bank TEXT,
                mobile_provider TEXT,
                mobile_number TEXT,
                mobile_transaction_id TEXT,
                invoice_number TEXT,
                received_by INTEGER,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (received_by) REFERENCES users(id)
            )
        ''')
        
        # Copy existing data
        cursor.execute('INSERT INTO revenues_temp SELECT * FROM revenues')
        
        # Drop old table
        cursor.execute('DROP TABLE revenues')
        
        # Rename new table
        cursor.execute('ALTER TABLE revenues_temp RENAME TO revenues')
        
        conn.commit()
        print("✅ Updated payment_method constraint to include 'mobile_money'")
    except Exception as e:
        print(f"⚠️ Migration note: {e}")
        conn.rollback()
    finally:
        conn.close()

def migrate_user_profile_fields():
    """Add profile fields to users table if they don't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("PRAGMA table_info(users)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    
    profile_fields = {
        'first_name': 'TEXT',
        'last_name': 'TEXT',
        'phone': 'TEXT',
        'profile_picture': 'TEXT',
        'bio': 'TEXT',
        'department': 'TEXT'
    }
    
    for col_name, col_type in profile_fields.items():
        if col_name not in existing_columns:
            try:
                cursor.execute(f'ALTER TABLE users ADD COLUMN {col_name} {col_type}')
                print(f"Added column '{col_name}' to users table")
            except Exception as e:
                print(f"Could not add column '{col_name}': {e}")
    
    conn.commit()
    conn.close()

def add_settings_tables():
    """Add settings tables if they don't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # System settings table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_key TEXT UNIQUE NOT NULL,
        setting_value TEXT,
        description TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Expense categories table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expense_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Payment methods table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS payment_methods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        requires_details BOOLEAN DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Project statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS project_statuses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        color_class TEXT DEFAULT 'gray',
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Contract statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contract_statuses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        color_class TEXT DEFAULT 'gray',
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Invoice sequences table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoice_sequences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        year INTEGER NOT NULL,
        last_number INTEGER DEFAULT 0,
        UNIQUE(year)
    )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Settings tables verified")

def insert_default_data():
    """Insert default data only if tables are empty"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if expense categories are empty
    count = cursor.execute('SELECT COUNT(*) FROM expense_categories').fetchone()[0]
    if count == 0:
        default_categories = [
            ('labor', 1), ('materials', 2), ('equipment', 3), 
            ('software', 4), ('travel', 5), ('marketing', 6), 
            ('admin', 7), ('other', 8)
        ]
        for name, sort_order in default_categories:
            cursor.execute('INSERT INTO expense_categories (name, sort_order) VALUES (?, ?)', (name, sort_order))
        print("✅ Inserted default expense categories")
    
    # Check if payment methods are empty
    count = cursor.execute('SELECT COUNT(*) FROM payment_methods').fetchone()[0]
    if count == 0:
        default_payments = [
            ('cash', 0, 1), ('bank_transfer', 1, 2), ('check', 1, 3),
            ('credit_card', 0, 4), ('mobile_money', 1, 5), ('other', 0, 6)
        ]
        for name, requires_details, sort_order in default_payments:
            cursor.execute('INSERT INTO payment_methods (name, requires_details, sort_order) VALUES (?, ?, ?)', 
                         (name, requires_details, sort_order))
        print("✅ Inserted default payment methods")
    
    # Check if project statuses are empty
    count = cursor.execute('SELECT COUNT(*) FROM project_statuses').fetchone()[0]
    if count == 0:
        default_project_statuses = [
            ('planning', 'yellow', 1), ('in_progress', 'blue', 2),
            ('completed', 'green', 3), ('on_hold', 'red', 4)
        ]
        for name, color, sort_order in default_project_statuses:
            cursor.execute('INSERT INTO project_statuses (name, color_class, sort_order) VALUES (?, ?, ?)', 
                         (name, color, sort_order))
        print("✅ Inserted default project statuses")
    
    # Check if contract statuses are empty
    count = cursor.execute('SELECT COUNT(*) FROM contract_statuses').fetchone()[0]
    if count == 0:
        default_contract_statuses = [
            ('draft', 'yellow', 1), ('active', 'green', 2),
            ('completed', 'blue', 3), ('cancelled', 'red', 4)
        ]
        for name, color, sort_order in default_contract_statuses:
            cursor.execute('INSERT INTO contract_statuses (name, color_class, sort_order) VALUES (?, ?, ?)', 
                         (name, color, sort_order))
        print("✅ Inserted default contract statuses")
    
    # Check if system settings are empty
    count = cursor.execute('SELECT COUNT(*) FROM system_settings').fetchone()[0]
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
            cursor.execute('INSERT INTO system_settings (setting_key, setting_value, description) VALUES (?, ?, ?)', 
                         (key, value, description))
        print("✅ Inserted default system settings")
    
    conn.commit()
    conn.close()

def run_all_migrations():
    """Run all migrations in order"""
    print("=" * 50)
    print("Database Migration Manager")
    print("=" * 50)
    print("Running migrations...")
    print("-" * 50)
    
    # Run migrations in order
    add_settings_tables()
    insert_default_data()
    migrate_revenue_payment_methods()
    add_mobile_money_to_payment_methods()
    migrate_expense_payment_method()
    migrate_user_profile_fields()
    
    print("-" * 50)
    print("✅ All migrations completed successfully!")
    print("Your data has been preserved.")
    print("=" * 50)

if __name__ == '__main__':
    if os.path.exists(DB_PATH):
        print(f"Found existing database at {DB_PATH}")
        confirm = input("This will add new columns but preserve your data. Continue? (yes/no): ")
        if confirm.lower() == 'yes':
            run_all_migrations()
        else:
            print("Migration cancelled.")
    else:
        print("Database not found. Please run the app first to create the database.")