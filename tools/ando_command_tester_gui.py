"""
Ando OSA Command Tester GUI
Interactive GUI for testing Ando OSA commands with customizable arguments
"""

import sys
import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
import traceback
import pyvisa

# Add project root to path
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QPushButton, QLabel, QComboBox, QTextEdit, QLineEdit,
                             QDoubleSpinBox, QSpinBox, QGroupBox, QCheckBox, QTableWidget,
                             QTableWidgetItem, QHeaderView, QSplitter, QMessageBox,
                             QFileDialog)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QFont

from controllers.ando_controller import AndoController
from ando.utils.gpib_commands import get_command, gpib_commands, list_command_names


class CommandExecutor(QThread):
    """Thread for executing commands without blocking UI"""
    command_completed = pyqtSignal(dict)
    
    def __init__(self, controller, command_name, func, *args, **kwargs):
        super().__init__()
        self.controller = controller
        self.command_name = command_name
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self.setTerminationEnabled(True)
    
    def run(self):
        """Execute command in background thread"""
        result = {
            'command': self.command_name,
            'timestamp': datetime.now().isoformat(),
            'status': 'UNKNOWN',
            'response': None,
            'error': None,
            'duration_ms': 0
        }
        
        try:
            import time
            start_time = time.time()
            
            # Execute command
            response = self.func(*self.args, **self.kwargs)
            
            duration = (time.time() - start_time) * 1000
            result['duration_ms'] = round(duration, 2)
            
            # Format response
            if isinstance(response, (int, float)):
                result['response'] = str(response)
            elif isinstance(response, bool):
                result['response'] = str(response)
            elif isinstance(response, dict):
                result['response'] = json.dumps(response, indent=2)[:500]
            elif response is None:
                result['response'] = 'None'
            elif isinstance(response, str):
                # String response - keep as is (important for query responses)
                result['response'] = response[:1000]  # Allow longer responses for queries
            else:
                result['response'] = str(response)[:1000]
            
            # Determine status - for queries, empty string might be valid, check for errors
            if isinstance(response, str) and response.upper().startswith('ERROR'):
                result['status'] = 'FAIL'
                result['error'] = response
            elif response is not None and response is not False and response != "":
                result['status'] = 'PASS'
            elif isinstance(response, str) and response == "":
                # Empty string response - might be valid for some commands
                result['status'] = 'PASS'
                result['response'] = '(empty response)'
            else:
                result['status'] = 'FAIL'
                result['error'] = f"Command returned: {response}"
            
        except Exception as e:
            duration = (time.time() - start_time) * 1000 if 'start_time' in locals() else 0
            result['duration_ms'] = round(duration, 2)
            result['status'] = 'ERROR'
            result['error'] = str(e)
            result['traceback'] = traceback.format_exc()
        
        self.command_completed.emit(result)


class AndoCommandTesterGUI(QMainWindow):
    """GUI for testing Ando OSA commands"""
    
    def __init__(self):
        super().__init__()
        self.ando_ctrl = None
        self.command_history = []
        self.current_worker = None
        self.setWindowTitle("Ando OSA Command Tester")
        self.setMinimumSize(1200, 800)
        
        # Setup logging
        self.setup_logging()
        
        self.init_ui()
    
    def setup_logging(self):
        """Setup logging for command execution"""
        log_dir = os.path.join(_project_root, 'logs')
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, 'ando_command_tester.log')
        
        logging.basicConfig(
            level=logging.DEBUG,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info("Ando OSA Command Tester GUI started")
    
    def init_ui(self):
        """Initialize UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        # Connection section
        conn_group = QGroupBox("Connection")
        conn_layout = QHBoxLayout()
        
        conn_layout.addWidget(QLabel("GPIB Address:"))
        self.gpib_combo = QComboBox()
        self.gpib_combo.setEditable(True)
        self.gpib_combo.addItems([
            'GPIB0::10::INSTR',
            'GPIB0::11::INSTR',
            'GPIB0::12::INSTR',
            'GPIB0::13::INSTR',
            'GPIB0::14::INSTR',
            'GPIB0::15::INSTR'
        ])
        conn_layout.addWidget(self.gpib_combo)
        
        scan_btn = QPushButton("Scan GPIB")
        scan_btn.clicked.connect(self.scan_gpib)
        conn_layout.addWidget(scan_btn)
        
        self.sim_check = QCheckBox("Simulation")
        conn_layout.addWidget(self.sim_check)
        
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.clicked.connect(self.connect_ando)
        conn_layout.addWidget(self.connect_btn)
        
        self.status_label = QLabel("Not Connected")
        self.status_label.setStyleSheet("color: red; font-weight: bold;")
        conn_layout.addWidget(self.status_label)
        
        conn_layout.addStretch()
        conn_group.setLayout(conn_layout)
        main_layout.addWidget(conn_group)
        
        # Main splitter
        splitter = QSplitter(Qt.Horizontal)
        
        # Left side - Command selection and arguments
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        # Command selection
        cmd_group = QGroupBox("Command Selection")
        cmd_layout = QVBoxLayout()
        
        cmd_layout.addWidget(QLabel("Select Command:"))
        self.command_combo = QComboBox()
        self.populate_commands()
        self.command_combo.currentTextChanged.connect(self.on_command_changed)
        cmd_layout.addWidget(self.command_combo)
        
        # Arguments section
        self.args_group = QGroupBox("Arguments")
        self.args_layout = QVBoxLayout()
        self.args_widgets = {}
        self.args_group.setLayout(self.args_layout)
        cmd_layout.addWidget(self.args_group)
        
        # Execute button
        self.execute_btn = QPushButton("Execute Command")
        self.execute_btn.setEnabled(False)
        self.execute_btn.clicked.connect(self.execute_command)
        self.execute_btn.setStyleSheet("font-size: 14px; font-weight: bold; padding: 10px;")
        cmd_layout.addWidget(self.execute_btn)
        
        cmd_group.setLayout(cmd_layout)
        left_layout.addWidget(cmd_group)
        
        left_layout.addStretch()
        splitter.addWidget(left_widget)
        
        # Right side - Response display
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        # Response display
        response_group = QGroupBox("Response")
        response_layout = QVBoxLayout()
        
        self.response_text = QTextEdit()
        self.response_text.setReadOnly(True)
        self.response_text.setFont(QFont("Courier", 10))
        response_layout.addWidget(self.response_text)
        
        # Command history table
        history_group = QGroupBox("Command History")
        history_layout = QVBoxLayout()
        
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels(["Time", "Command", "Status", "Response", "Duration (ms)"])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.setAlternatingRowColors(True)
        history_layout.addWidget(self.history_table)
        
        # History buttons
        history_btn_layout = QHBoxLayout()
        clear_history_btn = QPushButton("Clear History")
        clear_history_btn.clicked.connect(self.clear_history)
        history_btn_layout.addWidget(clear_history_btn)
        
        save_history_btn = QPushButton("Save History")
        save_history_btn.clicked.connect(self.save_history)
        history_btn_layout.addWidget(save_history_btn)
        
        load_history_btn = QPushButton("Load History")
        load_history_btn.clicked.connect(self.load_history)
        history_btn_layout.addWidget(load_history_btn)
        
        history_btn_layout.addStretch()
        history_layout.addLayout(history_btn_layout)
        
        history_group.setLayout(history_layout)
        response_layout.addWidget(history_group)
        
        response_group.setLayout(response_layout)
        right_layout.addWidget(response_group)
        
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        
        main_layout.addWidget(splitter)
        
        # Status bar
        self.statusBar().showMessage("Ready")
    
    def scan_gpib(self):
        """Scan for GPIB devices"""
        try:
            rm = pyvisa.ResourceManager()
            resources = rm.list_resources()
            
            self.gpib_combo.clear()
            gpib_found = False
            for resource in resources:
                if 'GPIB' in resource.upper():
                    self.gpib_combo.addItem(resource)
                    gpib_found = True
            
            if gpib_found:
                QMessageBox.information(self, "GPIB Scan", 
                                      f"Found {self.gpib_combo.count()} GPIB device(s)")
            else:
                QMessageBox.warning(self, "GPIB Scan", "No GPIB devices found")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to scan GPIB devices:\n{str(e)}")
    
    def populate_commands(self):
        """Populate command list from gpib_commands"""
        commands = []
        
        # Get all available commands
        try:
            command_names = list_command_names()
            for cmd_name in sorted(command_names):
                # Get command spec to determine if it's a query and what params it needs
                try:
                    cmd_spec = gpib_commands.get(cmd_name)
                    if cmd_spec:
                        # Extract parameters from template
                        import re
                        params = re.findall(r'\{(\w+)(?::[^}]+)?\}', cmd_spec.template)
                        
                        # Create argument definitions
                        args = []
                        for param in params:
                            # Determine type based on parameter name
                            if 'wavelength' in param.lower() or 'wl' in param.lower():
                                args.append((param, float, 1550.0))
                            elif 'span' in param.lower():
                                args.append((param, float, 2.0))
                            elif 'resolution' in param.lower() or 'resoln' in param.lower():
                                args.append((param, float, 0.1))
                            elif 'level' in param.lower() or 'threshold' in param.lower():
                                args.append((param, float, -10.0))
                            elif 'times' in param.lower() or 'points' in param.lower() or 'program_number' in param.lower() or 'interval' in param.lower():
                                args.append((param, int, 1))
                            elif 'shift' in param.lower():
                                args.append((param, float, 0.0))
                            elif 'sensitivity' in param.lower() or 'sens' in param.lower():
                                args.append((param, str, "NORMAL"))
                            elif 'scale' in param.lower():
                                args.append((param, float, 10.0))
                            else:
                                args.append((param, float, 0.0))
                        
                        commands.append((cmd_name, cmd_name.replace('_', ' ').title(), args, {}))
                except Exception as e:
                    self.logger.debug(f"Error processing command {cmd_name}: {e}")
                    # Add without args if we can't parse
                    commands.append((cmd_name, cmd_name.replace('_', ' ').title(), [], {}))
        except Exception as e:
            self.logger.error(f"Error populating commands: {e}")
            # Fallback to common commands
            commands = [
                ("IDN_QUERY", "IDN Query", [], {}),
                ("CENTER_WL_SET", "Set Center Wavelength", [("wavelength", float, 1550.0)], {}),
                ("CENTER_WL_QUERY", "Query Center Wavelength", [], {}),
                ("SPAN_SET", "Set Span", [("span", float, 2.0)], {}),
                ("SPAN_QUERY", "Query Span", [], {}),
                ("RESOLUTION_SET", "Set Resolution", [("resolution", float, 0.1)], {}),
                ("RESOLUTION_QUERY", "Query Resolution", [], {}),
                ("SINGLE_SWEEP", "Single Sweep", [], {}),
                ("REPEAT_SWEEP", "Repeat Sweep", [], {}),
                ("STOP_SWEEP", "Stop Sweep", [], {}),
                ("PEAK_WL_QUERY", "Query Peak Wavelength", [], {}),
                ("FWHM_WL_QUERY", "Query FWHM Wavelength", [], {}),
                ("SMSR_QUERY", "Query SMSR", [], {}),
                ("ANA_QUERY", "Query Analysis Results", [], {}),
            ]
        
        for cmd_id, cmd_name, args, kwargs in commands:
            self.command_combo.addItem(cmd_name, (cmd_id, args, kwargs))
    
    def on_command_changed(self):
        """Handle command selection change"""
        # Clear existing argument widgets
        for widget in self.args_widgets.values():
            widget.setParent(None)
        self.args_widgets.clear()
        
        # Get command info
        current_data = self.command_combo.currentData()
        if not current_data:
            return
        
        cmd_id, args, kwargs = current_data
        
        # Create argument widgets
        for arg_name, arg_type, default_value in args:
            arg_layout = QHBoxLayout()
            arg_layout.addWidget(QLabel(f"{arg_name}:"))
            
            if arg_type == bool:
                widget = QCheckBox()
                widget.setChecked(default_value)
            elif arg_type == int:
                widget = QSpinBox()
                widget.setRange(-10000, 10000)
                widget.setValue(int(default_value))
            elif arg_type == float:
                widget = QDoubleSpinBox()
                if 'wavelength' in arg_name.lower():
                    widget.setRange(600.0, 1750.0)
                    widget.setDecimals(3)
                elif 'span' in arg_name.lower():
                    widget.setRange(0.01, 1200.0)
                    widget.setDecimals(2)
                elif 'resolution' in arg_name.lower():
                    widget.setRange(0.01, 2.0)
                    widget.setDecimals(3)
                else:
                    widget.setRange(-1000.0, 1000.0)
                    widget.setDecimals(3)
                widget.setValue(default_value)
            elif arg_type == str:
                widget = QLineEdit()
                widget.setText(str(default_value))
            else:
                widget = QLineEdit()
                widget.setText(str(default_value))
            
            self.args_widgets[arg_name] = widget
            arg_layout.addWidget(widget)
            self.args_layout.addLayout(arg_layout)
        
        self.args_layout.addStretch()
    
    def connect_ando(self):
        """Connect to Ando OSA"""
        gpib_address = self.gpib_combo.currentText().strip()
        sim_mode = self.sim_check.isChecked()
        
        self.logger.info(f"Connecting to Ando OSA: gpib={gpib_address}, simulation={sim_mode}")
        
        self.ando_ctrl = AndoController(
            simulation_mode=sim_mode,
            gpib_address=gpib_address if gpib_address and not sim_mode else None
        )
        
        if self.ando_ctrl.connect():
            self.status_label.setText("Connected")
            self.status_label.setStyleSheet("color: green; font-weight: bold;")
            self.execute_btn.setEnabled(True)
            mode_str = "Simulation" if sim_mode else gpib_address
            self.statusBar().showMessage(f"Connected to Ando OSA on {mode_str}")
            self.logger.info("Successfully connected to Ando OSA")
            self.append_response("✓ Connected successfully\n")
        else:
            self.status_label.setText("Failed")
            self.status_label.setStyleSheet("color: red; font-weight: bold;")
            self.execute_btn.setEnabled(False)
            self.statusBar().showMessage("Failed to connect to Ando OSA")
            self.logger.error("Failed to connect to Ando OSA")
            self.append_response("✗ Connection failed\n")
            QMessageBox.warning(self, "Connection Failed", "Failed to connect to Ando OSA")
    
    def execute_command(self):
        """Execute selected command"""
        if not self.ando_ctrl or not self.ando_ctrl.connected:
            QMessageBox.warning(self, "Not Connected", "Please connect to Ando OSA first")
            return
        
        # Wait for previous command to finish
        if self.current_worker and self.current_worker.isRunning():
            QMessageBox.warning(self, "Command Running", "Please wait for the current command to finish")
            return
        
        # Get command info
        current_data = self.command_combo.currentData()
        if not current_data:
            return
        
        cmd_id, args_def, kwargs_def = current_data
        
        # Collect arguments
        method_args = {}
        for arg_name, arg_type, _ in args_def:
            widget = self.args_widgets.get(arg_name)
            if widget:
                if arg_type == bool:
                    value = widget.isChecked()
                elif arg_type in (int, float):
                    value = widget.value()
                else:
                    value = widget.text()
                method_args[arg_name] = value
        
        # Execute in background thread
        self.execute_btn.setEnabled(False)
        self.execute_btn.setText("Executing...")
        
        self.append_response(f"\n{'='*60}\n")
        self.append_response(f"Executing: {self.command_combo.currentText()}\n")
        if method_args:
            self.append_response(f"Arguments: {method_args}\n")
        self.append_response(f"{'='*60}\n")
        
        self.logger.info(f"Executing command: {cmd_id} with args: {method_args}")
        
        # Create wrapper function to execute the command
        def execute_gpib_command():
            try:
                # Get command string from registry
                cmd_str, is_query = get_command(cmd_id, **method_args)
                
                # Log the command being sent
                self.logger.debug(f"Sending command: {cmd_str} (is_query: {is_query})")
                
                if is_query:
                    # Query command - read response
                    if self.ando_ctrl.device and self.ando_ctrl.device.instrument:
                        response = self.ando_ctrl.device.instrument.query(cmd_str)
                        response_str = response.strip() if response else ""
                        self.logger.debug(f"Query response: {response_str}")
                        return response_str if response_str else "No response"
                    elif self.ando_ctrl.simulation_mode:
                        # Simulation mode - return simulated response
                        return f"Simulated response for {cmd_str}"
                    else:
                        return "Device not connected"
                else:
                    # Write command - just send
                    if self.ando_ctrl.device and self.ando_ctrl.device.instrument:
                        self.ando_ctrl.device.instrument.write(cmd_str)
                        return "Command sent successfully"
                    elif self.ando_ctrl.simulation_mode:
                        # Simulation mode - command accepted
                        return f"Simulated: {cmd_str} sent"
                    else:
                        return "Device not connected"
            except Exception as e:
                error_msg = f"GPIB command execution failed: {e}"
                self.logger.error(error_msg)
                raise Exception(error_msg)
        
        # Create and store worker thread
        self.current_worker = CommandExecutor(self.ando_ctrl, cmd_id, execute_gpib_command)
        self.current_worker.command_completed.connect(self.on_command_completed)
        self.current_worker.finished.connect(self.on_worker_finished)
        self.current_worker.start()
    
    def on_command_completed(self, result: Dict[str, Any]):
        """Handle command completion"""
        # Display response
        self.append_response(f"\nStatus: {result['status']}\n")
        self.append_response(f"Response: {result['response']}\n")
        if result.get('error'):
            self.append_response(f"Error: {result['error']}\n")
        self.append_response(f"Duration: {result['duration_ms']:.2f} ms\n")
        self.append_response(f"{'='*60}\n")
        
        # Add to history
        self.add_to_history(result)
        
        # Log result
        if result['status'] == 'ERROR':
            self.logger.error(f"Command '{result['command']}' failed: {result.get('error')}")
        else:
            self.logger.info(f"Command '{result['command']}' completed: {result['status']}")
    
    def on_worker_finished(self):
        """Handle worker thread finished - re-enable button"""
        self.execute_btn.setEnabled(True)
        self.execute_btn.setText("Execute Command")
        self.current_worker = None
    
    def append_response(self, text: str):
        """Append text to response display"""
        self.response_text.moveCursor(self.response_text.textCursor().End)
        self.response_text.insertPlainText(text)
        self.response_text.moveCursor(self.response_text.textCursor().End)
    
    def add_to_history(self, result: Dict[str, Any]):
        """Add result to history table"""
        self.command_history.append(result)
        
        row = self.history_table.rowCount()
        self.history_table.insertRow(row)
        
        # Color code by status
        color = QColor(200, 255, 200) if result['status'] == 'PASS' else \
                QColor(255, 200, 200) if result['status'] == 'FAIL' else \
                QColor(255, 255, 200)
        
        timestamp = datetime.fromisoformat(result['timestamp']).strftime("%H:%M:%S")
        
        items = [
            QTableWidgetItem(timestamp),
            QTableWidgetItem(result['command']),
            QTableWidgetItem(result['status']),
            QTableWidgetItem(str(result['response'])[:50]),
            QTableWidgetItem(f"{result['duration_ms']:.2f}")
        ]
        
        for item in items:
            item.setBackground(color)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        
        for i, item in enumerate(items):
            self.history_table.setItem(row, i, item)
        
        # Auto-scroll to bottom
        self.history_table.scrollToBottom()
    
    def clear_history(self):
        """Clear command history"""
        self.history_table.setRowCount(0)
        self.command_history.clear()
        self.response_text.clear()
    
    def save_history(self):
        """Save command history to file"""
        if not self.command_history:
            QMessageBox.information(self, "No History", "No commands to save")
            return
        
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save History", "", "JSON Files (*.json);;All Files (*)"
        )
        
        if filename:
            report = {
                'test_date': datetime.now().isoformat(),
                'gpib_address': self.gpib_combo.currentText(),
                'simulation': self.sim_check.isChecked(),
                'history': self.command_history
            }
            
            try:
                with open(filename, 'w') as f:
                    json.dump(report, f, indent=2)
                QMessageBox.information(self, "Saved", f"History saved to {filename}")
                self.logger.info(f"Saved command history to {filename}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to save: {e}")
                self.logger.error(f"Failed to save history: {e}")
    
    def load_history(self):
        """Load command history from file"""
        filename, _ = QFileDialog.getOpenFileName(
            self, "Load History", "", "JSON Files (*.json);;All Files (*)"
        )
        
        if filename:
            try:
                with open(filename, 'r') as f:
                    data = json.load(f)
                
                self.clear_history()
                for result in data.get('history', []):
                    self.add_to_history(result)
                
                QMessageBox.information(self, "Loaded", f"Loaded {len(data.get('history', []))} commands")
                self.logger.info(f"Loaded command history from {filename}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load: {e}")
                self.logger.error(f"Failed to load history: {e}")
    
    def closeEvent(self, event):
        """Handle window close"""
        # Wait for any running command to finish
        if self.current_worker and self.current_worker.isRunning():
            self.logger.info("Waiting for command to finish before closing...")
            self.current_worker.wait(5000)
        
        if self.ando_ctrl:
            self.ando_ctrl.disconnect()
        event.accept()


def main():
    """Main function"""
    app = QApplication(sys.argv)
    window = AndoCommandTesterGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

