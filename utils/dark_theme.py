"""
Dark theme styling for the application
"""

from PyQt5.QtGui import QPalette, QColor
from PyQt5.QtCore import Qt


def apply_dark_theme(app):
    """Apply dark theme to QApplication"""
    app.setStyle("Fusion")
    
    # Dark palette
    palette = QPalette()
    
    # Window colors
    palette.setColor(QPalette.Window, QColor(53, 53, 53))
    palette.setColor(QPalette.WindowText, Qt.white)
    
    # Base colors
    palette.setColor(QPalette.Base, QColor(35, 35, 35))
    palette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
    
    # Text colors
    palette.setColor(QPalette.Text, Qt.white)
    palette.setColor(QPalette.BrightText, Qt.red)
    
    # Button colors
    palette.setColor(QPalette.Button, QColor(53, 53, 53))
    palette.setColor(QPalette.ButtonText, Qt.white)
    
    # Highlight colors
    palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.HighlightedText, Qt.black)
    
    # Tooltip colors
    palette.setColor(QPalette.ToolTipBase, Qt.white)
    palette.setColor(QPalette.ToolTipText, Qt.black)
    
    # Disabled colors
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(127, 127, 127))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(127, 127, 127))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(127, 127, 127))
    
    app.setPalette(palette)
    
    # Set stylesheet for modern look
    app.setStyleSheet("""
        QMainWindow {
            background-color: #353535;
        }
        QWidget {
            background-color: #353535;
            color: #ffffff;
            font-size: 10pt;
        }
        QGroupBox {
            font-weight: bold;
            border: 2px solid #555555;
            border-radius: 5px;
            margin-top: 10px;
            padding-top: 10px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
        QPushButton {
            background-color: #555555;
            border: none;
            border-radius: 4px;
            padding: 8px 16px;
            min-width: 80px;
            font-weight: bold;
        }
        QPushButton:hover {
            background-color: #666666;
        }
        QPushButton:pressed {
            background-color: #444444;
        }
        QPushButton:disabled {
            background-color: #333333;
            color: #888888;
        }
        QPushButton#run_button {
            background-color: #2d8659;
            color: white;
            font-size: 11pt;
            font-weight: bold;
            padding: 10px 20px;
        }
        QPushButton#run_button:hover {
            background-color: #3da06f;
        }
        QPushButton#stop_button {
            background-color: #c9302c;
            color: white;
            font-size: 11pt;
            font-weight: bold;
            padding: 10px 20px;
        }
        QPushButton#stop_button:hover {
            background-color: #d9534f;
        }
        QDoubleSpinBox, QSpinBox {
            background-color: #2d2d2d;
            border: 1px solid #555555;
            border-radius: 3px;
            padding: 5px;
            selection-background-color: #2a82da;
        }
        QDoubleSpinBox:hover, QSpinBox:hover {
            border: 1px solid #777777;
        }
        QDoubleSpinBox:focus, QSpinBox:focus {
            border: 2px solid #2a82da;
        }
        QComboBox {
            background-color: #2d2d2d;
            border: 1px solid #555555;
            border-radius: 3px;
            padding: 5px;
            min-width: 150px;
        }
        QComboBox:hover {
            border: 1px solid #777777;
        }
        QComboBox::drop-down {
            border: none;
        }
        QComboBox::down-arrow {
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 5px solid white;
            margin-right: 5px;
        }
        QComboBox QAbstractItemView {
            background-color: #2d2d2d;
            selection-background-color: #2a82da;
            color: white;
            border: 1px solid #555555;
        }
        QLineEdit {
            background-color: #2d2d2d;
            border: 1px solid #555555;
            border-radius: 3px;
            padding: 5px;
        }
        QLineEdit:hover {
            border: 1px solid #777777;
        }
        QLineEdit:focus {
            border: 2px solid #2a82da;
        }
        QTextEdit {
            background-color: #2d2d2d;
            border: 1px solid #555555;
            border-radius: 3px;
            color: #ffffff;
            font-family: 'Consolas', 'Courier New', monospace;
        }
        QProgressBar {
            border: 1px solid #555555;
            border-radius: 3px;
            text-align: center;
            background-color: #2d2d2d;
            height: 25px;
        }
        QProgressBar::chunk {
            background-color: #2a82da;
            border-radius: 2px;
        }
        QCheckBox {
            spacing: 5px;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
            border: 2px solid #555555;
            border-radius: 3px;
            background-color: #2d2d2d;
        }
        QCheckBox::indicator:hover {
            border: 2px solid #777777;
        }
        QCheckBox::indicator:checked {
            background-color: #2a82da;
            border: 2px solid #2a82da;
        }
        QTabWidget::pane {
            border: 1px solid #555555;
            background-color: #353535;
        }
        QTabBar::tab {
            background-color: #2d2d2d;
            color: #ffffff;
            border: 1px solid #555555;
            padding: 8px 20px;
            margin-right: 2px;
        }
        QTabBar::tab:selected {
            background-color: #2a82da;
            color: white;
        }
        QTabBar::tab:hover {
            background-color: #444444;
        }
        QLabel {
            color: #ffffff;
        }
        QStatusBar {
            background-color: #2d2d2d;
            color: #ffffff;
            border-top: 1px solid #555555;
        }
        QMenuBar {
            background-color: #2d2d2d;
            color: #ffffff;
        }
        QMenuBar::item:selected {
            background-color: #444444;
        }
        QMenu {
            background-color: #2d2d2d;
            color: #ffffff;
            border: 1px solid #555555;
        }
        QMenu::item:selected {
            background-color: #2a82da;
        }
    """)


