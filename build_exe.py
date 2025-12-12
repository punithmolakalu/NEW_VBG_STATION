"""
Build script for creating executable
Run: python build_exe.py
"""

import PyInstaller.__main__
import os
import sys

# Get the directory where this script is located
script_dir = os.path.dirname(os.path.abspath(__file__))
icon_path = os.path.join(script_dir, 'icon.ico')
spec_path = os.path.join(script_dir, 'VBGStabilityTest.spec')

# Build arguments
args = [
    'VBGStabilityTest.spec',
    '--clean',  # Clean PyInstaller cache before building
    '--noconfirm',  # Overwrite output directory without asking
]

print("Building executable...")
print(f"Icon: {icon_path}")
print(f"Spec file: {spec_path}")

try:
    PyInstaller.__main__.run(args)
    print("\nBuild complete! Executable should be in 'dist' folder.")
except Exception as e:
    print(f"\nBuild failed: {e}")
    sys.exit(1)

