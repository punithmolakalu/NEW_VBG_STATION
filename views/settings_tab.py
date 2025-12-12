"""
Settings Tab - Configure instruments and database
"""

import serial.tools.list_ports as port_list
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QComboBox, QPushButton, QGroupBox, QCheckBox,
                             QLineEdit, QFormLayout, QMessageBox, QDoubleSpinBox, 
                             QSpinBox, QScrollArea)
from PyQt5.QtCore import Qt

from models.settings import SettingsManager


class SettingsTab(QWidget):
    """Settings configuration tab"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.settings_manager = SettingsManager()
        self.test_execution_tab_ref = None  # Will be set by main window
        self.init_ui()
        self.load_settings()
    
    def init_ui(self):
        """Initialize UI"""
        # Create scroll area for settings
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # Create main widget for scroll area
        scroll_widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Arroyo Settings Group
        arroyo_group = QGroupBox("Arroyo TEC/Laser Controller Settings")
        arroyo_layout = QFormLayout()
        arroyo_layout.setSpacing(10)
        
        # Device Mode Selection
        self.arroyo_mode_combo = QComboBox()
        self.arroyo_mode_combo.addItems(['combo', 'separate', 'tec_only', 'laser_only'])
        self.arroyo_mode_combo.currentTextChanged.connect(self.on_arroyo_mode_changed)
        arroyo_layout.addRow("Device Mode:", self.arroyo_mode_combo)
        
        # COM Port Selection (for combo/single-device modes)
        port_layout = QHBoxLayout()
        self.arroyo_port_combo = QComboBox()
        self.arroyo_port_combo.setMinimumWidth(200)
        self.arroyo_port_combo.setEditable(True)
        self.arroyo_port_combo.lineEdit().setPlaceholderText("Auto-detect")
        self.refresh_ports()
        
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh_ports)
        refresh_btn.setMaximumWidth(80)
        
        port_layout.addWidget(self.arroyo_port_combo)
        port_layout.addWidget(refresh_btn)
        port_layout.addStretch()
        self.arroyo_port_label = QLabel("COM Port:")
        arroyo_layout.addRow(self.arroyo_port_label, port_layout)
        
        # TEC Port (for separate mode)
        tec_port_layout = QHBoxLayout()
        self.arroyo_tec_port_combo = QComboBox()
        self.arroyo_tec_port_combo.setMinimumWidth(200)
        self.arroyo_tec_port_combo.setEditable(True)
        self.arroyo_tec_port_combo.lineEdit().setPlaceholderText("Auto-detect")
        self.refresh_ports_tec()
        
        detect_tec_btn = QPushButton("Detect TEC")
        detect_tec_btn.clicked.connect(self.detect_arroyo_devices)
        detect_tec_btn.setMaximumWidth(100)
        
        tec_port_layout.addWidget(self.arroyo_tec_port_combo)
        tec_port_layout.addWidget(detect_tec_btn)
        tec_port_layout.addStretch()
        self.arroyo_tec_port_label = QLabel("TEC Port:")
        self.arroyo_tec_port_label.setVisible(False)
        self.arroyo_tec_port_combo.setVisible(False)
        detect_tec_btn.setVisible(False)
        arroyo_layout.addRow(self.arroyo_tec_port_label, tec_port_layout)
        
        # Laser Port (for separate mode)
        laser_port_layout = QHBoxLayout()
        self.arroyo_laser_port_combo = QComboBox()
        self.arroyo_laser_port_combo.setMinimumWidth(200)
        self.arroyo_laser_port_combo.setEditable(True)
        self.arroyo_laser_port_combo.lineEdit().setPlaceholderText("Auto-detect")
        self.refresh_ports_laser()
        
        detect_laser_btn = QPushButton("Detect Laser")
        detect_laser_btn.clicked.connect(self.detect_arroyo_devices)
        detect_laser_btn.setMaximumWidth(100)
        
        laser_port_layout.addWidget(self.arroyo_laser_port_combo)
        laser_port_layout.addWidget(detect_laser_btn)
        laser_port_layout.addStretch()
        self.arroyo_laser_port_label = QLabel("Laser Port:")
        self.arroyo_laser_port_label.setVisible(False)
        self.arroyo_laser_port_combo.setVisible(False)
        detect_laser_btn.setVisible(False)
        arroyo_layout.addRow(self.arroyo_laser_port_label, laser_port_layout)
        
        # Simulation Mode
        self.arroyo_sim_check = QCheckBox("Enable Simulation Mode")
        arroyo_layout.addRow("", self.arroyo_sim_check)
        
        # Max Laser Current Limit (in mA)
        self.max_laser_current_spin = QDoubleSpinBox()
        self.max_laser_current_spin.setRange(0.0, 5000.0)  # 0 to 5000 mA
        self.max_laser_current_spin.setDecimals(1)
        self.max_laser_current_spin.setSuffix(" mA")
        self.max_laser_current_spin.setValue(500.0)  # Default 500 mA
        arroyo_layout.addRow("Max Laser Current:", self.max_laser_current_spin)
        
        arroyo_group.setLayout(arroyo_layout)
        layout.addWidget(arroyo_group)
        
        # Ando OSA Settings Group
        ando_group = QGroupBox("Ando OSA Settings")
        ando_layout = QFormLayout()
        ando_layout.setSpacing(10)
        
        # GPIB Address
        gpib_layout = QHBoxLayout()
        self.ando_gpib_combo = QComboBox()
        self.ando_gpib_combo.setMinimumWidth(200)
        self.ando_gpib_combo.setEditable(True)
        self.ando_gpib_combo.lineEdit().setPlaceholderText("Auto-detect (e.g., GPIB0::10::INSTR)")
        self.ando_gpib_combo.addItems([
            "GPIB0::10::INSTR",
            "GPIB0::11::INSTR",
            "GPIB0::12::INSTR",
            "GPIB0::13::INSTR",
            "GPIB0::14::INSTR",
            "GPIB0::15::INSTR"
        ])
        
        scan_gpib_btn = QPushButton("Scan GPIB")
        scan_gpib_btn.clicked.connect(self.scan_gpib_devices)
        scan_gpib_btn.setMaximumWidth(100)
        
        gpib_layout.addWidget(self.ando_gpib_combo)
        gpib_layout.addWidget(scan_gpib_btn)
        gpib_layout.addStretch()
        ando_layout.addRow("GPIB Address:", gpib_layout)
        
        # Simulation Mode
        self.ando_sim_check = QCheckBox("Enable Simulation Mode")
        ando_layout.addRow("", self.ando_sim_check)
        
        ando_group.setLayout(ando_layout)
        layout.addWidget(ando_group)
        
        # Database Settings Group
        db_group = QGroupBox("Database Settings")
        db_layout = QFormLayout()
        db_layout.setSpacing(10)
        
        # Enable Database
        self.db_enable_check = QCheckBox("Enable Database Logging")
        db_layout.addRow("", self.db_enable_check)
        
        # Database Server
        self.db_server_edit = QLineEdit()
        self.db_server_edit.setPlaceholderText("451-srv-ipssql1\\ipssqlsrv")
        db_layout.addRow("Server:", self.db_server_edit)
        
        # Database Name
        self.db_name_edit = QLineEdit()
        self.db_name_edit.setPlaceholderText("IPSMES")
        db_layout.addRow("Database:", self.db_name_edit)
        
        db_group.setLayout(db_layout)
        layout.addWidget(db_group)
        
        # Camera Settings Group
        camera_group = QGroupBox("Camera Settings")
        camera_layout = QFormLayout()
        camera_layout.setSpacing(10)
        
        self.camera_enable_check = QCheckBox("Enable Camera")
        camera_layout.addRow("", self.camera_enable_check)
        
        self.camera_sim_check = QCheckBox("Simulation Mode")
        camera_layout.addRow("", self.camera_sim_check)
        
        camera_info_label = QLabel("Note: Camera selection is configured in the Camera Window settings tab")
        camera_info_label.setWordWrap(True)
        camera_info_label.setStyleSheet("color: gray; font-style: italic;")
        camera_layout.addRow("", camera_info_label)
        
        camera_group.setLayout(camera_layout)
        layout.addWidget(camera_group)
        
        # Power Meter Settings Group
        power_meter_group = QGroupBox("Power Meter Settings (Gentec)")
        power_meter_layout = QFormLayout()
        power_meter_layout.setSpacing(10)
        
        self.power_meter_enable_check = QCheckBox("Enable Power Meter")
        power_meter_layout.addRow("", self.power_meter_enable_check)
        
        self.power_meter_sim_check = QCheckBox("Simulation Mode")
        power_meter_layout.addRow("", self.power_meter_sim_check)
        
        power_meter_port_layout = QHBoxLayout()
        self.power_meter_port_combo = QComboBox()
        self.power_meter_port_combo.setMinimumWidth(200)
        self.power_meter_port_combo.setEditable(True)
        self.power_meter_port_combo.lineEdit().setPlaceholderText("Auto-detect")
        self.refresh_power_meter_ports()
        power_meter_port_layout.addWidget(self.power_meter_port_combo)
        
        power_meter_refresh_btn = QPushButton("Refresh")
        power_meter_refresh_btn.clicked.connect(self.refresh_power_meter_ports)
        power_meter_refresh_btn.setMaximumWidth(80)
        power_meter_port_layout.addWidget(power_meter_refresh_btn)
        power_meter_layout.addRow("Port/GPIB:", power_meter_port_layout)
        
        power_meter_group.setLayout(power_meter_layout)
        layout.addWidget(power_meter_group)
        
        # Omnicure Settings Group
        omnicure_group = QGroupBox("Omnicure Settings (LX500)")
        omnicure_layout = QFormLayout()
        omnicure_layout.setSpacing(10)
        
        self.omnicure_enable_check = QCheckBox("Enable Omnicure")
        omnicure_layout.addRow("", self.omnicure_enable_check)
        
        self.omnicure_sim_check = QCheckBox("Simulation Mode")
        omnicure_layout.addRow("", self.omnicure_sim_check)
        
        omnicure_port_layout = QHBoxLayout()
        self.omnicure_port_combo = QComboBox()
        self.omnicure_port_combo.setMinimumWidth(200)
        self.omnicure_port_combo.setEditable(True)
        self.omnicure_port_combo.lineEdit().setPlaceholderText("Auto-detect")
        self.refresh_omnicure_ports()
        omnicure_port_layout.addWidget(self.omnicure_port_combo)
        
        omnicure_refresh_btn = QPushButton("Refresh")
        omnicure_refresh_btn.clicked.connect(self.refresh_omnicure_ports)
        omnicure_refresh_btn.setMaximumWidth(80)
        omnicure_port_layout.addWidget(omnicure_refresh_btn)
        omnicure_layout.addRow("COM Port:", omnicure_port_layout)
        
        omnicure_group.setLayout(omnicure_layout)
        layout.addWidget(omnicure_group)
        
        # Test Settings Group
        test_group = QGroupBox("Test Settings")
        test_layout = QFormLayout()
        test_layout.setSpacing(10)
        
        # Auto-center wavelength
        self.auto_center_check = QCheckBox("Auto-center wavelength before test")
        self.auto_center_check.setToolTip("When enabled, automatically finds peak wavelength with 10nm span before starting test")
        test_layout.addRow("", self.auto_center_check)
        
        test_group.setLayout(test_layout)
        layout.addWidget(test_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.reconnect_button = QPushButton("Reconnect Instruments")
        self.reconnect_button.clicked.connect(self.reconnect_instruments)
        button_layout.addWidget(self.reconnect_button)
        
        self.save_button = QPushButton("Save Settings")
        self.save_button.setObjectName("run_button")  # Use run button style
        self.save_button.clicked.connect(self.save_settings)
        button_layout.addWidget(self.save_button)
        layout.addLayout(button_layout)
        
        layout.addStretch()
        scroll_widget.setLayout(layout)
        
        # Set scroll widget
        scroll.setWidget(scroll_widget)
        
        # Create outer layout for scroll area
        outer_layout = QVBoxLayout()
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(scroll)
        self.setLayout(outer_layout)
    
    def refresh_ports(self):
        """Refresh available COM ports"""
        self.arroyo_port_combo.clear()
        self.arroyo_port_combo.addItem("Auto-detect", None)
        
        ports = list(port_list.comports())
        for port in ports:
            port_name = port.device
            description = port.description
            self.arroyo_port_combo.addItem(f"{port_name} - {description}", port_name)
    
    def refresh_ports_tec(self):
        """Refresh TEC port combo"""
        self.arroyo_tec_port_combo.clear()
        self.arroyo_tec_port_combo.addItem("Auto-detect", None)
        
        ports = list(port_list.comports())
        for port in ports:
            port_name = port.device
            description = port.description
            self.arroyo_tec_port_combo.addItem(f"{port_name} - {description}", port_name)
    
    def refresh_ports_laser(self):
        """Refresh Laser port combo"""
        self.arroyo_laser_port_combo.clear()
        self.arroyo_laser_port_combo.addItem("Auto-detect", None)
        
        ports = list(port_list.comports())
        for port in ports:
            port_name = port.device
            description = port.description
            self.arroyo_laser_port_combo.addItem(f"{port_name} - {description}", port_name)
    
    def refresh_power_meter_ports(self):
        """Refresh Power Meter port combo"""
        if not hasattr(self, 'power_meter_port_combo'):
            return
        self.power_meter_port_combo.clear()
        self.power_meter_port_combo.addItem("Auto-detect", None)
        
        ports = list(port_list.comports())
        for port in ports:
            port_name = port.device
            description = port.description
            self.power_meter_port_combo.addItem(f"{port_name} - {description}", port_name)
    
    def refresh_omnicure_ports(self):
        """Refresh Omnicure port combo"""
        if not hasattr(self, 'omnicure_port_combo'):
            return
        self.omnicure_port_combo.clear()
        self.omnicure_port_combo.addItem("Auto-detect", None)
        
        ports = list(port_list.comports())
        for port in ports:
            port_name = port.device
            description = port.description
            self.omnicure_port_combo.addItem(f"{port_name} - {description}", port_name)
    
    def on_arroyo_mode_changed(self, mode: str):
        """Handle Arroyo mode change - show/hide appropriate port fields"""
        if mode == 'combo':
            # Show single port field
            self.arroyo_port_label.setVisible(True)
            self.arroyo_port_combo.setVisible(True)
            # Hide separate port fields
            self.arroyo_tec_port_label.setVisible(False)
            self.arroyo_tec_port_combo.setVisible(False)
            self.arroyo_laser_port_label.setVisible(False)
            self.arroyo_laser_port_combo.setVisible(False)
            # Hide detect buttons
            for btn in self.findChildren(QPushButton):
                if btn.text() in ["Detect TEC", "Detect Laser"]:
                    btn.setVisible(False)
        elif mode in ['tec_only', 'laser_only']:
            # Show single port field
            self.arroyo_port_label.setVisible(True)
            self.arroyo_port_combo.setVisible(True)
            # Hide separate port fields
            self.arroyo_tec_port_label.setVisible(False)
            self.arroyo_tec_port_combo.setVisible(False)
            self.arroyo_laser_port_label.setVisible(False)
            self.arroyo_laser_port_combo.setVisible(False)
            # Hide detect buttons
            for btn in self.findChildren(QPushButton):
                if btn.text() in ["Detect TEC", "Detect Laser"]:
                    btn.setVisible(False)
        elif mode == 'separate':
            # Hide single port field
            self.arroyo_port_label.setVisible(False)
            self.arroyo_port_combo.setVisible(False)
            # Show separate port fields
            self.arroyo_tec_port_label.setVisible(True)
            self.arroyo_tec_port_combo.setVisible(True)
            self.arroyo_laser_port_label.setVisible(True)
            self.arroyo_laser_port_combo.setVisible(True)
            # Show detect buttons
            for btn in self.findChildren(QPushButton):
                if btn.text() == "Detect TEC":
                    btn.setVisible(True)
                elif btn.text() == "Detect Laser":
                    btn.setVisible(True)
    
    def detect_arroyo_devices(self):
        """Scan COM ports and detect Arroyo devices"""
        import serial
        from time import sleep
        
        ports = list(port_list.comports())
        arroyo_devices = []
        
        for port_info in ports:
            port = port_info.device
            description = port_info.description
            
            # Check if it looks like an Arroyo device
            if "USB Serial Port" in description or "Arroyo" in description or "FTDI" in description:
                try:
                    # Try to connect and query IDN
                    test_ser = serial.Serial(port=port, baudrate=115200, timeout=0.5)
                    test_ser.write(b'*IDN?\r\n')
                    sleep(0.1)
                    idn_response = test_ser.read(256).decode().strip()
                    test_ser.close()
                    
                    if idn_response:
                        # Determine device type from IDN
                        idn_upper = idn_response.upper()
                        device_type = 'UNKNOWN'
                        if ('TEC' in idn_upper or 'TEMPERATURE' in idn_upper) and ('LASER' in idn_upper or 'LD' in idn_upper):
                            device_type = 'COMBO'
                        elif 'TEC' in idn_upper or 'TEMPERATURE' in idn_upper:
                            device_type = 'TEC'
                        elif 'LASER' in idn_upper or 'LD' in idn_upper:
                            device_type = 'LASER'
                        
                        arroyo_devices.append({
                            'port': port,
                            'idn': idn_response,
                            'type': device_type
                        })
                except Exception as e:
                    continue
        
        if arroyo_devices:
            # Populate combo boxes based on detected devices
            for device in arroyo_devices:
                port = device['port']
                device_type = device['type']
                display_text = f"{port} - {device_type}"
                
                if device_type in ['TEC', 'COMBO']:
                    index = self.arroyo_tec_port_combo.findData(port)
                    if index < 0:
                        self.arroyo_tec_port_combo.addItem(display_text, port)
                
                if device_type in ['LASER', 'COMBO']:
                    index = self.arroyo_laser_port_combo.findData(port)
                    if index < 0:
                        self.arroyo_laser_port_combo.addItem(display_text, port)
            
            QMessageBox.information(self, "Device Detection", 
                                  f"Found {len(arroyo_devices)} Arroyo device(s).\n"
                                  f"Ports have been populated in the dropdown menus.")
        else:
            QMessageBox.warning(self, "Device Detection", "No Arroyo devices found.")
    
    def scan_gpib_devices(self):
        """Scan for GPIB devices"""
        try:
            import pyvisa
            rm = pyvisa.ResourceManager()
            resources = rm.list_resources()
            
            if resources:
                self.ando_gpib_combo.clear()
                for resource in resources:
                    if 'GPIB' in resource or 'ASRL' in resource:
                        self.ando_gpib_combo.addItem(resource, resource)
                
                if self.ando_gpib_combo.count() > 0:
                    QMessageBox.information(self, "GPIB Scan", 
                                          f"Found {self.ando_gpib_combo.count()} GPIB device(s)")
                else:
                    QMessageBox.warning(self, "GPIB Scan", "No GPIB devices found")
            else:
                QMessageBox.warning(self, "GPIB Scan", "No instruments found")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to scan GPIB devices:\n{str(e)}")
    
    def load_settings(self):
        """Load settings into UI"""
        settings = self.settings_manager.get_settings()
        
        # Arroyo settings
        mode = getattr(settings, 'arroyo_mode', 'combo')
        self.arroyo_mode_combo.setCurrentText(mode)
        self.on_arroyo_mode_changed(mode)  # Update UI visibility
        
        if settings.arroyo_port:
            index = self.arroyo_port_combo.findData(settings.arroyo_port)
            if index >= 0:
                self.arroyo_port_combo.setCurrentIndex(index)
            else:
                self.arroyo_port_combo.setCurrentText(settings.arroyo_port)
        else:
            self.arroyo_port_combo.setCurrentIndex(0)  # Auto-detect
        
        if settings.arroyo_tec_port:
            index = self.arroyo_tec_port_combo.findData(settings.arroyo_tec_port)
            if index >= 0:
                self.arroyo_tec_port_combo.setCurrentIndex(index)
            else:
                self.arroyo_tec_port_combo.setCurrentText(settings.arroyo_tec_port)
        else:
            self.arroyo_tec_port_combo.setCurrentIndex(0)  # Auto-detect
        
        if settings.arroyo_laser_port:
            index = self.arroyo_laser_port_combo.findData(settings.arroyo_laser_port)
            if index >= 0:
                self.arroyo_laser_port_combo.setCurrentIndex(index)
            else:
                self.arroyo_laser_port_combo.setCurrentText(settings.arroyo_laser_port)
        else:
            self.arroyo_laser_port_combo.setCurrentIndex(0)  # Auto-detect
        
        self.arroyo_sim_check.setChecked(settings.arroyo_simulation)
        self.max_laser_current_spin.setValue(settings.max_laser_current_ma)
        
        # Ando settings
        if settings.ando_gpib_address:
            index = self.ando_gpib_combo.findText(settings.ando_gpib_address)
            if index >= 0:
                self.ando_gpib_combo.setCurrentIndex(index)
            else:
                self.ando_gpib_combo.setCurrentText(settings.ando_gpib_address)
        else:
            self.ando_gpib_combo.setCurrentIndex(-1)  # Clear selection
        
        self.ando_sim_check.setChecked(settings.ando_simulation)
        
        # Database settings
        self.db_enable_check.setChecked(settings.database_enabled)
        self.db_server_edit.setText(settings.database_server)
        self.db_name_edit.setText(settings.database_name)
        
        # Camera settings
        self.camera_enable_check.setChecked(getattr(settings, 'camera_enabled', False))
        self.camera_sim_check.setChecked(getattr(settings, 'camera_simulation', True))
        # Note: camera_device_ids is now handled in camera window settings tab
        
        # Power Meter settings
        self.power_meter_enable_check.setChecked(getattr(settings, 'power_meter_enabled', False))
        self.power_meter_sim_check.setChecked(getattr(settings, 'power_meter_simulation', True))
        if getattr(settings, 'power_meter_port', None):
            index = self.power_meter_port_combo.findText(settings.power_meter_port)
            if index >= 0:
                self.power_meter_port_combo.setCurrentIndex(index)
            else:
                self.power_meter_port_combo.setCurrentText(settings.power_meter_port)
        
        # Omnicure settings
        self.omnicure_enable_check.setChecked(getattr(settings, 'omnicure_enabled', True))
        self.omnicure_sim_check.setChecked(getattr(settings, 'omnicure_simulation', False))
        if getattr(settings, 'omnicure_port', None):
            index = self.omnicure_port_combo.findData(settings.omnicure_port)
            if index >= 0:
                self.omnicure_port_combo.setCurrentIndex(index)
            else:
                self.omnicure_port_combo.setCurrentText(settings.omnicure_port)
        else:
            self.omnicure_port_combo.setCurrentIndex(0)  # Auto-detect
        
        # Test settings
        self.auto_center_check.setChecked(getattr(settings, 'auto_center_wavelength', True))
    
    def reconnect_instruments(self):
        """Reconnect instruments with current settings"""
        # Save settings first
        if not self._save_settings_internal():
            return
        
        # Use reference if available, otherwise try to find via parent
        test_tab = self.test_execution_tab_ref
        if not test_tab:
            main_window = self.parent()
            while main_window and not hasattr(main_window, 'test_execution_tab'):
                main_window = main_window.parent()
            if main_window:
                test_tab = main_window.test_execution_tab
        
        if test_tab:
            # Disconnect existing connections
            if test_tab.arroyo_ctrl:
                test_tab.arroyo_ctrl.disconnect()
            if test_tab.ando_ctrl:
                test_tab.ando_ctrl.disconnect()
            if test_tab.db_manager and test_tab.db_manager.is_connected():
                test_tab.db_manager.disconnect()
            
            # Reconnect with new settings
            test_tab.connect_instruments()
            
            # Update main window status bar
            main_window = self.parent()
            while main_window and not hasattr(main_window, 'update_connection_status'):
                main_window = main_window.parent()
            if main_window:
                main_window.update_connection_status()
            
            QMessageBox.information(self, "Reconnected", 
                                   "Instruments have been reconnected with new settings.")
        else:
            QMessageBox.warning(self, "Warning", 
                               "Could not find test execution tab.\n"
                               "Settings saved. Please restart the application.")
    
    def save_settings(self):
        """Save settings from UI"""
        if self._save_settings_internal():
            QMessageBox.information(self, "Settings Saved", 
                                   "Settings have been saved successfully.\n"
                                   "Click 'Reconnect Instruments' to apply changes immediately.")
    
    def _save_settings_internal(self) -> bool:
        """Internal method to save settings"""
        try:
            # Get Arroyo mode
            arroyo_mode = self.arroyo_mode_combo.currentText()
            
            # Get Arroyo ports based on mode
            arroyo_port = None
            arroyo_tec_port = None
            arroyo_laser_port = None
            
            if arroyo_mode == 'combo' or arroyo_mode in ['tec_only', 'laser_only']:
                port_data = self.arroyo_port_combo.currentData()
                if port_data is None and self.arroyo_port_combo.currentText() != "Auto-detect":
                    arroyo_port = self.arroyo_port_combo.currentText() or None
                else:
                    arroyo_port = port_data
            elif arroyo_mode == 'separate':
                tec_port_data = self.arroyo_tec_port_combo.currentData()
                if tec_port_data is None and self.arroyo_tec_port_combo.currentText() != "Auto-detect":
                    arroyo_tec_port = self.arroyo_tec_port_combo.currentText() or None
                else:
                    arroyo_tec_port = tec_port_data
                
                laser_port_data = self.arroyo_laser_port_combo.currentData()
                if laser_port_data is None and self.arroyo_laser_port_combo.currentText() != "Auto-detect":
                    arroyo_laser_port = self.arroyo_laser_port_combo.currentText() or None
                else:
                    arroyo_laser_port = laser_port_data
            
            # Get Ando GPIB address
            ando_gpib = self.ando_gpib_combo.currentText().strip()
            if not ando_gpib or ando_gpib == "Auto-detect":
                ando_gpib = None
            
            
            # Get Power Meter port
            power_meter_port_data = self.power_meter_port_combo.currentData()
            power_meter_port = power_meter_port_data if power_meter_port_data else (
                self.power_meter_port_combo.currentText() if self.power_meter_port_combo.currentText() and 
                self.power_meter_port_combo.currentText() != "Auto-detect" else None
            )
            
            # Get Omnicure port
            omnicure_port_data = self.omnicure_port_combo.currentData()
            omnicure_port = omnicure_port_data if omnicure_port_data else (
                self.omnicure_port_combo.currentText() if self.omnicure_port_combo.currentText() and 
                self.omnicure_port_combo.currentText() != "Auto-detect" else None
            )
            
            # Camera device IDs are managed in camera window settings tab
            
            # Update settings
            self.settings_manager.update_settings(
                arroyo_mode=arroyo_mode,
                arroyo_port=arroyo_port,
                arroyo_tec_port=arroyo_tec_port,
                arroyo_laser_port=arroyo_laser_port,
                arroyo_simulation=self.arroyo_sim_check.isChecked(),
                max_laser_current_ma=self.max_laser_current_spin.value(),
                ando_gpib_address=ando_gpib,
                ando_simulation=self.ando_sim_check.isChecked(),
                database_enabled=self.db_enable_check.isChecked(),
                database_server=self.db_server_edit.text().strip() or "451-srv-ipssql1\\ipssqlsrv",
                database_name=self.db_name_edit.text().strip() or "IPSMES",
                camera_enabled=self.camera_enable_check.isChecked(),
                camera_simulation=self.camera_sim_check.isChecked(),
                power_meter_enabled=self.power_meter_enable_check.isChecked(),
                power_meter_simulation=self.power_meter_sim_check.isChecked(),
                power_meter_port=power_meter_port,
                omnicure_enabled=self.omnicure_enable_check.isChecked(),
                omnicure_simulation=self.omnicure_sim_check.isChecked(),
                omnicure_port=omnicure_port,
                auto_center_wavelength=self.auto_center_check.isChecked()
            )
            return True
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save settings:\n{str(e)}")
            return False
    
    def get_settings(self):
        """Get current settings"""
        return self.settings_manager.get_settings()

