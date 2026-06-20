"""
Database Seed Script
Generates 100 contracts with realistic test data
Run: python seed_data.py
"""

import os
import sqlite3
import random
from datetime import datetime, timedelta

DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
if DB_TYPE == 'mysql':
    from models_mysql import get_db_connection
else:
    from models_sqlite import get_db_connection 

# Sample data for realistic generation
FIRST_NAMES = ['James', 'Mary', 'John', 'Patricia', 'Robert', 'Jennifer', 'Michael', 'Linda', 'William', 'Elizabeth',
               'David', 'Susan', 'Richard', 'Jessica', 'Joseph', 'Sarah', 'Thomas', 'Karen', 'Charles', 'Nancy',
               'Christopher', 'Lisa', 'Daniel', 'Betty', 'Matthew', 'Margaret', 'Anthony', 'Sandra', 'Donald', 'Ashley',
               'Mark', 'Kimberly', 'Paul', 'Emily', 'Steven', 'Donna', 'Andrew', 'Michelle', 'Kenneth', 'Carol']

LAST_NAMES = ['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez',
              'Hernandez', 'Lopez', 'Gonzalez', 'Wilson', 'Anderson', 'Thomas', 'Taylor', 'Moore', 'Jackson', 'Martin',
              'Lee', 'Perez', 'Thompson', 'White', 'Harris', 'Sanchez', 'Clark', 'Ramirez', 'Lewis', 'Robinson']

COMPANY_TYPES = ['Solutions', 'Technologies', 'Group', 'Industries', 'Enterprises', 'Corporation', 'Ltd', 'Inc', 'LLC']
INDUSTRIES = ['Tech', 'Finance', 'Healthcare', 'Retail', 'Manufacturing', 'Education', 'Construction', 'Real Estate']

PROJECT_TYPES = ['Website Development', 'Mobile App', 'Cloud Migration', 'Data Analytics', 'CRM Implementation',
                 'ERP System', 'Security Audit', 'IT Consulting', 'Digital Marketing', 'E-commerce Platform',
                 'API Integration', 'Database Design', 'UI/UX Design', 'Quality Assurance', 'DevOps Setup',
                 'Training Program', 'System Upgrade', 'Backup Solution', 'Network Setup', 'Software License']

EXPENSE_CATEGORIES = ['labor', 'materials', 'equipment', 'software', 'travel', 'marketing', 'admin', 'other']
PAYMENT_METHODS = ['cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other']

def random_date(start_date, end_date):
    """Generate random date between two dates"""
    delta = end_date - start_date
    random_days = random.randint(0, delta.days)
    return start_date + timedelta(days=random_days)

def random_amount(min_val, max_val):
    """Generate random amount between min and max"""
    return round(random.uniform(min_val, max_val), 2)

def random_phone():
    """Generate random phone number"""
    return f"+1{random.randint(200, 999)}{random.randint(100, 999)}{random.randint(1000, 9999)}"

def random_email(first_name, last_name):
    """Generate random email"""
    domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'company.com', 'business.com']
    return f"{first_name.lower()}.{last_name.lower()}@{random.choice(domains)}"

def random_contract_number(year, index):
    """Generate contract number"""
    prefixes = ['CT', 'CONT', 'PRJ', 'AGR', 'SVC']
    return f"{random.choice(prefixes)}-{year}-{index:04d}"

def create_admin_if_not_exists():
    """Create admin user if no users exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if any users exist
    count = cursor.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    
    if count == 0:
        from auth import hash_password
        password_hash = hash_password('admin123')
        cursor.execute('''
            INSERT INTO users (username, email, password_hash, role, is_active)
            VALUES (?, ?, ?, ?, ?)
        ''', ('admin', 'admin@contractmanager.com', password_hash, 'admin', 1))
        print("✅ Created admin user: admin / admin123")
    
    conn.commit()
    conn.close()

def seed_data():
    """Main function to seed all data"""
    
    print("=" * 60)
    print("SEEDING DATABASE WITH TEST DATA")
    print("=" * 60)
    
    # Create admin user if needed
    create_admin_if_not_exists()
    
    # Get admin user ID
    conn = get_db_connection()
    cursor = conn.cursor()
    admin_user = cursor.execute('SELECT id FROM users WHERE role = "admin" LIMIT 1').fetchone()
    
    if not admin_user:
        print("❌ No admin user found. Please run: python create_admin.py first")
        conn.close()
        return
    
    admin_id = admin_user[0]
    
    # Set start date for contracts (2 years ago to today)
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=730)  # 2 years ago
    
    total_contracts = 100
    total_projects = 0
    total_revenues = 0
    total_expenses = 0
    
    print(f"\n📋 Generating {total_contracts} contracts...")
    
    for i in range(1, total_contracts + 1):
        # Generate random client name
        first_name = random.choice(FIRST_NAMES)
        last_name = random.choice(LAST_NAMES)
        client_name = f"{first_name} {last_name}"
        
        # Generate random company name
        company = f"{random.choice(LAST_NAMES)} {random.choice(COMPANY_TYPES)}"
        
        # Random dates
        contract_start = random_date(start_date, end_date - timedelta(days=30))
        contract_end = contract_start + timedelta(days=random.randint(90, 365))
        
        # Random contract value between $10,000 and $500,000
        contract_value = random_amount(10000, 500000)
        
        # Random status based on dates
        if contract_end < end_date:
            status = 'completed'
        elif contract_start > end_date:
            status = 'draft'
        else:
            status = random.choice(['active', 'active', 'active', 'completed', 'draft'])
        
        contract_number = random_contract_number(contract_start.year, i)
        
        # Insert contract
        cursor.execute('''
            INSERT INTO contracts (
                user_id, contract_number, client_name, client_email, client_phone,
                contract_value, start_date, end_date, status, description, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            admin_id, contract_number, client_name,
            random_email(first_name, last_name), random_phone(),
            contract_value, contract_start, contract_end, status,
            f"Contract for {company} - {random.choice(INDUSTRIES)} project",
            contract_start
        ))
        
        contract_id = cursor.lastrowid
        
        # Generate 1-5 projects per contract
        num_projects = random.randint(1, 5)
        
        for p in range(1, num_projects + 1):
            # Project budget as percentage of contract value
            planned_budget = contract_value * random.uniform(0.1, 0.4)
            
            # Project status
            if status == 'completed':
                project_status = 'completed'
            elif status == 'draft':
                project_status = 'planning'
            else:
                project_status = random.choice(['planning', 'in_progress', 'completed', 'on_hold'])
            
            cursor.execute('''
                INSERT INTO projects (
                    contract_id, project_name, description, planned_budget, actual_budget,
                    status, start_date, end_date, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                contract_id,
                f"{random.choice(PROJECT_TYPES)} - Phase {p}",
                f"Project deliverable for {client_name}",
                planned_budget,
                0,  # actual_budget will be updated by revenues/expenses
                project_status,
                contract_start + timedelta(days=random.randint(0, 60)),
                contract_start + timedelta(days=random.randint(61, 180)),
                contract_start
            ))
            
            project_id = cursor.lastrowid
            total_projects += 1
            
            # Generate 2-10 revenue entries per project
            num_revenues = random.randint(2, 10)
            project_revenue_total = 0
            
            for r in range(1, num_revenues + 1):
                revenue_date = random_date(contract_start, min(contract_end, end_date))
                # Revenue amount (payment installments)
                revenue_amount = planned_budget * random.uniform(0.05, 0.3)
                payment_method = random.choice(PAYMENT_METHODS)
                
                cursor.execute('''
                    INSERT INTO revenues (
                        project_id, amount, revenue_date, description, payment_method,
                        invoice_number, notes, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    project_id, revenue_amount, revenue_date,
                    f"Payment {r} for {random.choice(PROJECT_TYPES)}",
                    payment_method,
                    f"INV-{contract_start.year}-{random.randint(1000, 9999)}",
                    f"Payment via {payment_method}",
                    revenue_date
                ))
                
                project_revenue_total += revenue_amount
                total_revenues += 1
            
            # Generate 3-15 expense entries per project
            num_expenses = random.randint(3, 15)
            project_expense_total = 0
            
            for e in range(1, num_expenses + 1):
                expense_date = random_date(contract_start, min(contract_end, end_date))
                # Expense amount
                expense_amount = random_amount(50, planned_budget * 0.2)
                category = random.choice(EXPENSE_CATEGORIES)
                payment_method = random.choice(PAYMENT_METHODS)
                
                # Vendor names based on category
                vendors = {
                    'labor': ['Consulting Group', 'Freelancer Network', 'Staffing Agency'],
                    'materials': ['Office Supply Co', 'Hardware Store', 'Tech Supplies'],
                    'equipment': ['Equipment Rental', 'Tech Distributors', 'Hardware Solutions'],
                    'software': ['SaaS Provider', 'Software Solutions', 'Cloud Services'],
                    'travel': ['Travel Agency', 'Airline', 'Hotel Chain'],
                    'marketing': ['Ad Agency', 'Marketing Firm', 'Social Media Co'],
                    'admin': ['Admin Services', 'Office Management', 'Utilities Provider'],
                    'other': ['Misc Services', 'Consultant', 'Third Party']
                }
                vendor = random.choice(vendors.get(category, ['Service Provider']))
                
                cursor.execute('''
                    INSERT INTO expenditures (
                        project_id, amount, expense_date, description, category,
                        vendor_name, payment_method, approved_by, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    project_id, expense_amount, expense_date,
                    f"{category.capitalize()} expense for project",
                    category, vendor, payment_method, admin_id, expense_date
                ))
                
                project_expense_total += expense_amount
                total_expenses += 1
            
            # Update project actual budget
            actual_budget = project_revenue_total
            cursor.execute('''
                UPDATE projects SET actual_budget = ? WHERE id = ?
            ''', (actual_budget, project_id))
        
        # Progress indicator
        if i % 10 == 0:
            print(f"   Generated {i} contracts...")
    
    conn.commit()
    
    # Get final counts
    contract_count = cursor.execute('SELECT COUNT(*) FROM contracts').fetchone()[0]
    project_count = cursor.execute('SELECT COUNT(*) FROM projects').fetchone()[0]
    revenue_count = cursor.execute('SELECT COUNT(*) FROM revenues').fetchone()[0]
    expense_count = cursor.execute('SELECT COUNT(*) FROM expenditures').fetchone()[0]
    
    # Get financial totals
    total_revenue = cursor.execute('SELECT COALESCE(SUM(amount), 0) FROM revenues').fetchone()[0]
    total_expense = cursor.execute('SELECT COALESCE(SUM(amount), 0) FROM expenditures').fetchone()[0]
    
    conn.close()
    
    print("\n" + "=" * 60)
    print("✅ SEEDING COMPLETE!")
    print("=" * 60)
    print(f"📊 Summary:")
    print(f"   • Users: 1 (admin)")
    print(f"   • Contracts: {contract_count}")
    print(f"   • Projects: {project_count}")
    print(f"   • Revenues: {revenue_count}")
    print(f"   • Expenses: {expense_count}")
    print(f"   • Total Revenue: ${total_revenue:,.2f}")
    print(f"   • Total Expense: ${total_expense:,.2f}")
    print(f"   • Net Profit: ${total_revenue - total_expense:,.2f}")
    print("=" * 60)
    print("\n🔐 Login credentials:")
    print("   Username: admin")
    print("   Password: admin123")
    print("=" * 60)

if __name__ == '__main__':
    print("\n⚠️  WARNING: This will add 100 contracts with test data to your database.")
    print("   Your existing data will be preserved (no deletion).")
    confirm = input("\n   Continue? (yes/no): ")
    
    if confirm.lower() == 'yes':
        seed_data()
    else:
        print("Seeding cancelled.")