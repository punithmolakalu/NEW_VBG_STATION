"""
Test execution controller - Core algorithm for temperature sweeps
"""

import logging
from typing import Callable, Optional, List
from time import sleep, time
from datetime import datetime

import sys
import os

# Ensure we can import from project root
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from models.recipe import Recipe
from models.measurement import MeasurementPoint, TestRun, PassFailCriteria
from controllers.arroyo_controller import ArroyoController
from controllers.ando_controller import AndoController
# Import from project utils, not ando/utils
from utils.simulation import SimulationHelper


class TestExecutionController:
    """Controls test execution flow"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.abort_requested = False
        self.current_test_run: Optional[TestRun] = None
    
    def execute_test(self, recipe: Recipe, metadata: dict,
                    arroyo_ctrl: ArroyoController, ando_ctrl: AndoController,
                    progress_callback: Optional[Callable] = None,
                    measurement_callback: Optional[Callable] = None,
                    status_callback: Optional[Callable] = None,
                    auto_center_wavelength: bool = True) -> TestRun:
        """
        Execute temperature sweep test
        
        Args:
            recipe: Recipe object
            metadata: Test metadata (operator_name, laser_sn, etc.)
            arroyo_ctrl: Arroyo controller instance
            ando_ctrl: Ando controller instance
            progress_callback: Callback function(progress_percent, status_message)
            measurement_callback: Callback function(measurement_point)
            status_callback: Callback function(status_dict) for Arroyo status updates
        
        Returns:
            TestRun object with results
        """
        self.abort_requested = False
        
        # Setup simulation helper if in simulation mode
        sim_helper = None
        if ando_ctrl and ando_ctrl.simulation_mode:
            sim_helper = SimulationHelper()
            ando_ctrl.set_simulation_helper(sim_helper)
        
        # Create test run
        test_run = TestRun(
            operator_name=metadata.get('operator_name', ''),
            laser_sn=metadata.get('laser_sn', ''),
            pn=metadata.get('pn', ''),
            vbg_sn=metadata.get('vbg_sn', ''),
            vbg_efficiency=metadata.get('vbg_efficiency', 0.0)
        )
        
        # Create pass/fail criteria from recipe
        # Use FWHM recovery threshold from recipe (defaults to 0.3nm if not set)
        fwhm_threshold = recipe.fwhm_recovery_threshold if recipe.fwhm_recovery_threshold > 0 else 0.3
        fwhm_recovery_steps = recipe.fwhm_recovery_steps if recipe.fwhm_recovery_steps > 0 else 2
        
        criteria = PassFailCriteria(
            fwhm_lower_limit=recipe.fwhm_lower_limit,
            fwhm_upper_limit=recipe.fwhm_upper_limit,
            fwhm_enable=recipe.fwhm_enable,
            smsr_lower_limit=recipe.smsr_lower_limit,
            smsr_upper_limit=recipe.smsr_upper_limit,
            smsr_enable=recipe.smsr_enable,
            delta_wl_per_deg_c_lower_limit=recipe.delta_wl_per_deg_c_lower_limit,
            delta_wl_per_deg_c_upper_limit=recipe.delta_wl_per_deg_c_upper_limit,
            delta_wl_per_deg_c_enable=recipe.delta_wl_per_deg_c_enable
        )
        test_run.criteria = criteria
        
        self.current_test_run = test_run
        
        try:
            # ========== INITIAL SETUP ==========
            self._update_progress(progress_callback, 0, "Initializing test setup...")
            
            # 1. Configure Ando OSA initial settings from recipe (before auto-center)
            automated_ando = ando_ctrl is not None and ando_ctrl.connected and not ando_ctrl.simulation_mode
            center_wl = recipe.center_wavelength if recipe.center_wavelength > 0 else 785.0
            resolution = getattr(recipe, 'resolution', recipe.sampling) if hasattr(recipe, 'resolution') else recipe.sampling
            if resolution <= 0:
                resolution = 0.001
            sensitivity = getattr(recipe, 'sensitivity', 'MID') if hasattr(recipe, 'sensitivity') else 'MID'
            
            if automated_ando:
                # Set initial Ando settings (will be updated after auto-center if enabled)
                t0 = time()
                if not ando_ctrl.configure_sweep(center_wl, recipe.span, resolution):
                    self.logger.warning("Failed to configure Ando sweep")
                t1 = time()
                self.logger.info(f"[TIMING] Configure initial sweep: {(t1-t0)*1000:.1f}ms")
                
                t0 = time()
                if not ando_ctrl.set_sensitivity(sensitivity):
                    self.logger.warning(f"Failed to set sensitivity to {sensitivity}")
                t1 = time()
                self.logger.info(f"[TIMING] Set sensitivity: {(t1-t0)*1000:.1f}ms")
                
                # Set analysis mode to DFB-LD
                t0 = time()
                if not ando_ctrl._send_command("DFB_ANALYSIS"):
                    self.logger.warning("Failed to set analysis mode to DFB-LD")
                t1 = time()
                self.logger.info(f"[TIMING] Set DFB_ANALYSIS: {(t1-t0)*1000:.1f}ms")
            
            # 2. Set initial temperature
            t0 = time()
            init_temp = recipe.init_temp if recipe.init_temp != 0 else recipe.min_temp
            self._update_progress(progress_callback, 0, f"Setting initial temperature to {init_temp:.2f}°C...")
            if not arroyo_ctrl.set_tec_temperature(init_temp):
                self.logger.error(f"Failed to set initial temperature to {init_temp}°C")
                test_run.status = "ERROR"
                return test_run
            t1 = time()
            self.logger.info(f"[TIMING] Set initial temperature: {(t1-t0)*1000:.1f}ms")
            
            # 3. Enable TEC
            t0 = time()
            self._update_progress(progress_callback, 0, "Enabling TEC...")
            if not arroyo_ctrl.set_output(True):
                self.logger.error("Failed to enable TEC")
                test_run.status = "ERROR"
                return test_run
            t1 = time()
            self.logger.info(f"[TIMING] Enable TEC: {(t1-t0)*1000:.1f}ms")
            
            # 4. Set laser current from recipe
            t0 = time()
            current_amps = recipe.get_current_amps()
            self._update_progress(progress_callback, 0, f"Setting laser current to {current_amps:.3f} A ({recipe.set_current_ma} mA)...")
            if not arroyo_ctrl.set_laser_current(current_amps):
                self.logger.error("Failed to set laser current")
                test_run.status = "ERROR"
                return test_run
            t1 = time()
            self.logger.info(f"[TIMING] Set laser current: {(t1-t0)*1000:.1f}ms")
            
            # 5. Enable laser
            t0 = time()
            self._update_progress(progress_callback, 0, "Enabling laser...")
            if not arroyo_ctrl.laser_set_output(True):
                self.logger.error("Failed to enable laser")
                test_run.status = "ERROR"
                return test_run
            t1 = time()
            self.logger.info(f"[TIMING] Enable laser: {(t1-t0)*1000:.1f}ms")
            
            # Wait a bit for laser to stabilize (reduced from 1.0s to 0.5s)
            t0 = time()
            sleep(0.5)
            t1 = time()
            self.logger.info(f"[TIMING] Laser stabilization wait: {(t1-t0)*1000:.1f}ms")
            
            # 6. Auto-center wavelength if enabled (AFTER all parameters are set)
            if automated_ando and auto_center_wavelength:
                self._update_progress(progress_callback, 0, "Auto-centering wavelength...")
                self.logger.info("Auto-center enabled: Finding peak wavelength with 10nm span")
                
                # Set span to 10nm for peak finding
                t0 = time()
                if not ando_ctrl.configure_sweep(center_wl, 10.0, resolution):
                    self.logger.warning("Failed to configure Ando sweep for auto-center")
                t1 = time()
                self.logger.info(f"[TIMING] Configure sweep for auto-center (10nm span): {(t1-t0)*1000:.1f}ms")
                
                # Trigger single sweep
                t0 = time()
                ando_ctrl.trigger_sweep()
                # Use SWEEP? polling for single sweep mode to ensure sweep completes
                ando_ctrl.wait_for_sweep_complete(timeout=10.0, is_single_sweep=True)
                t1 = time()
                self.logger.info(f"[TIMING] Single sweep for auto-center: {(t1-t0)*1000:.1f}ms")
                
                # Read peak wavelength
                t0 = time()
                ando_ctrl._send_command("DFB_ANALYSIS")
                analysis_results = ando_ctrl.read_all_analysis_results()
                t1 = time()
                self.logger.info(f"[TIMING] Read peak WL for auto-center: {(t1-t0)*1000:.1f}ms")
                
                if analysis_results:
                    _, _, peak_wl = analysis_results
                    if peak_wl and peak_wl > 0:
                        center_wl = peak_wl
                        self.logger.info(f"Auto-centered to peak wavelength: {center_wl:.3f}nm")
                        self._update_progress(progress_callback, 0, f"Auto-centered to {center_wl:.3f}nm")
                    else:
                        self.logger.warning("Could not read peak wavelength, using recipe center WL")
                else:
                    self.logger.warning("Failed to read analysis results for auto-center, using recipe center WL")
                
                # Configure Ando OSA with final settings (recipe span, updated center WL)
                self.logger.info(f"Configuring Ando OSA with auto-centered WL: Center WL={center_wl:.3f}nm, Span={recipe.span:.2f}nm")
                t0 = time()
                if not ando_ctrl.configure_sweep(center_wl, recipe.span, resolution):
                    self.logger.warning("Failed to configure Ando sweep after auto-center")
                t1 = time()
                self.logger.info(f"[TIMING] Configure sweep after auto-center: {(t1-t0)*1000:.1f}ms")
                
                # Set repeat mode if continuous scan is enabled
                t0 = time()
                if recipe.continuous_scan:
                    if not ando_ctrl.set_repeat_mode(True):
                        self.logger.warning("Failed to set repeat mode")
                    self.logger.info("Continuous scan enabled - Ando set to repeat mode")
                else:
                    ando_ctrl.set_repeat_mode(False)
                t1 = time()
                self.logger.info(f"[TIMING] Set repeat mode: {(t1-t0)*1000:.1f}ms")
            elif automated_ando:
                # If auto-center is disabled, just set repeat mode
                t0 = time()
                if recipe.continuous_scan:
                    if not ando_ctrl.set_repeat_mode(True):
                        self.logger.warning("Failed to set repeat mode")
                    self.logger.info("Continuous scan enabled - Ando set to repeat mode")
                else:
                    ando_ctrl.set_repeat_mode(False)
                t1 = time()
                self.logger.info(f"[TIMING] Set repeat mode: {(t1-t0)*1000:.1f}ms")
            
            # ========== CALCULATE TEMPERATURE POINTS ==========
            # Calculate from init_temp to max_temp (not min_temp to max_temp)
            temp_increment = recipe.temp_increment
            max_temp = recipe.max_temp
            
            # Cold to hot: init_temp -> max_temp
            cold_to_hot_points = self._calculate_temp_points(init_temp, max_temp, temp_increment)
            
            # Hot to cold: max_temp -> init_temp
            hot_to_cold_points = self._calculate_temp_points(max_temp, init_temp, temp_increment)
            
            total_points = len(cold_to_hot_points) + len(hot_to_cold_points)
            
            if total_points == 0:
                self.logger.error("No temperature points to measure")
                test_run.status = "ERROR"
                return test_run
            
            self._update_progress(progress_callback, 0, f"Starting test: {total_points} points (Cold→Hot: {len(cold_to_hot_points)}, Hot→Cold: {len(hot_to_cold_points)})")
            
            # ========== EXECUTE BIDIRECTIONAL SWEEP ==========
            delay_seconds = recipe.get_delay_seconds()
            self.logger.info(f"[TEST] Using delay from recipe: {recipe.wait_time_ms} ms = {delay_seconds:.3f} seconds")
            
            # Track FWHM values for pass/fail evaluation
            fwhm_history = []
            previous_fwhm = None  # Track previous FWHM for consecutive threshold check
            
            # COLD TO HOT SWEEP
            self._update_progress(progress_callback, 0, f"Starting Cold→Hot sweep ({len(cold_to_hot_points)} points)...")
            for idx, temp_setpoint in enumerate(cold_to_hot_points):
                if self.abort_requested:
                    self.logger.info("Test aborted by user")
                    test_run.status = "ABORTED"
                    break
                
                progress = (idx / total_points) * 100
                measurement = self._execute_measurement_point(
                    temp_setpoint, delay_seconds, arroyo_ctrl, ando_ctrl, 
                    automated_ando, progress, progress_callback, recipe.continuous_scan,
                    status_callback
                )
                
                if measurement:
                    # Check if FWHM exceeded threshold for 2 consecutive increments
                    if (previous_fwhm is not None and 
                        previous_fwhm > fwhm_threshold and 
                        measurement.fwhm > fwhm_threshold):
                        # At 2nd consecutive increment above threshold - take multiple measurements
                        self.logger.warning(f"FWHM exceeded threshold for 2 consecutive increments at {temp_setpoint:.2f}°C. Taking multiple measurements...")
                        self._update_progress(progress_callback, progress,
                                            f"FWHM threshold exceeded - taking multiple measurements at {temp_setpoint:.2f}°C...")
                        
                        # Take 4-5 additional measurements at current temperature
                        multiple_measurements = self._take_multiple_measurements_at_temp(
                            temp_setpoint, arroyo_ctrl, ando_ctrl, automated_ando,
                            recipe.continuous_scan, delay_seconds, progress_callback, progress,
                            num_measurements=5
                        )
                        
                        if multiple_measurements:
                            # Use the last measurement
                            measurement = multiple_measurements[-1]
                            self.logger.info(f"Using measurement #{len(multiple_measurements)} from multiple measurements: FWHM={measurement.fwhm:.3f}nm")
                        else:
                            self.logger.warning("Failed to take multiple measurements, using original measurement")
                    
                    test_run.add_measurement(measurement)
                    fwhm_history.append(measurement.fwhm)
                    previous_fwhm = measurement.fwhm  # Update previous FWHM
                    
                    if measurement_callback:
                        measurement_callback(measurement)
                    
                    self.logger.info(f"Measurement at {temp_setpoint:.2f}°C: FWHM={measurement.fwhm:.3f}nm, SMSR={measurement.smsr}, PeakWL={measurement.peak_wavelength}")
                else:
                    self.logger.warning(f"Failed to take measurement at {temp_setpoint:.2f}°C")
                    fwhm_history.append(None)  # Track failed measurements
                    previous_fwhm = None  # Reset previous FWHM on failure
            
            # HOT TO COLD SWEEP
            if not self.abort_requested:
                self._update_progress(progress_callback, 50, f"Starting Hot→Cold sweep ({len(hot_to_cold_points)} points)...")
                base_progress = len(cold_to_hot_points) / total_points * 100
                previous_fwhm = None  # Reset previous FWHM for hot→cold sweep
                
                for idx, temp_setpoint in enumerate(hot_to_cold_points):
                    if self.abort_requested:
                        self.logger.info("Test aborted by user")
                        test_run.status = "ABORTED"
                        break
                    
                    progress = base_progress + (idx / len(hot_to_cold_points)) * 50
                    measurement = self._execute_measurement_point(
                        temp_setpoint, delay_seconds, arroyo_ctrl, ando_ctrl,
                        automated_ando, progress, progress_callback, recipe.continuous_scan,
                        status_callback
                    )
                    
                    if measurement:
                        # Check if FWHM exceeded threshold for 2 consecutive increments
                        if (previous_fwhm is not None and 
                            previous_fwhm > fwhm_threshold and 
                            measurement.fwhm > fwhm_threshold):
                            # At 2nd consecutive increment above threshold - take multiple measurements
                            self.logger.warning(f"FWHM exceeded threshold for 2 consecutive increments at {temp_setpoint:.2f}°C. Taking multiple measurements...")
                            self._update_progress(progress_callback, progress,
                                                f"FWHM threshold exceeded - taking multiple measurements at {temp_setpoint:.2f}°C...")
                            
                            # Take 4-5 additional measurements at current temperature
                            multiple_measurements = self._take_multiple_measurements_at_temp(
                                temp_setpoint, arroyo_ctrl, ando_ctrl, automated_ando,
                                recipe.continuous_scan, delay_seconds, progress_callback, progress,
                                num_measurements=5
                            )
                            
                            if multiple_measurements:
                                # Use the last measurement
                                measurement = multiple_measurements[-1]
                                self.logger.info(f"Using measurement #{len(multiple_measurements)} from multiple measurements: FWHM={measurement.fwhm:.3f}nm")
                            else:
                                self.logger.warning("Failed to take multiple measurements, using original measurement")
                        
                        test_run.add_measurement(measurement)
                        fwhm_history.append(measurement.fwhm)
                        previous_fwhm = measurement.fwhm  # Update previous FWHM
                        
                        if measurement_callback:
                            measurement_callback(measurement)
                        
                        self.logger.info(f"Measurement at {temp_setpoint:.2f}°C: FWHM={measurement.fwhm:.3f}nm, SMSR={measurement.smsr}, PeakWL={measurement.peak_wavelength}")
                    else:
                        self.logger.warning(f"Failed to take measurement at {temp_setpoint:.2f}°C")
                        fwhm_history.append(None)
                        previous_fwhm = None  # Reset previous FWHM on failure
            
            # ========== EVALUATE PASS/FAIL ==========
            if test_run.status == "RUNNING":
                # New pass/fail logic: If FWHM > threshold and doesn't recover in specified steps, FAIL
                self.logger.info(f"Evaluating pass/fail: FWHM threshold={fwhm_threshold:.3f}nm, recovery steps={fwhm_recovery_steps}, {len(fwhm_history)} FWHM values, {len(test_run.measurements)} measurements")
                passed = self._evaluate_fwhm_recovery(fwhm_history, fwhm_threshold, fwhm_recovery_steps)
                self.logger.info(f"FWHM recovery check: {'PASSED' if passed else 'FAILED'}")
                
                # Also evaluate standard criteria
                standard_passed, failures = criteria.evaluate(test_run.measurements)
                self.logger.info(f"Standard criteria check: {'PASSED' if standard_passed else 'FAILED'}")
                if failures:
                    self.logger.warning(f"Standard criteria failures: {failures}")
                
                # Combine results: FAIL if either condition fails
                final_passed = passed and standard_passed
                
                test_run.pass_fail = final_passed
                test_run.status = "COMPLETED"
                
                status_msg = f"Test completed. Pass: {final_passed}"
                if not final_passed:
                    if not passed:
                        status_msg += " (FWHM recovery check failed)"
                    if not standard_passed:
                        status_msg += f" (Standard criteria failed: {', '.join(failures[:2])})"
                
                self.logger.info(f"Final pass/fail result: {status_msg}")
                self._update_progress(progress_callback, 100, status_msg)
            
        except Exception as e:
            self.logger.error(f"Error during test execution: {e}", exc_info=True)
            test_run.status = "ERROR"
        
        finally:
            # ========== CLEANUP: Turn off laser and stop Ando sweep ==========
            self._update_progress(progress_callback, 100, "Cleaning up...")
            
            # Turn off laser
            try:
                if arroyo_ctrl and arroyo_ctrl.connected:
                    if arroyo_ctrl.laser_set_output(False):
                        self.logger.info("Laser turned off")
                        self._update_progress(progress_callback, 100, "Laser turned off")
                    else:
                        self.logger.warning("Failed to turn off laser")
            except Exception as e:
                self.logger.error(f"Error turning off laser: {e}")
            
            # Stop Ando sweep
            try:
                if ando_ctrl and ando_ctrl.connected:
                    if ando_ctrl.stop_sweep():
                        self.logger.info("Ando sweep stopped")
                        self._update_progress(progress_callback, 100, "Ando sweep stopped")
                    else:
                        self.logger.warning("Failed to stop Ando sweep")
            except Exception as e:
                self.logger.error(f"Error stopping Ando sweep: {e}")
            
            self.current_test_run = None
        
        return test_run
    
    def _calculate_temp_points(self, start_temp: float, end_temp: float, increment: float) -> list:
        """
        Calculate temperature points from start to end with given increment
        
        Args:
            start_temp: Starting temperature
            end_temp: Ending temperature
            increment: Temperature increment
        
        Returns:
            List of temperature points
        """
        if increment <= 0:
            raise ValueError("Temperature increment must be greater than 0")
        
        points = []
        current = start_temp
        
        if start_temp <= end_temp:
            # Ascending
            while current <= end_temp + 0.0001:  # Small epsilon for floating point
                points.append(round(current, 3))
                current += increment
        else:
            # Descending
            while current >= end_temp - 0.0001:
                points.append(round(current, 3))
                current -= increment
        
        return points
    
    def _execute_measurement_point(self, temp_setpoint: float, delay_seconds: float,
                                  arroyo_ctrl: ArroyoController, ando_ctrl: AndoController,
                                  automated_ando: bool, progress: float,
                                  progress_callback: Optional[Callable],
                                  continuous_scan: bool,
                                  status_callback: Optional[Callable] = None) -> Optional[MeasurementPoint]:
        """
        Execute a single measurement point
        
        Args:
            temp_setpoint: Temperature setpoint (use this for x-axis, not read temp)
            delay_seconds: Delay to wait after setting temperature
            arroyo_ctrl: Arroyo controller
            ando_ctrl: Ando controller
            automated_ando: Whether Ando is automated
            progress: Current progress percentage
            progress_callback: Progress callback
            continuous_scan: Whether continuous scan is enabled
        
        Returns:
            MeasurementPoint or None if failed
        """
        step_start_time = time()
        self.logger.info(f"[TIMING] === Starting measurement point at {temp_setpoint:.2f}°C ===")
        
        if self.abort_requested:
            return None
        
        # Set temperature
        t0 = time()
        self._update_progress(progress_callback, progress,
                            f"Setting temperature to {temp_setpoint:.2f}°C...")
        if not arroyo_ctrl.set_tec_temperature(temp_setpoint):
            self.logger.error(f"Failed to set temperature to {temp_setpoint}°C")
            return None
        t1 = time()
        self.logger.info(f"[TIMING] Set temperature: {(t1-t0)*1000:.1f}ms")
        
        if self.abort_requested:
            return None
        
        # Update simulation temperature if in simulation mode
        if ando_ctrl and ando_ctrl.simulation_mode:
            ando_ctrl.set_simulation_temperature(temp_setpoint)
        
        # Take measurement (delay will happen inside _take_measurement after sweep, before reading ANA_QUERY)
        t0 = time()
        self._update_progress(progress_callback, progress,
                            f"Taking measurement at {temp_setpoint:.2f}°C...")
        
        measurement = self._take_measurement(
            temp_setpoint,  # Use setpoint, not read temperature
            arroyo_ctrl, ando_ctrl, automated_ando, continuous_scan,
            delay_seconds, progress_callback, progress, status_callback  # Pass delay and status callback
        )
        t1 = time()
        self.logger.info(f"[TIMING] Total measurement time: {(t1-t0)*1000:.1f}ms")
        
        step_end_time = time()
        self.logger.info(f"[TIMING] === Total step time at {temp_setpoint:.2f}°C: {(step_end_time-step_start_time)*1000:.1f}ms ===")
        
        return measurement
    
    def _take_measurement(self, temperature: float,
                         arroyo_ctrl: ArroyoController,
                         ando_ctrl: AndoController,
                         automated_ando: bool,
                         continuous_scan: bool,
                         delay_seconds: float = 0.0,
                         progress_callback: Optional[Callable] = None,
                         progress: float = 0.0,
                         status_callback: Optional[Callable] = None) -> Optional[MeasurementPoint]:
        """
        Take a single measurement
        
        Args:
            temperature: Temperature setpoint (for x-axis)
            arroyo_ctrl: Arroyo controller
            ando_ctrl: Ando controller
            automated_ando: Whether Ando is automated
            continuous_scan: Whether continuous scan is enabled
            delay_seconds: Delay to wait after setting temperature and before reading ANA_QUERY
            progress_callback: Progress callback function
            progress: Current progress percentage
            status_callback: Status callback function(status_dict) for Arroyo status updates
        
        Returns:
            MeasurementPoint or None if failed
        """
        try:
            # If automated Ando control
            if automated_ando:
                # If continuous scan is enabled, sweep is already in repeat mode
                # Otherwise, trigger a single sweep
                if not continuous_scan:
                    t0 = time()
                    ando_ctrl.trigger_sweep()
                    t1 = time()
                    self.logger.info(f"[TIMING] Trigger sweep: {(t1-t0)*1000:.1f}ms")
                    
                    t0 = time()
                    ando_ctrl.wait_for_sweep_complete(timeout=2.0, is_single_sweep=True)
                    t1 = time()
                    self.logger.info(f"[TIMING] Wait for sweep complete: {(t1-t0)*1000:.1f}ms")
                else:
                    self.logger.info(f"[TIMING] Sweep trigger/wait: 0ms (continuous scan mode)")
            
            # Wait for delay AFTER TEC temp is set and (if automated) Ando sweep is complete, BEFORE reading ANA_QUERY
            # This ensures temperature has time to stabilize before measurement
            # Apply delay regardless of automated_ando status - delay is for temperature stabilization
            if delay_seconds > 0:
                t0 = time()
                self._update_progress(progress_callback, progress,
                                    f"Waiting {delay_seconds:.1f}s delay before measurement...")
                self._wait_for_delay(delay_seconds, progress_callback, progress)
                t1 = time()
                self.logger.info(f"[TIMING] Delay wait before ANA_QUERY: {(t1-t0)*1000:.1f}ms (delay from recipe: {delay_seconds:.3f}s)")
            else:
                self.logger.info(f"[TIMING] Delay wait before ANA_QUERY: 0ms (no delay specified in recipe)")
            
            # If automated Ando control, proceed with measurement
            if automated_ando:
                
                # Perform DFB_ANALYSIS and read all results in a single ANA_QUERY call
                # This is much faster than calling read_fwhm(), read_smsr(), and read_peak_wavelength() separately
                t0 = time()
                ando_ctrl._send_command("DFB_ANALYSIS")
                t1 = time()
                self.logger.info(f"[TIMING] Send DFB_ANALYSIS: {(t1-t0)*1000:.1f}ms")
                
                # Read all measurements in a single ANA_QUERY call: SPECWIDTH (FWHM), SMSR, PEAKWL
                t0 = time()
                analysis_results = ando_ctrl.read_all_analysis_results()
                t1 = time()
                self.logger.info(f"[TIMING] Read all analysis results (FWHM, SMSR, Peak WL): {(t1-t0)*1000:.1f}ms")
                
                if analysis_results:
                    fwhm, smsr, peak_wl = analysis_results
                else:
                    fwhm = smsr = peak_wl = None
                    self.logger.warning("Failed to read analysis results")
            else:
                # Manual mode - user performs measurement on device
                sleep(2.0)  # Wait for user to complete measurement
                
                # Try to read anyway
                fwhm = ando_ctrl.read_fwhm()
                smsr = ando_ctrl.read_smsr()
                peak_wl = ando_ctrl.read_peak_wavelength()
            
            if fwhm is None:
                self.logger.warning("Could not read FWHM")
                return None
            
            return MeasurementPoint(
                temperature=temperature,  # Use setpoint, not read temperature
                fwhm=fwhm,
                smsr=smsr,
                peak_wavelength=peak_wl
            )
            
        except Exception as e:
            self.logger.error(f"Error taking measurement: {e}")
            return None
    
    def _take_multiple_measurements_at_temp(self, temperature: float,
                                           arroyo_ctrl: ArroyoController,
                                           ando_ctrl: AndoController,
                                           automated_ando: bool,
                                           continuous_scan: bool,
                                           delay_seconds: float = 0.0,
                                           progress_callback: Optional[Callable] = None,
                                           progress: float = 0.0,
                                           num_measurements: int = 5) -> List[MeasurementPoint]:
        """
        Take multiple measurements at the same temperature (without changing temperature setpoint).
        Used when FWHM exceeds threshold for 2 consecutive increments.
        
        Args:
            temperature: Temperature setpoint (stays constant)
            arroyo_ctrl: Arroyo controller
            ando_ctrl: Ando controller
            automated_ando: Whether Ando is automated
            continuous_scan: Whether continuous scan is enabled
            delay_seconds: Delay between measurements (if needed)
            progress_callback: Progress callback function
            progress: Current progress percentage
            num_measurements: Number of measurements to take (default 5)
        
        Returns:
            List of MeasurementPoint objects
        """
        measurements = []
        
        if not automated_ando:
            self.logger.warning("Cannot take multiple measurements in manual mode")
            return measurements
        
        self.logger.info(f"Taking {num_measurements} measurements at {temperature:.2f}°C (temperature unchanged)")
        
        for i in range(num_measurements):
            if self.abort_requested:
                self.logger.info("Abort requested during multiple measurements")
                break
            
            self._update_progress(progress_callback, progress,
                                f"Multiple measurement {i+1}/{num_measurements} at {temperature:.2f}°C...")
            
            try:
                # If continuous scan is enabled, sweep is already in repeat mode
                # Otherwise, trigger a single sweep for each measurement
                if not continuous_scan:
                    ando_ctrl.trigger_sweep()
                    ando_ctrl.wait_for_sweep_complete(timeout=2.0, is_single_sweep=True)
                
                # Small delay between measurements if not continuous scan
                if not continuous_scan and delay_seconds > 0:
                    sleep(min(delay_seconds, 0.5))  # Cap delay at 0.5s for multiple measurements
                
                # Perform DFB_ANALYSIS and read all results
                ando_ctrl._send_command("DFB_ANALYSIS")
                analysis_results = ando_ctrl.read_all_analysis_results()
                
                if analysis_results:
                    fwhm, smsr, peak_wl = analysis_results
                    measurement = MeasurementPoint(
                        temperature=temperature,
                        fwhm=fwhm,
                        smsr=smsr,
                        peak_wavelength=peak_wl
                    )
                    measurements.append(measurement)
                    self.logger.info(f"Multiple measurement {i+1}/{num_measurements}: FWHM={fwhm:.3f}nm, SMSR={smsr}, PeakWL={peak_wl}")
                else:
                    self.logger.warning(f"Failed to read analysis results for measurement {i+1}/{num_measurements}")
                    
            except Exception as e:
                self.logger.error(f"Error taking multiple measurement {i+1}/{num_measurements}: {e}")
                # Continue with next measurement even if one fails
        
        if measurements:
            self.logger.info(f"Completed {len(measurements)} multiple measurements at {temperature:.2f}°C. Using latest: FWHM={measurements[-1].fwhm:.3f}nm")
        else:
            self.logger.warning("No successful multiple measurements taken")
        
        return measurements
    
    def _update_arroyo_status(self, arroyo_ctrl: ArroyoController) -> dict:
        """
        Read Arroyo status values (non-blocking, handles errors gracefully)
        
        Args:
            arroyo_ctrl: Arroyo controller instance
        
        Returns:
            Dictionary with status values (set_temp, actual_temp, set_current, tec_output, laser_output)
        """
        status = {}
        try:
            status['set_temp'] = arroyo_ctrl.read_set_temperature()
            status['actual_temp'] = arroyo_ctrl.read_temperature()
            status['set_current'] = arroyo_ctrl.read_laser_current()
            status['tec_output'] = arroyo_ctrl.read_output()
            status['laser_output'] = arroyo_ctrl.laser_read_output()
        except Exception as e:
            self.logger.debug(f"Error reading Arroyo status (non-critical): {e}")
        return status
    
    def _evaluate_fwhm_recovery(self, fwhm_history: list, threshold: float, recovery_steps: int = 2) -> bool:
        """
        Evaluate pass/fail based on FWHM recovery logic:
        If FWHM > threshold at any point and doesn't recover (< threshold) in next N increments, FAIL
        
        Args:
            fwhm_history: List of FWHM values (can contain None for failed measurements)
            threshold: FWHM threshold (default 0.3nm)
            recovery_steps: Number of consecutive steps to check for recovery (default 2)
        
        Returns:
            True if passed, False if failed
        """
        if not fwhm_history:
            return True
        
        for i, fwhm in enumerate(fwhm_history):
            if fwhm is None:
                continue  # Skip failed measurements
            
            # If FWHM exceeds threshold
            if fwhm > threshold:
                # Check if it recovers in the next N increments
                recovery_found = False
                for j in range(i + 1, min(i + recovery_steps + 1, len(fwhm_history))):  # Check next N points
                    if j < len(fwhm_history) and fwhm_history[j] is not None:
                        if fwhm_history[j] <= threshold:
                            recovery_found = True
                            break
                
                if not recovery_found:
                    self.logger.warning(f"FWHM recovery check FAILED: FWHM={fwhm:.3f}nm > {threshold:.3f}nm at index {i} and did not recover in next {recovery_steps} increments")
                    return False
        
        return True
    
    def _wait_for_delay(self, delay_seconds: float,
                       progress_callback: Optional[Callable],
                       base_progress: float):
        """Wait for delay period - optimized to not block UI"""
        if delay_seconds <= 0:
            return
        
        elapsed = 0.0
        step = 0.2  # Update every 200ms (reduced frequency for better performance)
        update_interval = 0.5  # Update progress callback every 0.5s
        
        last_update = 0.0
        
        while elapsed < delay_seconds and not self.abort_requested:
            sleep(step)
            elapsed += step
            remaining = delay_seconds - elapsed
            
            # Update progress callback less frequently to reduce overhead
            if progress_callback and (elapsed - last_update) >= update_interval:
                progress_callback(base_progress, f"Waiting... {remaining:.1f}s remaining")
                last_update = elapsed
    
    def abort_test(self):
        """Request test abortion"""
        self.abort_requested = True
        self.logger.info("Abort requested")
    
    def _update_progress(self, callback: Optional[Callable], progress: float, message: str):
        """Update progress via callback"""
        if callback:
            try:
                callback(progress, message)
            except:
                pass
