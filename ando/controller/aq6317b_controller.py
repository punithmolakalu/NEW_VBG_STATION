"""
Ando AQ6317B Optical Spectrum Analyzer Controller
GP-IB communication layer using PyVISA
"""

import pyvisa
import time
import numpy as np
from typing import Optional, List, Dict, Any, Tuple
import logging

# Import from ando package using relative imports
from ..utils.gpib_commands import get_command

# Import measurement functions using relative imports
from ..measurement import (
    PulseMeasurementController, PulseMeasurementMode,
    PowerMeterController, PowerUnit, PowerDensityUnit, MeasuringRange,
    AnalogOutputController,
    AnalysisController, AnalysisType, CurveFitType,
    EnhancedAnalysisController, SpectralWidthMethod,
    DisplayModeController, DisplayMode
)

# Import panel command controller
from .panel_commands import PanelCommandController


class AQ6317BController:
    """Controller class for Ando AQ6317B Optical Spectrum Analyzer"""
    
    def __init__(self, simulation_mode: bool = False):
        """
        Initialize the controller
        
        Args:
            simulation_mode: If True, use simulation mode without hardware
        """
        self.simulation_mode = simulation_mode
        self.rm = None
        self.instrument = None
        self.connected = False
        # Track auto center last state to avoid attribute errors before first query
        self._last_auto_center = False
        self.current_address = None
        self.logger = logging.getLogger(__name__)
        self._ui_command_hook = None  # UI command hook for notifications
        
        # Simulation data
        self.sim_data = {
            'center_wavelength': 1550.0,  # nm
            'span': 2.0,  # nm
            'start_wavelength': 1549.0,  # nm (center - span/2)
            'stop_wavelength': 1551.0,  # nm (center + span/2)
            'resolution': 0.1,  # nm
            'sensitivity_mode': 'MID',
            'reference_level': -20.0,  # dBm
            'scale': 10.0,  # dB/div
            'auto_center': False,  # Auto center mode
            'analysis_mode': 'DFB-LD',  # Default analysis mode
        }
        
        # Initialize simulation sweep state
        self._simulation_sweep_active = False
        
        # Initialize measurement controllers
        self.pulse_measurement = PulseMeasurementController(self)
        self.power_meter = PowerMeterController(self)
        self.analog_output = AnalogOutputController(self)
        self.analysis = AnalysisController(self)
        self.enhanced_analysis = EnhancedAnalysisController(self)
        self.display_mode = DisplayModeController(self)
        
        # Initialize panel command controller
        self.panel_commands = PanelCommandController(self)
        
        # Always initialize VISA for resource discovery
        self._initialize_visa()
    
    def set_ui_command_hook(self, hook_function):
        """Set the UI command hook for notifications"""
        self._ui_command_hook = hook_function
    
    def send_command(self, command: str) -> bool:
        """Send a command to the instrument and trigger UI hook"""
        try:
            if self.simulation_mode:
                # In simulation mode, just trigger the UI hook
                if self._ui_command_hook:
                    self._ui_command_hook(command)
                return True
            
            if not self.connected:
                return False
            
            # Send command to real instrument
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(command)
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to send command '{command}': {e}")
            return False
    
    def get_auto_center(self) -> bool:
        """Get auto center state"""
        if self.simulation_mode:
            return self.sim_data.get('auto_center', False)
        
        if not self.connected:
            # Return sim_data value if available, otherwise False
            if hasattr(self, 'sim_data'):
                return self.sim_data.get('auto_center', False)
            return False
        
        try:
            response = self.instrument.query("ATCTR?")
            return "1" in response.strip()
        except Exception as e:
            self.logger.error(f"Failed to get auto center state: {e}")
            return False
    
    def set_auto_center_mode(self, enabled: bool) -> bool:
        """Set auto center mode"""
        if self.simulation_mode:
            self.sim_data['auto_center'] = enabled
            self.logger.info(f"Simulation: Set auto center to {'ON' if enabled else 'OFF'}")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"AUTO CENTER {'ON' if enabled else 'OFF'}")
            return True
        
        if not self.connected:
            # Allow toggle even when not connected (simulation mode)
            if not hasattr(self, 'sim_data'):
                self.sim_data = {}
            self.sim_data['auto_center'] = enabled
            self.logger.info(f"Not connected: Set auto center to {'ON' if enabled else 'OFF'}")
            return True
        
        try:
            command = "ATCTR1" if enabled else "ATCTR0"
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"AUTO CENTER {'ON' if enabled else 'OFF'}")
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set auto center mode: {e}")
            return False
    
    def get_sweep_status(self) -> str:
        """Get current sweep status - uses cached value to minimize GPIB queries"""
        if self.simulation_mode:
            # In simulation, check if we have an active sweep
            if hasattr(self, '_simulation_sweep_active') and self._simulation_sweep_active:
                return "REPEAT"  # Simulate active sweep
            else:
                return "STOPPED"  # Simulate idle state
        
        if not self.connected:
            return "DISCONNECTED"
        
        # Use cached sweep status to avoid extra GPIB queries
        # Only query instrument if we don't have cached value or it's been a while
        if not hasattr(self, '_cached_sweep_status') or not hasattr(self, '_sweep_status_cache_time'):
            self._cached_sweep_status = None
            self._sweep_status_cache_time = 0
        
        import time
        current_time = time.time()
        # Cache for 1 second to minimize GPIB queries but still update status
        if self._cached_sweep_status is None or (current_time - self._sweep_status_cache_time) > 1.0:
            try:
                response = self.instrument.query("SWEEP?")
                self._cached_sweep_status = response.strip()
                self._sweep_status_cache_time = current_time
            except Exception as e:
                self.logger.error(f"Failed to get sweep status: {e}")
                return self._cached_sweep_status if self._cached_sweep_status else "UNKNOWN"
        
        return self._cached_sweep_status
    
    def invalidate_sweep_status_cache(self):
        """Invalidate cached sweep status to force refresh on next query"""
        self._cached_sweep_status = None
        self._sweep_status_cache_time = 0
    
    def _initialize_visa(self):
        """Initialize VISA resource manager"""
        # Try multiple backends/paths so we work with NI-VISA and Keysight VISA
        tried = []
        errors = []
        for spec in (None, '@ni', '@ivi', r'C:\\Windows\\System32\\visa64.dll', r'C:\\Windows\\System32\\visa32.dll'):
            try:
                if spec:
                    tried.append(spec)
                    self.rm = pyvisa.ResourceManager(spec)
                else:
                    tried.append('default')
                    self.rm = pyvisa.ResourceManager()
                # Smoke test: query resource list once
                _ = self.rm.list_resources()
                self.logger.info(f"VISA initialized using {tried[-1]} (resources={_})")
                return
            except Exception as e:
                errors.append((spec or 'default', str(e)))
                continue
        # If we get here, all attempts failed
        joined = '; '.join([f"{spec}: {msg}" for spec, msg in errors])
        self.logger.error(f"Failed to initialize VISA via {tried}. Errors: {joined}")
        raise RuntimeError("VISA initialization failed")

    # Convenience wrappers so all code paths use the same low-level I/O
    def query(self, cmd: str) -> str:
        if self.simulation_mode:
            # In simulation we do not support arbitrary queries; callers handle sim_data
            raise AttributeError("query not available in simulation mode")
        if not self.instrument:
            raise AttributeError("query called while not connected")
        return self.instrument.query(cmd)

    def write(self, cmd: str) -> None:
        if self.simulation_mode:
            return
        if not self.instrument:
            raise AttributeError("write called while not connected")
        self.instrument.write(cmd)
    
    def _check_connection(self) -> bool:
        """Check if connection to instrument is still valid"""
        if self.simulation_mode:
            return True
        
        if not self.connected or not self.instrument:
            return False
        
        try:
            # Try a simple query to check connection
            self.instrument.query('*IDN?')
            return True
        except Exception as e:
            self.logger.warning(f"Connection check failed: {e}")
            return False
    
    def connect(self, address: str) -> bool:
        """
        Connect to the instrument
        
        Args:
            address: GP-IB address (e.g., 'GPIB0::1::INSTR')
            
        Returns:
            True if connection successful, False otherwise
        """
        # Check for simulation mode
        if address.upper().startswith('SIM'):
            self.simulation_mode = True
            self.connected = True
            self.current_address = address
            self.logger.info("Connected to simulation mode")
            return True
        
        try:
            if self.rm is None:
                self._initialize_visa()
            
            print(f"DEBUG: Opening resource: {address}")
            self.instrument = self.rm.open_resource(address)
            print(f"DEBUG: Resource opened successfully")
            
            # Set up the instrument for communication
            self.instrument.timeout = 5000  # 5 second timeout for real instruments
            
            # GUI should only READ values, not initialize/change instrument settings
            # Removed all initialization commands:
            # - Removed *RST (reset) - don't reset instrument
            # - Removed STOP - don't stop sweeps
            # - Removed ACTV, DSPA, WRTA, BLKC - don't change trace settings
            # - Removed clear() - don't clear instrument
            
            # Skip *IDN? queries to minimize GPIB commands - just assume connection is successful
            print(f"DEBUG: Connection successful - GUI will only READ values, not change instrument")
            connection_successful = True
            original_timeout = self.instrument.timeout

            # Start collecting input values and trace values immediately
            try:
                # Read all current instrument values
                self.force_read_instrument_values()
                
                # Get initial trace data
                wavelength_data, power_data = self.get_trace_data()
                if len(wavelength_data) > 0 and len(power_data) > 0:
                    pass
                else:
                    pass
                    
            except Exception as e:
                pass

            # FAST: Skip heavy panel command setup for speed
            # Panel commands can be set up later when needed
            
            self.connected = True
            self.simulation_mode = False
            self.current_address = address
            return True
            
        except Exception as e:
            self.logger.error(f"Connection failed: {e}")
            self.connected = False
            return False
    
    def disconnect(self):
        """Disconnect from the instrument and release to local control"""
        if self.instrument:
            try:
                # CRITICAL: Release instrument from remote control to local mode
                # This ensures the instrument returns to LOCAL mode on the front panel
                self.instrument.write('LOCAL')  # Put instrument back to local control
                import time
                time.sleep(0.1)  # Brief wait for command to take effect
            except Exception as e:
                self.logger.warning(f"Could not release instrument to local control: {e}")
            
            try:
                self.instrument.close()
            except Exception as e:
                self.logger.error(f"Error during disconnect: {e}")
        
        self.connected = False
        self.simulation_mode = False
        self.instrument = None
        self.current_address = None
    
    def is_connected(self) -> bool:
        """Check if instrument is connected - NO GPIB QUERY to minimize commands"""
        # Just check the connected flag without querying instrument
        if self.connected and not self.simulation_mode:
            # Return True if we think we're connected, without querying
            return self.instrument is not None
        return self.connected
    
    def get_current_address(self) -> str:
        """Get the current connection address"""
        return self.current_address or "Not connected"
    
    def get_instrument_info(self) -> str:
        """Get a detailed, human-readable instrument information summary.

        Tries multiple vendor-specific queries in addition to *IDN? to gather
        model, serial number, firmware and interface details. Any failing
        queries are ignored so this function never raises.
        """
        if self.simulation_mode:
            return (
                "Instrument: Ando AQ6317B (Simulation)\n"
                f"Address: {self.get_current_address()}\n"
                "Status: Connected (simulation)"
            )
        
        if not self.connected:
            return "Not Connected"
        
        details = {
            "Instrument": None,
            "Model": None,
            "Serial": None,
            "Firmware": None,
            "Address": self.get_current_address(),
            "Vendor": None,
        }
        
        def safe_query(cmd: str) -> str | None:
            try:
                resp = self.instrument.query(cmd)
                if resp is None:
                    return None
                resp = str(resp).strip()
                return resp or None
            except Exception:
                return None
        
        # Standard IDN first
        idn = safe_query('*IDN?')
        if idn:
            details["Instrument"] = idn
            # Try to extract vendor and model from IDN (comma-separated typical)
            parts = [p.strip() for p in idn.split(',')]
            if len(parts) >= 2:
                details["Vendor"] = parts[0] or details["Vendor"]
                details["Model"] = parts[1] or details["Model"]
            # Some instruments put serial in part 2 or 3
            if len(parts) >= 3 and not details["Serial"]:
                details["Serial"] = parts[2] or None
            if len(parts) >= 4 and not details["Firmware"]:
                details["Firmware"] = parts[3] or None
        
        # Try common Ando/OSA specific queries for serial/firmware
        for cmd in ['SNUM?', 'SERIAL?', 'SER?', 'SN?']:
            if not details["Serial"]:
                details["Serial"] = safe_query(cmd)
        for cmd in ['VER?', 'VERSION?', 'FIRMWARE?']:
            if not details["Firmware"]:
                details["Firmware"] = safe_query(cmd)
        if not details["Model"]:
            details["Model"] = safe_query('MODEL?')
        if not details["Vendor"]:
            details["Vendor"] = safe_query('VENDOR?')
        
        # Build summary string
        summary_lines = []
        for key in ["Instrument", "Vendor", "Model", "Serial", "Firmware", "Address"]:
            value = details.get(key)
            if value:
                summary_lines.append(f"{key}: {value}")
        if not summary_lines:
            summary_lines.append("Instrument information unavailable")
        
        return "\n".join(summary_lines)
    
    def set_center_wavelength(self, wavelength: float) -> bool:
        """
        Set center wavelength
        
        Args:
            wavelength: Center wavelength in nm (600.00 to 1750.00)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['center_wavelength'] = wavelength
            
            # Auto-calculate start and stop wavelengths based on current span
            current_span = self.sim_data.get('span', 2.0)
            start_wl = wavelength - current_span/2
            stop_wl = wavelength + current_span/2
            
            # Ensure wavelengths are within valid range (600-1800 nm)
            start_wl = max(600.0, min(1800.0, start_wl))
            stop_wl = max(600.0, min(1800.0, stop_wl))
            
            # Update simulation data with calculated values
            self.sim_data['start_wavelength'] = start_wl
            self.sim_data['stop_wavelength'] = stop_wl
            
            self.logger.info(f"Simulation: Set center wavelength to {wavelength} nm")
            self.logger.info(f"Simulation: Auto-calculated START WL: {start_wl:.3f} nm")
            self.logger.info(f"Simulation: Auto-calculated STOP WL: {stop_wl:.3f} nm")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"CTRWL {wavelength}")
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        # Validate wavelength range
        if not (600.00 <= wavelength <= 1750.00):
            self.logger.error(f"Wavelength {wavelength} nm out of range (600-1750 nm)")
            return False
        
        try:
            # Notify UI immediately so banner shows without delay
            try:
                if self._ui_command_hook:
                    self._ui_command_hook(f"CTRWL {wavelength:.3f}")
            except Exception:
                pass
            # Try different Ando GPIB command formats
            # Format 1: CTRWL 785.00
            command1 = f"CTRWL {wavelength:.2f}"
            # Format 2: CTRWL785.00 (no space)
            command2 = f"CTRWL{wavelength:.2f}"
            # Format 3: CTRWL 785 (integer)
            command3 = f"CTRWL {int(wavelength)}"
            
            # Try the first format
            self.instrument.write(command1)
            self.logger.info(f"Sent command: {command1}")
            
            # Check if instrument is in remote mode
            try:
                remote_status = self.instrument.query("REMOTE?")
                self.logger.info(f"Remote status: {remote_status}")
            except:
                self.logger.warning("Could not check remote status")
            
            # If that doesn't work, try without space
            import time
            time.sleep(0.2)  # Longer delay
            try:
                response = self.instrument.query("CTRWL?")
                current_value = float(response.strip())
                self.logger.info(f"Current center after command: {current_value} nm")
                if abs(current_value - wavelength) > 0.01:
                    self.logger.info(f"Trying alternative format: {command2}")
                    self.instrument.write(command2)
                    time.sleep(0.2)
                    # Check again
                    response2 = self.instrument.query("CTRWL?")
                    current_value2 = float(response2.strip())
                    self.logger.info(f"Current center after alternative command: {current_value2} nm")
            except Exception as e:
                self.logger.error(f"Error checking center wavelength: {e}")
            
            # Add small delay to allow instrument to process
            import time
            time.sleep(0.1)
            
            # Verify the command was accepted by reading back the value
            try:
                response = self.instrument.query("CTRWL?")
                self.logger.info(f"Verification: CTRWL? -> {response}")
                # Check if the value was actually set
                if response.strip():
                    try:
                        set_value = float(response.strip())
                        if abs(set_value - wavelength) < 0.01:  # Within 0.01 nm
                            self.logger.info(f"Center wavelength successfully set to {wavelength} nm")
                        else:
                            self.logger.warning(f"Center wavelength not set correctly. Expected: {wavelength}, Got: {set_value}")
                    except ValueError:
                        self.logger.warning(f"Could not parse center wavelength response: {response}")
            except Exception as e:
                self.logger.warning(f"Could not verify center wavelength setting: {e}")
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set center wavelength: {e}")
            return False
    
    def get_center_wavelength(self) -> float:
        """Get current center wavelength"""
        if self.simulation_mode:
            return self.sim_data['center_wavelength']
        
        if not self.connected:
            return None
        
        try:
            # Use proper Ando GPIB query command
            response = self.query('CTRWL?')
            if response:
                # Check if we got instrument ID instead of wavelength
                if 'ANDO' in response or 'AQ6317B' in response:
                    self.logger.warning("Received instrument ID instead of center wavelength")
                    return None
                
                # Clean the response
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                center_wl = float(clean_response)
                
                # Validate center wavelength range (600-1750 nm)
                if center_wl < 600 or center_wl > 1750:
                    self.logger.warning(f"Center wavelength {center_wl} nm out of range")
                    return None
                
                return center_wl
            else:
                return None
        except Exception as e:
            self.logger.error(f"Failed to get center wavelength: {e}")
            return None
    
    def set_span(self, span: float) -> bool:
        """
        Set wavelength span
        
        Args:
            span: Span in nm (0, 0.5 to 1200.0)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['span'] = span
            
            # Auto-calculate start and stop wavelengths based on current center
            current_center = self.sim_data.get('center_wavelength', 1550.0)
            start_wl = current_center - span/2
            stop_wl = current_center + span/2
            
            # Ensure wavelengths are within valid range (600-1800 nm)
            start_wl = max(600.0, min(1800.0, start_wl))
            stop_wl = max(600.0, min(1800.0, stop_wl))
            
            # Update simulation data with calculated values
            self.sim_data['start_wavelength'] = start_wl
            self.sim_data['stop_wavelength'] = stop_wl
            
            self.logger.info(f"Simulation: Set span to {span} nm")
            self.logger.info(f"Simulation: Auto-calculated START WL: {start_wl:.3f} nm")
            self.logger.info(f"Simulation: Auto-calculated STOP WL: {stop_wl:.3f} nm")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"SPAN {span}")
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        # Validate span range
        if not (span == 0 or (0.5 <= span <= 1200.0)):
            self.logger.error(f"Span {span} nm out of range (0 or 0.5-1200 nm)")
            return False
        
        try:
            # Notify UI immediately
            try:
                if self._ui_command_hook:
                    self._ui_command_hook(f"SPAN {span}")
            except Exception:
                pass
            # Use proper Ando GPIB command
            command = f"SPAN {span:.1f}"
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to set span: {e}")
            return False
    
    def get_span(self) -> float:
        """Get current span"""
        if self.simulation_mode:
            span_value = self.sim_data['span']
            return span_value
        
        if not self.connected:
            return None
        
        try:
            # Use proper Ando GPIB query command
            response = self.query('SPAN?')
            if response:
                # Check if we got instrument ID instead of span
                if 'ANDO' in response or 'AQ6317B' in response:
                    self.logger.warning("Received instrument ID instead of span")
                    return None
                
                # Clean the response
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                span = float(clean_response)
                
                # Validate span range (0.1-1000 nm)
                if span < 0.1 or span > 1000:
                    self.logger.warning(f"Span {span} nm out of range")
                    return None
                
                return span
            else:
                return None
        except Exception as e:
            self.logger.error(f"Failed to get span: {e}")
            return None
    
    def get_start_wavelength(self) -> float:
        """Get current start wavelength"""
        if self.simulation_mode:
            return self.sim_data.get('start_wavelength', 1549.0)
        
        if not self.connected:
            return 1549.0
        
        try:
            # Calculate from center and span
            center = self.get_center_wavelength()
            span = self.get_span()
            start_wl = center - span/2
            return start_wl
        except Exception as e:
            self.logger.error(f"Error getting start wavelength: {e}")
            return None
    
    def get_stop_wavelength(self) -> float:
        """Get current stop wavelength"""
        if self.simulation_mode:
            return self.sim_data.get('stop_wavelength', 1551.0)
        
        if not self.connected:
            return 1551.0
        
        try:
            # Calculate from center and span
            center = self.get_center_wavelength()
            span = self.get_span()
            stop_wl = center + span/2
            return stop_wl
        except Exception as e:
            self.logger.error(f"Error getting stop wavelength: {e}")
            return None
    
    def set_start_wavelength(self, wavelength: float) -> bool:
        """Set start wavelength"""
        if self.simulation_mode:
            self.sim_data['start_wavelength'] = wavelength
            self.logger.info(f"Simulation: Set start wavelength to {wavelength} nm")
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        try:
            # For real instrument, this would send the appropriate GPIB command
            # For now, just log the attempt
            self.logger.info(f"Would set start wavelength to {wavelength} nm")
            return True
        except Exception as e:
            self.logger.error(f"Error setting start wavelength: {e}")
            return False
    
    def set_stop_wavelength(self, wavelength: float) -> bool:
        """Set stop wavelength"""
        if self.simulation_mode:
            self.sim_data['stop_wavelength'] = wavelength
            self.logger.info(f"Simulation: Set stop wavelength to {wavelength} nm")
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        try:
            # For real instrument, this would send the appropriate GPIB command
            # For now, just log the attempt
            self.logger.info(f"Would set stop wavelength to {wavelength} nm")
            return True
        except Exception as e:
            self.logger.error(f"Error setting stop wavelength: {e}")
            return False
    
    def set_reference_level(self, level: float, unit: str = 'dBm') -> bool:
        """
        Set reference level
        
        Args:
            level: Reference level value
            unit: Unit ('dBm', 'pW', 'nW', 'uW', 'mW')
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['reference_level'] = level
            self.logger.info(f"Simulation: Set reference level to {level} {unit}")
            try:
                hook = getattr(self, "_ui_command_hook", None)
                if callable(hook):
                    # DEBUG: Triggering REF LEVEL banner: REFL{level:.1f}
                    hook(f"REFL{level:.1f}")
                else:
                    # DEBUG: No UI command hook for REF LEVEL
                    pass
            except Exception as e:
                # DEBUG: REF LEVEL hook error: {e}
                pass
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        try:
            # Use proper Ando GPIB command based on unit
            if unit == 'dBm' and -90.0 <= level <= 20.0:
                command = f"REFL{level:.1f}"
            elif unit == 'pW' and 1.00 <= level <= 999:
                command = f"REFLP{level:.2f}"
            elif unit == 'nW' and 1.00 <= level <= 999:
                command = f"REFLN{level:.2f}"
            elif unit == 'uW' and 1.00 <= level <= 999:
                command = f"REFLU{level:.2f}"
            elif unit == 'mW' and 1.00 <= level <= 100:
                command = f"REFLM{level:.2f}"
            else:
                self.logger.error(f"Invalid reference level {level} {unit}")
                return False
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            try:
                hook = getattr(self, "_ui_command_hook", None)
                if callable(hook):
                    hook(command)
            except Exception:
                pass
            return True
        except Exception as e:
            self.logger.error(f"Failed to set reference level: {e}")
            return False
    
    def get_reference_level(self) -> float:
        """Get current reference level"""
        if self.simulation_mode:
            return self.sim_data['reference_level']
        
        if not self.connected:
            return None
        
        try:
            # Try different Ando GPIB query commands for reference level
            # Primary command: REFL? (Reference Level query)
            # Also try alternatives in case instrument uses different format
            commands_to_try = ['REFL?', 'REF?', 'LEVEL?', 'REF LEVEL?', 'REFLVL?']
            
            for cmd in commands_to_try:
                try:
                    response = self.instrument.query(cmd)
                    self.logger.info(f"Tried {cmd}, got: {response}")
                    
                    # Check if we got instrument ID instead of reference level
                    if 'ANDO' in response or 'AQ6317B' in response:
                        self.logger.warning(f"Received instrument ID instead of reference level for {cmd}")
                        continue
                    
                    # Clean the response
                    clean_response = response.strip().replace('\r', '').replace('\n', '')
                    if clean_response:
                        ref_level = float(clean_response)
                        
                        # Validate reference level range (wider range: -200 to +50 dBm to accept all valid values)
                        # Some instruments can have very low reference levels (e.g., -90 dBm)
                        if ref_level > 50 or ref_level < -200:
                            self.logger.warning(f"Reference level {ref_level} dBm seems unreasonable, trying next command")
                            continue
                        
                        # Store the value for fallback
                        self._last_reference_level = ref_level
                        print(f"[REF] Successfully queried reference level: {ref_level} dBm")
                        return ref_level
                except Exception as cmd_error:
                    self.logger.warning(f"Command {cmd} failed: {cmd_error}")
                    continue
            
            # If all commands failed, try to return the last set reference level as fallback
            if hasattr(self, '_last_reference_level') and self._last_reference_level is not None:
                print(f"[REF] Using last set reference level: {self._last_reference_level} dBm")
                return self._last_reference_level
            
            # If all commands failed and no last value, return None
            self.logger.warning("All reference level queries failed and no last value available")
            print(f"[REF] Could not get reference level from instrument")
            return None
                
        except Exception as e:
            self.logger.error(f"Failed to get reference level: {e}")
            print(f"[REF] Error getting reference level: {e}")
            # Try fallback to last set value
            if hasattr(self, '_last_reference_level') and self._last_reference_level is not None:
                return self._last_reference_level
            return None
    
    def set_resolution(self, resolution: float) -> bool:
        """
        Set resolution bandwidth
        
        Args:
            resolution: Resolution in nm
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['resolution'] = resolution
            
            # DISABLED - No automatic sensitivity change based on resolution
            # Keep sensitivity independent of resolution changes
            # This prevents unwanted sensitivity changes when user changes resolution
            
            # Notify UI hook so a banner shows (match instrument command style)
            try:
                hook = getattr(self, "_ui_command_hook", None)
                if callable(hook):
                    hook(f"RESLN{resolution:.2f}")
            except Exception:
                pass
            return True
        
        if not self.connected:
            return False
        
        try:
            # According to the Ando manual, resolution is typically controlled through
            # the measurement parameters. For now, we'll track it locally
            # and send a generic command to the instrument
            
            # Store the resolution locally since there's no direct query command
            self._last_resolution = resolution
            
            # Use correct Ando GP-IB command format from manual: RESLN*.** (0.01 to 2.0 nm)
            try:
                # Ensure instrument is in remote mode first
                self.instrument.write('REMOTE')
                self.logger.info("Set instrument to REMOTE mode")
                import time
                time.sleep(0.1)
            except:
                self.logger.warning("Could not set REMOTE mode")
            
            try:
                # Use correct format: RESLN{resolution} (no space)
                command = f'RESLN{resolution:.2f}'
                self.instrument.write(command)
                self.logger.info(f"Sent command: {command}")
                
                # DISABLED - No automatic sensitivity change based on resolution
                # Keep sensitivity independent of resolution changes
                # This prevents unwanted sensitivity changes when user changes resolution
                
                # Notify UI hook to show resolution banner
                try:
                    hook = getattr(self, "_ui_command_hook", None)
                    if callable(hook):
                        hook(command)
                except Exception:
                    pass
            except Exception as e:
                self.logger.error(f"Failed to send RESLN command: {e}")
                try:
                    # Try alternative format with space
                    command = f'RESLN {resolution:.2f}'
                    self.instrument.write(command)
                    self.logger.info(f"Sent command: {command}")
                    try:
                        hook = getattr(self, "_ui_command_hook", None)
                        if callable(hook):
                            hook(command)
                    except Exception:
                        pass
                except Exception as e2:
                    self.logger.error(f"Failed to send RESLN with space: {e2}")
                    self.logger.warning("Could not send resolution command to instrument")
            
            # Add delay to allow instrument to process
            import time
            time.sleep(0.2)
            
            self.logger.info(f"Resolution set to {resolution} nm (tracked locally)")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to set resolution: {e}")
            return False
    
    def get_resolution(self) -> float:
        """Get current resolution"""
        if self.simulation_mode:
            return self.sim_data['resolution']
        
        if not self.connected:
            return None
        
        try:
            # Use the correct Ando GP-IB command from the manual
            # According to Table 9-2, there's no direct resolution query command
            # Resolution is typically set and we need to track it ourselves
            # For now, return the last set resolution or default
            if hasattr(self, '_last_resolution'):
                return self._last_resolution
            else:
                return 0.1  # Default resolution
                
        except Exception as e:
            self.logger.error(f"Failed to get resolution: {e}")
            return 0.1

    def set_resolution_ghz(self, resolution_ghz: int) -> bool:
        """
        Set resolution in GHz
        
        Args:
            resolution_ghz: Resolution in GHz (2, 4, 10, 20, 40, 100, 200, 400)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['resolution_ghz'] = resolution_ghz
            self.logger.info(f"Simulation: Set resolution to {resolution_ghz} GHz")
            return True
        
        if not self.connected:
            self.logger.error("Not connected to instrument")
            return False
        
        # Validate resolution range
        valid_values = [2, 4, 10, 20, 40, 100, 200, 400]
        if resolution_ghz not in valid_values:
            self.logger.error(f"Invalid resolution GHz value: {resolution_ghz}. Must be one of {valid_values}")
            return False
        
        try:
            # Ensure instrument is in remote mode first
            self.instrument.write('REMOTE')
            self.logger.info("Set instrument to REMOTE mode")
            import time
            time.sleep(0.1)
        except:
            self.logger.warning("Could not set REMOTE mode")
        
        try:
            # Use correct Ando GP-IB command format: RESLNF*** (no space)
            command = f'RESLNF{resolution_ghz}'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Store locally
            self._last_resolution_ghz = resolution_ghz
            
            # Add delay to allow instrument to process
            import time
            time.sleep(0.3)
            
            self.logger.info(f"Resolution set to {resolution_ghz} GHz")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to set resolution in GHz: {e}")
            return False

    def get_resolution_ghz(self) -> int:
        """Get current resolution in GHz"""
        if self.simulation_mode:
            return self.sim_data.get('resolution_ghz', 10)
        
        if not self.connected:
            return 0
        
        try:
            response = self.query('RESLNF?')
            if response:
                # Check if we got instrument ID instead of resolution
                if 'ANDO' in response or 'AQ6317B' in response:
                    self.logger.warning("Received instrument ID instead of resolution GHz")
                    return 10
                
                # Clean the response
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                resolution_ghz = int(clean_response)
                
                # Validate resolution range
                valid_values = [2, 4, 10, 20, 40, 100, 200, 400]
                if resolution_ghz not in valid_values:
                    self.logger.warning(f"Resolution GHz {resolution_ghz} out of range, using default")
                    return 10
                
                return resolution_ghz
            else:
                return 10
        except Exception as e:
            self.logger.error(f"Failed to get resolution in GHz: {e}")
            return 10
    
    def set_sampling_points(self, points: int) -> bool:
        """
        Set sampling points
        
        Args:
            points: Number of sampling points (0 for auto, 11-20001 for manual)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['sampling_points'] = points
            if points == 0:
                self.logger.info("Simulation: Set automatic sampling")
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook("SMPL AUTO")
            else:
                self.logger.info(f"Simulation: Set sampling points to {points}")
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook(f"SMPL {points}")
            return True
        
        if not self.connected:
            return False
        
        try:
            if points == 0:
                # Auto sampling command. Primary form is SMPL 0 per manual; send fallbacks too.
                primary = 'SMPL 0'
                self.instrument.write(primary)
                self.logger.info(f"Sent command: {primary}")
                # Fallback variants observed across firmware
                for alt in ('SMPL AUTO', 'SAMPLING AUTO'):
                    try:
                        self.instrument.write(alt)
                    except Exception:
                        pass
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook('SMPL AUTO')
            else:
                # Manual sampling points command (SMPL <points>). Also send legacy form.
                command = f'SMPL {points}'
                self.instrument.write(command)
                self.logger.info(f"Sent command: {command}")
                try:
                    self.instrument.write(f'SAMPLING PT {points}')
                except Exception:
                    pass
                
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook(command)
            
            # Store the value for future queries
            self._last_sampling_points = points
            return True
        except Exception as e:
            self.logger.error(f"Failed to set sampling points: {e}")
            return False
    
    def get_sampling_points(self) -> Optional[int]:
        """Get current sampling points"""
        if self.simulation_mode:
            return self.sim_data.get('sampling_points', 0)
        
        if not self.connected:
            return None
        
        try:
            # Query sampling points
            response = self.query('SMPL?')
            if response:
                # Check if we got instrument ID instead of sampling
                if 'ANDO' in response or 'AQ6317B' in response:
                    self.logger.warning("Received instrument ID instead of sampling points")
                    # Use last known value if available
                    if hasattr(self, '_last_sampling_points') and self._last_sampling_points is not None:
                        return self._last_sampling_points
                    return None
                
                # Clean the response
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                if clean_response:
                    sampling = int(float(clean_response))
                    # Store the value for fallback
                    self._last_sampling_points = sampling
                    print(f"[SMPL] Successfully queried sampling points: {sampling}")
                    return sampling
            
            # If query failed, try to return the last set value as fallback
            if hasattr(self, '_last_sampling_points') and self._last_sampling_points is not None:
                print(f"[SMPL] Using last set sampling points: {self._last_sampling_points}")
                return self._last_sampling_points
            
            print(f"[SMPL] Could not get sampling points from instrument")
            return None
        except Exception as e:
            self.logger.error(f"Failed to get sampling points: {e}")
            print(f"[SMPL] Error getting sampling points: {e}")
            # Try fallback to last set value
            if hasattr(self, '_last_sampling_points') and self._last_sampling_points is not None:
                return self._last_sampling_points
            return None
    
    def set_averaging_times(self, times: int) -> bool:
        """
        Set averaging times
        
        Args:
            times: Number of averaging times (1-1000)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['averaging_times'] = times
            self.logger.info(f"Simulation: Set averaging times to {times}")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"AVERAGE TIMES {times}")
            return True
        
        if not self.connected:
            return False
        
        try:
            command = f'AVERAGE TIMES {times}'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            # Fallback variants seen on some firmware
            for alt in (f'AVERAGE {times}', f'AVG {times}'):
                try:
                    self.instrument.write(alt)
                except Exception:
                    pass
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(command)
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set averaging times: {e}")
            return False
    
    def set_cw_light_measure(self) -> bool:
        """
        Set CW light measurement mode
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['cw_light_measure'] = True
            self.logger.info("Simulation: Set CW light measurement mode")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("CW LIGHT MEASURE")
            return True
        
        if not self.connected:
            return False
        
        try:
            command = 'CW LIGHT MEASURE'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(command)
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set CW light measure: {e}")
            return False
    
    def set_wavelength_shift(self, shift: float) -> bool:
        """
        Set wavelength shift
        
        Args:
            shift: Wavelength shift in nm (-5.000 to 5.000)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['wavelength_shift'] = shift
            self.logger.info(f"Simulation: Set wavelength shift to {shift} nm")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"WL SHIFT {shift:.3f}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use WLSFT command format as per specification: WLSFT***** (-5.000 to 5.000, 0.001 step)
            command = f'WLSFT{shift:.3f}'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"WL SHIFT {shift:.3f}")
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set wavelength shift: {e}")
            return False
    
    def get_wavelength_shift(self) -> float:
        """Get current wavelength shift"""
        if self.simulation_mode:
            return self.sim_data.get('wavelength_shift', 0.0)
        
        if not self.connected:
            return None
        
        try:
            # Use WLSFT? query command as per specification
            response = self.query('WLSFT?')
            if response:
                return float(response.strip())
            return None
        except Exception as e:
            self.logger.error(f"Failed to get wavelength shift: {e}")
            return None
    
    def set_level_shift(self, shift: float) -> bool:
        """
        Set level shift
        
        Args:
            shift: Level shift in dB (-60.00 to 60.00)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['level_shift'] = shift
            self.logger.info(f"Simulation: Set level shift to {shift} dB")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"LEVEL SHIFT {shift:.2f}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use LVSFT command format as per specification: LVSFT***** (-60.00 to 60.00, 0.01 step)
            command = f'LVSFT{shift:.2f}'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"LEVEL SHIFT {shift:.2f}")
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set level shift: {e}")
            return False
    
    def get_level_shift(self) -> float:
        """Get current level shift"""
        if self.simulation_mode:
            return self.sim_data.get('level_shift', 0.0)
        
        if not self.connected:
            return None
        
        try:
            # Use LVSFT? query command as per specification
            response = self.query('LVSFT?')
            if response:
                return float(response.strip())
            return None
        except Exception as e:
            self.logger.error(f"Failed to get level shift: {e}")
            return None
    
    def set_reference_level(self, level: float) -> bool:
        """
        Set reference level
        
        Args:
            level: Reference level in dBm
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['reference_level'] = level
            self.logger.info(f"Simulation: Set reference level to {level} dBm")
            try:
                hook = getattr(self, "_ui_command_hook", None)
                if callable(hook):
                    hook(f"REFL{level:.1f}")
            except Exception as e:
                pass
            return True
        
        if not self.connected:
            return False
        
        try:
            # Store the reference level locally since there's no direct query command in the manual
            self._last_reference_level = level
            
            # Ensure instrument is in remote mode first
            try:
                self.instrument.write('REMOTE')
                self.logger.info("Set instrument to REMOTE mode")
                import time
                time.sleep(0.1)
            except:
                self.logger.warning("Could not set REMOTE mode")
            
            # Use correct Ando GP-IB command format from manual
            try:
                # Use REFL{level} format as specified in manual
                command = f'REFL{level:.1f}'
                print(f"[REF LEVEL] Sending command to instrument: {command}")
                self.instrument.write(command)
                self.logger.info(f"Sent command: {command}")
                
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook(command)
                
                # Add delay to allow instrument to process
                import time
                time.sleep(0.3)
                print(f"[REF LEVEL] Reference level command sent successfully: {command}")
                return True
                
            except Exception as e:
                self.logger.error(f"Failed to send REFL command: {e}")
                print(f"[REF LEVEL] ERROR: Failed to send command: {e}")
                import traceback
                traceback.print_exc()
                try:
                    # Try alternative format with space
                    command = f'REFL {level:.1f}'
                    print(f"[REF LEVEL] Trying alternative command: {command}")
                    self.instrument.write(command)
                    self.logger.info(f"Sent alternative command: {command}")
                    import time
                    time.sleep(0.3)
                    print(f"[REF LEVEL] Alternative command sent: {command}")
                    # Trigger UI hook for banner notification
                    if self._ui_command_hook:
                        self._ui_command_hook(command)
                    return True
                except Exception as e2:
                    self.logger.error(f"Failed to send REFL with space: {e2}")
                    try:
                        # Try generic format as fallback
                        command = f'REF LEVEL {level:.1f}'
                        self.instrument.write(command)
                        self.logger.info(f"Sent command: {command}")
                        import time
                        time.sleep(0.3)
                    except Exception as e3:
                        self.logger.error(f"Failed to send REF LEVEL: {e3}")
                        self.logger.warning("Could not send reference level command to instrument")
            
            # Add delay to allow instrument to process
            import time
            time.sleep(0.2)
            
            self.logger.info(f"Reference level set to {level} dBm (tracked locally)")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to set reference level: {e}")
            return False
    
    # REMOVED DUPLICATE get_reference_level - using the one at line 804 that queries the instrument
    
    def set_scale(self, scale: float) -> bool:
        """
        Set scale per division
        
        Args:
            scale: Scale in dB/div
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['scale'] = scale
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"SCALE {scale}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Notify UI immediately
            try:
                if self._ui_command_hook:
                    self._ui_command_hook(f"SCALE {scale}")
            except Exception:
                pass
            # Use proper Ando command: LSCL*** (Level Scale)
            self.instrument.write(f'LSCL{scale:.1f}')
            # Store the value for graph updates
            self._last_scale = scale
            return True
        except Exception as e:
            self.logger.error(f"Failed to set scale: {e}")
            return False
    
    def get_scale(self) -> float:
        """Get current scale"""
        if self.simulation_mode:
            return self.sim_data['scale']
        
        if not self.connected:
            return None
        
        try:
            # Use proper Ando query command: LSCL?
            response = self.query('LSCL?')
            if response:
                # Check if we got instrument ID instead of scale
                if 'ANDO' in response or 'AQ6317B' in response:
                    self.logger.warning("Received instrument ID instead of scale")
                    return 5.0
                
                # Clean the response
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                scale = float(clean_response)
                
                # Validate scale range
                if scale < 0.1 or scale > 10.0:
                    self.logger.warning(f"Scale {scale} out of range, using default")
                    scale = 5.0
                
                # Store the value for fallback
                self._last_scale = scale
                return scale
            else:
                # Use last known value if available
                if hasattr(self, '_last_scale') and self._last_scale is not None:
                    return self._last_scale
                return 5.0
        except Exception as e:
            self.logger.error(f"Failed to get scale: {e}")
            # Use last known value if available
            if hasattr(self, '_last_scale') and self._last_scale is not None:
                return self._last_scale
            return 5.0
    
    def set_auto_reference_level(self, enabled: bool) -> bool:
        """
        Set auto reference level mode
        
        Args:
            enabled: True to enable auto reference level, False to disable
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.sim_data['auto_ref_level'] = enabled
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"AUTO REF LEVEL {'ON' if enabled else 'OFF'}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Notify UI immediately
            try:
                if self._ui_command_hook:
                    self._ui_command_hook(f"AUTO REF LEVEL {'ON' if enabled else 'OFF'}")
            except Exception:
                pass
            # Use proper Ando command: ATREF* (Auto Reference Level)
            # 1 for ON, 0 for OFF
            command = 'ATREF1' if enabled else 'ATREF0'
            self.instrument.write(command)
            return True
        except Exception as e:
            self.logger.error(f"Failed to set auto reference level: {e}")
            return False
    
    def get_auto_reference_level(self) -> bool:
        """
        Get current auto reference level state
        
        Returns:
            True if auto reference level is enabled, False otherwise
        """
        if self.simulation_mode:
            return self.sim_data.get('auto_ref_level', False)
        
        if not self.connected:
            return False
        
        try:
            # Use proper Ando query command: ATREF?
            response = self.query('ATREF?')
            if response:
                # Response should be "1" for ON, "0" for OFF
                clean_response = response.strip().replace('\r', '').replace('\n', '')
                return clean_response == "1"
            else:
                return False
        except Exception as e:
            self.logger.error(f"Failed to get auto reference level: {e}")
            return False
    
    def single_sweep(self) -> bool:
        """
        Perform a single sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            # Set simulation sweep active for single sweep
            self._simulation_sweep_active = True
            time.sleep(0.5)  # Simulate sweep time
            self._simulation_sweep_active = False  # Single sweep completes
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use Ando-specific single sweep command
            self.instrument.write('SINGLE')
            self.logger.info("Sent command: SINGLE")
            return True
        except Exception as e:
            self.logger.error(f"Failed to start single sweep: {e}")
            return False
    
    def repeat_sweep(self) -> bool:
        """
        Start repeat sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            # Set simulation sweep active for repeat sweep
            self._simulation_sweep_active = True
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use Ando-specific repeat sweep command
            self.instrument.write('REPEAT')
            self.logger.info("Sent command: REPEAT")
            return True
        except Exception as e:
            self.logger.error(f"Failed to start repeat sweep: {e}")
            return False
    
    def stop_sweep(self) -> bool:
        """
        Stop sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            # Stop simulation sweep
            self._simulation_sweep_active = False
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use Ando-specific stop sweep command
            self.instrument.write('STOP')
            self.logger.info("Sent command: STOP")
            return True
        except Exception as e:
            self.logger.error(f"Failed to stop sweep: {e}")
            return False
    
    def get_trace_data(self, trace: str = 'A') -> Tuple[np.ndarray, np.ndarray]:
        """
        Get trace data (ldata and wdata) from instrument
        
        Returns:
            Tuple of (wavelength_array, power_array)
        """
        if self.simulation_mode:
            # Simulation mode - return simulated trace data
            try:
                # Get current settings from simulation data
                center = self.sim_data.get('center_wavelength', 1550.0)
                span = self.sim_data.get('span', 10.0)
                num_points = 1001
                
                # Create wavelength array
                start_wl = center - span/2
                stop_wl = center + span/2
                wavelength_values = np.linspace(start_wl, stop_wl, num_points)
                
                # Create simulated power data with a peak
                power_values = np.zeros_like(wavelength_values)
                
                # Add main peak
                peak_wavelength = center
                peak_power = -20.0  # dBm
                peak_width = 0.1  # nm
                power_values += peak_power * np.exp(-((wavelength_values - peak_wavelength) / peak_width) ** 2)
                
                # Add noise floor
                noise_floor = -60.0  # dBm
                power_values += noise_floor + 5 * np.random.random(len(wavelength_values))
                
                # Add some side peaks
                side_peak1 = center - 1.0
                power_values += (peak_power - 10) * np.exp(-((wavelength_values - side_peak1) / 0.05) ** 2)
                
                side_peak2 = center + 1.5
                power_values += (peak_power - 15) * np.exp(-((wavelength_values - side_peak2) / 0.05) ** 2)
                
                self.logger.info(f"Generated {len(wavelength_values)} simulated trace {trace} data points")
                return wavelength_values, power_values
                
            except Exception as e:
                self.logger.error(f"Failed to generate simulation data: {e}")
                return np.array([]), np.array([])
        
        if not self.connected:
            print(f"[TRACE] Controller not connected, returning empty arrays (NO DEFAULT DATA)")
            return np.array([]), np.array([])
        
        # CRITICAL: In real instrument mode, NEVER return default/simulated data
        # Only return actual data collected from instrument
        
        try:
            # Normalize trace to uppercase
            trace = trace.upper()
            print(f"[TRACE] Getting trace data for trace '{trace}'...")
            
            # Try binary queries first (faster and more reliable for full trace)
            # Skip binary query silently if instrument doesn't support it (some instruments return text format)
            try:
                original_timeout = self.instrument.timeout
                # Use shorter timeout for binary query attempt (fail fast if not supported)
                self.instrument.timeout = 2000
                
                wavelength_query = f"WDATA{trace}"
                power_query = f"LDATA{trace}"
                
                # Try binary query - if it fails, silently fall back to text query
                try:
                    wavelength_raw = self.instrument.query_binary_values(
                        wavelength_query, 
                        datatype='f', 
                        is_big_endian=True,
                        container=np.array
                    )
                    power_raw = self.instrument.query_binary_values(
                        power_query, 
                        datatype='f', 
                        is_big_endian=True,
                        container=np.array
                    )
                    
                    self.instrument.timeout = original_timeout
                    
                    wavelength_values = np.array(wavelength_raw) if not isinstance(wavelength_raw, np.ndarray) else wavelength_raw
                    power_values = np.array(power_raw) if not isinstance(power_raw, np.ndarray) else power_raw

                    if len(wavelength_values) > 0 and len(power_values) > 0:
                        # Ensure arrays match in length
                        min_length = min(len(wavelength_values), len(power_values))
                        if min_length > 0:
                            wavelength_values = wavelength_values[:min_length]
                            power_values = power_values[:min_length]
                            print(f"[TRACE] Binary query SUCCESS: Collected {min_length} points from instrument")
                            print(f"[TRACE] Returning EXACT collected data - NO defaults")
                            # Return exactly what was collected from instrument
                            return wavelength_values, power_values
                except Exception:
                    # Binary query not supported - silently fall back to text query
                    # Don't print error - this is expected for instruments that don't support binary format
                    self.instrument.timeout = original_timeout
                    pass
            except Exception:
                # Outer exception - restore timeout and continue to text query silently
                try:
                    self.instrument.timeout = original_timeout
                except:
                    pass
                # Don't print error - binary query failure is expected for some instruments
                pass
            
            # Fallback to text queries - use longer timeout for full trace collection
            try:
                print(f"[TRACE] Attempting text query for WDATA and LDATA...")
                original_timeout = self.instrument.timeout
                # Increase timeout to 5000ms to ensure full trace data is collected
                self.instrument.timeout = 5000
                
                # Get wavelength data - ensure we get complete data
                if trace == 'A':
                    wavelength_data = self.instrument.query('WDATA')
                elif trace == 'B':
                    wavelength_data = self.instrument.query('WDATB')
                elif trace == 'C':
                    wavelength_data = self.instrument.query('WDATC')
                else:
                    wavelength_data = self.instrument.query('WDATA')
                
                print(f"[TRACE] WDATA query response length: {len(wavelength_data) if wavelength_data else 0}")
                # Show first 200 characters of raw WDATA response for debugging
                if wavelength_data:
                    preview = wavelength_data[:200] if len(wavelength_data) > 200 else wavelength_data
                    print(f"[TRACE] WDATA preview (first 200 chars): {repr(preview)}")
                
                # Get power data - ensure we get complete data
                if trace == 'A':
                    power_data = self.instrument.query('LDATA')
                elif trace == 'B':
                    power_data = self.instrument.query('LDATB')
                elif trace == 'C':
                    power_data = self.instrument.query('LDATC')
                else:
                    power_data = self.instrument.query('LDATA')
                
                print(f"[TRACE] LDATA query response length: {len(power_data) if power_data else 0}")
                # Show first 200 characters of raw LDATA response for debugging
                if power_data:
                    preview = power_data[:200] if len(power_data) > 200 else power_data
                    print(f"[TRACE] LDATA preview (first 200 chars): {repr(preview)}")
                
                self.instrument.timeout = original_timeout
                
                # Parse and return data - ensure we collect ALL data points
                if wavelength_data and power_data:
                    from ..utils.data_parser import parse_trace_data
                    wavelength_values, power_values = parse_trace_data(wavelength_data, power_data)
                    
                    print(f"[TRACE] Parsed data: WDATA={len(wavelength_values)} points, LDATA={len(power_values)} points")
                    
                    # CRITICAL: Return EXACT data collected from instrument - no defaults, no modifications
                    if len(wavelength_values) > 0 and len(power_values) > 0:
                        print(f"[TRACE] Text query SUCCESS: Collected {len(wavelength_values)} points from instrument")
                        print(f"[TRACE] WDATA range: {wavelength_values.min():.3f} to {wavelength_values.max():.3f} nm")
                        print(f"[TRACE] LDATA range: {power_values.min():.2f} to {power_values.max():.2f} dBm")
                        print(f"[TRACE] Returning EXACT collected data - NO defaults, NO modifications")
                        self.logger.info(f"Collected {len(wavelength_values)} trace {trace} data points from instrument")
                        self.logger.info(f"Wavelength range: {wavelength_values.min():.3f} - {wavelength_values.max():.3f} nm")
                        self.logger.info(f"Power range: {power_values.min():.2f} - {power_values.max():.2f} dBm")
                        # Return exactly what was collected - no filtering, no defaults
                        return wavelength_values, power_values
                    else:
                        print(f"[TRACE] Text query returned empty arrays after parsing")
                        self.logger.warning(f"Trace {trace} data collection returned empty arrays")
                else:
                    print(f"[TRACE] Text query returned None or empty: WDATA={wavelength_data is not None}, LDATA={power_data is not None}")
            except Exception as e:
                print(f"[TRACE] Text query ERROR: {e}")
                import traceback
                traceback.print_exc()
                self.logger.error(f"Error collecting trace {trace} data: {e}")
                pass
            
            print(f"[TRACE] All query methods failed, returning empty arrays")
            return np.array([]), np.array([])
            
        except Exception as e:
            print(f"[TRACE] get_trace_data ERROR: {e}")
            import traceback
            traceback.print_exc()
            self.logger.error(f"Error getting trace data from instrument: {e}")
            return np.array([]), np.array([])

    def set_string_delimiter(self, comma: bool = True) -> bool:
        """Set output string delimiter: SD0=comma, SD1=CRLF."""
        if self.simulation_mode:
            return True
        if not self.connected:
            return False
        try:
            if comma:
                self.instrument.write('SD0')
            else:
                self.instrument.write('SD1')
            return True
        except Exception as e:
            self.logger.error(f"Failed to set string delimiter: {e}")
            return False

            # Get wavelength data (wdata) first
            wavelength_data = None
            power_data = None
            
            # Try to get wavelength data from specified trace
            try:
                # Use correct Ando command format: WDATA for trace A, WDATB for trace B, etc.
                if trace.upper() == 'A':
                    wavelength_data = self.instrument.query('WDATA')
                elif trace.upper() == 'B':
                    wavelength_data = self.instrument.query('WDATB')
                elif trace.upper() == 'C':
                    wavelength_data = self.instrument.query('WDATC')
                else:
                    # Default to trace A
                    wavelength_data = self.instrument.query('WDATA')
                
                self.logger.debug(f"Raw wavelength data {trace}: {wavelength_data[:200]}...")
            except:
                try:
                    # Try alternative wavelength command with trace parameter
                    wavelength_data = self.instrument.query(f'WAVELENGTH {trace}?')
                    self.logger.debug(f"Raw wavelength data {trace} (alt): {wavelength_data[:200]}...")
                except:
                    self.logger.warning(f"Could not get wavelength data from trace {trace}")
            
            # Try to get power/level data from specified trace
            try:
                # Use correct Ando command format: LDATA for trace A, LDATB for trace B, etc.
                if trace.upper() == 'A':
                    power_data = self.instrument.query('LDATA')
                elif trace.upper() == 'B':
                    power_data = self.instrument.query('LDATB')
                elif trace.upper() == 'C':
                    power_data = self.instrument.query('LDATC')
                else:
                    # Default to trace A
                    power_data = self.instrument.query('LDATA')
                
                self.logger.debug(f"Raw power data {trace}: {power_data[:200]}...")
            except:
                try:
                    # Try alternative power data command with trace parameter
                    power_data = self.instrument.query(f'POWER {trace}?')
                    self.logger.debug(f"Raw power data {trace} (alt): {power_data[:200]}...")
                except:
                    try:
                        # Try trace data command as fallback
                        power_data = self.instrument.query(f'TRACE {trace}?')
                        self.logger.debug(f"Raw trace {trace} data: {power_data[:200]}...")
                    except:
                        self.logger.warning(f"Could not get power data from trace {trace}")
            
            # Check if we got instrument ID instead of data
            if (wavelength_data and ('ANDO' in wavelength_data or 'AQ6317B' in wavelength_data)) or \
               (power_data and ('ANDO' in power_data or 'AQ6317B' in power_data)):
                self.logger.warning("Received instrument ID instead of trace data - instrument may not be ready")
                return np.array([]), np.array([])
            
            # Helper to robustly parse a list of numbers from mixed text
            import re
            number_pattern = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")

            # Parse wavelength data if available
            wavelength_values = np.array([])
            if wavelength_data:
                try:
                    matches = number_pattern.findall(wavelength_data)
                    if len(matches) > 1:
                        # Skip the first value (data point count) and parse the rest
                        wavelength_values = np.array([float(x) for x in matches[1:]])
                        
                        # Check if wavelength values are in micrometers (typical range 0.6-1.8 um)
                        # If so, convert to nanometers by multiplying by 1000
                        if len(wavelength_values) > 0:
                            wl_mean = np.mean(wavelength_values)
                            if wl_mean < 2.0:  # Likely in micrometers
                                wavelength_values = wavelength_values * 1000  # Convert um to nm
                                self.logger.info("Converted wavelength data from um to nm")
                        
                        self.logger.info(f"Parsed {len(wavelength_values)} wavelength points (range: {np.min(wavelength_values):.2f}-{np.max(wavelength_values):.2f} nm)")
                    else:
                        self.logger.warning("Insufficient wavelength data points")
                except ValueError as ve:
                    self.logger.error(f"Failed to parse wavelength data: {ve}")
                    self.logger.error(f"Raw wavelength data: {repr(wavelength_data)}")
                    wavelength_values = np.array([])
            
            # Parse power data if available
            power_values = np.array([])
            if power_data:
                try:
                    matches = number_pattern.findall(power_data)
                    if len(matches) > 1:
                        # Skip the first value (data point count) and parse the rest
                        power_values = np.array([float(x) for x in matches[1:]])
                        self.logger.info(f"Parsed {len(power_values)} power points")
                    else:
                        self.logger.warning("Insufficient power data points")
                except ValueError as ve:
                    self.logger.error(f"Failed to parse power data: {ve}")
                    self.logger.error(f"Raw power data: {repr(power_data)}")
                    power_values = np.array([])
            
            # Check if we got valid trace data (more than just configuration values)
            if len(wavelength_values) > 1 and len(power_values) > 1:
                # Ensure both arrays have the same length
                min_length = min(len(wavelength_values), len(power_values))
                return wavelength_values[:min_length], power_values[:min_length]
            
            # If we only have power data with multiple points, calculate wavelength array
            elif len(power_values) > 1:
                center = self.get_center_wavelength()
                span = self.get_span()
                start_wl = center - span/2
                stop_wl = center + span/2
                wavelength_values = np.linspace(start_wl, stop_wl, len(power_values))
                return wavelength_values, power_values
            
            else:
                # No valid trace data - return empty arrays
                self.logger.warning("No valid trace data received from instrument")
                return np.array([]), np.array([])
            
        except Exception as e:
            self.logger.error(f"Failed to get trace data: {e}")
            return np.array([]), np.array([])
    

    def set_string_delimiter(self, comma: bool = True) -> bool:
        """Set output string delimiter: SD0=comma, SD1=CRLF."""
        if self.simulation_mode:
            return True
        if not self.connected:
            return False
        try:
            self.instrument.write('SD0' if comma else 'SD1')
            self.logger.info(f"Sent command: {'SD0' if comma else 'SD1'}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to set string delimiter: {e}")
            return False

    def set_block_delimiter(self, crlf_eoi: bool = True) -> bool:
        """Set block delimiter: BD0=CRLF+EOI, BD1=LF+EOI."""
        if self.simulation_mode:
            return True
        if not self.connected:
            return False
        try:
            self.instrument.write('BD0' if crlf_eoi else 'BD1')
            self.logger.info(f"Sent command: {'BD0' if crlf_eoi else 'BD1'}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to set block delimiter: {e}")
            return False

    def get_analysis_results_raw(self) -> str:
        """Query analysis results using ANA? and return raw text."""
        if self.simulation_mode:
            return ""
        if not self.connected:
            return ""
        try:
            # Ensure predictable delimiters
            try:
                self.instrument.write('SD0')
                self.instrument.write('BD0')
            except Exception:
                pass
            response = self.instrument.query('ANA?')
            self.logger.info("Queried ANA? for analysis results")
            return response or ""
        except Exception as e:
            self.logger.error(f"Failed to query ANA?: {e}")
            return ""
    
    def execute_analysis_and_get_results(self) -> Dict[str, Any]:
        """
        Execute analysis using correct GP-IB sequence: DFBAN/LEDAN -> ANA?
        Returns parsed analysis values for header update.
        
        Sequence:
        1. Check current analysis mode
        2. Send DFBAN or LEDAN command
        3. Query ANA? to get comma-separated results
        4. Parse results based on analysis mode
        5. Return dictionary with all analysis values
        """
        if self.simulation_mode:
            # Return simulated values
            return {
                "peak_wavelength": 1550.000,
                "spectral_width": 0.2,
                "peak_level": -10.5,
                "mode_offset": 0.15,
                "smsr": 45.2,
                "mean_wavelength": None,
                "total_power": None
            }
        
        if not self.connected:
            return {}
        
        try:
            # Ensure predictable delimiters (comma-separated)
            try:
                self.instrument.write('SD0')  # Comma delimiter
                self.instrument.write('BD0')  # CRLF+EOI block delimiter
            except Exception:
                pass
            
            # Step 1: Check current analysis mode
            current_mode = None
            try:
                current_mode_response = self.instrument.query("ANALYSIS?")
                if current_mode_response:
                    current_mode = str(current_mode_response).strip().upper()
            except Exception as e:
                self.logger.warning(f"Could not query ANALYSIS?: {e}")
            
            # Step 2: Send appropriate analysis command
            is_led = current_mode and "LED" in current_mode
            if is_led:
                try:
                    self.instrument.write("LEDAN")
                    self.logger.info("Sent LEDAN command")
                except Exception as e:
                    self.logger.error(f"Failed to send LEDAN: {e}")
            else:
                try:
                    self.instrument.write("DFBAN")
                    self.logger.info("Sent DFBAN command")
                except Exception as e:
                    self.logger.error(f"Failed to send DFBAN: {e}")
            
            # Small delay to allow instrument to process
            import time
            time.sleep(0.1)
            
            # Step 3: Query analysis results
            try:
                response = self.instrument.query('ANA?')
                if not response or not response.strip():
                    return {}
                
                # Step 4: Parse comma-separated results
                data_points = [item.strip() for item in str(response).split(',')]
                
                # Check if we have at least 5 values (some instruments return 5 without header)
                if len(data_points) < 5:
                    self.logger.warning(f"ANA? returned insufficient data points: {len(data_points)}")
                    return {}
                
                # Check if first value is a header (DFB/LED) or if it's just values
                header = None
                if len(data_points) >= 6:
                    # Has header: DFB, PK WL, SPEC WD, PK LVL, Mode Offset, SMSR
                    header = data_points[0].upper()
                    value_start = 1
                else:
                    # No header: just 5 values - PK WL, SPEC WD, PK LVL, Mode Offset/MEAN WL, SMSR/TOTAL POWER
                    value_start = 0
                    # Determine mode from is_led flag or try to infer
                    if is_led:
                        header = "LED"
                    else:
                        header = "DFB"
                
                if is_led or header == "LED":
                    # LED format: LED, PK WL, SPEC WD, PK LVL, MEAN WL, TOTAL POWER
                    # OR: PK WL, SPEC WD, PK LVL, MEAN WL, TOTAL POWER (5 values, no header)
                    # Based on actual instrument response: Position 0=SPEC WD, Position 1=PK WL, Position 2=PK LVL, Position 3=MEAN WL, Position 4=TOTAL POWER
                    try:
                        spectral_width = float(data_points[value_start]) if len(data_points) > value_start else None  # Position 0: SPEC WD
                        peak_wl = float(data_points[value_start + 1]) if len(data_points) > value_start + 1 else None  # Position 1: PK WL
                        peak_level = float(data_points[value_start + 2]) if len(data_points) > value_start + 2 else None  # Position 2: PK LVL
                        mean_wl = float(data_points[value_start + 3]) if len(data_points) > value_start + 3 else None  # Position 3: MEAN WL
                        total_power = float(data_points[value_start + 4]) if len(data_points) > value_start + 4 else None  # Position 4: TOTAL POWER
                        
                        print(f"[INSTRUMENT] LED ANA? Response: {response}")
                        print(f"[INSTRUMENT] Parsed Values - PK WL={peak_wl}, SPEC WD={spectral_width}, PK LVL={peak_level}, MEAN WL={mean_wl}, TOTAL POWER={total_power}")
                        self.logger.info(f"LED Analysis Results: PK WL={peak_wl}, SPEC WD={spectral_width}, PK LVL={peak_level}, MEAN WL={mean_wl}, TOTAL POWER={total_power}")
                        
                        return {
                            "peak_wavelength": peak_wl,
                            "spectral_width": spectral_width,
                            "peak_level": peak_level,
                            "mean_wavelength": mean_wl,
                            "total_power": total_power,
                            "mode_offset": None,
                            "smsr": None
                        }
                    except (ValueError, IndexError) as e:
                        self.logger.error(f"Error parsing LED analysis results: {e}")
                        return {}
                
                elif header == "DFB" or not is_led:
                    # DFB-LD format: DFB, PK WL, SPEC WD, PK LVL, Mode Offset, SMSR
                    # OR: PK WL, SPEC WD, PK LVL, Mode Offset, SMSR (5 values, no header)
                    # Based on actual instrument response: Position 0=SPEC WD, Position 1=PK WL, Position 2=PK LVL, Position 3=MODE OFFSET, Position 4=SMSR
                    try:
                        spectral_width = float(data_points[value_start]) if len(data_points) > value_start else None  # Position 0: SPEC WD
                        peak_wl = float(data_points[value_start + 1]) if len(data_points) > value_start + 1 else None  # Position 1: PK WL
                        peak_level = float(data_points[value_start + 2]) if len(data_points) > value_start + 2 else None  # Position 2: PK LVL
                        mode_offset = float(data_points[value_start + 3]) if len(data_points) > value_start + 3 else None  # Position 3: MODE OFFSET
                        smsr = float(data_points[value_start + 4]) if len(data_points) > value_start + 4 else None  # Position 4: SMSR
                        
                        print(f"[INSTRUMENT] DFB-LD ANA? Response: {response}")
                        print(f"[INSTRUMENT] Parsed Values - PK WL={peak_wl}, SPEC WD={spectral_width}, PK LVL={peak_level}, Mode Offset={mode_offset}, SMSR={smsr}")
                        self.logger.info(f"DFB-LD Analysis Results: PK WL={peak_wl}, SPEC WD={spectral_width}, PK LVL={peak_level}, Mode Offset={mode_offset}, SMSR={smsr}")
                        
                        return {
                            "peak_wavelength": peak_wl,
                            "spectral_width": spectral_width,
                            "peak_level": peak_level,
                            "mode_offset": mode_offset,
                            "smsr": smsr,
                            "mean_wavelength": None,
                            "total_power": None
                        }
                    except (ValueError, IndexError) as e:
                        self.logger.error(f"Error parsing DFB-LD analysis results: {e}")
                        return {}
                else:
                    self.logger.warning(f"Unknown analysis header: {header}")
                    return {}
                    
            except Exception as e:
                self.logger.error(f"Failed to query or parse ANA?: {e}")
                return {}
                
        except Exception as e:
            self.logger.error(f"Error in execute_analysis_and_get_results: {e}")
            return {}
    
    
    def get_available_resources(self) -> List[str]:
        """Get list of available VISA resources (prioritizing real instruments)"""
        resources = []
        
        # Add real VISA resources first (prioritize real instruments)
        if self.rm is not None:
            try:
                visa_resources = self.rm.list_resources()
                # Filter for GPIB resources (real instruments)
                gpib_resources = [r for r in visa_resources if 'GPIB' in r or 'USB' in r or 'TCPIP' in r]
                resources.extend(gpib_resources)
                self.logger.info(f"Found {len(gpib_resources)} real instrument resources: {gpib_resources}")
            except Exception as e:
                self.logger.error(f"Failed to list VISA resources: {e}")
        
        # Add simulation as fallback only
        resources.append('SIM::AQ6317B::INSTR')
        
        return resources
    
    def get_real_resources(self) -> List[str]:
        """Get list of real VISA resources (excluding simulation)"""
        resources = []
        
        # Add real VISA resources if available
        if self.rm is not None:
            try:
                visa_resources = self.rm.list_resources()
                resources.extend(visa_resources)
            except Exception as e:
                self.logger.error(f"Failed to list VISA resources: {e}")
        
        return resources
    
    # Sweep control methods
    def auto_sweep(self) -> bool:
        """
        Perform AUTO sweep - automatically sets optimal measuring conditions
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.logger.info("AUTO sweep: Setting optimal conditions (simulation)")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("AUTO SWEEP")
            return True
        
        try:
            # Send AUTO sweep command
            self.instrument.write("AUTO")
            self.logger.info("Sent command: AUTO")
            # Invalidate cache to force status update
            self.invalidate_sweep_status_cache()
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("AUTO SWEEP")
            return True
        except Exception as e:
            self.logger.error(f"AUTO sweep failed: {e}")
            return False
    
    def single_sweep(self) -> bool:
        """
        Perform a single sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.logger.info("Single sweep (simulation)")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("SINGLE SWEEP")
            return True
        
        try:
            # Use correct Ando GP-IB command from Table 9-2
            # SGL - Starts a single sweep
            self.instrument.write("SGL")
            self.logger.info("Sent command: SGL")
            # Invalidate cache to force status update
            self.invalidate_sweep_status_cache()
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("SINGLE SWEEP")
            return True
        except Exception as e:
            self.logger.error(f"Single sweep failed: {e}")
            return False
    
    def repeat_sweep(self) -> bool:
        """
        Start repeat sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.logger.info("Repeat sweep started (simulation)")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("REPEAT SWEEP")
            return True
        
        try:
            # Use correct Ando GP-IB command from Table 9-2
            # RPT - Starts a repeat sweep
            self.instrument.write("RPT")
            self.logger.info("Sent command: RPT")
            # Invalidate cache to force status update
            self.invalidate_sweep_status_cache()
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("REPEAT SWEEP")
            return True
        except Exception as e:
            self.logger.error(f"Repeat sweep failed: {e}")
            return False
    
    def stop_sweep(self) -> bool:
        """
        Stop current sweep
        
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.logger.info("Sweep stopped (simulation)")
            return True
        
        try:
            # Use correct Ando GP-IB command from Table 9-2
            # STP - Stops a sweep
            self.instrument.write("STP")
            self.logger.info("Sent command: STP")
            # Invalidate cache to force status update
            self.invalidate_sweep_status_cache()
            return True
        except Exception as e:
            self.logger.error(f"Stop sweep failed: {e}")
            return False
    
    def get_trace_a_mode(self) -> str:
        """Get trace A mode"""
        if self.simulation_mode:
            return "WRITE"
        return self.query_named("TRA")
    
    def get_trace_b_mode(self) -> str:
        """Get trace B mode"""
        if self.simulation_mode:
            return "WRITE"
        return self.query_named("TRB")
    
    def get_trace_c_mode(self) -> str:
        """Get trace C mode"""
        if self.simulation_mode:
            return "WRITE"
        return self.query_named("TRC")
    
    def get_active_trace(self) -> int:
        """Get active trace"""
        if self.simulation_mode:
            return 0
        response = self.query_named("ACTV_Q")
        try:
            return int(response)
        except ValueError:
            return 0

    # Display Commands (Tables 9-2 22/36 to 23/36)
    def set_normal_display(self) -> bool:
        """Set normal display mode"""
        if self.simulation_mode:
            self.logger.info("Simulation: Normal display mode set")
            return True
        return self.send_named("NORMD")
    
    def set_split_display(self) -> bool:
        """Set 2-split display mode"""
        if self.simulation_mode:
            self.logger.info("Simulation: Split display mode set")
            return True
        return self.send_named("SPLIT")
    
    def set_3d_display(self) -> bool:
        """Set 3D display mode"""
        if self.simulation_mode:
            self.logger.info("Simulation: 3D display mode set")
            return True
        return self.send_named("3D")
    
    def set_3d_angle(self, angle: int) -> bool:
        """Set 3D display angle"""
        if not -50 <= angle <= 50:
            self.logger.error(f"Invalid 3D angle: {angle}. Must be -50 to 50")
            return False
        if self.simulation_mode:
            self.logger.info(f"Simulation: 3D angle set to {angle} degrees")
            return True
        return self.send_named("ANGL", angle=angle)
    
    def recall_3d_display(self) -> bool:
        """Recall 3D display waveform group"""
        if self.simulation_mode:
            self.logger.info("Simulation: 3D display recalled")
            return True
        return self.send_named("3DRCL")
    
    def set_3d_waveforms(self, waveforms: int) -> bool:
        """Set number of 3D waveforms"""
        if not 3 <= waveforms <= 16:
            self.logger.error(f"Invalid waveforms: {waveforms}. Must be 3 to 16")
            return False
        if self.simulation_mode:
            self.logger.info(f"Simulation: 3D waveforms set to {waveforms}")
            return True
        return self.send_named("ZSCL", waveforms=waveforms)
    
    def set_3d_memory(self, memory: int) -> bool:
        """Set 3D display memory (0=1st, 1=2nd)"""
        if memory not in [0, 1]:
            self.logger.error(f"Invalid memory: {memory}. Must be 0 or 1")
            return False
        if self.simulation_mode:
            mem_name = "1st" if memory == 0 else "2nd"
            self.logger.info(f"Simulation: 3D memory set to {mem_name}")
            return True
        return self.send_named("MEM", memory=memory)
    
    def set_label(self, label: str) -> bool:
        """Set label input (max 50 characters)"""
        if len(label) > 50:
            self.logger.error(f"Label too long: {len(label)}. Must be 50 characters or less")
            return False
        if self.simulation_mode:
            self.logger.info(f"Simulation: Label set to '{label}'")
            return True
        return self.send_named("LBL", label=label)
    
    def clear_labels(self) -> bool:
        """Clear all labels"""
        if self.simulation_mode:
            self.logger.info("Simulation: All labels cleared")
            return True
        return self.send_named("LBLCL")
    
    def set_noise_mask(self, level: float) -> bool:
        """Set noise mask level"""
        if not (-100 <= level <= 0 or level == -999):
            self.logger.error(f"Invalid noise mask level: {level}. Must be -100 to 0 or -999 (OFF)")
            return False
        if self.simulation_mode:
            if level == -999:
                self.logger.info("Simulation: Noise mask OFF")
            else:
                self.logger.info(f"Simulation: Noise mask set to {level} dBm")
            return True
        return self.send_named("NMSK", level=level)
    
    def set_mask_line_mode(self, mode: int) -> bool:
        """Set mask line mode (0=VERT, 1=HRZN)"""
        if mode not in [0, 1]:
            self.logger.error(f"Invalid mask line mode: {mode}. Must be 0 or 1")
            return False
        if self.simulation_mode:
            mode_name = "VERT" if mode == 0 else "HRZN"
            self.logger.info(f"Simulation: Mask line mode set to {mode_name}")
            return True
        return self.send_named("MSKL", mode=mode)
    
    def clear_graph(self) -> bool:
        """Clear all traces"""
        if self.simulation_mode:
            self.logger.info("Simulation: Graph cleared")
            return True
        return self.send_named("CLR")
    
    def set_trace_a_position(self, position: int) -> bool:
        """Set trace A position in split display (0=LOW, 1=UP)"""
        if position not in [0, 1]:
            self.logger.error(f"Invalid position: {position}. Must be 0 or 1")
            return False
        if self.simulation_mode:
            pos_name = "LOW" if position == 0 else "UP"
            self.logger.info(f"Simulation: Trace A position set to {pos_name}")
            return True
        return self.send_named("ULTRA", position=position)
    
    def set_trace_b_position(self, position: int) -> bool:
        """Set trace B position in split display (0=LOW, 1=UP)"""
        if position not in [0, 1]:
            self.logger.error(f"Invalid position: {position}. Must be 0 or 1")
            return False
        if self.simulation_mode:
            pos_name = "LOW" if position == 0 else "UP"
            self.logger.info(f"Simulation: Trace B position set to {pos_name}")
            return True
        return self.send_named("ULTRB", position=position)
    
    def set_trace_c_position(self, position: int) -> bool:
        """Set trace C position in split display (0=LOW, 1=UP)"""
        if position not in [0, 1]:
            self.logger.error(f"Invalid position: {position}. Must be 0 or 1")
            return False
        if self.simulation_mode:
            pos_name = "LOW" if position == 0 else "UP"
            self.logger.info(f"Simulation: Trace C position set to {pos_name}")
            return True
        return self.send_named("ULTRC", position=position)
    
    def set_upper_hold(self, hold: bool) -> bool:
        """Set upper hold in split display"""
        if self.simulation_mode:
            mode = "ON" if hold else "OFF"
            self.logger.info(f"Simulation: Upper hold {mode}")
            return True
        return self.send_named("UHLD", hold=1 if hold else 0)
    
    def set_lower_hold(self, hold: bool) -> bool:
        """Set lower hold in split display"""
        if self.simulation_mode:
            mode = "ON" if hold else "OFF"
            self.logger.info(f"Simulation: Lower hold {mode}")
            return True
        return self.send_named("LHLD", hold=1 if hold else 0)
    
    def get_display_mode(self) -> str:
        """Get display mode"""
        if self.simulation_mode:
            return "NORMAL"
        return self.query_named("DISP_Q")
    
    def get_3d_angle(self) -> int:
        """Get 3D angle"""
        if self.simulation_mode:
            return 0
        response = self.query_named("ANGL_Q")
        try:
            return int(response)
        except ValueError:
            return 0

    # Data Parsing Methods (Table 9-4 Output Data Formats)
    def get_detailed_trace_data(self, trace: str, start_point: int = 1, end_point: int = 20001, scale: str = "LOG") -> Dict[str, Any]:
        """
        Get trace data (level or wavelength)
        
        Args:
            trace: Trace identifier (A, B, C, or memory address 0-31)
            start_point: Start data point (1-20001)
            end_point: End data point (1-20001)
            scale: Data scale (LOG or LIN)
            
        Returns:
            Dictionary containing trace data
        """
        if not 1 <= start_point <= 20001:
            self.logger.error(f"Invalid start point: {start_point}. Must be 1 to 20001")
            return {}
        if not 1 <= end_point <= 20001:
            self.logger.error(f"Invalid end point: {end_point}. Must be 1 to 20001")
            return {}
        if start_point > end_point:
            self.logger.error(f"Start point {start_point} must be <= end point {end_point}")
            return {}
        
        if self.simulation_mode:
            # Simulation mode - return empty data
            self.logger.info(f"Simulation mode: No trace data available")
            return {}
        
        if not self.connected:
            return {}
        
        try:
            if trace.upper() in ['A', 'B', 'C']:
                # Level data
                command = f"LDAT{trace.upper()} R{start_point}-R{end_point}"
                response = self.instrument.query(command)
            else:
                # Memory data
                try:
                    mem_addr = int(trace)
                    if not 0 <= mem_addr <= 31:
                        self.logger.error(f"Invalid memory address: {mem_addr}. Must be 0 to 31")
                        return {}
                    command = f"LMEM{mem_addr} R{start_point}-R{end_point}"
                    response = self.instrument.query(command)
                except ValueError:
                    self.logger.error(f"Invalid trace identifier: {trace}")
                    return {}
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser, DataScale
            parser = create_parser()
            scale_enum = DataScale.LOG if scale.upper() == "LOG" else DataScale.LIN
            trace_data = parser.parse_trace_data(response, scale_enum)
            
            return {
                "data_points": trace_data.data_points,
                "units": trace_data.units,
                "scale": trace_data.scale.value,
                "start_point": trace_data.start_point,
                "end_point": trace_data.end_point,
                "trace": trace
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get trace data: {e}")
            return {}
    
    def get_wavelength_data(self, trace: str, start_point: int = 1, end_point: int = 20001) -> Dict[str, Any]:
        """
        Get wavelength data for trace
        
        Args:
            trace: Trace identifier (A, B, C, or memory address 0-31)
            start_point: Start data point (1-20001)
            end_point: End data point (1-20001)
            
        Returns:
            Dictionary containing wavelength data
        """
        if not 1 <= start_point <= 20001:
            self.logger.error(f"Invalid start point: {start_point}. Must be 1 to 20001")
            return {}
        if not 1 <= end_point <= 20001:
            self.logger.error(f"Invalid end point: {end_point}. Must be 1 to 20001")
            return {}
        if start_point > end_point:
            self.logger.error(f"Start point {start_point} must be <= end point {end_point}")
            return {}
        
        if self.simulation_mode:
            # Simulation mode - return empty data
            self.logger.info(f"Simulation mode: No wavelength data available")
            return {}
        
        if not self.connected:
            return {}
        
        try:
            if trace.upper() in ['A', 'B', 'C']:
                command = f"WDAT{trace.upper()} R{start_point}-R{end_point}"
                response = self.instrument.query(command)
            else:
                # Memory data
                try:
                    mem_addr = int(trace)
                    if not 0 <= mem_addr <= 31:
                        self.logger.error(f"Invalid memory address: {mem_addr}. Must be 0 to 31")
                        return {}
                    command = f"WMEM{mem_addr} R{start_point}-R{end_point}"
                    response = self.instrument.query(command)
                except ValueError:
                    self.logger.error(f"Invalid trace identifier: {trace}")
                    return {}
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            trace_data = parser.parse_wavelength_data(response)
            
            return {
                "data_points": trace_data.data_points,
                "units": trace_data.units,
                "start_point": trace_data.start_point,
                "end_point": trace_data.end_point,
                "trace": trace
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get wavelength data: {e}")
            return {}
    
    def get_marker_data(self, marker: str = "moving") -> Dict[str, Any]:
        """
        Get marker data
        
        Args:
            marker: Marker type (moving, 1, 2, line1, line2, line3, line4)
            
        Returns:
            Dictionary containing marker data
        """
        if self.simulation_mode:
            import random
            if marker in ["moving", "1", "2"]:
                self.logger.info(f"Simulation: Retrieved marker {marker} data")
                return {
                    "wavelength": random.uniform(600, 1750),
                    "level": random.uniform(-60, 0),
                    "units": {"wavelength": "nm", "level": "dBm"}
                }
            elif marker in ["line1", "line2"]:
                self.logger.info(f"Simulation: Retrieved line marker {marker} data")
                return {
                    "wavelength": random.uniform(600, 1750),
                    "units": {"wavelength": "nm"}
                }
            elif marker in ["line3", "line4"]:
                self.logger.info(f"Simulation: Retrieved line marker {marker} data")
                return {
                    "level": random.uniform(-60, 0),
                    "units": {"level": "dBm"}
                }
            return {}
        
        if not self.connected:
            return {}
        
        try:
            # Map marker types to commands
            marker_commands = {
                "moving": "MKR?",
                "1": "MKR1?",
                "2": "MKR2?",
                "line1": "L1MK?",
                "line2": "L2MK?",
                "line3": "L3MK?",
                "line4": "L4MK?"
            }
            
            if marker not in marker_commands:
                self.logger.error(f"Invalid marker type: {marker}")
                return {}
            
            command = marker_commands[marker]
            response = self.instrument.query(command)
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            marker_data = parser.parse_marker_data(response, marker)
            
            result = {}
            if marker_data.wavelength is not None:
                result["wavelength"] = marker_data.wavelength
            if marker_data.level is not None:
                result["level"] = marker_data.level
            result["units"] = marker_data.units
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to get marker data: {e}")
            return {}
    
    def get_analysis_result(self) -> Dict[str, Any]:
        """
        Get analysis result
        
        Returns:
            Dictionary containing analysis result
        """
        if self.simulation_mode:
            import random
            self.logger.info("Simulation: Retrieved analysis result")
            return {
                "analysis_type": "SPECTRAL_WIDTH",
                "data": {
                    "mean_wavelength": random.uniform(600, 1750),
                    "spectral_width": random.uniform(0.1, 10),
                    "number_of_modes": random.randint(1, 10)
                },
                "units": {
                    "mean_wavelength": "nm",
                    "spectral_width": "nm",
                    "number_of_modes": "count"
                }
            }
        
        if not self.connected:
            return {}
        
        try:
            response = self.instrument.query("ANA?")
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            analysis_result = parser.parse_analysis_result(response)
            
            return {
                "analysis_type": analysis_result.analysis_type,
                "data": analysis_result.data,
                "units": analysis_result.units
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get analysis result: {e}")
            return {}
    
    def get_live_analysis_values(self) -> Dict[str, Any]:
        """
        Get live analysis values using correct GP-IB sequence: DFBAN/LEDAN -> ANA?
        Returns formatted values for header display.
        
        Returns:
            Dictionary containing live analysis values with formatted strings
        """
        if self.simulation_mode:
            import random
            # Check current analysis mode to return appropriate values
            try:
                current_mode = self.sim_data.get('analysis_mode', 'DFB-LD')
                if current_mode and "LED" in str(current_mode).upper():
                    # LED mode values
                    return {
                        "peak_wavelength": f"{random.uniform(1240, 1260):.3f}nm",
                        "peak_power": f"{random.uniform(-45, -35):.2f}dBm",
                        "mean_wavelength": f"{random.uniform(1240, 1260):.3f}nm",
                        "total_power": f"{random.uniform(-40, -30):.2f}dBm",
                        "spectral_width": f"{random.uniform(20, 50):.3f}nm"  # 3 decimal places
                    }
                else:
                    # DFB-LD mode values
                    return {
                        "peak_wavelength": f"{random.uniform(1240, 1260):.3f}nm",
                        "peak_power": f"{random.uniform(-45, -35):.2f}dBm",
                        "mode_offset": f"{random.uniform(0.1, 0.5):.3f}nm",
                        "smsr": f"{random.uniform(40, 50):.1f}dB",
                        "bandwidth_db": f"{random.uniform(-3, -20):.1f}dB",
                        "bandwidth_wavelength": f"{random.uniform(0.1, 0.3):.2f}nm"
                    }
            except:
                # Default to DFB-LD
                return {
                    "peak_wavelength": f"{random.uniform(1240, 1260):.3f}nm",
                    "peak_power": f"{random.uniform(-45, -35):.2f}dBm",
                    "mode_offset": f"{random.uniform(0.1, 0.5):.3f}nm",
                    "smsr": f"{random.uniform(40, 50):.1f}dB",
                    "bandwidth_db": f"{random.uniform(-3, -20):.1f}dB",
                    "bandwidth_wavelength": f"{random.uniform(0.1, 0.3):.2f}nm"
                }
        
        if not self.connected:
            return {}
        
        try:
            # Use the new execute_analysis_and_get_results method which uses correct GP-IB sequence
            analysis_results = self.execute_analysis_and_get_results()
            
            print(f"[DEBUG] execute_analysis_and_get_results returned: {analysis_results}")
            
            if not analysis_results:
                print("[DEBUG] No analysis results returned from execute_analysis_and_get_results")
                return {}
            
            # Format the results for display
            result = {}
            
            # Common values
            if analysis_results.get("peak_wavelength") is not None:
                result["peak_wavelength"] = f"{analysis_results['peak_wavelength']:.3f}nm"
            if analysis_results.get("peak_level") is not None:
                result["peak_power"] = f"{analysis_results['peak_level']:.2f}dBm"
            
            # Check if LED or DFB-LD mode
            is_led = analysis_results.get("mean_wavelength") is not None or analysis_results.get("total_power") is not None
            
            # Print current analysis values to terminal
            print("\n" + "="*60)
            print("CURRENT ANALYSIS VALUES FROM INSTRUMENT:")
            print("="*60)
            
            if is_led:
                # LED mode values
                print("Mode: LED")
                if analysis_results.get("peak_wavelength") is not None:
                    print(f"  PK WL (Position 1): {analysis_results['peak_wavelength']:.3f} nm")
                if analysis_results.get("spectral_width") is not None:
                    print(f"  SPEC WD (Position 2): {analysis_results['spectral_width']:.3f} nm")  # 3 decimal places
                if analysis_results.get("peak_level") is not None:
                    print(f"  PK LVL (Position 3): {analysis_results['peak_level']:.2f} dBm")
                if analysis_results.get("mean_wavelength") is not None:
                    print(f"  MEAN WL (Position 4): {analysis_results['mean_wavelength']:.3f} nm")
                if analysis_results.get("total_power") is not None:
                    print(f"  TOTAL POWER (Position 5): {analysis_results['total_power']:.2f} dBm")
                
                if analysis_results.get("mean_wavelength") is not None:
                    result["mean_wavelength"] = f"{analysis_results['mean_wavelength']:.3f}nm"
                if analysis_results.get("total_power") is not None:
                    result["total_power"] = f"{analysis_results['total_power']:.2f}dBm"
                if analysis_results.get("spectral_width") is not None:
                    result["spectral_width"] = f"{analysis_results['spectral_width']:.3f}nm"  # 3 decimal places
            else:
                # DFB-LD mode values
                print("Mode: DFB-LD")
                if analysis_results.get("peak_wavelength") is not None:
                    print(f"  PK WL (Position 1): {analysis_results['peak_wavelength']:.3f} nm")
                if analysis_results.get("spectral_width") is not None:
                    print(f"  SPEC WD (Position 2): {analysis_results['spectral_width']:.3f} nm")  # 3 decimal places
                if analysis_results.get("peak_level") is not None:
                    print(f"  PK LVL (Position 3): {analysis_results['peak_level']:.2f} dBm")
                if analysis_results.get("mode_offset") is not None:
                    print(f"  MODE OFFSET (Position 4): {analysis_results['mode_offset']:.3f} nm")
                if analysis_results.get("smsr") is not None:
                    print(f"  SMSR (Position 5): {analysis_results['smsr']:.3f} dB")
                
                if analysis_results.get("smsr") is not None:
                    result["smsr"] = f"{analysis_results['smsr']:.3f}dB"
                if analysis_results.get("mode_offset") is not None:
                    result["mode_offset"] = f"{analysis_results['mode_offset']:.3f}nm"
                if analysis_results.get("spectral_width") is not None:
                    result["spectral_width"] = f"{analysis_results['spectral_width']:.3f}nm"  # 3 decimal places
            
            print("="*60 + "\n")
            
            return result
                
        except Exception as e:
            self.logger.error(f"Failed to get live analysis values: {e}")
            return {}
    
    def get_analysis_parameters(self, analysis_type: str = None) -> Dict[str, str]:
        """
        Get analysis parameters for the specified analysis type
        
        Args:
            analysis_type: The analysis type (DFB-LD, LED, FP-LD, FILTER (PEAK), FILTER (BOTTOM))
            
        Returns:
            Dictionary containing parameter values for the analysis type
        """
        try:
            if not self.is_connected():
                return {}
            
            # Determine which analysis type to query
            if analysis_type is None:
                # Get current analysis mode
                try:
                    current_mode = self.instrument.query("ANALYSIS?")
                    if "LED" in current_mode.upper():
                        analysis_type = "LED"
                    elif "FP" in current_mode.upper():
                        analysis_type = "FP-LD"
                    elif "FILTER" in current_mode.upper():
                        analysis_type = "FILTER (PEAK)"  # Default to PEAK
                    else:
                        analysis_type = "DFB-LD"  # Default
                except Exception as e:
                    analysis_type = "DFB-LD"  # Default fallback
            
            # Map analysis types to their corresponding GPIB commands
            analysis_commands = {
                "DFB-LD": "DFBLDO?",
                "LED": "LEDO?",
                "FP-LD": "FPLDO?",
                "FILTER (PEAK)": "FILPKO?",
                "FILTER (BOTTOM)": "FILBTMO?"
            }
            
            if analysis_type not in analysis_commands:
                self.logger.warning(f"Unknown analysis type: {analysis_type}")
                return {}
            
            # Query the instrument for analysis parameters
            command = analysis_commands[analysis_type]
            try:
                response = self.instrument.query(command)
                if response and response.strip():
                    self.logger.info(f"Analysis parameters for {analysis_type}: {response}")
                    return {
                        'analysis_type': analysis_type,
                        'parameters': response.strip(),
                        'command': command
                    }
                else:
                    self.logger.warning(f"No response for {command}")
                    return {}
            except Exception as e:
                self.logger.error(f"Failed to query {command}: {e}")
                return {}
                
        except Exception as e:
            self.logger.error(f"Failed to get analysis parameters: {e}")
            return {}
    
    def get_all_analysis_parameters(self) -> Dict[str, Dict[str, str]]:
        """
        Get analysis parameters for all analysis types
        
        Returns:
            Dictionary containing parameter values for all analysis types
        """
        try:
            all_params = {}
            analysis_types = ["DFB-LD", "LED", "FP-LD", "FILTER (PEAK)", "FILTER (BOTTOM)"]
            
            for analysis_type in analysis_types:
                params = self.get_analysis_parameters(analysis_type)
                if params:
                    all_params[analysis_type] = params
            
            return all_params
            
        except Exception as e:
            self.logger.error(f"Failed to get all analysis parameters: {e}")
            return {}
    
    def _get_individual_analysis_values(self) -> Dict[str, Any]:
        """
        Get individual analysis values using specific GPIB commands
        """
        try:
            values = {}
            
            # Check current analysis mode (DO NOT FORCE IT - only read what instrument has)
            # The user may have changed it manually, so we should respect that
            try:
                current_mode = self.instrument.query("ANALYSIS?")
                # DO NOT write back to instrument - just read the current mode
                # This prevents forcing DFB-LD when user has set LED mode
            except Exception as e:
                current_mode = None
            
            # Try to read peak wavelength and power
            try:
                pk_wl = self.instrument.query("PKWL?")
                values["peak_wavelength"] = f"{float(pk_wl):.3f}nm"
            except Exception:
                pass
            
            try:
                pk_pwr = self.instrument.query("PKLV?")
                values["peak_power"] = f"{float(pk_pwr):.2f}dBm"
            except Exception:
                pass
            
            # Try to read FWHM
            try:
                fwhm_wl = self.instrument.query("FWHM?")
                values["fwhm_wavelength"] = f"{float(fwhm_wl):.2f}nm"
            except Exception:
                pass
            
            try:
                fwhm_pwr = self.instrument.query("FWHMDB?")
                values["fwhm_power"] = f"{float(fwhm_pwr):.1f}dB"
            except Exception:
                pass
            
            # Check current analysis mode to get appropriate values
            current_mode = None
            try:
                current_mode = self.instrument.query("ANALYSIS?")
            except:
                pass
            
            if current_mode and "LED" in current_mode.upper():
                # LED mode: get LED-specific values
                try:
                    mean_wl = self.instrument.query("MEANWL?")
                    values["mean_wavelength"] = f"{float(mean_wl):.3f}nm"
                except:
                    pass
                try:
                    total_pwr = self.instrument.query("TOTPWR?")
                    values["total_power"] = f"{float(total_pwr):.2f}dBm"
                except:
                    pass
                try:
                    spec_wd = self.instrument.query("SPECWD?")
                    values["spectral_width"] = f"{float(spec_wd):.3f}nm"  # 3 decimal places
                except:
                    pass
            else:
                # DFB-LD mode: get DFB-LD-specific values
                try:
                    smsr = self.instrument.query("SMSR?")
                    values["smsr"] = f"{float(smsr):.3f}dB"
                except:
                    pass
                try:
                    mode_off = self.instrument.query("MODEOFF?")
                    values["mode_offset"] = f"{float(mode_off):.3f}nm"
                except:
                    pass
                try:
                    # Bandwidth at -X dB (commonly -3dB or -20dB)
                    bandwidth = self.instrument.query("BANDWD?")
                    values["bandwidth_wavelength"] = f"{float(bandwidth):.2f}nm"
                except:
                    pass
            
            # Try to get center wavelength
            try:
                center_wl = self.instrument.query("CTRWL?")
                values["center_wavelength"] = f"{float(center_wl):.3f}nm"
            except Exception:
                pass
            
            return values
            
        except Exception as e:
            self.logger.error(f"Failed to get individual analysis values: {e}")
            return {}
    
    def get_long_term_status(self) -> Dict[str, Any]:
        """Get long term measurement status"""
        if self.simulation_mode:
            self.logger.info("Simulation: Retrieved long term status")
            return {
                "number_of_channels": 10,
                "number_of_repetitions": 100,
                "time_interval": 60
            }
        
        if not self.connected:
            return {}
        
        try:
            response = self.instrument.query("LTST?")
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            return parser.parse_long_term_status(response)
            
        except Exception as e:
            self.logger.error(f"Failed to get long term status: {e}")
            return {}
    
    def get_long_term_data(self, data_number: int) -> Dict[str, Any]:
        """
        Get long term measurement data
        
        Args:
            data_number: Data number (1-1000)
            
        Returns:
            Dictionary containing long term data
        """
        if not 1 <= data_number <= 1000:
            self.logger.error(f"Invalid data number: {data_number}. Must be 1 to 1000")
            return {}
        
        if self.simulation_mode:
            import random
            self.logger.info(f"Simulation: Retrieved long term data {data_number}")
            return {
                "number_of_channels": 5,
                "channels": [
                    {
                        "peak_wavelength": random.uniform(600, 1750),
                        "peak_level": random.uniform(-60, 0),
                        "snr": random.uniform(10, 50)
                    } for _ in range(5)
                ]
            }
        
        if not self.connected:
            return {}
        
        try:
            response = self.instrument.query(f"LTDAT?{data_number}")
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            return parser.parse_long_term_data(response)
            
        except Exception as e:
            self.logger.error(f"Failed to get long term data: {e}")
            return {}
    
    def get_alarm_state(self) -> Dict[str, bool]:
        """Get alarm state"""
        if self.simulation_mode:
            self.logger.info("Simulation: Retrieved alarm state")
            return {
                "no_alarm": True,
                "wavelength_drift": False,
                "level_over_upper": False,
                "level_under_lower": False,
                "snr_under_lower": False
            }
        
        if not self.connected:
            return {}
        
        try:
            response = self.instrument.query("LTALM?")
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            return parser.parse_alarm_state(response)
            
        except Exception as e:
            self.logger.error(f"Failed to get alarm state: {e}")
            return {}
    
    def get_identification(self) -> Dict[str, str]:
        """Get instrument identification"""
        if self.simulation_mode:
            self.logger.info("Simulation: Retrieved identification")
            return {
                "manufacturer": "ANDO",
                "model": "AQ6317B",
                "serial_number": "12345678",
                "software_version": "1.00-1.00"
            }
        
        if not self.connected:
            return {}
        
        try:
            response = self.instrument.query("*IDN?")
            
            # Parse response using data parser
            from ..utils.data_parser import create_parser
            parser = create_parser()
            return parser.parse_identification(response)
            
        except Exception as e:
            self.logger.error(f"Failed to get identification: {e}")
            return {}
    
    def set_delimiters(self, string_delimiter: str = ",", block_delimiter: str = "\r\n") -> bool:
        """
        Set data output delimiters
        
        Args:
            string_delimiter: String delimiter (comma or CRLF)
            block_delimiter: Block delimiter (CRLF+EOI or LF+EOI)
            
        Returns:
            True if successful, False otherwise
        """
        if self.simulation_mode:
            self.logger.info(f"Simulation: Set delimiters - string: {string_delimiter}, block: {block_delimiter}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Set string delimiter
            if string_delimiter == ",":
                self.send_named("SD0")
            elif string_delimiter == "\r\n":
                self.send_named("SD1")
            else:
                self.logger.error(f"Invalid string delimiter: {string_delimiter}")
                return False
            
            # Set block delimiter
            if block_delimiter == "\r\n":
                self.send_named("BD0")
            elif block_delimiter == "\n":
                self.send_named("BD1")
            else:
                self.logger.error(f"Invalid block delimiter: {block_delimiter}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to set delimiters: {e}")
            return False
    
    # ============================================================================
    # MEASUREMENT FUNCTIONS
    # ============================================================================
    
    def get_pulse_measurement_controller(self) -> PulseMeasurementController:
        """Get pulse measurement controller"""
        return self.pulse_measurement
    
    def get_power_meter_controller(self) -> PowerMeterController:
        """Get power meter controller"""
        return self.power_meter
    
    def get_analog_output_controller(self) -> AnalogOutputController:
        """Get analog output controller"""
        return self.analog_output
    
    def get_analysis_controller(self) -> AnalysisController:
        """Get analysis controller"""
        return self.analysis
    
    def get_enhanced_analysis_controller(self) -> EnhancedAnalysisController:
        """Get enhanced analysis controller"""
        return self.enhanced_analysis
    
    def get_display_mode_controller(self) -> DisplayModeController:
        """Get display mode controller"""
        return self.display_mode
    
    def get_panel_command_controller(self) -> PanelCommandController:
        """Get panel command controller"""
        return self.panel_commands
    
    def perform_comprehensive_measurement(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """
        Perform comprehensive measurement using all available functions
        
        Args:
            wavelength_data: Wavelength array
            power_data: Power level array
            
        Returns:
            Dictionary containing all measurement results
        """
        results = {
            "timestamp": time.time(),
            "data_points": len(wavelength_data),
            "wavelength_range": {
                "start_nm": float(wavelength_data[0]),
                "end_nm": float(wavelength_data[-1]),
                "span_nm": float(wavelength_data[-1] - wavelength_data[0])
            }
        }
        
        try:
            # Pulse measurement
            pulse_result = self.pulse_measurement.measure_pulse_light(wavelength_data, power_data)
            results["pulse_measurement"] = pulse_result
            
            # Power meter measurement
            power_result = self.power_meter.measure_power(wavelength_data, power_data)
            results["power_meter"] = power_result
            
            # Display mode processing
            display_result = self.display_mode.process_spectrum_data(wavelength_data, power_data)
            results["display_mode"] = display_result
            
            # Update analog output
            peak_idx = np.argmax(power_data)
            self.analog_output.update_measurement_data(wavelength_data[peak_idx], power_data[peak_idx])
            
            # Set trace data for analysis
            self.analysis.set_trace_data('A', wavelength_data, power_data)
            self.enhanced_analysis.set_trace_data('A', wavelength_data, power_data)
            
            results["measurement_status"] = "success"
            
        except Exception as e:
            self.logger.error(f"Error in comprehensive measurement: {e}")
            results["measurement_status"] = "error"
            results["error"] = str(e)
        
        return results
    
    def analyze_dfb_ld(self):
        """Set analysis mode to DFB-LD and perform analysis"""
        try:
            if self.simulation_mode:
                self.sim_data['analysis_mode'] = 'DFB-LD'
                self.logger.info("Simulation: Set analysis mode to DFB-LD")
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook("ANALYSIS MODE: DFB-LD")
                return True
            
            if not self.connected:
                return False
            
            # Send command to set analysis mode to DFB-LD (DFBAN)
            command = 'DFBAN'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("ANALYSIS MODE: DFB-LD")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error setting DFB-LD analysis mode: {e}")
            return False
    
    def analyze_led(self):
        """Set analysis mode to LED and perform analysis"""
        try:
            if self.simulation_mode:
                self.sim_data['analysis_mode'] = 'LED'
                self.logger.info("Simulation: Set analysis mode to LED")
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook("ANALYSIS MODE: LED")
                return True
            
            if not self.connected:
                return False
            
            # Send command to set analysis mode to LED (LEDAN)
            command = 'LEDAN'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("ANALYSIS MODE: LED")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error setting LED analysis mode: {e}")
            return False
    
    def peak_to_center(self):
        """Set center wavelength to peak position"""
        try:
            if self.simulation_mode:
                # Simulate peak-to-center operation
                self.sim_data['center_wavelength'] = 1310.000  # Simulate peak at 1310nm
                self.logger.info("Simulation: Set center wavelength to peak position")
                # Trigger UI hook for banner notification
                if self._ui_command_hook:
                    self._ui_command_hook("PEAK→CENTER")
                return True
            
            if not self.connected:
                return False
            
            # Send command to find peak and set as center (CTR=P)
            command = 'CTR=P'
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook("PEAK→CENTER")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error setting peak to center: {e}")
            return False
    
    def get_means_wavelength(self) -> str:
        """Get current measurement wavelength mode (AIR or VAC)"""
        if self.simulation_mode:
            return self.sim_data.get('means_wavelength', 'AIR')
        
        if not self.connected:
            return 'AIR'
        
        try:
            response = self.instrument.query("MESWL?")
            if "1" in response.strip():
                return "VAC"
            else:
                return "AIR"
        except Exception as e:
            self.logger.error(f"Failed to get means wavelength: {e}")
            return 'AIR'
    
    def set_means_wavelength(self, mode: str) -> bool:
        """Set measurement wavelength mode (AIR or VAC)"""
        if self.simulation_mode:
            self.sim_data['means_wavelength'] = mode
            self.logger.info(f"Simulation: Set means wavelength to {mode}")
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"MEAN WL: {mode}")
            return True
        
        if not self.connected:
            return False
        
        try:
            # Use proper SCPI commands: MESWL0 for AIR, MESWL1 for VAC
            command = "MESWL1" if mode == "VAC" else "MESWL0"
            self.instrument.write(command)
            self.logger.info(f"Sent command: {command}")
            
            # Trigger UI hook for banner notification
            if self._ui_command_hook:
                self._ui_command_hook(f"MEAN WL: {mode}")
            
            return True
        except Exception as e:
            self.logger.error(f"Failed to set means wavelength: {e}")
            return False
    
    def get_measurement_capabilities(self) -> Dict[str, Any]:
        """Get comprehensive measurement capabilities"""
        return {
            "pulse_measurement": {
                "modes": [mode.value for mode in PulseMeasurementMode],
                "parameters": self.pulse_measurement.get_measurement_parameters()
            },
            "power_meter": {
                "ranges": [range_type.value for range_type in MeasuringRange],
                "power_units": [unit.value for unit in PowerUnit],
                "power_density_units": [unit.value for unit in PowerDensityUnit],
                "parameters": self.power_meter.get_measurement_parameters()
            },
            "analog_output": {
                "specifications": self.analog_output.get_output_parameters()
            },
            "analysis_functions": {
                "types": [analysis_type.value for analysis_type in AnalysisType],
                "curve_fit_types": [curve_type.value for curve_type in CurveFitType]
            },
            "display_modes": {
                "modes": [mode.value for mode in DisplayMode],
                "power_units": [unit.value for unit in PowerUnit],
                "power_density_units": [unit.value for unit in PowerDensityUnit]
            }
        }
    
    def force_read_instrument_values(self) -> Dict[str, Any]:
        """
        Force read essential instrument values quickly - only 2 GPIB commands
        Returns only essential values to avoid blocking
        """
        if not self.is_connected():
            return {}
        
        if self.simulation_mode:
            return self.sim_data.copy()
        
        try:
            instrument_values = {}
            
            # Read only 2 essential GPIB commands
            try:
                instrument_values['center_wavelength'] = self.get_center_wavelength()
                instrument_values['span'] = self.get_span()
            except Exception:
                pass
            
            return instrument_values
            
        except Exception as e:
            self.logger.error(f"Failed to read instrument values: {e}")
            return {}
