# VBG Test Data Viewer

A separate GUI application for viewing test results from the database.

## Features

- **Search by Serial Number**: Search for tests using Laser SN or VBG SN
- **Multiple Test Results**: If multiple tests exist for a serial number, view them all via dropdown
- **Test Metadata Display**: Shows operator, station, pass/fail status, timestamps, and other test information
- **Interactive Plotting**: Displays FWHM, SMSR, and Peak Wavelength vs Temperature with zoom/pan capabilities
- **Latest Test Default**: Automatically shows the most recent test result

## Usage

### Running the Application

```bash
python data_viewer/main.py
```

Or from the Arroyo directory:

```bash
cd Arroyo
python data_viewer/main.py
```

### Using the Application

1. **Search for Tests**:
   - Enter a Laser Serial Number or VBG Serial Number in the search field
   - Click "Search" or press Enter
   - The application will search both LaserSN and VBGSN fields

2. **Select a Test**:
   - If multiple tests are found, use the dropdown to select a specific test
   - The dropdown shows the test timestamp and status for easy identification
   - The latest test is selected by default

3. **View Results**:
   - Test metadata is displayed in the "Test Information" section
   - The plot shows FWHM (cyan), SMSR (yellow), and Peak Wavelength (pink) vs Temperature
   - Use the matplotlib toolbar to zoom, pan, and navigate the plot

## Database Connection

The Data Viewer uses the same database settings as the main application:
- Server: `451-srv-ipssql1\ipssqlsrv` (default)
- Database: `IPSMES` (default)

Settings are loaded from `config.json` in the Arroyo directory.

## Requirements

- Python 3.7+
- PyQt5
- matplotlib
- numpy
- pyodbc (for SQL Server connection)

All dependencies are included in the main `requirements.txt`.

