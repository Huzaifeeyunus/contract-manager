"""
Application routes and view handlers
"""

import os

from flask import render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user

DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite


if DB_TYPE == 'mysql':       
    from models_mysql import (
        Contract, Project, Revenue, Expenditure, generate_invoice_number, get_dashboard_stats,
        get_db_connection, get_setting, init_db)  
else:         
    from models_sqlite import (
        Contract, Project, Revenue, Expenditure, generate_invoice_number, get_dashboard_stats,
        get_db_connection, get_setting, init_db)  

from auth import login_user_route, logout_user_route, authenticate_user, register_user, is_admin
from permissions import role_required, get_contract_owner, get_project_owner
from utils import (
    format_currency, format_date, safe_int, safe_float, generate_contract_number,
    validate_contract_data, validate_project_data, validate_financial_data,
    json_response, get_recent_activity, export_to_csv, validate_transaction_form
) 
from datetime import datetime, timedelta
from calendar import monthrange
from io import StringIO, BytesIO
import csv


def paginate_items(items, page, items_per_page):
    """Paginate a list of items"""
    start = (page - 1) * items_per_page
    end = start + items_per_page
    total_pages = (len(items) + items_per_page - 1) // items_per_page
    paginated_items = items[start:end]
    
    return {
        'items': paginated_items,
        'current_count': len(paginated_items),  # Add this line
        'current_page': page,
        'total_pages': total_pages,
        'total_items': len(items),
        'items_per_page': items_per_page,
        'has_prev': page > 1,
        'has_next': page < total_pages,
        'prev_page': page - 1 if page > 1 else 1,
        'next_page': page + 1 if page < total_pages else total_pages
    }

def register_routes(app):
    """Register all routes with the Flask app"""

    # Theme context processor - makes theme variables available in all templates
    @app.context_processor
    def inject_theme():
        """Inject theme preferences into all templates"""
        if current_user.is_authenticated: 
            if DB_TYPE == 'mysql':
                from models_mysql import get_user_theme
            else:
                from models_sqlite import get_user_theme
                
            theme = get_user_theme(current_user.id)
            return {
                'user_theme_mode': theme['theme_mode'],
                'user_theme_color': theme['theme_color'],
                'user_font_size': theme['font_size'],
                'user_compact_mode': theme['compact_mode']
            }
        return {
            'user_theme_mode': 'light',
            'user_theme_color': 'purple',
            'user_font_size': 'medium',
            'user_compact_mode': False
        }

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        return redirect(url_for('login'))
    
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            remember = request.form.get('remember') == 'on'
            
            user, message = authenticate_user(username, password)
            
            if user:
                login_user_route(user, remember)
                flash(message, 'success')
                next_page = request.args.get('next')
                return redirect(next_page or url_for('dashboard'))
            else:
                flash(message, 'danger')
        
        return render_template('login.html')
    

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')
            confirm = request.form.get('confirm_password')
            
            if password != confirm:
                flash('Passwords do not match.', 'danger')
            else:
                success, message = register_user(username, email, password, 'viewer')
                if success:
                    flash(message, 'success')
                    return redirect(url_for('login'))
                else:
                    flash(message, 'danger')
        
        return render_template('register.html')
    
    @app.route('/logout')
    @login_required
    def logout():
        logout_user_route()
        flash('You have been logged out.', 'info')
        return redirect(url_for('login'))
    
    @app.route('/dashboard')
    @login_required
    def dashboard():         
        if DB_TYPE == 'mysql':
            from models_mysql import get_setting, get_db_connection
        else:
            from models_sqlite import get_setting, get_db_connection 
        from datetime import datetime, timedelta
        
        items_per_page = int(get_setting('items_per_page', '20'))

        stats = get_dashboard_stats(current_user.id, current_user.role)
        recent_activity = get_recent_activity(current_user.id, current_user.role, 5)
        
        # ============ CHART DATA FOR DASHBOARD ============
        conn = get_db_connection()
        
        # Prepare chart data (last 6 months)
        chart_months = []
        revenue_data = []
        expense_data = []
        
        for i in range(5, -1, -1):
            date = datetime.now() - timedelta(days=30 * i)
            month_name = date.strftime('%b %Y')
            chart_months.append(month_name)
            
            # Get month start and end dates
            month_start = date.replace(day=1).strftime('%Y-%m-%d')
            
            # Calculate month end
            if i == 0:
                month_end = datetime.now().strftime('%Y-%m-%d')
            else:
                next_month = date.replace(day=28) + timedelta(days=4)
                month_end = (next_month - timedelta(days=next_month.day)).strftime('%Y-%m-%d')
            
            # Query revenue for month based on user role
            if current_user.role == 'admin':
                revenue = conn.execute('''
                    SELECT COALESCE(SUM(amount), 0) as total 
                    FROM revenues 
                    WHERE revenue_date BETWEEN ? AND ?
                ''', (month_start, month_end)).fetchone()['total']
                
                expense = conn.execute('''
                    SELECT COALESCE(SUM(amount), 0) as total 
                    FROM expenditures 
                    WHERE expense_date BETWEEN ? AND ?
                ''', (month_start, month_end)).fetchone()['total']
            else:
                revenue = conn.execute('''
                    SELECT COALESCE(SUM(r.amount), 0) as total 
                    FROM revenues r
                    JOIN projects p ON r.project_id = p.id
                    JOIN contracts c ON p.contract_id = c.id
                    WHERE c.user_id = ? AND r.revenue_date BETWEEN ? AND ?
                ''', (current_user.id, month_start, month_end)).fetchone()['total']
                
                expense = conn.execute('''
                    SELECT COALESCE(SUM(e.amount), 0) as total 
                    FROM expenditures e
                    JOIN projects p ON e.project_id = p.id
                    JOIN contracts c ON p.contract_id = c.id
                    WHERE c.user_id = ? AND e.expense_date BETWEEN ? AND ?
                ''', (current_user.id, month_start, month_end)).fetchone()['total']
            
            revenue_data.append(float(revenue))
            expense_data.append(float(expense))
        
        conn.close()
        
        chart_data = {
            'months': chart_months,
            'revenue_data': revenue_data,
            'expense_data': expense_data
        }
        
        return render_template('dashboard.html', 
                            stats=stats, 
                            recent_activity=recent_activity,
                            chart_data=chart_data,
                            format_currency=format_currency,
                            format_date=format_date)
    
    # ============ CONTRACT ROUTES ============    
    @app.route('/contracts')
    @login_required
    def list_contracts():
        """List all contracts for the user based on role with filters - Load only when filters applied""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_setting
        else:
            from models_sqlite import get_setting
        
        items_per_page = int(get_setting('items_per_page', '20'))
        page = request.args.get('page', 1, type=int)
        
        # Get filter parameters
        search_contract = request.args.get('search_contract', '')
        search_client = request.args.get('search_client', '')
        status = request.args.get('status', '')
        
        # Check if any filters are applied
        has_filters = any([search_contract, search_client, status])
        
        # If no filters, return empty result with total count only
        if not has_filters:
            # Get total count only
            if current_user.role == 'admin':
                total_count_result = Contract.get_by_user(current_user.id, current_user.role, None)
            else:
                total_count_result = Contract.get_by_user(current_user.id, current_user.role, None)
            
            total_count = len(total_count_result) if total_count_result else 0
            
            pagination = {
                'items': [],
                'current_count': 0,
                'current_page': 1,
                'total_pages': 1,
                'total_items': total_count,
                'items_per_page': items_per_page,
                'has_prev': False,
                'has_next': False,
                'prev_page': 1,
                'next_page': 1
            }
            
            return render_template('contracts.html', 
                                contracts=[],
                                pagination=pagination,
                                has_filters=False,
                                total_count=total_count,
                                format_currency=format_currency,
                                format_date=format_date)
        
        # Get contracts with filters
        contracts = Contract.get_by_user(current_user.id, current_user.role, status)
        
        # Apply additional filters (contract number and client name)
        if search_contract:
            contracts = [c for c in contracts if search_contract.lower() in c['contract_number'].lower()]
        
        if search_client:
            contracts = [c for c in contracts if search_client.lower() in c['client_name'].lower()]
        
        # Paginate
        contracts_list = list(contracts)
        pagination = paginate_items(contracts_list, page, items_per_page)
        
        return render_template('contracts.html', 
                            contracts=pagination['items'],
                            pagination=pagination,
                            has_filters=True,
                            total_count=len(contracts_list),
                            format_currency=format_currency,
                            format_date=format_date) 


    @app.route('/contracts/create', methods=['GET', 'POST'])
    @login_required
    @role_required(['admin', 'manager'])
    def create_contract():
        # Get dynamic contract statuses from settings 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_contract_statuses
        else:
            from models_sqlite import get_contract_statuses
        
        contract_statuses = get_contract_statuses()
        
        if request.method == 'POST':
            data = {
                'user_id': current_user.id,
                'contract_number': generate_contract_number(),
                'client_name': request.form.get('client_name'),
                'client_email': request.form.get('client_email'),
                'client_phone': request.form.get('client_phone'),
                'contract_value': safe_float(request.form.get('contract_value')),
                'start_date': request.form.get('start_date'),
                'end_date': request.form.get('end_date') or None,
                'status': request.form.get('status', 'active'),
                'description': request.form.get('description')
            }
            
            errors = validate_contract_data(data)
            if errors:
                for error in errors:
                    flash(error, 'danger')
            else:
                contract_id = Contract.create(data)
                flash(f'Contract {data["contract_number"]} created successfully!', 'success')
                return redirect(url_for('view_contract', contract_id=contract_id))
        
        return render_template('contract_form.html', 
                            contract=None,
                            contract_statuses=contract_statuses,
                            format_currency=format_currency,
                            format_date=format_date)
        
    @app.route('/contracts/<int:contract_id>')
    @login_required
    def view_contract(contract_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_contract_statuses
        else:
            from models_sqlite import get_contract_statuses 
        
        contract = Contract.get_by_id(contract_id)
        if not contract:
            flash('Contract not found.', 'danger') 
            return redirect(url_for('list_contracts'))
        
        projects = Project.get_by_contract(contract_id)
        contract_statuses = get_contract_statuses()
        
        return render_template('contract_form.html', 
                            contract=contract, 
                            projects=projects,
                            contract_statuses=contract_statuses,
                            format_currency=format_currency,
                            format_date=format_date,
                            is_view=True)
    
    @app.route('/contracts/<int:contract_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_contract(contract_id):
        # Check permission
        if not is_admin() and get_contract_owner(contract_id) != current_user.id:
            flash('You do not have permission to edit this contract.', 'danger')
            return redirect(url_for('list_contracts'))
        
        contract = Contract.get_by_id(contract_id)
        if not contract:
            flash('Contract not found.', 'danger')
            return redirect(url_for('list_contracts'))
        
        # Get dynamic contract statuses from settings 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_contract_statuses
        else:
            from models_sqlite import get_contract_statuses 
        contract_statuses = get_contract_statuses()
        
        if request.method == 'POST':
            data = {
                'client_name': request.form.get('client_name'),
                'client_email': request.form.get('client_email'),
                'client_phone': request.form.get('client_phone'),
                'contract_value': safe_float(request.form.get('contract_value')),
                'start_date': request.form.get('start_date'),
                'end_date': request.form.get('end_date') or None,
                'status': request.form.get('status'),
                'description': request.form.get('description')
            }
            
            errors = validate_contract_data(data)
            if errors:
                for error in errors:
                    flash(error, 'danger')
            else:
                Contract.update(contract_id, data, current_user.id)
                flash('Contract updated successfully!', 'success')
                return redirect(url_for('view_contract', contract_id=contract_id))
        
        return render_template('contract_form.html', 
                            contract=contract, 
                            contract_statuses=contract_statuses,
                            format_currency=format_currency,
                            format_date=format_date,
                            is_edit=True)
    
    @app.route('/contracts/<int:contract_id>/delete', methods=['POST'])
    @login_required
    def delete_contract(contract_id):
        # Check permission
        if not is_admin() and get_contract_owner(contract_id) != current_user.id:
            flash('You do not have permission to delete this contract.', 'danger')
            return redirect(url_for('list_contracts'))
        
        contract = Contract.get_by_id(contract_id)
        if contract:
            Contract.delete(contract_id, current_user.id)
            flash(f'Contract {contract["contract_number"]} deleted successfully.', 'success')
        
        return redirect(url_for('list_contracts'))
     
    # ============ PROJECT ROUTES ============
    
    @app.route('/contracts/<int:contract_id>/projects/create', methods=['GET', 'POST'])
    @login_required
    def create_project(contract_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_project_statuses
        else:
            from models_sqlite import get_project_statuses 
        
        # Check permission
        if not is_admin() and get_contract_owner(contract_id) != current_user.id:
            flash('You do not have permission to add projects to this contract.', 'danger')
            return redirect(url_for('view_contract', contract_id=contract_id))
        
        project_statuses = get_project_statuses()
        
        if request.method == 'POST':
            data = {
                'contract_id': contract_id,
                'project_name': request.form.get('project_name'),
                'description': request.form.get('description'),
                'planned_budget': safe_float(request.form.get('planned_budget')),
                'status': request.form.get('status', 'planning'),
                'start_date': request.form.get('start_date') or None,
                'end_date': request.form.get('end_date') or None
            }
            
            errors = validate_project_data(data)
            if errors:
                for error in errors:
                    flash(error, 'danger')
            else:
                project_id = Project.create(data)
                flash('Project created successfully!', 'success')
                return redirect(url_for('view_project', project_id=project_id))
        
        contract = Contract.get_by_id(contract_id)
        return render_template('project_form.html', 
                            contract=contract, 
                            project=None,
                            project_statuses=project_statuses,
                            format_currency=format_currency,
                            format_date=format_date)
        
    @app.route('/projects/<int:project_id>')
    @login_required
    def view_project(project_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_expense_categories, get_payment_methods, get_project_statuses
        else:
            from models_sqlite import get_expense_categories, get_payment_methods, get_project_statuses 
        
        project = Project.get_by_id(project_id)
        if not project:
            flash('Project not found.', 'danger')
            return redirect(url_for('list_contracts'))
        
        financials = Project.get_financial_summary(project_id)
        expense_categories = get_expense_categories(active_only=True)
        payment_methods = get_payment_methods(active_only=True)
        project_statuses = get_project_statuses()
        
        return render_template('project_form.html', 
                            project=project,
                            financials=financials,
                            expense_categories=expense_categories,
                            payment_methods=payment_methods,
                            project_statuses=project_statuses,
                            format_currency=format_currency,
                            format_date=format_date,
                            is_view=True)
        
    @app.route('/projects/<int:project_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_project(project_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_project_statuses
        else:
            from models_sqlite import get_project_statuses 
        
        project = Project.get_by_id(project_id)
        if not project:
            flash('Project not found.', 'danger')
            return redirect(url_for('list_contracts'))
        
        # Check permission
        owner_id = get_project_owner(project_id)
        if not is_admin() and owner_id != current_user.id:
            flash('You do not have permission to edit this project.', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        project_statuses = get_project_statuses()
        
        if request.method == 'POST':
            data = {
                'project_name': request.form.get('project_name'),
                'description': request.form.get('description'),
                'planned_budget': safe_float(request.form.get('planned_budget')),
                'status': request.form.get('status'),
                'start_date': request.form.get('start_date') or None,
                'end_date': request.form.get('end_date') or None
            }
            
            Project.update(project_id, data)
            flash('Project updated successfully!', 'success')
            return redirect(url_for('view_project', project_id=project_id))
        
        return render_template('project_form.html', 
                            project=project,
                            project_statuses=project_statuses,
                            format_currency=format_currency,
                            format_date=format_date,
                            is_edit=True)    
    
    @app.route('/projects/<int:project_id>/delete', methods=['POST'])
    @login_required
    def delete_project(project_id):
        project = Project.get_by_id(project_id)
        if not project:
            flash('Project not found.', 'danger')
            return redirect(url_for('list_contracts'))
        
        # Check permission
        owner_id = get_project_owner(project_id)
        if not is_admin() and owner_id != current_user.id:
            flash('You do not have permission to delete this project.', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        contract_id = project['contract_id']
        Project.delete(project_id)
        flash('Project deleted successfully.', 'success')
        
        return redirect(url_for('view_contract', contract_id=contract_id))
    
    @app.route('/projects')
    @login_required
    def list_all_projects():
        """List all projects across contracts with filters - Load only when filters applied""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import  get_setting, get_db_connection
        else:
            from models_sqlite import get_setting, get_db_connection  
        
        items_per_page = int(get_setting('items_per_page', '20'))
        page = request.args.get('page', 1, type=int)
        
        # Get filter parameters
        search_project = request.args.get('search_project', '')
        search_contract = request.args.get('search_contract', '')
        search_client = request.args.get('search_client', '')
        status = request.args.get('status', '')
        
        # Check if any filters are applied
        has_filters = any([search_project, search_contract, search_client, status])
        
        conn = get_db_connection()
        
        # If no filters, return empty result with total count only
        if not has_filters:
            if current_user.role == 'admin':
                total_count = conn.execute('SELECT COUNT(*) as count FROM projects').fetchone()['count']
            else:
                total_count = conn.execute('''
                    SELECT COUNT(*) as count FROM projects p
                    JOIN contracts c ON p.contract_id = c.id
                    WHERE c.user_id = ?
                ''', (current_user.id,)).fetchone()['count']
            
            conn.close()
            
            # Return empty list with count
            pagination = {
                'items': [],
                'current_count': 0,
                'current_page': 1,
                'total_pages': 1,
                'total_items': total_count,
                'items_per_page': items_per_page,
                'has_prev': False,
                'has_next': False,
                'prev_page': 1,
                'next_page': 1
            }
            
            return render_template('all_projects.html', 
                                projects=[],
                                pagination=pagination,
                                has_filters=False,
                                total_count=total_count,
                                format_currency=format_currency,
                                format_date=format_date)
        
        # Build query with filters (only when filters are applied)
        if current_user.role == 'admin':
            query = '''
                SELECT p.*, c.contract_number, c.client_name, c.user_id as contract_owner,
                    (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                    (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense
                FROM projects p
                JOIN contracts c ON p.contract_id = c.id
                WHERE 1=1
            '''
            params = []
        else:
            query = '''
                SELECT p.*, c.contract_number, c.client_name, c.user_id as contract_owner,
                    (SELECT COALESCE(SUM(amount), 0) FROM revenues WHERE project_id = p.id) as total_revenue,
                    (SELECT COALESCE(SUM(amount), 0) FROM expenditures WHERE project_id = p.id) as total_expense
                FROM projects p
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            '''
            params = [current_user.id]
        
        # Add search conditions
        if search_project:
            query += " AND p.project_name LIKE ?"
            params.append(f"%{search_project}%")
        
        if search_contract:
            query += " AND c.contract_number LIKE ?"
            params.append(f"%{search_contract}%")
        
        if search_client:
            query += " AND c.client_name LIKE ?"
            params.append(f"%{search_client}%")
        
        if status:
            query += " AND p.status = ?"
            params.append(status)
        
        query += " ORDER BY p.created_at DESC"
        
        all_projects = conn.execute(query, params).fetchall()
        conn.close()
        
        # Paginate results
        projects_list = list(all_projects)
        pagination = paginate_items(projects_list, page, items_per_page)
        
        return render_template('all_projects.html', 
                            projects=pagination['items'],
                            pagination=pagination,
                            has_filters=True,
                            total_count=len(projects_list),
                            search_project=search_project,
                            search_contract=search_contract,
                            search_client=search_client,
                            selected_status=status,
                            format_currency=format_currency,
                            format_date=format_date)

    # ============ FINANCIAL ROUTES ============
    @app.route('/projects/<int:project_id>/add-revenue', methods=['POST'])
    @login_required
    def add_revenue(project_id):
        # Check permission
        owner_id = get_project_owner(project_id)
        if not is_admin() and owner_id != current_user.id:
            flash('Permission denied', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        payment_method = request.form.get('payment_method')
        amount = safe_float(request.form.get('amount'))
        revenue_date = request.form.get('revenue_date')
        description = request.form.get('description')
        
        # Auto-generate invoice number if not provided
        invoice_number = request.form.get('invoice_number', '').strip()
        if not invoice_number:
            invoice_number = generate_invoice_number(project_id)
        
        notes = request.form.get('notes')
        
        # Validate date is provided
        if not revenue_date:
            flash('Revenue date is required.', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        data = {
            'project_id': project_id,
            'amount': amount,
            'revenue_date': revenue_date,
            'description': description,
            'payment_method': payment_method,
            'invoice_number': invoice_number,
            'notes': notes,
            'received_by': current_user.id
        }
        
        # Add payment-specific fields
        if payment_method == 'bank_transfer':
            data['bank_name'] = request.form.get('bank_name')
            data['account_number'] = request.form.get('account_number')
            data['transaction_reference'] = request.form.get('transaction_reference')
        
        elif payment_method == 'check':
            data['check_number'] = request.form.get('check_number')
            data['check_date'] = request.form.get('check_date')
            data['issuing_bank'] = request.form.get('issuing_bank')
        
        elif payment_method == 'mobile_money':
            data['mobile_provider'] = request.form.get('mobile_provider')
            data['mobile_number'] = request.form.get('mobile_number')
            data['mobile_transaction_id'] = request.form.get('mobile_transaction_id')
        
        errors = validate_transaction_form(amount, revenue_date, description, 'revenue')
        if errors:
            for error in errors:
                flash(error, 'danger')
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO revenues (
                    project_id, amount, revenue_date, description, payment_method,
                    invoice_number, notes, received_by,
                    bank_name, account_number, transaction_reference,
                    check_number, check_date, issuing_bank,
                    mobile_provider, mobile_number, mobile_transaction_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['project_id'], data['amount'], data['revenue_date'], 
                data['description'], data['payment_method'],
                data.get('invoice_number'), data.get('notes'), data['received_by'],
                data.get('bank_name'), data.get('account_number'), data.get('transaction_reference'),
                data.get('check_number'), data.get('check_date'), data.get('issuing_bank'),
                data.get('mobile_provider'), data.get('mobile_number'), data.get('mobile_transaction_id')
            ))
            conn.commit()
            conn.close()
            
            flash(f'Revenue ${amount:,.2f} recorded successfully! Invoice #: {invoice_number}', 'success')
        
        return redirect(url_for('view_project', project_id=project_id))

    @app.route('/api/next-invoice-number')
    @login_required
    def api_next_invoice_number():
        """Return the next invoice number that will be generated"""
        from datetime import datetime 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection 

        current_year = datetime.now().year
        conn = get_db_connection()
        
        sequence = conn.execute('''
            SELECT last_number FROM invoice_sequences WHERE year = ?
        ''', (current_year,)).fetchone()
        
        next_number = (sequence['last_number'] + 1) if sequence else 1
        invoice_number = f"INV-{current_year}-{next_number:05d}"
        
        conn.close()
        
        return jsonify({'invoice_number': invoice_number})

    @app.route('/projects/<int:project_id>/add-expense', methods=['POST'])
    @login_required
    def add_expense(project_id):
        # Check permission
        owner_id = get_project_owner(project_id)
        if not is_admin() and owner_id != current_user.id:
            flash('Permission denied', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        amount = safe_float(request.form.get('amount'))
        expense_date = request.form.get('expense_date')
        description = request.form.get('description')
        category = request.form.get('category')
        vendor_name = request.form.get('vendor_name')
        payment_method = request.form.get('payment_method')
        receipt_ref = request.form.get('receipt_ref')
        
        # Validate date is provided
        if not expense_date:
            flash('Expense date is required.', 'danger')
            return redirect(url_for('view_project', project_id=project_id))
        
        if not payment_method:
            payment_method = 'other'
        
        data = {
            'project_id': project_id,
            'amount': amount,
            'expense_date': expense_date,
            'description': description,
            'category': category,
            'vendor_name': vendor_name,
            'payment_method': payment_method,
            'receipt_ref': receipt_ref,
            'approved_by': current_user.id
        }

        errors = validate_transaction_form(amount, expense_date, description, 'expense')
        if errors:
            for error in errors:
                flash(error, 'danger')
        else:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO expenditures (project_id, amount, expense_date, description, 
                                        category, vendor_name, payment_method, receipt_ref, approved_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (data['project_id'], data['amount'], data['expense_date'], 
                data['description'], data['category'], data['vendor_name'],
                data['payment_method'], data.get('receipt_ref'), data['approved_by']))
            conn.commit()
            conn.close()
            
            # Update project actual budget
            conn = get_db_connection()
            conn.execute('''
                UPDATE projects SET actual_budget = actual_budget + ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (amount, project_id))
            conn.commit()
            conn.close()
            
            flash(f'Expense ${amount:,.2f} recorded successfully!', 'success')
        
        return redirect(url_for('view_project', project_id=project_id))
    
    @app.route('/revenues/<int:revenue_id>/delete', methods=['POST'])
    @login_required
    def delete_revenue(revenue_id):
        conn = get_db_connection()
        revenue = conn.execute('SELECT project_id FROM revenues WHERE id = ?', (revenue_id,)).fetchone()
        conn.close()
        
        if revenue:
            owner_id = get_project_owner(revenue['project_id'])
            if is_admin() or owner_id == current_user.id:
                Revenue.delete(revenue_id, revenue['project_id'])
                flash('Revenue entry deleted.', 'success')
        
        return redirect(request.referrer or url_for('dashboard'))
    
    
    # ============ EDIT REVENUE ROUTE ============

    @app.route('/revenues/<int:revenue_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_revenue(revenue_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection, get_payment_methods
        else:
            from models_sqlite import get_db_connection, get_payment_methods 
        
        conn = get_db_connection()
        revenue = conn.execute('SELECT * FROM revenues WHERE id = ?', (revenue_id,)).fetchone()
        
        if not revenue:
            flash('Revenue record not found.', 'danger')
            return redirect(url_for('dashboard'))
        
        # Check permission
        owner_id = get_project_owner(revenue['project_id'])
        if not is_admin() and owner_id != current_user.id:
            flash('You do not have permission to edit this revenue.', 'danger')
            return redirect(url_for('view_project', project_id=revenue['project_id']))
        
        payment_methods = get_payment_methods(active_only=True)
        
        if request.method == 'POST':
            amount = safe_float(request.form.get('amount'))
            revenue_date = request.form.get('revenue_date')
            description = request.form.get('description')
            payment_method = request.form.get('payment_method')
            invoice_number = request.form.get('invoice_number')
            notes = request.form.get('notes')
            
            # Validate
            if not revenue_date:
                flash('Revenue date is required.', 'danger')
                return redirect(url_for('edit_revenue', revenue_id=revenue_id))
            
            if not amount or amount <= 0:
                flash('Valid amount greater than 0 is required.', 'danger')
                return redirect(url_for('edit_revenue', revenue_id=revenue_id))
            
            # Calculate difference for project budget update
            old_amount = revenue['amount']
            amount_difference = amount - old_amount
            
            # Update revenue record
            conn.execute('''
                UPDATE revenues 
                SET amount = ?, revenue_date = ?, description = ?, 
                    payment_method = ?, invoice_number = ?, notes = ?,
                    bank_name = ?, account_number = ?, transaction_reference = ?,
                    check_number = ?, check_date = ?, issuing_bank = ?,
                    mobile_provider = ?, mobile_number = ?, mobile_transaction_id = ?
                WHERE id = ?
            ''', (
                amount, revenue_date, description, payment_method,
                invoice_number, notes,
                request.form.get('bank_name'), request.form.get('account_number'), 
                request.form.get('transaction_reference'),
                request.form.get('check_number'), request.form.get('check_date'), 
                request.form.get('issuing_bank'),
                request.form.get('mobile_provider'), request.form.get('mobile_number'),
                request.form.get('mobile_transaction_id'), revenue_id
            ))
            
            # Update project actual budget
            conn.execute('''
                UPDATE projects SET actual_budget = actual_budget + ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (amount_difference, revenue['project_id']))
            
            conn.commit()
            conn.close()
            
            flash('Revenue updated successfully!', 'success')
            return redirect(url_for('view_project', project_id=revenue['project_id']))
        
        conn.close()
        
        return render_template('edit_revenue.html', 
                            revenue=revenue,
                            payment_methods=payment_methods,
                            format_currency=format_currency,
                            format_date=format_date)


    # ============ EDIT EXPENSE ROUTE ============
    @app.route('/expenditures/<int:expenditure_id>/edit', methods=['GET', 'POST'])
    @login_required
    def edit_expenditure(expenditure_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection, get_expense_categories, get_payment_methods
        else:
            from models_sqlite import get_db_connection, get_expense_categories, get_payment_methods 
        
        conn = get_db_connection()
        expenditure = conn.execute('SELECT * FROM expenditures WHERE id = ?', (expenditure_id,)).fetchone()
        
        if not expenditure:
            flash('Expense record not found.', 'danger')
            return redirect(url_for('dashboard'))
        
        # Check permission
        owner_id = get_project_owner(expenditure['project_id'])
        if not is_admin() and owner_id != current_user.id:
            flash('You do not have permission to edit this expense.', 'danger')
            return redirect(url_for('view_project', project_id=expenditure['project_id']))
        
        expense_categories = get_expense_categories(active_only=True)
        payment_methods = get_payment_methods(active_only=True)
        
        if request.method == 'POST':
            amount = safe_float(request.form.get('amount'))
            expense_date = request.form.get('expense_date')
            description = request.form.get('description')
            category = request.form.get('category')
            vendor_name = request.form.get('vendor_name')
            payment_method = request.form.get('payment_method')
            receipt_ref = request.form.get('receipt_ref')
            
            # Validate
            if not expense_date:
                flash('Expense date is required.', 'danger')
                return redirect(url_for('edit_expenditure', expenditure_id=expenditure_id))
            
            if not amount or amount <= 0:
                flash('Valid amount greater than 0 is required.', 'danger')
                return redirect(url_for('edit_expenditure', expenditure_id=expenditure_id))
            
            if not description:
                flash('Description is required.', 'danger')
                return redirect(url_for('edit_expenditure', expenditure_id=expenditure_id))
            
            # Calculate difference for project budget update
            old_amount = expenditure['amount']
            amount_difference = amount - old_amount
            
            # Update expenditure record
            conn.execute('''
                UPDATE expenditures 
                SET amount = ?, expense_date = ?, description = ?, 
                    category = ?, vendor_name = ?, payment_method = ?, receipt_ref = ?
                WHERE id = ?
            ''', (amount, expense_date, description, category, vendor_name, payment_method, receipt_ref, expenditure_id))
            
            # Update project actual budget
            conn.execute('''
                UPDATE projects SET actual_budget = actual_budget + ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (amount_difference, expenditure['project_id']))
            
            conn.commit()
            conn.close()
            
            flash('Expense updated successfully!', 'success')
            return redirect(url_for('view_project', project_id=expenditure['project_id']))
        
        conn.close()
        
        return render_template('edit_expense.html', 
                            expenditure=expenditure,
                            expense_categories=expense_categories,
                            payment_methods=payment_methods,
                            format_currency=format_currency,
                            format_date=format_date)


    @app.route('/expenditures/<int:expenditure_id>/delete', methods=['POST'])
    @login_required
    def delete_expenditure(expenditure_id):
        conn = get_db_connection()
        expenditure = conn.execute('SELECT project_id FROM expenditures WHERE id = ?', (expenditure_id,)).fetchone()
        conn.close()
        
        if expenditure:
            owner_id = get_project_owner(expenditure['project_id'])
            if is_admin() or owner_id == current_user.id:
                Expenditure.delete(expenditure_id, expenditure['project_id'])
                flash('Expense entry deleted.', 'success')
        
        return redirect(request.referrer or url_for('dashboard'))
    
    # ============ FINANCIAL TRANSACTIONS ROUTES ============
    
    @app.route('/transactions')
    @login_required
    def financial_transactions():
        """View all financial transactions with filtering - Load only when filters applied""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_setting, get_db_connection
        else:
            from models_sqlite import get_setting, get_db_connection 
        from datetime import datetime
        
        items_per_page = int(get_setting('items_per_page', '20'))
        page = request.args.get('page', 1, type=int)
        
        # Get filter parameters
        trans_type = request.args.get('type', 'all')
        from_date = request.args.get('from_date', '')
        to_date = request.args.get('to_date', '')
        search_project = request.args.get('search_project', '')
        search_contract = request.args.get('search_contract', '')
        search_client = request.args.get('search_client', '')
        
        # Check if any filters are applied
        has_filters = any([trans_type != 'all', from_date, to_date, search_project, search_contract, search_client])
        
        conn = get_db_connection()
        
        # If no filters, return empty result with total count only
        if not has_filters:
            # Get total count only
            if current_user.role == 'admin':
                revenue_count = conn.execute('SELECT COUNT(*) as count FROM revenues').fetchone()['count']
                expense_count = conn.execute('SELECT COUNT(*) as count FROM expenditures').fetchone()['count']
                total_count = revenue_count + expense_count
            else:
                revenue_count = conn.execute('''
                    SELECT COUNT(*) as count FROM revenues r
                    JOIN projects p ON r.project_id = p.id
                    JOIN contracts c ON p.contract_id = c.id
                    WHERE c.user_id = ?
                ''', (current_user.id,)).fetchone()['count']
                expense_count = conn.execute('''
                    SELECT COUNT(*) as count FROM expenditures e
                    JOIN projects p ON e.project_id = p.id
                    JOIN contracts c ON p.contract_id = c.id
                    WHERE c.user_id = ?
                ''', (current_user.id,)).fetchone()['count']
                total_count = revenue_count + expense_count
            
            conn.close()
            
            summary = {
                'total_revenue': 0,
                'total_expense': 0,
                'revenue_count': 0,
                'expense_count': 0,
                'net_flow': 0
            }
            
            pagination = {
                'items': [],
                'current_count': 0,
                'current_page': 1,
                'total_pages': 1,
                'total_items': total_count,
                'items_per_page': items_per_page,
                'has_prev': False,
                'has_next': False,
                'prev_page': 1,
                'next_page': 1
            }
            
            return render_template('financial_transactions.html', 
                                transactions=[],
                                pagination=pagination,
                                summary=summary,
                                total_count=total_count,
                                has_filters=False,
                                format_currency=format_currency,
                                format_date=format_date)
        
        # ============ BUILD QUERY WITH FILTERS ============
        
        # Build the base query without complex date conditions in SQL
        if current_user.role == 'admin':
            query = """
                SELECT 
                    'revenue' as type,
                    r.id,
                    r.amount,
                    r.revenue_date as date,
                    r.description,
                    NULL as category,
                    NULL as vendor_name,
                    r.payment_method,
                    r.invoice_number,
                    p.project_name,
                    c.contract_number,
                    c.client_name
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
                    e.category,
                    e.vendor_name,
                    e.payment_method,
                    NULL as invoice_number,
                    p.project_name,
                    c.contract_number,
                    c.client_name
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
            """
            params = []
        else:
            query = """
                SELECT 
                    'revenue' as type,
                    r.id,
                    r.amount,
                    r.revenue_date as date,
                    r.description,
                    NULL as category,
                    NULL as vendor_name,
                    r.payment_method,
                    r.invoice_number,
                    p.project_name,
                    c.contract_number,
                    c.client_name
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
                    e.category,
                    e.vendor_name,
                    e.payment_method,
                    NULL as invoice_number,
                    p.project_name,
                    c.contract_number,
                    c.client_name
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            """
            params = [current_user.id, current_user.id]
        
        # Execute query
        all_transactions = conn.execute(query, params).fetchall()
        conn.close()
        
        # Apply all filters in Python (simpler and more reliable)
        filtered_transactions = []
        for trans in all_transactions:
            # Date filter
            if from_date and to_date:
                if not (from_date <= trans['date'] <= to_date):
                    continue
            elif from_date:
                if not (trans['date'] >= from_date):
                    continue
            elif to_date:
                if not (trans['date'] <= to_date):
                    continue
            
            # Type filter
            if trans_type != 'all' and trans['type'] != trans_type:
                continue
            
            # Search filters
            if search_project and search_project.lower() not in trans['project_name'].lower():
                continue
            if search_contract and search_contract.lower() not in trans['contract_number'].lower():
                continue
            if search_client and search_client.lower() not in trans['client_name'].lower():
                continue
            
            filtered_transactions.append(trans)
        
        # Calculate summary from filtered results
        summary = {
            'total_revenue': 0,
            'total_expense': 0,
            'revenue_count': 0,
            'expense_count': 0,
            'net_flow': 0
        }
        
        for trans in filtered_transactions:
            if trans['type'] == 'revenue':
                summary['total_revenue'] += trans['amount']
                summary['revenue_count'] += 1
            else:
                summary['total_expense'] += trans['amount']
                summary['expense_count'] += 1
        
        summary['net_flow'] = summary['total_revenue'] - summary['total_expense']
        
        # Sort by date descending
        filtered_transactions.sort(key=lambda x: x['date'], reverse=True)
        
        # Paginate results
        transactions_list = list(filtered_transactions)
        start = (page - 1) * items_per_page
        end = start + items_per_page
        total_pages = (len(transactions_list) + items_per_page - 1) // items_per_page if transactions_list else 1
        paginated_items = transactions_list[start:end] if transactions_list else []
        
        pagination = {
            'items': paginated_items,
            'current_count': len(paginated_items),
            'current_page': page,
            'total_pages': total_pages,
            'total_items': len(transactions_list),
            'items_per_page': items_per_page,
            'has_prev': page > 1,
            'has_next': page < total_pages,
            'prev_page': page - 1 if page > 1 else 1,
            'next_page': page + 1 if page < total_pages else total_pages
        }
        
        return render_template('financial_transactions.html', 
                            transactions=paginated_items,
                            pagination=pagination,
                            summary=summary,
                            total_count=len(transactions_list),
                            has_filters=True,
                            format_currency=format_currency,
                            format_date=format_date) 

    # ============ PROFIT & LOSS REPORT ROUTES ============
    
    @app.route('/reports/profit-loss')
    @login_required
    def profit_loss_report():
        """Generate Profit & Loss report"""
        conn = get_db_connection()
        
        # Get date filters
        period = request.args.get('period', 'all')
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        
        # Set default dates based on period
        today = datetime.now().date()
        
        if period == 'month':
            start_date = today.replace(day=1).strftime('%Y-%m-%d')
            end_date = today.strftime('%Y-%m-%d')
        elif period == 'quarter':
            quarter_month = ((today.month - 1) // 3) * 3 + 1
            start_date = today.replace(month=quarter_month, day=1).strftime('%Y-%m-%d')
            end_date = today.strftime('%Y-%m-%d')
        elif period == 'year':
            start_date = today.replace(month=1, day=1).strftime('%Y-%m-%d')
            end_date = today.strftime('%Y-%m-%d')
        
        # Build user filter
        if current_user.role == 'admin':
            user_filter = ""
            params = []
        else:
            user_filter = "AND c.user_id = ?"
            params = [current_user.id]
        
        date_filter = ""
        if start_date and end_date:
            date_filter = f"AND r.revenue_date BETWEEN '{start_date}' AND '{end_date}'"
            params.extend([start_date, end_date]) if current_user.role != 'admin' else None
        
        # Get overall summary
        revenue_query = f"""
            SELECT COALESCE(SUM(r.amount), 0) as total
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE 1=1 {user_filter} {date_filter}
        """
        
        expense_query = f"""
            SELECT COALESCE(SUM(e.amount), 0) as total
            FROM expenditures e
            JOIN projects p ON e.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE 1=1 {user_filter}
        """
        
        if start_date and end_date:
            expense_query += f" AND e.expense_date BETWEEN '{start_date}' AND '{end_date}'"
        
        total_revenue = conn.execute(revenue_query, params).fetchone()['total']
        
        expense_params = params if current_user.role != 'admin' else []
        total_expenses = conn.execute(expense_query, expense_params).fetchone()['total']
        
        net_profit = total_revenue - total_expenses
        profit_margin = (net_profit / total_revenue * 100) if total_revenue > 0 else 0
        
        summary = {
            'total_revenue': float(total_revenue),
            'total_expenses': float(total_expenses),
            'net_profit': float(net_profit),
            'profit_margin': profit_margin
        }
        
        # Profit by contract
        contract_query = f"""
            SELECT 
                c.contract_number,
                c.client_name,
                COALESCE(SUM(r.amount), 0) as revenue,
                COALESCE(SUM(e.amount), 0) as expenses
            FROM contracts c
            LEFT JOIN projects p ON c.id = p.contract_id
            LEFT JOIN revenues r ON p.id = r.project_id {date_filter.replace('r.', '') if date_filter else ''}
            LEFT JOIN expenditures e ON p.id = e.project_id {'AND e.expense_date BETWEEN ? AND ?' if date_filter else ''}
            WHERE 1=1 {user_filter.replace('c.user_id', 'c.user_id') if user_filter else ''}
            GROUP BY c.id, c.contract_number, c.client_name
            ORDER BY (COALESCE(SUM(r.amount), 0) - COALESCE(SUM(e.amount), 0)) DESC
        """
        
        contract_params = []
        if current_user.role != 'admin':
            contract_params.append(current_user.id)
        
        contract_results = conn.execute(contract_query, contract_params).fetchall()
        
        contract_profits = []
        for contract in contract_results:
            profit = contract['revenue'] - contract['expenses']
            margin = (profit / contract['revenue'] * 100) if contract['revenue'] > 0 else 0
            contract_profits.append({
                'contract_number': contract['contract_number'],
                'client_name': contract['client_name'],
                'revenue': float(contract['revenue']),
                'expenses': float(contract['expenses']),
                'profit': float(profit),
                'margin': margin
            })
        
        # Expenses by category
        category_query = f"""
            SELECT 
                e.category,
                COALESCE(SUM(e.amount), 0) as total
            FROM expenditures e
            JOIN projects p ON e.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE 1=1 {user_filter}
        """
        
        if start_date and end_date:
            category_query += f" AND e.expense_date BETWEEN '{start_date}' AND '{end_date}'"
        
        category_query += " GROUP BY e.category ORDER BY total DESC"
        
        expense_categories = conn.execute(category_query, params).fetchall()
        
        conn.close()
        
        return render_template('profit_loss_report.html',
                             summary=summary,
                             contract_profits=contract_profits,
                             expense_categories=expense_categories,
                             period=period,
                             start_date=start_date,
                             end_date=end_date,
                             format_currency=format_currency)
    
    @app.route('/reports/export-profit-loss')
    @login_required
    def export_profit_loss():
        """Export Profit & Loss report to CSV"""
        import csv
        from io import StringIO, BytesIO
        
        period = request.args.get('period', 'all')
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        
        # Similar to profit_loss_report but simplified for export
        conn = get_db_connection()
        
        if current_user.role == 'admin':
            user_filter = ""
            params = []
        else:
            user_filter = "AND c.user_id = ?"
            params = [current_user.id]
        
        date_filter = ""
        if start_date and end_date:
            date_filter = f"AND r.revenue_date BETWEEN '{start_date}' AND '{end_date}'"
        
        query = f"""
            SELECT 
                c.contract_number,
                c.client_name,
                p.project_name,
                'Revenue' as type,
                r.amount,
                r.revenue_date as date,
                r.description,
                '' as category,
                '' as vendor
            FROM revenues r
            JOIN projects p ON r.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE 1=1 {user_filter} {date_filter}
            
            UNION ALL
            
            SELECT 
                c.contract_number,
                c.client_name,
                p.project_name,
                'Expense' as type,
                e.amount,
                e.expense_date as date,
                e.description,
                e.category,
                e.vendor_name
            FROM expenditures e
            JOIN projects p ON e.project_id = p.id
            JOIN contracts c ON p.contract_id = c.id
            WHERE 1=1 {user_filter}
        """
        
        if start_date and end_date:
            query += f" AND e.expense_date BETWEEN '{start_date}' AND '{end_date}'"
        
        query += " ORDER BY date DESC"
        
        results = conn.execute(query, params).fetchall()
        conn.close()
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        writer.writerow(['Contract', 'Client', 'Project', 'Type', 'Amount', 'Date', 'Description', 'Category', 'Vendor'])
        
        for row in results:
            writer.writerow([
                row['contract_number'],
                row['client_name'],
                row['project_name'],
                row['type'],
                row['amount'],
                row['date'],
                row['description'],
                row['category'] or '',
                row['vendor'] or ''
            ])
        
        output.seek(0)
        bytes_output = BytesIO()
        bytes_output.write(output.getvalue().encode('utf-8'))
        bytes_output.seek(0)
        
        filename = f'profit_loss_{datetime.now().strftime("%Y%m%d")}.csv'
        
        return send_file(
            bytes_output,
            mimetype='text/csv',
            as_attachment=True,
            download_name=filename
        )

    # ============ USER MANAGEMENT ROUTES (ADMIN ONLY) ============

    @app.route('/admin/users/<int:user_id>/role', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def admin_update_user_role(user_id):
        """Update user role""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection
        
        # Prevent admin from changing their own role (security)
        if user_id == current_user.id:
            flash('You cannot change your own role.', 'danger')
            return redirect(url_for('admin_users'))
        
        new_role = request.form.get('role')
        if new_role not in ['admin', 'manager', 'viewer']:
            flash('Invalid role.', 'danger')
            return redirect(url_for('admin_users'))
        
        conn = get_db_connection()
        conn.execute('UPDATE users SET role = ? WHERE id = ?', (new_role, user_id))
        conn.commit()
        conn.close()
        
        flash(f'User role updated to {new_role}.', 'success')
        return redirect(url_for('admin_users'))

    @app.route('/admin/users/<int:user_id>/toggle-status', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def admin_toggle_user_status(user_id):
        """Activate or deactivate user""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection
        
        # Prevent admin from deactivating themselves
        if user_id == current_user.id:
            flash('You cannot deactivate your own account.', 'danger')
            return redirect(url_for('admin_users'))
        
        conn = get_db_connection()
        user = conn.execute('SELECT is_active FROM users WHERE id = ?', (user_id,)).fetchone()
        
        if user:
            new_status = 0 if user['is_active'] == 1 else 1
            conn.execute('UPDATE users SET is_active = ? WHERE id = ?', (new_status, user_id))
            conn.commit()
            status_text = 'activated' if new_status == 1 else 'deactivated'
            flash(f'User has been {status_text}.', 'success')
        
        conn.close()
        return redirect(url_for('admin_users'))


    # ============ USER MANAGEMENT ROUTES ============

    @app.route('/admin/users')
    @login_required
    @role_required(['admin'])
    def admin_users():
        """User management page - Admin only""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection
        
        conn = get_db_connection()
        users = conn.execute('''
            SELECT id, username, email, role, is_active, first_name, last_name, 
                phone, department, profile_picture, created_at, last_login
            FROM users
            ORDER BY created_at DESC
        ''').fetchall()
        conn.close()
        
        return render_template('admin/users.html', 
                            users=users,
                            format_date=format_date,
                            format_currency=format_currency)

    @app.route('/admin/users/create', methods=['GET', 'POST'])
    @login_required
    @role_required(['admin'])
    def admin_create_user():
        """Create a new user - Admin only"""
        from auth import hash_password 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection 
        
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')
            role = request.form.get('role')
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            phone = request.form.get('phone')
            department = request.form.get('department')
            
            # Validation
            if not username or not email or not password:
                flash('Username, email, and password are required.', 'danger')
                return redirect(url_for('admin_create_user'))
            
            conn = get_db_connection()
            
            # Check if user exists
            existing = conn.execute('SELECT id FROM users WHERE username = ? OR email = ?', 
                                (username, email)).fetchone()
            if existing:
                flash('Username or email already exists.', 'danger')
                conn.close()
                return redirect(url_for('admin_create_user'))
            
            # Create user
            password_hash = hash_password(password)
            conn.execute('''
                INSERT INTO users (username, email, password_hash, role, first_name, last_name, phone, department, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            ''', (username, email, password_hash, role, first_name, last_name, phone, department))
            conn.commit()
            conn.close()
            
            flash(f'User {username} created successfully!', 'success')
            return redirect(url_for('admin_users'))
        
        return render_template('admin/create_user.html')

    @app.route('/admin/users/<int:user_id>/edit', methods=['GET', 'POST'])
    @login_required
    @role_required(['admin'])
    def admin_edit_user(user_id):
        """Edit user - Admin only""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection 
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        
        if not user:
            flash('User not found.', 'danger')
            return redirect(url_for('admin_users'))
        
        if request.method == 'POST':
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            email = request.form.get('email')
            phone = request.form.get('phone')
            role = request.form.get('role')
            department = request.form.get('department')
            is_active = 1 if request.form.get('is_active') == 'on' else 0
            
            conn.execute('''
                UPDATE users 
                SET first_name = ?, last_name = ?, email = ?, phone = ?, 
                    role = ?, department = ?, is_active = ?
                WHERE id = ?
            ''', (first_name, last_name, email, phone, role, department, is_active, user_id))
            conn.commit()
            conn.close()
            
            flash('User updated successfully!', 'success')
            return redirect(url_for('admin_users'))
        
        conn.close()
        return render_template('admin/edit_user.html', user=user, format_date=format_date)

    @app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def admin_delete_user(user_id):
        """Delete user - Admin only""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection
        
        if user_id == current_user.id:
            flash('You cannot delete your own account.', 'danger')
            return redirect(url_for('admin_users'))
        
        conn = get_db_connection()
        
        # Check if user has contracts
        contracts = conn.execute('SELECT COUNT(*) as count FROM contracts WHERE user_id = ?', (user_id,)).fetchone()
        
        if contracts['count'] > 0:
            flash(f'Cannot delete user with {contracts["count"]} contracts. Reassign or delete contracts first.', 'danger')
        else:
            conn.execute('DELETE FROM users WHERE id = ?', (user_id,))
            conn.commit()
            flash('User deleted successfully.', 'success')
        
        conn.close()
        return redirect(url_for('admin_users'))

    # ============ PROFILE ROUTES ============
    @app.route('/profile', methods=['GET', 'POST'])
    @login_required
    def profile():
        """User profile page - Any logged-in user""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection 

        from auth import hash_password, check_password
        from utils import format_date
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (current_user.id,)).fetchone()
        
        if request.method == 'POST':
            first_name = request.form.get('first_name')
            last_name = request.form.get('last_name')
            phone = request.form.get('phone')
            bio = request.form.get('bio')
            department = request.form.get('department')
            current_password = request.form.get('current_password')
            new_password = request.form.get('new_password')
            confirm_password = request.form.get('confirm_password')
            
            # Update basic info
            conn.execute('''
                UPDATE users 
                SET first_name = ?, last_name = ?, phone = ?, bio = ?, department = ?
                WHERE id = ?
            ''', (first_name, last_name, phone, bio, department, current_user.id))
            
            # Update password if provided
            if current_password and new_password:
                if check_password(user['password_hash'], current_password):
                    if new_password == confirm_password and len(new_password) >= 6:
                        new_hash = hash_password(new_password)
                        conn.execute('UPDATE users SET password_hash = ? WHERE id = ?', 
                                (new_hash, current_user.id))
                        flash('Password updated successfully!', 'success')
                    else:
                        flash('New password must be at least 6 characters and match confirmation.', 'danger')
                else:
                    flash('Current password is incorrect.', 'danger')
            
            conn.commit()
            conn.close()
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile'))
        
        conn.close()
        return render_template('profile.html', user=user, format_date=format_date)

    @app.route('/profile/upload-picture', methods=['POST'])
    @login_required
    def upload_profile_picture():
        """Upload profile picture"""
        import os
        import uuid
        from werkzeug.utils import secure_filename 
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection 
        
        if 'profile_picture' not in request.files:
            flash('No file selected.', 'danger')
            return redirect(url_for('profile'))
        
        file = request.files['profile_picture']
        
        if file.filename == '':
            flash('No file selected.', 'danger')
            return redirect(url_for('profile'))
        
        if file:
            # Create uploads directory if it doesn't exist
            upload_dir = os.path.join('static', 'uploads', 'profiles')
            os.makedirs(upload_dir, exist_ok=True)
            
            # Generate unique filename
            ext = file.filename.rsplit('.', 1)[1].lower() if '.' in file.filename else 'png'
            filename = f"{current_user.id}_{uuid.uuid4().hex[:8]}.{ext}"
            filepath = os.path.join(upload_dir, filename)
            
            # Save file
            file.save(filepath)
            
            # Update database
            conn = get_db_connection()
            conn.execute('UPDATE users SET profile_picture = ? WHERE id = ?', 
                    (f'/static/uploads/profiles/{filename}', current_user.id))
            conn.commit()
            conn.close()
            
            flash('Profile picture updated!', 'success')
        
        return redirect(url_for('profile'))

    # ============ SETTINGS ROUTES ============

    @app.route('/settings')
    @login_required
    @role_required(['admin'])
    def settings():
        """System settings page - Admin only"""         
        
        
        if DB_TYPE == 'mysql':
            from models_mysql import get_setting, get_expense_categories, get_payment_methods, get_project_statuses, get_contract_statuses 
        else:
            from models_sqlite import get_setting, get_expense_categories, get_payment_methods, get_project_statuses, get_contract_statuses  

        company_name = get_setting('company_name', 'Contract Manager')
        currency_symbol = get_setting('currency_symbol', '$')
        currency_code = get_setting('currency_code', 'USD')
        invoice_prefix = get_setting('invoice_prefix', 'INV')
        items_per_page = get_setting('items_per_page', '20')
        
        expense_categories = get_expense_categories(active_only=False)
        payment_methods = get_payment_methods(active_only=False)
        project_statuses = get_project_statuses()
        contract_statuses = get_contract_statuses()
        
        return render_template('settings.html',
                            company_name=company_name,
                            currency_symbol=currency_symbol,
                            currency_code=currency_code,
                            invoice_prefix=invoice_prefix,
                            items_per_page=items_per_page,
                            expense_categories=expense_categories,
                            payment_methods=payment_methods,
                            project_statuses=project_statuses,
                            contract_statuses=contract_statuses)


    @app.route('/settings/update', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def update_settings():
        """Update system settings""" 
        
        if DB_TYPE == 'mysql':
            from models_mysql import update_setting
        else:
            from models_sqlite import update_setting
        
        update_setting('company_name', request.form.get('company_name', 'Contract Manager'))
        update_setting('currency_symbol', request.form.get('currency_symbol', '$'))
        update_setting('currency_code', request.form.get('currency_code', 'USD'))
        update_setting('invoice_prefix', request.form.get('invoice_prefix', 'INV'))
        update_setting('items_per_page', request.form.get('items_per_page', '20'))
        
        flash('Settings updated successfully!', 'success')
        return redirect(url_for('settings'))

    @app.route('/settings/expense-category/add', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def add_expense_category(): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import add_expense_category 
        else:
            from models_sqlite import add_expense_category  
        
        name = request.form.get('name', '').strip().lower()
        if name:
            success, message = add_expense_category(name)
            flash(message, 'success' if success else 'danger')
        else:
            flash('Category name is required', 'danger')
        
        return redirect(url_for('settings'))

    @app.route('/settings/expense-category/<int:category_id>/delete', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def delete_expense_category(category_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import delete_expense_category
        else:
            from models_sqlite import delete_expense_category 
        
        delete_expense_category(category_id)
        flash('Category deleted', 'success')
        return redirect(url_for('settings'))

    @app.route('/settings/payment-method/add', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def add_payment_method(): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import add_payment_method
        else:
            from models_sqlite import add_payment_method 
        
        name = request.form.get('name', '').strip().lower()
        requires_details = 1 if request.form.get('requires_details') == 'on' else 0
        
        if name:
            success, message = add_payment_method(name, requires_details)
            flash(message, 'success' if success else 'danger')
        else:
            flash('Payment method name is required', 'danger')
        
        return redirect(url_for('settings'))

    @app.route('/settings/payment-method/<int:method_id>/delete', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def delete_payment_method(method_id): 
        
        if DB_TYPE == 'mysql':
            from models_mysql import delete_payment_method
        else:
            from models_sqlite import delete_payment_method 
        
        delete_payment_method(method_id)
        flash('Payment method deleted', 'success')
        return redirect(url_for('settings'))

    @app.route('/settings/project-status/add', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def add_project_status():  
        if DB_TYPE == 'mysql':
            from models_mysql import add_project_status
        else:
            from models_sqlite import add_project_status 
        
        name = request.form.get('name', '').strip().lower()
        color_class = request.form.get('color_class', 'gray')
        
        if name:
            success, message = add_project_status(name, color_class)
            flash(message, 'success' if success else 'danger')
        else:
            flash('Status name is required', 'danger')
        
        return redirect(url_for('settings'))

    @app.route('/settings/project-status/<int:status_id>/delete', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def delete_project_status(status_id): 
        if DB_TYPE == 'mysql':
            from models_mysql import delete_project_status
        else:
            from models_sqlite import delete_project_status 
        
        delete_project_status(status_id)
        flash('Status deleted', 'success')
        return redirect(url_for('settings'))

    @app.route('/settings/contract-status/add', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def add_contract_status(): 
        if DB_TYPE == 'mysql':
            from models_mysql import add_contract_status
        else:
            from models_sqlite import add_contract_status 
        
        name = request.form.get('name', '').strip().lower()
        color_class = request.form.get('color_class', 'gray')
        
        if name:
            success, message = add_contract_status(name, color_class)
            flash(message, 'success' if success else 'danger')
        else:
            flash('Status name is required', 'danger')
        
        return redirect(url_for('settings'))

    @app.route('/settings/contract-status/<int:status_id>/delete', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def delete_contract_status(status_id): 
        if DB_TYPE == 'mysql':
            from models_mysql import delete_contract_status
        else:
            from models_sqlite import delete_contract_status 
        
        delete_contract_status(status_id)
        flash('Status deleted', 'success')
        return redirect(url_for('settings'))

    @app.route('/settings/theme', methods=['GET', 'POST'])
    @login_required
    def theme_settings():
        """Theme customization page""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_user_theme, save_user_theme
        else:
            from models_sqlite import get_user_theme, save_user_theme 
        
        if request.method == 'POST':
            theme_mode = request.form.get('theme_mode', 'light')
            theme_color = request.form.get('theme_color', 'purple')
            font_size = request.form.get('font_size', 'medium')
            compact_mode = 1 if request.form.get('compact_mode') == 'on' else 0
            
            save_user_theme(current_user.id, theme_mode, theme_color, font_size, compact_mode)
            flash('Theme preferences saved!', 'success')
            return redirect(url_for('theme_settings'))
        
        current_theme = get_user_theme(current_user.id)
        return render_template('settings/theme.html', theme=current_theme)
    # ============ REPORTS ROUTES ============
    
    @app.route('/reports')
    @login_required
    def reports():
        """Enhanced reports page with all report types - Complete rewrite""" 
        if DB_TYPE == 'mysql':
            from models_mysql import get_db_connection
        else:
            from models_sqlite import get_db_connection
        from datetime import datetime, timedelta
        
        conn = get_db_connection()
        
        # Get active tab from URL parameter
        active_tab = request.args.get('tab', 'overview')
        
        # ============ COMMON DATA FOR ALL TABS ============
        # Get all statuses for dropdowns
        contract_statuses = conn.execute('SELECT name FROM contract_statuses ORDER BY name').fetchall()
        project_statuses = conn.execute('SELECT name FROM project_statuses ORDER BY name').fetchall()
        
        # ============ OVERVIEW TAB DATA (Always loads) ============
        if current_user.role == 'admin':
            total_contracts = conn.execute('SELECT COUNT(*) as count FROM contracts').fetchone()['count']
            active_contracts = conn.execute('SELECT COUNT(*) as count FROM contracts WHERE status = "active"').fetchone()['count']
            total_projects = conn.execute('SELECT COUNT(*) as count FROM projects').fetchone()['count']
            completed_projects = conn.execute('SELECT COUNT(*) as count FROM projects WHERE status = "completed"').fetchone()['count']
            completion_rate = round((completed_projects / total_projects * 100), 1) if total_projects > 0 else 0
            
            top_contracts = conn.execute('''
                SELECT contract_number, client_name, contract_value 
                FROM contracts 
                ORDER BY contract_value DESC LIMIT 5
            ''').fetchall()
            
            top_projects = conn.execute('''
                SELECT p.id, p.project_name, 
                    (COALESCE(SUM(r.amount), 0) - COALESCE(SUM(e.amount), 0)) as profit
                FROM projects p
                LEFT JOIN revenues r ON p.id = r.project_id
                LEFT JOIN expenditures e ON p.id = e.project_id
                GROUP BY p.id
                ORDER BY profit DESC LIMIT 5
            ''').fetchall()
        else:
            total_contracts = conn.execute('SELECT COUNT(*) as count FROM contracts WHERE user_id = ?', (current_user.id,)).fetchone()['count']
            active_contracts = conn.execute('SELECT COUNT(*) as count FROM contracts WHERE user_id = ? AND status = "active"', (current_user.id,)).fetchone()['count']
            total_projects = conn.execute('''
                SELECT COUNT(*) as count FROM projects p 
                JOIN contracts c ON p.contract_id = c.id 
                WHERE c.user_id = ?
            ''', (current_user.id,)).fetchone()['count']
            completed_projects = conn.execute('''
                SELECT COUNT(*) as count FROM projects p 
                JOIN contracts c ON p.contract_id = c.id 
                WHERE c.user_id = ? AND p.status = "completed"
            ''', (current_user.id,)).fetchone()['count']
            completion_rate = round((completed_projects / total_projects * 100), 1) if total_projects > 0 else 0
            
            top_contracts = conn.execute('''
                SELECT contract_number, client_name, contract_value 
                FROM contracts 
                WHERE user_id = ?
                ORDER BY contract_value DESC LIMIT 5
            ''', (current_user.id,)).fetchall()
            
            top_projects = conn.execute('''
                SELECT p.id, p.project_name, 
                    (COALESCE(SUM(r.amount), 0) - COALESCE(SUM(e.amount), 0)) as profit
                FROM projects p
                JOIN contracts c ON p.contract_id = c.id
                LEFT JOIN revenues r ON p.id = r.project_id
                LEFT JOIN expenditures e ON p.id = e.project_id
                WHERE c.user_id = ?
                GROUP BY p.id
                ORDER BY profit DESC LIMIT 5
            ''', (current_user.id,)).fetchall()
        
        stats = {
            'total_contracts': total_contracts,
            'active_contracts': active_contracts,
            'total_projects': total_projects,
            'completion_rate': completion_rate,
            'top_contracts': top_contracts,
            'top_projects': top_projects
        }
        
        # ============ CONTRACTS TAB DATA ============
        contract_date_from = request.args.get('contract_date_from', '')
        contract_date_to = request.args.get('contract_date_to', '')
        contract_status = request.args.get('contract_status', '')
        search_contract_number = request.args.get('search_contract_number', '')
        search_client_name = request.args.get('search_client_name', '')
        
        has_contract_filters = any([contract_date_from, contract_date_to, contract_status, search_contract_number, search_client_name])
        
        if not has_contract_filters and not contract_date_from and not contract_date_to:
            contract_date_to = datetime.now().strftime('%Y-%m-%d')
            contract_date_from = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        # Build contract query
        contract_query = '''
            SELECT c.*, 
                (SELECT COALESCE(SUM(amount), 0) FROM revenues r 
                    JOIN projects p ON r.project_id = p.id WHERE p.contract_id = c.id) as total_revenue,
                (SELECT COALESCE(SUM(amount), 0) FROM expenditures e 
                    JOIN projects p ON e.project_id = p.id WHERE p.contract_id = c.id) as total_expense
            FROM contracts c
            WHERE 1=1
        '''
        contract_params = []
        
        if contract_date_from and contract_date_to:
            contract_query += " AND c.created_at BETWEEN ? AND ?"
            contract_params.extend([contract_date_from, contract_date_to])
        elif contract_date_from:
            contract_query += " AND c.created_at >= ?"
            contract_params.append(contract_date_from)
        elif contract_date_to:
            contract_query += " AND c.created_at <= ?"
            contract_params.append(contract_date_to)
        
        if search_contract_number:
            contract_query += " AND c.contract_number LIKE ?"
            contract_params.append(f"%{search_contract_number}%")
        
        if search_client_name:
            contract_query += " AND c.client_name LIKE ?"
            contract_params.append(f"%{search_client_name}%")
        
        if contract_status:
            contract_query += " AND c.status = ?"
            contract_params.append(contract_status)
        
        if current_user.role != 'admin':
            contract_query += " AND c.user_id = ?"
            contract_params.append(current_user.id)
        
        contract_query += " ORDER BY c.created_at DESC LIMIT 500"
        
        all_contracts = conn.execute(contract_query, contract_params).fetchall()
        
        contract_totals = {
            'total_revenue': sum(float(c['total_revenue']) for c in all_contracts) if all_contracts else 0,
            'total_expense': sum(float(c['total_expense']) for c in all_contracts) if all_contracts else 0,
            'total_profit': sum(float(c['total_revenue']) - float(c['total_expense']) for c in all_contracts) if all_contracts else 0
        }
        
        # ============ PROJECTS TAB DATA ============
        date_from = request.args.get('date_from', '')
        date_to = request.args.get('date_to', '')
        project_status = request.args.get('project_status', '')
        search_project = request.args.get('search_project', '')
        search_contract = request.args.get('search_contract', '')
        search_client = request.args.get('search_client', '')
        
        has_filters = any([date_from, date_to, project_status, search_project, search_contract, search_client])
        
        if not has_filters and not date_from and not date_to:
            date_to = datetime.now().strftime('%Y-%m-%d')
            date_from = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        # Build project query
        project_query = '''
            SELECT p.*, c.contract_number, c.client_name,
                COALESCE(SUM(r.amount), 0) as total_revenue,
                COALESCE(SUM(e.amount), 0) as total_expense
            FROM projects p
            JOIN contracts c ON p.contract_id = c.id
            LEFT JOIN revenues r ON p.id = r.project_id
            LEFT JOIN expenditures e ON p.id = e.project_id
            WHERE 1=1
        '''
        project_params = []
        
        if date_from and date_to:
            project_query += " AND p.created_at BETWEEN ? AND ?"
            project_params.extend([date_from, date_to])
        elif date_from:
            project_query += " AND p.created_at >= ?"
            project_params.append(date_from)
        elif date_to:
            project_query += " AND p.created_at <= ?"
            project_params.append(date_to)
        
        if search_project:
            project_query += " AND p.project_name LIKE ?"
            project_params.append(f"%{search_project}%")
        
        if search_contract:
            project_query += " AND c.contract_number LIKE ?"
            project_params.append(f"%{search_contract}%")
        
        if search_client:
            project_query += " AND c.client_name LIKE ?"
            project_params.append(f"%{search_client}%")
        
        if project_status:
            project_query += " AND p.status = ?"
            project_params.append(project_status)
        
        if current_user.role != 'admin':
            project_query += " AND c.user_id = ?"
            project_params.append(current_user.id)
        
        project_query += " GROUP BY p.id ORDER BY p.created_at DESC LIMIT 500"
        
        all_projects = conn.execute(project_query, project_params).fetchall()
        
        # Calculate project totals
        total_planned = sum(float(p['planned_budget']) for p in all_projects) if all_projects else 0
        total_revenue_projects = sum(float(p['total_revenue']) for p in all_projects) if all_projects else 0
        total_expense_projects = sum(float(p['total_expense']) for p in all_projects) if all_projects else 0
        total_profit_projects = total_revenue_projects - total_expense_projects
        
        projects_with_margin = []
        for p in all_projects:
            profit = float(p['total_revenue']) - float(p['total_expense'])
            margin = (profit / float(p['total_revenue']) * 100) if float(p['total_revenue']) > 0 else 0
            projects_with_margin.append({
                'project_name': p['project_name'],
                'contract_number': p['contract_number'],
                'client_name': p['client_name'],
                'planned_budget': p['planned_budget'],
                'actual_budget': p['actual_budget'],
                'total_revenue': float(p['total_revenue']),
                'total_expense': float(p['total_expense']),
                'profit': profit,
                'margin': margin,
                'status': p['status']
            })
        
        # ============ FINANCIAL SUMMARY TAB DATA ============
        if current_user.role == 'admin':
            total_revenue_all = conn.execute('SELECT COALESCE(SUM(amount), 0) as total FROM revenues').fetchone()['total']
            total_expense_all = conn.execute('SELECT COALESCE(SUM(amount), 0) as total FROM expenditures').fetchone()['total']
            revenue_count = conn.execute('SELECT COUNT(*) as count FROM revenues').fetchone()['count']
            expense_count = conn.execute('SELECT COUNT(*) as count FROM expenditures').fetchone()['count']
            
            revenue_by_method = conn.execute('''
                SELECT payment_method, COALESCE(SUM(amount), 0) as total
                FROM revenues
                GROUP BY payment_method
                ORDER BY total DESC
            ''').fetchall()
            
            expense_by_category = conn.execute('''
                SELECT category, COALESCE(SUM(amount), 0) as total
                FROM expenditures
                GROUP BY category
                ORDER BY total DESC
            ''').fetchall()
        else:
            total_revenue_all = conn.execute('''
                SELECT COALESCE(SUM(r.amount), 0) as total 
                FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            ''', (current_user.id,)).fetchone()['total']
            
            total_expense_all = conn.execute('''
                SELECT COALESCE(SUM(e.amount), 0) as total 
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            ''', (current_user.id,)).fetchone()['total']
            
            revenue_count = conn.execute('''
                SELECT COUNT(*) as count 
                FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            ''', (current_user.id,)).fetchone()['count']
            
            expense_count = conn.execute('''
                SELECT COUNT(*) as count 
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
            ''', (current_user.id,)).fetchone()['count']
            
            revenue_by_method = conn.execute('''
                SELECT r.payment_method, COALESCE(SUM(r.amount), 0) as total
                FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
                GROUP BY r.payment_method
                ORDER BY total DESC
            ''', (current_user.id,)).fetchall()
            
            expense_by_category = conn.execute('''
                SELECT e.category, COALESCE(SUM(e.amount), 0) as total
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ?
                GROUP BY e.category
                ORDER BY total DESC
            ''', (current_user.id,)).fetchall()
        
        financial_summary = {
            'total_revenue': float(total_revenue_all) if total_revenue_all else 0,
            'total_expense': float(total_expense_all) if total_expense_all else 0,
            'net_profit': float(total_revenue_all) - float(total_expense_all) if total_revenue_all and total_expense_all else 0,
            'profit_margin': (float(total_revenue_all) - float(total_expense_all)) / float(total_revenue_all) * 100 if float(total_revenue_all) > 0 else 0,
            'revenue_count': revenue_count or 0,
            'expense_count': expense_count or 0,
            'revenue_by_method': revenue_by_method,
            'expense_by_category': expense_by_category
        }
        
        # ============ PROFIT & LOSS TAB DATA ============
        pl_date_from = request.args.get('pl_date_from', '')
        pl_date_to = request.args.get('pl_date_to', '')
        pl_type = request.args.get('pl_type', 'all')
        
        pl_has_filters = any([pl_date_from, pl_date_to, pl_type != 'all'])
        
        if not pl_has_filters and not pl_date_from and not pl_date_to:
            pl_date_to = datetime.now().strftime('%Y-%m-%d')
            pl_date_from = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        # Build date filter for PL
        pl_date_condition = ""
        pl_date_params = []
        if pl_date_from and pl_date_to:
            pl_date_condition = "AND revenue_date BETWEEN ? AND ?"
            pl_date_params = [pl_date_from, pl_date_to]
        elif pl_date_from:
            pl_date_condition = "AND revenue_date >= ?"
            pl_date_params = [pl_date_from]
        elif pl_date_to:
            pl_date_condition = "AND revenue_date <= ?"
            pl_date_params = [pl_date_to]
        
        # Revenue breakdown
        if current_user.role == 'admin':
            revenue_query = f"""
                SELECT description, amount, revenue_date FROM revenues
                WHERE 1=1 {pl_date_condition if pl_date_condition else ''}
                ORDER BY revenue_date DESC LIMIT 100
            """
            revenue_breakdown = conn.execute(revenue_query, pl_date_params).fetchall()
            
            expense_query = f"""
                SELECT category, description, amount, expense_date FROM expenditures
                WHERE 1=1 {pl_date_condition.replace('revenue_date', 'expense_date') if pl_date_condition else ''}
                ORDER BY expense_date DESC LIMIT 100
            """
            expense_breakdown = conn.execute(expense_query, pl_date_params).fetchall()
        else:
            revenue_query = f"""
                SELECT r.description, r.amount, r.revenue_date FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ? {pl_date_condition if pl_date_condition else ''}
                ORDER BY r.revenue_date DESC LIMIT 100
            """
            revenue_breakdown = conn.execute(revenue_query, [current_user.id] + pl_date_params).fetchall()
            
            expense_query = f"""
                SELECT e.category, e.description, e.amount, e.expense_date FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ? {pl_date_condition.replace('revenue_date', 'expense_date') if pl_date_condition else ''}
                ORDER BY e.expense_date DESC LIMIT 100
            """
            expense_breakdown = conn.execute(expense_query, [current_user.id] + pl_date_params).fetchall()
        
        # Filter by type if needed
        if pl_type == 'revenue':
            expense_breakdown = []
        elif pl_type == 'expense':
            revenue_breakdown = []
        
        profit_loss = {
            'total_revenue': sum(float(r['amount']) for r in revenue_breakdown) if revenue_breakdown else 0,
            'total_expense': sum(float(e['amount']) for e in expense_breakdown) if expense_breakdown else 0,
            'net_profit': (sum(float(r['amount']) for r in revenue_breakdown) if revenue_breakdown else 0) - (sum(float(e['amount']) for e in expense_breakdown) if expense_breakdown else 0),
            'profit_margin': 0,
            'revenue_breakdown': revenue_breakdown,
            'expense_breakdown': expense_breakdown
        }
        profit_loss['profit_margin'] = (profit_loss['net_profit'] / profit_loss['total_revenue'] * 100) if profit_loss['total_revenue'] > 0 else 0
        
        # ============ TRANSACTIONS LOG TAB DATA ============
        trans_date_from = request.args.get('trans_date_from', '')
        trans_date_to = request.args.get('trans_date_to', '')
        trans_type = request.args.get('trans_type', 'all')
        
        trans_has_filters = any([trans_date_from, trans_date_to, trans_type != 'all'])
        
        if not trans_has_filters and not trans_date_from and not trans_date_to:
            trans_date_to = datetime.now().strftime('%Y-%m-%d')
            trans_date_from = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        # Build transaction query
        trans_date_condition = ""
        trans_date_params = []
        if trans_date_from and trans_date_to:
            trans_date_condition = "AND date BETWEEN ? AND ?"
            trans_date_params = [trans_date_from, trans_date_to]
        elif trans_date_from:
            trans_date_condition = "AND date >= ?"
            trans_date_params = [trans_date_from]
        elif trans_date_to:
            trans_date_condition = "AND date <= ?"
            trans_date_params = [trans_date_to]
        
        if current_user.role == 'admin':
            trans_query = f"""
                SELECT 'revenue' as type, r.id, r.amount, r.revenue_date as date, r.description,
                    r.payment_method, p.project_name, c.contract_number
                FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE 1=1 {trans_date_condition}
                UNION ALL
                SELECT 'expense' as type, e.id, e.amount, e.expense_date as date, e.description,
                    e.payment_method, p.project_name, c.contract_number
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE 1=1 {trans_date_condition.replace('date', 'expense_date') if trans_date_condition else ''}
                ORDER BY date DESC LIMIT 200
            """
            transaction_log = conn.execute(trans_query, trans_date_params + trans_date_params if trans_date_params else []).fetchall()
        else:
            trans_query = f"""
                SELECT 'revenue' as type, r.id, r.amount, r.revenue_date as date, r.description,
                    r.payment_method, p.project_name, c.contract_number
                FROM revenues r
                JOIN projects p ON r.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ? {trans_date_condition}
                UNION ALL
                SELECT 'expense' as type, e.id, e.amount, e.expense_date as date, e.description,
                    e.payment_method, p.project_name, c.contract_number
                FROM expenditures e
                JOIN projects p ON e.project_id = p.id
                JOIN contracts c ON p.contract_id = c.id
                WHERE c.user_id = ? {trans_date_condition.replace('date', 'expense_date') if trans_date_condition else ''}
                ORDER BY date DESC LIMIT 200
            """
            transaction_log = conn.execute(trans_query, [current_user.id] + trans_date_params + [current_user.id] + trans_date_params).fetchall()
        
        # Filter by type
        if trans_type == 'revenue':
            transaction_log = [t for t in transaction_log if t['type'] == 'revenue']
        elif trans_type == 'expense':
            transaction_log = [t for t in transaction_log if t['type'] == 'expense']
        
        conn.close()
        
        reports_data = {
            'contracts': all_contracts,
            'contract_totals': contract_totals,
            'projects': projects_with_margin,
            'project_totals': {
                'total_planned': total_planned,
                'total_revenue': total_revenue_projects,
                'total_expense': total_expense_projects,
                'total_profit': total_profit_projects,
                'profit_margin': (total_profit_projects / total_revenue_projects * 100) if total_revenue_projects > 0 else 0
            }
        }
        
        return render_template('reports.html', 
                            # Common
                            active_tab=active_tab,
                            stats=stats,
                            reports=reports_data,
                            contract_statuses=contract_statuses,
                            project_statuses=project_statuses,
                            # Financial Summary
                            financial_summary=financial_summary,
                            # Profit & Loss
                            profit_loss=profit_loss,
                            pl_date_from=pl_date_from,
                            pl_date_to=pl_date_to,
                            pl_type=pl_type,
                            pl_has_filters=pl_has_filters,
                            # Transactions Log
                            transactions_log=transaction_log,
                            trans_date_from=trans_date_from,
                            trans_date_to=trans_date_to,
                            trans_type=trans_type,
                            trans_has_filters=trans_has_filters,
                            # Contracts filters
                            contract_date_from=contract_date_from,
                            contract_date_to=contract_date_to,
                            selected_contract_status=contract_status,
                            search_contract_number=search_contract_number,
                            search_client_name=search_client_name,
                            has_contract_filters=has_contract_filters,
                            # Projects filters
                            date_from=date_from,
                            date_to=date_to,
                            selected_status=project_status,
                            search_project=search_project,
                            search_contract=search_contract,
                            search_client=search_client,
                            has_filters=has_filters,
                            format_currency=format_currency,
                            format_date=format_date)


    @app.route('/reports/export-contracts')
    @login_required
    def export_contracts_csv():
        contracts = Contract.get_by_user(current_user.id, current_user.role)
        
        if not contracts:
            flash('No contracts to export.', 'warning')
            return redirect(url_for('reports'))
        
        # Convert to list of dicts for CSV
        data = []
        for contract in contracts:
            data.append({
                'Contract Number': contract['contract_number'],
                'Client': contract['client_name'],
                'Value': contract['contract_value'],
                'Start Date': contract['start_date'],
                'End Date': contract['end_date'],
                'Status': contract['status'],
                'Projects': contract['project_count'],
                'Total Revenue': contract['total_revenue'],
                'Total Expense': contract['total_expense'],
                'Profit': contract['total_revenue'] - contract['total_expense']
            })
        
        csv_data = export_to_csv(data, 'contracts_export')
        
        output = BytesIO()
        output.write(csv_data.encode('utf-8'))
        output.seek(0)
        
        return send_file(
            output,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'contracts_export_{datetime.now().strftime("%Y%m%d")}.csv'
        )
    
    # ============ API ROUTES (JSON) ============
    
    @app.route('/api/contracts')
    @login_required
    def api_contracts():
        contracts = Contract.get_by_user(current_user.id, current_user.role)
        return json_response(True, data=[dict(c) for c in contracts])
    
    @app.route('/api/projects/<int:contract_id>')
    @login_required
    def api_projects(contract_id):
        projects = Project.get_by_contract(contract_id)
        return json_response(True, data=[dict(p) for p in projects])
    
    @app.route('/api/financials/<int:project_id>')
    @login_required
    def api_financials(project_id):
        financials = Project.get_financial_summary(project_id)
        return json_response(True, data={
            'revenues': [dict(r) for r in financials['revenues']],
            'expenditures': [dict(e) for e in financials['expenditures']]
        })
    
    # ============ AJAX API FOR SETTINGS ============

    @app.route('/api/settings/expense-category', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def api_add_expense_category(): 
        if DB_TYPE == 'mysql':
            from models_mysql import add_expense_category
        else:
            from models_sqlite import add_expense_category
        import json
        
        data = request.get_json()
        name = data.get('name', '').strip().lower()
        
        if name:
            success, message = add_expense_category(name)
            return jsonify({'success': success, 'message': message, 'name': name})
        return jsonify({'success': False, 'message': 'Category name is required'})

    @app.route('/api/settings/expense-category/<int:category_id>', methods=['DELETE'])
    @login_required
    @role_required(['admin'])
    def api_delete_expense_category(category_id): 
        if DB_TYPE == 'mysql':
            from models_mysql import delete_expense_category
        else:
            from models_sqlite import delete_expense_category
        
        delete_expense_category(category_id)
        return jsonify({'success': True, 'message': 'Category deleted'})

    @app.route('/api/settings/payment-method', methods=['POST'])
    @login_required
    @role_required(['admin'])
    def api_add_payment_method(): 
        if DB_TYPE == 'mysql':
            from models_mysql import add_payment_method
        else:
            from models_sqlite import add_payment_method
        import json
        
        data = request.get_json()
        name = data.get('name', '').strip().lower()
        requires_details = 1 if data.get('requires_details') else 0
        
        if name:
            success, message = add_payment_method(name, requires_details)
            return jsonify({'success': success, 'message': message, 'name': name, 'requires_details': requires_details})
        return jsonify({'success': False, 'message': 'Payment method name is required'})

    @app.route('/api/settings/payment-method/<int:method_id>', methods=['DELETE'])
    @login_required
    @role_required(['admin'])
    def api_delete_payment_method(method_id): 
        if DB_TYPE == 'mysql':
            from models_mysql import delete_payment_method
        else:
            from models_sqlite import delete_payment_method
        
        delete_payment_method(method_id)
        return jsonify({'success': True, 'message': 'Payment method deleted'})