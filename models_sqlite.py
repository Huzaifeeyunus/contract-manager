"""
Database models and schema for Contract Manager
Author: Professional Development Team
Version: 1.0.0
"""

import sqlite3
import json
from datetime import datetime, date
from flask_login import UserMixin

# Database file path
DB_PATH = 'database.db'
 

def get_db_connection():
    """Create and return a SQLite database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    """Initialize database with all required tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Users table 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin', 'manager', 'viewer')),
        is_active BOOLEAN DEFAULT 1,
        first_name TEXT,
        last_name TEXT,
        phone TEXT,
        profile_picture TEXT,
        bio TEXT,
        department TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_login TIMESTAMP
    )
    ''')
    
    # Contracts table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contracts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        contract_number TEXT UNIQUE NOT NULL,
        client_name TEXT NOT NULL,
        client_email TEXT,
        client_phone TEXT,
        contract_value DECIMAL(15,2) DEFAULT 0,
        start_date DATE NOT NULL,
        end_date DATE,
        status TEXT DEFAULT 'active' CHECK(status IN ('draft', 'active', 'completed', 'cancelled')),
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')
    
    # Projects table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contract_id INTEGER NOT NULL,
        project_name TEXT NOT NULL,
        description TEXT,
        planned_budget DECIMAL(15,2) DEFAULT 0,
        actual_budget DECIMAL(15,2) DEFAULT 0,
        status TEXT DEFAULT 'planning' CHECK(status IN ('planning', 'in_progress', 'completed', 'on_hold')),
        start_date DATE,
        end_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
    )
    ''')

    # Add this table to track invoice sequences
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoice_sequences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        year INTEGER NOT NULL,
        last_number INTEGER DEFAULT 0,
        UNIQUE(year)
    )
    ''')

    # Revenues table 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS revenues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        amount DECIMAL(15,2) NOT NULL CHECK(amount > 0),
        revenue_date DATE NOT NULL,
        description TEXT,
        payment_method TEXT CHECK(payment_method IN ('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other')),
        
        -- Bank Transfer fields
        bank_name TEXT,
        account_number TEXT,
        transaction_reference TEXT,
        
        -- Check fields
        check_number TEXT,
        check_date DATE,
        issuing_bank TEXT,
        
        -- Mobile Money fields
        mobile_provider TEXT,
        mobile_number TEXT,
        mobile_transaction_id TEXT,
        
        -- Common fields
        invoice_number TEXT,
        received_by INTEGER,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
        FOREIGN KEY (received_by) REFERENCES users(id)
    )
    ''')
    
    # Expenditures table 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expenditures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        amount DECIMAL(15,2) NOT NULL CHECK(amount > 0),
        expense_date DATE NOT NULL,
        category TEXT CHECK(category IN ('labor', 'materials', 'equipment', 'software', 'travel', 'marketing', 'admin', 'other')),
        description TEXT NOT NULL,
        vendor_name TEXT,
        payment_method TEXT CHECK(payment_method IN ('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other')),
        receipt_ref TEXT,
        approved_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
        FOREIGN KEY (approved_by) REFERENCES users(id)
    )
    ''')
    
    # Audit log table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT NOT NULL,
        table_name TEXT,
        record_id INTEGER,
        changes TEXT,
        ip_address TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    # User Theme Preferences table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_theme_preferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        theme_mode TEXT DEFAULT 'light',
        theme_color TEXT DEFAULT 'purple',
        font_size TEXT DEFAULT 'medium',
        compact_mode BOOLEAN DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')

    # Settings table for system configuration
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_key TEXT UNIQUE NOT NULL,
        setting_value TEXT,
        description TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Expense Categories table (user-configurable)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expense_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Payment Methods table (user-configurable)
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
    
    # Project Statuses table (user-configurable)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS project_statuses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        color_class TEXT DEFAULT 'gray',
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Contract Statuses table (user-configurable)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contract_statuses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        color_class TEXT DEFAULT 'gray',
        sort_order INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')


    # Create indexes for performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_contracts_user ON contracts(user_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_projects_contract ON projects(contract_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_revenues_project ON revenues(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_expenditures_project ON expenditures(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_revenues_date ON revenues(revenue_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_expenditures_date ON expenditures(expense_date)')
    

    # Insert default expense categories
    default_categories = [
        ('labor', 1), ('materials', 2), ('equipment', 3), 
        ('software', 4), ('travel', 5), ('marketing', 6), 
        ('admin', 7), ('other', 8)
    ]
    for name, sort_order in default_categories:
        cursor.execute('''
            INSERT OR IGNORE INTO expense_categories (name, sort_order) VALUES (?, ?)
        ''', (name, sort_order))
    
    # Insert default payment methods
    default_payments = [
        ('cash', 0, 1), ('bank_transfer', 1, 2), ('check', 1, 3),
        ('credit_card', 0, 4), ('mobile_money', 1, 5), ('other', 0, 6)
    ]
    for name, requires_details, sort_order in default_payments:
        cursor.execute('''
            INSERT OR IGNORE INTO payment_methods (name, requires_details, sort_order) VALUES (?, ?, ?)
        ''', (name, requires_details, sort_order))
    
    # Insert default project statuses
    default_project_statuses = [
        ('planning', 'yellow', 1), ('in_progress', 'blue', 2),
        ('completed', 'green', 3), ('on_hold', 'red', 4)
    ]
    for name, color, sort_order in default_project_statuses:
        cursor.execute('''
            INSERT OR IGNORE INTO project_statuses (name, color_class, sort_order) VALUES (?, ?, ?)
        ''', (name, color, sort_order))
    
    # Insert default contract statuses
    default_contract_statuses = [
        ('draft', 'yellow', 1), ('active', 'green', 2),
        ('completed', 'blue', 3), ('cancelled', 'red', 4)
    ]
    for name, color, sort_order in default_contract_statuses:
        cursor.execute('''
            INSERT OR IGNORE INTO contract_statuses (name, color_class, sort_order) VALUES (?, ?, ?)
        ''', (name, color, sort_order))
    
    # Insert default system settings
    default_settings = [
        ('company_name', 'Contract Manager', 'Company name displayed in reports'),
        ('currency_symbol', '$', 'Default currency symbol'),
        ('currency_code', 'USD', 'Default currency code'),
        ('invoice_prefix', 'INV', 'Prefix for invoice numbers'),
        ('date_format', '%Y-%m-%d', 'Date format for display'),
        ('items_per_page', '20', 'Number of items per page in lists'),
        # Theme settings
        ('theme_mode', 'light', 'Theme mode: light, dark, system'),
        ('theme_color', 'purple', 'Theme color: purple, blue, green, dark'),
        ('font_size', 'medium', 'Font size: small, medium, large'),
        ('compact_mode', 'false', 'Compact mode: true, false')
    ]

    for key, value, description in default_settings:
        cursor.execute('''
            INSERT OR IGNORE INTO system_settings (setting_key, setting_value, description) VALUES (?, ?, ?)
        ''', (key, value, description))


    conn.commit()
    conn.close()


# ============ SETTINGS MANAGEMENT FUNCTIONS ============
def get_user_theme(user_id):
    """Get user's theme preferences"""
    conn = get_db_connection()
    theme = conn.execute('''
        SELECT theme_mode, theme_color, font_size, compact_mode 
        FROM user_theme_preferences 
        WHERE user_id = ?
    ''', (user_id,)).fetchone()
    
    if not theme:
        # Return defaults
        theme = {
            'theme_mode': 'light',
            'theme_color': 'purple',
            'font_size': 'medium',
            'compact_mode': 0
        }
    conn.close()
    return theme

def save_user_theme(user_id, theme_mode, theme_color, font_size, compact_mode):
    """Save user's theme preferences"""
    conn = get_db_connection()
    conn.execute('''
        INSERT OR REPLACE INTO user_theme_preferences 
        (user_id, theme_mode, theme_color, font_size, compact_mode, updated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    ''', (user_id, theme_mode, theme_color, font_size, compact_mode))
    conn.commit()
    conn.close()
    
def get_setting(key, default=None):
    """Get a system setting value"""
    conn = get_db_connection()
    result = conn.execute('SELECT setting_value FROM system_settings WHERE setting_key = ?', (key,)).fetchone()
    conn.close()
    return result['setting_value'] if result else default

def update_setting(key, value):
    """Update a system setting"""
    conn = get_db_connection()
    conn.execute('''
        UPDATE system_settings SET setting_value = ?, updated_at = CURRENT_TIMESTAMP
        WHERE setting_key = ?
    ''', (value, key))
    conn.commit()
    conn.close()

def get_expense_categories(active_only=True):
    """Get all expense categories"""
    conn = get_db_connection()
    query = 'SELECT * FROM expense_categories'
    if active_only:
        query += ' WHERE is_active = 1'
    query += ' ORDER BY sort_order, name'
    categories = conn.execute(query).fetchall()
    conn.close()
    return categories

def add_expense_category(name):
    """Add a new expense category"""
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO expense_categories (name, sort_order) VALUES (?, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM expense_categories))', (name,))
        conn.commit()
        return True, "Category added"
    except sqlite3.IntegrityError:
        return False, "Category already exists"
    finally:
        conn.close()

def delete_expense_category(category_id):
    """Delete an expense category"""
    conn = get_db_connection()
    conn.execute('DELETE FROM expense_categories WHERE id = ?', (category_id,))
    conn.commit()
    conn.close()
    return True

def get_payment_methods(active_only=True):
    """Get all payment methods"""
    conn = get_db_connection()
    query = 'SELECT * FROM payment_methods'
    if active_only:
        query += ' WHERE is_active = 1'
    query += ' ORDER BY sort_order, name'
    methods = conn.execute(query).fetchall()
    conn.close()
    return methods

def add_payment_method(name, requires_details):
    """Add a new payment method"""
    conn = get_db_connection()
    try:
        conn.execute('''
            INSERT INTO payment_methods (name, requires_details, sort_order) 
            VALUES (?, ?, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM payment_methods))
        ''', (name, requires_details))
        conn.commit()
        return True, "Payment method added"
    except sqlite3.IntegrityError:
        return False, "Payment method already exists"
    finally:
        conn.close()

def delete_payment_method(method_id):
    """Delete a payment method"""
    conn = get_db_connection()
    conn.execute('DELETE FROM payment_methods WHERE id = ?', (method_id,))
    conn.commit()
    conn.close()
    return True

def get_project_statuses():
    """Get all project statuses"""
    conn = get_db_connection()
    statuses = conn.execute('SELECT * FROM project_statuses ORDER BY sort_order').fetchall()
    conn.close()
    return statuses

def add_project_status(name, color_class):
    """Add a new project status"""
    conn = get_db_connection()
    try:
        conn.execute('''
            INSERT INTO project_statuses (name, color_class, sort_order) 
            VALUES (?, ?, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM project_statuses))
        ''', (name, color_class))
        conn.commit()
        return True, "Status added"
    except sqlite3.IntegrityError:
        return False, "Status already exists"
    finally:
        conn.close()

def delete_project_status(status_id):
    """Delete a project status"""
    conn = get_db_connection()
    conn.execute('DELETE FROM project_statuses WHERE id = ?', (status_id,))
    conn.commit()
    conn.close()
    return True

def get_contract_statuses():
    """Get all contract statuses"""
    conn = get_db_connection()
    statuses = conn.execute('SELECT * FROM contract_statuses ORDER BY sort_order').fetchall()
    conn.close()
    return statuses

def add_contract_status(name, color_class):
    """Add a new contract status"""
    conn = get_db_connection()
    try:
        conn.execute('''
            INSERT INTO contract_statuses (name, color_class, sort_order) 
            VALUES (?, ?, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM contract_statuses))
        ''', (name, color_class))
        conn.commit()
        return True, "Status added"
    except sqlite3.IntegrityError:
        return False, "Status already exists"
    finally:
        conn.close()

def delete_contract_status(status_id):
    """Delete a contract status"""
    conn = get_db_connection()
    conn.execute('DELETE FROM contract_statuses WHERE id = ?', (status_id,))
    conn.commit()
    conn.close()
    return True

# ============ END SETTINGS MANAGEMENT FUNCTIONS ============



class User(UserMixin):
    """User model class"""
    
    def __init__(self, user_data):
        self.id = user_data['id']
        self.username = user_data['username']
        self.email = user_data['email']
        self.password_hash = user_data['password_hash']
        self.role = user_data['role']
        # Handle is_active safely - check if column exists in the row
        try:
            self.is_active = user_data['is_active'] if 'is_active' in user_data.keys() else True
        except:
            self.is_active = True
        self.created_at = user_data['created_at'] if 'created_at' in user_data.keys() else None
    
    @staticmethod
    def get(user_id):
        """Get user by ID"""
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()
        return User(user) if user else None
    
    @staticmethod
    def get_by_username(username):
        """Get user by username"""
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        return User(user) if user else None
    
    @staticmethod
    def get_by_email(email):
        """Get user by email"""
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        return User(user) if user else None
    
    def has_permission(self, action, resource_type, resource_owner_id=None):
        """Check if user has permission for specific action"""
        if self.role == 'admin':
            return True
        elif self.role == 'manager':
            if action in ['create', 'update', 'delete']:
                return resource_owner_id == self.id
            return True
        elif self.role == 'viewer':
            return action == 'read'
        return False


class Contract:
    """Contract model with CRUD operations"""
    
    @staticmethod
    def create(data):
        """Create new contract"""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO contracts (user_id, contract_number, client_name, client_email, 
                                  client_phone, contract_value, start_date, end_date, 
                                  status, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (data['user_id'], data['contract_number'], data['client_name'], 
              data.get('client_email'), data.get('client_phone'), 
              data.get('contract_value', 0), data['start_date'], 
              data.get('end_date'), data.get('status', 'active'), 
              data.get('description')))
        contract_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # Log audit
        Contract._log_audit(data['user_id'], 'CREATE', 'contracts', contract_id, str(data))
        return contract_id
    
    @staticmethod
    def get_by_id(contract_id):
        """Get contract by ID with project counts and financials"""
        conn = get_db_connection()
        contract = conn.execute('''
            SELECT c.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM projects WHERE contract_id = c.id) as project_count,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues r 
                    JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures e 
                    JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            JOIN users u ON c.user_id = u.id
            WHERE c.id = ?
        ''', (contract_id,)).fetchone()
        conn.close()
        return contract
    
    @staticmethod
    def get_by_user(user_id, role=None, status=None):
        """Get contracts based on user role and filters"""
        conn = get_db_connection()
        query = '''
            SELECT c.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM projects WHERE contract_id = c.id) as project_count,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues r 
                    JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures e 
                    JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            JOIN users u ON c.user_id = u.id
            WHERE 1=1
        '''
        params = []
        
        if role != 'admin':
            query += ' AND c.user_id = ?'
            params.append(user_id)
        
        if status:
            query += ' AND c.status = ?'
            params.append(status)
        
        query += ' ORDER BY c.created_at DESC'
        
        contracts = conn.execute(query, params).fetchall()
        conn.close()
        return contracts
    
    @staticmethod
    def update(contract_id, data, user_id):
        """Update contract"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get old values for audit
        old = conn.execute('SELECT * FROM contracts WHERE id = ?', (contract_id,)).fetchone()
        
        update_fields = []
        params = []
        for field in ['client_name', 'client_email', 'client_phone', 'contract_value', 
                      'start_date', 'end_date', 'status', 'description']:
            if field in data:
                update_fields.append(f"{field} = ?")
                params.append(data[field])
        
        if update_fields:
            params.append(datetime.now())
            params.append(contract_id)
            cursor.execute(f'''
                UPDATE contracts 
                SET {', '.join(update_fields)}, updated_at = ?
                WHERE id = ?
            ''', params)
            conn.commit()
            
            # Log audit - convert Row objects to dict safely
            new = conn.execute('SELECT * FROM contracts WHERE id = ?', (contract_id,)).fetchone()
            changes = {}
            if old and new:
                # Convert Row to dict for comparison
                old_dict = {key: old[key] for key in old.keys()}
                new_dict = {key: new[key] for key in new.keys()}
                for key in old_dict.keys():
                    if old_dict[key] != new_dict[key]:
                        changes[key] = {'old': str(old_dict[key]), 'new': str(new_dict[key])}
            Contract._log_audit(user_id, 'UPDATE', 'contracts', contract_id, str(changes) if changes else 'No changes')
        
        conn.close()
        return True
    
    @staticmethod
    def delete(contract_id, user_id):
        """Delete contract (cascades to projects, revenues, expenditures)"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Log before deletion
        contract = conn.execute('SELECT * FROM contracts WHERE id = ?', (contract_id,)).fetchone()
        Contract._log_audit(user_id, 'DELETE', 'contracts', contract_id, str(dict(contract)) if contract else '')
        
        cursor.execute('DELETE FROM contracts WHERE id = ?', (contract_id,))
        conn.commit()
        conn.close()
        return True
    
    @staticmethod
    def _log_audit(user_id, action, table_name, record_id, changes):
        """Internal audit logging"""
        try:
            conn = get_db_connection()
            conn.execute('''
                INSERT INTO audit_log (user_id, action, table_name, record_id, changes)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, action, table_name, record_id, changes))
            conn.commit()
            conn.close()
        except:
            pass  # Don't let audit failure break main functionality


class Project:
    """Project model with CRUD operations"""
    
    @staticmethod
    def create(data):
        """Create new project"""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO projects (contract_id, project_name, description, planned_budget, 
                                  actual_budget, status, start_date, end_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (data['contract_id'], data['project_name'], data.get('description'), 
              data.get('planned_budget', 0), 0, data.get('status', 'planning'), 
              data.get('start_date'), data.get('end_date')))
        project_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return project_id
    
    @staticmethod
    def get_by_id(project_id):
        """Get project with financial summary"""
        conn = get_db_connection()
        project = conn.execute('''
            SELECT p.*, c.contract_number, c.client_name,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense,
                   ((SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) - 
                    (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id)) as profit
            FROM projects p
            JOIN contracts c ON p.contract_id = c.id
            WHERE p.id = ?
        ''', (project_id,)).fetchone()
        conn.close()
        return project
    
    @staticmethod
    def get_by_contract(contract_id):
        """Get all projects for a contract"""
        conn = get_db_connection()
        projects = conn.execute('''
            SELECT p.*,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense
            FROM projects p
            WHERE p.contract_id = ?
            ORDER BY p.created_at DESC
        ''', (contract_id,)).fetchall()
        conn.close()
        return projects
    
    @staticmethod
    def update(project_id, data):
        """Update project"""
        conn = get_db_connection()
        cursor = conn.cursor()
        
        update_fields = []
        params = []
        for field in ['project_name', 'description', 'planned_budget', 'status', 
                      'start_date', 'end_date']:
            if field in data:
                update_fields.append(f"{field} = ?")
                params.append(data[field])
        
        if update_fields:
            params.append(datetime.now())
            params.append(project_id)
            cursor.execute(f'''
                UPDATE projects 
                SET {', '.join(update_fields)}, updated_at = ?
                WHERE id = ?
            ''', params)
            conn.commit()
        
        conn.close()
        return True
    
    @staticmethod
    def delete(project_id):
        """Delete project"""
        conn = get_db_connection()
        conn.execute('DELETE FROM projects WHERE id = ?', (project_id,))
        conn.commit()
        conn.close()
        return True
    
    @staticmethod
    def get_financial_summary(project_id):
        """Get detailed financial breakdown for a project"""
        conn = get_db_connection()
        
        revenues = conn.execute('''
            SELECT * FROM revenues WHERE project_id = ? ORDER BY revenue_date DESC
        ''', (project_id,)).fetchall()
        
        expenditures = conn.execute('''
            SELECT * FROM expenditures WHERE project_id = ? ORDER BY expense_date DESC
        ''', (project_id,)).fetchall()
        
        conn.close()
        return {'revenues': revenues, 'expenditures': expenditures}


class Revenue:
    """Revenue model"""
    
    @staticmethod
    def create(data):
        """Record revenue"""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO revenues (project_id, amount, revenue_date, description, 
                                  payment_method, invoice_number, received_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (data['project_id'], data['amount'], data['revenue_date'], 
              data.get('description'), data.get('payment_method'), 
              data.get('invoice_number'), data.get('received_by')))
        
        # Update project actual budget
        project = conn.execute('SELECT actual_budget FROM projects WHERE id = ?', 
                               (data['project_id'],)).fetchone()
        conn.execute('''
            UPDATE projects SET actual_budget = actual_budget + ?, updated_at = ?
            WHERE id = ?
        ''', (data['amount'], datetime.now(), data['project_id']))
        
        revenue_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return revenue_id
    
    @staticmethod
    def delete(revenue_id, project_id):
        """Delete revenue"""
        conn = get_db_connection()
        
        # Get amount before deletion
        revenue = conn.execute('SELECT amount FROM revenues WHERE id = ?', (revenue_id,)).fetchone()
        if revenue:
            conn.execute('''
                UPDATE projects SET actual_budget = actual_budget - ?, updated_at = ?
                WHERE id = ?
            ''', (revenue['amount'], datetime.now(), project_id))
            conn.execute('DELETE FROM revenues WHERE id = ?', (revenue_id,))
        
        conn.commit()
        conn.close()
        return True


class Expenditure:
    """Expenditure model"""
    
    @staticmethod
    def create(data):
        """Record expenditure"""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO expenditures (project_id, amount, expense_date, category, 
                                      description, vendor_name, receipt_ref, approved_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (data['project_id'], data['amount'], data['expense_date'], 
              data.get('category'), data['description'], data.get('vendor_name'), 
              data.get('receipt_ref'), data.get('approved_by')))
        
        # Update project actual budget (expenses increase actual cost)
        conn.execute('''
            UPDATE projects SET actual_budget = actual_budget + ?, updated_at = ?
            WHERE id = ?
        ''', (data['amount'], datetime.now(), data['project_id']))
        
        expenditure_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return expenditure_id
    
    @staticmethod
    def delete(expenditure_id, project_id):
        """Delete expenditure"""
        conn = get_db_connection()
        
        expenditure = conn.execute('SELECT amount FROM expenditures WHERE id = ?', 
                                   (expenditure_id,)).fetchone()
        if expenditure:
            conn.execute('''
                UPDATE projects SET actual_budget = actual_budget - ?, updated_at = ?
                WHERE id = ?
            ''', (expenditure['amount'], datetime.now(), project_id))
            conn.execute('DELETE FROM expenditures WHERE id = ?', (expenditure_id,))
        
        conn.commit()
        conn.close()
        return True


# This is the missing function - add this at the end of models.py
def get_dashboard_stats(user_id, role):
    """Get dashboard statistics for a user"""
    conn = get_db_connection()
    
    if role == 'admin':
        where_clause = "1=1"
        params = ()
    else:
        where_clause = "c.user_id = ?"
        params = (user_id,)
    
    # Total contracts
    result = conn.execute(f'''
        SELECT COUNT(*) as count FROM contracts c WHERE {where_clause}
    ''', params).fetchone()
    total_contracts = result['count'] if result else 0
    
    # Active contracts
    result = conn.execute(f'''
        SELECT COUNT(*) as count FROM contracts c 
        WHERE {where_clause} AND c.status = 'active'
    ''', params).fetchone()
    active_contracts = result['count'] if result else 0
    
    # Total revenue (all projects across user's contracts)
    result = conn.execute(f'''
        SELECT COALESCE(SUM(r.amount), 0) as total 
        FROM revenues r
        JOIN projects p ON r.project_id = p.id
        JOIN contracts c ON p.contract_id = c.id
        WHERE {where_clause}
    ''', params).fetchone()
    total_revenue = float(result['total']) if result and result['total'] else 0.0
    
    # Total expenditure
    result = conn.execute(f'''
        SELECT COALESCE(SUM(e.amount), 0) as total 
        FROM expenditures e
        JOIN projects p ON e.project_id = p.id
        JOIN contracts c ON p.contract_id = c.id
        WHERE {where_clause}
    ''', params).fetchone()
    total_expense = float(result['total']) if result and result['total'] else 0.0
    
    # Recent contracts (last 5) with financial data
    if role == 'admin':
        recent_contracts = conn.execute('''
            SELECT 
                c.*, 
                u.username as owner_name,
                (SELECT COUNT(*) FROM projects WHERE contract_id = c.id) as project_count,
                (SELECT COALESCE(SUM(r.amount), 0) FROM revenues r 
                 JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                (SELECT COALESCE(SUM(e.amount), 0) FROM expenditures e 
                 JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            JOIN users u ON c.user_id = u.id
            ORDER BY c.created_at DESC LIMIT 5
        ''').fetchall()
    else:
        recent_contracts = conn.execute('''
            SELECT 
                c.*, 
                u.username as owner_name,
                (SELECT COUNT(*) FROM projects WHERE contract_id = c.id) as project_count,
                (SELECT COALESCE(SUM(r.amount), 0) FROM revenues r 
                 JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                (SELECT COALESCE(SUM(e.amount), 0) FROM expenditures e 
                 JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            JOIN users u ON c.user_id = u.id
            WHERE c.user_id = ?
            ORDER BY c.created_at DESC LIMIT 5
        ''', (user_id,)).fetchall()
    
    # Recent transactions (last 5)
    if role == 'admin':
        recent_transactions = conn.execute('''
            SELECT 
                'revenue' as type,
                r.id,
                r.amount,
                r.revenue_date as date,
                r.description,
                p.project_name,
                c.contract_number
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            UNION ALL
            SELECT 
                'expense' as type,
                e.id,
                e.amount,
                e.expense_date as date,
                e.description,
                p.project_name,
                c.contract_number
            FROM expenditures e
            JOIN projects p ON e.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            ORDER BY date DESC LIMIT 5
        ''').fetchall()
    else:
        recent_transactions = conn.execute('''
            SELECT 
                'revenue' as type,
                r.id,
                r.amount,
                r.revenue_date as date,
                r.description,
                p.project_name,
                c.contract_number
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE c.user_id = ?
            UNION ALL
            SELECT 
                'expense' as type,
                e.id,
                e.amount,
                e.expense_date as date,
                e.description,
                p.project_name,
                c.contract_number
            FROM expenditures e
            JOIN projects p ON e.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE c.user_id = ?
            ORDER BY date DESC LIMIT 5
        ''', (user_id, user_id)).fetchall()
    
    # Profit by month (last 6 months)
    if role == 'admin':
        profit_by_month = conn.execute('''
            SELECT 
                strftime('%Y-%m', revenue_date) as month,
                COALESCE(SUM(amount), 0) as revenue,
                0 as expense
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            GROUP BY month
            ORDER BY month DESC LIMIT 6
        ''').fetchall()
    else:
        profit_by_month = conn.execute('''
            SELECT 
                strftime('%Y-%m', revenue_date) as month,
                COALESCE(SUM(amount), 0) as revenue,
                0 as expense
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE c.user_id = ?
            GROUP BY month
            ORDER BY month DESC LIMIT 6
        ''', (user_id,)).fetchall()
    
    conn.close()
    
    # Convert any None values to 0 for calculations
    total_revenue = total_revenue if total_revenue else 0.0
    total_expense = total_expense if total_expense else 0.0
    

    return {
        'total_contracts': total_contracts,
        'active_contracts': active_contracts,
        'total_revenue': total_revenue,
        'total_expense': total_expense,
        'total_profit': total_revenue - total_expense,
        'recent_contracts': recent_contracts,
        'profit_by_month': profit_by_month,
        'recent_transactions': recent_transactions
    }

def generate_invoice_number(project_id=None):
    """Generate a sequential invoice number with format: INV-YYYY-XXXXX"""
    from datetime import datetime
    
    current_year = datetime.now().year
    conn = get_db_connection()
    
    # Get or create sequence for this year
    sequence = conn.execute('''
        INSERT OR IGNORE INTO invoice_sequences (year, last_number) 
        VALUES (?, 0)
        RETURNING *
    ''', (current_year,)).fetchone()
    
    if not sequence:
        sequence = conn.execute('''
            SELECT * FROM invoice_sequences WHERE year = ?
        ''', (current_year,)).fetchone()
    
    # Increment the counter
    new_number = sequence['last_number'] + 1
    conn.execute('''
        UPDATE invoice_sequences 
        SET last_number = ? 
        WHERE year = ?
    ''', (new_number, current_year))
    
    # Format: INV-2024-00123
    invoice_number = f"INV-{current_year}-{new_number:05d}"
    
    conn.commit()
    conn.close()
     
    return invoice_number

def migrate_expense_payment_method():
    """Add payment_method column to expenditures table if it doesn't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if payment_method column exists
    cursor.execute("PRAGMA table_info(expenditures)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    
    if 'payment_method' not in existing_columns:
        try:
            cursor.execute('ALTER TABLE expenditures ADD COLUMN payment_method TEXT DEFAULT "other"')
            print("Added payment_method column to expenditures table")
        except Exception as e:
            print(f"Could not add payment_method column: {e}")
    
    conn.commit()
    conn.close()
    
def migrate_database():
    """Add new columns to existing tables if they don't exist"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check and add missing columns to revenues table
    cursor.execute("PRAGMA table_info(revenues)")
    existing_columns = [column[1] for column in cursor.fetchall()]
    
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
                print(f"Added column '{col_name}' to revenues table")
            except Exception as e:
                print(f"Could not add column '{col_name}': {e}")
    
    conn.commit()
    conn.close()

def migrate_payment_method():
    """Update existing database to include mobile_money in payment_method constraint"""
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
        
        # Copy data
        cursor.execute('INSERT INTO revenues_temp SELECT * FROM revenues')
        
        # Swap tables
        cursor.execute('DROP TABLE revenues')
        cursor.execute('ALTER TABLE revenues_temp RENAME TO revenues')
        
        conn.commit()
        print("Payment method constraint updated to include mobile_money")
    except Exception as e:
        print(f"Migration note: {e}")
        conn.rollback()
    finally:
        conn.close()

