"""
Pulse Light Measuring Functions for Ando AQ6317B
Implements LPF mode, Peak hold mode, and External trigger mode
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple
from enum import Enum
import logging


class PulseMeasurementMode(Enum):
    """Pulse measurement modes"""
    LPF = "LPF"
    PEAK_HOLD = "PEAK_HOLD"
    EXTERNAL_TRIGGER = "EXTERNAL_TRIGGER"


class PulseMeasurementController:
    """Controller for pulse light measurement functions"""
    
    def __init__(self, instrument_controller):
        """
        Initialize pulse measurement controller
        
        Args:
            instrument_controller: Reference to the main instrument controller
        """
        self.instrument = instrument_controller
        self.logger = logging.getLogger(__name__)
        
        # Current measurement settings
        self.current_mode = PulseMeasurementMode.LPF
        self.hold_time = 1.0  # seconds
        self.averaging_times = 1
        self.threshold = 0.0  # dB
        
        # Measurement data
        self.peak_data = []
        self.averaged_data = []
        self.trigger_data = []
    
    def set_lpf_mode(self, averaging_times: int = 1):
        """
        Set LPF (Low Pass Filter) mode for pulse measurement
        
        Args:
            averaging_times: Number of averaging times (1-1000)
        """
        self.current_mode = PulseMeasurementMode.LPF
        self.averaging_times = max(1, min(1000, averaging_times))
        
        # Calculate measurable lowest frequency
        # Formula: 5/√n kHz where n is averaging times
        min_frequency = 5.0 / np.sqrt(self.averaging_times)
        
        self.logger.info(f"LPF mode set: averaging_times={self.averaging_times}, "
                        f"min_frequency={min_frequency:.2f} kHz")
        
        return {
            "mode": "LPF",
            "averaging_times": self.averaging_times,
            "min_frequency_khz": min_frequency,
            "description": "Pulse light averaged by low-pass filter. Mean level measurement."
        }
    
    def set_peak_hold_mode(self, hold_time: float = 1.0):
        """
        Set Peak Hold mode for pulse measurement
        
        Args:
            hold_time: Hold time in seconds (0.1-3600)
        """
        self.current_mode = PulseMeasurementMode.PEAK_HOLD
        self.hold_time = max(0.1, min(3600.0, hold_time))
        
        # Calculate measurable parameters
        min_frequency = 0.1  # Hz (10 second cycle)
        min_pulse_width = 30e-6  # 30 microseconds
        
        self.logger.info(f"Peak hold mode set: hold_time={self.hold_time}s, "
                        f"min_frequency={min_frequency}Hz, min_pulse_width={min_pulse_width*1e6}μs")
        
        return {
            "mode": "PEAK_HOLD",
            "hold_time": self.hold_time,
            "min_frequency_hz": min_frequency,
            "min_pulse_width_us": min_pulse_width * 1e6,
            "description": "Peak level measurement of pulse light"
        }
    
    def set_external_trigger_mode(self, threshold: float = 0.0):
        """
        Set External Trigger mode for pulse measurement
        
        Args:
            threshold: Trigger threshold in dB
        """
        self.current_mode = PulseMeasurementMode.EXTERNAL_TRIGGER
        self.threshold = threshold
        
        # External trigger specifications
        max_response_freq = 5000  # Hz
        delay_time = 25e-6  # 25 microseconds
        
        self.logger.info(f"External trigger mode set: threshold={threshold}dB, "
                        f"max_response_freq={max_response_freq}Hz, delay_time={delay_time*1e6}μs")
        
        return {
            "mode": "EXTERNAL_TRIGGER",
            "threshold": self.threshold,
            "max_response_freq_hz": max_response_freq,
            "delay_time_us": delay_time * 1e6,
            "description": "Measurement synchronized with external trigger signal"
        }
    
    def measure_pulse_light(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """
        Perform pulse light measurement based on current mode
        
        Args:
            wavelength_data: Wavelength array
            power_data: Power level array
            
        Returns:
            Dictionary containing measurement results
        """
        if len(wavelength_data) == 0 or len(power_data) == 0:
            return {"error": "No data available for measurement"}
        
        if self.current_mode == PulseMeasurementMode.LPF:
            return self._measure_lpf_mode(wavelength_data, power_data)
        elif self.current_mode == PulseMeasurementMode.PEAK_HOLD:
            return self._measure_peak_hold_mode(wavelength_data, power_data)
        elif self.current_mode == PulseMeasurementMode.EXTERNAL_TRIGGER:
            return self._measure_external_trigger_mode(wavelength_data, power_data)
        else:
            return {"error": "Invalid measurement mode"}
    
    def _measure_lpf_mode(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Measure using LPF mode"""
        # Simulate low-pass filtering by averaging
        if len(self.averaged_data) == 0:
            self.averaged_data = power_data.copy()
        else:
            # Running average
            alpha = 1.0 / self.averaging_times
            self.averaged_data = (1 - alpha) * self.averaged_data + alpha * power_data
        
        # Calculate mean level
        mean_level = np.mean(self.averaged_data)
        peak_level = np.max(self.averaged_data)
        
        # Estimate duty cycle (simplified)
        threshold_level = mean_level + (peak_level - mean_level) * 0.5
        duty_cycle = np.sum(power_data > threshold_level) / len(power_data)
        
        return {
            "mode": "LPF",
            "mean_level_dbm": mean_level,
            "peak_level_dbm": peak_level,
            "duty_cycle": duty_cycle,
            "averaging_times": self.averaging_times,
            "wavelength_nm": wavelength_data[np.argmax(self.averaged_data)],
            "measurement_type": "Mean level of pulse light"
        }
    
    def _measure_peak_hold_mode(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Measure using Peak Hold mode"""
        # Update peak data
        if len(self.peak_data) == 0:
            self.peak_data = power_data.copy()
        else:
            self.peak_data = np.maximum(self.peak_data, power_data)
        
        # Find peak values
        peak_idx = np.argmax(self.peak_data)
        peak_level = self.peak_data[peak_idx]
        peak_wavelength = wavelength_data[peak_idx]
        
        # Calculate pulse characteristics
        threshold_level = peak_level - 3.0  # 3dB down
        pulse_indices = np.where(self.peak_data > threshold_level)[0]
        
        if len(pulse_indices) > 0:
            pulse_width_nm = wavelength_data[pulse_indices[-1]] - wavelength_data[pulse_indices[0]]
        else:
            pulse_width_nm = 0.0
        
        return {
            "mode": "PEAK_HOLD",
            "peak_level_dbm": peak_level,
            "peak_wavelength_nm": peak_wavelength,
            "pulse_width_nm": pulse_width_nm,
            "hold_time": self.hold_time,
            "measurement_type": "Peak level of pulse light"
        }
    
    def _measure_external_trigger_mode(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Measure using External Trigger mode"""
        # Simulate external trigger detection
        trigger_indices = []
        threshold_level = np.max(power_data) + self.threshold
        
        # Find trigger points (simplified simulation)
        for i in range(1, len(power_data)):
            if power_data[i] > threshold_level and power_data[i-1] <= threshold_level:
                trigger_indices.append(i)
        
        # Store trigger data
        if trigger_indices:
            self.trigger_data = power_data[trigger_indices]
            trigger_wavelengths = wavelength_data[trigger_indices]
        else:
            self.trigger_data = np.array([])
            trigger_wavelengths = np.array([])
        
        return {
            "mode": "EXTERNAL_TRIGGER",
            "trigger_count": len(trigger_indices),
            "trigger_levels_dbm": self.trigger_data.tolist(),
            "trigger_wavelengths_nm": trigger_wavelengths.tolist(),
            "threshold_dbm": threshold_level,
            "max_response_freq_hz": 5000,
            "measurement_type": "Triggered measurement"
        }
    
    def get_measurement_status(self) -> Dict[str, Any]:
        """Get current measurement status and capabilities"""
        return {
            "current_mode": self.current_mode.value,
            "averaging_times": self.averaging_times,
            "hold_time": self.hold_time,
            "threshold": self.threshold,
            "data_points": {
                "peak_data": len(self.peak_data),
                "averaged_data": len(self.averaged_data),
                "trigger_data": len(self.trigger_data)
            }
        }
    
    def reset_measurement(self):
        """Reset all measurement data"""
        self.peak_data = []
        self.averaged_data = []
        self.trigger_data = []
        self.logger.info("Pulse measurement data reset")
    
    def get_measurement_parameters(self) -> Dict[str, Any]:
        """Get detailed measurement parameters for current mode"""
        if self.current_mode == PulseMeasurementMode.LPF:
            return {
                "mode": "LPF",
                "parameters": {
                    "averaging_times": self.averaging_times,
                    "min_frequency_khz": 5.0 / np.sqrt(self.averaging_times),
                    "max_frequency_khz": float('inf'),
                    "measurable_cycle_us": 200.0,  # 5 kHz = 200 μs cycle
                    "description": "Pulse light averaged by low-pass filter"
                }
            }
        elif self.current_mode == PulseMeasurementMode.PEAK_HOLD:
            return {
                "mode": "PEAK_HOLD",
                "parameters": {
                    "hold_time_s": self.hold_time,
                    "min_frequency_hz": 0.1,
                    "max_frequency_hz": 10000,
                    "min_pulse_width_us": 30.0,
                    "max_pulse_width_us": 100.0,
                    "description": "Peak level measurement of pulse light"
                }
            }
        elif self.current_mode == PulseMeasurementMode.EXTERNAL_TRIGGER:
            return {
                "mode": "EXTERNAL_TRIGGER",
                "parameters": {
                    "threshold_dbm": self.threshold,
                    "max_response_freq_hz": 5000,
                    "delay_time_us": 25.0,
                    "trigger_type": "TTL negative logic",
                    "description": "External trigger synchronized measurement"
                }
            }
        else:
            return {"error": "Invalid measurement mode"}






