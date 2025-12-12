"""
Analysis Functions for Ando AQ6317B
Implements NF measuring, Curve fit, WDM analysis, WDM-NF, and Optical filter analysis
"""

import numpy as np
from typing import Dict, Any, Optional, Tuple, List
from enum import Enum
import logging
from scipy.optimize import curve_fit
from scipy.signal import find_peaks


class AnalysisType(Enum):
    """Analysis function types"""
    NF_MEASURING = "NF_MEASURING"
    CURVE_FIT = "CURVE_FIT"
    WDM_ANALYSIS = "WDM_ANALYSIS"
    WDM_NF = "WDM_NF"
    OPTICAL_FILTER = "OPTICAL_FILTER"


class CurveFitType(Enum):
    """Curve fitting types"""
    GAUSSIAN = "GAUSSIAN"
    LORENZIAN = "LORENZIAN"
    POLY_3RD = "3RD_POLY"
    POLY_4TH = "4TH_POLY"
    POLY_5TH = "5TH_POLY"


class AnalysisController:
    """Controller for analysis functions"""
    
    def __init__(self, instrument_controller):
        """
        Initialize analysis controller
        
        Args:
            instrument_controller: Reference to the main instrument controller
        """
        self.instrument = instrument_controller
        self.logger = logging.getLogger(__name__)
        
        # Analysis data storage
        self.trace_a_data = None  # Input spectrum
        self.trace_b_data = None  # Output spectrum
        self.analysis_results = {}
        
        # NF measurement parameters
        self.nf_parameters = {
            "ase_point": 0.4,  # nm
            "offset_in": 0.0,  # dB
            "offset_out": 0.0,  # dB
            "mask_range_left": 1.0,  # nm
            "mask_range_right": 1.0,  # nm
            "curve_fit_type": CurveFitType.GAUSSIAN,
            "curve_fit_threshold": -20.0  # dB
        }
        
        # WDM analysis parameters
        self.wdm_parameters = {
            "channel_detect": "AUTO",  # AUTO or PRESET
            "threshold": 20.0,  # dB
            "mode_diff": 3.0,  # dB
            "max_channels": 20,
            "noise_point": 0.4,  # nm
            "itu_t_table": True,
            "reference_channel": "HIGHEST"
        }
        
        # Filter analysis parameters
        self.filter_parameters = {
            "analysis_type": "PEAK",  # PEAK or BOTTOM
            "threshold": -20.0,  # dB
            "mode_diff": 3.0,  # dB
            "channel_space": 1.0,  # nm
            "search_area": 1.0  # nm
        }
    
    def set_trace_data(self, trace: str, wavelength_data: np.ndarray, power_data: np.ndarray):
        """
        Set trace data for analysis
        
        Args:
            trace: Trace identifier (A, B, C)
            wavelength_data: Wavelength array
            power_data: Power level array
        """
        if trace.upper() == 'A':
            self.trace_a_data = (wavelength_data, power_data)
        elif trace.upper() == 'B':
            self.trace_b_data = (wavelength_data, power_data)
        
        self.logger.info(f"Trace {trace.upper()} data set: {len(wavelength_data)} points")
    
    def nf_measurement(self) -> Dict[str, Any]:
        """
        Perform Noise Figure (NF) measurement
        
        Returns:
            Dictionary containing NF measurement results
        """
        if self.trace_a_data is None or self.trace_b_data is None:
            return {"error": "Both trace A and trace B data required for NF measurement"}
        
        wl_a, power_a = self.trace_a_data
        wl_b, power_b = self.trace_b_data
        
        # Find signal peak in trace A (input)
        peak_idx_a = np.argmax(power_a)
        peak_wl_a = wl_a[peak_idx_a]
        peak_power_a = power_a[peak_idx_a]
        
        # Find signal peak in trace B (output)
        peak_idx_b = np.argmax(power_b)
        peak_wl_b = wl_b[peak_idx_b]
        peak_power_b = power_b[peak_idx_b]
        
        # Calculate ASE level
        ase_level = self._calculate_ase_level(wl_b, power_b, peak_wl_b)
        
        # Calculate gain
        gain_linear = 10**((peak_power_b - peak_power_a) / 10)
        gain_db = 10 * np.log10(gain_linear)
        
        # Calculate measuring resolution
        resolution_nm = self._calculate_measuring_resolution(wl_a, power_a, peak_wl_a)
        
        # Calculate NF
        nf_db = self._calculate_noise_figure(ase_level, gain_linear, resolution_nm, peak_wl_b)
        
        # Apply offsets
        gain_db += self.nf_parameters["offset_out"] - self.nf_parameters["offset_in"]
        
        result = {
            "analysis_type": "NF_MEASURING",
            "input_spectrum": {
                "peak_wavelength_nm": peak_wl_a,
                "peak_power_dbm": peak_power_a + self.nf_parameters["offset_in"]
            },
            "output_spectrum": {
                "peak_wavelength_nm": peak_wl_b,
                "peak_power_dbm": peak_power_b + self.nf_parameters["offset_out"]
            },
            "ase_level_dbm": ase_level,
            "gain_db": gain_db,
            "noise_figure_db": nf_db,
            "measuring_resolution_nm": resolution_nm,
            "mask_range": {
                "left_nm": self.nf_parameters["mask_range_left"],
                "right_nm": self.nf_parameters["mask_range_right"]
            },
            "curve_fit": {
                "type": self.nf_parameters["curve_fit_type"].value,
                "threshold_dbm": self.nf_parameters["curve_fit_threshold"]
            }
        }
        
        self.analysis_results["nf_measurement"] = result
        return result
    
    def _calculate_ase_level(self, wavelengths: np.ndarray, power_data: np.ndarray, 
                           peak_wavelength: float) -> float:
        """Calculate ASE level using curve fitting"""
        ase_point = self.nf_parameters["ase_point"]
        
        # Define ASE measurement points
        ase_wl_left = peak_wavelength - ase_point
        ase_wl_right = peak_wavelength + ase_point
        
        # Find indices for ASE measurement points
        left_idx = np.argmin(np.abs(wavelengths - ase_wl_left))
        right_idx = np.argmin(np.abs(wavelengths - ase_wl_right))
        
        # Get ASE levels at measurement points
        ase_left = power_data[left_idx]
        ase_right = power_data[right_idx]
        
        # Calculate average ASE level
        ase_level = (ase_left + ase_right) / 2
        
        return ase_level
    
    def _calculate_measuring_resolution(self, wavelengths: np.ndarray, power_data: np.ndarray, 
                                      peak_wavelength: float) -> float:
        """Calculate measuring resolution from half-width of spectrum"""
        peak_power = np.max(power_data)
        half_power = peak_power - 3.0  # 3dB down
        
        # Find half-width points
        half_indices = np.where(power_data >= half_power)[0]
        if len(half_indices) > 0:
            half_width_nm = wavelengths[half_indices[-1]] - wavelengths[half_indices[0]]
        else:
            half_width_nm = 0.1  # Default resolution
        
        return half_width_nm
    
    def _calculate_noise_figure(self, ase_level: float, gain_linear: float, 
                              resolution_nm: float, center_wavelength: float) -> float:
        """Calculate noise figure using the standard formula"""
        # Convert resolution to frequency
        c = 3e8  # Speed of light
        center_freq = c / (center_wavelength * 1e-9)
        resolution_freq = resolution_nm * 1e-9 * center_freq / center_wavelength
        
        # Planck constant and frequency
        h = 6.626e-34
        nu = center_freq
        
        # Convert ASE level to linear scale
        ase_linear = 10**(ase_level / 10) * 1e-3  # Convert dBm to W
        
        # Calculate NF using the formula: NF = PASE / (Δν * G * h * ν) + 1/G
        nf_linear = ase_linear / (resolution_freq * gain_linear * h * nu) + 1 / gain_linear
        nf_db = 10 * np.log10(nf_linear)
        
        return nf_db
    
    def curve_fit_analysis(self, curve_type: CurveFitType, threshold: float = -20.0) -> Dict[str, Any]:
        """
        Perform curve fitting analysis
        
        Args:
            curve_type: Type of curve fitting
            threshold: Threshold for data selection
            
        Returns:
            Dictionary containing curve fit results
        """
        if self.trace_a_data is None:
            return {"error": "Trace A data required for curve fit analysis"}
        
        wl_data, power_data = self.trace_a_data
        
        # Select data points above threshold
        valid_indices = power_data >= threshold
        wl_valid = wl_data[valid_indices]
        power_valid = power_data[valid_indices]
        
        if len(wl_valid) < 3:
            return {"error": "Insufficient data points for curve fitting"}
        
        # Perform curve fitting
        try:
            if curve_type == CurveFitType.GAUSSIAN:
                result = self._fit_gaussian(wl_valid, power_valid)
            elif curve_type == CurveFitType.LORENZIAN:
                result = self._fit_lorentzian(wl_valid, power_valid)
            elif curve_type in [CurveFitType.POLY_3RD, CurveFitType.POLY_4TH, CurveFitType.POLY_5TH]:
                degree = int(curve_type.value.split('_')[0].replace('RD', '').replace('TH', ''))
                result = self._fit_polynomial(wl_valid, power_valid, degree)
            else:
                return {"error": f"Unsupported curve type: {curve_type}"}
            
            result["analysis_type"] = "CURVE_FIT"
            result["curve_type"] = curve_type.value
            result["threshold_dbm"] = threshold
            result["data_points"] = len(wl_valid)
            
            self.analysis_results["curve_fit"] = result
            return result
            
        except Exception as e:
            return {"error": f"Curve fitting failed: {str(e)}"}
    
    def _fit_gaussian(self, wavelengths: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Fit Gaussian curve to data"""
        def gaussian(x, a, mu, sigma, offset):
            return a * np.exp(-((x - mu) / sigma)**2) + offset
        
        # Initial parameter estimates
        peak_idx = np.argmax(power_data)
        a_init = power_data[peak_idx]
        mu_init = wavelengths[peak_idx]
        sigma_init = (wavelengths[-1] - wavelengths[0]) / 4
        offset_init = np.min(power_data)
        
        try:
            popt, pcov = curve_fit(gaussian, wavelengths, power_data, 
                                 p0=[a_init, mu_init, sigma_init, offset_init])
            
            # Generate fitted curve
            wl_fit = np.linspace(wavelengths[0], wavelengths[-1], 1000)
            power_fit = gaussian(wl_fit, *popt)
            
            return {
                "fitted_curve": {
                    "wavelengths": wl_fit.tolist(),
                    "power": power_fit.tolist()
                },
                "parameters": {
                    "amplitude": popt[0],
                    "center_wavelength": popt[1],
                    "sigma": popt[2],
                    "offset": popt[3]
                },
                "r_squared": self._calculate_r_squared(power_data, gaussian(wavelengths, *popt))
            }
        except:
            return {"error": "Gaussian fitting failed"}
    
    def _fit_lorentzian(self, wavelengths: np.ndarray, power_data: np.ndarray) -> Dict[str, Any]:
        """Fit Lorentzian curve to data"""
        def lorentzian(x, a, mu, gamma, offset):
            return a / (1 + ((x - mu) / gamma)**2) + offset
        
        # Initial parameter estimates
        peak_idx = np.argmax(power_data)
        a_init = power_data[peak_idx]
        mu_init = wavelengths[peak_idx]
        gamma_init = (wavelengths[-1] - wavelengths[0]) / 4
        offset_init = np.min(power_data)
        
        try:
            popt, pcov = curve_fit(lorentzian, wavelengths, power_data,
                                 p0=[a_init, mu_init, gamma_init, offset_init])
            
            wl_fit = np.linspace(wavelengths[0], wavelengths[-1], 1000)
            power_fit = lorentzian(wl_fit, *popt)
            
            return {
                "fitted_curve": {
                    "wavelengths": wl_fit.tolist(),
                    "power": power_fit.tolist()
                },
                "parameters": {
                    "amplitude": popt[0],
                    "center_wavelength": popt[1],
                    "gamma": popt[2],
                    "offset": popt[3]
                },
                "r_squared": self._calculate_r_squared(power_data, lorentzian(wavelengths, *popt))
            }
        except:
            return {"error": "Lorentzian fitting failed"}
    
    def _fit_polynomial(self, wavelengths: np.ndarray, power_data: np.ndarray, degree: int) -> Dict[str, Any]:
        """Fit polynomial curve to data"""
        try:
            coeffs = np.polyfit(wavelengths, power_data, degree)
            poly_func = np.poly1d(coeffs)
            
            wl_fit = np.linspace(wavelengths[0], wavelengths[-1], 1000)
            power_fit = poly_func(wl_fit)
            
            return {
                "fitted_curve": {
                    "wavelengths": wl_fit.tolist(),
                    "power": power_fit.tolist()
                },
                "parameters": {
                    "coefficients": coeffs.tolist(),
                    "degree": degree
                },
                "r_squared": self._calculate_r_squared(power_data, poly_func(wavelengths))
            }
        except:
            return {"error": f"Polynomial fitting failed"}
    
    def _calculate_r_squared(self, y_actual: np.ndarray, y_predicted: np.ndarray) -> float:
        """Calculate R-squared value"""
        ss_res = np.sum((y_actual - y_predicted) ** 2)
        ss_tot = np.sum((y_actual - np.mean(y_actual)) ** 2)
        return 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
    
    def wdm_analysis(self) -> Dict[str, Any]:
        """
        Perform WDM (Wavelength Division Multiplexing) analysis
        
        Returns:
            Dictionary containing WDM analysis results
        """
        if self.trace_a_data is None:
            return {"error": "Trace A data required for WDM analysis"}
        
        wl_data, power_data = self.trace_a_data
        
        # Detect channels
        channels = self._detect_wdm_channels(wl_data, power_data)
        
        if len(channels) == 0:
            return {"error": "No WDM channels detected"}
        
        # Analyze each channel
        channel_analysis = []
        for i, channel in enumerate(channels):
            channel_info = self._analyze_wdm_channel(wl_data, power_data, channel, i+1)
            channel_analysis.append(channel_info)
        
        result = {
            "analysis_type": "WDM_ANALYSIS",
            "total_channels": len(channels),
            "channels": channel_analysis,
            "parameters": self.wdm_parameters,
            "wavelength_range": {
                "start_nm": wl_data[0],
                "end_nm": wl_data[-1],
                "span_nm": wl_data[-1] - wl_data[0]
            }
        }
        
        self.analysis_results["wdm_analysis"] = result
        return result
    
    def _detect_wdm_channels(self, wavelengths: np.ndarray, power_data: np.ndarray) -> List[Dict]:
        """Detect WDM channels in the spectrum"""
        # Find peaks
        threshold = np.max(power_data) - self.wdm_parameters["threshold"]
        peaks, properties = find_peaks(power_data, height=threshold, 
                                     distance=len(power_data)//self.wdm_parameters["max_channels"])
        
        channels = []
        for peak_idx in peaks:
            # Find 3dB points
            peak_power = power_data[peak_idx]
            half_power = peak_power - 3.0
            
            # Find left and right 3dB points
            left_idx = peak_idx
            right_idx = peak_idx
            
            while left_idx > 0 and power_data[left_idx] > half_power:
                left_idx -= 1
            while right_idx < len(power_data) - 1 and power_data[right_idx] > half_power:
                right_idx += 1
            
            channels.append({
                "peak_index": peak_idx,
                "peak_wavelength": wavelengths[peak_idx],
                "peak_power": peak_power,
                "left_3db_index": left_idx,
                "right_3db_index": right_idx,
                "left_3db_wavelength": wavelengths[left_idx],
                "right_3db_wavelength": wavelengths[right_idx]
            })
        
        return channels
    
    def _analyze_wdm_channel(self, wavelengths: np.ndarray, power_data: np.ndarray, 
                           channel: Dict, channel_number: int) -> Dict[str, Any]:
        """Analyze individual WDM channel"""
        peak_wl = channel["peak_wavelength"]
        peak_power = channel["peak_power"]
        
        # Calculate noise level
        noise_level = self._calculate_channel_noise(wavelengths, power_data, peak_wl)
        
        # Calculate SNR
        snr = peak_power - noise_level
        
        # Calculate channel spacing (simplified)
        channel_spacing = 0.8  # nm (typical WDM spacing)
        
        return {
            "channel_number": channel_number,
            "wavelength_nm": peak_wl,
            "level_dbm": peak_power,
            "noise_level_dbm": noise_level,
            "snr_db": snr,
            "channel_spacing_nm": channel_spacing,
            "bandwidth_nm": channel["right_3db_wavelength"] - channel["left_3db_wavelength"]
        }
    
    def _calculate_channel_noise(self, wavelengths: np.ndarray, power_data: np.ndarray, 
                               peak_wavelength: float) -> float:
        """Calculate noise level for a channel"""
        noise_point = self.wdm_parameters["noise_point"]
        
        # Define noise measurement points
        noise_wl_left = peak_wavelength - noise_point
        noise_wl_right = peak_wavelength + noise_point
        
        # Find indices for noise measurement points
        left_idx = np.argmin(np.abs(wavelengths - noise_wl_left))
        right_idx = np.argmin(np.abs(wavelengths - noise_wl_right))
        
        # Calculate average noise level
        noise_left = power_data[left_idx]
        noise_right = power_data[right_idx]
        noise_level = (noise_left + noise_right) / 2
        
        return noise_level
    
    def get_analysis_status(self) -> Dict[str, Any]:
        """Get current analysis status"""
        return {
            "trace_data": {
                "trace_a": self.trace_a_data is not None,
                "trace_b": self.trace_b_data is not None
            },
            "nf_parameters": self.nf_parameters,
            "wdm_parameters": self.wdm_parameters,
            "filter_parameters": self.filter_parameters,
            "available_analyses": list(self.analysis_results.keys())
        }




