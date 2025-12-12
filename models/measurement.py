"""
Measurement data models
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import numpy as np


@dataclass
class MeasurementPoint:
    """Single measurement data point"""
    temperature: float
    fwhm: float
    smsr: Optional[float] = None
    peak_wavelength: Optional[float] = None
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for database storage"""
        return {
            'temperature': self.temperature,
            'fwhm': self.fwhm,
            'smsr': self.smsr,
            'peak_wavelength': self.peak_wavelength,
            'timestamp': self.timestamp.isoformat()
        }


@dataclass
class PassFailCriteria:
    """Pass/fail criteria for test evaluation"""
    fwhm_lower_limit: float = 0.0
    fwhm_upper_limit: float = 0.0
    fwhm_enable: bool = False
    smsr_lower_limit: float = 0.0
    smsr_upper_limit: float = 0.0
    smsr_enable: bool = False
    delta_wl_per_deg_c_lower_limit: float = 0.0
    delta_wl_per_deg_c_upper_limit: float = 0.0
    delta_wl_per_deg_c_enable: bool = False
    
    def evaluate(self, measurements: List[MeasurementPoint]) -> tuple[bool, List[str]]:
        """
        Evaluate pass/fail criteria
        
        Args:
            measurements: List of measurement points
        
        Returns:
            (passed, list of failure reasons)
        """
        failures = []
        passed = True
        
        if not measurements:
            return False, ["No measurements taken"]
        
        # Evaluate FWHM limits
        if self.fwhm_enable:
            for i, m in enumerate(measurements):
                if m.fwhm < self.fwhm_lower_limit or m.fwhm > self.fwhm_upper_limit:
                    failures.append(f"FWHM out of range at {m.temperature}°C: {m.fwhm:.3f} nm (limits: {self.fwhm_lower_limit:.3f}-{self.fwhm_upper_limit:.3f} nm)")
                    passed = False
        
        # Evaluate SMSR limits
        if self.smsr_enable:
            for i, m in enumerate(measurements):
                if m.smsr is not None:
                    if m.smsr < self.smsr_lower_limit or m.smsr > self.smsr_upper_limit:
                        failures.append(f"SMSR out of range at {m.temperature}°C: {m.smsr:.2f} dB (limits: {self.smsr_lower_limit:.2f}-{self.smsr_upper_limit:.2f} dB)")
                        passed = False
        
        # Evaluate Delta WL per deg C
        if self.delta_wl_per_deg_c_enable and len(measurements) >= 2:
            # Calculate wavelength shift per degree C
            temps = [m.temperature for m in measurements]
            wls = [m.peak_wavelength for m in measurements if m.peak_wavelength is not None]
            
            if len(wls) >= 2:
                # Calculate linear fit
                coeffs = np.polyfit(temps[:len(wls)], wls, 1)
                delta_wl_per_deg_c = coeffs[0]  # Slope
                
                if delta_wl_per_deg_c < self.delta_wl_per_deg_c_lower_limit or \
                   delta_wl_per_deg_c > self.delta_wl_per_deg_c_upper_limit:
                    failures.append(f"Delta WL per deg C out of range: {delta_wl_per_deg_c:.3f} nm/°C (limits: {self.delta_wl_per_deg_c_lower_limit:.3f}-{self.delta_wl_per_deg_c_upper_limit:.3f} nm/°C)")
                    passed = False
        
        return passed, failures


@dataclass
class TestRun:
    """Complete test run data"""
    test_id: Optional[int] = None
    operator_name: str = ""
    laser_sn: str = ""
    pn: str = ""
    vbg_sn: str = ""
    vbg_efficiency: float = 0.0
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    status: str = "RUNNING"  # RUNNING, COMPLETED, ABORTED, ERROR
    pass_fail: Optional[bool] = None
    measurements: List[MeasurementPoint] = field(default_factory=list)
    criteria: Optional[PassFailCriteria] = None
    
    def add_measurement(self, measurement: MeasurementPoint):
        """Add a measurement point"""
        self.measurements.append(measurement)
    
    def finalize(self, criteria: Optional[PassFailCriteria] = None):
        """Finalize test run and evaluate pass/fail"""
        self.end_time = datetime.now()
        
        if criteria is None:
            criteria = self.criteria
        
        if criteria and self.measurements:
            self.pass_fail, _ = criteria.evaluate(self.measurements)
            self.status = "COMPLETED"
        else:
            self.status = "COMPLETED"
    
    def get_temperature_array(self) -> np.ndarray:
        """Get temperature array from measurements"""
        return np.array([m.temperature for m in self.measurements])
    
    def get_fwhm_array(self) -> np.ndarray:
        """Get FWHM array from measurements"""
        return np.array([m.fwhm for m in self.measurements])
    
    def get_smsr_array(self) -> np.ndarray:
        """Get SMSR array from measurements"""
        return np.array([m.smsr if m.smsr is not None else np.nan for m in self.measurements])

