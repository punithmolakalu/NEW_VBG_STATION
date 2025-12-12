"""
Ando OSA Control Tab - Manual control of Ando OSA settings
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QDoubleSpinBox, QPushButton, QGroupBox, QComboBox,
                             QFormLayout, QMessageBox)
from PyQt5.QtCore import Qt, QTimer
import logging

from controllers.ando_controller import AndoController


class AndoControlTab(QWidget):
    """Tab for manual Ando OSA control"""
    
    def __init__(self, ando_controller: AndoController = None, parent=None):
        super().__init__(parent)
        self.ando_controller = ando_controller
        self.logger = logging.getLogger(__name__)
        self.init_ui()
        
        # Timer for reading current values
        self.read_timer = QTimer()
        self.read_timer.timeout.connect(self.read_current_values)
        self.read_timer.start(2000)  # Update every 2 seconds (reduce GPIB queries)
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Wavelength Settings Group
        wavelength_group = QGroupBox("Wavelength Settings")
        wavelength_layout = QFormLayout()
        wavelength_layout.setSpacing(10)
        
        self.center_wl_spin = QDoubleSpinBox()
        self.center_wl_spin.setRange(500.0, 1400.0)
        self.center_wl_spin.setDecimals(3)
        self.center_wl_spin.setSuffix(" nm")
        self.center_wl_spin.setValue(785.0)
        self.center_wl_spin.valueChanged.connect(self.on_center_wl_changed)
        wavelength_layout.addRow("Center Wavelength:", self.center_wl_spin)
        
        self.span_spin = QDoubleSpinBox()
        self.span_spin.setRange(1.0, 10.0)
        self.span_spin.setDecimals(2)
        self.span_spin.setSuffix(" nm")
        self.span_spin.setValue(2.0)
        self.span_spin.valueChanged.connect(self.on_span_changed)
        wavelength_layout.addRow("Span:", self.span_spin)
        
        wavelength_group.setLayout(wavelength_layout)
        layout.addWidget(wavelength_group)
        
        # Resolution & Sensitivity Group
        resolution_group = QGroupBox("Resolution & Sensitivity")
        resolution_layout = QFormLayout()
        resolution_layout.setSpacing(10)
        
        self.resolution_spin = QDoubleSpinBox()
        self.resolution_spin.setRange(0.001, 2.0)
        self.resolution_spin.setDecimals(3)
        self.resolution_spin.setSuffix(" nm")
        self.resolution_spin.setValue(0.001)
        self.resolution_spin.valueChanged.connect(self.on_resolution_changed)
        resolution_layout.addRow("Resolution:", self.resolution_spin)
        
        self.sensitivity_combo = QComboBox()
        self.sensitivity_combo.addItems([
            "NORMAL RANGE HOLD",
            "NORMAL RANGE AUTO",
            "MID",
            "HIGH 1",
            "HIGH 2",
            "HIGH 3"
        ])
        self.sensitivity_combo.setCurrentText("MID")
        self.sensitivity_combo.currentTextChanged.connect(self.on_sensitivity_changed)
        resolution_layout.addRow("Sensitivity:", self.sensitivity_combo)
        
        resolution_group.setLayout(resolution_layout)
        layout.addWidget(resolution_group)
        
        # Trace Settings Group
        trace_group = QGroupBox("Trace Settings")
        trace_layout = QFormLayout()
        trace_layout.setSpacing(10)
        
        self.trace_combo = QComboBox()
        self.trace_combo.addItems(["A", "B", "C"])
        self.trace_combo.setCurrentText("A")
        trace_layout.addRow("Active Trace:", self.trace_combo)
        
        trace_group.setLayout(trace_layout)
        layout.addWidget(trace_group)
        
        # Analysis Mode Group
        analysis_group = QGroupBox("Analysis Mode")
        analysis_layout = QFormLayout()
        analysis_layout.setSpacing(10)
        
        self.analysis_combo = QComboBox()
        self.analysis_combo.addItems([
            "DFB-LD",
            "LED",
            "FP-LD",
            "FILTER (PEAK)",
            "FILTER (BOTTOM)"
        ])
        self.analysis_combo.setCurrentText("DFB-LD")
        self.analysis_combo.currentTextChanged.connect(self.on_analysis_mode_changed)
        analysis_layout.addRow("Analysis Type:", self.analysis_combo)
        
        analysis_group.setLayout(analysis_layout)
        layout.addWidget(analysis_group)
        
        # Sweep Control Group
        sweep_group = QGroupBox("Sweep Control")
        sweep_layout = QFormLayout()
        sweep_layout.setSpacing(10)
        
        self.sweep_mode_combo = QComboBox()
        self.sweep_mode_combo.addItems(["SINGLE", "REPEAT", "AUTO"])
        self.sweep_mode_combo.setCurrentText("SINGLE")
        self.sweep_mode_combo.currentTextChanged.connect(self.on_sweep_mode_changed)
        sweep_layout.addRow("Sweep Mode:", self.sweep_mode_combo)
        
        sweep_button_layout = QHBoxLayout()
        self.trigger_sweep_btn = QPushButton("Trigger Sweep")
        self.trigger_sweep_btn.clicked.connect(self.trigger_sweep)
        self.stop_sweep_btn = QPushButton("Stop Sweep")
        self.stop_sweep_btn.clicked.connect(self.stop_sweep)
        sweep_button_layout.addWidget(self.trigger_sweep_btn)
        sweep_button_layout.addWidget(self.stop_sweep_btn)
        sweep_layout.addRow("", sweep_button_layout)
        
        sweep_group.setLayout(sweep_layout)
        layout.addWidget(sweep_group)
        
        # Current Values Display
        values_group = QGroupBox("Current Values")
        values_layout = QFormLayout()
        values_layout.setSpacing(10)
        
        self.current_center_label = QLabel("--")
        values_layout.addRow("Center WL:", self.current_center_label)
        
        self.current_span_label = QLabel("--")
        values_layout.addRow("Span:", self.current_span_label)
        
        self.current_resolution_label = QLabel("--")
        values_layout.addRow("Resolution:", self.current_resolution_label)
        
        self.current_sensitivity_label = QLabel("--")
        values_layout.addRow("Sensitivity:", self.current_sensitivity_label)
        
        self.current_analysis_label = QLabel("--")
        values_layout.addRow("Analysis Mode:", self.current_analysis_label)
        
        values_group.setLayout(values_layout)
        layout.addWidget(values_group)
        
        # Apply Recipe Settings Button
        # Note: This button applies settings from a loaded recipe in the Test Execution tab
        # You must first load a recipe in the Test Execution tab before using this button
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.apply_recipe_btn = QPushButton("Apply Recipe Settings")
        self.apply_recipe_btn.setObjectName("run_button")
        self.apply_recipe_btn.setToolTip("Apply settings from a recipe loaded in the Test Execution tab")
        self.apply_recipe_btn.clicked.connect(self.apply_recipe_settings)
        button_layout.addWidget(self.apply_recipe_btn)
        layout.addLayout(button_layout)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def set_ando_controller(self, controller: AndoController):
        """Set the Ando controller reference"""
        self.ando_controller = controller
        self.read_current_values()
    
    def on_center_wl_changed(self, value):
        """Handle center wavelength change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                # Use controller method directly (device returns self, but use controller for clarity)
                if self.ando_controller.set_center_wavelength(value):
                    self.logger.info(f"Set center wavelength to {value} nm")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set center wavelength:\n{str(e)}")
    
    def on_span_changed(self, value):
        """Handle span change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                if self.ando_controller.set_span(value):
                    self.logger.info(f"Set span to {value} nm")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set span:\n{str(e)}")
    
    def on_resolution_changed(self, value):
        """Handle resolution change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                if self.ando_controller.set_resolution(value):
                    self.logger.info(f"Set resolution to {value} nm")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set resolution:\n{str(e)}")
    
    def on_sensitivity_changed(self, text):
        """Handle sensitivity mode change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                if self.ando_controller.set_sensitivity(text):
                    self.logger.info(f"Set sensitivity to {text}")
                else:
                    QMessageBox.warning(self, "Error", f"Failed to set sensitivity to {text}")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set sensitivity:\n{str(e)}")
    
    def on_analysis_mode_changed(self, text):
        """Handle analysis mode change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                # Use GPIB commands directly
                from ando.utils.gpib_commands import get_command
                mode_map = {
                    "DFB-LD": "DFB_ANALYSIS",
                    "LED": "LED_ANALYSIS",
                    "FP-LD": "FP_ANALYSIS"
                }
                if text in mode_map:
                    cmd, _ = get_command(mode_map[text])
                    if self.ando_controller.device and self.ando_controller.device.instrument:
                        self.ando_controller.device.instrument.write(cmd)
                        self.logger.info(f"Set analysis mode to {text}")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set analysis mode:\n{str(e)}")
    
    def on_sweep_mode_changed(self, text):
        """Handle sweep mode change"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                if text == "REPEAT":
                    self.ando_controller.set_repeat_mode(True)
                elif text == "SINGLE":
                    self.ando_controller.set_repeat_mode(False)
                elif text == "AUTO":
                    # Send AUTO command directly
                    from ando.utils.gpib_commands import get_command
                    cmd, _ = get_command("AUTO_SWEEP")
                    if self.ando_controller.device and self.ando_controller.device.instrument:
                        self.ando_controller.device.instrument.write(cmd)
                self.logger.info(f"Set sweep mode to {text}")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to set sweep mode:\n{str(e)}")
    
    def trigger_sweep(self):
        """Trigger a sweep"""
        if self.ando_controller and self.ando_controller.connected:
            try:
                # Get current sweep mode and trigger accordingly
                current_mode = self.sweep_mode_combo.currentText()
                if current_mode == "SINGLE":
                    if self.ando_controller.trigger_sweep():
                        self.logger.info("Triggered single sweep")
                    else:
                        QMessageBox.warning(self, "Error", "Failed to trigger sweep")
                elif current_mode == "REPEAT":
                    if self.ando_controller.set_repeat_mode(True):
                        self.logger.info("Started repeat sweep")
                    else:
                        QMessageBox.warning(self, "Error", "Failed to start repeat sweep")
                elif current_mode == "AUTO":
                    from ando.utils.gpib_commands import get_command
                    cmd, _ = get_command("AUTO_SWEEP")
                    if self.ando_controller.device and self.ando_controller.device.instrument:
                        self.ando_controller.device.instrument.write(cmd)
                        self.logger.info("Triggered auto sweep")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to trigger sweep:\n{str(e)}")
    
    def stop_sweep(self):
        """Stop sweep"""
        if self.ando_controller and self.ando_controller.connected:
            if self.ando_controller.device:
                try:
                    from ando.utils.gpib_commands import get_command
                    cmd, _ = get_command("STOP_SWEEP")
                    self.ando_controller.device.instrument.write(cmd)
                except Exception as e:
                    QMessageBox.warning(self, "Error", f"Failed to stop sweep:\n{str(e)}")
    
    def read_current_values(self):
        """Read current values from instrument"""
        if not self.ando_controller or not self.ando_controller.connected:
            # Clear display if not connected
            self.current_center_label.setText("--")
            self.current_span_label.setText("--")
            self.current_resolution_label.setText("--")
            self.current_sensitivity_label.setText("--")
            self.current_analysis_label.setText("--")
            return
        
        try:
            # Read center wavelength
            center_wl = self.ando_controller.get_center_wavelength()
            if center_wl is not None:
                self.current_center_label.setText(f"{center_wl:.3f} nm")
                # Update spinbox if not being edited
                if not self.center_wl_spin.hasFocus():
                    self.center_wl_spin.blockSignals(True)
                    self.center_wl_spin.setValue(center_wl)
                    self.center_wl_spin.blockSignals(False)
            else:
                self.current_center_label.setText("--")
            
            # Read span
            span = self.ando_controller.get_span()
            if span is not None:
                self.current_span_label.setText(f"{span:.2f} nm")
                if not self.span_spin.hasFocus():
                    self.span_spin.blockSignals(True)
                    self.span_spin.setValue(span)
                    self.span_spin.blockSignals(False)
            else:
                self.current_span_label.setText("--")
            
            # Read resolution
            resolution = self.ando_controller.get_resolution()
            if resolution is not None:
                self.current_resolution_label.setText(f"{resolution:.3f} nm")
                if not self.resolution_spin.hasFocus():
                    self.resolution_spin.blockSignals(True)
                    self.resolution_spin.setValue(resolution)
                    self.resolution_spin.blockSignals(False)
            else:
                self.current_resolution_label.setText("--")
            
            # Read sensitivity - try to query current sensitivity
            if self.ando_controller.device and self.ando_controller.device.instrument:
                try:
                    from ando.utils.gpib_commands import get_command
                    cmd, is_query = get_command("SENSITIVITY_QUERY")
                    if is_query:
                        sens_response = self.ando_controller.device.instrument.query(cmd)
                        if sens_response:
                            # Parse response and map to display name
                            sens_str = sens_response.strip().upper()
                            if "NORMAL" in sens_str or "HOLD" in sens_str:
                                self.current_sensitivity_label.setText("NORMAL RANGE HOLD")
                            elif "AUTO" in sens_str:
                                self.current_sensitivity_label.setText("NORMAL RANGE AUTO")
                            elif "MID" in sens_str:
                                self.current_sensitivity_label.setText("MID")
                            elif "HIGH 1" in sens_str or "HI1" in sens_str:
                                self.current_sensitivity_label.setText("HIGH 1")
                            elif "HIGH 2" in sens_str or "HI2" in sens_str:
                                self.current_sensitivity_label.setText("HIGH 2")
                            elif "HIGH 3" in sens_str or "HI3" in sens_str:
                                self.current_sensitivity_label.setText("HIGH 3")
                except Exception as e:
                    # Silently fail - sensitivity query may not be available
                    pass
            
            # Read analysis mode
            if self.ando_controller.device and self.ando_controller.device.instrument:
                try:
                    analysis_mode = self.ando_controller.device.instrument.query("ANALYSIS?")
                    if analysis_mode:
                        mode_str = analysis_mode.strip().upper()
                        # Map response to display name
                        if "DFB" in mode_str:
                            self.current_analysis_label.setText("DFB-LD")
                        elif "LED" in mode_str:
                            self.current_analysis_label.setText("LED")
                        elif "FP" in mode_str:
                            self.current_analysis_label.setText("FP-LD")
                        else:
                            self.current_analysis_label.setText(mode_str)
                except Exception as e:
                    # Silently fail - analysis query may not be available
                    pass
                    
        except Exception as e:
            # Silently fail - instrument may not be connected
            pass
    
    def apply_recipe_settings(self):
        """
        Apply settings from current recipe loaded in Test Execution tab.
        
        This function:
        1. Gets the recipe from the Test Execution tab
        2. Applies center wavelength, span, resolution, and sweep mode from the recipe
        3. Updates the UI spinboxes to match the applied settings
        
        Note: You must first load a recipe in the Test Execution tab before using this button.
        """
        # Get recipe from test execution tab
        main_window = self.parent()
        while main_window and not hasattr(main_window, 'test_execution_tab'):
            main_window = main_window.parent()
        
        if main_window and hasattr(main_window, 'test_execution_tab'):
            recipe = main_window.test_execution_tab.current_recipe
            if recipe:
                # Apply recipe settings
                if self.ando_controller and self.ando_controller.connected:
                    # Get center wavelength from recipe or use default
                    center_wl = recipe.center_wavelength if hasattr(recipe, 'center_wavelength') and recipe.center_wavelength > 0 else 785.0
                    
                    # Get resolution (use resolution field if available, fallback to sampling for backward compatibility)
                    resolution = getattr(recipe, 'resolution', recipe.sampling) if hasattr(recipe, 'resolution') else recipe.sampling
                    if resolution <= 0:
                        resolution = 0.001  # Default resolution
                    
                    # Get sensitivity (default to MID if not set)
                    sensitivity = getattr(recipe, 'sensitivity', 'MID') if hasattr(recipe, 'sensitivity') else 'MID'
                    
                    # Apply settings
                    success = True
                    if not self.ando_controller.configure_sweep(center_wl, recipe.span, resolution):
                        success = False
                    
                    if not self.ando_controller.set_sensitivity(sensitivity):
                        success = False
                    
                    if not self.ando_controller.set_repeat_mode(recipe.continuous_scan):
                        success = False
                    
                    # Update UI spinboxes
                    self.center_wl_spin.blockSignals(True)
                    self.center_wl_spin.setValue(center_wl)
                    self.center_wl_spin.blockSignals(False)
                    
                    self.span_spin.blockSignals(True)
                    self.span_spin.setValue(recipe.span)
                    self.span_spin.blockSignals(False)
                    
                    self.resolution_spin.blockSignals(True)
                    self.resolution_spin.setValue(resolution)
                    self.resolution_spin.blockSignals(False)
                    
                    self.sensitivity_combo.blockSignals(True)
                    self.sensitivity_combo.setCurrentText(sensitivity)
                    self.sensitivity_combo.blockSignals(False)
                    
                    if recipe.continuous_scan:
                        self.sweep_mode_combo.setCurrentText("REPEAT")
                    else:
                        self.sweep_mode_combo.setCurrentText("SINGLE")
                    
                    if success:
                        QMessageBox.information(self, "Settings Applied", 
                                              f"Applied recipe settings:\n"
                                              f"Center WL: {center_wl:.3f} nm\n"
                                              f"Span: {recipe.span} nm\n"
                                              f"Resolution: {resolution:.3f} nm\n"
                                              f"Sensitivity: {sensitivity}\n"
                                              f"Continuous Scan: {recipe.continuous_scan}")
                    else:
                        QMessageBox.warning(self, "Partial Success", 
                                          "Some settings may not have been applied correctly.")
                else:
                    QMessageBox.warning(self, "Error", "Ando OSA not connected")
            else:
                QMessageBox.warning(self, "Error", "No recipe loaded")
        else:
            QMessageBox.warning(self, "Error", "Could not access recipe")

