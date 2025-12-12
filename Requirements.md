Automated Laser Characterization Test Stand Project Plan

1. Project Overview

This project aims to create a semi-automated, graphical user interface (GUI) application in Python for characterizing the Full Width at Half Maximum (FWHM) versus Temperature of a laser diode. The system will control a laser/TEC driver (Arroyo) and communicate with an Optical Spectrum Analyzer (Ando OSA) to execute a predefined temperature sweep, apply pass/fail criteria, and log all results and metadata to a database.

1.1 Key Measurement Goal

Measurement: FWHM (from Ando OSA) vs. Temperature (from Arroyo TEC sensor).

Sweep: Temperature sweep (e.g., 25- 45 C with 0.1 C increment) ALso based on recipe file.

Constant: Laser Current (set by Arroyo) will remain constant throughout the sweep. comes from recipe file.

Delay: A user-defined stabilization delay will be applied after each temperature step before measurement begins.

2. Technical Stack and Architecture

The application will follow a Model-View-Controller (MVC) pattern where the GUI (View) interacts with the core Logic (Controller), which in turn communicates with the Instruments (Model).

2.1 Recommended Python Libraries

Component

Library

Purpose

GUI
 PyQt 

Provides the interactive user interface. (Suggesting PyQt for a professional look, but Tkinter is simplest).

Instrument Comm.

pyvisa (or pyserial)

Standard interface for communicating with GPIB, USB, or RS-232 instruments (Ando OSA and Arroyo).

Configuration

configparser (for .ini files)

Reading, writing, and managing Recipe files.

Data Processing

NumPy, Pandas

Efficient data handling, spectral analysis, and logging to file.

Database

SQL server . on premise . server name -451-srv-ipssql1/ipssqlsrv . database name = IPSMES   .. Trusted connection.

Simple, embedded database for logging results.

3. GUI Design and Functionality

The main application will be organized into two primary tabs: Test Execution and Recipe Creator.

3.1 Test Execution Tab (Main Interface)

Section

Component

Requirement

1. Manual Control (Always Visible)

TEC Setpoint Input . Also a plus and minus button to adjust the TEC setpoint by 0.1 C.

Allows manual setting of the TEC temperature.



Laser Current Input . Also a plus and minus button to adjust the laser current by 0.1 A or 0.01 A.

Allows manual setting of the laser current.



Instrument Status/Readouts

Live display of actual TEC Temp, Laser Current, and Power.



Ando Control Toggle

A checkbox/switch to enable/disable the automated Ando control. When disabled, the user performs the spectral measurement manually. Ando uses GPIB so once initialized/connected  and the user presses manual control on the device and if program tries to communicate with the instrument it will still work without error. and without initializing agaion 
2. Metadata Input

Start Button

Triggers a modal/pop-up window to collect required metadata before test execution.



Input Fields

Operator Name, Laser SN, PN, VBG SN (Lot#), VBG Efficiency.

3. Recipe Selection

Dropdown/File Browser

Selects an existing .ini recipe file.

4. Test Execution

RUN Button

Loads the selected recipe, executes the temperature profile, and saves data.






Progress Bar/Log

Real-time display of the current temperature step, delay remaining, and status.

5. Plotting Area

Embedded Plot

Displays the FWHM vs. Temperature plot, updating in real-time as the test progresses.

3.2 Recipe Creator Tab

This separate interface allows the user to define and save new test profiles.

Recipe Name Input: Text field for the .ini file name.

Settings Fields:

Set Current (Amps)

Temperature Start ($\circ \text{C}$)

Temperature End ($\circ \text{C}$)

Temperature Increment ($\circ \text{C}$)

Delay at Setpoint (seconds)

Pass/Fail Fields:

Max Allowed FWHM ($\text{nm}$)

Min/Max Allowed $\text{dB}$ side-mode suppression (optional, for quality check)

SAVE Button: Writes all configuration settings to a new .ini file in the Recipes directory.

4. Recipe Management (.ini File Structure)

Recipes will be stored in a dedicated recipes/ folder as standard INI files, managed using Python's configparser.


Core Algorithm..... 


Once the stability test is clicked the program will load the recipe and execute the temperature profile.  The profiling should set the current from recipe and then calculate the number of points to be taken based on the temperature range and increment.   ( we need both cold to hot and hot to cold profiles, may be recipe controlled as well to mention if needed ) .
 The program should then sets the TEC to the first temperature point and wait for the delay to complete (we dont need to confirm if it reached the desired temperature). We need the Ando to be set to repeat mode for the Sweep .The program should then read the FWHM from the Ando OSA and log the data to the database. The program should then move to the next temperature point and repeat the process. The program should then calculate the pass/fail criteria and log the data to the database. The program should then move to the next temperature point and repeat the process. 


 I will provide the instrument drivers (see separate folders for each instrument ) . and the recipe ( screenshot from LabVIEW ![alt text](image.png))


 can we create a sim mode as well to test the program without the instruments?.


Note that the Ando library is very extensive and we may need to use only a small portion of it like ( setting the center wavelength, span, resolution , sweep mode , ANA for fetching the FWHM , SMSR , Peak WL etc., )  
