#!/usr/bin/env python3
"""
EcoSphere AI Setup Script
Automated setup for the climate risk assessment platform
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

def print_step(step_num, message):
    """Print formatted step message"""
    print(f"\n🚀 Step {step_num}: {message}")
    print("=" * 50)

def run_command(command, description=""):
    """Run a command and handle errors"""
    try:
        print(f"Running: {command}")
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error {description}: {e}")
        if e.stdout:
            print(f"stdout: {e.stdout}")
        if e.stderr:
            print(f"stderr: {e.stderr}")
        return False

def create_project_structure():
    """Create project directory structure"""
    directories = [
        "services",
        "data",
        "logs", 
        "cache"
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✅ Created directory: {directory}")

def check_python_version():
    """Check if Python version is compatible"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ Python 3.8 or higher is required")
        print(f"Current version: {version.major}.{version.minor}.{version.micro}")
        return False
    
    print(f"✅ Python version: {version.major}.{version.minor}.{version.micro}")
    return True

def install_dependencies():
    """Install Python dependencies"""
    if not Path("requirements.txt").exists():
        print("❌ requirements.txt not found")
        return False
    
    return run_command("pip install -r requirements.txt", "installing dependencies")

def setup_environment():
    """Setup environment variables"""
    env_file = Path(".env")
    
    if env_file.exists():
        print("✅ .env file already exists")
        return True
    
    # Create basic .env file
    env_content = """# EcoSphere AI Environment Configuration
# Weather API Keys - Replace with your actual API keys
OPENWEATHER_API_KEY=your_openweather_api_key_here
WEATHERAPI_KEY=your_weatherapi_key_here
NASA_API_KEY=DEMO_KEY
NOAA_API_KEY=your_noaa_token_here

# Server Configuration
HOST=0.0.0.0
PORT=8000
WORKERS=1
ENVIRONMENT=development

# CORS
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8080,http://127.0.0.1:3000

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/ecosphere.log

# Cache
CACHE_TIMEOUT=3600
REDIS_URL=redis://localhost:6379

# Database
DATABASE_URL=data/climate_risks.db

# Rate Limiting
RATE_LIMIT_PER_MINUTE=60

# Climate Settings
DEFAULT_TIME_HORIZON=2050
MIN_DATA_QUALITY_SCORE=0.7
"""
    
    with open(env_file, "w") as f:
        f.write(env_content)
    
    print("✅ Created .env file (please update with your API keys)")
    return True

def test_installation():
    """Test if the installation works"""
    print("Testing installation...")
    
    # Test imports
    try:
        import fastapi
        import uvicorn
        import aiohttp
        import pydantic
        print("✅ All dependencies imported successfully")
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    
    # Test config
    try:
        from config import settings
        print("✅ Configuration loaded successfully")
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False
    
    return True

def print_next_steps():
    """Print next steps for the user"""
    print("\n" + "=" * 60)
    print("🎉 SETUP COMPLETE!")
    print("=" * 60)
    
    print("\n📋 Next Steps:")
    print("1. Get your API keys:")
    print("   • OpenWeatherMap: https://openweathermap.org/api")
    print("   • WeatherAPI: https://www.weatherapi.com/")
    
    print("\n2. Update your .env file with real API keys:")
    print("   • Replace 'your_openweather_api_key_here' with your actual key")
    print("   • Replace 'your_weatherapi_key_here' with your actual key")
    
    print("\n3. Start the server:")
    print("   python main.py")
    print("   # OR")
    print("   uvicorn main:app --reload")
    
    print("\n4. Access the API:")
    print("   • API Documentation: http://localhost:8000/docs")
    print("   • Health Check: http://localhost:8000/health")
    print("   • Service Info: http://localhost:8000/")
    
    print("\n5. Test with example:")
    print("""   curl -X POST "http://localhost:8000/api/climate/assess" \\
     -H "Content-Type: application/json" \\
     -d '{
       "location": {
         "latitude": 37.7749,
         "longitude": -122.4194,
         "location_name": "San Francisco"
       },
       "time_horizon": "2050"
     }'""")

def main():
    """Main setup function"""
    print("🌍 EcoSphere AI - Climate Risk Assessment Platform")
    print("🛠️  Automated Setup Script")
    print("=" * 60)
    
    # Step 1: Check Python version
    print_step(1, "Checking Python version")
    if not check_python_version():
        sys.exit(1)
    
    # Step 2: Create project structure
    print_step(2, "Creating project structure")
    create_project_structure()
    
    # Step 3: Install dependencies
    print_step(3, "Installing Python dependencies")
    if not install_dependencies():
        print("⚠️  Warning: Failed to install dependencies")
        print("Please run manually: pip install -r requirements.txt")
    
    # Step 4: Setup environment
    print_step(4, "Setting up environment")
    setup_environment()
    
    # Step 5: Test installation
    print_step(5, "Testing installation")
    if not test_installation():
        print("⚠️  Warning: Installation test failed")
    
    # Step 6: Print next steps
    print_next_steps()

if __name__ == "__main__":
    main()