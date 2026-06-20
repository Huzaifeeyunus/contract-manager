"""
Contract & Project Financial Manager
Main Application Entry Point
Version: 1.0.0
"""

from flask import Flask 
import os
 
# Choose database based on environment variable
DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
print(f"DEBUG: DB_TYPE = '{DB_TYPE}'")  # Add this line

if DB_TYPE == 'mysql':
    from models_mysql import init_db, get_db_connection, get_setting, update_setting
    from models_mysql import User, Contract, Project, Revenue, Expenditure
    from models_mysql import get_user_theme, save_user_theme
    from models_mysql import get_expense_categories, add_expense_category, delete_expense_category
    from models_mysql import get_payment_methods, add_payment_method, delete_payment_method
    from models_mysql import get_project_statuses, add_project_status, delete_project_status
    from models_mysql import get_contract_statuses, add_contract_status, delete_contract_status
    print("🚀 Using MySQL database")
else:
    from models_sqlite import init_db, migrate_database, migrate_expense_payment_method, migrate_payment_method
    from models_sqlite import get_db_connection, get_setting, update_setting
    from models_sqlite import User, Contract, Project, Revenue, Expenditure
    from models_sqlite import get_user_theme, save_user_theme
    from models_sqlite import get_expense_categories, add_expense_category, delete_expense_category
    from models_sqlite import get_payment_methods, add_payment_method, delete_payment_method
    from models_sqlite import get_project_statuses, add_project_status, delete_project_status
    from models_sqlite import get_contract_statuses, add_contract_status, delete_contract_status
    from migrate_sqlite import run_all_migrations
    print("🚀 Using SQLite database")

from auth import init_auth
from routes import register_routes

# Create Flask application
app = Flask(__name__)

# Production configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-this-in-production')
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['REMEMBER_COOKIE_DURATION'] = 30 * 24 * 3600  # 30 days

# Initialize database
init_db()

# Run migrations only for SQLite
if DB_TYPE != 'mysql':
    try:
        run_all_migrations()
    except Exception as e:
        print(f"Migration note: {e}")

# Initialize authentication
init_auth(app)

# Register all routes
register_routes(app)

@app.context_processor
def inject_settings():
    """Make system settings available in all templates"""
    return {
        'company_name': get_setting('company_name', 'Contract Manager'),
        'currency_symbol': get_setting('currency_symbol', '$'),
        'currency_code': get_setting('currency_code', 'USD'),
        'invoice_prefix': get_setting('invoice_prefix', 'INV'),
        'items_per_page': int(get_setting('items_per_page', '20'))
    }

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True) 
else:
    application = app