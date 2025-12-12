# Automated Laser Characterization Test Stand

Python GUI application for characterizing FWHM vs Temperature of laser diodes using Arroyo TEC/Laser driver and Ando OSA.

## Features

- **Temperature Sweep Control**: Automated temperature sweeps with configurable parameters
- **Real-time Plotting**: Live FWHM vs Temperature plot during test execution
- **Recipe Management**: Create and save test recipes as .ini files
- **Database Logging**: Automatic logging to SQL Server database
- **Pass/Fail Evaluation**: Automatic evaluation based on configurable criteria
- **Manual Control**: Manual TEC and laser current control with +/- buttons
- **Simulation Mode**: Test the application without hardware
- **Dual Mode Support**: Automated or manual Ando OSA control

## Installation

1. Install Python 3.7 or higher

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Ensure SQL Server ODBC driver is installed (for database connectivity)

4. For GPIB communication with Ando OSA, ensure:
   - NI-VISA or PyVISA backend is installed
   - GPIB interface is properly configured

## Usage

### Running the Application

```bash
python main.py
```

### Simulation Mode

To run in simulation mode (without hardware), modify `views/test_execution_tab.py`:
```python
simulation_mode = True  # Set to True for simulation
```

### Creating a Recipe

1. Go to the "Recipe Creator" tab
2. Fill in all parameters:
   - Control Parameters: Temperature range, increment, wait time, current
   - Ando Parameters: Span, sampling, continuous scan
   - Limits: Pass/fail criteria (FWHM, SMSR, Delta WL per deg C)
3. Enter a recipe name
4. Click "Save Recipe"

### Running a Test

1. Go to the "Test Execution" tab
2. Use manual controls to set initial conditions (optional)
3. Click "Start Test" and enter metadata
4. Select a recipe from the dropdown
5. Click "RUN" to start the test
6. Monitor progress in the status log and plot
7. Test results are automatically logged to database

## Project Structure

```
Arroyo/
├── main.py                 # Entry point
├── requirements.txt        # Dependencies
├── config/                 # Configuration files
├── models/                 # Data models (Recipe, Database, Measurement)
├── controllers/            # Instrument controllers and test execution
├── views/                  # GUI components
├── utils/                  # Utilities (plotting, simulation)
├── recipes/                # Recipe files (.ini)
└── logs/                   # Application logs
```

## Recipe File Format

Recipes are stored as .ini files with the following structure:

```ini
[Control Parameters]
MINTemp = 25.0
MAXTemp = 45.0
INC = 0.1
WAIT TIME = 5000.0
Set Curr = 500.0
Use I@Rated_P = False
Init Temp = 25.0

[Ando Parameters]
Span = 2.0
Sampling = 0.1
Continuous Scan = False

[Limits]
FWHM_LL = 0.2
FWHM_UL = 0.5
FWHM_Enable = True
SMSR_LL = 30.0
SMSR_UL = 50.0
SMSR_Enable = False
Delta WL per deg C_LL = 0.08
Delta WL per deg C_UL = 0.12
Delta WL per deg C_Enable = False
```

## Database

The application connects to SQL Server database:
- Server: `451-srv-ipssql1\ipssqlsrv`
- Database: `IPSMES`
- Connection: Trusted Connection

Tables are automatically created if they don't exist:
- `Tests`: Test metadata and status
- `Measurements`: Individual measurement points

## Instrument Drivers

The application uses existing instrument drivers:
- **Arroyo**: `serial_interface.py` (RS-232/USB communication)
- **Ando OSA**: `aNDO/src/controller/aq6317b_controller.py` (GPIB communication)

## Troubleshooting

### Instrument Connection Issues
- Check serial port for Arroyo (COM port on Windows)
- Verify GPIB address for Ando OSA
- Ensure instruments are powered on and connected
- Try simulation mode to test application logic

### Database Connection Issues
- Verify SQL Server is accessible
- Check ODBC driver installation
- Verify database name and server address
- Application will continue without database (data won't be logged)

### GPIB Communication Issues
- Ensure NI-VISA or PyVISA backend is installed
- Verify GPIB interface is properly configured
- Check GPIB address matches instrument
- Application supports manual mode if GPIB connection fails

## License

See individual driver licenses for instrument communication libraries.

## Support

For issues or questions, refer to the Requirements.md and IMPLEMENTATION_PLAN.md documents.
