"""
Application settings management
"""

import configparser
import json
import os
import sys
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict


@dataclass
class Settings:
    """Application settings"""
    # Arroyo settings
    arroyo_mode: str = "combo"  # combo, separate, tec_only, laser_only
    arroyo_port: Optional[str] = None  # For combo/single-device modes
    arroyo_tec_port: Optional[str] = None  # For separate mode - TEC device port
    arroyo_laser_port: Optional[str] = None  # For separate mode - Laser device port
    arroyo_simulation: bool = False
    max_laser_current_ma: float = 500.0  # Maximum laser current limit in mA (default 500mA = 0.5A)
    
    # Ando settings
    ando_gpib_address: Optional[str] = None  # None = auto-detect
    ando_simulation: bool = False
    
    # Database settings
    database_enabled: bool = True
    database_server: str = "451-srv-ipssql1\\ipssqlsrv"
    database_name: str = "IPSMES"
    
    # Recipe settings
    recipe_default_path: str = "recipes"  # Default recipe directory path
    recipe_default_file: Optional[str] = None  # Optional default recipe file to load
    
    # Test settings
    auto_center_wavelength: bool = True  # Auto-center wavelength before test (default enabled)
    
    # Camera settings
    camera_enabled: bool = False
    camera_simulation: bool = True
    camera_device_ids: str = "0,1,2"  # Comma-separated list of camera device IDs to show (e.g., "0,1,2")
    
    
    # Power Meter settings (Gentec)
    power_meter_enabled: bool = False
    power_meter_simulation: bool = True
    power_meter_port: Optional[str] = None  # Serial port or GPIB address for power meter
    
    # Omnicure settings
    omnicure_enabled: bool = True
    omnicure_simulation: bool = False
    omnicure_port: Optional[str] = None  # COM port for Omnicure (e.g., "COM3")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Settings':
        """Create from dictionary"""
        return cls(**data)


class SettingsManager:
    """Manages application settings"""
    
    def __init__(self, config_file: str = "config.ini"):
        """
        Initialize settings manager
        
        Args:
            config_file: Path to settings file (default: config.ini)
        """
        # Determine base directory based on whether we're running as executable or script
        if getattr(sys, 'frozen', False):
            # Running as compiled executable - use executable directory
            base_dir = os.path.dirname(sys.executable)
        else:
            # Running as script - use project root (2 levels up from models/settings.py)
            base_dir = os.path.dirname(os.path.dirname(__file__))
        
        self.config_file = os.path.join(base_dir, config_file)
        self.settings = Settings()
        self.load()
    
    def _migrate_from_json(self) -> bool:
        """Migrate from config.json to config.ini if config.json exists"""
        json_file = self.config_file.replace('.ini', '.json')
        if os.path.exists(json_file):
            try:
                with open(json_file, 'r') as f:
                    data = json.load(f)
                
                # Migrate old JSON settings to new INI format
                config = configparser.ConfigParser()
                
                # Arroyo section
                config['Arroyo'] = {
                    'mode': 'combo',  # Default to combo for old configs
                    'port': data.get('arroyo_port', '') or '',
                    'tec_port': '',
                    'laser_port': '',
                    'simulation': str(data.get('arroyo_simulation', False)),
                    'max_current_ma': str(data.get('max_laser_current_ma', 500.0))
                }
                
                # Ando section
                config['Ando'] = {
                    'gpib_address': data.get('ando_gpib_address', '') or '',
                    'simulation': str(data.get('ando_simulation', False))
                }
                
                # Database section
                config['Database'] = {
                    'enabled': str(data.get('database_enabled', True)),
                    'server': data.get('database_server', '451-srv-ipssql1\\ipssqlsrv'),
                    'database': data.get('database_name', 'IPSMES')
                }
                
                # Recipes section
                config['Recipes'] = {
                    'default_path': 'recipes',
                    'default_recipe': ''
                }
                
                # Test section
                config['Test'] = {
                    'auto_center_wavelength': str(data.get('auto_center_wavelength', True))
                }
                
                # Save new INI file
                with open(self.config_file, 'w') as f:
                    config.write(f)
                
                print(f"Migrated {json_file} to {self.config_file}")
                return True
            except Exception as e:
                print(f"Error migrating config.json: {e}")
                return False
        return False
    
    def load(self) -> Settings:
        """Load settings from INI file"""
        config = configparser.ConfigParser()
        
        # Check if config.ini exists, if not try to migrate from config.json
        if not os.path.exists(self.config_file):
            self._migrate_from_json()
        
        if os.path.exists(self.config_file):
            try:
                config.read(self.config_file)
                
                # Arroyo section
                self.settings.arroyo_mode = config.get('Arroyo', 'mode', fallback='combo')
                port_val = config.get('Arroyo', 'port', fallback='')
                self.settings.arroyo_port = port_val if port_val else None
                tec_port_val = config.get('Arroyo', 'tec_port', fallback='')
                self.settings.arroyo_tec_port = tec_port_val if tec_port_val else None
                laser_port_val = config.get('Arroyo', 'laser_port', fallback='')
                self.settings.arroyo_laser_port = laser_port_val if laser_port_val else None
                self.settings.arroyo_simulation = config.getboolean('Arroyo', 'simulation', fallback=False)
                self.settings.max_laser_current_ma = config.getfloat('Arroyo', 'max_current_ma', fallback=500.0)
                
                # Ando section
                ando_gpib_val = config.get('Ando', 'gpib_address', fallback='')
                self.settings.ando_gpib_address = ando_gpib_val if ando_gpib_val else None
                self.settings.ando_simulation = config.getboolean('Ando', 'simulation', fallback=False)
                
                # Database section
                self.settings.database_enabled = config.getboolean('Database', 'enabled', fallback=True)
                self.settings.database_server = config.get('Database', 'server', fallback='451-srv-ipssql1\\ipssqlsrv')
                self.settings.database_name = config.get('Database', 'database', fallback='IPSMES')
                
                # Recipes section
                self.settings.recipe_default_path = config.get('Recipes', 'default_path', fallback='recipes')
                recipe_file_val = config.get('Recipes', 'default_recipe', fallback='')
                self.settings.recipe_default_file = recipe_file_val if recipe_file_val else None
                
                # Test section
                self.settings.auto_center_wavelength = config.getboolean('Test', 'auto_center_wavelength', fallback=True)
                
                # Camera section
                self.settings.camera_enabled = config.getboolean('Camera', 'enabled', fallback=False)
                self.settings.camera_simulation = config.getboolean('Camera', 'simulation', fallback=True)
                self.settings.camera_device_ids = config.get('Camera', 'device_ids', fallback='0,1,2')
                
                # Power Meter section
                self.settings.power_meter_enabled = config.getboolean('PowerMeter', 'enabled', fallback=False)
                self.settings.power_meter_simulation = config.getboolean('PowerMeter', 'simulation', fallback=True)
                power_meter_port_val = config.get('PowerMeter', 'port', fallback='')
                self.settings.power_meter_port = power_meter_port_val if power_meter_port_val else None
                
                # Omnicure section
                self.settings.omnicure_enabled = config.getboolean('OMNICURE', 'enabled', fallback=True)
                self.settings.omnicure_simulation = config.getboolean('OMNICURE', 'simulation', fallback=False)
                omnicure_port_val = config.get('OMNICURE', 'com_port', fallback='')
                self.settings.omnicure_port = omnicure_port_val if omnicure_port_val else None
                
            except Exception as e:
                print(f"Error loading config.ini: {e}")
                # Use defaults
                self.settings = Settings()
        else:
            # No config file exists - create default config.ini
            self.settings = Settings()
            self._create_default_config()
        
        return self.settings
    
    def _create_default_config(self):
        """Create default config.ini file"""
        config = configparser.ConfigParser()
        
        # Arroyo section
        config['Arroyo'] = {
            'mode': self.settings.arroyo_mode,
            'port': self.settings.arroyo_port or '',
            'tec_port': self.settings.arroyo_tec_port or '',
            'laser_port': self.settings.arroyo_laser_port or '',
            'simulation': str(self.settings.arroyo_simulation),
            'max_current_ma': str(self.settings.max_laser_current_ma)
        }
        
        # Ando section
        config['Ando'] = {
            'gpib_address': self.settings.ando_gpib_address or '',
            'simulation': str(self.settings.ando_simulation)
        }
        
        # Database section
        config['Database'] = {
            'enabled': str(self.settings.database_enabled),
            'server': self.settings.database_server,
            'database': self.settings.database_name
        }
        
        # Recipes section
        config['Recipes'] = {
            'default_path': self.settings.recipe_default_path,
            'default_recipe': self.settings.recipe_default_file or ''
        }
        
        # Test section
        config['Test'] = {
            'auto_center_wavelength': str(self.settings.auto_center_wavelength)
        }
        
        # Camera section
        config['Camera'] = {
            'enabled': str(self.settings.camera_enabled),
            'simulation': str(self.settings.camera_simulation),
            'device_ids': self.settings.camera_device_ids
        }
        
        # Power Meter section
        config['PowerMeter'] = {
            'enabled': str(self.settings.power_meter_enabled),
            'simulation': str(self.settings.power_meter_simulation),
            'port': self.settings.power_meter_port or ''
        }
        
        # Omnicure section
        config['OMNICURE'] = {
            'enabled': str(self.settings.omnicure_enabled),
            'simulation': str(self.settings.omnicure_simulation),
            'com_port': self.settings.omnicure_port or '',
            'auto_connect': 'true'  # Default to auto-connect
        }
        
        try:
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            with open(self.config_file, 'w') as f:
                config.write(f)
        except Exception as e:
            print(f"Error creating default config.ini: {e}")
    
    def save(self) -> bool:
        """Save settings to INI file"""
        config = configparser.ConfigParser()
        
        # Arroyo section
        config['Arroyo'] = {
            'mode': self.settings.arroyo_mode,
            'port': self.settings.arroyo_port or '',
            'tec_port': self.settings.arroyo_tec_port or '',
            'laser_port': self.settings.arroyo_laser_port or '',
            'simulation': str(self.settings.arroyo_simulation),
            'max_current_ma': str(self.settings.max_laser_current_ma)
        }
        
        # Ando section
        config['Ando'] = {
            'gpib_address': self.settings.ando_gpib_address or '',
            'simulation': str(self.settings.ando_simulation)
        }
        
        # Database section
        config['Database'] = {
            'enabled': str(self.settings.database_enabled),
            'server': self.settings.database_server,
            'database': self.settings.database_name
        }
        
        # Recipes section
        config['Recipes'] = {
            'default_path': self.settings.recipe_default_path,
            'default_recipe': self.settings.recipe_default_file or ''
        }
        
        # Test section
        config['Test'] = {
            'auto_center_wavelength': str(self.settings.auto_center_wavelength)
        }
        
        # Camera section
        config['Camera'] = {
            'enabled': str(self.settings.camera_enabled),
            'simulation': str(self.settings.camera_simulation),
            'device_ids': self.settings.camera_device_ids
        }
        
        # Power Meter section
        config['PowerMeter'] = {
            'enabled': str(self.settings.power_meter_enabled),
            'simulation': str(self.settings.power_meter_simulation),
            'port': self.settings.power_meter_port or ''
        }
        
        # Omnicure section
        config['OMNICURE'] = {
            'enabled': str(self.settings.omnicure_enabled),
            'simulation': str(self.settings.omnicure_simulation),
            'com_port': self.settings.omnicure_port or '',
            'auto_connect': 'true'  # Default to auto-connect
        }
        
        try:
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            with open(self.config_file, 'w') as f:
                config.write(f)
            return True
        except Exception as e:
            print(f"Error saving config.ini: {e}")
            return False
    
    def get_settings(self) -> Settings:
        """Get current settings"""
        return self.settings
    
    def update_settings(self, **kwargs):
        """Update settings"""
        for key, value in kwargs.items():
            if hasattr(self.settings, key):
                setattr(self.settings, key, value)
        self.save()

