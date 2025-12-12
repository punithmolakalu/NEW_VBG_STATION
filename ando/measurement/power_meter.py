"""
Power Meter Function for Ando AQ6317B
Implements wavelength sensitivity compensation and power measurement
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple, List
from enum import Enum
import logging


class PowerUnit(Enum):
    """Power measurement units"""
    DBM = "dBm"
    W = "W"
    MW = "mW"
    UW = "μW"
    NW = "nW"
    PW = "pW"


class PowerDensityUnit(Enum):
    """Power density units"""
    DBM_NM = "dBm/nm"
    W_NM = "W/nm"
    MW_NM = "mW/nm"
    UW_NM = "μW/nm"
    NW_NM = "nW/nm"
    PW_NM = "pW/nm"


class MeasuringRange(Enum):
    """Power meter measuring ranges"""
    FULL = "FULL"  # 600 to 1750 nm
    RANGE_600_1000 = "600-1000"  # 600 to 1000 nm
    RANGE_1000_1750 = "1000-1750"  # 1000 to 1750 nm


class PowerMeterController:
    """Controller for power meter function"""
    
    def __init__(self, instrument_controller):
        """
        Initialize power meter controller
        
        Args:
            instrument_controller: Reference to the main instrument controller
        """
        self.instrument = instrument_controller
        self.logger = logging.getLogger(__name__)
        
        # Power meter settings
        self.measuring_range = MeasuringRange.FULL
        self.power_unit = PowerUnit.DBM
        self.power_density_unit = PowerDensityUnit.DBM_NM
        self.display_mode = "absolute"  # "absolute" or "density"
        self.relative_mode = False
        
        # Measurement data
        self.spectrum_data = None
        self.power_measurements = {}
        self.max_min_values = {"max": None, "min": None}
        
        # Wavelength sensitivity compensation data
        self.sensitivity_correction = self._initialize_sensitivity_correction()
    
    def _initialize_sensitivity_correction(self) -> np.ndarray:
        """Initialize wavelength sensitivity correction factors"""
        # Simulate wavelength sensitivity correction curve
        # In real implementation, this would be loaded from calibration data
        wavelengths = np.linspace(600, 1750, 1000)
        
        # Simulate typical OSA sensitivity curve (higher sensitivity at longer wavelengths)
        correction = 1.0 + 0.1 * np.sin(2 * np.pi * wavelengths / 1000) + 0.05 * (wavelengths - 1000) / 1000
        
        return correction
    
    def set_measuring_range(self, range_type: MeasuringRange):
        """
        Set power meter measuring range
        
        Args:
            range_type: Measuring range enum
        """
        self.measuring_range = range_type
        
        if range_type == MeasuringRange.FULL:
            self.wavelength_range = (600, 1750)
        elif range_type == MeasuringRange.RANGE_600_1000:
            self.wavelength_range = (600, 1000)
        elif range_type == MeasuringRange.RANGE_1000_1750:
            self.wavelength_range = (1000, 1750)
        
        self.logger.info(f"Power meter range set to {range_type.value}: {self.wavelength_range[0]}-{self.wavelength_range[1]} nm")
        
        return {
            "range": range_type.value,
            "wavelength_range_nm": self.wavelength_range,
            "description": f"Power measurement range: {self.wavelength_range[0]}-{self.wavelength_range[1]} nm"
        }
    
    def set_power_unit(self, unit: PowerUnit):
        """
        Set power measurement unit
        
        Args:
            unit: Power unit enum
        """
        self.power_unit = unit
        self.logger.info(f"Power unit set to {unit.value}")
        
        return {
            "unit": unit.value,
            "description": f"Power measurement unit: {unit.value}"
        }
    
    def set_power_density_unit(self, unit: PowerDensityUnit):
        """
        Set power density measurement unit
        
        Args:
            unit: Power density unit enum
        """
        self.power_density_unit = unit
        self.logger.info(f"Power density unit set to {unit.value}")
        
        return {
            "unit": unit.value,
            "description": f"Power density measurement unit: {unit.value}"
        }
    
    def set_display_mode(self, mode: str):
        """
        Set display mode (absolute power or power density)
        
        Args:
            mode: "absolute" or "density"
        """
        if mode not in ["absolute", "density"]:
            raise ValueError("Display mode must be 'absolute' or 'density'")
        
        self.display_mode = mode
        self.logger.info(f"Display mode set to {mode}")
        
        return {
            "mode": mode,
            "description": f"Display mode: {mode} power"
        }
    
    def toggle_relative_mode(self):
        """Toggle between relative and absolute measurement mode"""
        self.relative_mode = not self.relative_mode
        self.logger.info(f"Relative mode: {self.relative_mode}")
        
        return {
            "relative_mode": self.relative_mode,
            "description": "Relative measurement mode" if self.relative_mode else "Absolute measurement mode"
        }
    
    def reset_max_min_values(self):
        """Reset maximum and minimum values"""
        self.max_min_values = {"max": None, "min": None}
        self.logger.info("Max/Min values reset")
    
    def measure_power(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """
        Perform power measurement with wavelength sensitivity compensation
        
        Args:
            wavelength_data: Wavelength array
            power_data: Power level array (dBm)
            
        Returns:
            Dictionary containing power measurement results
        """
        if len(wavelength_data) == 0 or len(power_data) == 0:
            return {"error": "No data available for measurement"}
        
        # Filter data by measuring range
        range_mask = (wavelength_data >= self.wavelength_range[0]) & (wavelength_data <= self.wavelength_range[1])
        filtered_wavelengths = wavelength_data[range_mask]
        filtered_power = power_data[range_mask]
        
        if len(filtered_wavelengths) == 0:
            return {"error": "No data in measuring range"}
        
        # Apply wavelength sensitivity compensation
        compensated_power = self._apply_sensitivity_compensation(filtered_wavelengths, filtered_power)
        
        # Calculate power measurements
        if self.display_mode == "absolute":
            return self._calculate_absolute_power(filtered_wavelengths, compensated_power)
        else:
            return self._calculate_power_density(filtered_wavelengths, compensated_power)
    
    def _apply_sensitivity_compensation(self, wavelengths: np.ndarray, power_data: np.ndarray) -> np.ndarray:
        """Apply wavelength sensitivity compensation"""
        # Interpolate correction factors for current wavelengths
        correction_factors = np.interp(wavelengths, 
                                     np.linspace(600, 1750, len(self.sensitivity_correction)), 
                                     self.sensitivity_correction)
        
        # Apply correction (in linear scale)
        power_linear = 10**(power_data / 10)  # Convert dBm to mW
        corrected_power_linear = power_linear * correction_factors
        corrected_power_dbm = 10 * np.log10(corrected_power_linear)  # Convert back to dBm
        
        return corrected_power_dbm
    
    def _calculate_absolute_power(self, wavelengths: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Calculate absolute power measurements"""
        # Convert to linear scale for integration
        power_linear = 10**(power_data / 10)  # mW
        
        # Calculate total power by integration
        if len(wavelengths) > 1:
            wavelength_step = wavelengths[1] - wavelengths[0]
            total_power_mw = np.trapz(power_linear, wavelengths)
        else:
            total_power_mw = power_linear[0] * 1.0  # Single point
        
        # Convert to requested unit
        total_power_dbm = 10 * np.log10(total_power_mw)
        total_power_w = total_power_mw / 1000
        
        # Find peak values
        peak_idx = np.argmax(power_data)
        peak_wavelength = wavelengths[peak_idx]
        peak_power_dbm = power_data[peak_idx]
        
        # Update max/min values
        if self.max_min_values["max"] is None or peak_power_dbm > self.max_min_values["max"]:
            self.max_min_values["max"] = peak_power_dbm
        if self.max_min_values["min"] is None or peak_power_dbm < self.max_min_values["min"]:
            self.max_min_values["min"] = peak_power_dbm
        
        # Calculate power variation if in relative mode
        power_variation = None
        if self.relative_mode and len(self.power_measurements) > 0:
            reference_power = self.power_measurements.get("total_power_dbm", 0)
            power_variation = total_power_dbm - reference_power
        
        # Store measurement
        self.power_measurements = {
            "total_power_dbm": total_power_dbm,
            "total_power_mw": total_power_mw,
            "total_power_w": total_power_w,
            "peak_power_dbm": peak_power_dbm,
            "peak_wavelength_nm": peak_wavelength,
            "wavelength_range_nm": (wavelengths[0], wavelengths[-1]),
            "resolution_nm": 2.0,  # Power meter resolution
            "power_variation_dbm": power_variation
        }
        
        return {
            "measurement_type": "absolute_power",
            "total_power": {
                "dBm": total_power_dbm,
                "mW": total_power_mw,
                "W": total_power_w
            },
            "peak_power": {
                "dBm": peak_power_dbm,
                "wavelength_nm": peak_wavelength
            },
            "wavelength_range": {
                "start_nm": wavelengths[0],
                "end_nm": wavelengths[-1],
                "span_nm": wavelengths[-1] - wavelengths[0]
            },
            "resolution_nm": 2.0,
            "max_min_values": self.max_min_values,
            "power_variation_dbm": power_variation,
            "relative_mode": self.relative_mode
        }
    
    def _calculate_power_density(self, wavelengths: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Calculate power density measurements"""
        # Convert to linear scale
        power_linear = 10**(power_data / 10)  # mW
        
        # Calculate power density (power per nm)
        if len(wavelengths) > 1:
            wavelength_step = wavelengths[1] - wavelengths[0]
            power_density_mw_nm = power_linear / wavelength_step
        else:
            power_density_mw_nm = power_linear / 1.0  # Single point
        
        # Convert to dBm/nm
        power_density_dbm_nm = 10 * np.log10(power_density_mw_nm)
        
        # Find peak power density
        peak_idx = np.argmax(power_density_dbm_nm)
        peak_density_dbm_nm = power_density_dbm_nm[peak_idx]
        peak_wavelength = wavelengths[peak_idx]
        
        # Calculate average power density
        avg_density_dbm_nm = np.mean(power_density_dbm_nm)
        
        return {
            "measurement_type": "power_density",
            "power_density": {
                "dBm_nm": power_density_dbm_nm.tolist(),
                "mW_nm": power_density_mw_nm.tolist()
            },
            "peak_density": {
                "dBm_nm": peak_density_dbm_nm,
                "wavelength_nm": peak_wavelength
            },
            "average_density_dbm_nm": avg_density_dbm_nm,
            "wavelength_range": {
                "start_nm": wavelengths[0],
                "end_nm": wavelengths[-1],
                "span_nm": wavelengths[-1] - wavelengths[0]
            },
            "description": "Power density measurement (power per 1 nm bandwidth)"
        }
    
    def get_measurement_status(self) -> Dict[str, Any]:
        """Get current power meter status"""
        return {
            "measuring_range": self.measuring_range.value,
            "wavelength_range_nm": self.wavelength_range,
            "power_unit": self.power_unit.value,
            "power_density_unit": self.power_density_unit.value,
            "display_mode": self.display_mode,
            "relative_mode": self.relative_mode,
            "max_min_values": self.max_min_values,
            "last_measurement": self.power_measurements
        }
    
    def get_measurement_parameters(self) -> Dict[str, Any]:
        """Get detailed measurement parameters"""
        return {
            "measuring_ranges": {
                "FULL": "600-1750 nm",
                "600-1000": "600-1000 nm", 
                "1000-1750": "1000-1750 nm"
            },
            "power_units": [unit.value for unit in PowerUnit],
            "power_density_units": [unit.value for unit in PowerDensityUnit],
            "display_modes": ["absolute", "density"],
            "resolution_nm": 2.0,
            "wavelength_sensitivity_compensation": True,
            "description": "Power meter function with wavelength sensitivity compensation"
        }






