# Ando Settings Tab Fixes

## Issues Fixed

### 1. ✅ Settings Not Applying When Changed
**Problem**: Changing settings in the UI wasn't sending commands to the instrument.

**Fix**: Updated all handlers to use controller methods directly:
- `on_center_wl_changed()` - Now uses `controller.set_center_wavelength()`
- `on_span_changed()` - Now uses `controller.set_span()`
- `on_resolution_changed()` - Now uses `controller.set_resolution()`
- `on_sensitivity_changed()` - Now uses `controller.set_sensitivity()`
- `on_analysis_mode_changed()` - Now uses GPIB commands directly

### 2. ✅ Current Values Not Showing
**Problem**: The "Current Values" display was showing "--" even when connected.

**Fix**: 
- Improved `read_current_values()` to properly handle None responses
- Added proper display updates when values are read
- Changed update interval from 1 second to 2 seconds to reduce GPIB queries
- Added fallback display ("--") when values can't be read

### 3. ✅ Trigger Sweep Not Working
**Problem**: Trigger sweep button wasn't working.

**Fix**: 
- Updated `trigger_sweep()` to check current sweep mode
- Properly handles SINGLE, REPEAT, and AUTO modes
- Uses correct GPIB commands (SGL, RPT, AUTO)

### 4. ✅ Sweep Commands Updated
**Problem**: Commands were using wrong format (SINGLE, REPEAT, STOP instead of SGL, RPT, STP).

**Fix**: Already updated in `gpib_commands.py`:
- `SINGLE_SWEEP`: "SGL" ✅
- `REPEAT_SWEEP`: "RPT" ✅
- `STOP_SWEEP`: "STP" ✅

### 5. ✅ Sensitivity Setting
**Problem**: Sensitivity wasn't working because it tried to use `panel_commands` which doesn't exist.

**Fix**: 
- Added `set_sensitivity()` method to controller
- Uses GPIB commands directly (SNHD, SNAT, SMID, SHI1, SHI2, SHI3)
- Updated UI handler to use controller method

## How It Works Now

### Real-Time Settings Updates
When you change a value in the UI:
1. **Center Wavelength**: Sends `CTRWL {value}` immediately
2. **Span**: Sends `SPAN {value}` immediately
3. **Resolution**: Sends `RESLN{value}` immediately (no space)
4. **Sensitivity**: Sends sensitivity command (SNHD, SNAT, etc.) immediately
5. **Analysis Mode**: Sends analysis command (DFBAN, LEDAN, etc.) immediately

### Current Values Display
The "Current Values" section updates every 2 seconds by:
1. Querying `CTRWL?` for center wavelength
2. Querying `SPAN?` for span
3. Querying `RESOLN?` for resolution
4. Querying `SENS?` for sensitivity
5. Querying `ANALYSIS?` for analysis mode

### Sweep Control
- **Sweep Mode Combo**: Changes between SINGLE, REPEAT, AUTO
  - SINGLE → Uses `SGL` command
  - REPEAT → Uses `RPT` command
  - AUTO → Uses `AUTO` command

- **Trigger Sweep Button**: 
  - If mode is SINGLE → Triggers single sweep (`SGL`)
  - If mode is REPEAT → Starts repeat sweep (`RPT`)
  - If mode is AUTO → Triggers auto sweep (`AUTO`)

- **Stop Sweep Button**: Sends `STP` command

## Apply Recipe Settings Button

**What it does**:
- Gets the recipe loaded in the **Test Execution** tab
- Applies the recipe's settings to the Ando controller:
  - Center wavelength
  - Span
  - Resolution (sampling)
  - Continuous scan mode (REPEAT vs SINGLE)
- Updates the UI spinboxes to match

**Why it says "No recipe selected"**:
- You must first load a recipe in the **Test Execution** tab
- Go to the Test Execution tab → Select a recipe → Load it
- Then come back to Ando Settings tab → Click "Apply Recipe Settings"

## Commands You Need

Based on your requirements, these commands are now working:

### ✅ Center Wavelength
- **Set**: `CTRWL {wavelength}` (e.g., `CTRWL 1550.00`)
- **Query**: `CTRWL?`

### ✅ Span
- **Set**: `SPAN {span}` (e.g., `SPAN 2.00`)
- **Query**: `SPAN?`

### ✅ Resolution
- **Set**: `RESLN{resolution}` (e.g., `RESLN0.100`) - **NO SPACE**
- **Query**: `RESOLN?`

### ✅ Sensitivity
- **Set**: `SNHD`, `SNAT`, `SMID`, `SHI1`, `SHI2`, `SHI3`
- **Query**: `SENS?`

### ✅ Sweep Control
- **Single**: `SGL`
- **Repeat**: `RPT`
- **Stop**: `STP`
- **Auto**: `AUTO`

### ✅ Analysis (for SMSR, PKWL, SPECWIDTH)
- **DFB-LD Analysis**: `DFBAN`
- **Query Results**: `ANA?` (returns: SPEC WD, PK WL, PK LVL, Mode Offset, SMSR)

## Testing

To test if everything works:

1. **Connect to Ando**: Make sure Ando is connected
2. **Change Center WL**: Change the spinbox → Should see command sent immediately
3. **Change Span**: Change the spinbox → Should see command sent immediately
4. **Change Resolution**: Change the spinbox → Should see command sent immediately
5. **Change Sensitivity**: Select from dropdown → Should see command sent immediately
6. **Trigger Sweep**: Click "Trigger Sweep" → Should send SGL/RPT/AUTO based on mode
7. **Check Current Values**: Should update every 2 seconds showing actual instrument values

## Troubleshooting

### Settings not applying?
- Check that Ando is connected (status should show "Connected")
- Check logs for error messages
- Try using the command tester GUI to verify commands work

### Current values showing "--"?
- Make sure instrument is connected
- Check that query commands work (try in command tester)
- Some instruments may not support all query commands

### Trigger sweep not working?
- Make sure sweep mode is set correctly (SINGLE/REPEAT/AUTO)
- Check that instrument is connected
- Try stopping any current sweep first

### Apply Recipe Settings says "No recipe selected"?
- Go to **Test Execution** tab
- Select a recipe from the dropdown
- Click "Load Recipe" button
- Then go back to Ando Settings tab and click "Apply Recipe Settings"

