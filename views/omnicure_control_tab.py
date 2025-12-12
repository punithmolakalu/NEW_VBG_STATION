"""
Omnicure Control Tab - Control interface for Omnicure LX500 UV curing system
Exact PyQt5 conversion of Tkinter code
"""

from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QGroupBox, QFormLayout, QMessageBox,
                             QLineEdit, QDialog, QDialogButtonBox, QComboBox, QInputDialog)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QPalette, QColor
import serial
import serial.tools.list_ports
import threading
import time
import os
import configparser
import logging

from controllers.omnicure_controller import OmnicureController


class CureThread(QThread):
    """Thread for running cure operations"""
    finished = pyqtSignal(int)  # cure_type
    error = pyqtSignal(str)
    intensity_updated = pyqtSignal(int)
    time_updated = pyqtSignal(float)
    
    def __init__(self, controller, cure_type, params):
        super().__init__()
        self.controller = controller
        self.cure_type = cure_type
        self.params = params
        self.running = True
    
    def run(self):
        try:
            if self.cure_type == 1:
                self.controller.run_first_cure(
                    self.params['total_time'],
                    self.params['pulse_pct'],
                    self.params['freq'],
                    self.params['ramp'],
                    intensity_callback=lambda i: self.intensity_updated.emit(i),
                    time_callback=lambda t: self.time_updated.emit(t)
                )
            else:
                self.controller.run_second_cure(
                    self.params['cure_time'],
                    self.params['intensity'],
                    time_callback=lambda t: self.time_updated.emit(t)
                )
            self.finished.emit(self.cure_type)
        except Exception as e:
            self.error.emit(str(e))
    
    def stop(self):
        self.running = False
        if self.controller:
            self.controller.stop_cure()


class SettingsDialog(QDialog):
    """Password-protected settings dialog (exact match to Tkinter)"""
    PASSWORD = "1234@"
    
    def __init__(self, parent, cure_type, vars_list, labels):
        super().__init__(parent)
        self.cure_type = cure_type
        self.vars_list = vars_list  # Reference to list, will modify in place
        self.labels = labels
        self.entries = []
        self.setWindowTitle(f"{'First' if cure_type==1 else 'Second'} Cure Settings")
        self.setMinimumSize(400, 300)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(30, 20, 30, 20)
        
        # Entry fields
        for i, lbl in enumerate(self.labels):
            label = QLabel(lbl + ":")
            entry = QLineEdit()
            entry.setText(self.vars_list[i])
            self.entries.append(entry)
            layout.addWidget(label)
            layout.addWidget(entry)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Save Settings")
        save_btn.setStyleSheet("background-color: #16a34a; color: white; font-weight: bold; padding: 5px 10px;")
        save_btn.clicked.connect(self.save_settings)
        btn_layout.addWidget(save_btn)
        
        revert_btn = QPushButton("🔄 Revert to Default")
        revert_btn.setStyleSheet("background-color: #3b82f6; color: white; font-weight: bold; padding: 5px 10px;")
        revert_btn.clicked.connect(self.revert_defaults)
        btn_layout.addWidget(revert_btn)
        
        make_default_btn = QPushButton("💾 Make it Default")
        make_default_btn.setStyleSheet("background-color: #3b82f6; color: white; font-weight: bold; padding: 5px 10px;")
        make_default_btn.clicked.connect(self.make_default)
        btn_layout.addWidget(make_default_btn)
        
        cancel_btn = QPushButton("🔙 Back to Main")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
        self.setLayout(layout)
    
    def save_settings(self):
        for i, entry in enumerate(self.entries):
            self.vars_list[i] = entry.text().strip()
        QMessageBox.information(self, "Saved", "Settings saved!")
        self.accept()
    
    def revert_defaults(self):
        if not self.check_password():
            return
        defaults = (["120", "50", "2", "10"] if self.cure_type == 1 else ["60", "100", "Continuous"])
        for i, d in enumerate(defaults):
            if i < len(self.entries):
                self.entries[i].setText(d)
    
    def make_default(self):
        if not self.check_password():
            return
        # Save settings first
        for i, entry in enumerate(self.entries):
            self.vars_list[i] = entry.text().strip()
        
        # Save to defaults file
        fname = "first_cure_defaults.txt" if self.cure_type == 1 else "second_cure_defaults.txt"
        try:
            with open(fname, 'w') as f:
                for entry in self.entries:
                    f.write(entry.text().strip() + "\n")
            QMessageBox.information(self, "Saved", "Settings are now defaults!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save: {e}")
    
    def check_password(self):
        password, ok = QInputDialog.getText(self, "Password", "Enter password:", 
                                           QLineEdit.Password)
        if ok and password == self.PASSWORD:
            return True
        QMessageBox.critical(self, "Error", "Incorrect password.")
        return False


class OmnicureControlTab(QWidget):
    """Tab for Omnicure LX500 control (exact match to Tkinter code)"""
    
    PASSWORD = "1234@"
    CONFIG_FILE = "config.ini"
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.omnicure_controller = None
        self.logger = logging.getLogger(__name__)
        
        # Serial connection (for direct connection in tab)
        self.serial_port = None
        self.serial_connected = False
        
        # Cure state
        self.running = False
        self.current_cure = None
        self.timing_running = False
        self.cure_thread = None
        self.stopped_manually = False  # Track if cure was stopped manually
        
        # First cure settings
        self.first_vars = ["120", "50", "2", "10"]
        self.first_intensity = 0
        self.first_time = 0.0
        
        # Second cure settings
        self.second_vars = ["60", "100", "Continuous"]
        self.second_time = 0.0
        
        # Connection state
        self.config_com_port = ""
        self.config_auto_connect = True
        
        self.init_ui()
        self.load_config()
        self.load_defaults()
        
        # Connection is now handled by Settings tab and TestExecutionTab
        # Controller will be set via set_omnicure_controller() when available
        
        # Timing update timer
        self.timing_timer = QTimer()
        self.timing_timer.timeout.connect(self.update_timing)
        self.start_time = None
    
    def init_ui(self):
        """Initialize UI (exact match to Tkinter create_gui)"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Dark theme colors
        self.dark_bg = '#1e1e1e'
        self.dark_panel = '#2d2d2d'
        self.dark_text = '#ffffff'
        self.dark_text_secondary = '#b0b0b0'
        self.green_running = '#16a34a'
        self.red_stop = '#dc2626'
        self.blue_accent = '#3b82f6'
        
        # Set dark background
        self.setStyleSheet(f"background-color: {self.dark_bg}; color: {self.dark_text};")
        
        # Title
        title = QLabel("⚡ OMNICURE LX500")
        title.setFont(QFont('Arial', 20, QFont.Bold))
        title.setStyleSheet(f"color: {self.blue_accent}; background-color: {self.dark_bg};")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Main content
        content_layout = QHBoxLayout()
        
        # First Cure Panel
        self.first_group = QGroupBox("🔴 First Cure - Pulsed and Continuous Mode")
        self.first_group.setStyleSheet(f"""
            QGroupBox {{
                background-color: {self.dark_panel};
                color: {self.dark_text};
                border: 2px solid {self.dark_panel};
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }}
        """)
        first_layout = QVBoxLayout()
        
        # Buttons
        btn_layout1 = QHBoxLayout()
        first_cure_btn = QPushButton("🚀 First Cure")
        first_cure_btn.setStyleSheet(f"background-color: {self.green_running}; color: white; font-weight: bold; padding: 5px;")
        first_cure_btn.clicked.connect(self.start_first)
        btn_layout1.addWidget(first_cure_btn)
        
        update_btn1 = QPushButton("⚙️ Update Settings")
        update_btn1.clicked.connect(lambda: self.show_settings(1))
        btn_layout1.addWidget(update_btn1)
        
        revert_btn1 = QPushButton("🔄 Revert to Default")
        revert_btn1.clicked.connect(self.revert_first)
        btn_layout1.addWidget(revert_btn1)
        
        first_layout.addLayout(btn_layout1)
        
        # Display settings
        form1 = QFormLayout()
        labels1 = ["Total Cure Time (sec):", "Pulse Time Percentage (%):", 
                   "Pulsing Frequency (Hz):", "Intensity Ramp Step (%):"]
        self.first_labels = []
        for i, lbl in enumerate(labels1):
            value_label = QLabel(self.first_vars[i])
            value_label.setStyleSheet(f"color: {self.dark_text_secondary}; background-color: {self.dark_panel};")
            form1.addRow(lbl, value_label)
            self.first_labels.append(value_label)
        
        self.blink_label = QLabel("-")
        self.blink_label.setStyleSheet(f"color: {self.dark_text_secondary}; background-color: {self.dark_panel};")
        form1.addRow("ON/OFF Time per Blink (sec):", self.blink_label)
        
        first_layout.addLayout(form1)
        
        # Current Intensity
        intensity_group = QGroupBox("⚡ Current Intensity")
        intensity_group.setStyleSheet(f"""
            QGroupBox {{
                background-color: {self.dark_panel};
                color: {self.dark_text};
                border: 1px solid {self.dark_panel};
            }}
        """)
        intensity_layout = QVBoxLayout()
        self.first_intensity_label = QLabel("0%")
        self.first_intensity_label.setAlignment(Qt.AlignCenter)
        self.first_intensity_label.setStyleSheet(f"color: {self.dark_text}; background-color: {self.dark_panel};")
        intensity_layout.addWidget(self.first_intensity_label)
        intensity_group.setLayout(intensity_layout)
        first_layout.addWidget(intensity_group)
        
        # Elapsed Time
        time_group1 = QGroupBox("⏱️ Elapsed Time")
        time_group1.setStyleSheet(f"""
            QGroupBox {{
                background-color: {self.dark_panel};
                color: {self.dark_text};
                border: 1px solid {self.dark_panel};
            }}
        """)
        time_layout1 = QVBoxLayout()
        self.first_time_label = QLabel("0.000")
        self.first_time_label.setAlignment(Qt.AlignCenter)
        self.first_time_label.setStyleSheet(f"color: {self.dark_text}; background-color: {self.dark_panel};")
        time_layout1.addWidget(self.first_time_label)
        time_group1.setLayout(time_layout1)
        first_layout.addWidget(time_group1)
        
        first_layout.addStretch()
        self.first_group.setLayout(first_layout)
        content_layout.addWidget(self.first_group)
        
        # Second Cure Panel
        self.second_group = QGroupBox("🟢 Second Cure - Continuous Mode")
        self.second_group.setStyleSheet(f"""
            QGroupBox {{
                background-color: {self.dark_panel};
                color: {self.dark_text};
                border: 2px solid {self.dark_panel};
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
                font-weight: bold;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }}
        """)
        second_layout = QVBoxLayout()
        
        # Buttons
        btn_layout2 = QHBoxLayout()
        second_cure_btn = QPushButton("🚀 Second Cure")
        second_cure_btn.setStyleSheet(f"background-color: {self.green_running}; color: white; font-weight: bold; padding: 5px;")
        second_cure_btn.clicked.connect(self.start_second)
        btn_layout2.addWidget(second_cure_btn)
        
        update_btn2 = QPushButton("⚙️ Update Settings")
        update_btn2.clicked.connect(lambda: self.show_settings(2))
        btn_layout2.addWidget(update_btn2)
        
        revert_btn2 = QPushButton("🔄 Revert to Default")
        revert_btn2.clicked.connect(self.revert_second)
        btn_layout2.addWidget(revert_btn2)
        
        second_layout.addLayout(btn_layout2)
        
        # Display settings
        form2 = QFormLayout()
        labels2 = ["Cure Time (sec):", "Intensity (%):", "Mode:"]
        self.second_labels = []
        for i, lbl in enumerate(labels2):
            value_label = QLabel(self.second_vars[i])
            value_label.setStyleSheet(f"color: {self.dark_text_secondary}; background-color: {self.dark_panel};")
            form2.addRow(lbl, value_label)
            self.second_labels.append(value_label)
        
        second_layout.addLayout(form2)
        
        # Elapsed Time
        time_group2 = QGroupBox("⏱️ Elapsed Time")
        time_group2.setStyleSheet(f"""
            QGroupBox {{
                background-color: {self.dark_panel};
                color: {self.dark_text};
                border: 1px solid {self.dark_panel};
            }}
        """)
        time_layout2 = QVBoxLayout()
        self.second_time_label = QLabel("0.000")
        self.second_time_label.setAlignment(Qt.AlignCenter)
        self.second_time_label.setStyleSheet(f"color: {self.dark_text}; background-color: {self.dark_panel};")
        time_layout2.addWidget(self.second_time_label)
        time_group2.setLayout(time_layout2)
        second_layout.addWidget(time_group2)
        
        second_layout.addStretch()
        self.second_group.setLayout(second_layout)
        content_layout.addWidget(self.second_group)
        
        layout.addLayout(content_layout)
        
        # Stop Button
        stop_btn = QPushButton("🛑 STOP CURE")
        stop_btn.setStyleSheet(f"background-color: {self.red_stop}; color: white; font-weight: bold; font-size: 12pt; padding: 10px 20px;")
        stop_btn.clicked.connect(self.stop_cure)
        layout.addWidget(stop_btn)
        
        # Message label
        self.message_label = QLabel()
        self.message_label.setStyleSheet("background-color: #3b82f6; color: white; padding: 10px; font-weight: bold;")
        self.message_label.setWordWrap(True)
        layout.addWidget(self.message_label)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def set_omnicure_controller(self, controller: OmnicureController):
        """Set the Omnicure controller reference"""
        self.omnicure_controller = controller
        if controller and controller.connected:
            port = controller.port or "unknown"
            self.message_label.setText(f"✅ Connected to OMNICURE LX500 on {port}")
            self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
            self.serial_connected = True
            # Use controller's serial connection
            if hasattr(controller, 'serial_conn') and controller.serial_conn:
                self.serial_port = controller.serial_conn
        else:
            self.message_label.setText("⚠️ Omnicure not connected. Please connect from Settings tab.")
            self.message_label.setStyleSheet("background-color: #f59e0b; color: white; padding: 10px; font-weight: bold;")
    
    def load_config(self):
        """Load configuration from config.ini file (exact match to Tkinter)"""
        self.config_com_port = ""
        self.config_auto_connect = True
        
        if os.path.exists(self.CONFIG_FILE):
            try:
                config = configparser.ConfigParser()
                config.read(self.CONFIG_FILE)
                if 'OMNICURE' in config:
                    self.config_com_port = config.get('OMNICURE', 'com_port', fallback='')
                    self.config_auto_connect = config.getboolean('OMNICURE', 'auto_connect', fallback=True)
                    
                    # Validate COM port is still available
                    if self.config_com_port:
                        available_ports = [p.device for p in serial.tools.list_ports.comports()]
                        if self.config_com_port not in available_ports:
                            # COM port in config is not available, clear it
                            self.config_com_port = ""
                            self.save_config()
            except Exception as e:
                self.logger.error(f"Error loading config: {e}")
                self.save_config()
        else:
            self.save_config()
        
        # If no COM port in config, try to set first available port
        if not self.config_com_port:
            try:
                available_ports = [p.device for p in serial.tools.list_ports.comports()]
                if available_ports:
                    self.config_com_port = available_ports[0]
                    self.save_config()
            except:
                pass
    
    def save_config(self):
        """Save configuration to config.ini file (exact match to Tkinter)"""
        try:
            config = configparser.ConfigParser()
            if os.path.exists(self.CONFIG_FILE):
                config.read(self.CONFIG_FILE)
            
            if 'OMNICURE' not in config:
                config['OMNICURE'] = {}
            config['OMNICURE']['com_port'] = str(self.config_com_port) if self.config_com_port else ''
            config['OMNICURE']['auto_connect'] = str(self.config_auto_connect).lower()
            
            with open(self.CONFIG_FILE, 'w') as f:
                config.write(f)
        except Exception as e:
            self.logger.error(f"Error saving config: {e}")
    
    # save_com_to_config removed - connection is now handled by Settings tab
    
    def update_blink(self):
        """Update blink time display (exact match to Tkinter)"""
        try:
            freq = float(self.first_vars[2])
            self.blink_label.setText(f"{1/(2*freq):.2f} sec")
        except:
            self.blink_label.setText("-")
    
    def load_defaults(self):
        """Load default settings from files (exact match to Tkinter)"""
        for fname, vars_list in [("first_cure_defaults.txt", self.first_vars), 
                                 ("second_cure_defaults.txt", self.second_vars)]:
            if os.path.exists(fname):
                try:
                    with open(fname) as f:
                        lines = f.readlines()
                        for i, line in enumerate(lines[:len(vars_list)]):
                            vars_list[i] = line.strip()
                except:
                    pass
        self.update_blink()
        self.update_display()
    
    def update_display(self):
        """Update all display labels"""
        for i, label in enumerate(self.first_labels):
            if i < len(self.first_vars):
                label.setText(self.first_vars[i])
        for i, label in enumerate(self.second_labels):
            if i < len(self.second_vars):
                label.setText(self.second_vars[i])
        self.update_blink()
    
    def show_settings(self, cure_type):
        """Show settings dialog (exact match to Tkinter)"""
        password, ok = QInputDialog.getText(self, "Password", "Enter password:", 
                                           QLineEdit.Password)
        if not ok or password != self.PASSWORD:
            QMessageBox.critical(self, "Error", "Incorrect password.")
            return
        
        vars_list = self.first_vars if cure_type == 1 else self.second_vars
        labels = (["Total Cure Time (sec)", "Pulse Time Percentage (%)", 
                  "Pulsing Frequency (Hz)", "Intensity Ramp Step (%)"] 
                 if cure_type == 1 else ["Cure Time (sec)", "Intensity (%)", "Mode"])
        
        dialog = SettingsDialog(self, cure_type, vars_list, labels)
        if dialog.exec_() == QDialog.Accepted:
            if cure_type == 1:
                self.update_blink()
            self.update_display()
            QMessageBox.information(self, "Saved", "Settings saved!")
    
    def revert_first(self):
        """Revert first cure to defaults (exact match to Tkinter)"""
        password, ok = QInputDialog.getText(self, "Password", "Enter password:", 
                                           QLineEdit.Password)
        if not ok or password != self.PASSWORD:
            QMessageBox.critical(self, "Error", "Incorrect password.")
            return
        
        self.first_vars = ["120", "50", "2", "10"]
        self.update_blink()
        self.update_display()
        QMessageBox.information(self, "Reverted", "First cure reverted to default!")
    
    def revert_second(self):
        """Revert second cure to defaults (exact match to Tkinter)"""
        password, ok = QInputDialog.getText(self, "Password", "Enter password:", 
                                           QLineEdit.Password)
        if not ok or password != self.PASSWORD:
            QMessageBox.critical(self, "Error", "Incorrect password.")
            return
        
        self.second_vars = ["60", "100", "Continuous"]
        self.update_display()
        QMessageBox.information(self, "Reverted", "Second cure reverted to default!")
    
    # Connection methods removed - connection is now handled by Settings tab
    # The controller is passed via set_omnicure_controller() from TestExecutionTab
    
    # Connection methods (auto_connect, manual_connect, scan_all, find_connect, refresh_ports) removed
    # Connection is now handled by Settings tab and TestExecutionTab
    
    def send(self, cmd, reset_buffer=True, expect_reply=False):
        """Send command to device (exact match to Tkinter send method)"""
        # Use controller if available, otherwise use direct serial
        if self.omnicure_controller and self.omnicure_controller.connected:
            return self.omnicure_controller.send_command(cmd, expect_reply, reset_buffer)
        elif self.serial_connected and self.serial_port:
            try:
                if reset_buffer:
                    self.serial_port.reset_input_buffer()
                self.serial_port.write(cmd.encode())
                self.serial_port.flush()
                if expect_reply:
                    reply = self.serial_port.readline().decode("ascii", errors="ignore").strip()
                    return reply
                time.sleep(0.05)
            except Exception:
                pass
        return ""
    
    def start_first(self):
        """Start first cure (exact match to Tkinter)"""
        if self.running:
            QMessageBox.information(self, "Info", "Cure already running.")
            return
        
        # Use controller if available, otherwise use direct serial
        if self.omnicure_controller and self.omnicure_controller.connected:
            controller = self.omnicure_controller
        elif self.serial_connected:
            # Create controller from direct connection
            if not self.omnicure_controller:
                self.omnicure_controller = OmnicureController(simulation_mode=False, port=self.serial_port.port)
                self.omnicure_controller.serial_conn = self.serial_port
                self.omnicure_controller.connected = True
            controller = self.omnicure_controller
        else:
            QMessageBox.critical(self, "Error", "Not connected to device.")
            return
        
        # Ensure controller state is fully reset before starting
        controller.running = False
        controller.timing_running = False
        controller.current_cure = None
        controller.cure_active = False
        
        try:
            total = float(self.first_vars[0])
            pulse_pct = float(self.first_vars[1])
            freq = float(self.first_vars[2])
            ramp = float(self.first_vars[3])
            
            self.current_cure = 1
            self.running = True
            self.stopped_manually = False  # Reset stop flag
            controller.running = True
            controller.current_cure = 1
            controller.cure_active = True
            self.first_intensity = 0
            self.first_time = 0.0
            self.first_intensity_label.setText("0%")
            self.first_time_label.setText("0.000")
            self.start_time = time.perf_counter()
            self.timing_timer.start(10)  # Update every 10ms
            
            # Set running style (green border)
            self.set_running(1, True)
            
            params = {
                'total_time': total,
                'pulse_pct': pulse_pct,
                'freq': freq,
                'ramp': ramp
            }
            
            self.cure_thread = CureThread(controller, 1, params)
            self.cure_thread.intensity_updated.connect(self.on_intensity_updated)
            self.cure_thread.time_updated.connect(self.on_time_updated)
            self.cure_thread.finished.connect(self.on_cure_finished)
            self.cure_thread.error.connect(self.on_cure_error)
            self.cure_thread.start()
            
            # Update status to show cure is running
            self.message_label.setText("🚀 First Cure running...")
            self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            self.running = False
            self.set_running(1, False)
    
    def start_second(self):
        """Start second cure (exact match to Tkinter)"""
        if self.running:
            QMessageBox.information(self, "Info", "Cure already running.")
            return
        
        # Use controller if available, otherwise use direct serial
        if self.omnicure_controller and self.omnicure_controller.connected:
            controller = self.omnicure_controller
        elif self.serial_connected:
            # Create controller from direct connection
            if not self.omnicure_controller:
                self.omnicure_controller = OmnicureController(simulation_mode=False, port=self.serial_port.port)
                self.omnicure_controller.serial_conn = self.serial_port
                self.omnicure_controller.connected = True
            controller = self.omnicure_controller
        else:
            QMessageBox.critical(self, "Error", "Not connected to device.")
            return
        
        # Ensure controller state is fully reset before starting
        controller.running = False
        controller.timing_running = False
        controller.current_cure = None
        controller.cure_active = False
        
        try:
            cure_time = float(self.second_vars[0])
            intensity = float(self.second_vars[1])
            
            self.current_cure = 2
            self.running = True
            self.stopped_manually = False  # Reset stop flag
            controller.running = True
            controller.current_cure = 2
            controller.cure_active = True
            self.second_time = 0.0
            self.second_time_label.setText("0.000")
            self.start_time = time.perf_counter()
            self.timing_timer.start(10)
            
            # Set running style (green border)
            self.set_running(2, True)
            
            params = {
                'cure_time': cure_time,
                'intensity': intensity
            }
            
            self.cure_thread = CureThread(controller, 2, params)
            self.cure_thread.time_updated.connect(self.on_time_updated)
            self.cure_thread.finished.connect(self.on_cure_finished)
            self.cure_thread.error.connect(self.on_cure_error)
            self.cure_thread.start()
            
            # Update status to show cure is running
            self.message_label.setText("🚀 Second Cure running...")
            self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            self.running = False
            self.set_running(2, False)
    
    def stop_cure(self):
        """Stop current cure (exact match to Tkinter)"""
        if not self.running:
            return
        
        # Mark as manually stopped
        self.stopped_manually = True
        
        # Disconnect finished signal to prevent "completed" message when stopped
        if self.cure_thread:
            try:
                self.cure_thread.finished.disconnect()
            except:
                pass
        
        # Send stop commands multiple times - use proper SDK format ru=0,0,0,0
        for _ in range(3):
            self.send("ru=0,0,0,0\r")
            time.sleep(0.02)
            self.send("ip=000,000,000,000\r")
            time.sleep(0.02)
        
        # Stop controller first
        if self.omnicure_controller:
            self.omnicure_controller.stop_cure()
            # Ensure controller state is fully reset
            self.omnicure_controller.running = False
            self.omnicure_controller.timing_running = False
            self.omnicure_controller.current_cure = None
        
        # Stop and cleanup thread
        if self.cure_thread:
            self.cure_thread.stop()
            self.cure_thread.wait(1000)  # Wait up to 1 second
            self.cure_thread = None
        
        # Reset all state
        self.running = False
        self.timing_running = False
        self.timing_timer.stop()
        self.set_running(1, False)
        self.set_running(2, False)
        self.current_cure = None
        self.first_intensity_label.setText("0%")
        self.first_time_label.setText("0.000")
        self.second_time_label.setText("0.000")
        self.message_label.setText("🛑 Cure stopped by user")
        self.message_label.setStyleSheet("background-color: #dc2626; color: white; padding: 10px; font-weight: bold;")
    
    def set_running(self, cure_type, is_running):
        """Set running style for cure frame (exact match to Tkinter)"""
        group = self.first_group if cure_type == 1 else self.second_group
        if is_running:
            # Green border when running (exact match to Tkinter Running.TLabelframe)
            group.setStyleSheet(f"""
                QGroupBox {{
                    background-color: {self.green_running};
                    color: white;
                    border: 2px solid {self.green_running};
                    border-radius: 5px;
                    margin-top: 10px;
                    padding-top: 10px;
                    font-weight: bold;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px;
                    color: white;
                }}
            """)
        else:
            # Normal dark panel when not running
            group.setStyleSheet(f"""
                QGroupBox {{
                    background-color: {self.dark_panel};
                    color: {self.dark_text};
                    border: 2px solid {self.dark_panel};
                    border-radius: 5px;
                    margin-top: 10px;
                    padding-top: 10px;
                    font-weight: bold;
                }}
                QGroupBox::title {{
                    subcontrol-origin: margin;
                    left: 10px;
                    padding: 0 5px;
                }}
            """)
    
    def on_intensity_updated(self, intensity):
        """Handle intensity update from cure thread"""
        if self.current_cure == 1:
            self.first_intensity = intensity
            self.first_intensity_label.setText(f"{intensity}%")
    
    def on_time_updated(self, elapsed):
        """Handle time update from cure thread"""
        if self.current_cure == 1:
            self.first_time = elapsed
        elif self.current_cure == 2:
            self.second_time = elapsed
    
    def update_timing(self):
        """Update elapsed time display (exact match to Tkinter start_timing)"""
        if self.start_time and self.running:
            elapsed = time.perf_counter() - self.start_time
            time_str = f"{elapsed:.3f}"
            if self.current_cure == 1:
                self.first_time_label.setText(time_str)
            elif self.current_cure == 2:
                self.second_time_label.setText(time_str)
    
    def on_cure_finished(self, cure_type):
        """Handle cure completion (exact match to Tkinter finish)"""
        # Only show "completed" if it wasn't stopped manually
        if self.stopped_manually:
            self.stopped_manually = False
            return  # Don't show completed message if stopped manually
        
        self.running = False
        self.timing_timer.stop()
        self.timing_running = False
        self.set_running(1, False)
        self.set_running(2, False)
        self.current_cure = None
        self.first_intensity_label.setText("0%")
        self.first_time_label.setText("0.000")
        self.second_time_label.setText("0.000")
        cure_name = "First" if cure_type == 1 else "Second"
        self.message_label.setText(f"✅ {cure_name} Cure completed!")
        self.message_label.setStyleSheet("background-color: #16a34a; color: white; padding: 10px; font-weight: bold;")
    
    def on_cure_error(self, error_msg):
        """Handle cure error"""
        self.running = False
        self.timing_timer.stop()
        self.timing_running = False
        self.set_running(1, False)
        self.set_running(2, False)
        self.current_cure = None
        QMessageBox.critical(self, "Error", error_msg)
