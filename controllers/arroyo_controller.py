"""
Arroyo TEC/Laser Controller wrapper
Supports both real hardware and simulation mode
Supports combo, separate, tec_only, and laser_only modes
"""

import sys
import os
from typing import Optional
import logging
from time import sleep
import serial.tools.list_ports

# Add parent directory to path to import serial_interface
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from serial_interface import arroyo as ArroyoDriver
except ImportError:
    ArroyoDriver = None


class ArroyoController:
    """Wrapper for Arroyo instrument control"""
    
    def __init__(self, 
                 simulation_mode: bool = False,
                 mode: str = 'combo',  # combo, separate, tec_only, laser_only
                 port: Optional[str] = None,
                 tec_port: Optional[str] = None,
                 laser_port: Optional[str] = None):
        """
        Initialize Arroyo controller
        
        Args:
            simulation_mode: If True, use simulation mode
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
        self.device: Optional[ArroyoDriver] = None  # For combo/single-device modes
        self.tec_device: Optional[ArroyoDriver] = None  # For separate/tec_only mode
        self.laser_device: Optional[ArroyoDriver] = None  # For separate/laser_only mode
        
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Simulation state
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
        """
        Connect to Arroyo device(s) based on mode
        
        Returns:
            True if successful
        """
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
                    try:
                        self.tec_device = ArroyoDriver(port=self.tec_port, timeout=0.5, write_timeout=0.5)
                        tec_ok = True
                        self.logger.info(f"Connected to Arroyo TEC device on {self.tec_device.port}")
                    except Exception as e:
                        self.logger.error(f"Failed to connect to TEC device on {self.tec_port}: {e}")
                else:
                    # Auto-detect TEC device
                    try:
                        ports = list(serial.tools.list_ports.comports())
                        for port_info in ports:
                            port = port_info[0]
                            description = port_info[1]
                            if "USB Serial Port" in description or "Arroyo" in description or "FTDI" in description:
                                try:
                                    test_device = ArroyoDriver(port=port, timeout=0.5, write_timeout=0.5)
                                    # Check device type from IDN
                                    if hasattr(test_device, 'idn_string') and test_device.idn_string:
                                        idn_upper = test_device.idn_string.upper()
                                        if 'TEC' in idn_upper or 'TEMPERATURE' in idn_upper:
                                            self.tec_device = test_device
                                            tec_ok = True
                                            self.logger.info(f"Auto-detected TEC device on {self.tec_device.port}")
                                            break
                                    else:
                                        test_device.close()
                                except:
                                    continue
                    except Exception as e:
                        self.logger.warning(f"Could not auto-detect TEC device: {e}")
                
                # Connect Laser device
                if self.laser_port:
                    try:
                        self.laser_device = ArroyoDriver(port=self.laser_port, timeout=0.5, write_timeout=0.5)
                        laser_ok = True
                        self.logger.info(f"Connected to Arroyo Laser device on {self.laser_device.port}")
                    except Exception as e:
                        self.logger.error(f"Failed to connect to Laser device on {self.laser_port}: {e}")
                else:
                    # Auto-detect Laser device (different port than TEC)
                    try:
                        ports = list(serial.tools.list_ports.comports())
                        for port_info in ports:
                            port = port_info[0]
                            description = port_info[1]
                            # Skip if this is the TEC port
                            if self.tec_device and port == self.tec_device.port:
                                continue
                            if "USB Serial Port" in description or "Arroyo" in description or "FTDI" in description:
                                try:
                                    test_device = ArroyoDriver(port=port, timeout=0.5, write_timeout=0.5)
                                    # Check device type from IDN
                                    if hasattr(test_device, 'idn_string') and test_device.idn_string:
                                        idn_upper = test_device.idn_string.upper()
                                        if 'LASER' in idn_upper or 'LD' in idn_upper:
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
    
    def disconnect(self):
        """Disconnect from device(s)"""
        if not self.simulation_mode:
            if self.device:
                try:
                    self.device.close()
                except:
                    pass
            if self.tec_device:
                try:
                    self.tec_device.close()
                except:
                    pass
            if self.laser_device:
                try:
                    self.laser_device.close()
                except:
                    pass
        
        self.connected = False
        self.device = None
        self.tec_device = None
        self.laser_device = None
        self.logger.info("Disconnected from Arroyo")
    
    def set_tec_temperature(self, temperature: float, retries: int = 3, retry_delay: float = 0.1) -> bool:
        """
        Set TEC temperature setpoint with retry logic
        
        Args:
            temperature: Temperature in Celsius
            retries: Number of retry attempts (default 3)
            retry_delay: Delay between retries in seconds (default 0.1s)
        
        Returns:
            True if successful
        """
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_temp_setpoint = temperature
            self.logger.info(f"Simulation: Setting TEC setpoint to {temperature}°C")
            return True
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            self.logger.error("TEC control not available in laser_only mode")
            return False
        
        if not target_device:
            self.logger.error("TEC device not connected")
            return False
        
        # Retry logic for serial port timeouts
        for attempt in range(retries):
            try:
                result = target_device.set_temp(temperature)
                if result:
                    return True
                # If result is False, retry
                if attempt < retries - 1:
                    self.logger.debug(f"Retry {attempt + 1}/{retries} for set_tec_temperature")
                    sleep(retry_delay)
            except Exception as e:
                if attempt < retries - 1:
                    self.logger.warning(f"Error setting TEC temperature (attempt {attempt + 1}/{retries}): {e}")
                    sleep(retry_delay)
                else:
                    self.logger.error(f"Error setting TEC temperature after {retries} attempts: {e}")
                    return False
        
        return False
    
    def read_temperature(self) -> Optional[float]:
        """
        Read actual TEC temperature
        
        Returns:
            Temperature in Celsius, or None if error
        """
        if not self.connected:
            return None
        
        if self.simulation_mode:
            # Simulate temperature approaching setpoint
            diff = self._sim_temp_setpoint - self._sim_temp_actual
            self._sim_temp_actual += diff * 0.1  # Gradual approach
            return round(self._sim_temp_actual, 2)
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            return None  # TEC not available
        
        if not target_device:
            return None
        
        try:
            return target_device.read_temp()
        except Exception as e:
            # Log at debug level - these are expected during test execution when port is busy
            self.logger.debug(f"Could not read temperature (port may be busy): {e}")
            return None
    
    def read_set_temperature(self) -> Optional[float]:
        """Read TEC setpoint"""
        if not self.connected:
            return None
        
        if self.simulation_mode:
            return self._sim_temp_setpoint
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            return None  # TEC not available
        
        if not target_device:
            return None
        
        try:
            return target_device.read_set_temp()
        except Exception as e:
            self.logger.error(f"Error reading set temperature: {e}")
            return None
    
    def set_laser_current(self, current: float, retries: int = 3, retry_delay: float = 0.1) -> bool:
        """
        Set laser current with retry logic
        
        Args:
            current: Current in Amps
            retries: Number of retry attempts (default 3)
            retry_delay: Delay between retries in seconds (default 0.1s)
        
        Returns:
            True if successful
        """
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_laser_current_setpoint = current
            self._sim_laser_current_actual = current
            # Simulate power based on current
            self._sim_laser_power = current * 0.5  # Rough approximation
            self.logger.info(f"Simulation: Setting laser current to {current}A")
            return True
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.laser_device
        elif self.mode == 'tec_only':
            self.logger.error("Laser control not available in tec_only mode")
            return False
        
        if not target_device:
            self.logger.error("Laser device not connected")
            return False
        
        # Retry logic for serial port timeouts
        for attempt in range(retries):
            try:
                result = target_device.laser_set_current(current)
                if result:
                    return True
                # If result is False, retry
                if attempt < retries - 1:
                    self.logger.debug(f"Retry {attempt + 1}/{retries} for set_laser_current")
                    sleep(retry_delay)
            except Exception as e:
                if attempt < retries - 1:
                    self.logger.warning(f"Error setting laser current (attempt {attempt + 1}/{retries}): {e}")
                    sleep(retry_delay)
                else:
                    self.logger.error(f"Error setting laser current after {retries} attempts: {e}")
                    return False
        
        return False
    
    def read_laser_current(self) -> Optional[float]:
        """
        Read actual laser current
        
        Returns:
            Current in Amps, or None if error
        """
        if not self.connected:
            return None
        
        if self.simulation_mode:
            return self._sim_laser_current_actual
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.laser_device
        elif self.mode == 'tec_only':
            return None  # Laser not available
        
        if not target_device:
            return None
        
        try:
            return target_device.laser_read_current()
        except Exception as e:
            # Log at debug level - these are expected during test execution when port is busy
            self.logger.debug(f"Could not read laser current (port may be busy): {e}")
            return None
    
    def read_laser_power(self) -> Optional[float]:
        """
        Read laser power (if available)
        
        Returns:
            Power in mW, or None if not available
        """
        if not self.connected:
            return None
        
        if self.simulation_mode:
            return self._sim_laser_power
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.laser_device
        elif self.mode == 'tec_only':
            return None  # Laser not available
        
        if not target_device:
            return None
        
        try:
            # Try to read monitor diode power
            return target_device.laser_read_monitor_diode_power()
        except Exception as e:
            self.logger.debug(f"Could not read laser power: {e}")
            return None
    
    def set_output(self, enabled: bool) -> bool:
        """
        Enable/disable TEC output
        
        Args:
            enabled: True to enable, False to disable
        
        Returns:
            True if successful
        """
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_output_enabled = enabled
            self.logger.info(f"Simulation: TEC Output {'enabled' if enabled else 'disabled'}")
            return True
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            self.logger.error("TEC control not available in laser_only mode")
            return False
        
        if not target_device:
            self.logger.error("TEC device not connected")
            return False
        
        try:
            return target_device.set_output(1 if enabled else 0)
        except Exception as e:
            self.logger.error(f"Error setting TEC output: {e}")
            return False
    
    def read_output(self) -> Optional[int]:
        """Read TEC output status"""
        if not self.connected:
            return None
        
        if self.simulation_mode:
            return 1 if self._sim_output_enabled else 0
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            return None  # TEC not available
        
        if not target_device:
            return None
        
        try:
            return target_device.read_output()
        except Exception as e:
            self.logger.error(f"Error reading output: {e}")
            return None
    
    def laser_set_output(self, enabled: bool) -> bool:
        """
        Enable/disable laser output
        
        Args:
            enabled: True to enable, False to disable
        
        Returns:
            True if successful
        """
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_laser_output_enabled = enabled
            # Auto-enable TEC when laser is enabled (only in combo mode)
            if enabled and self.mode == 'combo':
                self._sim_output_enabled = True
            self.logger.info(f"Simulation: Laser Output {'enabled' if enabled else 'disabled'}")
            return True
        
        # Route based on mode
        target_device = None
        tec_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
            if self.mode == 'combo':
                tec_device = self.device  # Same device for combo
        elif self.mode == 'separate':
            target_device = self.laser_device
            tec_device = self.tec_device  # Separate TEC device
        elif self.mode == 'tec_only':
            self.logger.error("Laser control not available in tec_only mode")
            return False
        
        if not target_device:
            self.logger.error("Laser device not connected")
            return False
        
        try:
            # Auto-enable TEC when laser is enabled (if TEC device available)
            if enabled and tec_device:
                try:
                    tec_device.set_output(1)
                except:
                    pass  # Non-critical if TEC enable fails
            return target_device.laser_set_output(1 if enabled else 0)
        except Exception as e:
            self.logger.error(f"Error setting laser output: {e}")
            return False
    
    def laser_read_output(self) -> Optional[int]:
        """Read laser output status"""
        if not self.connected:
            return None
        
        if self.simulation_mode:
            return 1 if self._sim_laser_output_enabled else 0
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.laser_device
        elif self.mode == 'tec_only':
            return None  # Laser not available
        
        if not target_device:
            return None
        
        try:
            return target_device.laser_read_output()
        except Exception as e:
            # Log at debug level instead of error level - this is expected during test execution
            # when the serial port may be busy with other operations
            self.logger.debug(f"Could not read laser output (port may be busy): {e}")
            return None
    
    def set_max_temperature(self, max_temp: float) -> bool:
        """Set maximum temperature limit"""
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_max_temp = max_temp
            self.logger.info(f"Simulation: Max temperature set to {max_temp}°C")
            return True
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'tec_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.tec_device
        elif self.mode == 'laser_only':
            self.logger.error("TEC control not available in laser_only mode")
            return False
        
        if not target_device:
            self.logger.error("TEC device not connected")
            return False
        
        try:
            return target_device.set_THI_limit(max_temp)
        except Exception as e:
            self.logger.error(f"Error setting max temperature: {e}")
            return False
    
    def set_max_current(self, max_current_ma: float) -> bool:
        """Set maximum current limit
        
        Args:
            max_current_ma: Maximum current limit in mA
        """
        if not self.connected:
            return False
        
        if self.simulation_mode:
            self._sim_max_current = max_current_ma / 1000.0  # Store in A for simulation
            self.logger.info(f"Simulation: Max current set to {max_current_ma}mA")
            return True
        
        # Route based on mode
        target_device = None
        if self.mode in ['combo', 'laser_only']:
            target_device = self.device
        elif self.mode == 'separate':
            target_device = self.laser_device
        elif self.mode == 'tec_only':
            self.logger.error("Laser control not available in tec_only mode")
            return False
        
        if not target_device:
            self.logger.error("Laser device not connected")
            return False
        
        try:
            if hasattr(target_device, 'laser_set_current_limit'):
                return target_device.laser_set_current_limit(max_current_ma)
            return False
        except Exception as e:
            # Log at warning level - this is non-critical and may timeout during initialization
            self.logger.warning(f"Could not set max current (may timeout during init): {e}")
            return False

