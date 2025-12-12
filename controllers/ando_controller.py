"""
Simplified Ando OSA Controller
Uses GPIB commands directly via PyVISA - no complex controller dependency
"""

from typing import Optional, Tuple
import logging
import numpy as np
from time import sleep, time

try:
    import pyvisa
except ImportError:
    pyvisa = None

# Import simplified GPIB commands
try:
    from ando.utils.gpib_commands import get_command
except ImportError:
    get_command = None


class AndoController:
    """Simplified Ando OSA controller using GPIB commands directly"""
    
    def __init__(self, simulation_mode: bool = False, gpib_address: Optional[str] = None):
        """
        Initialize Ando controller
        
        Args:
            simulation_mode: If True, use simulation mode
            gpib_address: GPIB address (e.g., 'GPIB0::10::INSTR')
        """
        self.simulation_mode = simulation_mode
        self.gpib_address = gpib_address
        self._instrument = None  # Use _instrument internally
        self.rm = None
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Simulation state
        self._sim_center_wl = 1550.0
        self._sim_span = 2.0
        self._sim_resolution = 0.1
        self._sim_fwhm = 0.3
        self._sim_smsr = 35.0
        self._sim_peak_wl = 1550.0
        self._sim_helper = None
        self._sim_temperature = 25.0
        self._sim_direction = 'COLD_TO_HOT'
    
    def connect(self) -> bool:
        """
        Connect to Ando OSA via GPIB
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.connected = True
            self.logger.info("Ando controller in simulation mode")
            return True
        
        if pyvisa is None:
            self.logger.error("PyVISA not available. Install with: pip install pyvisa")
            return False
        
        if get_command is None:
            self.logger.error("GPIB commands not available")
            return False
        
        try:
            # Initialize VISA resource manager
            self.rm = pyvisa.ResourceManager()
            
            if self.gpib_address:
                # Connect to specific GPIB address
                self._instrument = self.rm.open_resource(self.gpib_address)
                self._instrument.timeout = 5000  # 5 second timeout (ANA_QUERY needs time to complete analysis)
                self.connected = True
                self.logger.info(f"Connected to Ando OSA at {self.gpib_address}")
                return True
            else:
                # Auto-detect GPIB devices
                resources = self.rm.list_resources()
                gpib_resources = [r for r in resources if 'GPIB' in r.upper()]
                
                if gpib_resources:
                    self.gpib_address = gpib_resources[0]
                    self._instrument = self.rm.open_resource(self.gpib_address)
                    self._instrument.timeout = 5000  # 5 second timeout (ANA_QUERY needs time to complete analysis)
                    self.connected = True
                    self.logger.info(f"Auto-connected to Ando OSA at {self.gpib_address}")
                    return True
                else:
                    self.logger.warning("No GPIB devices found. Continuing in manual mode.")
                    self.connected = False
                    return True  # Allow manual mode
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Ando OSA: {e}")
            self.connected = False
            return True  # Allow manual mode even if connection fails
    
    def disconnect(self):
        """Disconnect from device"""
        if self._instrument:
            try:
                # Release instrument to local control
                self._instrument.write('LOCAL')
                sleep(0.1)
            except:
                pass
            try:
                self._instrument.close()
            except:
                pass
        
        self.connected = False
        self._instrument = None
        self.rm = None
        self.logger.info("Disconnected from Ando OSA")
    
    def _send_command(self, command_name: str, **params) -> bool:
        """Send a GPIB command using the command registry"""
        if self.simulation_mode:
            return True
        
        if not self.connected or not self._instrument:
            return False
        
        try:
            if get_command:
                cmd, is_query = get_command(command_name, **params)
                if is_query:
                    self.logger.warning(f"Tried to send query command '{command_name}' with write. Use query() instead.")
                self._instrument.write(cmd)
                return True
            else:
                self.logger.error("GPIB command registry not available")
                return False
        except Exception as e:
            self.logger.error(f"Failed to send command '{command_name}': {e}")
            return False
    
    def _query_command(self, command_name: str, **params) -> Optional[str]:
        """Query a GPIB command using the command registry"""
        if self.simulation_mode:
            return None
        
        if not self.connected or not self._instrument:
            return None
        
        try:
            if get_command:
                cmd, is_query = get_command(command_name, **params)
                if not is_query:
                    self.logger.warning(f"Tried to query non-query command '{command_name}'")
                
                # ANA_QUERY may need retries as analysis takes time to complete
                max_retries = 3 if command_name == "ANA_QUERY" else 1
                retry_delay = 0.2  # 200ms between retries
                
                for attempt in range(max_retries):
                    try:
                        response = self._instrument.query(cmd)
                        return response.strip() if response else None
                    except Exception as query_error:
                        if attempt < max_retries - 1:
                            # Retry for ANA_QUERY if it fails (analysis might not be ready)
                            self.logger.debug(f"Retry {attempt + 1}/{max_retries} for '{command_name}': {query_error}")
                            sleep(retry_delay)
                        else:
                            # Last attempt failed, raise the error
                            raise query_error
                
                return None
            else:
                self.logger.error("GPIB command registry not available")
                return None
        except Exception as e:
            self.logger.error(f"Failed to query command '{command_name}': {e}")
            return None
    
    def configure_sweep(self, center_wavelength: float, span: float, resolution: float) -> bool:
        """
        Configure sweep parameters using GPIB commands
        
        Args:
            center_wavelength: Center wavelength in nm
            span: Span in nm
            resolution: Resolution in nm
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self._sim_center_wl = center_wavelength
            self._sim_span = span
            self._sim_resolution = resolution
            self.logger.info(f"Simulation: Configured sweep - Center: {center_wavelength}nm, Span: {span}nm, Res: {resolution}nm")
            return True
        
        success = True
        success &= self._send_command("CENTER_WL_SET", wavelength=center_wavelength)
        success &= self._send_command("SPAN_SET", span=span)
        success &= self._send_command("RESOLUTION_SET", resolution=resolution)
        
        return success
    
    def set_repeat_mode(self, enabled: bool) -> bool:
        """
        Set repeat/continuous scan mode
        
        Args:
            enabled: True for continuous, False for single
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.logger.info(f"Simulation: Repeat mode {'enabled' if enabled else 'disabled'}")
            return True
        
        if enabled:
            return self._send_command("REPEAT_SWEEP")
        else:
            return self._send_command("SINGLE_SWEEP")
    
    def trigger_sweep(self) -> bool:
        """
        Trigger a single sweep
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.logger.info("Simulation: Triggered sweep")
            return True
        
        return self._send_command("SINGLE_SWEEP")
    
    def stop_sweep(self) -> bool:
        """
        Stop current sweep
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            return True
        
        return self._send_command("STOP_SWEEP")
    
    def set_center_wavelength(self, wavelength: float) -> bool:
        """Set center wavelength"""
        if self.simulation_mode:
            self._sim_center_wl = wavelength
            return True
        
        return self._send_command("CENTER_WL_SET", wavelength=wavelength)
    
    def set_span(self, span: float) -> bool:
        """Set span"""
        if self.simulation_mode:
            self._sim_span = span
            return True
        
        return self._send_command("SPAN_SET", span=span)
    
    def set_resolution(self, resolution: float) -> bool:
        """Set resolution"""
        if self.simulation_mode:
            self._sim_resolution = resolution
            return True
        
        return self._send_command("RESOLUTION_SET", resolution=resolution)
    
    def set_sensitivity(self, mode: str) -> bool:
        """
        Set sensitivity mode
        
        Args:
            mode: Sensitivity mode ("NORMAL RANGE HOLD", "NORMAL RANGE AUTO", "MID", "HIGH 1", "HIGH 2", "HIGH 3")
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.logger.info(f"Simulation: Set sensitivity to {mode}")
            return True
        
        mode_map = {
            "NORMAL RANGE HOLD": "SENS_NORMAL_RANGE_HOLD",
            "NORMAL RANGE AUTO": "SENS_NORMAL_RANGE_AUTO",
            "MID": "SENS_MID",
            "HIGH 1": "SENS_HIGH_1",
            "HIGH 2": "SENS_HIGH_2",
            "HIGH 3": "SENS_HIGH_3"
        }
        
        if mode not in mode_map:
            self.logger.error(f"Invalid sensitivity mode: {mode}")
            return False
        
        return self._send_command(mode_map[mode])
    
    def get_center_wavelength(self) -> Optional[float]:
        """Get center wavelength"""
        if self.simulation_mode:
            return self._sim_center_wl
        
        response = self._query_command("CENTER_WL_QUERY")
        if response:
            try:
                return float(response)
            except ValueError:
                return None
        return None
    
    def get_span(self) -> Optional[float]:
        """Get span"""
        if self.simulation_mode:
            return self._sim_span
        
        response = self._query_command("SPAN_QUERY")
        if response:
            try:
                return float(response)
            except ValueError:
                return None
        return None
    
    def get_resolution(self) -> Optional[float]:
        """Get resolution"""
        if self.simulation_mode:
            return self._sim_resolution
        
        response = self._query_command("RESOLUTION_QUERY")
        if response:
            try:
                return float(response)
            except ValueError:
                return None
        return None
    
    def read_fwhm(self) -> Optional[float]:
        """
        Read FWHM (spectral width) from analysis results
        
        Returns:
            FWHM in nm, or None if error
        """
        if self.simulation_mode:
            if self._sim_helper:
                return round(self._sim_helper.generate_simulated_fwhm(self._sim_temperature), 3)
            else:
                base_fwhm = self._sim_fwhm
                noise = np.random.normal(0, 0.01)
                return round(base_fwhm + noise, 3)
        
        if not self.connected:
            return None
        
        try:
            # Execute analysis: DFBAN -> ANA?
            self._send_command("DFB_ANALYSIS")
            sleep(0.1)  # Small delay for instrument to process
            
            # Query analysis results
            response = self._query_command("ANA_QUERY")
            if response:
                # Parse comma-separated values: SPEC WD, PK WL, PK LVL, Mode Offset, SMSR
                parts = [p.strip() for p in response.split(',')]
                if len(parts) >= 1:
                    return float(parts[0])  # First value is spectral width (FWHM)
        except Exception as e:
            self.logger.debug(f"Could not get FWHM: {e}")
        
        return None
    
    def read_smsr(self) -> Optional[float]:
        """
        Read SMSR (Side Mode Suppression Ratio) from analysis results
        
        Returns:
            SMSR in dB, or None if error
        """
        if self.simulation_mode:
            if self._sim_helper:
                return round(self._sim_helper.generate_simulated_smsr(self._sim_temperature), 2)
            else:
                base_smsr = self._sim_smsr
                noise = np.random.normal(0, 0.5)
                return round(base_smsr + noise, 2)
        
        if not self.connected:
            return None
        
        try:
            # Execute analysis: DFBAN -> ANA?
            self._send_command("DFB_ANALYSIS")
            sleep(0.1)  # Small delay for instrument to process
            
            # Query analysis results
            response = self._query_command("ANA_QUERY")
            if response:
                # Parse comma-separated values: SPEC WD, PK WL, PK LVL, Mode Offset, SMSR
                parts = [p.strip() for p in response.split(',')]
                if len(parts) >= 5:
                    return float(parts[4])  # Fifth value is SMSR
        except Exception as e:
            self.logger.debug(f"Could not get SMSR: {e}")
        
        return None
    
    def read_peak_wavelength(self) -> Optional[float]:
        """
        Read peak wavelength
        
        Returns:
            Peak wavelength in nm, or None if error
        """
        if self.simulation_mode:
            if self._sim_helper:
                return round(self._sim_helper.generate_simulated_peak_wl(self._sim_temperature), 3)
            else:
                base_wl = self._sim_peak_wl
                noise = np.random.normal(0, 0.01)
                return round(base_wl + noise, 3)
        
        # Try direct query first
        response = self._query_command("PEAK_WL_QUERY")
        if response:
            try:
                return float(response)
            except ValueError:
                pass
        
        # Fallback to analysis results
        try:
            self._send_command("DFB_ANALYSIS")
            sleep(0.1)
            response = self._query_command("ANA_QUERY")
            if response:
                parts = [p.strip() for p in response.split(',')]
                if len(parts) >= 2:
                    return float(parts[1])  # Second value is peak wavelength
        except Exception as e:
            self.logger.debug(f"Could not get peak WL: {e}")
        
        return None
    
    def read_all_analysis_results(self) -> Optional[Tuple[float, float, float]]:
        """
        Read all analysis results (FWHM, SMSR, Peak WL) in a single ANA_QUERY call.
        This is much faster than calling read_fwhm(), read_smsr(), and read_peak_wavelength() separately.
        
        Returns:
            Tuple of (fwhm, smsr, peak_wl) in nm, or None if error
            fwhm: Spectral width (FWHM) in nm
            smsr: Side Mode Suppression Ratio in dB
            peak_wl: Peak wavelength in nm
        """
        if self.simulation_mode:
            if self._sim_helper:
                fwhm = round(self._sim_helper.generate_simulated_fwhm(self._sim_temperature), 3)
                smsr = round(self._sim_helper.generate_simulated_smsr(self._sim_temperature), 2)
                peak_wl = round(self._sim_helper.generate_simulated_peak_wl(self._sim_temperature), 3)
            else:
                base_fwhm = self._sim_fwhm
                noise_fwhm = np.random.normal(0, 0.01)
                fwhm = round(base_fwhm + noise_fwhm, 3)
                
                base_smsr = self._sim_smsr
                noise_smsr = np.random.normal(0, 0.5)
                smsr = round(base_smsr + noise_smsr, 2)
                
                base_wl = self._sim_peak_wl
                noise_wl = np.random.normal(0, 0.01)
                peak_wl = round(base_wl + noise_wl, 3)
            return (fwhm, smsr, peak_wl)
        
        if not self.connected:
            return None
        
        try:
            # Query analysis results (DFB_ANALYSIS should already have been called)
            response = self._query_command("ANA_QUERY")
            if response:
                # Parse comma-separated values: SPEC WD, PK WL, PK LVL, Mode Offset, SMSR
                parts = [p.strip() for p in response.split(',')]
                if len(parts) >= 5:
                    fwhm = float(parts[0])  # First value is spectral width (FWHM)
                    peak_wl = float(parts[1])  # Second value is peak wavelength
                    smsr = float(parts[4])  # Fifth value is SMSR
                    return (fwhm, smsr, peak_wl)
                elif len(parts) >= 2:
                    # Fallback if SMSR is missing
                    fwhm = float(parts[0])
                    peak_wl = float(parts[1])
                    smsr = None
                    return (fwhm, smsr, peak_wl)
        except Exception as e:
            self.logger.debug(f"Could not get analysis results: {e}")
        
        return None
    
    def wait_for_sweep_complete(self, timeout: float = 30.0, is_single_sweep: bool = True) -> bool:
        """
        Wait for sweep to complete using SWEEP? status polling
        
        Args:
            timeout: Maximum time to wait in seconds
            is_single_sweep: True if single sweep mode, False if repeat mode
        
        Returns:
            True if sweep completed, False if timeout
        """
        if self.simulation_mode:
            sleep(1.0)  # Simulate sweep time
            return True
        
        if not self.connected:
            return True  # Manual mode
        
        if is_single_sweep:
            # Poll SWEEP? status - wait until it returns 0 (STOP)
            # Use shorter initial wait and faster polling to reduce overhead
            start_time = time()
            initial_wait = 0.2  # Wait 200ms before first poll (sweep needs time to start)
            poll_interval = 0.05  # Poll every 50ms (reduced from 100ms for faster detection)
            
            # Initial wait before first poll
            sleep(initial_wait)
            
            while (time() - start_time) < timeout:
                try:
                    sweep_status = self._query_command("SWEEP_QUERY")
                    if sweep_status:
                        status_code = int(sweep_status.strip())
                        if status_code == 0:  # STOP - sweep finished
                            elapsed = time() - start_time
                            self.logger.debug(f"Sweep completed in {elapsed:.2f}s (status: STOP)")
                            return True
                        elif status_code == 1:  # SINGLE - still running
                            sleep(poll_interval)
                            continue
                        else:
                            # Unexpected status (2=REPEAT, 3=AUTO, etc.), wait a bit and check again
                            self.logger.debug(f"Sweep status: {status_code}, waiting...")
                            sleep(poll_interval)
                            continue
                    else:
                        # No response, wait and retry
                        sleep(poll_interval)
                        continue
                except (ValueError, Exception) as e:
                    self.logger.debug(f"Error polling sweep status: {e}")
                    sleep(poll_interval)
                    continue
            
            # Timeout reached
            elapsed = time() - start_time
            self.logger.warning(f"Sweep did not complete within {timeout}s timeout (waited {elapsed:.2f}s)")
            return False
        else:
            # Repeat mode - can't use SWEEP? (always returns 2)
            # Use timeout-based wait
            sleep(min(timeout, 0.5))
            return True
    
    def set_simulation_helper(self, helper):
        """Set simulation helper for realistic profiling"""
        self._sim_helper = helper
    
    def set_simulation_temperature(self, temperature: float):
        """Set current temperature for simulation"""
        self._sim_temperature = temperature
    
    def set_simulation_direction(self, direction: str):
        """Set sweep direction for simulation"""
        self._sim_direction = direction
        if self._sim_helper:
            self._sim_helper.set_direction(direction)
    
    @property
    def device(self):
        """
        Compatibility property - returns self for backward compatibility
        Allows code like controller.device.set_center_wavelength() to work
        """
        return self if self.connected else None
    
    # Compatibility: Make instrument accessible for direct GPIB access
    # Some code accesses controller.device.instrument.write() directly
    @property
    def instrument(self):
        """Return the PyVISA instrument object for direct access"""
        return self._instrument if self.connected else None
    
    @instrument.setter
    def instrument(self, value):
        """Set the PyVISA instrument object"""
        self._instrument = value
