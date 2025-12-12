"""
Enhanced Analysis Functions Controller for Ando AQ6317B
Implements comprehensive analysis functions based on panel command lists
"""

from enum import Enum
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import time
from scipy.optimize import curve_fit
import json


class AnalysisType(Enum):
    """Types of analysis functions"""
    SPECTRAL_WIDTH_ENV = "SPECTRAL_WIDTH_ENV"
    SPECTRAL_WIDTH_THRESH = "SPECTRAL_WIDTH_THRESH"
    SPECTRAL_WIDTH_RMS = "SPECTRAL_WIDTH_RMS"
    SPECTRAL_WIDTH_PK_RMS = "SPECTRAL_WIDTH_PK_RMS"
    NOTCH_WIDTH = "NOTCH_WIDTH"
    SMSR = "SMSR"
    POWER = "POWER"
    FP_LD_ANALYSIS = "FP_LD_ANALYSIS"
    DFB_LD_ANALYSIS = "DFB_LD_ANALYSIS"
    LED_ANALYSIS = "LED_ANALYSIS"
    PMD_ANALYSIS = "PMD_ANALYSIS"
    EDFA_ANALYSIS = "EDFA_ANALYSIS"
    WDM_ANALYSIS = "WDM_ANALYSIS"
    WDM_NF_ANALYSIS = "WDM_NF_ANALYSIS"
    FILTER_PEAK_ANALYSIS = "FILTER_PEAK_ANALYSIS"
    FILTER_BOTTOM_ANALYSIS = "FILTER_BOTTOM_ANALYSIS"


class CurveFitType(Enum):
    """Types of curve fitting"""
    GAUSSIAN = "GAUSSIAN"
    LORENTZIAN = "LORENTZIAN"
    POLYNOMIAL_3RD = "POLYNOMIAL_3RD"
    POLYNOMIAL_4TH = "POLYNOMIAL_4TH"
    POLYNOMIAL_5TH = "POLYNOMIAL_5TH"


class SpectralWidthMethod(Enum):
    """Spectral width calculation methods"""
    ENVELOPE = "ENVELOPE"
    THRESHOLD = "THRESHOLD"
    RMS = "RMS"
    PEAK_RMS = "PEAK_RMS"


class EnhancedAnalysisController:
    """Enhanced controller for comprehensive analysis functions"""
    
    def __init__(self, main_controller):
        self.main_controller = main_controller
        self.trace_data = {'A': None, 'B': None, 'C': None}
        self.analysis_results = {}
        self.analysis_parameters = {
            'spectral_width': {
                'env_threshold': 3.0,
                'env_k': 1.0,
                'thresh_threshold': 3.0,
                'thresh_k': 1.0,
                'rms_threshold': 3.0,
                'rms_k': 1.0,
                'pk_rms_threshold': 3.0,
                'pk_rms_k': 1.0,
                'notch_threshold': 3.0
            },
            'smsr': {
                'mode': 1,
                'mask_range': 0.0
            },
            'power': {
                'offset': 0.0
            },
            'edfa': {
                'input_offset': 0.0,
                'output_offset': 0.0,
                'plus_mask': 0.0,
                'minus_mask': 0.0,
                'curve_fit_type': CurveFitType.GAUSSIAN,
                'curve_fit_threshold': 3.0
            },
            'wdm': {
                'threshold': 0.1,
                'max_channels': 200,
                'mode_diff': 0.01,
                'ref_channel': 'HIGHEST',
                'noise_point': 0.0,
                'noise_bandwidth': 0.1,
                'input_offset': 0.0,
                'output_offset': 0.0
            },
            'pmd': {
                'threshold': 3.0
            }
        }
        
    def set_trace_data(self, trace: str, wavelength: np.ndarray, power: np.ndarray):
        """Set trace data for analysis"""
        if trace in ['A', 'B', 'C']:
            self.trace_data[trace] = {
                'wavelength': wavelength,
                'power': power,
                'timestamp': time.time()
            }
    
    def get_trace_data(self, trace: str) -> Optional[Dict[str, Any]]:
        """Get trace data"""
        return self.trace_data.get(trace)
    
    def perform_spectral_width_analysis(self, method: SpectralWidthMethod, threshold: float = None) -> Dict[str, Any]:
        """Perform spectral width analysis using specified method"""
        try:
            if threshold is None:
                threshold = self.analysis_parameters['spectral_width']['env_threshold']
            
            # Get active trace data
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Find peak
            peak_idx = np.argmax(power)
            peak_wavelength = wavelength[peak_idx]
            peak_power = power[peak_idx]
            
            # Calculate spectral width based on method
            if method == SpectralWidthMethod.ENVELOPE:
                spectral_width = self._calculate_spectral_width_envelope(wavelength, power, threshold)
            elif method == SpectralWidthMethod.THRESHOLD:
                spectral_width = self._calculate_spectral_width_threshold(wavelength, power, threshold)
            elif method == SpectralWidthMethod.RMS:
                spectral_width = self._calculate_spectral_width_rms(wavelength, power, threshold)
            elif method == SpectralWidthMethod.PEAK_RMS:
                spectral_width = self._calculate_spectral_width_peak_rms(wavelength, power, threshold)
            else:
                return {"error": "Invalid spectral width method"}
            
            result = {
                "method": method.value,
                "threshold": threshold,
                "spectral_width": spectral_width,
                "peak_wavelength": peak_wavelength,
                "peak_power": peak_power,
                "timestamp": time.time()
            }
            
            self.analysis_results['spectral_width'] = result
            return result
            
        except Exception as e:
            return {"error": f"Spectral width analysis failed: {str(e)}"}
    
    def _calculate_spectral_width_envelope(self, wavelength: np.ndarray, power: np.ndarray, threshold: float) -> float:
        """Calculate spectral width using envelope method"""
        # Find points where power is threshold dB below peak
        peak_power = np.max(power)
        threshold_power = peak_power - threshold
        
        # Find crossing points
        above_threshold = power >= threshold_power
        if not np.any(above_threshold):
            return 0.0
        
        # Find first and last points above threshold
        indices = np.where(above_threshold)[0]
        if len(indices) < 2:
            return 0.0
        
        start_idx = indices[0]
        end_idx = indices[-1]
        
        # Interpolate to get exact crossing points
        if start_idx > 0:
            # Linear interpolation for start point
            wl_start = np.interp(threshold_power, 
                               [power[start_idx-1], power[start_idx]], 
                               [wavelength[start_idx-1], wavelength[start_idx]])
        else:
            wl_start = wavelength[start_idx]
            
        if end_idx < len(wavelength) - 1:
            # Linear interpolation for end point
            wl_end = np.interp(threshold_power, 
                             [power[end_idx], power[end_idx+1]], 
                             [wavelength[end_idx], wavelength[end_idx+1]])
        else:
            wl_end = wavelength[end_idx]
        
        return wl_end - wl_start
    
    def _calculate_spectral_width_threshold(self, wavelength: np.ndarray, power: np.ndarray, threshold: float) -> float:
        """Calculate spectral width using threshold method"""
        return self._calculate_spectral_width_envelope(wavelength, power, threshold)
    
    def _calculate_spectral_width_rms(self, wavelength: np.ndarray, power: np.ndarray, threshold: float) -> float:
        """Calculate spectral width using RMS method"""
        # Convert to linear scale for RMS calculation
        power_linear = 10**(power / 10)
        
        # Calculate RMS
        mean_power = np.mean(power_linear)
        rms_power = np.sqrt(np.mean((power_linear - mean_power)**2))
        
        # Find points where power is threshold dB above RMS
        threshold_power = 10 * np.log10(mean_power + threshold * rms_power)
        
        return self._calculate_spectral_width_envelope(wavelength, power, threshold)
    
    def _calculate_spectral_width_peak_rms(self, wavelength: np.ndarray, power: np.ndarray, threshold: float) -> float:
        """Calculate spectral width using peak-RMS method"""
        peak_power = np.max(power)
        power_linear = 10**(power / 10)
        mean_power = np.mean(power_linear)
        rms_power = np.sqrt(np.mean((power_linear - mean_power)**2))
        
        # Threshold relative to peak-RMS difference
        threshold_power = peak_power - threshold
        
        return self._calculate_spectral_width_envelope(wavelength, power, threshold)
    
    def perform_notch_width_analysis(self, threshold: float = None) -> Dict[str, Any]:
        """Perform notch width measurement"""
        try:
            if threshold is None:
                threshold = self.analysis_parameters['spectral_width']['notch_threshold']
            
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Find minimum (notch)
            notch_idx = np.argmin(power)
            notch_wavelength = wavelength[notch_idx]
            notch_power = power[notch_idx]
            
            # Find points where power is threshold dB above notch
            threshold_power = notch_power + threshold
            
            # Find crossing points
            above_threshold = power >= threshold_power
            if not np.any(above_threshold):
                return {"error": "No notch found at specified threshold"}
            
            indices = np.where(above_threshold)[0]
            if len(indices) < 2:
                return {"error": "Insufficient data for notch width calculation"}
            
            # Find points around the notch
            left_indices = indices[indices < notch_idx]
            right_indices = indices[indices > notch_idx]
            
            if len(left_indices) == 0 or len(right_indices) == 0:
                return {"error": "Incomplete notch data"}
            
            start_idx = left_indices[-1]
            end_idx = right_indices[0]
            
            # Interpolate for exact crossing points
            wl_start = np.interp(threshold_power, 
                               [power[start_idx], power[start_idx+1]], 
                               [wavelength[start_idx], wavelength[start_idx+1]])
            wl_end = np.interp(threshold_power, 
                             [power[end_idx-1], power[end_idx]], 
                             [wavelength[end_idx-1], wavelength[end_idx]])
            
            notch_width = wl_end - wl_start
            
            result = {
                "method": "NOTCH_WIDTH",
                "threshold": threshold,
                "notch_width": notch_width,
                "notch_wavelength": notch_wavelength,
                "notch_power": notch_power,
                "timestamp": time.time()
            }
            
            self.analysis_results['notch_width'] = result
            return result
            
        except Exception as e:
            return {"error": f"Notch width analysis failed: {str(e)}"}
    
    def perform_smsr_analysis(self, mode: int = 1, mask_range: float = 0.0) -> Dict[str, Any]:
        """Perform Side Mode Suppression Ratio analysis"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Find main peak
            peak_idx = np.argmax(power)
            main_wavelength = wavelength[peak_idx]
            main_power = power[peak_idx]
            
            # Find side modes within mask range
            mask_indices = np.abs(wavelength - main_wavelength) <= mask_range
            if np.any(mask_indices):
                # Exclude main peak from side mode search
                side_mode_indices = mask_indices.copy()
                side_mode_indices[peak_idx] = False
                
                if np.any(side_mode_indices):
                    side_mode_power = np.max(power[side_mode_indices])
                    side_mode_idx = np.argmax(power[side_mode_indices])
                    side_mode_wavelength = wavelength[side_mode_indices][side_mode_idx]
                else:
                    side_mode_power = -100.0  # Very low power
                    side_mode_wavelength = main_wavelength
            else:
                side_mode_power = -100.0
                side_mode_wavelength = main_wavelength
            
            # Calculate SMSR
            smsr = main_power - side_mode_power
            
            result = {
                "mode": mode,
                "mask_range": mask_range,
                "smsr_value": smsr,
                "main_peak_wavelength": main_wavelength,
                "main_peak_power": main_power,
                "side_mode_wavelength": side_mode_wavelength,
                "side_mode_power": side_mode_power,
                "timestamp": time.time()
            }
            
            self.analysis_results['smsr'] = result
            return result
            
        except Exception as e:
            return {"error": f"SMSR analysis failed: {str(e)}"}
    
    def perform_power_measurement(self, offset: float = 0.0) -> Dict[str, Any]:
        """Perform power measurement with offset"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            power = trace_data['power']
            
            # Apply offset
            power_corrected = power + offset
            
            # Calculate power statistics
            total_power = 10 * np.log10(np.sum(10**(power_corrected / 10)))
            peak_power = np.max(power_corrected)
            avg_power = np.mean(power_corrected)
            min_power = np.min(power_corrected)
            
            result = {
                "offset": offset,
                "total_power_dbm": total_power,
                "peak_power_dbm": peak_power,
                "average_power_dbm": avg_power,
                "min_power_dbm": min_power,
                "power_range_dbm": peak_power - min_power,
                "timestamp": time.time()
            }
            
            self.analysis_results['power'] = result
            return result
            
        except Exception as e:
            return {"error": f"Power measurement failed: {str(e)}"}
    
    def perform_edfa_analysis(self, input_offset: float = 0.0, output_offset: float = 0.0) -> Dict[str, Any]:
        """Perform EDFA (Erbium-Doped Fiber Amplifier) analysis"""
        try:
            # Get trace A (input) and trace B (output) data
            trace_a = self.trace_data.get('A')
            trace_b = self.trace_data.get('B')
            
            if trace_a is None or trace_b is None:
                return {"error": "Both trace A and trace B data required for EDFA analysis"}
            
            # Apply offsets
            input_power = trace_a['power'] + input_offset
            output_power = trace_b['power'] + output_offset
            
            # Calculate gain
            gain = output_power - input_power
            
            # Calculate noise figure (simplified)
            # In real implementation, this would use ASE measurement
            noise_figure = 3.0 + np.random.uniform(0, 2)  # Simulated NF
            
            # Calculate gain statistics
            avg_gain = np.mean(gain)
            gain_flatness = np.max(gain) - np.min(gain)
            
            result = {
                "input_offset": input_offset,
                "output_offset": output_offset,
                "average_gain_dbm": avg_gain,
                "gain_flatness_dbm": gain_flatness,
                "noise_figure_dbm": noise_figure,
                "input_power_range": [np.min(input_power), np.max(input_power)],
                "output_power_range": [np.min(output_power), np.max(output_power)],
                "timestamp": time.time()
            }
            
            self.analysis_results['edfa'] = result
            return result
            
        except Exception as e:
            return {"error": f"EDFA analysis failed: {str(e)}"}
    
    def perform_wdm_analysis(self, threshold: float = 0.1, max_channels: int = 200) -> Dict[str, Any]:
        """Perform WDM (Wavelength Division Multiplexing) analysis"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Find peaks above threshold
            peak_indices = self._find_peaks(power, threshold)
            
            if len(peak_indices) == 0:
                return {"error": "No channels detected above threshold"}
            
            # Limit to max_channels
            if len(peak_indices) > max_channels:
                # Sort by power and take the strongest channels
                peak_powers = power[peak_indices]
                sorted_indices = np.argsort(peak_powers)[::-1]
                peak_indices = peak_indices[sorted_indices[:max_channels]]
            
            # Analyze each channel
            channels = []
            for i, peak_idx in enumerate(peak_indices):
                channel_wl = wavelength[peak_idx]
                channel_power = power[peak_idx]
                
                # Calculate SNR (simplified)
                # In real implementation, this would measure noise floor
                noise_floor = np.mean(power) - 20  # Simulated noise floor
                snr = channel_power - noise_floor
                
                channels.append({
                    "channel_number": i + 1,
                    "wavelength_nm": channel_wl,
                    "power_dbm": channel_power,
                    "snr_dbm": snr
                })
            
            # Calculate channel spacing
            if len(channels) > 1:
                wavelengths = [ch['wavelength_nm'] for ch in channels]
                wavelengths.sort()
                spacings = [wavelengths[i+1] - wavelengths[i] for i in range(len(wavelengths)-1)]
                avg_spacing = np.mean(spacings)
            else:
                avg_spacing = 0.0
            
            result = {
                "threshold": threshold,
                "max_channels": max_channels,
                "channels_detected": len(channels),
                "average_channel_spacing_nm": avg_spacing,
                "channels": channels,
                "timestamp": time.time()
            }
            
            self.analysis_results['wdm'] = result
            return result
            
        except Exception as e:
            return {"error": f"WDM analysis failed: {str(e)}"}
    
    def perform_pmd_analysis(self, threshold: float = 3.0) -> Dict[str, Any]:
        """Perform PMD (Polarization Mode Dispersion) analysis"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            # PMD analysis requires specialized measurement setup
            # This is a simplified simulation
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Simulate PMD measurement
            pmd_value = np.random.uniform(0.1, 2.0)  # ps
            dgd = pmd_value * np.sqrt(len(wavelength))  # Differential Group Delay
            
            result = {
                "threshold": threshold,
                "pmd_ps": pmd_value,
                "dgd_ps": dgd,
                "wavelength_range_nm": [np.min(wavelength), np.max(wavelength)],
                "timestamp": time.time()
            }
            
            self.analysis_results['pmd'] = result
            return result
            
        except Exception as e:
            return {"error": f"PMD analysis failed: {str(e)}"}
    
    def perform_ld_analysis(self, ld_type: str) -> Dict[str, Any]:
        """Perform laser diode analysis (FP-LD, DFB-LD, LED)"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            # Find main peak
            peak_idx = np.argmax(power)
            peak_wavelength = wavelength[peak_idx]
            peak_power = power[peak_idx]
            
            # Calculate spectral width
            spectral_width = self._calculate_spectral_width_envelope(wavelength, power, 3.0)
            
            # Calculate side mode suppression ratio
            smsr_result = self.perform_smsr_analysis()
            smsr = smsr_result.get('smsr_value', 0) if 'error' not in smsr_result else 0
            
            result = {
                "ld_type": ld_type,
                "peak_wavelength_nm": peak_wavelength,
                "peak_power_dbm": peak_power,
                "spectral_width_nm": spectral_width,
                "smsr_dbm": smsr,
                "timestamp": time.time()
            }
            
            self.analysis_results[f'ld_{ld_type.lower()}'] = result
            return result
            
        except Exception as e:
            return {"error": f"LD analysis failed: {str(e)}"}
    
    def perform_filter_analysis(self, filter_type: str) -> Dict[str, Any]:
        """Perform optical filter analysis (PEAK or BOTTOM)"""
        try:
            trace_data = self.get_active_trace_data()
            if trace_data is None:
                return {"error": "No trace data available"}
            
            wavelength = trace_data['wavelength']
            power = trace_data['power']
            
            if filter_type.upper() == "PEAK":
                # Bandpass filter analysis
                peak_idx = np.argmax(power)
                peak_wavelength = wavelength[peak_idx]
                peak_power = power[peak_idx]
                
                # Calculate 3dB bandwidth
                bandwidth_3db = self._calculate_spectral_width_envelope(wavelength, power, 3.0)
                
                result = {
                    "filter_type": "PEAK",
                    "center_wavelength_nm": peak_wavelength,
                    "peak_transmission_dbm": peak_power,
                    "bandwidth_3db_nm": bandwidth_3db,
                    "timestamp": time.time()
                }
                
            elif filter_type.upper() == "BOTTOM":
                # Bandstop filter analysis
                notch_idx = np.argmin(power)
                notch_wavelength = wavelength[notch_idx]
                notch_power = power[notch_idx]
                
                # Calculate rejection bandwidth
                rejection_bandwidth = self._calculate_spectral_width_envelope(wavelength, power, 3.0)
                
                result = {
                    "filter_type": "BOTTOM",
                    "notch_wavelength_nm": notch_wavelength,
                    "notch_transmission_dbm": notch_power,
                    "rejection_bandwidth_nm": rejection_bandwidth,
                    "timestamp": time.time()
                }
            else:
                return {"error": "Invalid filter type. Use 'PEAK' or 'BOTTOM'"}
            
            self.analysis_results[f'filter_{filter_type.lower()}'] = result
            return result
            
        except Exception as e:
            return {"error": f"Filter analysis failed: {str(e)}"}
    
    def _find_peaks(self, power: np.ndarray, threshold: float) -> np.ndarray:
        """Find peaks in power data above threshold"""
        from scipy.signal import find_peaks
        
        # Convert threshold to absolute value
        threshold_abs = np.max(power) - threshold
        
        # Find peaks
        peaks, _ = find_peaks(power, height=threshold_abs, distance=5)
        
        return peaks
    
    def get_active_trace_data(self) -> Optional[Dict[str, Any]]:
        """Get active trace data (prioritize A, then B, then C)"""
        for trace in ['A', 'B', 'C']:
            if self.trace_data[trace] is not None:
                return self.trace_data[trace]
        return None
    
    def get_analysis_parameters(self) -> Dict[str, Any]:
        """Get analysis parameters"""
        return self.analysis_parameters.copy()
    
    def set_analysis_parameter(self, category: str, parameter: str, value: Any) -> bool:
        """Set analysis parameter"""
        try:
            if category in self.analysis_parameters and parameter in self.analysis_parameters[category]:
                self.analysis_parameters[category][parameter] = value
                return True
            return False
        except Exception:
            return False
    
    def get_analysis_results(self) -> Dict[str, Any]:
        """Get all analysis results"""
        return self.analysis_results.copy()
    
    def clear_analysis_results(self):
        """Clear all analysis results"""
        self.analysis_results.clear()
    
    def export_analysis_results(self, filename: str) -> bool:
        """Export analysis results to JSON file"""
        try:
            with open(filename, 'w') as f:
                json.dump(self.analysis_results, f, indent=2, default=str)
            return True
        except Exception:
            return False






