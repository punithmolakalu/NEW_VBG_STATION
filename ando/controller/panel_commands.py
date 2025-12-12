"""
Panel Command Controller for Ando AQ6317B
Implements all panel switch commands from Table 6-2 and special commands from Table 6-3
"""

from enum import Enum
from typing import Dict, Any, List, Optional, Union
import time
import numpy as np


class SweepMode(Enum):
    """Sweep operation modes"""
    AUTO = "AUTO"
    REPEAT = "REPEAT"
    SINGLE = "SINGLE"
    STOP = "STOP"
    SEGMENT_MEASURE = "SEGMENT MEASURE"


class SensitivityMode(Enum):
    """Sensitivity measurement modes"""
    NORMAL_RANGE_HOLD = "NORM RANG HOLD"
    NORMAL_RANGE_AUTO = "NORM RANG AUTO"
    MID = "MID"
    HIGH_1 = "HIGH 1"
    HIGH_2 = "HIGH 2"
    HIGH_3 = "HIGH 3"


class PulseMeasurementMode(Enum):
    """Pulse measurement modes"""
    LPF = "LPF"
    PEAK_HOLD = "PK HOLD"
    EXT_TRG = "EXT TRG"


class AnalysisType(Enum):
    """Analysis function types"""
    SPECTRAL_WIDTH_ENV = "SPEC WD ENV"
    SPECTRAL_WIDTH_THRESH = "SPEC WD THRESH"
    SPECTRAL_WIDTH_RMS = "SPEC WD RMS"
    SPECTRAL_WIDTH_PK_RMS = "SPEC WD PK RMS"
    NOTCH_WIDTH = "SPEC WD NOTCH"
    SMSR = "SMSR"
    POWER = "POWER"
    FP_LD_ANALYSIS = "FP-LD ANALYSIS"
    DFB_LD_ANALYSIS = "DFB-LD ANALYSIS"
    LED_ANALYSIS = "LED ANALYSIS"
    PMD_ANALYSIS = "PMD ANALYSIS"
    EDFA_ANALYSIS = "EDFA ANALYSIS"
    WDM_ANALYSIS = "WDM ANALYSIS"
    WDM_NF_ANALYSIS = "WDM NF ANALYSIS"
    FILTER_PEAK_ANALYSIS = "FILTER (PEAK) ANALYSIS"
    FILTER_BOTTOM_ANALYSIS = "FILTER (BOTTOM) ANALYSIS"


class TraceMode(Enum):
    """Trace operation modes"""
    WRITE = "WRITE"
    FIX = "FIX"
    MAX_HOLD = "MAX HOLD"
    MIN_HOLD = "MIN HOLD"
    ROLL_AVG = "ROLL AVG"
    DISPLAY = "DISPLAY"
    BLANK = "BLANK"
    ACTIVE = "ACTIVE"


class DisplayMode(Enum):
    """Display modes"""
    NORMAL = "NORMAL"
    SPLIT = "SPLIT"
    THREE_D = "3D"


class PowerUnit(Enum):
    """Power measurement units"""
    DBM = "dBm"
    W = "W"
    PW = "pW"
    NW = "nW"
    UW = "µW"
    MW = "mW"


class WavelengthUnit(Enum):
    """Wavelength units"""
    NM = "nm"
    THZ = "THz"


class PanelCommandController:
    """Controller for all panel switch commands and special commands"""
    
    def __init__(self, main_controller):
        self.main_controller = main_controller
        self.current_settings = {}
        self.variables = {
            'I': 0.0, 'J': 0.0, 'K': 0.0, 'S': 0.0, 
            'X': 0.0, 'Y': 0.0, 'Z': 0.0, 'N': 0,
            'F1': 0.0, 'F2': 0.0
        }
        self.traces = {'A': None, 'B': None, 'C': None}
        self.memory = [None] * 32  # 32 memory slots (0-31)
        self.markers = {}
        self.line_markers = {'L1': None, 'L2': None, 'L3': None, 'L4': None}
        
    # ============================================================================
    # SWEEP COMMANDS
    # ============================================================================
    
    def set_sweep_mode(self, mode: SweepMode) -> bool:
        """Set sweep operation mode"""
        try:
            if mode == SweepMode.AUTO:
                self.main_controller.send_command("AUTO")
            elif mode == SweepMode.REPEAT:
                self.main_controller.send_command("REPEAT")
            elif mode == SweepMode.SINGLE:
                self.main_controller.send_command("SINGLE")
            elif mode == SweepMode.STOP:
                self.main_controller.send_command("STOP")
            elif mode == SweepMode.SEGMENT_MEASURE:
                self.main_controller.send_command("SEGMENT MEASURE")
            
            self.current_settings['sweep_mode'] = mode.value
            return True
        except Exception as e:
            print(f"Error setting sweep mode: {e}")
            return False
    
    def set_segment_points(self, points: int) -> bool:
        """Set number of segment measurement points (1-20001)"""
        try:
            if 1 <= points <= 20001:
                self.main_controller.send_command(f"SEGMENT POINT {points}")
                self.current_settings['segment_points'] = points
                return True
            return False
        except Exception as e:
            print(f"Error setting segment points: {e}")
            return False
    
    def set_sweep_interval(self, seconds: int) -> bool:
        """Set sweep interval time (1-99999 seconds)"""
        try:
            if 1 <= seconds <= 99999:
                self.main_controller.send_command(f"SWP INTVL {seconds}sec")
                self.current_settings['sweep_interval'] = seconds
                return True
            return False
        except Exception as e:
            print(f"Error setting sweep interval: {e}")
            return False
    
    # ============================================================================
    # CENTER/SPAN COMMANDS
    # ============================================================================
    
    def set_center_wavelength(self, wavelength: float) -> bool:
        """Set center wavelength (600.00-1750.00 nm)"""
        try:
            if 600.00 <= wavelength <= 1750.00:
                self.main_controller.send_command(f"CENTER WL {wavelength:.2f}nm")
                self.current_settings['center_wavelength'] = wavelength
                return True
            return False
        except Exception as e:
            print(f"Error setting center wavelength: {e}")
            return False
    
    def set_center_frequency(self, frequency: float) -> bool:
        """Set center frequency (171.500-499.500 THz)"""
        try:
            if 171.500 <= frequency <= 499.500:
                self.main_controller.send_command(f"CENTER FREQ {frequency:.3f}THz")
                self.current_settings['center_frequency'] = frequency
                return True
            return False
        except Exception as e:
            print(f"Error setting center frequency: {e}")
            return False
    
    def set_span_wavelength(self, span: float) -> bool:
        """Set wavelength span (0, 0.5-1200.0 nm)"""
        try:
            if span == 0 or (0.5 <= span <= 1200.0):
                self.main_controller.send_command(f"SPAN WL {span:.1f}nm")
                self.current_settings['span_wavelength'] = span
                return True
            return False
        except Exception as e:
            print(f"Error setting wavelength span: {e}")
            return False
    
    def set_span_frequency(self, span: float) -> bool:
        """Set frequency span (0, 0.10-350.00 THz)"""
        try:
            if span == 0 or (0.10 <= span <= 350.00):
                self.main_controller.send_command(f"SPAN FREQ {span:.2f}THz")
                self.current_settings['span_frequency'] = span
                return True
            return False
        except Exception as e:
            print(f"Error setting frequency span: {e}")
            return False
    
    def set_start_wavelength(self, wavelength: float) -> bool:
        """Set start wavelength (0.00-1750.00 nm)"""
        try:
            if 0.00 <= wavelength <= 1750.00:
                self.main_controller.send_command(f"START WL {wavelength:.2f}nm")
                self.current_settings['start_wavelength'] = wavelength
                return True
            return False
        except Exception as e:
            print(f"Error setting start wavelength: {e}")
            return False
    
    def set_stop_wavelength(self, wavelength: float) -> bool:
        """Set stop wavelength (600.00-2350.00 nm)"""
        try:
            if 600.00 <= wavelength <= 2350.00:
                self.main_controller.send_command(f"STOP WL {wavelength:.2f}nm")
                self.current_settings['stop_wavelength'] = wavelength
                return True
            return False
        except Exception as e:
            print(f"Error setting stop wavelength: {e}")
            return False
    
    # ============================================================================
    # LEVEL COMMANDS
    # ============================================================================
    
    def set_reference_level_dbm(self, level: float) -> bool:
        """Set reference level in dBm (-90.0 to 20.0 dBm)"""
        try:
            if -90.0 <= level <= 20.0:
                self.main_controller.send_command(f"REF LEVEL {level:.1f}dBm")
                self.current_settings['reference_level_dbm'] = level
                return True
            return False
        except Exception as e:
            print(f"Error setting reference level: {e}")
            return False
    
    def set_reference_level_linear(self, level: float, unit: PowerUnit) -> bool:
        """Set reference level in linear units"""
        try:
            self.main_controller.send_command(f"REFERENCE LEVEL {level:.2f}{unit.value}")
            self.current_settings['reference_level_linear'] = {'value': level, 'unit': unit.value}
            return True
        except Exception as e:
            print(f"Error setting reference level linear: {e}")
            return False
    
    def set_level_scale(self, scale: Union[float, str]) -> bool:
        """Set level scale (0.1-10.0 dB/DIV or LINEAR)"""
        try:
            if scale == "LINEAR" or (0.1 <= scale <= 10.0):
                if scale == "LINEAR":
                    self.main_controller.send_command("LEVEL SCALE 0")
                else:
                    self.main_controller.send_command(f"LEVEL SCALE {scale:.1f}dB/D")
                self.current_settings['level_scale'] = scale
                return True
            return False
        except Exception as e:
            print(f"Error setting level scale: {e}")
            return False
    
    def set_base_level(self, level: float) -> bool:
        """Set base level (0 to REF level × 0.9)"""
        try:
            ref_level = self.current_settings.get('reference_level_dbm', 0)
            max_level = ref_level * 0.9
            if 0 <= level <= max_level:
                self.main_controller.send_command(f"BASE LEVEL {level:.2f}")
                self.current_settings['base_level'] = level
                return True
            return False
        except Exception as e:
            print(f"Error setting base level: {e}")
            return False
    
    # ============================================================================
    # SETUP COMMANDS
    # ============================================================================
    
    def set_resolution_wavelength(self, resolution: float) -> bool:
        """Set wavelength resolution (0.01-2 nm)"""
        try:
            if 0.01 <= resolution <= 2.0:
                self.main_controller.send_command(f"RESOLUTION WL {resolution:.2f}nm")
                self.current_settings['resolution_wavelength'] = resolution
                return True
            return False
        except Exception as e:
            print(f"Error setting wavelength resolution: {e}")
            return False
    
    def set_resolution_frequency(self, resolution: int) -> bool:
        """Set frequency resolution (2, 4, 10, 20, 40, 100, 200, 400 GHz)"""
        try:
            valid_resolutions = [2, 4, 10, 20, 40, 100, 200, 400]
            if resolution in valid_resolutions:
                self.main_controller.send_command(f"RESOLUTION FREQ {resolution}GHz")
                self.current_settings['resolution_frequency'] = resolution
                return True
            return False
        except Exception as e:
            print(f"Error setting frequency resolution: {e}")
            return False
    
    def set_sensitivity_mode(self, mode: SensitivityMode) -> bool:
        """Set sensitivity measurement mode"""
        try:
            # Use correct Ando GP-IB commands from manual
            if mode == SensitivityMode.NORMAL_RANGE_HOLD:
                self.main_controller.send_command("SNHD")
            elif mode == SensitivityMode.NORMAL_RANGE_AUTO:
                self.main_controller.send_command("SNAT")
            elif mode == SensitivityMode.MID:
                self.main_controller.send_command("SMID")
            elif mode == SensitivityMode.HIGH_1:
                self.main_controller.send_command("SHI1")
            elif mode == SensitivityMode.HIGH_2:
                self.main_controller.send_command("SHI2")
            elif mode == SensitivityMode.HIGH_3:
                self.main_controller.send_command("SHI3")
            
            # Store the mode value for persistence
            self.current_settings['sensitivity_mode'] = mode.value
            
            # Update simulation data if in simulation mode
            if self.main_controller.simulation_mode:
                self.main_controller.sim_data['sensitivity_mode'] = mode.value
            
            print(f"Sensitivity mode set to: {mode.value}")
            return True
        except Exception as e:
            print(f"Error setting sensitivity mode: {e}")
            return False
    
    def get_sensitivity_mode(self) -> str:
        """Get current sensitivity mode from instrument (cached to prevent excessive queries)"""
        try:
            # In simulation mode, get from simulation data
            if self.main_controller.simulation_mode:
                return self.main_controller.sim_data.get('sensitivity_mode', 'MID')
            
            # Check if we have a cached value that's recent (within last 10 seconds)
            import time
            current_time = time.time()
            cached_time = getattr(self, '_sensitivity_cache_time', 0)
            cached_value = getattr(self, '_sensitivity_cache_value', None)
            
            # Use cached value if it's less than 10 seconds old
            if cached_value and (current_time - cached_time) < 10:
                return cached_value
            
            if self.main_controller.is_connected():
                # Try to query the current sensitivity mode using correct Ando GP-IB command
                response = self.main_controller.query("SENS?")
                if response:
                    # Parse the response - only MID and HIGH 1 are used
                    # IMPORTANT: Check MID FIRST before HIGH to avoid misidentification
                    response_str = str(response).strip().upper()
                    if "MID" in response_str:
                        result = "MID"
                    elif "HIGH 1" in response_str or "HIGH1" in response_str:
                        result = "HIGH 1"
                    elif response_str == "HIGH":
                        # Only exact match for "HIGH" - map to HIGH 1
                        result = "HIGH 1"
                    else:
                        result = "MID"  # Default fallback
                    
                    # Ensure only "MID" or "HIGH 1" is returned - no other names
                    if result not in ["MID", "HIGH 1"]:
                        result = "MID"
                    
                    # Cache the result
                    self._sensitivity_cache_value = result
                    self._sensitivity_cache_time = current_time
                    return result
            
            # Return stored value if query fails
            return self.current_settings.get('sensitivity_mode', 'MID')
        except Exception as e:
            print(f"Error getting sensitivity mode: {e}")
            return self.current_settings.get('sensitivity_mode', 'MID')
    
    def set_average_times(self, times: int) -> bool:
        """Set number of averaging times (1-1000)"""
        try:
            if 1 <= times <= 1000:
                self.main_controller.send_command(f"AVERAGE TIMES {times}")
                self.current_settings['average_times'] = times
                return True
            return False
        except Exception as e:
            print(f"Error setting average times: {e}")
            return False
    
    def set_sampling_points(self, points: int) -> bool:
        """Set number of sampling points (11-20001)"""
        try:
            if 11 <= points <= 20001:
                self.main_controller.send_command(f"SAMPLING POINT {points}")
                self.current_settings['sampling_points'] = points
                return True
            return False
        except Exception as e:
            print(f"Error setting sampling points: {e}")
            return False
    
    # ============================================================================
    # PULSE MEASUREMENT COMMANDS
    # ============================================================================
    
    def set_pulse_measurement_mode(self, mode: PulseMeasurementMode, hold_times: int = 1) -> bool:
        """Set pulse measurement mode"""
        try:
            if mode == PulseMeasurementMode.LPF:
                self.main_controller.send_command("PULSE LIGHT MEASURE LPF MODE")
            elif mode == PulseMeasurementMode.PEAK_HOLD:
                if 1 <= hold_times <= 9999:
                    self.main_controller.send_command(f"PULSE LIGHT MEASURE PEAK HOLD MODE {hold_times}")
                else:
                    return False
            elif mode == PulseMeasurementMode.EXT_TRG:
                self.main_controller.send_command("PULSE LIGHT MEASURE EXT TRG MODE")
            
            self.current_settings['pulse_measurement_mode'] = mode.value
            if mode == PulseMeasurementMode.PEAK_HOLD:
                self.current_settings['peak_hold_times'] = hold_times
            return True
        except Exception as e:
            print(f"Error setting pulse measurement mode: {e}")
            return False
    
    # ============================================================================
    # MARKER COMMANDS
    # ============================================================================
    
    def set_marker_wavelength(self, wavelength: float) -> bool:
        """Set marker to wavelength position (0.000-2350.000 nm)"""
        try:
            if 0.000 <= wavelength <= 2350.000:
                self.main_controller.send_command(f"MARKER {wavelength:.3f}nm")
                self.markers['wavelength'] = wavelength
                return True
            return False
        except Exception as e:
            print(f"Error setting marker wavelength: {e}")
            return False
    
    def set_marker_frequency(self, frequency: float) -> bool:
        """Set marker to frequency position (1.0000-674.5000 THz)"""
        try:
            if 1.0000 <= frequency <= 674.5000:
                self.main_controller.send_command(f"MARKER {frequency:.4f}THz")
                self.markers['frequency'] = frequency
                return True
            return False
        except Exception as e:
            print(f"Error setting marker frequency: {e}")
            return False
    
    def set_line_marker1_wavelength(self, wavelength: float) -> bool:
        """Set line marker 1 to wavelength (0.000-2350.000 nm)"""
        try:
            if 0.000 <= wavelength <= 2350.000:
                self.main_controller.send_command(f"LINE MARKER1 {wavelength:.3f}nm")
                self.line_markers['L1'] = {'wavelength': wavelength}
                return True
            return False
        except Exception as e:
            print(f"Error setting line marker 1: {e}")
            return False
    
    def set_line_marker2_wavelength(self, wavelength: float) -> bool:
        """Set line marker 2 to wavelength (0.000-2350.000 nm)"""
        try:
            if 0.000 <= wavelength <= 2350.000:
                self.main_controller.send_command(f"LINE MARKER2 {wavelength:.3f}nm")
                self.line_markers['L2'] = {'wavelength': wavelength}
                return True
            return False
        except Exception as e:
            print(f"Error setting line marker 2: {e}")
            return False
    
    def set_line_marker3_level(self, level: float, unit: str = "dB") -> bool:
        """Set line marker 3 to level"""
        try:
            if unit == "dB" and -139.900 <= level <= 139.900:
                self.main_controller.send_command(f"LINE MARKER3 {level:.3f}dB")
            elif unit == "dBm" and -150.00 <= level <= 40.00:
                self.main_controller.send_command(f"LINE MARKER3 {level:.2f}dBm")
            else:
                return False
            
            self.line_markers['L3'] = {'level': level, 'unit': unit}
            return True
        except Exception as e:
            print(f"Error setting line marker 3: {e}")
            return False
    
    def clear_all_markers(self) -> bool:
        """Clear all markers"""
        try:
            self.main_controller.send_command("ALL MARKER CLEAR")
            self.markers.clear()
            self.line_markers.clear()
            return True
        except Exception as e:
            print(f"Error clearing markers: {e}")
            return False
    
    # ============================================================================
    # ANALYSIS COMMANDS
    # ============================================================================
    
    def perform_spectral_width_analysis(self, method: str, threshold: float) -> Dict[str, Any]:
        """Perform spectral width analysis"""
        try:
            if method == "ENV" and 0.01 <= threshold <= 50.00:
                self.main_controller.send_command(f"SPEC WD ENV {threshold:.2f}dB")
            elif method == "THRESH" and 0.01 <= threshold <= 50.00:
                self.main_controller.send_command(f"SPEC WD THRESH {threshold:.2f}dB")
            elif method == "RMS" and 0.01 <= threshold <= 50.00:
                self.main_controller.send_command(f"SPEC WD RMS {threshold:.2f}dB")
            elif method == "PK_RMS" and 0.01 <= threshold <= 50.00:
                self.main_controller.send_command(f"SPEC WD PK RMS {threshold:.2f}dB")
            else:
                return {"error": "Invalid method or threshold"}
            
            # Simulate analysis result
            result = {
                "method": method,
                "threshold": threshold,
                "spectral_width": np.random.uniform(0.1, 2.0),
                "peak_wavelength": np.random.uniform(1500, 1600),
                "timestamp": time.time()
            }
            return result
        except Exception as e:
            print(f"Error performing spectral width analysis: {e}")
            return {"error": str(e)}
    
    def perform_smsr_analysis(self, mode: int = 1, mask_range: float = 0.0) -> Dict[str, Any]:
        """Perform Side Mode Suppression Ratio analysis"""
        try:
            self.main_controller.send_command(f"SMSR {mode}")
            if 0 <= mask_range <= 99.99:
                self.main_controller.send_command(f"SMSR MASK ±{mask_range:.2f}nm")
            
            # Simulate SMSR result
            result = {
                "mode": mode,
                "mask_range": mask_range,
                "smsr_value": np.random.uniform(20, 50),
                "main_peak_wavelength": np.random.uniform(1500, 1600),
                "side_mode_wavelength": np.random.uniform(1500, 1600),
                "timestamp": time.time()
            }
            return result
        except Exception as e:
            print(f"Error performing SMSR analysis: {e}")
            return {"error": str(e)}
    
    def perform_power_measurement(self, offset: float = 0.0) -> Dict[str, Any]:
        """Perform power measurement"""
        try:
            self.main_controller.send_command("POWER")
            if -10.00 <= offset <= 10.00:
                self.main_controller.send_command(f"PARAM POWER OFST {offset:.2f}dB")
            
            # Simulate power measurement
            result = {
                "power_dbm": np.random.uniform(-20, 10),
                "power_watts": 10**((np.random.uniform(-20, 10) - 30) / 10),
                "offset": offset,
                "timestamp": time.time()
            }
            return result
        except Exception as e:
            print(f"Error performing power measurement: {e}")
            return {"error": str(e)}
    
    def perform_edfa_analysis(self, input_offset: float = 0.0, output_offset: float = 0.0) -> Dict[str, Any]:
        """Perform EDFA (Erbium-Doped Fiber Amplifier) analysis"""
        try:
            self.main_controller.send_command("EDFA ANALYSIS")
            if -99.99 <= input_offset <= 99.99:
                self.main_controller.send_command(f"EDFA NF TRACE A OFST {input_offset:.2f}dB")
            if -99.99 <= output_offset <= 99.99:
                self.main_controller.send_command(f"EDFA NF TRACE B OFST {output_offset:.2f}dB")
            
            # Simulate EDFA analysis
            result = {
                "noise_figure": np.random.uniform(3, 8),
                "gain": np.random.uniform(15, 35),
                "input_offset": input_offset,
                "output_offset": output_offset,
                "timestamp": time.time()
            }
            return result
        except Exception as e:
            print(f"Error performing EDFA analysis: {e}")
            return {"error": str(e)}
    
    def perform_wdm_analysis(self, threshold: float = 0.1, max_channels: int = 200) -> Dict[str, Any]:
        """Perform WDM (Wavelength Division Multiplexing) analysis"""
        try:
            self.main_controller.send_command("WDM ANALYSIS")
            if 0.1 <= threshold <= 50.0:
                self.main_controller.send_command(f"WDM THRESH {threshold:.1f}dB")
            if 1 <= max_channels <= 200:
                self.main_controller.send_command(f"WDM MAX NUMBER {max_channels}")
            
            # Simulate WDM analysis
            num_channels = np.random.randint(4, min(max_channels, 16))
            channels = []
            for i in range(num_channels):
                channels.append({
                    "channel": i + 1,
                    "wavelength": 1550 + i * 0.8 + np.random.uniform(-0.1, 0.1),
                    "power": np.random.uniform(-10, 5),
                    "snr": np.random.uniform(15, 30)
                })
            
            result = {
                "threshold": threshold,
                "max_channels": max_channels,
                "detected_channels": num_channels,
                "channels": channels,
                "timestamp": time.time()
            }
            return result
        except Exception as e:
            print(f"Error performing WDM analysis: {e}")
            return {"error": str(e)}
    
    # ============================================================================
    # TRACE COMMANDS
    # ============================================================================
    
    def set_trace_mode(self, trace: str, mode: TraceMode, avg_times: int = 2) -> bool:
        """Set trace mode (A, B, or C)"""
        try:
            if trace not in ['A', 'B', 'C']:
                return False
            
            if mode == TraceMode.WRITE:
                self.main_controller.send_command(f"WRITE {trace}")
            elif mode == TraceMode.FIX:
                self.main_controller.send_command(f"FIX {trace}")
            elif mode == TraceMode.MAX_HOLD:
                self.main_controller.send_command(f"MAX HOLD {trace}")
            elif mode == TraceMode.MIN_HOLD:
                self.main_controller.send_command(f"MIN HOLD {trace}")
            elif mode == TraceMode.ROLL_AVG:
                if 2 <= avg_times <= 100:
                    self.main_controller.send_command(f"ROLL AVG {trace} {avg_times}")
                else:
                    return False
            elif mode == TraceMode.DISPLAY:
                self.main_controller.send_command(f"DISPLAY {trace}")
            elif mode == TraceMode.BLANK:
                self.main_controller.send_command(f"BLANK {trace}")
            elif mode == TraceMode.ACTIVE:
                self.main_controller.send_command(f"ACTIVE TRACE {trace}")
            
            self.traces[trace] = {'mode': mode.value, 'avg_times': avg_times if mode == TraceMode.ROLL_AVG else None}
            return True
        except Exception as e:
            print(f"Error setting trace mode: {e}")
            return False
    
    def copy_trace(self, source: str, destination: str) -> bool:
        """Copy trace data from source to destination"""
        try:
            if source in ['A', 'B', 'C'] and destination in ['A', 'B', 'C'] and source != destination:
                self.main_controller.send_command(f"TRACE {source}→{destination}")
                # In simulation, copy the trace data
                if self.traces[source] is not None:
                    self.traces[destination] = self.traces[source].copy()
                return True
            return False
        except Exception as e:
            print(f"Error copying trace: {e}")
            return False
    
    def set_trace_operation(self, trace: str, operation: str) -> bool:
        """Set trace operation (A-B→C, B-A→C, etc.)"""
        try:
            if trace == 'C' and operation in ['A-B', 'B-A', 'A+B']:
                if operation == 'A-B':
                    self.main_controller.send_command("A-B→C")
                elif operation == 'B-A':
                    self.main_controller.send_command("B-A→C")
                elif operation == 'A+B':
                    self.main_controller.send_command("A+B(LIN)→C")
                
                self.traces[trace] = {'operation': operation}
                return True
            return False
        except Exception as e:
            print(f"Error setting trace operation: {e}")
            return False
    
    # ============================================================================
    # MEMORY COMMANDS
    # ============================================================================
    
    def save_trace_to_memory(self, trace: str, memory_slot: int) -> bool:
        """Save trace to memory slot (0-31)"""
        try:
            if trace in ['A', 'B', 'C'] and 0 <= memory_slot <= 31:
                self.main_controller.send_command(f"SAVE {trace} → MEM {memory_slot}")
                # In simulation, store trace data
                if self.traces[trace] is not None:
                    self.memory[memory_slot] = self.traces[trace].copy()
                return True
            return False
        except Exception as e:
            print(f"Error saving trace to memory: {e}")
            return False
    
    def recall_trace_from_memory(self, memory_slot: int, trace: str) -> bool:
        """Recall trace from memory slot to trace"""
        try:
            if trace in ['A', 'B', 'C'] and 0 <= memory_slot <= 31:
                self.main_controller.send_command(f"RECALL MEM {memory_slot} → {trace}")
                # In simulation, copy memory data to trace
                if self.memory[memory_slot] is not None:
                    self.traces[trace] = self.memory[memory_slot].copy()
                return True
            return False
        except Exception as e:
            print(f"Error recalling trace from memory: {e}")
            return False
    
    # ============================================================================
    # DISPLAY COMMANDS
    # ============================================================================
    
    def set_display_mode(self, mode: DisplayMode) -> bool:
        """Set display mode"""
        try:
            if mode == DisplayMode.NORMAL:
                self.main_controller.send_command("NORMAL DISPLAY")
            elif mode == DisplayMode.SPLIT:
                self.main_controller.send_command("SPLIT DISPLAY")
            elif mode == DisplayMode.THREE_D:
                self.main_controller.send_command("3D DISPLAY")
            
            self.current_settings['display_mode'] = mode.value
            return True
        except Exception as e:
            print(f"Error setting display mode: {e}")
            return False
    
    def set_3d_angle(self, angle: int) -> bool:
        """Set 3D display angle (-50 to +50 degrees)"""
        try:
            if -50 <= angle <= 50 and angle % 10 == 0:
                self.main_controller.send_command(f"3D ANGLE {angle}")
                self.current_settings['3d_angle'] = angle
                return True
            return False
        except Exception as e:
            print(f"Error setting 3D angle: {e}")
            return False
    
    def set_3d_z_scale(self, scale: int) -> bool:
        """Set 3D Z-scale (3-16)"""
        try:
            if 3 <= scale <= 16:
                self.main_controller.send_command(f"3D Z-SCALE {scale}")
                self.current_settings['3d_z_scale'] = scale
                return True
            return False
        except Exception as e:
            print(f"Error setting 3D Z-scale: {e}")
            return False
    
    # ============================================================================
    # SPECIAL COMMANDS (Table 6-3)
    # ============================================================================
    
    def set_variable(self, var_name: str, value: float, unit: str = "") -> bool:
        """Set variable value (I, J, K, S, X, Y, Z, N, F1, F2)"""
        try:
            if var_name in self.variables:
                if var_name == 'N' and isinstance(value, float):
                    value = int(value)
                self.variables[var_name] = value
                self.main_controller.send_command(f"{var_name}={value}{unit}")
                return True
            return False
        except Exception as e:
            print(f"Error setting variable: {e}")
            return False
    
    def get_variable(self, var_name: str) -> Union[float, int, None]:
        """Get variable value"""
        return self.variables.get(var_name)
    
    def perform_arithmetic(self, result_var: str, var1: str, operation: str, var2: str) -> bool:
        """Perform arithmetic operation between variables"""
        try:
            if result_var not in self.variables or var1 not in self.variables or var2 not in self.variables:
                return False
            
            val1 = self.variables[var1]
            val2 = self.variables[var2]
            
            if operation == '+':
                result = val1 + val2
            elif operation == '-':
                result = val1 - val2
            elif operation == '*':
                result = val1 * val2
            elif operation == '/':
                if val2 != 0:
                    result = val1 / val2
                else:
                    return False
            else:
                return False
            
            self.variables[result_var] = result
            self.main_controller.send_command(f"{result_var}={var1}{operation}{var2}")
            return True
        except Exception as e:
            print(f"Error performing arithmetic: {e}")
            return False
    
    def conditional_goto(self, var1: str, operator: str, var2: str, line_number: int) -> bool:
        """Perform conditional goto operation"""
        try:
            if var1 not in self.variables or var2 not in self.variables:
                return False
            
            val1 = self.variables[var1]
            val2 = self.variables[var2]
            
            condition_met = False
            if operator == '<':
                condition_met = val1 < val2
            elif operator == '<=':
                condition_met = val1 <= val2
            elif operator == '=':
                condition_met = val1 == val2
            elif operator == '<>':
                condition_met = val1 != val2
            elif operator == '>':
                condition_met = val1 > val2
            elif operator == '>=':
                condition_met = val1 >= val2
            
            if condition_met and 1 <= line_number <= 200:
                self.main_controller.send_command(f"IF {var1}{operator}{var2} GOTO {line_number}")
                return True
            
            return False
        except Exception as e:
            print(f"Error performing conditional goto: {e}")
            return False
    
    def get_level_at_wavelength(self, wavelength: float) -> float:
        """Get level at specific wavelength from active trace"""
        try:
            # In simulation, return a random level
            # In real implementation, this would query the actual trace data
            return np.random.uniform(-30, 10)  # dBm
        except Exception as e:
            print(f"Error getting level at wavelength: {e}")
            return 0.0
    
    def get_current_settings(self) -> Dict[str, Any]:
        """Get current instrument settings"""
        return self.current_settings.copy()
    
    def get_trace_status(self) -> Dict[str, Any]:
        """Get current trace status"""
        return self.traces.copy()
    
    def get_memory_status(self) -> List[Any]:
        """Get memory status"""
        return [slot for slot in self.memory if slot is not None]
    
    def get_marker_status(self) -> Dict[str, Any]:
        """Get marker status"""
        return {
            'markers': self.markers.copy(),
            'line_markers': self.line_markers.copy()
        }
