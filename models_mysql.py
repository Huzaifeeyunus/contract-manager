"""
Database models and schema for Contract Manager - MySQL Version
"""

import pymysql
import pymysql.cursors
import json
from datetime import datetime
from flask_login import UserMixin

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

def init_db():
    """Initialize database with all required tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INT PRIMARY KEY AUTO_INCREMENT,
        username VARCHAR(100) UNIQUE NOT NULL,
        email VARCHAR(255) UNIQUE NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        role ENUM('admin', 'manager', 'viewer') NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        first_name VARCHAR(100),
        last_name VARCHAR(100),
        phone VARCHAR(50),
        profile_picture VARCHAR(500),
        bio TEXT,
        department VARCHAR(100),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_login TIMESTAMP NULL
    )
    ''')
    
    # Contracts table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contracts (
        id INT PRIMARY KEY AUTO_INCREMENT,
        user_id INT NOT NULL,
        contract_number VARCHAR(50) UNIQUE NOT NULL,
        client_name VARCHAR(255) NOT NULL,
        client_email VARCHAR(255),
        client_phone VARCHAR(50),
        contract_value DECIMAL(15,2) DEFAULT 0,
        start_date DATE NOT NULL,
        end_date DATE,
        status ENUM('draft', 'active', 'completed', 'cancelled') DEFAULT 'active',
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')
    
    # Projects table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS projects (
        id INT PRIMARY KEY AUTO_INCREMENT,
        contract_id INT NOT NULL,
        project_name VARCHAR(255) NOT NULL,
        description TEXT,
        planned_budget DECIMAL(15,2) DEFAULT 0,
        actual_budget DECIMAL(15,2) DEFAULT 0,
        status ENUM('planning', 'in_progress', 'completed', 'on_hold') DEFAULT 'planning',
        start_date DATE,
        end_date DATE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
    )
    ''')
    
    # Invoice sequences table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS invoice_sequences (
        id INT PRIMARY KEY AUTO_INCREMENT,
        year INT NOT NULL,
        last_number INT DEFAULT 0,
        UNIQUE KEY(year)
    )
    ''')
    
    # Revenues table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS revenues (
        id INT PRIMARY KEY AUTO_INCREMENT,
        project_id INT NOT NULL,
        amount DECIMAL(15,2) NOT NULL CHECK(amount > 0),
        revenue_date DATE NOT NULL,
        description TEXT,
        payment_method ENUM('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other'),
        bank_name VARCHAR(255),
        account_number VARCHAR(100),
        transaction_reference VARCHAR(255),
        check_number VARCHAR(100),
        check_date DATE,
        issuing_bank VARCHAR(255),
        mobile_provider VARCHAR(100),
        mobile_number VARCHAR(50),
        mobile_transaction_id VARCHAR(255),
        invoice_number VARCHAR(100),
        received_by INT,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
        FOREIGN KEY (received_by) REFERENCES users(id)
    )
    ''')
    
    # Expenditures table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expenditures (
        id INT PRIMARY KEY AUTO_INCREMENT,
        project_id INT NOT NULL,
        amount DECIMAL(15,2) NOT NULL CHECK(amount > 0),
        expense_date DATE NOT NULL,
        category ENUM('labor', 'materials', 'equipment', 'software', 'travel', 'marketing', 'admin', 'other'),
        description TEXT NOT NULL,
        vendor_name VARCHAR(255),
        payment_method ENUM('cash', 'bank_transfer', 'check', 'credit_card', 'mobile_money', 'other'),
        receipt_ref VARCHAR(255),
        approved_by INT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
        FOREIGN KEY (approved_by) REFERENCES users(id)
    )
    ''')
    
    # Audit log table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS audit_log (
        id INT PRIMARY KEY AUTO_INCREMENT,
        user_id INT,
        action VARCHAR(50) NOT NULL,
        table_name VARCHAR(100),
        record_id INT,
        changes TEXT,
        ip_address VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    # User Theme Preferences table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_theme_preferences (
        id INT PRIMARY KEY AUTO_INCREMENT,
        user_id INT NOT NULL UNIQUE,
        theme_mode VARCHAR(20) DEFAULT 'light',
        theme_color VARCHAR(20) DEFAULT 'purple',
        font_size VARCHAR(20) DEFAULT 'medium',
        compact_mode BOOLEAN DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    ''')
    
    # System settings table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS system_settings (
        id INT PRIMARY KEY AUTO_INCREMENT,
        setting_key VARCHAR(100) UNIQUE NOT NULL,
        setting_value TEXT,
        description TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    )
    ''')
    
    # Expense Categories table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS expense_categories (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) UNIQUE NOT NULL,
        is_active BOOLEAN DEFAULT 1,
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Payment Methods table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS payment_methods (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) UNIQUE NOT NULL,
        requires_details BOOLEAN DEFAULT 0,
        is_active BOOLEAN DEFAULT 1,
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Project Statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS project_statuses (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) UNIQUE NOT NULL,
        color_class VARCHAR(50) DEFAULT 'gray',
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Contract Statuses table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS contract_statuses (
        id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) UNIQUE NOT NULL,
        color_class VARCHAR(50) DEFAULT 'gray',
        sort_order INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # Create indexes
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_contracts_user ON contracts(user_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_projects_contract ON projects(contract_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_revenues_project ON revenues(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_expenditures_project ON expenditures(project_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_revenues_date ON revenues(revenue_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_expenditures_date ON expenditures(expense_date)')
    
    # Insert default data
    cursor.execute("INSERT IGNORE INTO expense_categories (name, sort_order) VALUES ('labor',1), ('materials',2), ('equipment',3), ('software',4), ('travel',5), ('marketing',6), ('admin',7), ('other',8)")
    cursor.execute("INSERT IGNORE INTO payment_methods (name, requires_details, sort_order) VALUES ('cash',0,1), ('bank_transfer',1,2), ('check',1,3), ('credit_card',0,4), ('mobile_money',1,5), ('other',0,6)")
    cursor.execute("INSERT IGNORE INTO project_statuses (name, color_class, sort_order) VALUES ('planning','yellow',1), ('in_progress','blue',2), ('completed','green',3), ('on_hold','red',4)")
    cursor.execute("INSERT IGNORE INTO contract_statuses (name, color_class, sort_order) VALUES ('draft','yellow',1), ('active','green',2), ('completed','blue',3), ('cancelled','red',4)")
    cursor.execute("INSERT IGNORE INTO system_settings (setting_key, setting_value, description) VALUES ('company_name','Contract Manager','Company name'), ('currency_symbol','$','Default currency'), ('currency_code','USD','Currency code'), ('invoice_prefix','INV','Invoice prefix'), ('date_format','%Y-%m-%d','Date format'), ('items_per_page','20','Items per page'), ('theme_mode','light','Theme mode'), ('theme_color','purple','Theme color'), ('font_size','medium','Font size'), ('compact_mode','false','Compact mode')")
    
    conn.commit()
    cursor.close()
    conn.close()
    print("✅ MySQL database initialized successfully!")

# ============ SETTINGS MANAGEMENT FUNCTIONS ============

def get_user_theme(user_id):
    """Get user's theme preferences"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT theme_mode, theme_color, font_size, compact_mode FROM user_theme_preferences WHERE user_id = %s', (user_id,))
    theme = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not theme:
        theme = {
            'theme_mode': 'light',
            'theme_color': 'purple',
            'font_size': 'medium',
            'compact_mode': 0
        }
    return theme

def save_user_theme(user_id, theme_mode, theme_color, font_size, compact_mode):
    """Save user's theme preferences"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO user_theme_preferences (user_id, theme_mode, theme_color, font_size, compact_mode, updated_at)
        VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON DUPLICATE KEY UPDATE
        theme_mode = VALUES(theme_mode),
        theme_color = VALUES(theme_color),
        font_size = VALUES(font_size),
        compact_mode = VALUES(compact_mode),
        updated_at = CURRENT_TIMESTAMP
    ''', (user_id, theme_mode, theme_color, font_size, compact_mode))
    conn.commit()
    cursor.close()
    conn.close()

def get_setting(key, default=None):
    """Get a system setting value"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT setting_value FROM system_settings WHERE setting_key = %s', (key,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result['setting_value'] if result else default

def update_setting(key, value):
    """Update a system setting"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE system_settings SET setting_value = %s, updated_at = CURRENT_TIMESTAMP WHERE setting_key = %s', (value, key))
    conn.commit()
    cursor.close()
    conn.close()

def get_expense_categories(active_only=True):
    """Get all expense categories"""
    conn = get_db_connection()
    cursor = conn.cursor()
    query = 'SELECT * FROM expense_categories'
    if active_only:
        query += ' WHERE is_active = 1'
    query += ' ORDER BY sort_order, name'
    cursor.execute(query)
    categories = cursor.fetchall()
    cursor.close()
    conn.close()
    return categories

def add_expense_category(name):
    """Add a new expense category"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO expense_categories (name, sort_order) VALUES (%s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM expense_categories))', (name,))
        conn.commit()
        cursor.close()
        conn.close()
        return True, "Category added"
    except Exception as e:
        cursor.close()
        conn.close()
        return False, str(e)

def delete_expense_category(category_id):
    """Delete an expense category"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM expense_categories WHERE id = %s', (category_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True

def get_payment_methods(active_only=True):
    """Get all payment methods"""
    conn = get_db_connection()
    cursor = conn.cursor()
    query = 'SELECT * FROM payment_methods'
    if active_only:
        query += ' WHERE is_active = 1'
    query += ' ORDER BY sort_order, name'
    cursor.execute(query)
    methods = cursor.fetchall()
    cursor.close()
    conn.close()
    return methods

def add_payment_method(name, requires_details):
    """Add a new payment method"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO payment_methods (name, requires_details, sort_order) 
            VALUES (%s, %s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM payment_methods))
        ''', (name, requires_details))
        conn.commit()
        cursor.close()
        conn.close()
        return True, "Payment method added"
    except Exception as e:
        cursor.close()
        conn.close()
        return False, str(e)

def delete_payment_method(method_id):
    """Delete a payment method"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM payment_methods WHERE id = %s', (method_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True

def get_project_statuses():
    """Get all project statuses"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM project_statuses ORDER BY sort_order')
    statuses = cursor.fetchall()
    cursor.close()
    conn.close()
    return statuses

def add_project_status(name, color_class):
    """Add a new project status"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO project_statuses (name, color_class, sort_order) 
            VALUES (%s, %s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM project_statuses))
        ''', (name, color_class))
        conn.commit()
        cursor.close()
        conn.close()
        return True, "Status added"
    except Exception as e:
        cursor.close()
        conn.close()
        return False, str(e)

def delete_project_status(status_id):
    """Delete a project status"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM project_statuses WHERE id = %s', (status_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True

def get_contract_statuses():
    """Get all contract statuses"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM contract_statuses ORDER BY sort_order')
    statuses = cursor.fetchall()
    cursor.close()
    conn.close()
    return statuses

def add_contract_status(name, color_class):
    """Add a new contract status"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO contract_statuses (name, color_class, sort_order) 
            VALUES (%s, %s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM contract_statuses))
        ''', (name, color_class))
        conn.commit()
        cursor.close()
        conn.close()
        return True, "Status added"
    except Exception as e:
        cursor.close()
        conn.close()
        return False, str(e)

def delete_contract_status(status_id):
    """Delete a contract status"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM contract_statuses WHERE id = %s', (status_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return True

def generate_invoice_number(project_id=None):
    """Generate a sequential invoice number with format: INV-YYYY-XXXXX"""
    from datetime import datetime
    
    current_year = datetime.now().year
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, year, last_number FROM invoice_sequences WHERE year = %s', (current_year,))
    sequence = cursor.fetchone()
    
    if not sequence:
        cursor.execute('INSERT INTO invoice_sequences (year, last_number) VALUES (%s, 0)', (current_year,))
        conn.commit()
        last_number = 0
    else:
        last_number = sequence['last_number']
    
    new_number = last_number + 1
    cursor.execute('UPDATE invoice_sequences SET last_number = %s WHERE year = %s', (new_number, current_year))
    
    invoice_number = f"INV-{current_year}-{new_number:05d}"
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return invoice_number

def get_dashboard_stats(user_id, role):
    """Get dashboard statistics for a user"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if role == 'admin':
        where_clause = "1=1"
        params = ()
    else:
        where_clause = "c.user_id = %s"
        params = (user_id,)
    
    # Total contracts
    cursor.execute(f'SELECT COUNT(*) as count FROM contracts c WHERE {where_clause}', params)
    result = cursor.fetchone()
    total_contracts = result['count'] if result else 0
    
    # Active contracts
    cursor.execute(f'SELECT COUNT(*) as count FROM contracts c WHERE {where_clause} AND c.status = "active"', params)
    result = cursor.fetchone()
    active_contracts = result['count'] if result else 0
    
    # Total revenue
    cursor.execute(f'''
        SELECT COALESCE(SUM(r.amount), 0) as total 
        FROM revenues r
        JOIN projects p ON r.project_id = p.id
        JOIN contracts c ON p.contract_id = c.id
        WHERE {where_clause}
    ''', params)
    result = cursor.fetchone()
    total_revenue = float(result['total']) if result and result['total'] else 0.0
    
    # Total expenditure
    cursor.execute(f'''
        SELECT COALESCE(SUM(e.amount), 0) as total 
        FROM expenditures e
        JOIN projects p ON e.project_id = p.id
        JOIN contracts c ON p.contract_id = c.id
        WHERE {where_clause}
    ''', params)
    result = cursor.fetchone()
    total_expense = float(result['total']) if result and result['total'] else 0.0
    
    cursor.close()
    conn.close()
    
    return {
        'total_contracts': total_contracts,
        'active_contracts': active_contracts,
        'total_revenue': total_revenue,
        'total_expense': total_expense,
        'total_profit': total_revenue - total_expense
    }

# ============ USER MODEL ============

class User(UserMixin):
    """User model class"""
    
    def __init__(self, user_data):
        self.id = user_data['id']
        self.username = user_data['username']
        self.email = user_data['email']
        self.password_hash = user_data['password_hash']
        self.role = user_data['role']
        self.is_active = user_data.get('is_active', True)
        self.first_name = user_data.get('first_name', '')
        self.last_name = user_data.get('last_name', '')
        self.phone = user_data.get('phone', '')
        self.profile_picture = user_data.get('profile_picture', '')
        self.bio = user_data.get('bio', '')
        self.department = user_data.get('department', '')
        self.created_at = user_data.get('created_at')
    
    @staticmethod
    def get(user_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE id = %s', (user_id,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        return User(user) if user else None
    
    @staticmethod
    def get_by_username(username):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = %s', (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        return User(user) if user else None
    
    @staticmethod
    def get_by_email(email):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        return User(user) if user else None
    
    def get_id(self):
        return str(self.id)
    
    def is_authenticated(self):
        return True
    
    def is_active(self):
        return self.is_active
    
    def is_anonymous(self):
        return False
    
    def has_permission(self, action, resource_type, resource_owner_id=None):
        if self.role == 'admin':
            return True
        elif self.role == 'manager':
            if action in ['create', 'update', 'delete']:
                return resource_owner_id == self.id
            return True
        elif self.role == 'viewer':
            return action == 'read'
        return False

# ============ CONTRACT MODEL ============

class Contract:
    """Contract model with CRUD operations"""
    
    @staticmethod
    def create(data):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO contracts (user_id, contract_number, client_name, client_email, 
                                  client_phone, contract_value, start_date, end_date, 
                                  status, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ''', (data['user_id'], data['contract_number'], data['client_name'], 
              data.get('client_email'), data.get('client_phone'), 
              data.get('contract_value', 0), data['start_date'], 
              data.get('end_date'), data.get('status', 'active'), 
              data.get('description')))
        contract_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        return contract_id
    
    @staticmethod
    def get_by_id(contract_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT c.*, u.username as owner_name,
                   (SELECT COUNT(*) FROM projects WHERE contract_id = c.id) as project_count,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues r 
                    JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures e 
                    JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            JOIN users u ON c.user_id = u.id
            WHERE c.id = %s
        ''', (contract_id,))
        contract = cursor.fetchone()
        cursor.close()
        conn.close()
        return contract
    
    @staticmethod
    def get_by_user(user_id, role=None, status=None):
        conn = get_db_connection()
        cursor = conn.cursor()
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
            query += ' AND c.user_id = %s'
            params.append(user_id)
        
        if status:
            query += ' AND c.status = %s'
            params.append(status)
        
        query += ' ORDER BY c.created_at DESC'
        
        cursor.execute(query, params)
        contracts = cursor.fetchall()
        cursor.close()
        conn.close()
        return contracts
    
    @staticmethod
    def update(contract_id, data, user_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        update_fields = []
        params = []
        for field in ['client_name', 'client_email', 'client_phone', 'contract_value', 
                      'start_date', 'end_date', 'status', 'description']:
            if field in data:
                update_fields.append(f"{field} = %s")
                params.append(data[field])
        
        if update_fields:
            params.append(datetime.now())
            params.append(contract_id)
            cursor.execute(f'''
                UPDATE contracts 
                SET {', '.join(update_fields)}, updated_at = %s
                WHERE id = %s
            ''', params)
            conn.commit()
        
        cursor.close()
        conn.close()
        return True
    
    @staticmethod
    def delete(contract_id, user_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM contracts WHERE id = %s', (contract_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return True

# ============ PROJECT MODEL ============

class Project:
    """Project model with CRUD operations"""
    
    @staticmethod
    def create(data):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO projects (contract_id, project_name, description, planned_budget, 
                                  actual_budget, status, start_date, end_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ''', (data['contract_id'], data['project_name'], data.get('description'), 
              data.get('planned_budget', 0), 0, data.get('status', 'planning'), 
              data.get('start_date'), data.get('end_date')))
        project_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        return project_id
    
    @staticmethod
    def get_by_id(project_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT p.*, c.contract_number, c.client_name,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense
            FROM projects p
            JOIN contracts c ON p.contract_id = c.id
            WHERE p.id = %s
        ''', (project_id,))
        project = cursor.fetchone()
        cursor.close()
        conn.close()
        return project
    
    @staticmethod
    def get_by_contract(contract_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT p.*,
                   (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense
            FROM projects p
            WHERE p.contract_id = %s
            ORDER BY p.created_at DESC
        ''', (contract_id,))
        projects = cursor.fetchall()
        cursor.close()
        conn.close()
        return projects
    
    @staticmethod
    def update(project_id, data):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        update_fields = []
        params = []
        for field in ['project_name', 'description', 'planned_budget', 'status', 
                      'start_date', 'end_date']:
            if field in data:
                update_fields.append(f"{field} = %s")
                params.append(data[field])
        
        if update_fields:
            params.append(datetime.now())
            params.append(project_id)
            cursor.execute(f'''
                UPDATE projects 
                SET {', '.join(update_fields)}, updated_at = %s
                WHERE id = %s
            ''', params)
            conn.commit()
        
        cursor.close()
        conn.close()
        return True
    
    @staticmethod
    def delete(project_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM projects WHERE id = %s', (project_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return True
    
    @staticmethod
    def get_financial_summary(project_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM revenues WHERE project_id = %s ORDER BY revenue_date DESC', (project_id,))
        revenues = cursor.fetchall()
        
        cursor.execute('SELECT * FROM expenditures WHERE project_id = %s ORDER BY expense_date DESC', (project_id,))
        expenditures = cursor.fetchall()
        
        cursor.close()
        conn.close()
        return {'revenues': revenues, 'expenditures': expenditures}

# ============ REVENUE MODEL ============

class Revenue:
    """Revenue model"""
    
    @staticmethod
    def create(data):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO revenues (project_id, amount, revenue_date, description, 
                                  payment_method, invoice_number, received_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        ''', (data['project_id'], data['amount'], data['revenue_date'], 
              data.get('description'), data.get('payment_method'), 
              data.get('invoice_number'), data.get('received_by')))
        
        cursor.execute('''
            UPDATE projects SET actual_budget = actual_budget + %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        ''', (data['amount'], data['project_id']))
        
        revenue_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        return revenue_id
    
    @staticmethod
    def delete(revenue_id, project_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT amount FROM revenues WHERE id = %s', (revenue_id,))
        revenue = cursor.fetchone()
        if revenue:
            cursor.execute('''
                UPDATE projects SET actual_budget = actual_budget - %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            ''', (revenue['amount'], project_id))
            cursor.execute('DELETE FROM revenues WHERE id = %s', (revenue_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True

# ============ EXPENDITURE MODEL ============

class Expenditure:
    """Expenditure model"""
    
    @staticmethod
    def create(data):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO expenditures (project_id, amount, expense_date, category, 
                                      description, vendor_name, receipt_ref, approved_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ''', (data['project_id'], data['amount'], data['expense_date'], 
              data.get('category'), data['description'], data.get('vendor_name'), 
              data.get('receipt_ref'), data.get('approved_by')))
        
        cursor.execute('''
            UPDATE projects SET actual_budget = actual_budget + %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        ''', (data['amount'], data['project_id']))
        
        expenditure_id = cursor.lastrowid
        conn.commit()
        cursor.close()
        conn.close()
        return expenditure_id
    
    @staticmethod
    def delete(expenditure_id, project_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT amount FROM expenditures WHERE id = %s', (expenditure_id,))
        expenditure = cursor.fetchone()
        if expenditure:
            cursor.execute('''
                UPDATE projects SET actual_budget = actual_budget - %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            ''', (expenditure['amount'], project_id))
            cursor.execute('DELETE FROM expenditures WHERE id = %s', (expenditure_id,))
        
        conn.commit()
        cursor.close()
        conn.close()
        return True