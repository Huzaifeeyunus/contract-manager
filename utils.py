"""
Utility functions for the application
"""

from datetime import datetime, timedelta
import json
from functools import wraps
import os
from flask import request, jsonify, session

DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
def format_currency(amount):
    """Format amount as currency using dynamic currency symbol"""
     
    if DB_TYPE == 'mysql':
        from models_mysql import  get_setting
    else:
        from models_sqlite import   get_setting 
    try:
        currency_symbol = get_setting('currency_symbol', '$')
        return f"{currency_symbol}{float(amount):,.2f}"
    except:
        return "$0.00"

def format_date(date_obj):
    """Format date for display"""
    if not date_obj:
        return "N/A"
    try:
        if isinstance(date_obj, str):
            date_obj = datetime.strptime(date_obj, '%Y-%m-%d')
        return date_obj.strftime('%b %d, %Y')
    except:
        return str(date_obj)

def calculate_profit_margin(revenue, expense):
    """Calculate profit margin percentage"""
    if revenue == 0:
        return 0
    return ((revenue - expense) / revenue) * 100

def get_status_badge_class(status):
    """Get CSS class for status badge"""
    status_classes = {
        'draft': 'secondary',
        'active': 'success',
        'completed': 'info',
        'cancelled': 'danger',
        'planning': 'secondary',
        'in_progress': 'primary',
        'on_hold': 'warning'
    }
    return status_classes.get(status, 'secondary')

def validate_date_range(start_date, end_date):
    """Validate that end_date is after start_date"""
    if start_date and end_date:
        return end_date >= start_date
    return True

def validate_transaction_form(amount, date_field, description, transaction_type='revenue'):
    """Simple validation for transaction form data"""
    errors = []
    
    if not amount or safe_float(amount) <= 0:
        errors.append(f"Valid {transaction_type} amount is required (>0)")
    
    if not date_field:
        errors.append(f"{transaction_type.capitalize()} date is required")
    
    if not description or not description.strip():
        errors.append("Description is required")
    
    return errors

def export_to_csv(data, filename):
    """Export data to CSV (returns CSV string)"""
    import csv
    from io import StringIO
    
    if not data:
        return ""
    
    output = StringIO()
    if isinstance(data, list) and len(data) > 0:
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
    elif isinstance(data, dict):
        writer = csv.DictWriter(output, fieldnames=data.keys())
        writer.writeheader()
        writer.writerow(data)
    
    return output.getvalue()

def get_recent_activity(user_id, role, limit=10):
    """Get recent audit log entries"""
    
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
    if DB_TYPE == 'mysql':
        from models_mysql import get_db_connection
    else:
        from models_sqlite import get_db_connection 
    
    conn = get_db_connection()
    
    if role == 'admin':
        logs = conn.execute('''
            SELECT a.*, u.username 
            FROM audit_log a
            JOIN users u ON a.user_id = u.id
            ORDER BY a.created_at DESC LIMIT ?
        ''', (limit,)).fetchall()
    else:
        logs = conn.execute('''
            SELECT a.*, u.username 
            FROM audit_log a
            JOIN users u ON a.user_id = u.id
            WHERE a.user_id = ? OR a.table_name IN ('contracts', 'projects')
            ORDER BY a.created_at DESC LIMIT ?
        ''', (user_id, limit)).fetchall()
    
    conn.close()
    return logs

def safe_int(value, default=0):
    """Safely convert to integer"""
    try:
        return int(value)
    except:
        return default

def safe_float(value, default=0.0):
    """Safely convert to float"""
    try:
        return float(value)
    except:
        return default

def generate_contract_number():
    """Generate a unique contract number"""    
    DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
    if DB_TYPE == 'mysql':
        from models_mysql import get_db_connection
    else:
        from models_sqlite import get_db_connection 

    from datetime import datetime
    
    year = datetime.now().strftime('%Y')
    prefix = f"CT-{year}"
    
    conn = get_db_connection()
    count = conn.execute(
        "SELECT COUNT(*) as count FROM contracts WHERE contract_number LIKE ?", 
        (f"{prefix}%",)
    ).fetchone()['count']
    conn.close()
    
    return f"{prefix}-{count + 1:04d}"

def validate_contract_data(data):
    """Validate contract data"""
    errors = []
    
    if not data.get('client_name'):
        errors.append("Client name is required")
    
    if not data.get('start_date'):
        errors.append("Start date is required")
    
    if data.get('contract_value') and float(data.get('contract_value', 0)) < 0:
        errors.append("Contract value cannot be negative")
    
    if data.get('end_date') and data.get('start_date'):
        if data['end_date'] < data['start_date']:
            errors.append("End date cannot be before start date")
    
    return errors

def validate_project_data(data):
    """Validate project data"""
    errors = []
    
    if not data.get('project_name'):
        errors.append("Project name is required")
    
    if not data.get('contract_id'):
        errors.append("Contract ID is required")
    
    if data.get('planned_budget') and float(data.get('planned_budget', 0)) < 0:
        errors.append("Planned budget cannot be negative")
    
    return errors

def validate_financial_data(data, type='revenue'):
    """Validate revenue/expenditure data"""
    errors = []
    
    # Check amount
    amount = data.get('amount')
    if not amount or safe_float(amount) <= 0:
        errors.append(f"Valid {type} amount is required (>0)")
    
    # Check description
    description = data.get('description')
    if not description or not description.strip():
        errors.append("Description is required")
    
    # Check date - handle different possible field names
    date_value = None
    if 'date' in data and data['date']:
        date_value = data['date']
    elif 'revenue_date' in data and data['revenue_date']:
        date_value = data['revenue_date']
    elif 'expense_date' in data and data['expense_date']:
        date_value = data['expense_date']
    
    if not date_value:
        errors.append(f"{type.capitalize()} date is required")
    
    return errors

def json_response(success, data=None, message=None, status=200):
    """Create a JSON response"""
    response = {'success': success}
    if data is not None:
        response['data'] = data
    if message is not None:
        response['message'] = message
    return jsonify(response), status

def requires_json(f):
    """Decorator to ensure request has JSON data"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not request.is_json:
            return json_response(False, message="Request must be JSON", status=400)
        return f(*args, **kwargs)
    return decorated_function