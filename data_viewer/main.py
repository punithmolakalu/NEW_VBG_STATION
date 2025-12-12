"""
Data Viewer - GUI application for viewing test results from database
"""

import sys
import os
import logging

# Add parent directory to path to import models
_parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _parent_dir not in sys.path:
    sys.path.insert(0, _parent_dir)

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

from data_viewer.data_viewer_window import DataViewerWindow
from utils.dark_theme import apply_dark_theme


def setup_logging():
    """Setup logging configuration"""
    log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, 'data_viewer.log')
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout)
        ]
    )


def main():
    """Main function"""
    # Setup logging
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("Starting Data Viewer application")
    
    # Create application
    app = QApplication(sys.argv)
    app.setApplicationName("VBG Test Data Viewer")
    
    # Apply dark theme
    apply_dark_theme(app)
    
    # Create and show main window
    window = DataViewerWindow()
    window.show()
    
    # Run event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

