"""
Simulation mode utilities with realistic profiling
"""

import numpy as np
from typing import Dict, Any, List, Optional


class SimulationHelper:
    """Helper class for simulation mode"""
    
    def __init__(self):
        """Initialize simulation helper with state"""
        self.temperature_history: List[float] = []
        self.fwhm_history: List[float] = []
        self.direction: Optional[str] = None  # 'COLD_TO_HOT' or 'HOT_TO_COLD'
        self.base_fwhm: float = 0.3
        self.base_wl: float = 1550.0
        self.temp_coefficient: float = 0.1  # nm/°C
    
    def reset(self):
        """Reset simulation state"""
        self.temperature_history.clear()
        self.fwhm_history.clear()
        self.direction = None
    
    def set_direction(self, direction: str):
        """Set sweep direction"""
        self.direction = direction
    
    def generate_simulated_fwhm(self, temperature: float, base_fwhm: float = None) -> float:
        """
        Generate simulated FWHM value based on temperature with realistic profiling
        
        Args:
            temperature: Temperature in Celsius
            base_fwhm: Base FWHM value (uses instance default if None)
        
        Returns:
            Simulated FWHM in nm
        """
        if base_fwhm is None:
            base_fwhm = self.base_fwhm
        
        # Store temperature for trend analysis
        self.temperature_history.append(temperature)
        
        # Simulate realistic temperature-dependent FWHM
        # Typical behavior: FWHM may increase slightly with temperature
        # Add some hysteresis effect based on direction
        temp_effect = (temperature - 25.0) * 0.001  # Small increase per degree
        
        # Add direction-dependent effect (hysteresis)
        if self.direction == 'HOT_TO_COLD' and len(self.temperature_history) > 1:
            # When cooling down, FWHM might be slightly different
            temp_effect *= 0.95  # Slight reduction when cooling
        
        # Add realistic noise
        noise = np.random.normal(0, 0.008)
        
        # Add some correlation with previous measurements
        if len(self.fwhm_history) > 0:
            # Slight correlation with previous value
            correlation = self.fwhm_history[-1] * 0.1
            fwhm = base_fwhm + temp_effect + noise + correlation
        else:
            fwhm = base_fwhm + temp_effect + noise
        
        fwhm = max(0.15, min(0.6, fwhm))  # Keep in reasonable range
        self.fwhm_history.append(fwhm)
        return fwhm
    
    def generate_simulated_smsr(self, temperature: float, base_smsr: float = 35.0) -> float:
        """
        Generate simulated SMSR value
        
        Args:
            temperature: Temperature in Celsius
            base_smsr: Base SMSR value
        
        Returns:
            Simulated SMSR in dB
        """
        # SMSR may decrease slightly with temperature
        temp_effect = (temperature - 25.0) * -0.05  # Slight decrease per degree
        noise = np.random.normal(0, 0.5)
        smsr = base_smsr + temp_effect + noise
        return max(25.0, min(50.0, smsr))  # Keep in reasonable range
    
    def generate_simulated_peak_wl(self, temperature: float, base_wl: float = None,
                                  temp_coefficient: float = None) -> float:
        """
        Generate simulated peak wavelength
        
        Args:
            temperature: Temperature in Celsius
            base_wl: Base wavelength at 25°C (uses instance default if None)
            temp_coefficient: Wavelength shift per degree C (nm/°C) (uses instance default if None)
        
        Returns:
            Simulated peak wavelength in nm
        """
        if base_wl is None:
            base_wl = self.base_wl
        if temp_coefficient is None:
            temp_coefficient = self.temp_coefficient
        
        temp_shift = (temperature - 25.0) * temp_coefficient
        noise = np.random.normal(0, 0.008)
        wl = base_wl + temp_shift + noise
        return wl
    
    @staticmethod
    def simulate_temperature_stabilization(current_temp: float, target_temp: float,
                                         time_step: float = 0.1) -> float:
        """
        Simulate temperature stabilization
        
        Args:
            current_temp: Current temperature
            target_temp: Target temperature
            time_step: Time step in seconds
        
        Returns:
            New temperature after time step
        """
        # Simple exponential approach model
        tau = 5.0  # Time constant in seconds
        diff = target_temp - current_temp
        new_temp = current_temp + diff * (1 - np.exp(-time_step / tau))
        return new_temp
    
    def generate_profile_data(self, temp_points: List[float], direction: str = 'COLD_TO_HOT') -> List[Dict[str, float]]:
        """
        Generate complete profile data for simulation
        
        Args:
            temp_points: List of temperature points
            direction: 'COLD_TO_HOT' or 'HOT_TO_COLD'
        
        Returns:
            List of measurement dictionaries
        """
        self.reset()
        self.set_direction(direction)
        
        measurements = []
        for temp in temp_points:
            fwhm = self.generate_simulated_fwhm(temp)
            smsr = self.generate_simulated_smsr(temp)
            peak_wl = self.generate_simulated_peak_wl(temp)
            
            measurements.append({
                'temperature': temp,
                'fwhm': fwhm,
                'smsr': smsr,
                'peak_wavelength': peak_wl
            })
        
        return measurements

