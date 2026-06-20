import sys
import os

# Add your application directory to the path
# app_dir = '/home/mukiemir/contractmanagerdemo.ethnicsofts.com/contractmanager'
app_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, app_dir)

# Import your Flask app
from app import app as application

# For Passenger to work
if __name__ == '__main__':
    application.run()
 
 