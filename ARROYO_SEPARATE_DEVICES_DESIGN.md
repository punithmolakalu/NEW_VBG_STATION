# Design: Config.INI Approach for Separate TEC/Laser Devices

## Overview

Use a **config.ini** file to configure:
- Instrument connections (Arroyo mode, ports, Ando GPIB)
- Recipe paths
- Database connections
- Auto-detection as fallback when not specified

This approach handles:
- ✅ Combo device (TEC + Laser in one unit)
- ✅ Separate devices (TEC device + Laser device)
- ✅ Combo device used only for TEC (TEC-only mode)
- ✅ Combo device used only for Laser (Laser-only mode)

## Config.INI Structure

### Example config.ini

```ini
[Arroyo]
# Mode: combo, separate, tec_only, laser_only
# combo = single device handles both TEC and Laser
# separate = two separate devices (one TEC, one Laser)
# tec_only = combo device used only for TEC control
# laser_only = combo device used only for Laser control
mode = combo

# For combo mode or single-device modes
port = COM3

# For separate mode (optional, auto-detect if not specified)
tec_port = COM3
laser_port = COM4

# Simulation mode (for testing without hardware)
simulation = False

# Maximum laser current limit (mA)
max_current_ma = 500.0

[Ando]
# GPIB address (auto-detect if not specified)
gpib_address = GPIB0::1::INSTR

# Simulation mode
simulation = False

[Database]
# Enable database logging
enabled = True

# SQL Server connection
server = 451-srv-ipssql1\ipssqlsrv
database = IPSMES

[Recipes]
# Default recipe directory path (relative to executable or absolute)
default_path = recipes

# Optional: Default recipe file to load on startup
default_recipe = Test.ini

[Test]
# Auto-center wavelength before test
auto_center_wavelength = True
```

## Implementation Plan

### 1. Update Settings Model (`models/settings.py`)

**Change from JSON to INI format**:

```python
import configparser
from dataclasses import dataclass
from typing import Optional

@dataclass
class Settings:
    """Application settings"""
    # Arroyo settings
    arroyo_mode: str = "combo"  # combo, separate, tec_only, laser_only
    arroyo_port: Optional[str] = None
    arroyo_tec_port: Optional[str] = None
    arroyo_laser_port: Optional[str] = None
    arroyo_simulation: bool = False
    max_laser_current_ma: float = 500.0
    
    # Ando settings
    ando_gpib_address: Optional[str] = None
    ando_simulation: bool = False
    
    # Database settings
    database_enabled: bool = True
    database_server: str = "451-srv-ipssql1\\ipssqlsrv"
    database_name: str = "IPSMES"
    
    # Recipe settings
    recipe_default_path: str = "recipes"
    recipe_default_file: Optional[str] = None
    
    # Test settings
    auto_center_wavelength: bool = True

class SettingsManager:
    def __init__(self, config_file: str = "config.ini"):
        self.config_file = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            config_file
        )
        self.settings = Settings()
        self.load()
    
    def load(self) -> Settings:
        """Load settings from INI file"""
        config = configparser.ConfigParser()
        
        if os.path.exists(self.config_file):
            try:
                config.read(self.config_file)
                
                # Arroyo section
                arroyo = config.get('Arroyo', 'mode', fallback='combo')
                self.settings.arroyo_mode = arroyo
                self.settings.arroyo_port = config.get('Arroyo', 'port', fallback=None) or None
                self.settings.arroyo_tec_port = config.get('Arroyo', 'tec_port', fallback=None) or None
                self.settings.arroyo_laser_port = config.get('Arroyo', 'laser_port', fallback=None) or None
                self.settings.arroyo_simulation = config.getboolean('Arroyo', 'simulation', fallback=False)
                self.settings.max_laser_current_ma = config.getfloat('Arroyo', 'max_current_ma', fallback=500.0)
                
                # Ando section
                self.settings.ando_gpib_address = config.get('Ando', 'gpib_address', fallback=None) or None
                self.settings.ando_simulation = config.getboolean('Ando', 'simulation', fallback=False)
                
                # Database section
                self.settings.database_enabled = config.getboolean('Database', 'enabled', fallback=True)
                self.settings.database_server = config.get('Database', 'server', fallback='451-srv-ipssql1\\ipssqlsrv')
                self.settings.database_name = config.get('Database', 'database', fallback='IPSMES')
                
                # Recipes section
                self.settings.recipe_default_path = config.get('Recipes', 'default_path', fallback='recipes')
                self.settings.recipe_default_file = config.get('Recipes', 'default_recipe', fallback=None) or None
                
                # Test section
                self.settings.auto_center_wavelength = config.getboolean('Test', 'auto_center_wavelength', fallback=True)
                
            except Exception as e:
                print(f"Error loading config.ini: {e}")
                # Use defaults
                self.settings = Settings()
        else:
            # Create default config.ini
            self._create_default_config()
        
        return self.settings
    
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
        
        try:
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            with open(self.config_file, 'w') as f:
                config.write(f)
            return True
        except Exception as e:
            print(f"Error saving config.ini: {e}")
            return False
    
    def _create_default_config(self):
        """Create default config.ini file"""
        self.save()  # Save with defaults
```

### 2. Update ArroyoController (`controllers/arroyo_controller.py`)

**Add mode support**:

```python
class ArroyoController:
    def __init__(self, 
                 simulation_mode: bool = False,
                 mode: str = 'combo',  # combo, separate, tec_only, laser_only
                 port: Optional[str] = None,
                 tec_port: Optional[str] = None,
                 laser_port: Optional[str] = None):
        """
        Initialize Arroyo controller
        
        Args:
            simulation_mode: Use simulation mode
            mode: Device mode - 'combo', 'separate', 'tec_only', 'laser_only'
            port: Serial port for combo mode or single-device modes
            tec_port: Serial port for TEC device (separate mode or tec_only)
            laser_port: Serial port for Laser device (separate mode or laser_only)
        """
        self.simulation_mode = simulation_mode
        self.mode = mode
        self.port = port
        self.tec_port = tec_port
        self.laser_port = laser_port
        
        # Device instances
        self.device = None  # For combo mode
        self.tec_device = None  # For separate/tec_only mode
        self.laser_device = None  # For separate/laser_only mode
        
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Simulation state (same for all modes)
        self._sim_temp_setpoint = 25.0
        self._sim_temp_actual = 25.0
        self._sim_laser_current_setpoint = 0.0
        self._sim_laser_current_actual = 0.0
        self._sim_laser_power = 0.0
        self._sim_output_enabled = False
        self._sim_laser_output_enabled = False
        self._sim_max_temp = 50.0
        self._sim_max_current = 5.0
    
    def connect(self) -> bool:
        """Connect to device(s) based on mode"""
        if self.simulation_mode:
            self.connected = True
            self.logger.info("Arroyo controller in simulation mode")
            return True
        
        if ArroyoDriver is None:
            self.logger.error("Arroyo driver not available")
            return False
        
        try:
            if self.mode == 'combo':
                # Single device handles both TEC and Laser
                if self.port:
                    self.device = ArroyoDriver(port=self.port, timeout=0.5, write_timeout=0.5)
                else:
                    self.device = ArroyoDriver(timeout=0.5, write_timeout=0.5)
                self.connected = True
                self.logger.info(f"Connected to Arroyo combo device on {self.device.port}")
                return True
                
            elif self.mode == 'tec_only':
                # Combo device used only for TEC
                if self.port:
                    self.device = ArroyoDriver(port=self.port, timeout=0.5, write_timeout=0.5)
                else:
                    self.device = ArroyoDriver(timeout=0.5, write_timeout=0.5)
                self.connected = True
                self.logger.info(f"Connected to Arroyo device (TEC-only) on {self.device.port}")
                return True
                
            elif self.mode == 'laser_only':
                # Combo device used only for Laser
                if self.port:
                    self.device = ArroyoDriver(port=self.port, timeout=0.5, write_timeout=0.5)
                else:
                    self.device = ArroyoDriver(timeout=0.5, write_timeout=0.5)
                self.connected = True
                self.logger.info(f"Connected to Arroyo device (Laser-only) on {self.device.port}")
                return True
                
            elif self.mode == 'separate':
                # Two separate devices
                tec_ok = False
                laser_ok = False
                
                # Connect TEC device
                if self.tec_port:
                    self.tec_device = ArroyoDriver(port=self.tec_port, timeout=0.5, write_timeout=0.5)
                    tec_ok = True
                    self.logger.info(f"Connected to Arroyo TEC device on {self.tec_device.port}")
                else:
                    # Auto-detect TEC device
                    try:
                        self.tec_device = ArroyoDriver(timeout=0.5, write_timeout=0.5)
                        # Check if it's a TEC device
                        if hasattr(self.tec_device, 'device_type') and self.tec_device.device_type == 'TEC':
                            tec_ok = True
                            self.logger.info(f"Auto-detected TEC device on {self.tec_device.port}")
                        else:
                            self.logger.warning("Auto-detected device is not a TEC device")
                            self.tec_device.close()
                            self.tec_device = None
                    except Exception as e:
                        self.logger.warning(f"Could not auto-detect TEC device: {e}")
                
                # Connect Laser device
                if self.laser_port:
                    self.laser_device = ArroyoDriver(port=self.laser_port, timeout=0.5, write_timeout=0.5)
                    laser_ok = True
                    self.logger.info(f"Connected to Arroyo Laser device on {self.laser_device.port}")
                else:
                    # Auto-detect Laser device
                    try:
                        # Try to find a different port than TEC
                        available_ports = [p[0] for p in serial.tools.list_ports.comports()]
                        if self.tec_device:
                            available_ports = [p for p in available_ports if p != self.tec_device.port]
                        
                        for port in available_ports:
                            try:
                                test_device = ArroyoDriver(port=port, timeout=0.5, write_timeout=0.5)
                                if hasattr(test_device, 'device_type') and test_device.device_type == 'LASER':
                                    self.laser_device = test_device
                                    laser_ok = True
                                    self.logger.info(f"Auto-detected Laser device on {self.laser_device.port}")
                                    break
                                else:
                                    test_device.close()
                            except:
                                continue
                    except Exception as e:
                        self.logger.warning(f"Could not auto-detect Laser device: {e}")
                
                self.connected = tec_ok or laser_ok  # Connected if at least one device works
                if not tec_ok:
                    self.logger.warning("TEC device not connected - TEC features disabled")
                if not laser_ok:
                    self.logger.warning("Laser device not connected - Laser features disabled")
                
                return self.connected
            else:
                self.logger.error(f"Unknown mode: {self.mode}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to connect to Arroyo: {e}")
            self.connected = False
            return False
    
    def set_tec_temperature(self, temperature: float, retries: int = 3, retry_delay: float = 0.1) -> bool:
        """Set TEC temperature - routes to appropriate device based on mode"""
        if self.simulation_mode:
            self._sim_temp_setpoint = temperature
            self.logger.info(f"Simulation: Setting TEC setpoint to {temperature}°C")
            return True
        
        # Route based on mode
        if self.mode in ['combo', 'tec_only']:
            # Use main device
            if not self.device:
                return False
            # ... retry logic with self.device.set_temp()
            
        elif self.mode == 'separate':
            # Use TEC device
            if not self.tec_device:
                self.logger.error("TEC device not connected")
                return False
            # ... retry logic with self.tec_device.set_temp()
            
        elif self.mode == 'laser_only':
            # TEC not available
            self.logger.error("TEC control not available in laser_only mode")
            return False
        
        # ... rest of implementation
    
    def set_laser_current(self, current: float, retries: int = 3, retry_delay: float = 0.1) -> bool:
        """Set laser current - routes to appropriate device based on mode"""
        if self.simulation_mode:
            self._sim_laser_current_setpoint = current
            self.logger.info(f"Simulation: Setting laser current to {current}A")
            return True
        
        # Route based on mode
        if self.mode in ['combo', 'laser_only']:
            # Use main device
            if not self.device:
                return False
            # ... retry logic with self.device.laser_set_current()
            
        elif self.mode == 'separate':
            # Use Laser device
            if not self.laser_device:
                self.logger.error("Laser device not connected")
                return False
            # ... retry logic with self.laser_device.laser_set_current()
            
        elif self.mode == 'tec_only':
            # Laser not available
            self.logger.error("Laser control not available in tec_only mode")
            return False
        
        # ... rest of implementation
```

### 3. Update Settings Tab UI (`views/settings_tab.py`)

**Add mode selection and port configuration**:

```python
# Add mode selection
mode_group = QGroupBox("Arroyo Device Mode")
mode_layout = QVBoxLayout()

self.mode_combo = QComboBox()
self.mode_combo.addItems(['combo', 'separate', 'tec_only', 'laser_only'])
self.mode_combo.currentTextChanged.connect(self.on_mode_changed)
mode_layout.addWidget(QLabel("Mode:"))
mode_layout.addWidget(self.mode_combo)

# Port fields (show/hide based on mode)
self.port_label = QLabel("Port:")
self.port_combo = QComboBox()
self.port_combo.setEditable(True)
mode_layout.addWidget(self.port_label)
mode_layout.addWidget(self.port_combo)

self.tec_port_label = QLabel("TEC Port:")
self.tec_port_combo = QComboBox()
self.tec_port_combo.setEditable(True)
mode_layout.addWidget(self.tec_port_label)
mode_layout.addWidget(self.tec_port_combo)

self.laser_port_label = QLabel("Laser Port:")
self.laser_port_combo = QComboBox()
self.laser_port_combo.setEditable(True)
mode_layout.addWidget(self.laser_port_label)
mode_layout.addWidget(self.laser_port_combo)

# Detect button
detect_btn = QPushButton("Detect Devices")
detect_btn.clicked.connect(self.detect_arroyo_devices)
mode_layout.addWidget(detect_btn)

mode_group.setLayout(mode_layout)
```

### 4. Update Recipe Loading (`views/test_execution_tab.py`)

**Use config.ini recipe path**:

```python
def refresh_recipes(self):
    """Refresh recipe list from config.ini path"""
    self.recipe_combo.clear()
    
    # Get recipe path from settings
    settings = self.settings_manager.get_settings()
    recipe_path = settings.recipe_default_path
    
    # Resolve path (relative to executable or absolute)
    if not os.path.isabs(recipe_path):
        # Relative path - resolve from executable directory
        if getattr(sys, 'frozen', False):
            # Running as executable
            base_path = os.path.dirname(sys.executable)
        else:
            # Running as script
            base_path = os.path.dirname(os.path.dirname(__file__))
        recipes_dir = os.path.join(base_path, recipe_path)
    else:
        recipes_dir = recipe_path
    
    if os.path.exists(recipes_dir):
        for filename in os.listdir(recipes_dir):
            if filename.endswith('.ini'):
                self.recipe_combo.addItem(
                    filename.replace('.ini', ''),
                    os.path.join(recipes_dir, filename)
                )
    
    # Load default recipe if specified
    if settings.recipe_default_file:
        default_path = os.path.join(recipes_dir, settings.recipe_default_file)
        if os.path.exists(default_path):
            index = self.recipe_combo.findText(settings.recipe_default_file.replace('.ini', ''))
            if index >= 0:
                self.recipe_combo.setCurrentIndex(index)
                self.load_recipe_from_path(default_path)
```

### 5. Device Detection Logic

**Add method to Settings Tab**:

```python
def detect_arroyo_devices(self):
    """Scan COM ports and detect Arroyo devices"""
    import serial.tools.list_ports
    
    ports = list(serial.tools.list_ports.comports())
    arroyo_devices = []
    
    for port_info in ports:
        port = port_info[0]
        description = port_info[1]
        
        # Check if it looks like an Arroyo device
        if "USB Serial Port" in description or "Arroyo" in description or "FTDI" in description:
            try:
                # Try to connect and query IDN
                test_ser = serial.Serial(port=port, baudrate=115200, timeout=0.5)
                test_ser.write(b'*IDN?\r\n')
                sleep(0.1)
                idn_response = test_ser.read(256).decode().strip()
                test_ser.close()
                
                if idn_response:
                    # Determine device type from IDN
                    idn_upper = idn_response.upper()
                    device_type = 'UNKNOWN'
                    if 'TEC' in idn_upper and 'LASER' in idn_upper:
                        device_type = 'COMBO'
                    elif 'TEC' in idn_upper or 'TEMPERATURE' in idn_upper:
                        device_type = 'TEC'
                    elif 'LASER' in idn_upper or 'LD' in idn_upper:
                        device_type = 'LASER'
                    
                    arroyo_devices.append({
                        'port': port,
                        'idn': idn_response,
                        'type': device_type
                    })
            except Exception as e:
                continue
    
    # Populate combo boxes based on detected devices
    # Show dialog with detected devices
    # User can select which device(s) to use
```

## Config.INI Examples

### Example 1: Combo Device
```ini
[Arroyo]
mode = combo
port = COM3
simulation = False
```

### Example 2: Separate Devices
```ini
[Arroyo]
mode = separate
tec_port = COM3
laser_port = COM4
simulation = False
```

### Example 3: Combo Device Used Only for TEC
```ini
[Arroyo]
mode = tec_only
port = COM3
simulation = False
```

### Example 4: Auto-Detect (No Ports Specified)
```ini
[Arroyo]
mode = combo
port = 
simulation = False
```

## Migration from config.json

**Backward Compatibility**:
- Check if `config.json` exists → migrate to `config.ini`
- If `config.ini` doesn't exist → create from defaults
- Settings Tab can still save to `config.ini`

## Benefits of Config.INI Approach

1. ✅ **Human-readable**: Easy to edit manually
2. ✅ **Flexible**: Supports all device configurations
3. ✅ **Auto-detection**: Falls back when ports not specified
4. ✅ **Recipe paths**: Configurable recipe directory
5. ✅ **Production-ready**: Easy to configure for different stations
6. ✅ **Version control friendly**: INI files are text-based

## Implementation Steps

1. ✅ Update Settings model to use configparser (INI format)
2. ✅ Update ArroyoController to support all modes
3. ✅ Update Settings Tab UI for mode selection
4. ✅ Add device detection logic
5. ✅ Update recipe loading to use config path
6. ✅ Test with combo device
7. ✅ Test with separate devices
8. ✅ Test with tec_only and laser_only modes
9. ✅ Create default config.ini template

## Questions Resolved

1. **Config format**: ✅ INI file (human-readable, easy to edit)
2. **Device modes**: ✅ combo, separate, tec_only, laser_only
3. **Auto-detection**: ✅ Falls back when ports not specified
4. **Recipe paths**: ✅ Configurable in config.ini
5. **Backward compatibility**: ✅ Migrate from config.json if exists
