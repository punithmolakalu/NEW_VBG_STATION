# Building Executable for VBG Stability Test

## Prerequisites

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Ensure all instruments are disconnected or simulation mode is disabled in settings.

## Building the Executable

### Step 1: Create Icon (Optional but Recommended)

```bash
python create_icon.py
```

This will create `icon.ico` file. If Pillow is not installed, you can skip this step and the build will still work (just without a custom icon).

### Step 2: Build Executable

**Option A: Using the build script (Recommended)**
```bash
python build_exe.py
```

**Option B: Using PyInstaller directly**
```bash
pyinstaller VBGStabilityTest.spec --clean --noconfirm
```

### Step 3: Find the Executable

The executable will be created in the `dist` folder:
- `dist/VBGStabilityTest.exe`

## Important Notes

1. **Simulation Mode**: The executable defaults to `simulation_mode=False` for both instruments. Users can enable simulation mode from the Settings tab if needed.

2. **Auto-Detection**: The executable will attempt to auto-detect instruments on startup. If instruments are not found, users can:
   - Go to Settings tab
   - Detect and configure instruments manually
   - Click "Reconnect Instruments"

3. **Configuration**: The executable will create/use `config.json` in the same directory as the executable for storing settings.

4. **Recipes**: Recipe files in the `recipes` folder are included in the executable. Users can load recipes from the Test Execution tab.

5. **Database**: Database connection settings are stored in `config.json`. Users can modify these in the Settings tab.

## Distribution

To distribute the application:
1. Copy the entire `dist` folder contents
2. Include the `recipes` folder if users need sample recipes
3. Users can run `VBGStabilityTest.exe` directly

## Troubleshooting

- If the executable fails to start, check `logs/app.log` for error messages
- Ensure all required DLLs are included (PyInstaller should handle this automatically)
- If instruments are not detected, check that drivers are installed (NI-VISA for GPIB, serial drivers for Arroyo)

