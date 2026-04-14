import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables
load_dotenv()

class Settings:
    # API Configuration - Real Weather Services
    OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "your_openweather_api_key")
    WEATHERAPI_KEY = os.getenv("WEATHERAPI_KEY", "your_weatherapi_key")
    CLIMATEDATA_API_KEY = os.getenv("CLIMATEDATA_API_KEY", "your_climatedata_key")
    
    # NASA Climate Data
    NASA_API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")
    
    # NOAA Climate Data
    NOAA_API_KEY = os.getenv("NOAA_API_KEY", "your_noaa_token")
    
    # World Bank Climate Data
    WORLDBANK_API_URL = "https://climateknowledgeportal.worldbank.org/api"
    
    # API URLs
    OPENWEATHER_BASE_URL = "https://api.openweathermap.org/data/2.5"
    OPENWEATHER_CLIMATE_URL = "https://pro.openweathermap.org/data/2.5/climate_normals"
    WEATHERAPI_BASE_URL = "https://api.weatherapi.com/v1"
    NOAA_BASE_URL = "https://www.ncdc.noaa.gov/cdo-web/api/v2"
    NASA_BASE_URL = "https://power.larc.nasa.gov/api/temporal"
    
    # Database
    DATABASE_URL = os.getenv("DATABASE_URL", "data/climate_risks.db")
    
    # Redis Cache
    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
    CACHE_TIMEOUT = int(os.getenv("CACHE_TIMEOUT", 3600))  # 1 hour
    
    # Server Configuration
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 8000))
    WORKERS = int(os.getenv("WORKERS", 1))
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    
    # CORS
    ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:8080").split(",")
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE = os.getenv("LOG_FILE", "logs/ecosphere.log")
    
    # Rate Limiting
    RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", 60))
    
    # Climate Data Settings
    DEFAULT_TIME_HORIZON = os.getenv("DEFAULT_TIME_HORIZON", "2050")
    CLIMATE_SCENARIOS = ["RCP26", "RCP45", "RCP60", "RCP85"]  # IPCC scenarios
    
    # Data Quality Settings
    MIN_DATA_QUALITY_SCORE = float(os.getenv("MIN_DATA_QUALITY_SCORE", 0.7))
    
    @classmethod
    def create_directories(cls):
        """Create necessary directories"""
        Path("data").mkdir(exist_ok=True)
        Path("logs").mkdir(exist_ok=True)
        Path("cache").mkdir(exist_ok=True)
        Path("services").mkdir(exist_ok=True)
        
    @classmethod
    def validate_api_keys(cls):
        """Validate that required API keys are set"""
        required_keys = {
            "OPENWEATHER_API_KEY": cls.OPENWEATHER_API_KEY,
            "WEATHERAPI_KEY": cls.WEATHERAPI_KEY,
        }
        
        missing_keys = []
        demo_keys = []
        
        for key_name, key_value in required_keys.items():
            if not key_value or key_value in ["your_openweather_api_key", "your_weatherapi_key", "demo_key"]:
                if "demo" in key_value.lower() or "your_" in key_value:
                    demo_keys.append(key_name)
                else:
                    missing_keys.append(key_name)
        
        return {
            "missing": missing_keys,
            "demo": demo_keys,
            "valid": len(missing_keys) == 0
        }

# Global settings instance
settings = Settings()

# Create directories on import
settings.create_directories()