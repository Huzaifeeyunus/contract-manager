# Contract & Project Financial Manager

A professional, multi-user web application for managing contracts, projects, revenues, and expenditures with role-based access control.

## Features

- **Multi-user System** with roles: Admin, Manager, Viewer
- **Contract Management** - Create, read, update, delete contracts
- **Project Management** - Multiple projects per contract
- **Financial Tracking** - Revenues and expenditures per project
- **Real-time Profitability** - Automatic P&L calculation
- **Mobile Responsive** - Works on phones, tablets, and desktops
- **Audit Logging** - Track all changes
- **CSV Export** - Download contract data
- **Role-Based Permissions** - Granular access control

## Tech Stack

- **Backend**: Python 3.8+ with Flask
- **Database**: SQLite (with foreign keys, indexes)
- **Frontend**: HTML5, TailwindCSS, Alpine.js
- **Authentication**: Flask-Login + Bcrypt

## Installation

### 1. Clone or create project directory

```bash
mkdir contract_manager
cd contract_manager