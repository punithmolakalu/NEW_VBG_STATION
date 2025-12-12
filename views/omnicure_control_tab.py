"""
Omnicure UV Cure Control Tab - Manual control of Omnicure UV curing system
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QSpinBox, QDoubleSpinBox, QPushButton, QGroupBox,
                             QFormLayout, QMessageBox, QCheckBox)
from PyQt5.QtCore import Qt, QTimer
import logging

from controllers.omnicure_controller import OmnicureController
from typing import Optional


class OmnicureControlTab(QWidget):
    """Tab for manual Omnicure UV cure control"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.omnicure_controller: Optional[OmnicureController] = None
        self.logger = logging.getLogger(__name__)
        self.init_ui()
        
        # Timer for checking controller connection
        self.check_timer = QTimer()
        self.check_timer.timeout.connect(self.check_controller_connection)
        self.check_timer.start(1000)  # Check every second
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Connection Status Group
        status_group = QGroupBox("Connection Status")
        status_layout = QVBoxLayout()
        
        self.status_label = QLabel("Not Connected")
        self.status_label.setStyleSheet("color: red; font-weight: bold;")
        status_layout.addWidget(self.status_label)
        
        self.port_label = QLabel("Port: N/A")
        status_layout.addWidget(self.port_label)
        
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)
        
        # Cure Settings Group
        cure_group = QGroupBox("UV Cure Settings")
        cure_layout = QFormLayout()
        cure_layout.setSpacing(10)
        
        self.intensity_spin = QSpinBox()
        self.intensity_spin.setRange(0, 100)
        self.intensity_spin.setSuffix(" %")
        self.intensity_spin.setValue(100)
        cure_layout.addRow("Intensity:", self.intensity_spin)
        
        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(0.1, 3600.0)
        self.duration_spin.setDecimals(1)
        self.duration_spin.setSuffix(" s")
        self.duration_spin.setValue(60.0)
        cure_layout.addRow("Duration:", self.duration_spin)
        
        self.continuous_check = QCheckBox("Continuous Mode")
        self.continuous_check.setChecked(False)
        cure_layout.addRow("", self.continuous_check)
        
        cure_group.setLayout(cure_layout)
        layout.addWidget(cure_group)
        
        # Control Buttons
        control_layout = QHBoxLayout()
        
        self.start_button = QPushButton("Start Cure")
        self.start_button.setStyleSheet("background-color: #4ecdc4; color: white; font-weight: bold; padding: 10px;")
        self.start_button.clicked.connect(self.on_start_cure)
        control_layout.addWidget(self.start_button)
        
        self.stop_button = QPushButton("Stop Cure")
        self.stop_button.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold; padding: 10px;")
        self.stop_button.clicked.connect(self.on_stop_cure)
        control_layout.addWidget(self.stop_button)
        
        control_layout.addStretch()
        layout.addLayout(control_layout)
        
        # Current Status Group
        current_status_group = QGroupBox("Current Status")
        current_status_layout = QFormLayout()
        
        self.cure_status_label = QLabel("Inactive")
        self.cure_status_label.setStyleSheet("color: gray;")
        current_status_layout.addRow("Cure Status:", self.cure_status_label)
        
        self.current_intensity_label = QLabel("0 %")
        current_status_layout.addRow("Current Intensity:", self.current_intensity_label)
        
        current_status_group.setLayout(current_status_layout)
        layout.addWidget(current_status_group)
        
        layout.addStretch()
        self.setLayout(layout)
        
        self.update_ui()
    
    def set_omnicure_controller(self, controller: OmnicureController):
        """Set the Omnicure controller (called from main window)"""
        self.omnicure_controller = controller
        self.logger.info("Omnicure controller set from Test Execution tab - both tabs now share the same controller")
        self.update_ui()
    
    def check_controller_connection(self):
        """Check if controller is available from Test Execution tab"""
        if self.omnicure_controller is None:
            # Try to get controller from test execution tab if available
            # This is a delayed check in case the controller isn't ready yet
            try:
                from PyQt5.QtWidgets import QApplication
                app = QApplication.instance()
                if app:
                    for widget in app.allWidgets():
                        widget_name = widget.__class__.__name__
                        if widget_name == 'TestExecutionTab':
                            if hasattr(widget, 'omnicure_ctrl') and widget.omnicure_ctrl:
                                self.omnicure_controller = widget.omnicure_ctrl
                                self.logger.info("Using Omnicure controller from Test Execution tab")
                                self.logger.info("Omnicure tab: Connected to controller from Test Execution tab (delayed check)")
                                self.update_ui()
                                break
            except Exception as e:
                pass  # Silently fail if widget search doesn't work
        
        self.update_ui()
    
    def update_ui(self):
        """Update UI based on controller state"""
        if self.omnicure_controller:
            if self.omnicure_controller.connected:
                self.status_label.setText("Connected")
                self.status_label.setStyleSheet("color: green; font-weight: bold;")
                self.port_label.setText(f"Port: {self.omnicure_controller.port or 'N/A'}")
                
                # Update cure status
                if self.omnicure_controller.cure_active:
                    self.cure_status_label.setText("Active")
                    self.cure_status_label.setStyleSheet("color: red; font-weight: bold;")
                    self.start_button.setEnabled(False)
                    self.stop_button.setEnabled(True)
                else:
                    self.cure_status_label.setText("Inactive")
                    self.cure_status_label.setStyleSheet("color: gray;")
                    self.start_button.setEnabled(True)
                    self.stop_button.setEnabled(False)
                
                self.current_intensity_label.setText(f"{self.omnicure_controller.cure_intensity} %")
            else:
                self.status_label.setText("Not Connected")
                self.status_label.setStyleSheet("color: red; font-weight: bold;")
                self.port_label.setText("Port: N/A")
                self.start_button.setEnabled(False)
                self.stop_button.setEnabled(False)
        else:
            self.status_label.setText("Controller Not Available")
            self.status_label.setStyleSheet("color: orange; font-weight: bold;")
            self.port_label.setText("Port: N/A")
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(False)
    
    def on_start_cure(self):
        """Start UV cure"""
        if not self.omnicure_controller:
            QMessageBox.warning(self, "Error", "Omnicure controller not available")
            return
        
        if not self.omnicure_controller.connected:
            QMessageBox.warning(self, "Error", "Omnicure device not connected")
            return
        
        intensity = self.intensity_spin.value()
        duration = self.duration_spin.value()
        continuous = self.continuous_check.isChecked()
        
        if self.omnicure_controller.start_cure(intensity, duration, continuous):
            self.logger.info(f"Started cure: {intensity}%, {duration}s, continuous={continuous}")
            self.update_ui()
        else:
            QMessageBox.warning(self, "Error", "Failed to start cure")
    
    def on_stop_cure(self):
        """Stop UV cure"""
        if not self.omnicure_controller:
            return
        
        self.omnicure_controller.stop_cure()
        self.logger.info("Stopped cure")
        self.update_ui()

