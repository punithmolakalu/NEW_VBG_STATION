# Database Schema Documentation

## Overview
The application uses SQL Server database (`IPSMES`) with three main tables for storing test data and recipes.

## Tables

### 1. Tests Table
Stores test run metadata and results.

**Columns:**
- `TestID` (INT, PRIMARY KEY, IDENTITY) - Unique test identifier
- `OperatorName` (NVARCHAR(100)) - Name of operator who ran the test
- `LaserSN` (NVARCHAR(100)) - Laser serial number
- `PN` (NVARCHAR(100)) - Part number
- `VBGSN` (NVARCHAR(100)) - VBG serial number (Lot#)
- `VBGEfficiency` (FLOAT) - VBG efficiency percentage
- `StartTime` (DATETIME) - Test start timestamp
- `EndTime` (DATETIME) - Test end timestamp (NULL if still running)
- `Status` (NVARCHAR(50)) - Test status: RUNNING, COMPLETED, ABORTED, ERROR
- `PassFail` (BIT) - Pass/fail result (NULL if not completed)

**Auto-created:** Yes, on first database connection

### 2. Measurements Table
Stores individual measurement points taken during test execution.

**Columns:**
- `MeasurementID` (INT, PRIMARY KEY, IDENTITY) - Unique measurement identifier
- `TestID` (INT, FOREIGN KEY -> Tests.TestID) - Reference to test
- `Temperature` (FLOAT) - Temperature in Celsius
- `FWHM` (FLOAT) - Full Width at Half Maximum in nm
- `SMSR` (FLOAT) - Side Mode Suppression Ratio in dB (nullable)
- `PeakWavelength` (FLOAT) - Peak wavelength in nm (nullable)
- `Timestamp` (DATETIME) - Measurement timestamp

**Auto-created:** Yes, on first database connection

### 3. Recipes Table
Stores recipe configuration used for each test.

**Columns:**
- `RecipeID` (INT, PRIMARY KEY, IDENTITY) - Unique recipe identifier
- `TestID` (INT, FOREIGN KEY -> Tests.TestID) - Reference to test
- `RecipeName` (NVARCHAR(200)) - Name of recipe file
- `MinTemp` (FLOAT) - Minimum temperature in °C
- `MaxTemp` (FLOAT) - Maximum temperature in °C
- `TempIncrement` (FLOAT) - Temperature increment in °C
- `WaitTimeMs` (FLOAT) - Wait time in milliseconds
- `SetCurrentMa` (FLOAT) - Set current in milliamps
- `InitTemp` (FLOAT) - Initial temperature in °C
- `CenterWavelength` (FLOAT) - Ando center wavelength in nm
- `Span` (FLOAT) - Ando span in nm
- `Sampling` (FLOAT) - Ando sampling/resolution in nm
- `ContinuousScan` (BIT) - Continuous scan enabled
- `FWHM_LL` (FLOAT) - FWHM lower limit
- `FWHM_UL` (FLOAT) - FWHM upper limit
- `FWHM_Enable` (BIT) - FWHM limit enabled
- `SMSR_LL` (FLOAT) - SMSR lower limit
- `SMSR_UL` (FLOAT) - SMSR upper limit
- `SMSR_Enable` (BIT) - SMSR limit enabled
- `DeltaWL_LL` (FLOAT) - Delta wavelength per deg C lower limit
- `DeltaWL_UL` (FLOAT) - Delta wavelength per deg C upper limit
- `DeltaWL_Enable` (BIT) - Delta wavelength limit enabled

**Auto-created:** Yes, on first database connection

## Data Flow

1. **Test Start:**
   - User enters metadata (operator, laser SN, etc.)
   - Test record created in `Tests` table
   - Recipe saved to `Recipes` table (linked to TestID)

2. **During Test:**
   - Each measurement point saved to `Measurements` table
   - Linked to TestID via foreign key

3. **Test Completion:**
   - `Tests` table updated with EndTime, Status, and PassFail

## Recipe Storage

**Yes, recipes are saved to the database!**

When a test is started:
- The recipe configuration is automatically saved to the `Recipes` table
- Linked to the test via `TestID` foreign key
- All recipe parameters are stored for traceability

This allows you to:
- Track which recipe was used for each test
- Reproduce tests with exact same parameters
- Analyze recipe performance over time

## Table Creation

Tables are automatically created on first database connection if they don't exist. The application uses SQL Server's `IF NOT EXISTS` syntax to check and create tables safely.

**Note:** If you don't have CREATE TABLE permissions, the application will continue to work but data won't be logged. Check the logs for any table creation errors.

