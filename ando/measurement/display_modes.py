"""
Display Modes for Ando AQ6317B
Implements absolute power vs power density display modes
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple
from enum import Enum
import logging


class DisplayMode(Enum):
    """Display mode types"""
    ABSOLUTE_POWER = "ABSOLUTE_POWER"
    POWER_DENSITY = "POWER_DENSITY"
    ABSOLUTE_AND_RELATIVE = "ABSOLUTE_AND_RELATIVE"
    RELATIVE = "RELATIVE"
    DRIFT = "DRIFT"


class PowerUnit(Enum):
    """Power units for absolute display"""
    DBM = "dBm"
    MW = "mW"
    UW = "μW"
    NW = "nW"
    PW = "pW"


class PowerDensityUnit(Enum):
    """Power density units"""
    DBM_NM = "dBm/nm"
    MW_NM = "mW/nm"
    UW_NM = "μW/nm"
    NW_NM = "nW/nm"
    PW_NM = "pW/nm"


class DisplayModeController:
    """Controller for display mode functions"""
    
    def __init__(self, instrument_controller):
        """
        Initialize display mode controller
        
        Args:
            instrument_controller: Reference to the main instrument controller
        """
        self.instrument = instrument_controller
        self.logger = logging.getLogger(__name__)
        
        # Current display settings
        self.current_mode = DisplayMode.ABSOLUTE_POWER
        self.power_unit = PowerUnit.DBM
        self.power_density_unit = PowerDensityUnit.DBM_NM
        self.resolution_nm = 0.1  # Current resolution setting
        
        # Reference data for relative measurements
        self.reference_spectrum = None
        self.reference_table = "ITU-T"  # ITU-T or REF
        self.reference_level_dbm = -20.0
        self.reference_snr_db = 20.0
        
        # Drift measurement data
        self.drift_data = []
        self.max_drift_points = 1000
        
        # Display specifications
        self.specifications = {
            "level_accuracy": "±0.5 dB",
            "measurement_level_range": "-70 to +20 dBm",
            "level_linearity": "±0.1 dB",
            "wavelength_accuracy": "±0.01 nm",
            "resolution_bandwidth": "0.01 to 10 nm"
        }
    
    def set_display_mode(self, mode: DisplayMode):
        """
        Set display mode
        
        Args:
            mode: Display mode enum
        """
        self.current_mode = mode
        self.logger.info(f"Display mode set to {mode.value}")
        
        return {
            "mode": mode.value,
            "description": self._get_mode_description(mode)
        }
    
    def set_power_unit(self, unit: PowerUnit):
        """
        Set power unit for absolute display
        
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
        Set power density unit
        
        Args:
            unit: Power density unit enum
        """
        self.power_density_unit = unit
        self.logger.info(f"Power density unit set to {unit.value}")
        
        return {
            "unit": unit.value,
            "description": f"Power density measurement unit: {unit.value}"
        }
    
    def set_resolution(self, resolution_nm: float):
        """
        Set measurement resolution
        
        Args:
            resolution_nm: Resolution in nanometers
        """
        self.resolution_nm = max(0.01, min(10.0, resolution_nm))
        self.logger.info(f"Resolution set to {self.resolution_nm} nm")
        
        return {
            "resolution_nm": self.resolution_nm,
            "description": f"Measurement resolution: {self.resolution_nm} nm"
        }
    
    def set_reference_spectrum(self, wavelength_data: np.ndarray, power_data: np.ndarray):
        """
        Set reference spectrum for relative measurements
        
        Args:
            wavelength_data: Reference wavelength array
            power_data: Reference power level array
        """
        self.reference_spectrum = (wavelength_data.copy(), power_data.copy())
        self.logger.info(f"Reference spectrum set: {len(wavelength_data)} points")
        
        return {
            "reference_set": True,
            "points": len(wavelength_data),
            "wavelength_range": (wavelength_data[0], wavelength_data[-1])
        }
    
    def set_reference_table(self, table_type: str, level_dbm: float = -20.0, snr_db: float = 20.0):
        """
        Set reference table for relative measurements
        
        Args:
            table_type: "ITU-T" or "REF"
            level_dbm: Reference level in dBm
            snr_db: Reference SNR in dB
        """
        if table_type not in ["ITU-T", "REF"]:
            raise ValueError("Table type must be 'ITU-T' or 'REF'")
        
        self.reference_table = table_type
        self.reference_level_dbm = level_dbm
        self.reference_snr_db = snr_db
        
        self.logger.info(f"Reference table set: {table_type}, level={level_dbm} dBm, SNR={snr_db} dB")
        
        return {
            "table_type": table_type,
            "reference_level_dbm": level_dbm,
            "reference_snr_db": snr_db,
            "description": f"Reference table: {table_type}"
        }
    
    def process_spectrum_data(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """
        Process spectrum data according to current display mode
        
        Args:
            wavelength_data: Wavelength array
            power_data: Power level array (dBm)
            
        Returns:
            Dictionary containing processed data
        """
        if len(wavelength_data) == 0 or len(power_data) == 0:
            return {"error": "No data available for processing"}
        
        if self.current_mode == DisplayMode.ABSOLUTE_POWER:
            return self._process_absolute_power(wavelength_data, power_data)
        elif self.current_mode == DisplayMode.POWER_DENSITY:
            return self._process_power_density(wavelength_data, power_data)
        elif self.current_mode == DisplayMode.ABSOLUTE_AND_RELATIVE:
            return self._process_absolute_and_relative(wavelength_data, power_data)
        elif self.current_mode == DisplayMode.RELATIVE:
            return self._process_relative(wavelength_data, power_data)
        elif self.current_mode == DisplayMode.DRIFT:
            return self._process_drift(wavelength_data, power_data)
        else:
            return {"error": "Invalid display mode"}
    
    def _process_absolute_power(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Process data for absolute power display"""
        # Convert to requested power unit
        power_converted = self._convert_power_units(power_data, PowerUnit.DBM, self.power_unit)
        
        # Calculate absolute power measurements
        total_power = self._calculate_total_power(wavelength_data, power_data)
        
        return {
            "display_mode": "ABSOLUTE_POWER",
            "wavelength_data": wavelength_data.tolist(),
            "power_data": power_converted.tolist(),
            "power_unit": self.power_unit.value,
            "total_power": total_power,
            "peak_power": {
                "value": float(np.max(power_converted)),
                "wavelength_nm": float(wavelength_data[np.argmax(power_data)]),
                "unit": self.power_unit.value
            },
            "wavelength_range": {
                "start_nm": float(wavelength_data[0]),
                "end_nm": float(wavelength_data[-1]),
                "span_nm": float(wavelength_data[-1] - wavelength_data[0])
            },
            "resolution_nm": self.resolution_nm,
            "description": "Absolute power measurement (suitable for narrow spectrum sources)"
        }
    
    def _process_power_density(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Process data for power density display"""
        # Convert to power density (power per 1 nm)
        power_density = self._calculate_power_density(wavelength_data, power_data)
        
        # Convert to requested power density unit
        power_density_converted = self._convert_power_density_units(
            power_density, PowerDensityUnit.DBM_NM, self.power_density_unit)
        
        return {
            "display_mode": "POWER_DENSITY",
            "wavelength_data": wavelength_data.tolist(),
            "power_density_data": power_density_converted.tolist(),
            "power_density_unit": self.power_density_unit.value,
            "peak_density": {
                "value": float(np.max(power_density_converted)),
                "wavelength_nm": float(wavelength_data[np.argmax(power_density)]),
                "unit": self.power_density_unit.value
            },
            "average_density": float(np.mean(power_density_converted)),
            "wavelength_range": {
                "start_nm": float(wavelength_data[0]),
                "end_nm": float(wavelength_data[-1]),
                "span_nm": float(wavelength_data[-1] - wavelength_data[0])
            },
            "resolution_nm": self.resolution_nm,
            "description": "Power density measurement (suitable for wide spectrum sources)"
        }
    
    def _process_absolute_and_relative(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Process data for both absolute and relative display"""
        # Get absolute power data
        absolute_data = self._process_absolute_power(wavelength_data, power_data)
        
        # Get relative data
        relative_data = self._process_relative(wavelength_data, power_data)
        
        return {
            "display_mode": "ABSOLUTE_AND_RELATIVE",
            "absolute": absolute_data,
            "relative": relative_data,
            "description": "Combined absolute and relative power measurements"
        }
    
    def _process_relative(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Process data for relative display"""
        if self.reference_spectrum is None:
            return {"error": "Reference spectrum not set for relative measurements"}
        
        ref_wl, ref_power = self.reference_spectrum
        
        # Interpolate reference data to match current wavelength grid
        ref_power_interp = np.interp(wavelength_data, ref_wl, ref_power)
        
        # Calculate relative values
        relative_power = power_data - ref_power_interp
        relative_snr = self._calculate_relative_snr(power_data, ref_power_interp)
        
        return {
            "display_mode": "RELATIVE",
            "wavelength_data": wavelength_data.tolist(),
            "relative_power_db": relative_power.tolist(),
            "relative_snr_db": relative_snr.tolist(),
            "reference_table": self.reference_table,
            "reference_level_dbm": self.reference_level_dbm,
            "reference_snr_db": self.reference_snr_db,
            "peak_relative_power_db": float(np.max(relative_power)),
            "peak_relative_snr_db": float(np.max(relative_snr)),
            "description": "Relative power measurements with reference data"
        }
    
    def _process_drift(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Process data for drift measurement"""
        # Store current measurement
        current_measurement = {
            "timestamp": np.datetime64('now'),
            "wavelength_data": wavelength_data.copy(),
            "power_data": power_data.copy()
        }
        
        self.drift_data.append(current_measurement)
        
        # Keep only recent measurements
        if len(self.drift_data) > self.max_drift_points:
            self.drift_data = self.drift_data[-self.max_drift_points:]
        
        if len(self.drift_data) < 2:
            return {
                "display_mode": "DRIFT",
                "drift_data": [],
                "message": "Insufficient data for drift analysis"
            }
        
        # Calculate drift statistics
        drift_stats = self._calculate_drift_statistics()
        
        return {
            "display_mode": "DRIFT",
            "drift_data": drift_stats,
            "measurement_count": len(self.drift_data),
            "description": "Wavelength and power drift measurements over time"
        }
    
    def _convert_power_units(self, power_dbm: np.ndarray, from_unit: PowerUnit, to_unit: PowerUnit) -> np.ndarray:
        """Convert power units"""
        if from_unit == to_unit:
            return power_dbm
        
        # Convert to mW first
        if from_unit == PowerUnit.DBM:
            power_mw = 10**(power_dbm / 10)
        elif from_unit == PowerUnit.MW:
            power_mw = power_dbm
        elif from_unit == PowerUnit.UW:
            power_mw = power_dbm / 1000
        elif from_unit == PowerUnit.NW:
            power_mw = power_dbm / 1e6
        elif from_unit == PowerUnit.PW:
            power_mw = power_dbm / 1e9
        else:
            power_mw = power_dbm
        
        # Convert to target unit
        if to_unit == PowerUnit.DBM:
            return 10 * np.log10(power_mw)
        elif to_unit == PowerUnit.MW:
            return power_mw
        elif to_unit == PowerUnit.UW:
            return power_mw * 1000
        elif to_unit == PowerUnit.NW:
            return power_mw * 1e6
        elif to_unit == PowerUnit.PW:
            return power_mw * 1e9
        else:
            return power_mw
    
    def _convert_power_density_units(self, power_density_dbm_nm: np.ndarray, 
                                   from_unit: PowerDensityUnit, to_unit: PowerDensityUnit) -> np.ndarray:
        """Convert power density units"""
        if from_unit == to_unit:
            return power_density_dbm_nm
        
        # Convert to mW/nm first
        if from_unit == PowerDensityUnit.DBM_NM:
            power_density_mw_nm = 10**(power_density_dbm_nm / 10)
        elif from_unit == PowerDensityUnit.MW_NM:
            power_density_mw_nm = power_density_dbm_nm
        elif from_unit == PowerDensityUnit.UW_NM:
            power_density_mw_nm = power_density_dbm_nm / 1000
        elif from_unit == PowerDensityUnit.NW_NM:
            power_density_mw_nm = power_density_dbm_nm / 1e6
        elif from_unit == PowerDensityUnit.PW_NM:
            power_density_mw_nm = power_density_dbm_nm / 1e9
        else:
            power_density_mw_nm = power_density_dbm_nm
        
        # Convert to target unit
        if to_unit == PowerDensityUnit.DBM_NM:
            return 10 * np.log10(power_density_mw_nm)
        elif to_unit == PowerDensityUnit.MW_NM:
            return power_density_mw_nm
        elif to_unit == PowerDensityUnit.UW_NM:
            return power_density_mw_nm * 1000
        elif to_unit == PowerDensityUnit.NW_NM:
            return power_density_mw_nm * 1e6
        elif to_unit == PowerDensityUnit.PW_NM:
            return power_density_mw_nm * 1e9
        else:
            return power_density_mw_nm
    
    def _calculate_total_power(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> Dict[str, float]:
        """Calculate total power by integration"""
        # Convert to linear scale
        power_linear = 10**(power_data / 10)  # mW
        
        # Integrate over wavelength
        if len(wavelength_data) > 1:
            total_power_mw = np.trapz(power_linear, wavelength_data)
        else:
            total_power_mw = power_linear[0] * 1.0
        
        total_power_dbm = 10 * np.log10(total_power_mw)
        
        return {
            "total_power_dbm": total_power_dbm,
            "total_power_mw": total_power_mw,
            "total_power_w": total_power_mw / 1000
        }
    
    def _calculate_power_density(self, wavelength_data: np.ndarray, power_data: np.ndarray) -> np.ndarray:
        """Calculate power density (power per 1 nm)"""
        # Convert to linear scale
        power_linear = 10**(power_data / 10)  # mW
        
        # Calculate power density
        if len(wavelength_data) > 1:
            wavelength_step = wavelength_data[1] - wavelength_data[0]
            power_density = power_linear / wavelength_step
        else:
            power_density = power_linear / 1.0
        
        # Convert back to dBm/nm
        return 10 * np.log10(power_density)
    
    def _calculate_relative_snr(self, power_data: np.ndarray, ref_power_data: np.ndarray) -> np.ndarray:
        """Calculate relative SNR"""
        # Simplified SNR calculation
        noise_floor = np.min(power_data) - 10  # Assume 10 dB above noise floor
        ref_noise_floor = np.min(ref_power_data) - 10
        
        snr = power_data - noise_floor
        ref_snr = ref_power_data - ref_noise_floor
        
        return snr - ref_snr
    
    def _calculate_drift_statistics(self) -> Dict[str, Any]:
        """Calculate drift statistics from stored measurements"""
        if len(self.drift_data) < 2:
            return {}
        
        # Extract wavelength and power data
        wavelengths = [meas["wavelength_data"] for meas in self.drift_data]
        powers = [meas["power_data"] for meas in self.drift_data]
        
        # Calculate drift for each wavelength point
        drift_stats = {
            "wavelength_drift_nm": [],
            "power_drift_db": [],
            "max_wavelength_drift_nm": 0.0,
            "max_power_drift_db": 0.0,
            "measurement_count": len(self.drift_data)
        }
        
        # Calculate drift for each measurement point
        for i in range(len(wavelengths[0])):
            wl_values = [wl[i] for wl in wavelengths]
            power_values = [p[i] for p in powers]
            
            wl_drift = np.max(wl_values) - np.min(wl_values)
            power_drift = np.max(power_values) - np.min(power_values)
            
            drift_stats["wavelength_drift_nm"].append(wl_drift)
            drift_stats["power_drift_db"].append(power_drift)
            
            drift_stats["max_wavelength_drift_nm"] = max(drift_stats["max_wavelength_drift_nm"], wl_drift)
            drift_stats["max_power_drift_db"] = max(drift_stats["max_power_drift_db"], power_drift)
        
        return drift_stats
    
    def _get_mode_description(self, mode: DisplayMode) -> str:
        """Get description for display mode"""
        descriptions = {
            DisplayMode.ABSOLUTE_POWER: "Absolute power measurement (suitable for narrow spectrum sources)",
            DisplayMode.POWER_DENSITY: "Power density measurement (suitable for wide spectrum sources)",
            DisplayMode.ABSOLUTE_AND_RELATIVE: "Combined absolute and relative power measurements",
            DisplayMode.RELATIVE: "Relative power measurements with reference data",
            DisplayMode.DRIFT: "Wavelength and power drift measurements over time"
        }
        return descriptions.get(mode, "Unknown display mode")
    
    def get_display_status(self) -> Dict[str, Any]:
        """Get current display mode status"""
        return {
            "current_mode": self.current_mode.value,
            "power_unit": self.power_unit.value,
            "power_density_unit": self.power_density_unit.value,
            "resolution_nm": self.resolution_nm,
            "reference_spectrum_set": self.reference_spectrum is not None,
            "reference_table": self.reference_table,
            "drift_measurements": len(self.drift_data),
            "specifications": self.specifications
        }
    
    def get_display_parameters(self) -> Dict[str, Any]:
        """Get detailed display parameters"""
        return {
            "available_modes": [mode.value for mode in DisplayMode],
            "power_units": [unit.value for unit in PowerUnit],
            "power_density_units": [unit.value for unit in PowerDensityUnit],
            "resolution_range_nm": (0.01, 10.0),
            "specifications": self.specifications,
            "description": "Display mode functions with absolute power and power density options"
        }






