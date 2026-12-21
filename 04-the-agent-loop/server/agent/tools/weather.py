from typing import Literal

import httpx
from pydantic import BaseModel, Field

from agent.tools.tool import Tool

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

COUNTRY_ALIASES = {
    "uk": "gb",
    "usa": "us",
    "uae": "ae",
}

WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    97: "Heavy thunderstorm",
    99: "Thunderstorm with heavy hail",
}


class WeatherArgs(BaseModel):
    location: str = Field(
        description="City name, optionally with region or country, e.g. 'Lahore', 'London, UK', or 'New York, NY'."
    )
    unit: Literal["celsius", "fahrenheit"] = Field(
        default="celsius",
        description="Temperature unit to use: 'celsius' or 'fahrenheit'.",
    )


def _describe_code(code: int | None) -> str:
    if code is None:
        return "Unknown"
    return WEATHER_CODES.get(code, f"Weather code {code}")


def _matches_qualifiers(place: dict, qualifiers: list[str]) -> bool:
    country_code = (place.get("country_code") or "").casefold()
    haystacks = [
        (place.get("country") or "").casefold(),
        (place.get("admin1") or "").casefold(),
        (place.get("admin2") or "").casefold(),
    ]
    for qualifier in qualifiers:
        norm = qualifier.casefold()
        alias = COUNTRY_ALIASES.get(norm, norm)
        if country_code == alias:
            continue
        if any(norm in text for text in haystacks):
            continue
        return False
    return True


def _geocode(client: httpx.Client, location: str) -> dict | None:
    response = client.get(
        GEOCODING_URL,
        params={"name": location, "count": 1, "language": "en"},
    )
    response.raise_for_status()
    results = response.json().get("results") or []
    if results:
        return results[0]

    # Retry with city name only when comma-separated qualifiers (e.g. "London, UK") fail directly.
    parts = [part.strip() for part in location.split(",") if part.strip()]
    if len(parts) < 2:
        return None

    city, qualifiers = parts[0], parts[1:]
    response = client.get(
        GEOCODING_URL,
        params={"name": city, "count": 10, "language": "en"},
    )
    response.raise_for_status()
    for candidate in response.json().get("results") or []:
        if _matches_qualifiers(candidate, qualifiers):
            return candidate
    return None


def _format_place(place: dict) -> str:
    parts: list[str] = []
    for key in ("name", "admin1", "country"):
        value = place.get(key)
        if value and value not in parts:
            parts.append(value)
    return ", ".join(parts)


def _format_forecast(place: dict, data: dict) -> str:
    current = data.get("current") or {}
    current_units = data.get("current_units") or {}
    daily = data.get("daily") or {}

    temp_unit = current_units.get("temperature_2m", "°C")
    humidity_unit = current_units.get("relative_humidity_2m", "%")
    wind_unit = current_units.get("wind_speed_10m", "km/h")
    tz = data.get("timezone_abbreviation") or data.get("timezone") or ""

    lines = [
        f"Weather for {_format_place(place)} (as of {current.get('time', 'now')} {tz}):".strip(),
        f"- Conditions: {_describe_code(current.get('weather_code'))}",
        (
            f"- Temperature: {current.get('temperature_2m')}{temp_unit} "
            f"(feels like {current.get('apparent_temperature')}{temp_unit})"
        ),
        f"- Humidity: {current.get('relative_humidity_2m')}{humidity_unit}",
        f"- Wind: {current.get('wind_speed_10m')} {wind_unit}",
    ]

    dates = daily.get("time") or []
    if dates:
        lines.append("Forecast:")
        codes = daily.get("weather_code") or []
        highs = daily.get("temperature_2m_max") or []
        lows = daily.get("temperature_2m_min") or []
        precip = daily.get("precipitation_probability_max") or []
        for idx, day in enumerate(dates):
            day_cond = _describe_code(codes[idx]) if idx < len(codes) else "Unknown"
            low = f"{lows[idx]}{temp_unit}" if idx < len(lows) else "N/A"
            high = f"{highs[idx]}{temp_unit}" if idx < len(highs) else "N/A"
            rain = (
                f", precipitation chance {precip[idx]}%"
                if idx < len(precip) and precip[idx] is not None
                else ""
            )
            lines.append(f"- {day}: {day_cond}, {low} to {high}{rain}")

    return "\n".join(lines)


def get_weather(args: WeatherArgs) -> str:
    """Fetch current weather and a 3-day forecast for a location from Open-Meteo."""
    location = args.location.strip()
    if not location:
        return "Please provide a location name."

    try:
        with httpx.Client(timeout=10.0) as client:
            place = _geocode(client, location)
            if place is None:
                return f"Could not find location: {args.location}"

            response = client.get(
                FORECAST_URL,
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": (
                        "temperature_2m,apparent_temperature,"
                        "relative_humidity_2m,weather_code,wind_speed_10m"
                    ),
                    "daily": (
                        "weather_code,temperature_2m_max,"
                        "temperature_2m_min,precipitation_probability_max"
                    ),
                    "temperature_unit": args.unit,
                    "wind_speed_unit": "mph" if args.unit == "fahrenheit" else "kmh",
                    "forecast_days": 3,
                    "timezone": "auto",
                },
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as error:
        return f"Could not fetch weather for {args.location}: {error}"

    if not data.get("current"):
        return f"No weather data available for {args.location}."

    return _format_forecast(place, data)


weather_tool = Tool(
    name="get_weather",
    description="Get the current weather and a 3-day forecast for a city or location",
    args=WeatherArgs,
    execute=get_weather,
)
