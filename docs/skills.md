# Skills Development

## Overview

Skills extend Dumclaw's capabilities. They can be simple scripts or complex integrations.

## Structure

```
skills/
└── my-skill/
    ├── manifest.json      # Skill metadata
    ├── execute.py         # Entry point
    ├── lib/               # Dependencies (optional)
    └── assets/            # Static files (optional)
```

## Manifest Schema (v2.0)

```json
{
  "version": "2.0",
  "name": "weather",
  "version": "1.0.0",
  "description": "Get weather forecasts",
  "long_description": "Full weather info including hourly and weekly forecasts",
  
  "author": {
    "name": "Dumclaw Team",
    "npub": "npub1dumclaw..."
  },
  
  "category": "productivity",
  "tier": "dumclaw",
  
  "entrypoint": "execute.py",
  "language": "python",
  
  "actions": [
    {
      "name": "get_weather",
      "description": "Get current weather for a location",
      "parameters": [
        {
          "name": "location",
          "type": "string",
          "description": "City name or coordinates",
          "required": true
        },
        {
          "name": "units",
          "type": "string",
          "description": "celsius or fahrenheit",
          "required": false,
          "default": "celsius",
          "enum_values": ["celsius", "fahrenheit"]
        }
      ],
      "returns": "object"
    }
  ],
  
  "dependencies": [
    {
      "name": "requests",
      "version": ">=2.28.0",
      "optional": false
    }
  ],
  
  "resources": [
    {
      "name": "icons",
      "path": "assets/icons",
      "description": "Weather condition icons"
    }
  ],
  
  "env_vars": {
    "WEATHER_API_KEY": "API key for weather service"
  },
  
  "examples": [
    "Get weather for Tokyo",
    "What's the forecast for London in fahrenheit?"
  ],
  
  "tags": ["weather", "forecast", "meteorology"],
  "price_sats": 0,
  "license": "MIT"
}
```

## Example Skill

### execute.py

```python
"""
Weather Skill - Get weather forecasts
"""

import os
import requests

MANIFEST = {
    "name": "weather",
    "version": "1.0.0"
}

def get_weather(location: str, units: str = "celsius") -> dict:
    """
    Get current weather for a location.
    
    Args:
        location: City name or coordinates
        units: 'celsius' or 'fahrenheit'
    
    Returns:
        Weather data dictionary
    """
    api_key = os.environ.get("WEATHER_API_KEY")
    if not api_key:
        return {
            "error": "WEATHER_API_KEY not set",
            "setup": "Set env var or use free API"
        }
    
    # API call
    response = requests.get(
        "https://api.weather.example.com/current",
        params={"location": location, "units": units, "key": api_key}
    )
    
    if response.status_code != 200:
        return {"error": f"API error: {response.status_code}"}
    
    data = response.json()
    
    return {
        "location": data["name"],
        "temp": data["temp"],
        "condition": data["condition"],
        "humidity": data["humidity"],
        "units": units
    }

def get_forecast(location: str, days: int = 7) -> dict:
    """Get weather forecast."""
    # Implementation
    pass

def execute(**kwargs):
    """Default action dispatcher."""
    action = kwargs.pop("action", "get_weather")
    
    if action == "get_weather":
        return get_weather(**kwargs)
    elif action == "get_forecast":
        return get_forecast(**kwargs)
    else:
        return {"error": f"Unknown action: {action}"}
```

## Installation

### From Directory

```bash
cp -r /path/to/my-skill ~/.dumclaw/skills/
dumclaw skills reload
```

### From Marketplace

```bash
dumclaw skills install weather
```

### From URL

```bash
dumclaw skills install https://example.com/weather-skill.tar.gz
```

## Testing

```bash
# Test skill loads
dumclaw skills list

# Test execution
dumclaw skills run weather --action get_weather --location Tokyo

# Verbose output
dumclaw skills run weather --action get_weather --location Tokyo --verbose
```

## Publishing

```bash
# Publish to ContextVM
dumclaw skills publish my-skill --price 100

# Update published skill
dumclaw skills publish my-skill --version 1.1.0
```

## Best Practices

1. **Error Handling**: Always return `{"error": "..."}` instead of raising
2. **Validation**: Validate parameters before API calls
3. **Caching**: Cache results for repeated queries
4. **Timeout**: Set reasonable timeouts (default 30s)
5. **Privacy**: Never log or expose user data

## Optional Skills

| Skill | Description | Category |
|-------|-------------|----------|
| [piggybank](./skills/piggybank.md) | NIP-47 wallet provider, Lightning payments | payments |
