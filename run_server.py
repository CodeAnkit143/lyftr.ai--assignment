#!/usr/bin/env python3
"""
PyCharm-friendly server startup script
Run this file directly from PyCharm with proper environment variables set
"""
import os
import sys
import uvicorn

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

# Set default environment variables if not already set
if not os.getenv('WEBHOOK_SECRET'):
    os.environ['WEBHOOK_SECRET'] = 'testsecret123'
    print("Warning: WEBHOOK_SECRET not set, using default 'testsecret123'")

if not os.getenv('DATABASE_URL'):
    os.environ['DATABASE_URL'] = 'sqlite:///./data/app.db'
    print("Warning: DATABASE_URL not set, using default 'sqlite:///./data/app.db'")

if not os.getenv('LOG_LEVEL'):
    os.environ['LOG_LEVEL'] = 'INFO'

# Change to app directory for proper imports
os.chdir(os.path.join(os.path.dirname(__file__), 'app'))

if __name__ == "__main__":
    print("Starting FastAPI server...")
    print(f"WEBHOOK_SECRET: {os.getenv('WEBHOOK_SECRET')}")
    print(f"DATABASE_URL: {os.getenv('DATABASE_URL')}")
    print(f"Server will be available at: http://127.0.0.1:8000")
    print(f"API docs available at: http://127.0.0.1:8000/docs")
    print("-" * 60)
    
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,  # Enable auto-reload on code changes
        log_level=os.getenv('LOG_LEVEL', 'info').lower()
    )
