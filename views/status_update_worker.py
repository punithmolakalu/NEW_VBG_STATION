"""
Async Status Update Worker for Arroyo Controller
Runs status reads in background thread to prevent UI blocking
"""

import logging
from PyQt5.QtCore import QThread, pyqtSignal
from typing import Optional


class StatusUpdateWorker(QThread):
    """Worker thread for async status updates"""
    
    # Signals
    temperature_updated = pyqtSignal(float)
    current_updated = pyqtSignal(float)
    power_updated = pyqtSignal(float)
    tec_output_updated = pyqtSignal(int)
    laser_output_updated = pyqtSignal(int)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, arroyo_ctrl):
        super().__init__()
        self.arroyo_ctrl = arroyo_ctrl
        self.logger = logging.getLogger(__name__)
        self._running = False
    
    def run(self):
        """Run status update loop"""
        self._running = True
        self.logger.debug("Status update worker started")
        
        while self._running:
            if not self.arroyo_ctrl or not self.arroyo_ctrl.connected:
                self.msleep(1000)  # Wait 1 second if not connected
                continue
            
            try:
                # Read temperature (with error handling for serial conflicts)
                try:
                    temp = self.arroyo_ctrl.read_temperature()
                    if temp is not None:
                        self.temperature_updated.emit(temp)
                        self.logger.debug(f"Temperature read: {temp}°C")
                except Exception as e:
                    # Silently handle serial conflicts - test execution may be using the port
                    self.logger.debug(f"Could not read temperature (may be in use): {e}")
                
                # Read laser current (with error handling for serial conflicts)
                try:
                    current = self.arroyo_ctrl.read_laser_current()
                    if current is not None:
                        self.current_updated.emit(current)
                        self.logger.debug(f"Laser current read: {current}A")
                except Exception as e:
                    # Silently handle serial conflicts - test execution may be using the port
                    self.logger.debug(f"Could not read laser current (may be in use): {e}")
                
                # Read laser power (with error handling for serial conflicts)
                try:
                    power = self.arroyo_ctrl.read_laser_power()
                    if power is not None:
                        self.power_updated.emit(power)
                        self.logger.debug(f"Laser power read: {power}mW")
                except Exception as e:
                    self.logger.debug(f"Could not read laser power: {e}")  # Power may not be available
                
                # Read output statuses (with error handling for serial conflicts)
                try:
                    tec_output = self.arroyo_ctrl.read_output()
                    if tec_output is not None:
                        self.tec_output_updated.emit(tec_output)
                except Exception as e:
                    # Silently handle serial conflicts - test execution may be using the port
                    self.logger.debug(f"Could not read TEC output (may be in use): {e}")
                
                try:
                    laser_output = self.arroyo_ctrl.laser_read_output()
                    if laser_output is not None:
                        self.laser_output_updated.emit(laser_output)
                except Exception as e:
                    # Silently handle serial conflicts - test execution may be using the port
                    # Log at debug level to avoid cluttering logs with expected errors during tests
                    # This includes write timeouts and other serial port errors
                    self.logger.debug(f"Could not read laser output (may be in use): {e}")
                
            except Exception as e:
                # Log at warning level instead of error - these are expected during test execution
                # Don't emit error signal as it might interfere with test execution
                self.logger.warning(f"Unexpected error in status update (non-critical): {e}")
                # Don't emit error_occurred signal - it's not critical and might interfere with UI updates
            
            # Wait 2 seconds before next update
            self.msleep(2000)
        
        self.logger.debug("Status update worker stopped")
    
    def stop(self):
        """Stop the worker thread"""
        self._running = False
        self.wait()  # Wait for thread to finish

