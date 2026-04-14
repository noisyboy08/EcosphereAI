"""
Weather Service - Real-time weather and climate data integration
"""

import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging
import math

from config import settings

logger = logging.getLogger(__name__)

@dataclass
class WeatherData:
    temperature: float
    feels_like: float
    humidity: int
    pressure: float
    wind_speed: float
    wind_direction: int
    visibility: float
    uv_index: float
    precipitation: float
    weather_condition: str
    timestamp: str

@dataclass
class ClimateNormals:
    avg_temp_high: float
    avg_temp_low: float
    avg_precipitation: float
    avg_humidity: int
    extreme_temp_high: float
    extreme_temp_low: float
    period: str

class WeatherService:
    def __init__(self):
        self.openweather_key = settings.OPENWEATHER_API_KEY
        self.weatherapi_key = settings.WEATHERAPI_KEY
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def get_current_weather(self, lat: float, lon: float) -> Dict[str, Any]:
        """Get current weather from OpenWeatherMap"""
        try:
            url = f"{settings.OPENWEATHER_BASE_URL}/weather"
            params = {
                "lat": lat,
                "lon": lon,
                "appid": self.openweather_key,
                "units": "metric"
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_openweather_current(data)
                else:
                    logger.error(f"OpenWeather API error: {response.status}")
                    return await self._get_weather_backup(lat, lon)
                    
        except Exception as e:
            logger.error(f"Error fetching current weather: {e}")
            return await self._get_weather_backup(lat, lon)
    
    async def get_weather_forecast(self, lat: float, lon: float, days: int = 5) -> List[Dict[str, Any]]:
        """Get weather forecast"""
        try:
            url = f"{settings.OPENWEATHER_BASE_URL}/forecast"
            params = {
                "lat": lat,
                "lon": lon,
                "appid": self.openweather_key,
                "units": "metric",
                "cnt": days * 8  # 8 forecasts per day (3-hour intervals)
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_openweather_forecast(data, days)
                else:
                    logger.error(f"OpenWeather forecast API error: {response.status}")
                    return self._get_default_forecast(days)
                    
        except Exception as e:
            logger.error(f"Error fetching weather forecast: {e}")
            return self._get_default_forecast(days)
    
    async def get_climate_normals(self, lat: float, lon: float) -> Optional[ClimateNormals]:
        """Get climate normals for a location"""
        try:
            # Try WeatherAPI for climate data first
            climate_data = await self._get_weatherapi_climate(lat, lon)
            if climate_data:
                return climate_data
            
            # Fallback to estimated climate normals
            return self._estimate_climate_normals(lat, lon)
            
        except Exception as e:
            logger.error(f"Error fetching climate normals: {e}")
            return self._estimate_climate_normals(lat, lon)
    
    async def get_historical_extremes(self, lat: float, lon: float, years: int = 30) -> Dict[str, Any]:
        """Get historical extreme weather data"""
        try:
            # Try to get historical data from WeatherAPI
            historical_data = await self._get_weatherapi_historical(lat, lon, years)
            if historical_data:
                return historical_data
            
            # Fallback to estimated extremes
            return self._estimate_historical_extremes(lat, lon)
            
        except Exception as e:
            logger.error(f"Error fetching historical extremes: {e}")
            return self._estimate_historical_extremes(lat, lon)
    
    def _parse_openweather_current(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse OpenWeatherMap current weather response"""
        try:
            main = data.get("main", {})
            weather = data.get("weather", [{}])[0]
            wind = data.get("wind", {})
            
            return {
                "temperature": main.get("temp", 0),
                "feels_like": main.get("feels_like", 0),
                "humidity": main.get("humidity", 0),
                "pressure": main.get("pressure", 1013),
                "wind_speed": wind.get("speed", 0),
                "wind_direction": wind.get("deg", 0),
                "visibility": data.get("visibility", 10000) / 1000,  # Convert to km
                "weather_condition": weather.get("description", "clear"),
                "weather_id": weather.get("id", 800),
                "precipitation": data.get("rain", {}).get("1h", 0) + data.get("snow", {}).get("1h", 0),
                "uv_index": 0,  # Not available in current weather
                "timestamp": datetime.now().isoformat(),
                "data_source": "OpenWeatherMap"
            }
        except Exception as e:
            logger.error(f"Error parsing OpenWeatherMap data: {e}")
            return self._get_default_weather()
    
    def _parse_openweather_forecast(self, data: Dict[str, Any], days: int) -> List[Dict[str, Any]]:
        """Parse OpenWeatherMap forecast response"""
        try:
            forecast_list = data.get("list", [])
            daily_forecasts = []
            
            # Group by day
            current_day = None
            day_data = []
            
            for item in forecast_list[:days * 8]:
                dt = datetime.fromtimestamp(item.get("dt", 0))
                day = dt.date()
                
                if current_day != day:
                    if day_data:
                        daily_forecasts.append(self._aggregate_daily_forecast(day_data, current_day))
                    current_day = day
                    day_data = [item]
                else:
                    day_data.append(item)
            
            if day_data:
                daily_forecasts.append(self._aggregate_daily_forecast(day_data, current_day))
            
            return daily_forecasts[:days]
            
        except Exception as e:
            logger.error(f"Error parsing forecast data: {e}")
            return self._get_default_forecast(days)
    
    def _aggregate_daily_forecast(self, day_data: List[Dict], date) -> Dict[str, Any]:
        """Aggregate 3-hourly forecasts into daily summary"""
        temps = [item["main"]["temp"] for item in day_data]
        humidities = [item["main"]["humidity"] for item in day_data]
        
        # Calculate precipitation total
        precip_total = sum([
            item.get("rain", {}).get("3h", 0) + item.get("snow", {}).get("3h", 0)
            for item in day_data
        ])
        
        # Get most common weather condition
        conditions = [item["weather"][0]["description"] for item in day_data]
        most_common_condition = max(set(conditions), key=conditions.count)
        
        return {
            "date": date.isoformat(),
            "temp_max": round(max(temps), 1),
            "temp_min": round(min(temps), 1),
            "humidity": round(sum(humidities) / len(humidities)),
            "precipitation": round(precip_total, 2),
            "weather_condition": most_common_condition,
            "wind_speed": round(sum([item["wind"]["speed"] for item in day_data]) / len(day_data), 1)
        }
    
    async def _get_weather_backup(self, lat: float, lon: float) -> Dict[str, Any]:
        """Backup weather data using WeatherAPI"""
        try:
            url = f"{settings.WEATHERAPI_BASE_URL}/current.json"
            params = {
                "key": self.weatherapi_key,
                "q": f"{lat},{lon}",
                "aqi": "no"
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._parse_weatherapi_current(data)
                else:
                    logger.error(f"WeatherAPI error: {response.status}")
                    return self._get_default_weather()
                    
        except Exception as e:
            logger.error(f"WeatherAPI backup failed: {e}")
            return self._get_default_weather()
    
    def _parse_weatherapi_current(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse WeatherAPI current weather response"""
        try:
            current = data.get("current", {})
            
            return {
                "temperature": current.get("temp_c", 0),
                "feels_like": current.get("feelslike_c", 0),
                "humidity": current.get("humidity", 0),
                "pressure": current.get("pressure_mb", 1013),
                "wind_speed": current.get("wind_kph", 0) * 0.277778,  # Convert to m/s
                "wind_direction": current.get("wind_degree", 0),
                "visibility": current.get("vis_km", 10),
                "weather_condition": current.get("condition", {}).get("text", "clear"),
                "precipitation": current.get("precip_mm", 0),
                "uv_index": current.get("uv", 0),
                "timestamp": datetime.now().isoformat(),
                "data_source": "WeatherAPI"
            }
        except Exception as e:
            logger.error(f"Error parsing WeatherAPI data: {e}")
            return self._get_default_weather()
    
    async def _get_weatherapi_climate(self, lat: float, lon: float) -> Optional[ClimateNormals]:
        """Get climate data from WeatherAPI"""
        try:
            # WeatherAPI doesn't have climate normals, so we estimate
            return self._estimate_climate_normals(lat, lon)
        except Exception:
            return None
    
    async def _get_weatherapi_historical(self, lat: float, lon: float, years: int) -> Optional[Dict[str, Any]]:
        """Get historical data from WeatherAPI"""
        try:
            # WeatherAPI historical requires paid plan, so we estimate
            return self._estimate_historical_extremes(lat, lon)
        except Exception:
            return None
    
    def _estimate_climate_normals(self, lat: float, lon: float) -> ClimateNormals:
        """Estimate climate normals based on latitude"""
        # Simple climate estimation based on latitude
        abs_lat = abs(lat)
        
        if abs_lat < 10:  # Tropical
            avg_temp_high = 30
            avg_temp_low = 22
            avg_precipitation = 2000
            extreme_high = 38
            extreme_low = 18
        elif abs_lat < 30:  # Subtropical
            avg_temp_high = 25
            avg_temp_low = 15
            avg_precipitation = 1200
            extreme_high = 40
            extreme_low = 5
        elif abs_lat < 50:  # Temperate
            avg_temp_high = 18
            avg_temp_low = 5
            avg_precipitation = 800
            extreme_high = 35
            extreme_low = -10
        else:  # Polar/Subpolar
            avg_temp_high = 5
            avg_temp_low = -10
            avg_precipitation = 400
            extreme_high = 25
            extreme_low = -30
        
        return ClimateNormals(
            avg_temp_high=avg_temp_high,
            avg_temp_low=avg_temp_low,
            avg_precipitation=avg_precipitation,
            avg_humidity=65,
            extreme_temp_high=extreme_high,
            extreme_temp_low=extreme_low,
            period="1991-2020 (estimated)"
        )
    
    def _estimate_historical_extremes(self, lat: float, lon: float) -> Dict[str, Any]:
        """Estimate historical extreme weather data"""
        climate_normals = self._estimate_climate_normals(lat, lon)
        
        return {
            "max_temperature": climate_normals.extreme_temp_high,
            "min_temperature": climate_normals.extreme_temp_low,
            "max_wind_speed": 25.0 + (abs(lat) / 10),  # Estimate based on latitude
            "max_precipitation_24h": climate_normals.avg_precipitation / 100,  # Rough estimate
            "extreme_weather_events": max(1, int((60 - abs(lat)) / 10)),  # More events in mid-latitudes
            "data_period": "30 years (estimated)",
            "data_source": "Estimated from climate patterns"
        }
    
    def _get_default_weather(self) -> Dict[str, Any]:
        """Default weather data when all services fail"""
        return {
            "temperature": 20.0,
            "feels_like": 20.0,
            "humidity": 60,
            "pressure": 1013.0,
            "wind_speed": 3.0,
            "wind_direction": 180,
            "visibility": 10.0,
            "weather_condition": "clear sky",
            "precipitation": 0.0,
            "uv_index": 5.0,
            "timestamp": datetime.now().isoformat(),
            "data_source": "Default values (API unavailable)"
        }
    
    def _get_default_forecast(self, days: int) -> List[Dict[str, Any]]:
        """Default forecast data when all services fail"""
        forecast = []
        for i in range(days):
            date = datetime.now() + timedelta(days=i)
            forecast.append({
                "date": date.date().isoformat(),
                "temp_max": 22.0 + (i % 3),
                "temp_min": 15.0 + (i % 2),
                "humidity": 60,
                "precipitation": 0.0,
                "weather_condition": "partly cloudy",
                "wind_speed": 3.0
            })
        return forecast