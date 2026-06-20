"""
Role-based access control and permission management
"""

from functools import wraps
import os
from flask import flash, redirect, url_for, abort
from flask_login import current_user

def role_required(allowed_roles):
    """Decorator to check if user has required role"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))
            
            if current_user.role not in allowed_roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def owner_or_admin(resource_getter):
    """
    Decorator to check if user owns the resource or is admin
    resource_getter: function that takes id and returns owner_id
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))
            
            # If admin, allow access
            if current_user.role == 'admin':
                return f(*args, **kwargs)
            
            # Get resource owner
            resource_id = kwargs.get('contract_id') or kwargs.get('project_id')
            if resource_id:
                owner_id = resource_getter(resource_id)
                if owner_id == current_user.id:
                    return f(*args, **kwargs)
            
            flash('You do not have permission to modify this resource.', 'danger')
            return redirect(url_for('dashboard'))
        return decorated_function
    return decorator

def can_view_resource(resource_owner_id):
    """Check if user can view a resource"""
    if not current_user.is_authenticated:
        return False
    if current_user.role == 'admin':
        return True
    if current_user.role == 'manager':
        return resource_owner_id == current_user.id or True  # Managers can view all
    if current_user.role == 'viewer':
        return True  # Viewers can view all (read-only)
    return False

def can_edit_resource(resource_owner_id):
    """Check if user can edit a resource"""
    if not current_user.is_authenticated:
        return False
    if current_user.role == 'admin':
        return True
    if current_user.role == 'manager':
        return resource_owner_id == current_user.id
    return False

def can_delete_resource(resource_owner_id):
    """Check if user can delete a resource"""
    if not current_user.is_authenticated:
        return False
    if current_user.role == 'admin':
        return True
    if current_user.role == 'manager':
        return resource_owner_id == current_user.id
    return False

def get_contract_owner(contract_id):
    """Get owner ID of a contract"""    
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
    if DB_TYPE == 'mysql':
        from models_mysql import get_db_connection
    else:
        from models_sqlite import get_db_connection 

    conn = get_db_connection()
    result = conn.execute('SELECT user_id FROM contracts WHERE id = ?', (contract_id,)).fetchone()
    conn.close()
    return result['user_id'] if result else None

def get_project_owner(project_id):
    """Get owner ID of the contract containing a project"""    
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
    if DB_TYPE == 'mysql':
        from models_mysql import get_db_connection
    else:
        from models_sqlite import get_db_connection 

    conn = get_db_connection()
    result = conn.execute('''
        SELECT c.user_id FROM projects p
        JOIN contracts c ON p.contract_id = c.id
        WHERE p.id = ?
    ''', (project_id,)).fetchone()
    conn.close()
    return result['user_id'] if result else None