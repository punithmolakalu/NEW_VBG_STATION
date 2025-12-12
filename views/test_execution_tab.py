"""
Test Execution Tab - Main interface for running tests
"""

import os
import sys
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QDoubleSpinBox, QPushButton, QGroupBox, QCheckBox,
                             QComboBox, QProgressBar, QTextEdit, QFileDialog,
                             QMessageBox, QSizePolicy, QDialog, QMainWindow)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QPalette, QColor
from views.status_update_worker import StatusUpdateWorker

from models.recipe import Recipe, load_recipe
from models.database import DatabaseManager
from models.measurement import PassFailCriteria
from models.settings import SettingsManager
from controllers.arroyo_controller import ArroyoController
from controllers.ando_controller import AndoController
from controllers.omnicure_controller import OmnicureController
from controllers.test_execution import TestExecutionController
from utils.plotting import PlotWidget
from views.metadata_dialog import MetadataDialog


class TestExecutionThread(QThread):
    """Thread for executing test to prevent GUI freezing"""
    progress_updated = pyqtSignal(float, str)
    measurement_taken = pyqtSignal(object)
    test_completed = pyqtSignal(object)
    error_occurred = pyqtSignal(str)
    arroyo_status_updated = pyqtSignal(dict)  # Signal for Arroyo status updates
    
    def __init__(self, recipe, metadata, arroyo_ctrl, ando_ctrl, db_manager, auto_center_wavelength=True):
        super().__init__()
        self.recipe = recipe
        self.metadata = metadata
        self.arroyo_ctrl = arroyo_ctrl
        self.ando_ctrl = ando_ctrl
        self.db_manager = db_manager
        self.auto_center_wavelength = auto_center_wavelength
        self.execution_ctrl = TestExecutionController()
    
    def run(self):
        """Execute test in thread"""
        try:
            # Create test record in database
            test_id = None
            if self.db_manager and self.db_manager.is_connected():
                test_id = self.db_manager.create_test_record(self.metadata, self.recipe)
                if test_id:
                    self.metadata['test_id'] = test_id
            
            # Execute test
            test_run = self.execution_ctrl.execute_test(
                self.recipe,
                self.metadata,
                self.arroyo_ctrl,
                self.ando_ctrl,
                progress_callback=self._progress_callback,
                measurement_callback=self._measurement_callback,
                status_callback=self._status_callback,
                auto_center_wavelength=self.auto_center_wavelength
            )
            
            # Log measurements to database
            if test_id and self.db_manager.is_connected():
                for measurement in test_run.measurements:
                    self.db_manager.log_measurement(
                        test_id,
                        measurement.temperature,
                        measurement.fwhm,
                        measurement.smsr,
                        measurement.peak_wavelength
                    )
                
                # Update test status
                self.db_manager.update_test_status(
                    test_id,
                    test_run.status,
                    test_run.pass_fail
                )
            
            test_run.test_id = test_id
            self.test_completed.emit(test_run)
            
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def _progress_callback(self, progress, message):
        """Progress callback"""
        self.progress_updated.emit(progress, message)
    
    def _measurement_callback(self, measurement):
        """Measurement callback"""
        self.measurement_taken.emit(measurement)
    
    def _status_callback(self, status_dict: dict):
        """Status callback"""
        self.arroyo_status_updated.emit(status_dict)
    
    def abort(self):
        """Abort test execution"""
        self.execution_ctrl.abort_test()


class TestExecutionTab(QWidget):
    """Main test execution interface"""
    
    # Signal emitted when Ando controller is ready
    ando_controller_ready = pyqtSignal(object)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.main_window_ref = None  # Reference to main window (set by main_window)
        
        # Controllers
        self.arroyo_ctrl = None
        self.ando_ctrl = None
        self.omnicure_ctrl = None
        self.settings_manager = SettingsManager()
        self.db_manager = None
        
        # Camera window reference
        self.camera_window = None
        
        # Power meter controller
        self.power_meter_ctrl = None
        self.power_update_timer = None
        
        # Test execution
        self.test_thread = None
        self.current_recipe = None
        self.test_metadata = None
        self.vbg_start_time = None  # Timestamp when "Start NEW VBG" is pressed
        self.stability_test_start_time = None  # Timestamp when "RUN" is pressed
        
        # Status update timer (kept for backward compatibility, but async worker is used instead)
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self.update_instrument_status)
        # Don't start timer - will use async worker instead
        
        # Async status update worker
        self.status_worker = None
        
        self.init_ui()
        self.connect_instruments()
    
    def init_ui(self):
        """Initialize UI"""
        main_layout = QVBoxLayout()
        
        # Manual Control Section
        manual_group = QGroupBox("Manual Control")
        manual_layout = QVBoxLayout()
        
        # TEC Control
        tec_layout = QHBoxLayout()
        tec_layout.addWidget(QLabel("TEC Setpoint:"))
        self.tec_setpoint_spin = QDoubleSpinBox()
        self.tec_setpoint_spin.setRange(-50.0, 200.0)
        self.tec_setpoint_spin.setDecimals(1)
        self.tec_setpoint_spin.setSuffix(" °C")
        self.tec_setpoint_spin.setValue(25.0)
        self.tec_setpoint_spin.valueChanged.connect(self.on_tec_setpoint_changed)
        tec_layout.addWidget(self.tec_setpoint_spin)
        
        self.tec_plus_btn = QPushButton("+0.1")
        self.tec_plus_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.tec_plus_btn.clicked.connect(lambda: self.tec_setpoint_spin.setValue(
            self.tec_setpoint_spin.value() + 0.1))
        self.tec_minus_btn = QPushButton("-0.1")
        self.tec_minus_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.tec_minus_btn.clicked.connect(lambda: self.tec_setpoint_spin.setValue(
            self.tec_setpoint_spin.value() - 0.1))
        tec_layout.addWidget(self.tec_plus_btn)
        tec_layout.addWidget(self.tec_minus_btn)
        manual_layout.addLayout(tec_layout)
        
        # Laser Current Control (displayed in mA)
        current_layout = QHBoxLayout()
        current_layout.addWidget(QLabel("Laser Current:"))
        self.laser_current_spin = QDoubleSpinBox()
        self.laser_current_spin.setRange(0.0, 10000.0)  # Range in mA (0 to 10000 mA = 0 to 10A)
        self.laser_current_spin.setDecimals(0)  # No decimals for mA display
        self.laser_current_spin.setSuffix(" mA")
        self.laser_current_spin.setValue(0.0)
        self.laser_current_spin.valueChanged.connect(self.on_laser_current_changed)
        current_layout.addWidget(self.laser_current_spin)
        
        # Increment/decrement buttons: +1mA, -1mA, +10mA, -10mA, +50mA, -50mA
        self.current_plus_1_btn = QPushButton("+1")
        self.current_plus_1_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_plus_1_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() + 1.0))
        self.current_minus_1_btn = QPushButton("-1")
        self.current_minus_1_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_minus_1_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() - 1.0))
        self.current_plus_10_btn = QPushButton("+10")
        self.current_plus_10_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_plus_10_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() + 10.0))
        self.current_minus_10_btn = QPushButton("-10")
        self.current_minus_10_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_minus_10_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() - 10.0))
        self.current_plus_50_btn = QPushButton("+50")
        self.current_plus_50_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_plus_50_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() + 50.0))
        self.current_minus_50_btn = QPushButton("-50")
        self.current_minus_50_btn.setFixedSize(50, 30)  # Fixed size to prevent resizing
        self.current_minus_50_btn.clicked.connect(lambda: self.laser_current_spin.setValue(
            self.laser_current_spin.value() - 50.0))
        current_layout.addWidget(self.current_plus_1_btn)
        current_layout.addWidget(self.current_minus_1_btn)
        current_layout.addWidget(self.current_plus_10_btn)
        current_layout.addWidget(self.current_minus_10_btn)
        current_layout.addWidget(self.current_plus_50_btn)
        current_layout.addWidget(self.current_minus_50_btn)
        manual_layout.addLayout(current_layout)
        
        # TEC and Laser Enable with UV Cure box on the right
        # Create a container layout for TEC and Laser rows with UV Cure box
        tec_laser_uv_container = QHBoxLayout()
        
        # Left side: TEC and Laser in horizontal layout (same row)
        tec_laser_row = QHBoxLayout()
        tec_laser_row.setSpacing(20)  # Space between TEC and Laser
        
        # TEC Enable/Disable
        tec_enable_layout = QHBoxLayout()
        tec_enable_layout.addWidget(QLabel("TEC:"))
        self.tec_enable_btn = QPushButton("Enable TEC")
        self.tec_enable_btn.setCheckable(True)
        self.tec_enable_btn.clicked.connect(self.on_tec_enable_changed)
        tec_enable_layout.addWidget(self.tec_enable_btn)
        
        # TEC Status Indicator - Circular, with ON/OFF text
        self.tec_indicator = QLabel("OFF")
        self.tec_indicator.setAlignment(Qt.AlignCenter)
        self._update_tec_indicator(False)  # Initialize as OFF
        self.tec_indicator.setFixedSize(60, 60)  # Reduced size (60x60px)
        tec_enable_layout.addWidget(self.tec_indicator)
        tec_laser_row.addLayout(tec_enable_layout)
        
        # Laser Enable/Disable (moved to same row as TEC with spacing)
        laser_enable_layout = QHBoxLayout()
        laser_enable_layout.addWidget(QLabel("Laser:"))
        self.laser_enable_btn = QPushButton("Enable Laser")
        self.laser_enable_btn.setCheckable(True)
        self.laser_enable_btn.clicked.connect(self.on_laser_enable_changed)
        laser_enable_layout.addWidget(self.laser_enable_btn)
        
        # Laser Status Indicator - Circular, with ON/OFF text
        self.laser_indicator = QLabel("OFF")
        self.laser_indicator.setAlignment(Qt.AlignCenter)
        self._update_laser_indicator(False)  # Initialize as OFF
        self.laser_indicator.setFixedSize(60, 60)  # Reduced size (60x60px)
        laser_enable_layout.addWidget(self.laser_indicator)
        tec_laser_row.addLayout(laser_enable_layout)
        
        tec_laser_row.addStretch()
        
        # Add TEC/Laser row to container
        tec_laser_uv_container.addLayout(tec_laser_row)
        tec_laser_uv_container.addStretch()
        
        # Camera Window button before UV Cure box
        self.camera_window_btn = QPushButton("Camera Window")
        self.camera_window_btn.clicked.connect(self.open_camera_window)
        tec_laser_uv_container.addWidget(self.camera_window_btn)
        
        # Add spacing between Camera Window and UV Cure box
        tec_laser_uv_container.addSpacing(20)
        
        # Right side: UV Cure box
        uv_cure_group = QGroupBox("UV Cure")
        uv_cure_layout = QVBoxLayout()
        uv_cure_layout.setSpacing(5)
        uv_cure_layout.setContentsMargins(10, 10, 10, 10)
        
        # First row: First Cure and Second Cure buttons
        first_row = QHBoxLayout()
        first_row.setSpacing(5)
        self.uv_first_cure_btn = QPushButton("First Cure")
        self.uv_first_cure_btn.setStyleSheet("background-color: #6b7280; color: white; font-weight: bold; padding: 8px;")
        self.uv_first_cure_btn.clicked.connect(self.on_uv_first_cure)
        first_row.addWidget(self.uv_first_cure_btn)
        
        self.uv_second_cure_btn = QPushButton("Second Cure")
        self.uv_second_cure_btn.setStyleSheet("background-color: #6b7280; color: white; font-weight: bold; padding: 8px;")
        self.uv_second_cure_btn.clicked.connect(self.on_uv_second_cure)
        first_row.addWidget(self.uv_second_cure_btn)
        uv_cure_layout.addLayout(first_row)
        
        # Second row: Stop button
        second_row = QHBoxLayout()
        second_row.setSpacing(5)
        self.uv_stop_btn = QPushButton("STOP CURE")
        self.uv_stop_btn.setStyleSheet("background-color: #6b7280; color: white; font-weight: bold; padding: 8px;")
        self.uv_stop_btn.clicked.connect(self.on_uv_stop_cure)
        second_row.addWidget(self.uv_stop_btn)
        uv_cure_layout.addLayout(second_row)
        
        uv_cure_group.setLayout(uv_cure_layout)
        uv_cure_group.setFixedWidth(250)  # Fixed width for the UV Cure box
        tec_laser_uv_container.addWidget(uv_cure_group)
        
        manual_layout.addLayout(tec_laser_uv_container)
        
        # Max Settings (moved to where Laser row was)
        max_settings_layout = QHBoxLayout()
        max_settings_layout.addWidget(QLabel("Max Temp:"))
        self.max_temp_spin = QDoubleSpinBox()
        self.max_temp_spin.setRange(0.0, 200.0)
        self.max_temp_spin.setDecimals(1)
        self.max_temp_spin.setSuffix(" °C")
        self.max_temp_spin.setValue(50.0)
        self.max_temp_spin.valueChanged.connect(self.on_max_temp_changed)
        max_settings_layout.addWidget(self.max_temp_spin)
        
        max_settings_layout.addWidget(QLabel("Max Current:"))
        self.max_current_spin = QDoubleSpinBox()
        self.max_current_spin.setRange(0.0, 10000.0)  # 0 to 10000 mA
        self.max_current_spin.setDecimals(0)  # No decimals for mA
        self.max_current_spin.setSuffix(" mA")
        self.max_current_spin.setValue(500.0)  # Default 500 mA
        self.max_current_spin.valueChanged.connect(self.on_max_current_changed)
        max_settings_layout.addWidget(self.max_current_spin)
        max_settings_layout.addStretch()
        manual_layout.addLayout(max_settings_layout)
        
        # Instrument Status - evenly distributed across full row width
        status_layout = QHBoxLayout()
        status_layout.setSpacing(10)  # Spacing between items
        
        self.temp_label = QLabel("TEC Temp: --")
        status_layout.addWidget(self.temp_label, 1)  # Stretch factor 1
        
        self.current_label = QLabel("Laser Current: --")
        status_layout.addWidget(self.current_label, 1)  # Stretch factor 1
        
        self.power_label = QLabel("Laser Power: --")
        status_layout.addWidget(self.power_label, 1)  # Stretch factor 1
        
        # Power meter display
        power_meter_container = QHBoxLayout()
        power_meter_container.setSpacing(5)
        power_meter_label = QLabel("Power:")
        power_meter_container.addWidget(power_meter_label)
        self.power_display = QLabel("--- mW")
        self.power_display.setStyleSheet("font-size: 14px; font-weight: bold; padding: 5px;")
        power_meter_container.addWidget(self.power_display)
        
        # Create a widget to hold the power meter container
        power_meter_widget = QWidget()
        power_meter_widget.setLayout(power_meter_container)
        status_layout.addWidget(power_meter_widget, 1)  # Stretch factor 1
        manual_layout.addLayout(status_layout)
        
        # Ando Control Toggle
        ando_layout = QHBoxLayout()
        self.ando_auto_check = QCheckBox("Enable Automated Ando Control")
        self.ando_auto_check.setChecked(True)
        ando_layout.addWidget(self.ando_auto_check)
        manual_layout.addLayout(ando_layout)
        
        manual_group.setLayout(manual_layout)
        main_layout.addWidget(manual_group)
        
        # Container for Start NEW VBG, RUN/STOP rows and Status Log
        control_exec_log_container = QHBoxLayout()
        
        # Left side: Vertical container for both rows
        left_side = QVBoxLayout()
        left_side.setSpacing(10)
        
        # Metadata and Recipe Selection (Start NEW VBG row)
        control_layout = QHBoxLayout()
        self.start_button = QPushButton("Start NEW VBG in Station")
        self.start_button.clicked.connect(self.start_new_vbg)
        control_layout.addWidget(self.start_button)
        
        control_layout.addWidget(QLabel("Recipe:"))
        self.recipe_combo = QComboBox()
        self.recipe_combo.setMinimumWidth(200)
        self.refresh_recipes()
        control_layout.addWidget(self.recipe_combo)
        
        self.browse_recipe_btn = QPushButton("Browse...")
        self.browse_recipe_btn.clicked.connect(self.browse_recipe)
        control_layout.addWidget(self.browse_recipe_btn)
        
        control_layout.addStretch()
        left_side.addLayout(control_layout)
        
        # Test Execution Controls (RUN/STOP row)
        exec_layout = QHBoxLayout()
        self.run_button = QPushButton("RUN")
        self.run_button.setObjectName("run_button")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.run_test)
        exec_layout.addWidget(self.run_button)
        
        self.stop_button = QPushButton("STOP")
        self.stop_button.setObjectName("stop_button")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_test)
        exec_layout.addWidget(self.stop_button)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        exec_layout.addWidget(self.progress_bar)
        left_side.addLayout(exec_layout)
        
        # Add left side to container
        control_exec_log_container.addLayout(left_side)
        
        # Add spacing between controls and Status Log
        control_exec_log_container.addSpacing(20)
        
        # Right side: Status Log (spans both rows)
        log_group = QGroupBox("Status Log")
        log_layout = QVBoxLayout()
        self.status_log = QTextEdit()
        self.status_log.setReadOnly(True)
        # Remove maximum height constraint so it can span both rows
        log_layout.addWidget(self.status_log)
        log_group.setLayout(log_layout)
        log_group.setMinimumWidth(400)  # Set minimum width for Status Log
        control_exec_log_container.addWidget(log_group)
        
        main_layout.addLayout(control_exec_log_container)
        
        # Additional Instrument Controls
        instrument_layout = QHBoxLayout()
        
        instrument_layout.addStretch()
        
        main_layout.addLayout(instrument_layout)
        
        # Plotting Area
        plot_group = QGroupBox("FWHM vs Temperature")
        plot_layout = QVBoxLayout()
        plot_layout.setContentsMargins(5, 5, 5, 5)
        plot_layout.setSpacing(0)  # Remove spacing between rows
        self.plot_widget = PlotWidget()
        plot_layout.addWidget(self.plot_widget)
        plot_group.setLayout(plot_layout)
        main_layout.addWidget(plot_group)
        
        self.setLayout(main_layout)
        
        # Status updates now handled by async worker (started in connect_instruments)
        # Timer kept for backward compatibility but not started
    
    def connect_instruments(self):
        """Connect to instruments"""
        settings = self.settings_manager.get_settings()
        
        # Check if Arroyo communication is enabled (from main window)
        arroyo_comm_enabled = True  # Default to enabled
        if self.main_window_ref and hasattr(self.main_window_ref, 'arroyo_communication_enabled'):
            arroyo_comm_enabled = self.main_window_ref.arroyo_communication_enabled
        
        # Connect Arroyo only if communication is enabled
        if arroyo_comm_enabled:
            self.arroyo_ctrl = ArroyoController(
                simulation_mode=settings.arroyo_simulation,
                mode=settings.arroyo_mode,
                port=settings.arroyo_port if settings.arroyo_port else None,
                tec_port=settings.arroyo_tec_port if settings.arroyo_tec_port else None,
                laser_port=settings.arroyo_laser_port if settings.arroyo_laser_port else None
            )
            if self.arroyo_ctrl.connect():
                mode_str = "Simulation" if settings.arroyo_simulation else "Hardware"
                self.log_status(f"Connected to Arroyo ({mode_str})")
                
                # Start async status update worker
                self.start_status_worker()
                
                # Apply max laser current limit from settings (already in mA)
                self.max_current_spin.setValue(settings.max_laser_current_ma)
                self.on_max_current_changed(settings.max_laser_current_ma)
            else:
                self.log_status("Failed to connect to Arroyo")
                self.stop_status_worker()
        else:
            # Communication disabled - don't connect
            self.arroyo_ctrl = None
            self.log_status("Arroyo communication disabled - manual control mode")
            self.stop_status_worker()
        
        # Connect Ando
        ando_gpib = settings.ando_gpib_address if settings.ando_gpib_address else None
        self.ando_ctrl = AndoController(
            simulation_mode=settings.ando_simulation,
            gpib_address=ando_gpib
        )
        if self.ando_ctrl.connect():
            mode_str = "Simulation" if settings.ando_simulation else "Hardware"
            self.log_status(f"Connected to Ando OSA ({mode_str})")
            # Emit signal for Ando control tab
            self.ando_controller_ready.emit(self.ando_ctrl)
        else:
            self.log_status("Ando OSA not connected - manual mode available")
        
        # Update main window status bar after connections
        self._update_main_window_status()
        
        # Connect Omnicure
        if getattr(settings, 'omnicure_enabled', True):
            self.omnicure_ctrl = OmnicureController(
                simulation_mode=getattr(settings, 'omnicure_simulation', False),
                port=getattr(settings, 'omnicure_port', None) if getattr(settings, 'omnicure_port', None) else None
            )
            if self.omnicure_ctrl.connect():
                mode_str = "Simulation" if getattr(settings, 'omnicure_simulation', False) else "Hardware"
                port_str = getattr(settings, 'omnicure_port', 'Auto') or 'Auto'
                self.log_status(f"Connected to Omnicure ({mode_str}) on {port_str}")
            else:
                self.log_status("Omnicure not connected")
        else:
            self.omnicure_ctrl = None
            self.log_status("Omnicure disabled")
        
        # Connect Database
        if settings.database_enabled:
            # Disconnect existing connection if any
            if self.db_manager and self.db_manager.is_connected():
                self.db_manager.disconnect()
            
            self.db_manager = DatabaseManager(
                server=settings.database_server,
                database=settings.database_name
            )
            if self.db_manager.connect():
                self.log_status(f"Connected to database: {settings.database_server}/{settings.database_name}")
            else:
                self.log_status("Database connection failed - data will not be logged")
        else:
            if self.db_manager and self.db_manager.is_connected():
                self.db_manager.disconnect()
            self.db_manager = None
            self.log_status("Database logging disabled")
        
        # Update Omnicure control tab if available
        if self.omnicure_ctrl and self.main_window_ref:
            if hasattr(self.main_window_ref, 'omnicure_control_tab'):
                self.main_window_ref.omnicure_control_tab.set_omnicure_controller(self.omnicure_ctrl)
    
    def refresh_recipes(self):
        """Refresh recipe list from config.ini path"""
        self.recipe_combo.clear()
        
        # Get recipe path from settings
        settings = self.settings_manager.get_settings()
        recipe_path = getattr(settings, 'recipe_default_path', 'recipes')
        
        # Resolve path (relative to executable or absolute)
        if not os.path.isabs(recipe_path):
            # Relative path - resolve from executable directory
            if getattr(sys, 'frozen', False):
                # Running as executable
                base_path = os.path.dirname(sys.executable)
            else:
                # Running as script
                base_path = os.path.dirname(os.path.dirname(__file__))
            recipes_dir = os.path.join(base_path, recipe_path)
        else:
            recipes_dir = recipe_path
        
        if os.path.exists(recipes_dir):
            for filename in os.listdir(recipes_dir):
                if filename.endswith('.ini'):
                    self.recipe_combo.addItem(filename.replace('.ini', ''), 
                                           os.path.join(recipes_dir, filename))
        
        # Load default recipe if specified
        default_recipe = getattr(settings, 'recipe_default_file', None)
        if default_recipe:
            default_path = os.path.join(recipes_dir, default_recipe)
            if os.path.exists(default_path):
                index = self.recipe_combo.findText(default_recipe.replace('.ini', ''))
                if index >= 0:
                    self.recipe_combo.setCurrentIndex(index)
                    # Load recipe automatically
                    try:
                        self.current_recipe = load_recipe(default_path)
                        self.log_status(f"Loaded default recipe: {default_recipe}")
                    except Exception as e:
                        self.log_status(f"Failed to load default recipe: {e}")
    
    def browse_recipe(self):
        """Browse for recipe file"""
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
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Select Recipe", recipes_dir, "INI Files (*.ini)"
        )
        
        if filepath:
            # Add to combo if not already there
            filename = os.path.basename(filepath)
            recipe_name = filename.replace('.ini', '')
            index = self.recipe_combo.findText(recipe_name)
            if index >= 0:
                self.recipe_combo.setCurrentIndex(index)
            else:
                self.recipe_combo.addItem(recipe_name, filepath)
                self.recipe_combo.setCurrentIndex(self.recipe_combo.count() - 1)
    
    def start_new_vbg(self):
        """Start NEW VBG - collect metadata and track VBG start time"""
        from datetime import datetime
        
        dialog = MetadataDialog(self, db_manager=self.db_manager)
        if dialog.exec_() == QDialog.Accepted:
            metadata = dialog.get_metadata()
            
            # Track VBG start time
            self.vbg_start_time = datetime.now()
            metadata['vbg_start_time'] = self.vbg_start_time
            
            # Load selected recipe
            recipe_path = self.recipe_combo.currentData()
            if not recipe_path:
                QMessageBox.warning(self, "Error", "Please select a recipe")
                return
            
            try:
                self.current_recipe = load_recipe(recipe_path)
                self.test_metadata = metadata  # Store metadata for test execution
                self.log_status(f"VBG started at {self.vbg_start_time.strftime('%Y-%m-%d %H:%M:%S')}")
                self.log_status(f"Loaded recipe: {self.current_recipe.recipe_name}")
                self.log_status(f"Station: {metadata.get('station_name', 'N/A')}, Operator: {metadata.get('operator_name', 'N/A')}")
                
                # Update laser current spinbox to match recipe current
                # Recipe stores current in mA, Test Execution tab now displays in mA
                recipe_current_ma = self.current_recipe.set_current_ma
                self.laser_current_spin.blockSignals(True)  # Prevent triggering change event
                self.laser_current_spin.setValue(recipe_current_ma)
                self.laser_current_spin.blockSignals(False)
                recipe_current_amps = recipe_current_ma / 1000.0
                self.log_status(f"Recipe laser current: {recipe_current_ma} mA = {recipe_current_amps:.3f} A")
                
                # Apply recipe current to Arroyo controller if connected
                if self.arroyo_ctrl and self.arroyo_ctrl.connected:
                    # Check max current limit first (max_current_spin is in mA)
                    max_current_ma = self.max_current_spin.value()
                    if recipe_current_ma > max_current_ma:
                        self.log_status(f"Warning: Recipe current ({recipe_current_ma} mA) exceeds max limit ({max_current_ma:.0f} mA)")
                        # Clamp to max current
                        self.laser_current_spin.blockSignals(True)
                        self.laser_current_spin.setValue(max_current_ma / 1000.0)  # Convert to A for spinbox
                        self.laser_current_spin.blockSignals(False)
                        recipe_current_ma = max_current_ma
                        recipe_current_amps = recipe_current_ma / 1000.0
                    
                    if self.arroyo_ctrl.set_laser_current(recipe_current_amps):
                        self.log_status(f"Applied recipe laser current: {recipe_current_ma} mA ({recipe_current_amps:.3f} A)")
                    else:
                        self.log_status(f"Warning: Failed to apply recipe laser current")
                
                # Enable run button
                self.run_button.setEnabled(True)
                self.start_button.setEnabled(False)
                
                # Calculate and set temperature profile for plot
                try:
                    temp_points = self.current_recipe.calculate_temperature_points('COLD_TO_HOT')
                    self.plot_widget.set_temperature_profile(temp_points)
                except Exception as e:
                    self.log_status(f"Warning: Could not calculate temperature profile: {e}")
                
                # Add pass/fail lines to plot
                criteria = PassFailCriteria(
                    fwhm_lower_limit=self.current_recipe.fwhm_lower_limit,
                    fwhm_upper_limit=self.current_recipe.fwhm_upper_limit,
                    fwhm_enable=self.current_recipe.fwhm_enable,
                    smsr_lower_limit=self.current_recipe.smsr_lower_limit,
                    smsr_upper_limit=self.current_recipe.smsr_upper_limit,
                    smsr_enable=self.current_recipe.smsr_enable
                )
                self.plot_widget.add_pass_fail_lines(criteria)
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load recipe:\n{str(e)}")
    
    def run_test(self):
        """Run the stability test"""
        from datetime import datetime
        
        if not self.current_recipe:
            QMessageBox.warning(self, "Error", "No recipe loaded")
            return
        
        # Allow rerunning test without starting new VBG - just use existing metadata or create new
        if not self.test_metadata:
            # If no metadata exists, prompt user to start new VBG or use existing
            reply = QMessageBox.question(
                self, 
                "No VBG Started", 
                "No VBG metadata found. Do you want to start a NEW VBG first?\n\n"
                "Click 'Yes' to start a new VBG, or 'No' to run test with existing metadata (if available).",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes
            )
            if reply == QMessageBox.Yes:
                # Start new VBG first
                self.start_new_vbg()
                if not self.test_metadata:
                    return  # User cancelled metadata dialog
            else:
                # Try to use existing metadata or create minimal metadata
                if not self.vbg_start_time:
                    self.vbg_start_time = datetime.now()
                if not self.test_metadata:
                    self.test_metadata = {
                        'vbg_start_time': self.vbg_start_time,
                        'station_name': 'Unknown',
                        'operator_name': 'Unknown'
                    }
        
        # Check if Arroyo communication is enabled and auto-enable if needed
        if self.main_window_ref and hasattr(self.main_window_ref, 'arroyo_communication_enabled'):
            if not self.main_window_ref.arroyo_communication_enabled:
                # Auto-enable communication for test execution
                self.main_window_ref.toggle_arroyo_communication(True)
                self.log_status("Arroyo communication auto-enabled for test execution")
                # Wait a moment for connection to establish
                from PyQt5.QtCore import QEventLoop, QTimer
                loop = QEventLoop()
                QTimer.singleShot(1000, loop.quit)  # Wait 1 second
                loop.exec_()
        
        # Check if instruments are connected
        if not self.arroyo_ctrl or not self.arroyo_ctrl.connected:
            QMessageBox.warning(self, "Error", "Arroyo controller not connected. Please enable Arroyo communication.")
            return
        
        if not self.ando_ctrl or not self.ando_ctrl.connected:
            QMessageBox.warning(self, "Error", "Ando controller not connected")
            return
        
        # Track stability test start time
        self.stability_test_start_time = datetime.now()
        self.test_metadata['stability_test_start_time'] = self.stability_test_start_time
        
        self.log_status(f"Stability test started at {self.stability_test_start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        if self.vbg_start_time:
            elapsed = (self.stability_test_start_time - self.vbg_start_time).total_seconds() / 60.0
            self.log_status(f"Time from VBG start: {elapsed:.1f} minutes")
        
        # Clear plot
        self.plot_widget.clear_plot()
        
        # Disable controls
        self.run_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.start_button.setEnabled(False)
        
        # Stop status worker during test to prevent serial port conflicts
        # The test execution thread needs exclusive access to the serial port
        self.stop_status_worker()
        
        metadata = self.test_metadata  # Use stored metadata
        
        # Create and start test thread
        # Use Ando controller if automated mode is enabled, otherwise use a disconnected instance
        ando_ctrl = self.ando_ctrl if self.ando_auto_check.isChecked() else None
        if ando_ctrl is None:
            # Create a disconnected Ando controller for manual mode
            from controllers.ando_controller import AndoController
            ando_ctrl = AndoController(simulation_mode=False)
            ando_ctrl.connected = False  # Manual mode
        
        # Use database manager if enabled, otherwise None
        db_manager = self.db_manager if self.db_manager and self.db_manager.is_connected() else None
        
        # Get auto-center setting
        settings = self.settings_manager.get_settings()
        auto_center = getattr(settings, 'auto_center_wavelength', True)
        
        self.test_thread = TestExecutionThread(
            self.current_recipe,
            metadata,
            self.arroyo_ctrl,
            ando_ctrl,
            db_manager,
            auto_center
        )
        self.test_thread.progress_updated.connect(self.on_progress_updated)
        self.test_thread.measurement_taken.connect(self.on_measurement_taken)
        self.test_thread.test_completed.connect(self.on_test_completed)
        self.test_thread.error_occurred.connect(self.on_test_error)
        self.test_thread.arroyo_status_updated.connect(self.on_arroyo_status_updated)
        self.test_thread.start()
        
        self.log_status("Test started")
    
    def stop_test(self):
        """Stop the test"""
        if self.test_thread:
            self.test_thread.abort()
            self.log_status("Test abort requested...")
        
        # Resume status updates if test was stopped
        self.start_status_worker()
    
    def on_progress_updated(self, progress, message):
        """Handle progress update"""
        self.progress_bar.setValue(int(progress))
        self.log_status(message)
    
    def on_measurement_taken(self, measurement):
        """Handle new measurement"""
        import logging
        logger = logging.getLogger(__name__)
        logger.debug(f"Plot update: Received measurement at {measurement.temperature:.2f}°C, FWHM={measurement.fwhm:.3f}nm")
        try:
            self.plot_widget.update_plot(measurement)
            logger.debug(f"Plot update: Successfully updated plot")
        except Exception as e:
            logger.error(f"Plot update: Failed to update plot: {e}", exc_info=True)
    
    def on_arroyo_status_updated(self, status_dict: dict):
        """Handle Arroyo status update during test"""
        try:
            # Update actual temperature
            if 'actual_temp' in status_dict and status_dict['actual_temp'] is not None:
                self.temp_label.setText(f"TEC Temp: {status_dict['actual_temp']:.2f}°C")
            
            # Update laser current (set current) - convert A to mA for display
            if 'set_current' in status_dict and status_dict['set_current'] is not None:
                current_ma = status_dict['set_current'] * 1000.0
                self.current_label.setText(f"Laser Current: {current_ma:.0f} mA")
            
            # Update TEC output status
            if 'tec_output' in status_dict and status_dict['tec_output'] is not None:
                self._update_tec_indicator(bool(status_dict['tec_output']))
            
            # Update laser output status
            if 'laser_output' in status_dict and status_dict['laser_output'] is not None:
                self._update_laser_indicator(bool(status_dict['laser_output']))
        except Exception as e:
            import logging
            logging.getLogger(__name__).debug(f"Error updating status UI: {e}")
    
    def on_test_completed(self, test_run):
        """Handle test completion"""
        from datetime import datetime
        
        test_finish_time = datetime.now()
        
        # Track test finish time in metadata
        if self.test_metadata:
            self.test_metadata['test_finish_time'] = test_finish_time
        
        self.log_status(f"Test finished at {test_finish_time.strftime('%Y-%m-%d %H:%M:%S')}")
        if self.stability_test_start_time:
            elapsed = (test_finish_time - self.stability_test_start_time).total_seconds() / 60.0
            self.log_status(f"Stability test duration: {elapsed:.1f} minutes")
        if self.vbg_start_time:
            total_elapsed = (test_finish_time - self.vbg_start_time).total_seconds() / 60.0
            self.log_status(f"Total time from VBG start: {total_elapsed:.1f} minutes")
        
        # Re-enable controls - allow rerunning test without starting new VBG
        self.run_button.setEnabled(True)  # Enable to allow rerunning test
        self.stop_button.setEnabled(False)
        self.start_button.setEnabled(True)  # Allow starting new VBG if needed
        
        # Resume status updates after test
        self.start_status_worker()
        
        status_msg = f"Test {test_run.status}"
        if test_run.pass_fail is not None:
            status_msg += f" - {'PASS' if test_run.pass_fail else 'FAIL'}"
        
        self.log_status(status_msg)
        QMessageBox.information(self, "Test Complete", status_msg)
        
        # Re-enable controls - allow rerunning test without starting new VBG
        self.run_button.setEnabled(True)  # Enable to allow rerunning test
        self.stop_button.setEnabled(False)
        self.start_button.setEnabled(True)  # Allow starting new VBG if needed
    
    def on_test_error(self, error_msg):
        """Handle test error"""
        self.log_status(f"Error: {error_msg}")
        QMessageBox.critical(self, "Test Error", error_msg)
        # Re-enable controls - allow rerunning test after error
        self.run_button.setEnabled(True)  # Enable to allow rerunning test
        self.stop_button.setEnabled(False)
        self.start_button.setEnabled(True)  # Allow starting new VBG if needed
        
        # Resume status updates after error
        self.start_status_worker()
    
    def on_tec_setpoint_changed(self, value):
        """Handle TEC setpoint change"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            self.arroyo_ctrl.set_tec_temperature(value)
            # Update laser current display when TEC setpoint changes
            self._update_laser_current_display()
    
    def on_laser_current_changed(self, value):
        """Handle laser current change (value is in mA from spinbox)"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            # Check max current limit (both are in mA)
            max_current_ma = self.max_current_spin.value()
            if value > max_current_ma:
                self.laser_current_spin.setValue(max_current_ma)
                value = max_current_ma
            # Convert mA to A for controller
            current_amps = value / 1000.0
            self.arroyo_ctrl.set_laser_current(current_amps)
    
    def on_tec_enable_changed(self, checked):
        """Handle TEC enable/disable"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            self.arroyo_ctrl.set_output(checked)
            self.update_indicators()
            if checked:
                self.log_status("TEC enabled")
            else:
                self.log_status("TEC disabled")
    
    def on_laser_enable_changed(self, checked):
        """Handle laser enable/disable"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            # Always enable TEC when laser is enabled
            if checked:
                if not self.tec_enable_btn.isChecked():
                    self.tec_enable_btn.setChecked(True)
                    self.arroyo_ctrl.set_output(True)
                    self.log_status("TEC automatically enabled (required for laser)")
            
            self.arroyo_ctrl.laser_set_output(checked)
            self.update_indicators()
            if checked:
                self.log_status("Laser enabled")
            else:
                self.log_status("Laser disabled")
    
    def on_uv_first_cure(self):
        """Handle UV First Cure button click - triggers Omnicure First Cure"""
        if not self.main_window_ref:
            QMessageBox.warning(self, "Warning", "Main window reference not available")
            return
        
        if not hasattr(self.main_window_ref, 'omnicure_control_tab'):
            QMessageBox.warning(self, "Warning", "Omnicure control tab not available")
            return
        
        omnicure_tab = self.main_window_ref.omnicure_control_tab
        
        # Check if Omnicure is connected
        if not omnicure_tab.omnicure_controller or not omnicure_tab.omnicure_controller.connected:
            QMessageBox.warning(self, "Warning", "Omnicure not connected. Please connect from Settings tab.")
            return
        
        # Trigger First Cure in Omnicure tab
        omnicure_tab.start_first()
    
    def on_uv_second_cure(self):
        """Handle UV Second Cure button click - triggers Omnicure Second Cure"""
        if not self.main_window_ref:
            QMessageBox.warning(self, "Warning", "Main window reference not available")
            return
        
        if not hasattr(self.main_window_ref, 'omnicure_control_tab'):
            QMessageBox.warning(self, "Warning", "Omnicure control tab not available")
            return
        
        omnicure_tab = self.main_window_ref.omnicure_control_tab
        
        # Check if Omnicure is connected
        if not omnicure_tab.omnicure_controller or not omnicure_tab.omnicure_controller.connected:
            QMessageBox.warning(self, "Warning", "Omnicure not connected. Please connect from Settings tab.")
            return
        
        # Trigger Second Cure in Omnicure tab
        omnicure_tab.start_second()
    
    def on_uv_stop_cure(self):
        """Handle UV Stop Cure button click - triggers Omnicure Stop"""
        if not self.main_window_ref:
            QMessageBox.warning(self, "Warning", "Main window reference not available")
            return
        
        if not hasattr(self.main_window_ref, 'omnicure_control_tab'):
            QMessageBox.warning(self, "Warning", "Omnicure control tab not available")
            return
        
        omnicure_tab = self.main_window_ref.omnicure_control_tab
        
        # Trigger Stop Cure in Omnicure tab
        omnicure_tab.stop_cure()
    
    def on_max_temp_changed(self, value):
        """Handle max temperature limit change"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            if self.arroyo_ctrl.set_max_temperature(value):
                self.log_status(f"Max temperature limit set to {value}°C")
            else:
                self.log_status(f"Could not set max temp limit")
    
    def on_max_current_changed(self, value):
        """Handle max current limit change"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            if self.arroyo_ctrl.set_max_current(value):
                self.log_status(f"Max current limit set to {int(value)}mA")
            else:
                self.log_status(f"Could not set max current limit")
    
    def _update_tec_indicator(self, is_on: bool):
        """Update TEC indicator styling consistently"""
        if is_on:
            self.tec_indicator.setText("ON")
            self.tec_indicator.setStyleSheet("""
                QLabel {
                    background-color: #4444ff;
                    color: white;
                    font-size: 12px;
                    font-weight: bold;
                    border: 2px solid #6666ff;
                    border-radius: 30px;
                    padding: 3px;
                }
            """)
        else:
            self.tec_indicator.setText("OFF")
            self.tec_indicator.setStyleSheet("""
                QLabel {
                    background-color: #555555;
                    color: white;
                    font-size: 12px;
                    font-weight: bold;
                    border: 2px solid #888888;
                    border-radius: 30px;
                    padding: 3px;
                }
            """)
    
    def _update_laser_indicator(self, is_on: bool):
        """Update Laser indicator styling consistently"""
        if is_on:
            self.laser_indicator.setText("ON")
            self.laser_indicator.setStyleSheet("""
                QLabel {
                    background-color: #4444ff;
                    color: white;
                    font-size: 12px;
                    font-weight: bold;
                    border: 2px solid #6666ff;
                    border-radius: 30px;
                    padding: 3px;
                }
            """)
        else:
            self.laser_indicator.setText("OFF")
            self.laser_indicator.setStyleSheet("""
                QLabel {
                    background-color: #555555;
                    color: white;
                    font-size: 12px;
                    font-weight: bold;
                    border: 2px solid #888888;
                    border-radius: 30px;
                    padding: 3px;
                }
            """)
    
    def update_indicators(self):
        """Update status indicators"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            # TEC status
            try:
                tec_output = self.arroyo_ctrl.read_output()
                if tec_output:
                    self._update_tec_indicator(True)
                    self.tec_enable_btn.setText("Disable TEC")
                    self.tec_enable_btn.setChecked(True)
                else:
                    self._update_tec_indicator(False)
                    self.tec_enable_btn.setText("Enable TEC")
                    self.tec_enable_btn.setChecked(False)
            except Exception as e:
                import logging
                logging.getLogger(__name__).debug(f"Could not read TEC output: {e}")
            
            # Laser status
            try:
                laser_output = self.arroyo_ctrl.laser_read_output()
                if laser_output:
                    self._update_laser_indicator(True)
                    self.laser_enable_btn.setText("Disable Laser")
                    self.laser_enable_btn.setChecked(True)
                else:
                    self._update_laser_indicator(False)
                    self.laser_enable_btn.setText("Enable Laser")
                    self.laser_enable_btn.setChecked(False)
            except Exception as e:
                import logging
                logging.getLogger(__name__).debug(f"Could not read laser output: {e}")
        
        # Update main window status bar
        self._update_main_window_status()
    
    def start_status_worker(self):
        """Start async status update worker"""
        self.stop_status_worker()  # Stop existing worker if any
        
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            self.status_worker = StatusUpdateWorker(self.arroyo_ctrl)
            self.status_worker.temperature_updated.connect(self.on_temperature_updated)
            self.status_worker.current_updated.connect(self.on_current_updated)
            self.status_worker.power_updated.connect(self.on_power_updated)
            self.status_worker.tec_output_updated.connect(self.on_tec_output_updated)
            self.status_worker.laser_output_updated.connect(self.on_laser_output_updated)
            self.status_worker.error_occurred.connect(self.on_status_error)
            self.status_worker.start()
            import logging
            logging.getLogger(__name__).info("Started async status update worker")
    
    def stop_status_worker(self):
        """Stop async status update worker"""
        if self.status_worker:
            self.status_worker.stop()
            self.status_worker = None
            import logging
            logging.getLogger(__name__).info("Stopped async status update worker")
    
    def on_temperature_updated(self, temp: float):
        """Handle temperature update from worker"""
        self.temp_label.setText(f"TEC Temp: {temp:.2f}°C")
    
    def on_current_updated(self, current: float):
        """Handle current update from worker (current is in A, convert to mA for display)"""
        current_ma = current * 1000.0
        self.current_label.setText(f"Laser Current: {current_ma:.0f} mA")
    
    def _update_laser_current_display(self):
        """Update laser current display by reading from controller"""
        if self.arroyo_ctrl and self.arroyo_ctrl.connected:
            try:
                current_amps = self.arroyo_ctrl.read_laser_current()
                if current_amps is not None:
                    current_ma = current_amps * 1000.0
                    self.current_label.setText(f"Laser Current: {current_ma:.0f} mA")
            except Exception as e:
                # Silently fail - current may not be readable if port is busy
                pass
    
    def on_power_updated(self, power: float):
        """Handle power update from worker"""
        self.power_label.setText(f"Laser Power: {power:.2f}mW")
    
    def on_tec_output_updated(self, output: int):
        """Handle TEC output update from worker"""
        self._update_tec_indicator(bool(output))
        if output:
            self.tec_enable_btn.setText("Disable TEC")
            self.tec_enable_btn.setChecked(True)
        else:
            self.tec_enable_btn.setText("Enable TEC")
            self.tec_enable_btn.setChecked(False)
    
    def on_laser_output_updated(self, output: int):
        """Handle laser output update from worker"""
        self._update_laser_indicator(bool(output))
        if output:
            self.laser_enable_btn.setText("Disable Laser")
            self.laser_enable_btn.setChecked(True)
        else:
            self.laser_enable_btn.setText("Enable Laser")
            self.laser_enable_btn.setChecked(False)
    
    def on_status_error(self, error_msg: str):
        """Handle error from status worker"""
        import logging
        logging.getLogger(__name__).warning(f"Status update error: {error_msg}")
    
    def update_instrument_status(self):
        """Update instrument status display (legacy method, kept for compatibility)"""
        # This method is kept for backward compatibility but is no longer used
        # Status updates now come from async worker via signal handlers
        pass
    
    def start_power_meter_updates(self):
        """Start periodic power meter reading updates"""
        if self.power_meter_ctrl and self.power_meter_ctrl.connected:
            if self.power_update_timer is None:
                self.power_update_timer = QTimer()
                self.power_update_timer.timeout.connect(self.update_power_reading)
                self.power_update_timer.start(500)  # Update every 500ms
            self.update_power_reading()
    
    def stop_power_meter_updates(self):
        """Stop power meter reading updates"""
        if self.power_update_timer:
            self.power_update_timer.stop()
            self.power_update_timer = None
    
    def update_power_reading(self):
        """Update power reading display"""
        if self.power_meter_ctrl and self.power_meter_ctrl.connected:
            power_mw = self.power_meter_ctrl.read_power()
            self.power_display.setText(f"{power_mw:.2f} mW")
        else:
            self.power_display.setText("--- mW")
    
    def start_power_meter_updates(self):
        """Start periodic power meter reading updates"""
        if self.power_meter_ctrl and self.power_meter_ctrl.connected:
            if self.power_update_timer is None:
                self.power_update_timer = QTimer()
                self.power_update_timer.timeout.connect(self.update_power_reading)
                self.power_update_timer.start(500)  # Update every 500ms
            self.update_power_reading()
    
    def stop_power_meter_updates(self):
        """Stop power meter reading updates"""
        if self.power_update_timer:
            self.power_update_timer.stop()
            self.power_update_timer = None
    
    def update_power_reading(self):
        """Update power reading display"""
        if self.power_meter_ctrl and self.power_meter_ctrl.connected:
            power_mw = self.power_meter_ctrl.read_power()
            self.power_display.setText(f"{power_mw:.2f} mW")
        else:
            self.power_display.setText("--- mW")
    
    def _update_main_window_status(self):
        """Update main window status bar"""
        # Find main window parent
        parent = self.parent()
        while parent:
            if hasattr(parent, 'update_connection_status'):
                parent.update_connection_status()
                break
            parent = parent.parent()
    
    def log_status(self, message):
        """Log status message"""
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_log.append(f"[{timestamp}] {message}")
    
    def open_camera_window(self):
        """Open camera window"""
        from views.camera_window import CameraWindow
        try:
            if self.camera_window is None or not self.camera_window.isVisible():
                self.camera_window = CameraWindow(self)
                self.camera_window.show()
                self.camera_window.raise_()
                self.camera_window.activateWindow()
                # Ensure window is on top and visible
                self.camera_window.setWindowState(self.camera_window.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
            else:
                self.camera_window.raise_()
                self.camera_window.activateWindow()
                self.camera_window.setWindowState(self.camera_window.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
        except Exception as e:
            QMessageBox.critical(self, "Camera Window Error", f"Failed to open camera window:\n{str(e)}")
            import traceback
            traceback.print_exc()
    
    def closeEvent(self, event):
        """Cleanup on close"""
        if self.test_thread and self.test_thread.isRunning():
            self.test_thread.abort()
            self.test_thread.wait()
        
        # Stop status worker
        self.stop_status_worker()
        
        if self.arroyo_ctrl:
            self.arroyo_ctrl.disconnect()
        if self.ando_ctrl:
            self.ando_ctrl.disconnect()
        if self.db_manager and self.db_manager.is_connected():
            self.db_manager.disconnect()
        
        event.accept()

