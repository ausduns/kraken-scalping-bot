import yaml
import os
from pathlib import Path

class Config:
    def __init__(self, config_path="config.yaml"):
        self.config_path = Path(config_path)
        self.data = self._load_config()

    def _load_config(self):
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found at {self.config_path}")
        with open(self.config_path, "r") as f:
            return yaml.safe_load(f)

    def get(self, key, default=None):
        """Retrieve a value by dot-notation key (e.g., 'trading.pairs')."""
        keys = key.split(".")
        value = self.data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

# Global config instance (initialized later or on import if path is fixed)
_config_instance = None

def load_config(path="config.yaml"):
    global _config_instance
    _config_instance = Config(path)
    return _config_instance

def get_config():
    if _config_instance is None:
        return load_config()
    return _config_instance
