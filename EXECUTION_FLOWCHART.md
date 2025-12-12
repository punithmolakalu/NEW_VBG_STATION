# Execution Flowchart - Main Branch

## Complete Application Flow from Start to End

### 1. APPLICATION STARTUP

```
main.py::main()
├── setup_logging()
│   └── Creates logs/app.log
├── QApplication(sys.argv)
├── apply_dark_theme(app)
├── MainWindow()
│   └── views/main_window.py::MainWindow.__init__()
│       ├── init_menu()
│       ├── init_ui()
│       │   ├── TestExecutionTab()  ← CREATES TEST EXECUTION TAB
│       │   │   └── views/test_execution_tab.py::TestExecutionTab.__init__()
│       │   │       ├── Load settings (SettingsManager)
│       │   │       ├── Create UI widgets
│       │   │       ├── Create status_timer (QTimer, 1000ms interval)
│       │   │       ├── status_timer.timeout.connect(update_instrument_status)
│       │   │       └── connect_instruments()  ← CALLED IMMEDIATELY
│       │   ├── RecipeCreatorTab()
│       │   ├── SettingsTab()
│       │   └── AndoControlTab()
│       └── init_status_bar()
└── app.exec_()  ← GUI EVENT LOOP STARTS
```

**TIMEOUTS AT STARTUP:**
- None (instant)

---

### 2. INSTRUMENT CONNECTION (connect_instruments)

```
views/test_execution_tab.py::connect_instruments()
│
├── [ARROYO CONNECTION]
│   ├── ArroyoController(simulation_mode, port)
│   │   └── controllers/arroyo_controller.py::ArroyoController.__init__()
│   │       └── Sets simulation_mode, port, connected=False
│   │
│   └── arroyo_ctrl.connect()
│       └── controllers/arroyo_controller.py::connect()
│           │
│           ├── IF simulation_mode:
│           │   └── connected = True (INSTANT, ~0ms)
│           │
│           └── IF real hardware:
│               ├── ArroyoDriver(port, timeout=0.5, write_timeout=0.5)
│               │   └── serial_interface.py::arroyo.__init__()
│               │       ├── Scans COM ports (if port=None)
│               │       │   └── For each port:
│               │       │       ├── Opens serial connection
│               │       │       ├── Writes "IDN?"
│               │       │       ├── sleep(0.1)  ← TIMEOUT: 100ms per port
│               │       │       └── Reads response (timeout=0.5s)
│               │       │           └── TIMEOUT: 500ms if no response
│               │       └── Opens final port
│               │           └── serial.Serial(port, timeout=0.5, write_timeout=0.5)
│               │
│               └── connected = True
│
├── [ANDO CONNECTION]
│   ├── AndoController(simulation_mode, gpib_address)
│   │   └── controllers/ando_controller.py::AndoController.__init__()
│   │       └── Sets simulation_mode, gpib_address, connected=False
│   │
│   └── ando_ctrl.connect()
│       └── controllers/ando_controller.py::connect()
│           │
│           ├── IF simulation_mode:
│           │   └── connected = True (INSTANT, ~0ms)
│           │
│           └── IF real hardware:
│               ├── AQ6317BController(simulation_mode=False)
│               │   └── ando/controller/aq6317b_controller.py::__init__()
│               │       ├── _initialize_visa()  ← VISA initialization
│               │       │   └── TIMEOUT: ~1-2 seconds (VISA resource discovery)
│               │       └── Sets instrument timeout = 5000ms (5 seconds)
│               │
│               ├── device.connect(gpib_address)
│               │   └── ando/controller/aq6317b_controller.py::connect()
│               │       ├── Opens GPIB resource
│               │       ├── instrument.timeout = 5000ms  ← TIMEOUT: 5 seconds
│               │       ├── Writes "*IDN?"
│               │       ├── Reads response
│               │       │   └── TIMEOUT: 5 seconds if no response
│               │       └── connected = True
│               │
│               └── connected = True
│
└── [DATABASE CONNECTION]
    └── DatabaseManager.connect() (if enabled)
```

**TIMEOUTS DURING CONNECTION:**
- **Simulation Mode**: ~0ms (instant)
- **Real Hardware**:
  - Arroyo: ~100-500ms per port scan + 500ms serial timeout = **~600-1000ms**
  - Ando: ~1-2s VISA init + 5s GPIB timeout = **~6-7 seconds**
  - **Total**: ~7-8 seconds for both instruments

---

### 3. STATUS UPDATE LOOP (Background, Continuous)

```
QTimer (every 1000ms on main branch, 2000ms on lightweight)
│
└── views/test_execution_tab.py::update_instrument_status()
    │
    └── IF arroyo_ctrl.connected:
        ├── arroyo_ctrl.read_temperature()
        │   └── controllers/arroyo_controller.py::read_temperature()
        │       │
        │       ├── IF simulation_mode:
        │       │   └── Returns simulated value (INSTANT, ~0ms)
        │       │
        │       └── IF real hardware:
        │           └── device.read_temp()
        │               └── serial_interface.py::read_temp()
        │                   ├── write_command("TEC:TEMP?")
        │                   │   └── serial_interface.py::write_command()
        │                   │       ├── ser.write(command)
        │                   │       ├── sleep(0.1)  ← TIMEOUT: 100ms wait
        │                   │       ├── ser.read(256)  ← TIMEOUT: 500ms (serial timeout)
        │                   │       └── Retries up to 3 times
        │                   │           └── Each retry: sleep(0.1) + timeout
        │                   │               └── MAX TIMEOUT: 3 × (0.1s + 0.5s) = 1.8s
        │                   └── Parses response
        │
        ├── arroyo_ctrl.read_laser_current()
        │   └── [SAME AS read_temperature]
        │       └── write_command("LASER:CURRENT?")
        │           └── TIMEOUT: Up to 1.8s
        │
        └── arroyo_ctrl.read_laser_power()
            └── [SAME AS read_temperature]
                └── write_command("LASER:POWER?")
                    └── TIMEOUT: Up to 1.8s
```

**TIMEOUTS DURING STATUS UPDATES:**
- **Simulation Mode**: ~0ms (instant)
- **Real Hardware**: 
  - Each read: up to 1.8s (3 retries × 0.6s)
  - Total per update: 3 reads × 1.8s = **5.4 seconds worst case**
  - Normal case: 3 reads × 0.6s = **1.8 seconds**
- **Frequency**: Every 1 second (main) or 2 seconds (lightweight)
- **Impact**: UI can lag if reads take long

---

### 4. TEST EXECUTION (User clicks "Run Test")

```
views/test_execution_tab.py::run_test()
│
├── Creates TestExecutionThread
│   └── controllers/test_execution.py::TestExecutionThread.run()
│       └── TestExecutionController.execute_test()
│           └── controllers/test_execution.py::execute_test()
│               │
│               ├── [SETUP PHASE]
│               │   ├── Calculate temperature points
│               │   ├── Set laser current
│               │   │   └── arroyo_ctrl.set_laser_current(current)
│               │   │       └── controllers/arroyo_controller.py::set_laser_current()
│               │   │           ├── IF simulation: INSTANT
│               │   │           └── IF real:
│               │   │               └── device.laser_set_current()
│               │   │                   └── serial_interface.py::laser_set_current()
│               │   │                       └── write_command("LASER:CURRENT ...")
│               │   │                           └── TIMEOUT: Up to 1.8s
│               │   │
│               │   └── Configure Ando sweep (if automated)
│               │       └── ando_ctrl.configure_sweep(...)
│               │           └── controllers/ando_controller.py::configure_sweep()
│               │               ├── IF simulation: INSTANT
│               │               └── IF real:
│               │                   ├── device.instrument.write("CENTER:WL ...")
│               │                   │   └── TIMEOUT: 5s (GPIB timeout)
│               │                   ├── device.instrument.write("SPAN ...")
│               │                   │   └── TIMEOUT: 5s
│               │                   └── device.instrument.write("RES ...")
│               │                       └── TIMEOUT: 5s
│               │
│               └── [TEMPERATURE SWEEP LOOP]
│                   └── FOR each temp_point in temp_points:
│                       │
│                       ├── [SET TEMPERATURE]
│                       │   └── arroyo_ctrl.set_tec_temperature(temp_setpoint)
│                       │       └── controllers/arroyo_controller.py::set_tec_temperature()
│                       │           ├── IF simulation: INSTANT
│                       │           └── IF real:
│                       │               ├── device.set_mode("T")
│                       │               │   └── write_command("MODE T")
│                       │               │       └── TIMEOUT: Up to 1.8s
│                       │               └── device.set_temp(temperature)
│                       │                   └── write_command("TEC:TEMP ...")
│                       │                       └── TIMEOUT: Up to 1.8s
│                       │
│                       ├── [WAIT FOR STABILIZATION]
│                       │   └── _wait_for_stabilization(delay_seconds)
│                       │       └── controllers/test_execution.py::_wait_for_stabilization()
│                       │           └── WHILE elapsed < delay_seconds:
│                       │               ├── sleep(0.1)  ← TIMEOUT: 100ms per iteration
│                       │               └── elapsed += 0.1
│                       │               └── TIMEOUT: delay_seconds (from recipe, e.g., 5s)
│                       │
│                       ├── [READ ACTUAL TEMPERATURE]
│                       │   └── arroyo_ctrl.read_temperature()
│                       │       └── [SAME AS STATUS UPDATE]
│                       │           └── TIMEOUT: Up to 1.8s
│                       │
│                       └── [TAKE MEASUREMENT]
│                           └── _take_measurement(actual_temp, ...)
│                               └── controllers/test_execution.py::_take_measurement()
│                                   │
│                                   ├── IF automated_ando:
│                                   │   ├── ando_ctrl.trigger_sweep()
│                                   │   │   └── controllers/ando_controller.py::trigger_sweep()
│                                   │   │       ├── IF simulation: INSTANT
│                                   │   │       └── IF real:
│                                   │   │           └── device.instrument.write("SWEEP:START")
│                                   │   │               └── TIMEOUT: 5s
│                                   │   │
│                                   │   ├── ando_ctrl.wait_for_sweep_complete()
│                                   │   │   └── controllers/ando_controller.py::wait_for_sweep_complete()
│                                   │   │       └── WHILE not sweep_complete:
│                                   │   │           ├── device.instrument.query("SWEEP:STATUS?")
│                                   │   │           │   └── TIMEOUT: 5s per query
│                                   │   │           ├── sleep(0.1)  ← TIMEOUT: 100ms
│                                   │   │           └── TIMEOUT: Can take 10-60s depending on sweep time
│                                   │   │
│                                   │   ├── ando_ctrl.read_fwhm()
│                                   │   │   └── controllers/ando_controller.py::read_fwhm()
│                                   │   │       ├── IF simulation: INSTANT
│                                   │   │       └── IF real:
│                                   │   │           └── device.instrument.query("FWHM?")
│                                   │   │               └── TIMEOUT: 5s
│                                   │   │
│                                   │   ├── ando_ctrl.read_smsr()
│                                   │   │   └── TIMEOUT: 5s
│                                   │   │
│                                   │   └── ando_ctrl.read_peak_wavelength()
│                                   │       └── TIMEOUT: 5s
│                                   │
│                                   └── IF manual mode:
│                                       └── Returns measurement with None values
│
│                       └── [LOOP CONTINUES FOR NEXT TEMPERATURE]
```

**TIMEOUTS DURING TEST EXECUTION:**

**Per Temperature Point:**
- Set temperature: **1.8s** (real) or **0ms** (sim)
- Wait stabilization: **delay_seconds** (e.g., 5s)
- Read temperature: **1.8s** (real) or **0ms** (sim)
- Trigger sweep: **5s** (real) or **0ms** (sim)
- Wait sweep: **10-60s** (real) or **0ms** (sim)
- Read FWHM: **5s** (real) or **0ms** (sim)
- Read SMSR: **5s** (real) or **0ms** (sim)
- Read peak WL: **5s** (real) or **0ms** (sim)

**Total per point:**
- **Simulation**: ~5s (just stabilization delay)
- **Real Hardware**: ~33-78s per point (worst case)

**For 10 temperature points:**
- **Simulation**: ~50 seconds
- **Real Hardware**: ~5-13 minutes

---

## KEY TIMEOUT LOCATIONS

### Serial Communication (Arroyo)
```
serial_interface.py::write_command()
├── ser.write(command_bytes)  ← Write to serial port
├── sleep(0.1)  ← TIMEOUT: 100ms wait for response
├── ser.read(256)  ← TIMEOUT: 500ms (serial port timeout)
└── Retry up to 3 times
    └── Each retry: sleep(0.1) + timeout
    └── MAX: 3 × (0.1s + 0.5s) = 1.8 seconds per command
```

### GPIB Communication (Ando)
```
ando/controller/aq6317b_controller.py
├── instrument.timeout = 5000ms  ← 5 second timeout
├── instrument.write(command)  ← TIMEOUT: 5s if write fails
└── instrument.query(command)  ← TIMEOUT: 5s if no response
```

### Status Update Timer
```
views/test_execution_tab.py
├── status_timer.start(1000)  ← Main branch: 1 second interval
├── status_timer.start(2000)  ← Lightweight branch: 2 second interval
└── Each update: 3 serial reads × 1.8s = 5.4s worst case
    └── Can cause UI lag if reads are slow
```

---

## WHY SIMULATION IS FAST BUT LIVE MODE LAGS

### Simulation Mode:
- **Connection**: 0ms (instant)
- **Status updates**: 0ms (instant, no hardware)
- **Test execution**: Only stabilization delay (~5s per point)
- **Total**: Fast and responsive

### Live Mode:
- **Connection**: 7-8 seconds (Arroyo + Ando)
- **Status updates**: 1.8-5.4 seconds per update (serial reads)
  - Updates every 1 second → UI can lag
  - Each read waits for serial timeout (500ms) + retries
- **Test execution**: 33-78 seconds per temperature point
  - Serial commands: 1.8s each
  - GPIB commands: 5s each
  - Sweep wait: 10-60s
- **Total**: Much slower, UI can freeze during reads

---

## MODULE CALL HIERARCHY

### Startup Flow:
```
main.py
└── views/main_window.py
    └── views/test_execution_tab.py
        └── controllers/arroyo_controller.py
            └── serial_interface.py
        └── controllers/ando_controller.py
            └── ando/controller/aq6317b_controller.py
```

### Status Update Flow:
```
QTimer (every 1-2s)
└── views/test_execution_tab.py::update_instrument_status()
    └── controllers/arroyo_controller.py::read_temperature()
        └── serial_interface.py::read_temp()
            └── serial_interface.py::write_command()
                └── serial.Serial.write() + read()
                    └── TIMEOUT: 500ms + retries
```

### Test Execution Flow:
```
views/test_execution_tab.py::run_test()
└── controllers/test_execution.py::TestExecutionThread
    └── controllers/test_execution.py::execute_test()
        └── FOR each temperature:
            ├── controllers/arroyo_controller.py::set_tec_temperature()
            │   └── serial_interface.py::set_temp()
            │       └── TIMEOUT: 1.8s
            ├── sleep(delay_seconds)  ← TIMEOUT: 5s typical
            ├── controllers/arroyo_controller.py::read_temperature()
            │   └── TIMEOUT: 1.8s
            └── controllers/test_execution.py::_take_measurement()
                └── controllers/ando_controller.py::trigger_sweep()
                    └── ando/controller/aq6317b_controller.py
                        └── instrument.write()  ← TIMEOUT: 5s
                └── controllers/ando_controller.py::wait_for_sweep_complete()
                    └── WHILE loop with queries  ← TIMEOUT: 10-60s
                └── controllers/ando_controller.py::read_fwhm()
                    └── instrument.query()  ← TIMEOUT: 5s
```

---

## RECOMMENDATIONS FOR PERFORMANCE

1. **Reduce Serial Timeouts**: Already optimized (0.5s)
2. **Reduce Status Update Frequency**: Use lightweight branch (2s instead of 1s)
3. **Pause Status Updates During Tests**: Already implemented in lightweight branch
4. **Use Caching**: Already implemented in lightweight branch
5. **Reduce GPIB Timeout**: Consider reducing from 5s to 2-3s if instrument responds faster
6. **Async Status Updates**: Consider making status updates non-blocking

