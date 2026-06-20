"""
Authentication and user management
"""

import os

from flask import session, flash, redirect, url_for
from flask_login import LoginManager, login_user, logout_user, current_user
from flask_bcrypt import Bcrypt

DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
if DB_TYPE == 'mysql':
    from models_mysql import get_db_connection
else:
    from models_sqlite import get_db_connection 

import re

bcrypt = Bcrypt()

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    user_data = conn.execute('SELECT * FROM users WHERE id = ?', (int(user_id),)).fetchone()
    conn.close()
    
    if user_data:
        # Convert to dict and create user wrapper
        user_dict = {key: user_data[key] for key in user_data.keys()}
        
        class UserWrapper:
            def __init__(self, data):
                self.id = data['id']
                self.username = data['username']
                self.email = data['email']
                self.password_hash = data['password_hash']
                self.role = data['role']
                self.is_active = data.get('is_active', True)
                self.created_at = data.get('created_at')
                # Profile fields
                self.first_name = data.get('first_name', '')
                self.last_name = data.get('last_name', '')
                self.phone = data.get('phone', '')
                self.profile_picture = data.get('profile_picture', '')
                self.bio = data.get('bio', '')
                self.department = data.get('department', '')
            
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
        
        return UserWrapper(user_dict)
    return None

def init_auth(app):
    """Initialize authentication extensions"""
    bcrypt.init_app(app)
    login_manager.init_app(app)

def hash_password(password):
    """Hash a password using bcrypt"""
    return bcrypt.generate_password_hash(password).decode('utf-8')

def check_password(password_hash, password):
    """Verify password against hash"""
    return bcrypt.check_password_hash(password_hash, password)

def validate_email(email):
    """Basic email validation"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_username(username):
    """Validate username (alphanumeric and underscore only)"""
    pattern = r'^[a-zA-Z0-9_]{3,30}$'
    return re.match(pattern, username) is not None

def register_user(username, email, password, role='viewer'):
    """
    Register a new user
    Returns: (success, message)
    """
    # Validation
    if not username or not email or not password:
        return False, "All fields are required"
    
    if not validate_username(username):
        return False, "Username must be 3-30 characters (letters, numbers, underscore only)"
    
    if not validate_email(email):
        return False, "Invalid email address"
    
    if len(password) < 6:
        return False, "Password must be at least 6 characters"
    
    # Check if user exists
    conn = get_db_connection()
    existing = conn.execute('SELECT id FROM users WHERE username = ? OR email = ?', 
                           (username, email)).fetchone()
    
    if existing:
        conn.close()
        return False, "Username or email already exists"
    
    # Create user
    password_hash = hash_password(password)
    conn.execute('''
        INSERT INTO users (username, email, password_hash, role, is_active)
        VALUES (?, ?, ?, ?, 1)
    ''', (username, email, password_hash, role))
    conn.commit()
    conn.close()
    
    return True, "User registered successfully"

def authenticate_user(username_or_email, password):
    """
    Authenticate a user
    Returns: (user_object, message) or (None, error_message)
    """
    conn = get_db_connection()
    
    # Try username first, then email
    user_data = conn.execute(
        'SELECT * FROM users WHERE username = ? OR email = ?', 
        (username_or_email, username_or_email)
    ).fetchone()
    conn.close()
    
    if not user_data:
        return None, "Invalid username/email or password"
    
    # Convert Row to dict for easier handling
    user_dict = {key: user_data[key] for key in user_data.keys()}
    
    if not check_password(user_dict['password_hash'], password):
        return None, "Invalid username/email or password"
    
    if not user_dict.get('is_active', True):
        return None, "Account is disabled. Contact administrator."
    
    # Create a wrapper object
    class UserWrapper:
        def __init__(self, data):
            self.id = data['id']
            self.username = data['username']
            self.email = data['email']
            self.password_hash = data['password_hash']
            self.role = data['role']
            self.is_active = data.get('is_active', True)
            self.created_at = data.get('created_at')
            # Profile fields
            self.first_name = data.get('first_name', '')
            self.last_name = data.get('last_name', '')
            self.phone = data.get('phone', '')
            self.profile_picture = data.get('profile_picture', '')
            self.bio = data.get('bio', '')
            self.department = data.get('department', '')
        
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
    
    user = UserWrapper(user_dict)
    
    # Update last login
    conn = get_db_connection()
    conn.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', 
                (user.id,))
    conn.commit()
    conn.close()
    
    return user, "Login successful"

def login_user_route(user, remember=False):
    """Login a user and setup session"""
    login_user(user, remember=remember)

def logout_user_route():
    """Logout current user"""
    logout_user()

def is_admin():
    """Check if current user is admin"""
    return current_user.is_authenticated and current_user.role == 'admin'

def is_manager_or_admin():
    """Check if current user is manager or admin"""
    return current_user.is_authenticated and current_user.role in ['admin', 'manager']