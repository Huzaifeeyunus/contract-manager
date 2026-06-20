"""
Script to create admin user
Run this after first setup: python create_admin.py
"""

import os
import sqlite3
from auth import hash_password

DB_TYPE = os.environ.get('DB_TYPE', 'sqlite')  # Default to sqlite
if DB_TYPE == 'mysql':
    from models_mysql import get_db_connection, User, init_db
else:
    from models_sqlite import get_db_connection, User, init_db 
    
def create_admin_user():
    """Create an admin user interactively"""
    print("\n" + "=" * 50)
    print("CREATE ADMIN USER")
    print("=" * 50)
    
    username = input("Username: ").strip()
    email = input("Email: ").strip()
    password = input("Password (min 6 chars): ").strip()
    
    if len(password) < 6:
        print("Error: Password must be at least 6 characters.")
        return False
    
    conn = get_db_connection()
    
    # Check if user exists
    existing = conn.execute('SELECT id FROM users WHERE username = ? OR email = ?', 
                           (username, email)).fetchone()
    
    if existing:
        print(f"Error: User with username '{username}' or email '{email}' already exists.")
        conn.close()
        return False
    
    # Create admin user
    password_hash = hash_password(password)
    conn.execute('''
        INSERT INTO users (username, email, password_hash, role, is_active)
        VALUES (?, ?, ?, 'admin', 1)
    ''', (username, email, password_hash))
    conn.commit()
    conn.close()
    
    print(f"\n✓ Admin user '{username}' created successfully!")
    print("You can now log in with admin privileges.")
    return True

if __name__ == '__main__':
    # Initialize database if not exists
    init_db()
    create_admin_user()