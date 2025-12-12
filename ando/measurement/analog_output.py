"""
Analog Output Function for Ando AQ6317B
Implements ANALOG OUT and SMPL TRG OUT terminal functionality
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple
import logging
import time
from threading import Thread, Event


class AnalogOutputController:
    """Controller for analog output functions"""
    
    def __init__(self, instrument_controller):
        """
        Initialize analog output controller
        
        Args:
            instrument_controller: Reference to the main instrument controller
        """
        self.instrument = instrument_controller
        self.logger = logging.getLogger(__name__)
        
        # Analog output settings
        self.analog_output_enabled = False
        self.trigger_output_enabled = False
        self.output_scale = 1.0  # Scaling factor for analog output
        self.trigger_pulse_width = 15e-6  # 15 microseconds
        self.output_impedance = 1000  # 1 kΩ load impedance
        
        # Output data
        self.current_wavelength = 0.0
        self.current_power = 0.0
        self.measurement_points = []
        
        # Threading for continuous output
        self.output_thread = None
        self.stop_event = Event()
        self.output_running = False
        
        # Output specifications
        self.analog_specs = {
            "voltage_range": (0, 5),  # 0 to 5 V
            "load_impedance": 1000,  # 1 kΩ or more
            "resolution": 12,  # 12-bit resolution
            "update_rate": 1000  # Hz
        }
        
        self.trigger_specs = {
            "logic_level": "TTL",
            "polarity": "negative",
            "pulse_width_us": 15,
            "impedance": 50  # Ω
        }
    
    def enable_analog_output(self, enable: bool = True):
        """
        Enable or disable analog output
        
        Args:
            enable: Enable analog output
        """
        self.analog_output_enabled = enable
        
        if enable:
            self.logger.info("Analog output enabled")
            self._start_output_thread()
        else:
            self.logger.info("Analog output disabled")
            self._stop_output_thread()
        
        return {
            "analog_output_enabled": self.analog_output_enabled,
            "specifications": self.analog_specs,
            "description": "Real-time analog output of measuring level (0-5V)"
        }
    
    def enable_trigger_output(self, enable: bool = True):
        """
        Enable or disable trigger output
        
        Args:
            enable: Enable trigger output
        """
        self.trigger_output_enabled = enable
        
        if enable:
            self.logger.info("Trigger output enabled")
        else:
            self.logger.info("Trigger output disabled")
        
        return {
            "trigger_output_enabled": self.trigger_output_enabled,
            "specifications": self.trigger_specs,
            "description": "Trigger pulses synchronized with measurement timing"
        }
    
    def set_output_scale(self, scale: float):
        """
        Set output scaling factor
        
        Args:
            scale: Scaling factor (0.1 to 10.0)
        """
        self.output_scale = max(0.1, min(10.0, scale))
        self.logger.info(f"Output scale set to {self.output_scale}")
        
        return {
            "output_scale": self.output_scale,
            "description": f"Analog output scaling factor: {self.output_scale}"
        }
    
    def update_measurement_data(self, wavelength: float, power: float):
        """
        Update current measurement data for analog output
        
        Args:
            wavelength: Current wavelength (nm)
            power: Current power level (dBm)
        """
        self.current_wavelength = wavelength
        self.current_power = power
        
        # Store measurement point
        self.measurement_points.append({
            "wavelength": wavelength,
            "power": power,
            "timestamp": time.time()
        })
        
        # Keep only recent measurements (last 1000 points)
        if len(self.measurement_points) > 1000:
            self.measurement_points = self.measurement_points[-1000:]
    
    def get_analog_output_voltage(self) -> float:
        """
        Calculate analog output voltage from current power level
        
        Returns:
            Analog output voltage (0-5V)
        """
        if not self.analog_output_enabled:
            return 0.0
        
        # Convert power level to voltage
        # Linear mapping from power range to 0-5V
        power_range = 60.0  # dB range (e.g., -70 to -10 dBm)
        min_power = -70.0  # dBm
        
        # Normalize power to 0-1 range
        normalized_power = (self.current_power - min_power) / power_range
        normalized_power = max(0.0, min(1.0, normalized_power))  # Clamp to 0-1
        
        # Convert to voltage (0-5V)
        voltage = normalized_power * 5.0 * self.output_scale
        
        return voltage
    
    def generate_trigger_pulse(self) -> Dict[str, Any]:
        """
        Generate trigger pulse for current measurement point
        
        Returns:
            Dictionary containing trigger pulse information
        """
        if not self.trigger_output_enabled:
            return {"trigger_generated": False}
        
        trigger_info = {
            "trigger_generated": True,
            "timestamp": time.time(),
            "wavelength": self.current_wavelength,
            "power": self.current_power,
            "pulse_width_us": self.trigger_specs["pulse_width_us"],
            "logic_level": self.trigger_specs["logic_level"],
            "polarity": self.trigger_specs["polarity"]
        }
        
        self.logger.debug(f"Trigger pulse generated at {self.current_wavelength} nm")
        return trigger_info
    
    def _start_output_thread(self):
        """Start the analog output thread"""
        if self.output_thread is None or not self.output_thread.is_alive():
            self.stop_event.clear()
            self.output_running = True
            self.output_thread = Thread(target=self._output_loop, daemon=True)
            self.output_thread.start()
            self.logger.info("Analog output thread started")
    
    def _stop_output_thread(self):
        """Stop the analog output thread"""
        if self.output_thread and self.output_thread.is_alive():
            self.stop_event.set()
            self.output_running = False
            self.output_thread.join(timeout=1.0)
            self.logger.info("Analog output thread stopped")
    
    def _output_loop(self):
        """Main output loop for continuous analog output"""
        update_interval = 1.0 / self.analog_specs["update_rate"]
        
        while not self.stop_event.is_set():
            try:
                if self.analog_output_enabled:
                    # Calculate and output analog voltage
                    voltage = self.get_analog_output_voltage()
                    self._output_analog_voltage(voltage)
                
                if self.trigger_output_enabled:
                    # Generate trigger pulse if needed
                    self.generate_trigger_pulse()
                
                time.sleep(update_interval)
                
            except Exception as e:
                self.logger.error(f"Error in output loop: {e}")
                break
        
        self.output_running = False
    
    def _output_analog_voltage(self, voltage: float):
        """
        Output analog voltage (simulation)
        
        Args:
            voltage: Voltage to output (0-5V)
        """
        # In real implementation, this would interface with hardware
        # For simulation, we just log the voltage
        self.logger.debug(f"Analog output: {voltage:.3f}V (Power: {self.current_power:.2f} dBm)")
    
    def get_output_status(self) -> Dict[str, Any]:
        """Get current analog output status"""
        return {
            "analog_output": {
                "enabled": self.analog_output_enabled,
                "running": self.output_running,
                "current_voltage": self.get_analog_output_voltage(),
                "current_power_dbm": self.current_power,
                "current_wavelength_nm": self.current_wavelength,
                "output_scale": self.output_scale
            },
            "trigger_output": {
                "enabled": self.trigger_output_enabled,
                "pulse_width_us": self.trigger_specs["pulse_width_us"],
                "logic_level": self.trigger_specs["logic_level"],
                "polarity": self.trigger_specs["polarity"]
            },
            "measurement_points": len(self.measurement_points),
            "specifications": {
                "analog": self.analog_specs,
                "trigger": self.trigger_specs
            }
        }
    
    def get_output_data(self, num_points: int = 100) -> Dict[str, Any]:
        """
        Get recent output data
        
        Args:
            num_points: Number of recent points to return
            
        Returns:
            Dictionary containing output data
        """
        recent_points = self.measurement_points[-num_points:] if self.measurement_points else []
        
        if not recent_points:
            return {"data": [], "message": "No measurement data available"}
        
        # Calculate analog voltages for each point
        output_data = []
        for point in recent_points:
            # Temporarily set current values for voltage calculation
            old_wavelength = self.current_wavelength
            old_power = self.current_power
            
            self.current_wavelength = point["wavelength"]
            self.current_power = point["power"]
            
            voltage = self.get_analog_output_voltage()
            
            output_data.append({
                "timestamp": point["timestamp"],
                "wavelength_nm": point["wavelength"],
                "power_dbm": point["power"],
                "analog_voltage_v": voltage
            })
            
            # Restore values
            self.current_wavelength = old_wavelength
            self.current_power = old_power
        
        return {
            "data": output_data,
            "num_points": len(output_data),
            "analog_output_enabled": self.analog_output_enabled,
            "trigger_output_enabled": self.trigger_output_enabled
        }
    
    def reset_output_data(self):
        """Reset all output data"""
        self.measurement_points = []
        self.current_wavelength = 0.0
        self.current_power = 0.0
        self.logger.info("Analog output data reset")
    
    def get_output_parameters(self) -> Dict[str, Any]:
        """Get detailed output parameters and specifications"""
        return {
            "analog_output": {
                "voltage_range_v": self.analog_specs["voltage_range"],
                "load_impedance_ohm": self.analog_specs["load_impedance"],
                "resolution_bits": self.analog_specs["resolution"],
                "update_rate_hz": self.analog_specs["update_rate"],
                "description": "Real-time analog output proportional to measuring level"
            },
            "trigger_output": {
                "logic_level": self.trigger_specs["logic_level"],
                "polarity": self.trigger_specs["polarity"],
                "pulse_width_us": self.trigger_specs["pulse_width_us"],
                "impedance_ohm": self.trigger_specs["impedance"],
                "description": "TTL-level trigger pulses synchronized with measurement timing"
            },
            "requirements": {
                "cw_light_measurement": "Required for proper analog output",
                "sensitivity_setting": "NORM RANGE HOLD",
                "averaging_times": "Affects trigger pulse generation",
                "description": "Analog output requires specific measurement settings"
            }
        }




