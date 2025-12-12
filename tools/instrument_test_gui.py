"""
Instrument Command Test GUI
Interactive GUI for testing and visualizing instrument commands
"""

import sys
import os
import json
from datetime import datetime
from typing import Optional, Dict, Any
import traceback

# Add project root to path
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QLabel, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox,
                             QGroupBox, QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView,
                             QFileDialog, QMessageBox, QCheckBox, QProgressBar, QSplitter)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QColor, QFont

from controllers.arroyo_controller import ArroyoController
from controllers.ando_controller import AndoController


class TestWorker(QThread):
    """Worker thread for running tests"""
    progress = pyqtSignal(int, str)
    result = pyqtSignal(dict)
    finished = pyqtSignal()
    
    def __init__(self, controller, test_name, func, *args, **kwargs):
        super().__init__()
        self.controller = controller
        self.test_name = test_name
        self.func = func
        self.args = args
        self.kwargs = kwargs
    
    def run(self):
        try:
            import time
            start_time = time.time()
            
            self.progress.emit(50, f"Executing {self.test_name}...")
            response = self.func(*self.args, **self.kwargs)
            
            duration = (time.time() - start_time) * 1000
            
            result = {
                'status': 'PASS' if (response is not None and response is not False) else 'FAIL',
                'response': response,
                'duration_ms': round(duration, 2),
                'error': None
            }
            
            self.progress.emit(100, f"Completed {self.test_name}")
            self.result.emit(result)
        except Exception as e:
            result = {
                'status': 'ERROR',
                'response': None,
                'duration_ms': 0,
                'error': str(e),
                'traceback': traceback.format_exc()
            }
            self.result.emit(result)
        finally:
            self.finished.emit()


class InstrumentTestGUI(QMainWindow):
    """GUI for testing instrument commands"""
    
    def __init__(self):
        super().__init__()
        self.arroyo_ctrl = None
        self.ando_ctrl = None
        self.test_results = []
        self.setWindowTitle("Instrument Command Tester")
        self.setMinimumSize(1200, 800)
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        # Connection section
        conn_group = QGroupBox("Connection")
        conn_layout = QHBoxLayout()
        
        # Arroyo connection
        arroyo_layout = QVBoxLayout()
        arroyo_layout.addWidget(QLabel("Arroyo:"))
        arroyo_conn_layout = QHBoxLayout()
        self.arroyo_port_combo = QComboBox()
        self.arroyo_port_combo.setEditable(True)
        self.arroyo_port_combo.addItems(['COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8'])
        self.arroyo_sim_check = QCheckBox("Simulation")
        self.arroyo_connect_btn = QPushButton("Connect")
        self.arroyo_connect_btn.clicked.connect(self.connect_arroyo)
        self.arroyo_status_label = QLabel("Not Connected")
        arroyo_conn_layout.addWidget(self.arroyo_port_combo)
        arroyo_conn_layout.addWidget(self.arroyo_sim_check)
        arroyo_conn_layout.addWidget(self.arroyo_connect_btn)
        arroyo_conn_layout.addWidget(self.arroyo_status_label)
        arroyo_layout.addLayout(arroyo_conn_layout)
        
        # Ando connection
        ando_layout = QVBoxLayout()
        ando_layout.addWidget(QLabel("Ando OSA:"))
        ando_conn_layout = QHBoxLayout()
        self.ando_gpib_combo = QComboBox()
        self.ando_gpib_combo.setEditable(True)
        self.ando_gpib_combo.addItems(['GPIB0::1::INSTR', 'GPIB0::10::INSTR', 'GPIB0::11::INSTR'])
        self.ando_sim_check = QCheckBox("Simulation")
        self.ando_connect_btn = QPushButton("Connect")
        self.ando_connect_btn.clicked.connect(self.connect_ando)
        self.ando_status_label = QLabel("Not Connected")
        ando_conn_layout.addWidget(self.ando_gpib_combo)
        ando_conn_layout.addWidget(self.ando_sim_check)
        ando_conn_layout.addWidget(self.ando_connect_btn)
        ando_conn_layout.addWidget(self.ando_status_label)
        ando_layout.addLayout(ando_conn_layout)
        
        conn_layout.addLayout(arroyo_layout)
        conn_layout.addLayout(ando_layout)
        conn_group.setLayout(conn_layout)
        main_layout.addWidget(conn_group)
        
        # Tabs for different instruments
        tabs = QTabWidget()
        
        # Arroyo tab
        arroyo_tab = self.create_arroyo_tab()
        tabs.addTab(arroyo_tab, "Arroyo")
        
        # Ando tab
        ando_tab = self.create_ando_tab()
        tabs.addTab(ando_tab, "Ando OSA")
        
        # Results tab
        results_tab = self.create_results_tab()
        tabs.addTab(results_tab, "Results")
        
        main_layout.addWidget(tabs)
        
        # Status bar
        self.statusBar().showMessage("Ready")
    
    def create_arroyo_tab(self):
        """Create Arroyo test tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Command groups
        scroll_area = QWidget()
        scroll_layout = QVBoxLayout(scroll_area)
        
        # TEC Temperature
        tec_group = QGroupBox("TEC Temperature")
        tec_layout = QVBoxLayout()
        tec_btn_layout = QHBoxLayout()
        self.test_tec_read_btn = QPushButton("Read Temperature")
        self.test_tec_read_btn.clicked.connect(lambda: self.test_arroyo_command("read_temperature", self.arroyo_ctrl.read_temperature))
        self.test_tec_setpoint_btn = QPushButton("Read Setpoint")
        self.test_tec_setpoint_btn.clicked.connect(lambda: self.test_arroyo_command("read_set_temperature", self.arroyo_ctrl.read_set_temperature))
        tec_btn_layout.addWidget(self.test_tec_read_btn)
        tec_btn_layout.addWidget(self.test_tec_setpoint_btn)
        tec_layout.addLayout(tec_btn_layout)
        
        set_temp_layout = QHBoxLayout()
        set_temp_layout.addWidget(QLabel("Set Temperature:"))
        self.arroyo_temp_spin = QDoubleSpinBox()
        self.arroyo_temp_spin.setRange(-50, 150)
        self.arroyo_temp_spin.setValue(25.0)
        self.arroyo_temp_spin.setSuffix(" °C")
        set_temp_btn = QPushButton("Set")
        set_temp_btn.clicked.connect(lambda: self.test_arroyo_command("set_tec_temperature", self.arroyo_ctrl.set_tec_temperature, self.arroyo_temp_spin.value()))
        set_temp_layout.addWidget(self.arroyo_temp_spin)
        set_temp_layout.addWidget(set_temp_btn)
        tec_layout.addLayout(set_temp_layout)
        tec_group.setLayout(tec_layout)
        scroll_layout.addWidget(tec_group)
        
        # Laser Current
        laser_group = QGroupBox("Laser Current")
        laser_layout = QVBoxLayout()
        laser_read_btn = QPushButton("Read Current")
        laser_read_btn.clicked.connect(lambda: self.test_arroyo_command("read_laser_current", self.arroyo_ctrl.read_laser_current))
        laser_layout.addWidget(laser_read_btn)
        
        set_current_layout = QHBoxLayout()
        set_current_layout.addWidget(QLabel("Set Current:"))
        self.arroyo_current_spin = QDoubleSpinBox()
        self.arroyo_current_spin.setRange(0, 10)
        self.arroyo_current_spin.setValue(0.1)
        self.arroyo_current_spin.setSuffix(" A")
        set_current_btn = QPushButton("Set")
        set_current_btn.clicked.connect(lambda: self.test_arroyo_command("set_laser_current", self.arroyo_ctrl.set_laser_current, self.arroyo_current_spin.value()))
        set_current_layout.addWidget(self.arroyo_current_spin)
        set_current_layout.addWidget(set_current_btn)
        laser_layout.addLayout(set_current_layout)
        laser_group.setLayout(laser_layout)
        scroll_layout.addWidget(laser_group)
        
        # Laser Power
        power_group = QGroupBox("Laser Power")
        power_layout = QVBoxLayout()
        power_read_btn = QPushButton("Read Power")
        power_read_btn.clicked.connect(lambda: self.test_arroyo_command("read_laser_power", self.arroyo_ctrl.read_laser_power))
        power_layout.addWidget(power_read_btn)
        power_group.setLayout(power_layout)
        scroll_layout.addWidget(power_group)
        
        # Output Control
        output_group = QGroupBox("Output Control")
        output_layout = QVBoxLayout()
        output_btn_layout = QHBoxLayout()
        tec_enable_btn = QPushButton("Enable TEC")
        tec_enable_btn.clicked.connect(lambda: self.test_arroyo_command("set_output_enable", self.arroyo_ctrl.set_output, True))
        tec_disable_btn = QPushButton("Disable TEC")
        tec_disable_btn.clicked.connect(lambda: self.test_arroyo_command("set_output_disable", self.arroyo_ctrl.set_output, False))
        tec_read_btn = QPushButton("Read TEC Status")
        tec_read_btn.clicked.connect(lambda: self.test_arroyo_command("read_output", self.arroyo_ctrl.read_output))
        output_btn_layout.addWidget(tec_enable_btn)
        output_btn_layout.addWidget(tec_disable_btn)
        output_btn_layout.addWidget(tec_read_btn)
        output_layout.addLayout(output_btn_layout)
        
        laser_output_btn_layout = QHBoxLayout()
        laser_enable_btn = QPushButton("Enable Laser")
        laser_enable_btn.clicked.connect(lambda: self.test_arroyo_command("set_laser_output_enable", self.arroyo_ctrl.laser_set_output, True))
        laser_disable_btn = QPushButton("Disable Laser")
        laser_disable_btn.clicked.connect(lambda: self.test_arroyo_command("set_laser_output_disable", self.arroyo_ctrl.laser_set_output, False))
        laser_read_btn = QPushButton("Read Laser Status")
        laser_read_btn.clicked.connect(lambda: self.test_arroyo_command("read_laser_output", self.arroyo_ctrl.laser_read_output))
        laser_output_btn_layout.addWidget(laser_enable_btn)
        laser_output_btn_layout.addWidget(laser_disable_btn)
        laser_output_btn_layout.addWidget(laser_read_btn)
        output_layout.addLayout(laser_output_btn_layout)
        output_group.setLayout(output_layout)
        scroll_layout.addWidget(output_group)
        
        # Limits
        limits_group = QGroupBox("Limits")
        limits_layout = QVBoxLayout()
        max_temp_layout = QHBoxLayout()
        max_temp_layout.addWidget(QLabel("Max Temperature:"))
        self.arroyo_max_temp_spin = QDoubleSpinBox()
        self.arroyo_max_temp_spin.setRange(0, 150)
        self.arroyo_max_temp_spin.setValue(50.0)
        self.arroyo_max_temp_spin.setSuffix(" °C")
        max_temp_btn = QPushButton("Set")
        max_temp_btn.clicked.connect(lambda: self.test_arroyo_command("set_max_temperature", self.arroyo_ctrl.set_max_temperature, self.arroyo_max_temp_spin.value()))
        max_temp_layout.addWidget(self.arroyo_max_temp_spin)
        max_temp_layout.addWidget(max_temp_btn)
        limits_layout.addLayout(max_temp_layout)
        
        max_current_layout = QHBoxLayout()
        max_current_layout.addWidget(QLabel("Max Current:"))
        self.arroyo_max_current_spin = QDoubleSpinBox()
        self.arroyo_max_current_spin.setRange(0, 10)
        self.arroyo_max_current_spin.setValue(5.0)
        self.arroyo_max_current_spin.setSuffix(" A")
        max_current_btn = QPushButton("Set")
        max_current_btn.clicked.connect(lambda: self.test_arroyo_command("set_max_current", self.arroyo_ctrl.set_max_current, self.arroyo_max_current_spin.value()))
        max_current_layout.addWidget(self.arroyo_max_current_spin)
        max_current_layout.addWidget(max_current_btn)
        limits_layout.addLayout(max_current_layout)
        limits_group.setLayout(limits_layout)
        scroll_layout.addWidget(limits_group)
        
        scroll_layout.addStretch()
        
        layout.addWidget(scroll_area)
        
        # Run all tests button
        run_all_btn = QPushButton("Run All Tests")
        run_all_btn.clicked.connect(self.run_all_arroyo_tests)
        layout.addWidget(run_all_btn)
        
        return widget
    
    def create_ando_tab(self):
        """Create Ando test tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        scroll_area = QWidget()
        scroll_layout = QVBoxLayout(scroll_area)
        
        # Configuration
        config_group = QGroupBox("Configuration")
        config_layout = QVBoxLayout()
        
        center_wl_layout = QHBoxLayout()
        center_wl_layout.addWidget(QLabel("Center Wavelength:"))
        self.ando_center_wl_spin = QDoubleSpinBox()
        self.ando_center_wl_spin.setRange(600, 1700)
        self.ando_center_wl_spin.setValue(1550.0)
        self.ando_center_wl_spin.setSuffix(" nm")
        center_wl_set_btn = QPushButton("Set")
        center_wl_set_btn.clicked.connect(lambda: self.test_ando_command("set_center_wavelength", self.ando_ctrl.set_center_wavelength, self.ando_center_wl_spin.value()))
        center_wl_read_btn = QPushButton("Read")
        center_wl_read_btn.clicked.connect(lambda: self.test_ando_command("get_center_wavelength", self.ando_ctrl.get_center_wavelength))
        center_wl_layout.addWidget(self.ando_center_wl_spin)
        center_wl_layout.addWidget(center_wl_set_btn)
        center_wl_layout.addWidget(center_wl_read_btn)
        config_layout.addLayout(center_wl_layout)
        
        span_layout = QHBoxLayout()
        span_layout.addWidget(QLabel("Span:"))
        self.ando_span_spin = QDoubleSpinBox()
        self.ando_span_spin.setRange(0.1, 100)
        self.ando_span_spin.setValue(2.0)
        self.ando_span_spin.setSuffix(" nm")
        span_set_btn = QPushButton("Set")
        span_set_btn.clicked.connect(lambda: self.test_ando_command("set_span", self.ando_ctrl.set_span, self.ando_span_spin.value()))
        span_read_btn = QPushButton("Read")
        span_read_btn.clicked.connect(lambda: self.test_ando_command("get_span", self.ando_ctrl.get_span))
        span_layout.addWidget(self.ando_span_spin)
        span_layout.addWidget(span_set_btn)
        span_layout.addWidget(span_read_btn)
        config_layout.addLayout(span_layout)
        
        resolution_layout = QHBoxLayout()
        resolution_layout.addWidget(QLabel("Resolution:"))
        self.ando_resolution_spin = QDoubleSpinBox()
        self.ando_resolution_spin.setRange(0.01, 2.0)
        self.ando_resolution_spin.setValue(0.1)
        self.ando_resolution_spin.setSuffix(" nm")
        resolution_set_btn = QPushButton("Set")
        resolution_set_btn.clicked.connect(lambda: self.test_ando_command("set_resolution", self.ando_ctrl.set_resolution, self.ando_resolution_spin.value()))
        resolution_read_btn = QPushButton("Read")
        resolution_read_btn.clicked.connect(lambda: self.test_ando_command("get_resolution", self.ando_ctrl.get_resolution))
        resolution_layout.addWidget(self.ando_resolution_spin)
        resolution_layout.addWidget(resolution_set_btn)
        resolution_layout.addWidget(resolution_read_btn)
        config_layout.addLayout(resolution_layout)
        
        config_group.setLayout(config_layout)
        scroll_layout.addWidget(config_group)
        
        # Sweep Control
        sweep_group = QGroupBox("Sweep Control")
        sweep_layout = QVBoxLayout()
        configure_btn = QPushButton("Configure Sweep")
        configure_btn.clicked.connect(lambda: self.test_ando_command("configure_sweep", self.ando_ctrl.configure_sweep, 
                                                                      self.ando_center_wl_spin.value(), 
                                                                      self.ando_span_spin.value(), 
                                                                      self.ando_resolution_spin.value()))
        sweep_layout.addWidget(configure_btn)
        
        trigger_btn = QPushButton("Trigger Sweep")
        trigger_btn.clicked.connect(lambda: self.test_ando_command("trigger_sweep", self.ando_ctrl.trigger_sweep))
        sweep_layout.addWidget(trigger_btn)
        
        wait_btn = QPushButton("Wait for Sweep Complete")
        wait_btn.clicked.connect(lambda: self.test_ando_command("wait_for_sweep_complete", self.ando_ctrl.wait_for_sweep_complete, 30.0))
        sweep_layout.addWidget(wait_btn)
        
        repeat_layout = QHBoxLayout()
        repeat_enable_btn = QPushButton("Enable Repeat")
        repeat_enable_btn.clicked.connect(lambda: self.test_ando_command("set_repeat_mode_enable", self.ando_ctrl.set_repeat_mode, True))
        repeat_disable_btn = QPushButton("Disable Repeat")
        repeat_disable_btn.clicked.connect(lambda: self.test_ando_command("set_repeat_mode_disable", self.ando_ctrl.set_repeat_mode, False))
        repeat_layout.addWidget(repeat_enable_btn)
        repeat_layout.addWidget(repeat_disable_btn)
        sweep_layout.addLayout(repeat_layout)
        sweep_group.setLayout(sweep_layout)
        scroll_layout.addWidget(sweep_group)
        
        # Measurements
        measure_group = QGroupBox("Measurements")
        measure_layout = QVBoxLayout()
        fwhm_btn = QPushButton("Read FWHM")
        fwhm_btn.clicked.connect(lambda: self.test_ando_command("read_fwhm", self.ando_ctrl.read_fwhm))
        measure_layout.addWidget(fwhm_btn)
        
        smsr_btn = QPushButton("Read SMSR")
        smsr_btn.clicked.connect(lambda: self.test_ando_command("read_smsr", self.ando_ctrl.read_smsr))
        measure_layout.addWidget(smsr_btn)
        
        peak_wl_btn = QPushButton("Read Peak Wavelength")
        peak_wl_btn.clicked.connect(lambda: self.test_ando_command("read_peak_wavelength", self.ando_ctrl.read_peak_wavelength))
        measure_layout.addWidget(peak_wl_btn)
        measure_group.setLayout(measure_layout)
        scroll_layout.addWidget(measure_group)
        
        scroll_layout.addStretch()
        layout.addWidget(scroll_area)
        
        run_all_btn = QPushButton("Run All Tests")
        run_all_btn.clicked.connect(self.run_all_ando_tests)
        layout.addWidget(run_all_btn)
        
        return widget
    
    def create_results_tab(self):
        """Create results tab"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Buttons
        btn_layout = QHBoxLayout()
        clear_btn = QPushButton("Clear Results")
        clear_btn.clicked.connect(self.clear_results)
        save_btn = QPushButton("Save Results")
        save_btn.clicked.connect(self.save_results)
        load_btn = QPushButton("Load Results")
        load_btn.clicked.connect(self.load_results)
        btn_layout.addWidget(clear_btn)
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(load_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        # Results table
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(5)
        self.results_table.setHorizontalHeaderLabels(["Timestamp", "Command", "Status", "Response", "Duration (ms)"])
        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.setAlternatingRowColors(True)
        layout.addWidget(self.results_table)
        
        return widget
    
    def connect_arroyo(self):
        """Connect to Arroyo"""
        port = self.arroyo_port_combo.currentText()
        sim_mode = self.arroyo_sim_check.isChecked()
        
        self.arroyo_ctrl = ArroyoController(simulation_mode=sim_mode, port=port if port else None)
        
        if self.arroyo_ctrl.connect():
            self.arroyo_status_label.setText("Connected")
            self.arroyo_status_label.setStyleSheet("color: green;")
            self.statusBar().showMessage(f"Connected to Arroyo on {self.arroyo_ctrl.device.port if not sim_mode else 'Simulation'}")
        else:
            self.arroyo_status_label.setText("Failed")
            self.arroyo_status_label.setStyleSheet("color: red;")
            QMessageBox.warning(self, "Connection Failed", "Failed to connect to Arroyo")
    
    def connect_ando(self):
        """Connect to Ando"""
        gpib = self.ando_gpib_combo.currentText()
        sim_mode = self.ando_sim_check.isChecked()
        
        self.ando_ctrl = AndoController(simulation_mode=sim_mode, gpib_address=gpib if gpib else None)
        
        if self.ando_ctrl.connect():
            self.ando_status_label.setText("Connected")
            self.ando_status_label.setStyleSheet("color: green;")
            self.statusBar().showMessage(f"Connected to Ando OSA")
        else:
            self.ando_status_label.setText("Failed")
            self.ando_status_label.setStyleSheet("color: red;")
            QMessageBox.warning(self, "Connection Failed", "Failed to connect to Ando OSA")
    
    def test_arroyo_command(self, name: str, func, *args):
        """Test an Arroyo command"""
        if not self.arroyo_ctrl or not self.arroyo_ctrl.connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Arroyo first")
            return
        
        self.run_test("Arroyo", name, func, *args)
    
    def test_ando_command(self, name: str, func, *args):
        """Test an Ando command"""
        if not self.ando_ctrl or not self.ando_ctrl.connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Ando OSA first")
            return
        
        self.run_test("Ando", name, func, *args)
    
    def run_test(self, instrument: str, name: str, func, *args):
        """Run a test command"""
        controller = self.arroyo_ctrl if instrument == "Arroyo" else self.ando_ctrl
        
        try:
            import time
            start_time = time.time()
            response = func(*args)
            duration = (time.time() - start_time) * 1000
            
            result = {
                'timestamp': datetime.now().strftime("%H:%M:%S"),
                'instrument': instrument,
                'command': name,
                'status': 'PASS' if (response is not None and response is not False) else 'FAIL',
                'response': str(response)[:100] if response is not None else 'None',
                'duration_ms': round(duration, 2)
            }
            
            self.add_result(result)
        except Exception as e:
            result = {
                'timestamp': datetime.now().strftime("%H:%M:%S"),
                'instrument': instrument,
                'command': name,
                'status': 'ERROR',
                'response': str(e),
                'duration_ms': 0
            }
            self.add_result(result)
    
    def add_result(self, result: Dict[str, Any]):
        """Add result to table"""
        self.test_results.append(result)
        
        row = self.results_table.rowCount()
        self.results_table.insertRow(row)
        
        # Color code by status
        color = QColor(200, 255, 200) if result['status'] == 'PASS' else \
                QColor(255, 200, 200) if result['status'] == 'FAIL' else \
                QColor(255, 255, 200)
        
        items = [
            QTableWidgetItem(result['timestamp']),
            QTableWidgetItem(f"{result['instrument']}::{result['command']}"),
            QTableWidgetItem(result['status']),
            QTableWidgetItem(result['response']),
            QTableWidgetItem(f"{result['duration_ms']:.2f}")
        ]
        
        for item in items:
            item.setBackground(color)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        
        for i, item in enumerate(items):
            self.results_table.setItem(row, i, item)
        
        # Auto-scroll to bottom
        self.results_table.scrollToBottom()
    
    def run_all_arroyo_tests(self):
        """Run all Arroyo tests"""
        if not self.arroyo_ctrl or not self.arroyo_ctrl.connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Arroyo first")
            return
        
        tests = [
            ("read_temperature", self.arroyo_ctrl.read_temperature),
            ("read_set_temperature", self.arroyo_ctrl.read_set_temperature),
            ("set_tec_temperature", self.arroyo_ctrl.set_tec_temperature, 25.0),
            ("read_laser_current", self.arroyo_ctrl.read_laser_current),
            ("set_laser_current", self.arroyo_ctrl.set_laser_current, 0.1),
            ("read_laser_power", self.arroyo_ctrl.read_laser_power),
            ("read_output", self.arroyo_ctrl.read_output),
            ("set_output", self.arroyo_ctrl.set_output, True),
            ("read_laser_output", self.arroyo_ctrl.laser_read_output),
        ]
        
        for test in tests:
            self.test_arroyo_command(test[0], test[1], *test[2:])
            QApplication.processEvents()
    
    def run_all_ando_tests(self):
        """Run all Ando tests"""
        if not self.ando_ctrl or not self.ando_ctrl.connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Ando OSA first")
            return
        
        tests = [
            ("get_center_wavelength", self.ando_ctrl.get_center_wavelength),
            ("set_center_wavelength", self.ando_ctrl.set_center_wavelength, 1550.0),
            ("get_span", self.ando_ctrl.get_span),
            ("set_span", self.ando_ctrl.set_span, 2.0),
            ("get_resolution", self.ando_ctrl.get_resolution),
            ("configure_sweep", self.ando_ctrl.configure_sweep, 1550.0, 2.0, 0.1),
            ("trigger_sweep", self.ando_ctrl.trigger_sweep),
            ("read_fwhm", self.ando_ctrl.read_fwhm),
            ("read_smsr", self.ando_ctrl.read_smsr),
            ("read_peak_wavelength", self.ando_ctrl.read_peak_wavelength),
        ]
        
        for test in tests:
            self.test_ando_command(test[0], test[1], *test[2:])
            QApplication.processEvents()
    
    def clear_results(self):
        """Clear results table"""
        self.results_table.setRowCount(0)
        self.test_results.clear()
    
    def save_results(self):
        """Save results to file"""
        if not self.test_results:
            QMessageBox.information(self, "No Results", "No results to save")
            return
        
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save Results", "", "JSON Files (*.json);;All Files (*)"
        )
        
        if filename:
            report = {
                'test_date': datetime.now().isoformat(),
                'results': self.test_results
            }
            
            with open(filename, 'w') as f:
                json.dump(report, f, indent=2)
            
            QMessageBox.information(self, "Saved", f"Results saved to {filename}")
    
    def load_results(self):
        """Load results from file"""
        filename, _ = QFileDialog.getOpenFileName(
            self, "Load Results", "", "JSON Files (*.json);;All Files (*)"
        )
        
        if filename:
            try:
                with open(filename, 'r') as f:
                    data = json.load(f)
                
                self.clear_results()
                for result in data.get('results', []):
                    self.add_result(result)
                
                QMessageBox.information(self, "Loaded", f"Loaded {len(data.get('results', []))} results")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load results: {e}")


def main():
    """Main function"""
    app = QApplication(sys.argv)
    window = InstrumentTestGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

