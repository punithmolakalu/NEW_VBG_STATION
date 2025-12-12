"""
Recipe Creator Tab - Create and save test recipes
"""

import os
import sys
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QLineEdit, QDoubleSpinBox, QSpinBox, QPushButton, QFormLayout,
                             QGroupBox, QCheckBox, QComboBox, QMessageBox, QFileDialog)
from PyQt5.QtCore import Qt

from models.recipe import Recipe, save_recipe, load_recipe, validate_recipe
from models.settings import SettingsManager


class RecipeCreatorTab(QWidget):
    """Tab for creating and saving recipes"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings_manager = SettingsManager()
        self.init_ui()
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        
        # Recipe Name and Load Button
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Recipe Name:"))
        self.recipe_name_edit = QLineEdit()
        self.recipe_name_edit.setPlaceholderText("Enter recipe name")
        name_layout.addWidget(self.recipe_name_edit)
        
        self.load_button = QPushButton("Load Recipe")
        self.load_button.clicked.connect(self.load_recipe)
        name_layout.addWidget(self.load_button)
        layout.addLayout(name_layout)
        
        # Control Parameters Group
        control_group = QGroupBox("Control Parameters")
        control_layout = QFormLayout()
        
        self.min_temp_spin = QDoubleSpinBox()
        self.min_temp_spin.setRange(-50.0, 200.0)
        self.min_temp_spin.setDecimals(1)
        self.min_temp_spin.setSuffix(" °C")
        control_layout.addRow("MIN Temp:", self.min_temp_spin)
        
        self.max_temp_spin = QDoubleSpinBox()
        self.max_temp_spin.setRange(-50.0, 200.0)
        self.max_temp_spin.setDecimals(1)
        self.max_temp_spin.setSuffix(" °C")
        control_layout.addRow("MAX Temp:", self.max_temp_spin)
        
        self.temp_increment_spin = QDoubleSpinBox()
        self.temp_increment_spin.setRange(0.01, 10.0)
        self.temp_increment_spin.setDecimals(2)
        self.temp_increment_spin.setSuffix(" °C")
        self.temp_increment_spin.setValue(0.1)
        control_layout.addRow("Temp Increment:", self.temp_increment_spin)
        
        self.wait_time_spin = QDoubleSpinBox()
        self.wait_time_spin.setRange(0.0, 60000.0)
        self.wait_time_spin.setDecimals(0)
        self.wait_time_spin.setSuffix(" ms")
        control_layout.addRow("Wait Time:", self.wait_time_spin)
        
        self.set_current_spin = QDoubleSpinBox()
        self.set_current_spin.setRange(0.0, 10.0)  # Range in Amps (0 to 10A)
        self.set_current_spin.setDecimals(3)  # 3 decimals for precision (e.g., 0.250A)
        self.set_current_spin.setSuffix(" A")
        control_layout.addRow("Set Current:", self.set_current_spin)
        
        self.use_current_at_rated_check = QCheckBox()
        control_layout.addRow("Use I@Rated_P:", self.use_current_at_rated_check)
        
        self.init_temp_spin = QDoubleSpinBox()
        self.init_temp_spin.setRange(-50.0, 200.0)
        self.init_temp_spin.setDecimals(1)
        self.init_temp_spin.setSuffix(" °C")
        control_layout.addRow("Init Temp:", self.init_temp_spin)
        
        control_group.setLayout(control_layout)
        layout.addWidget(control_group)
        
        # Ando Parameters Group
        ando_group = QGroupBox("Ando Parameters")
        ando_layout = QFormLayout()
        
        self.center_wl_spin = QDoubleSpinBox()
        self.center_wl_spin.setRange(500.0, 1400.0)
        self.center_wl_spin.setDecimals(3)
        self.center_wl_spin.setSuffix(" nm")
        self.center_wl_spin.setValue(785.0)
        ando_layout.addRow("Center WL:", self.center_wl_spin)
        
        self.span_spin = QDoubleSpinBox()
        self.span_spin.setRange(1.0, 10.0)
        self.span_spin.setDecimals(2)
        self.span_spin.setSuffix(" nm")
        self.span_spin.setValue(2.0)
        ando_layout.addRow("Span:", self.span_spin)
        
        self.sampling_spin = QDoubleSpinBox()
        self.sampling_spin.setRange(0.001, 2.0)
        self.sampling_spin.setDecimals(3)
        self.sampling_spin.setSuffix(" nm")
        self.sampling_spin.setValue(0.001)
        ando_layout.addRow("Resolution:", self.sampling_spin)  # Label changed to Resolution (sampling is legacy)
        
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
        ando_layout.addRow("Sensitivity:", self.sensitivity_combo)
        
        self.continuous_scan_check = QCheckBox()
        ando_layout.addRow("Continuous Scan:", self.continuous_scan_check)
        
        ando_group.setLayout(ando_layout)
        layout.addWidget(ando_group)
        
        # Limits Group
        limits_group = QGroupBox("Limits (Pass/Fail Criteria)")
        limits_layout = QFormLayout()
        
        # FWHM
        fwhm_layout = QHBoxLayout()
        self.fwhm_ll_spin = QDoubleSpinBox()
        self.fwhm_ll_spin.setRange(0.0, 10.0)
        self.fwhm_ll_spin.setDecimals(3)
        self.fwhm_ll_spin.setSuffix(" nm")
        self.fwhm_ul_spin = QDoubleSpinBox()
        self.fwhm_ul_spin.setRange(0.0, 10.0)
        self.fwhm_ul_spin.setDecimals(3)
        self.fwhm_ul_spin.setSuffix(" nm")
        self.fwhm_enable_check = QCheckBox()
        fwhm_layout.addWidget(QLabel("LL:"))
        fwhm_layout.addWidget(self.fwhm_ll_spin)
        fwhm_layout.addWidget(QLabel("UL:"))
        fwhm_layout.addWidget(self.fwhm_ul_spin)
        fwhm_layout.addWidget(QLabel("Enable:"))
        fwhm_layout.addWidget(self.fwhm_enable_check)
        fwhm_layout.addStretch()
        limits_layout.addRow("FWHM:", fwhm_layout)
        
        # SMSR
        smsr_layout = QHBoxLayout()
        self.smsr_ll_spin = QDoubleSpinBox()
        self.smsr_ll_spin.setRange(0.0, 100.0)
        self.smsr_ll_spin.setDecimals(1)
        self.smsr_ll_spin.setSuffix(" dB")
        self.smsr_ul_spin = QDoubleSpinBox()
        self.smsr_ul_spin.setRange(0.0, 100.0)
        self.smsr_ul_spin.setDecimals(1)
        self.smsr_ul_spin.setSuffix(" dB")
        self.smsr_enable_check = QCheckBox()
        smsr_layout.addWidget(QLabel("LL:"))
        smsr_layout.addWidget(self.smsr_ll_spin)
        smsr_layout.addWidget(QLabel("UL:"))
        smsr_layout.addWidget(self.smsr_ul_spin)
        smsr_layout.addWidget(QLabel("Enable:"))
        smsr_layout.addWidget(self.smsr_enable_check)
        smsr_layout.addStretch()
        limits_layout.addRow("SMSR:", smsr_layout)
        
        # Delta WL per deg C
        delta_wl_layout = QHBoxLayout()
        self.delta_wl_ll_spin = QDoubleSpinBox()
        self.delta_wl_ll_spin.setRange(-10.0, 10.0)
        self.delta_wl_ll_spin.setDecimals(3)
        self.delta_wl_ll_spin.setSuffix(" nm/°C")
        self.delta_wl_ul_spin = QDoubleSpinBox()
        self.delta_wl_ul_spin.setRange(-10.0, 10.0)
        self.delta_wl_ul_spin.setDecimals(3)
        self.delta_wl_ul_spin.setSuffix(" nm/°C")
        self.delta_wl_enable_check = QCheckBox()
        delta_wl_layout.addWidget(QLabel("LL:"))
        delta_wl_layout.addWidget(self.delta_wl_ll_spin)
        delta_wl_layout.addWidget(QLabel("UL:"))
        delta_wl_layout.addWidget(self.delta_wl_ul_spin)
        delta_wl_layout.addWidget(QLabel("Enable:"))
        delta_wl_layout.addWidget(self.delta_wl_enable_check)
        delta_wl_layout.addStretch()
        limits_layout.addRow("Delta WL per deg C:", delta_wl_layout)
        
        # FWHM Recovery Check Parameters
        fwhm_recovery_layout = QHBoxLayout()
        self.fwhm_recovery_threshold_spin = QDoubleSpinBox()
        self.fwhm_recovery_threshold_spin.setRange(0.0, 10.0)
        self.fwhm_recovery_threshold_spin.setDecimals(3)
        self.fwhm_recovery_threshold_spin.setSuffix(" nm")
        self.fwhm_recovery_threshold_spin.setValue(0.3)  # Default 0.3nm
        self.fwhm_recovery_steps_spin = QSpinBox()
        self.fwhm_recovery_steps_spin.setRange(1, 10)
        self.fwhm_recovery_steps_spin.setValue(2)  # Default 2 steps
        fwhm_recovery_layout.addWidget(QLabel("Threshold:"))
        fwhm_recovery_layout.addWidget(self.fwhm_recovery_threshold_spin)
        fwhm_recovery_layout.addWidget(QLabel("Recovery Steps:"))
        fwhm_recovery_layout.addWidget(self.fwhm_recovery_steps_spin)
        fwhm_recovery_layout.addStretch()
        limits_layout.addRow("FWHM Recovery Check:", fwhm_recovery_layout)
        
        limits_group.setLayout(limits_layout)
        layout.addWidget(limits_group)
        
        # Save Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.save_as_button = QPushButton("Save As...")
        self.save_as_button.clicked.connect(self.save_recipe)
        button_layout.addWidget(self.save_as_button)
        
        self.save_button = QPushButton("Save Recipe")
        self.save_button.clicked.connect(self.save_recipe_overwrite)
        button_layout.addWidget(self.save_button)
        layout.addLayout(button_layout)
        
        # Track current recipe file path
        self.current_recipe_path = None
        
        layout.addStretch()
        self.setLayout(layout)
    
    def load_recipe(self):
        """Load an existing recipe for editing"""
        recipes_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'recipes')
        os.makedirs(recipes_dir, exist_ok=True)
        
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Load Recipe", recipes_dir, "INI Files (*.ini)"
        )
        
        if filepath:
            try:
                recipe = load_recipe(filepath)
                self.current_recipe_path = filepath
                
                # Populate UI fields
                self.recipe_name_edit.setText(recipe.recipe_name)
                self.min_temp_spin.setValue(recipe.min_temp)
                self.max_temp_spin.setValue(recipe.max_temp)
                self.temp_increment_spin.setValue(recipe.temp_increment)
                self.wait_time_spin.setValue(recipe.wait_time_ms)
                self.set_current_spin.setValue(recipe.get_current_amps())  # Convert mA to A for display
                self.use_current_at_rated_check.setChecked(recipe.use_current_at_rated_power)
                self.init_temp_spin.setValue(recipe.init_temp)
                self.center_wl_spin.setValue(recipe.center_wavelength)
                self.span_spin.setValue(recipe.span)
                self.sampling_spin.setValue(getattr(recipe, 'resolution', recipe.sampling))
                self.sensitivity_combo.setCurrentText(getattr(recipe, 'sensitivity', 'MID'))
                self.continuous_scan_check.setChecked(recipe.continuous_scan)
                self.fwhm_ll_spin.setValue(recipe.fwhm_lower_limit)
                self.fwhm_ul_spin.setValue(recipe.fwhm_upper_limit)
                self.fwhm_enable_check.setChecked(recipe.fwhm_enable)
                self.smsr_ll_spin.setValue(recipe.smsr_lower_limit)
                self.smsr_ul_spin.setValue(recipe.smsr_upper_limit)
                self.smsr_enable_check.setChecked(recipe.smsr_enable)
                self.delta_wl_ll_spin.setValue(recipe.delta_wl_per_deg_c_lower_limit)
                self.delta_wl_ul_spin.setValue(recipe.delta_wl_per_deg_c_upper_limit)
                self.delta_wl_enable_check.setChecked(recipe.delta_wl_per_deg_c_enable)
                # FWHM Recovery Check Parameters
                self.fwhm_recovery_threshold_spin.setValue(getattr(recipe, 'fwhm_recovery_threshold', 0.3))
                self.fwhm_recovery_steps_spin.setValue(getattr(recipe, 'fwhm_recovery_steps', 2))
                
                QMessageBox.information(self, "Success", f"Recipe loaded:\n{filepath}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load recipe:\n{str(e)}")
    
    def _create_recipe_object(self) -> Recipe:
        """Create recipe object from UI fields"""
        recipe_name = self.recipe_name_edit.text().strip()
        if not recipe_name:
            raise ValueError("Please enter a recipe name")
        
        return Recipe(
            recipe_name=recipe_name,
            min_temp=self.min_temp_spin.value(),
            max_temp=self.max_temp_spin.value(),
            temp_increment=self.temp_increment_spin.value(),
            wait_time_ms=self.wait_time_spin.value(),
            set_current_ma=self.set_current_spin.value() * 1000.0,  # Convert A to mA for storage
            use_current_at_rated_power=self.use_current_at_rated_check.isChecked(),
            init_temp=self.init_temp_spin.value(),
            center_wavelength=self.center_wl_spin.value(),
            span=self.span_spin.value(),
            sampling=self.sampling_spin.value(),  # Legacy - kept for backward compatibility
            resolution=self.sampling_spin.value(),  # Use same value as sampling (resolution)
            sensitivity=self.sensitivity_combo.currentText(),
            continuous_scan=self.continuous_scan_check.isChecked(),
            fwhm_lower_limit=self.fwhm_ll_spin.value(),
            fwhm_upper_limit=self.fwhm_ul_spin.value(),
            fwhm_enable=self.fwhm_enable_check.isChecked(),
            smsr_lower_limit=self.smsr_ll_spin.value(),
            smsr_upper_limit=self.smsr_ul_spin.value(),
            smsr_enable=self.smsr_enable_check.isChecked(),
            delta_wl_per_deg_c_lower_limit=self.delta_wl_ll_spin.value(),
            delta_wl_per_deg_c_upper_limit=self.delta_wl_ul_spin.value(),
            delta_wl_per_deg_c_enable=self.delta_wl_enable_check.isChecked(),
            fwhm_recovery_threshold=self.fwhm_recovery_threshold_spin.value(),
            fwhm_recovery_steps=self.fwhm_recovery_steps_spin.value()
        )
    
    def save_recipe(self):
        """Save recipe to file (Save As...)"""
        try:
            recipe = self._create_recipe_object()
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
            return
        
        # Validate recipe
        is_valid, error_msg = validate_recipe(recipe)
        if not is_valid:
            QMessageBox.warning(self, "Validation Error", error_msg)
            return
        
        # Get save location
        # Get recipe path from settings
        settings = self.settings_manager.get_settings()
        recipe_path = getattr(settings, 'recipe_default_path', 'recipes')
        
        # Resolve path
        if not os.path.isabs(recipe_path):
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
            else:
                base_path = os.path.dirname(os.path.dirname(__file__))
            recipes_dir = os.path.join(base_path, recipe_path)
        else:
            recipes_dir = recipe_path
        
        os.makedirs(recipes_dir, exist_ok=True)
        
        default_path = os.path.join(recipes_dir, f"{recipe.recipe_name}.ini")
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save Recipe As...", default_path, "INI Files (*.ini)"
        )
        
        if filepath:
            try:
                save_recipe(recipe, filepath)
                self.current_recipe_path = filepath
                QMessageBox.information(self, "Success", f"Recipe saved to:\n{filepath}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save recipe:\n{str(e)}")
    
    def save_recipe_overwrite(self):
        """Save recipe overwriting current file"""
        if not self.current_recipe_path:
            # If no current file, use Save As instead
            self.save_recipe()
            return
        
        try:
            recipe = self._create_recipe_object()
        except ValueError as e:
            QMessageBox.warning(self, "Error", str(e))
            return
        
        # Validate recipe
        is_valid, error_msg = validate_recipe(recipe)
        if not is_valid:
            QMessageBox.warning(self, "Validation Error", error_msg)
            return
        
        try:
            save_recipe(recipe, self.current_recipe_path)
            QMessageBox.information(self, "Success", f"Recipe saved to:\n{self.current_recipe_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save recipe:\n{str(e)}")

