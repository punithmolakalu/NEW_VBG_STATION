"""
Error Handler
Utility for handling and logging errors
"""

import logging
import traceback
from typing import Optional
from PyQt5.QtWidgets import QMessageBox


class ErrorHandler:
    """Error handling utility class"""
    
    def __init__(self):
        """Initialize error handler"""
        self.setup_logging()
    
    def setup_logging(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.WARNING,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('ando_controller.log')
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def log_error(self, error: Exception, context: str = ""):
        """
        Log an error with context
        
        Args:
            error: Exception object
            context: Additional context information
        """
        error_msg = f"Error in {context}: {str(error)}"
        self.logger.error(error_msg)
        self.logger.error(traceback.format_exc())
    
    def show_error_dialog(self, title: str, message: str, details: Optional[str] = None):
        """
        Show error dialog to user
        
        Args:
            title: Dialog title
            message: Error message
            details: Optional detailed error information
        """
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        
        if details:
            msg_box.setDetailedText(details)
        
        msg_box.exec_()
    
    def handle_connection_error(self, error: Exception):
        """Handle connection-related errors"""
        self.log_error(error, "Connection")
        self.show_error_dialog(
            "Connection Error",
            "Failed to connect to instrument",
            str(error)
        )
    
    def handle_communication_error(self, error: Exception):
        """Handle communication-related errors"""
        self.log_error(error, "Communication")
        self.show_error_dialog(
            "Communication Error",
            "Failed to communicate with instrument",
            str(error)
        )
    
    def handle_data_error(self, error: Exception):
        """Handle data-related errors"""
        self.log_error(error, "Data")
        self.show_error_dialog(
            "Data Error",
            "Failed to process data",
            str(error)
        )





















