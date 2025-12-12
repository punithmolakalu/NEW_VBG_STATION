# -*- coding: utf-8 -*-
"""
Created on Thu Mar  5 2020
Editted on Thu Sep 10 2020

@author:    K. R. Williamson
            kevin.williamson@nist.gov

# Arroyo TEC and Laser Controllers API #
## Description ##
Importable class object for serial communication and control of TEC 
Controllers and Laser Diode Controllers from Arroyo Instruments, Inc.

## License ##
Permission is hereby granted, free of charge, to any person obtaining a copy 
of this software and associated documentation files (the "Software"), to deal 
in the Software without restriction, including without limitation the rights 
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell 
copies of the Software, and to permit persons to whom the Software is 
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
 copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR 
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, 
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE 
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER 
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, 
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE 
SOFTWARE.

## Purpose ##
This project allows users to interact with their Arroyo Instruments TEC 
Controllers and Laser Diode Controllers. This API allows users to read settings, 
features, and update them with python code.

The library is composed of:
* A python API to communicate with a RS232 or a USB port via a serial 
    interface.
* Robust error handling and retry mechanisms for reliable communication
* Support for both TEC (Temperature) and Laser controllers
* Automatic device type detection
* An example script initiating communication, choosing device settings, and 
    recording/plotting live data. 

## Testing ## 
This program has been tested with Windows 10 and the units listed below. 
Users with a different operating system should adjust the __init__ function 
for their circumstances. For example, Linux systems use a different syntax 
for connected devices and require adjustments to the __init__ coding.

Tested on the following models:
    TEC Controllers:
        3510 TEC Source
        585-05-12 TECPak
        586-08-26 TECPak
    Laser Controllers:
        Compatible with all Arroyo Laser Diode Controllers using the standard
        LASER: command set

## Dependencies ##
This program was developed with following python package versions.
* dpython-dateutil  2.8.1
* matplotlib        3.1.3
* numpy             1.19.1
* pyserial          3.4
* python            3.7.7
* vs2015_runtime    14.16.27012      
"""

import serial
import serial.tools.list_ports as port_list
import numpy as np
from time import sleep 
import re



class arroyo(object):
    """ Class to control Arroyo Instrument's TEC Sources and Laser Controllers """


    def __init__(self, port=None, baudrate=38400, timeout=1.0, write_timeout=1.0):
        """ Sets up connection to Arroyo device
        Searches through available COM connections and connects to device
        
        Parameters:
        -----------
        port : str, optional
            COM port name (e.g., 'COM3'). If None, will scan and prompt user.
        baudrate : int, optional
            Serial baud rate (default: 38400)
        timeout : float, optional
            Read timeout in seconds (default: 1.0)
        write_timeout : float, optional
            Write timeout in seconds (default: 1.0)
        """
        self.device_type = None  # Will be set to 'TEC' or 'LASER' after connection
        self.idn_string = None
        
        if port is None:
            # Listing all available COM ports on windows computer
            ports = list(port_list.comports())
            options = []
            option = 1
            for p in ports:
                # Lists all available devices by Arroyo Instruments
                if "USB Serial Port" in p[1] or "Arroyo" in p[1] or "FTDI" in p[1]:
                    try:
                        test_port = p[0]
                        # Setting up and connecting to device
                        test_ser = serial.Serial(port =     test_port,
                                                 baudrate = baudrate,
                                                 parity =   serial.PARITY_NONE,
                                                 stopbits = serial.STOPBITS_ONE,
                                                 bytesize = serial.EIGHTBITS,
                                                 timeout =  timeout,
                                                 write_timeout = write_timeout)
                        if test_ser.is_open:
                            test_ser.write(b'*IDN? \r\n')
                            sleep(0.1)  # Reduced from 0.15s to 0.1s for faster scanning
                            idn_response = bytes.decode(test_ser.read(256)).strip()
                            if idn_response:
                                # Shows the model of Arroyo Instrument
                                print("Option " + str(option) + ": " + idn_response)
                                options.append(test_port)
                                option += 1 
                            test_ser.close()
                            sleep(0.1)
                        else:
                            print("\nDid not connect to " + test_port + "\n")
                    except Exception as e:
                        print("Failed to connect to " + p[0] + ": " + str(e))
            
            if not options:
                raise ConnectionError("No Arroyo devices found. Please check connections.")
            
            # Auto-select first device found (for GUI compatibility - no interactive prompts)
            if len(options) == 1:
                self.port = options[0]
                print(f"Auto-selected device: {self.port}")
            else:
                # Multiple devices found - use first one and log warning
                self.port = options[0]
                print(f"Multiple Arroyo devices found. Auto-selecting first device: {self.port}")
                print(f"Available devices: {', '.join(options)}")
                print("To select a specific device, specify the port in Settings tab.")
        else:
            self.port = port
        
        # Connect to the selected device
        self.ser = serial.Serial(port =     self.port,
                                 baudrate = baudrate,
                                 parity =   serial.PARITY_NONE,
                                 stopbits = serial.STOPBITS_ONE,
                                 bytesize = serial.EIGHTBITS,
                                 timeout =  timeout,
                                 write_timeout = write_timeout)
        
        if self.ser.is_open:
            print("\n" + self.port + " has been opened.\n")
            # Get device identification
            self.idn_string = self.write_command("*IDN?")
            print("Device ID: " + self.idn_string)
            # Detect device type
            self._detect_device_type()
        else:
            raise ConnectionError("Failed to open port " + self.port)
    
    def _detect_device_type(self):
        """Detects whether device is TEC or Laser controller based on IDN response"""
        if self.idn_string:
            idn_upper = self.idn_string.upper()
            if 'LASER' in idn_upper or 'LD' in idn_upper:
                self.device_type = 'LASER'
            elif 'TEC' in idn_upper or 'TEMPERATURE' in idn_upper:
                self.device_type = 'TEC'
            else:
                # Try to detect by checking available commands
                try:
                    test_response = self.write_command("TEC:T?")
                    if test_response and not any(err in test_response.upper() for err in ['ERROR', 'ERR', '-']):
                        self.device_type = 'TEC'
                    else:
                        test_response = self.write_command("LASER:LDI?")
                        if test_response and not any(err in test_response.upper() for err in ['ERROR', 'ERR', '-']):
                            self.device_type = 'LASER'
                        else:
                            self.device_type = 'UNKNOWN'
                except:
                    self.device_type = 'UNKNOWN'
            
            if self.device_type != 'UNKNOWN':
                print("Device type detected: " + self.device_type)


    def write_command(self, command, retries=3, response_timeout=0.1):
        """Takes in string type command and returns string type response
        
        Parameters:
        -----------
        command : str
            Command string to send (queries end with '?', writes don't)
        retries : int
            Number of retry attempts if communication fails
        response_timeout : float
            Time to wait for response in seconds (only for query commands)
        
        Returns:
        --------
        str : Response from device (empty string for write commands)
        """
        if not self.ser.is_open:
            raise ConnectionError("Serial port is not open")
        
        # Check if this is a query command (ends with '?')
        is_query = command.strip().endswith('?')
        
        command_bytes = str.encode(command) + b'\r\n'
        
        for attempt in range(retries):
            try:
                # Clear input buffer
                self.ser.reset_input_buffer()
                
                # Send command
                bytes_written = self.ser.write(command_bytes)
                if bytes_written != len(command_bytes):
                    raise IOError(f"Only wrote {bytes_written} of {len(command_bytes)} bytes")
                
                # For write commands (no '?'), just flush and return - no response expected
                if not is_query:
                    self.ser.flush()  # Ensure command is sent
                    return ""  # Write commands don't return a response
                
                # For query commands, wait for and read response
                sleep(response_timeout)
                
                # Read response
                response = bytes.decode(self.ser.read(256)).strip()
                
                # Check for errors in response
                if response:
                    # Remove trailing carriage return/line feed
                    response = response.rstrip('\r\n')
                    return response
                else:
                    if attempt < retries - 1:
                        sleep(0.1)
                        continue
                    else:
                        raise IOError("No response received from device")
                        
            except serial.SerialTimeoutException:
                if attempt < retries - 1:
                    sleep(0.1)
                    continue
                else:
                    raise IOError("Write timeout - device may not be responding")
            except Exception as e:
                if attempt < retries - 1:
                    sleep(0.1)
                    continue
                else:
                    raise IOError(f"Communication error: {str(e)}")
        
        return ""


    def beep(self):
        """ Makes a single beep from the controller """
        self.write_command("BEEP 1 ")
        return 


    def close(self):
        """ Closes serial connection with controller """
        self.ser.close()
        sleep(0.1)
        if not self.ser.is_open:
            print("\n" + self.port + " has been closed.\n")
        return


    def sensor_constants(self):
        """ Queries device for sensor constants and returns array of floats"""
        response = self.write_command("TEC:CONST? ")
        response = response.split(',')
        response = np.array(response, dtype=float)
        return(response)


    def set_sensor_constants(self, A, B, C):
        """ Writes values for sensor constants
            Takes in float values A, B, and C """
        print("Previous constants:    " + str(self.sensor_constants()))
        self.write_command("TEC:CONST " +
                           str(A) + ", " +
                           str(B) + ", " +
                           str(C))
        sleep(0.1)
        print("     New constants:    " + str(self.sensor_constants()))
        return


    def read_temp(self):
        """ Queries temperature read by device and returns float in 
            Celsius """
        temp = float(self.write_command("TEC:T? "))
        return(temp)


    def read_set_temp(self):
        """ Queries temperature set point from device and returns a float 
            value in Celsius """
        set_point = float(self.write_command("TEC:SET:T? "))
        return(set_point)


    def set_temp(self, set_point):
        """ Writes new temperature set point for controller """
        self.write_command("TEC:T " + str(set_point) + " ")
        return True


    def read_tolerance(self):
        """ Query the source tolerance criteria 
            Returns float type of tolerance in Celsius and time window in 
            seconds 
                tolerance = 0.01 to 10°C
                time = 0.1 to 50 seconds """
        response = self.write_command("TEC:TOL? ").split(",")
        tolerance = float(response[0])
        time =  float(response[1])
        return(tolerance,time)


    def set_tolerance(self, tolerance, time):
        """ Takes float types
            tolerance = 0.01 to 10 C
            time = 0.1 to 50 seconds """
        print("Previous tolerances:    " + str(self.read_tolerance()))
        self.write_command("TEC:TOL " +
                           str(tolerance) + ", " +
                           str(time))
        sleep(0.1)
        print("     New tolerances:    " + str(self.read_tolerance()))
        return


    def run_time(self):
        """ Returns time that unit has been running """
        time = self.write_command("TIME? ")
        print("Unit has been running for " + time)
        return(time)


    def read_gain(self):
        """ Query the control loop gain or PID control 
            Returns str type value 1, 3, 5, 10, 30, 50, 100 ,300, PID """
        gain = self.write_command("TEC:GAIN? ")
        try:
            gain = (gain.split('\r'))[0]
            return(gain)
        except:
            print("Error reading gain.")
            return


    def set_gain(self, gain): 
        """ Sets control loop gain of controller or switches to PID mode
            Takes str type value 1, 3, 5, 10, 30, 50, 100 ,300, PID """
        self.write_command("TEC:GAIN " + str(gain) )
        sleep(0.1)
        if str(gain) == self.read_gain():
            print("Updated controller gain to: " + str(gain))
            return True
        else:
            print("Failed to update gain!")
            return False


    def read_PID(self):
        """ Reads the PID values of the controller and returns them as 
            float type values in order P I D"""
        response = self.write_command("TEC:PID? ")
        response = response.split(",")
        P, I, D = np.array(response, dtype=float)
        return(P, I, D)


    def set_PID(self, P, I, D):
        """ Writes controller PID values
            takes in P I D in order as float type values """
        print("Previous PID:    " + str(self.read_PID()))
        self.write_command("TEC:PID " +
                           str(P) + ", " +
                           str(I) + ", " +
                           str(D))
        sleep(0.1)
        print("     New PID:    " + str(self.read_PID()))
        return


    def read_output(self):
        """ Checks if the output is enabled or disabled
            returns True for enabled and
            returns False for disabled """
        output = int(self.write_command("TEC:OUT? "))
        return(output)


    def set_output(self, value):
        """ Sets the output of the TEC controller to on or off 
            receiving the value 1 sets the controller output to on
            receiving the value 0 sets the controller output to off"""
        self.write_command("TEC:OUT " + str(value))
        return True


    def read_THI_limit(self):
        """ Queries the temperature limit of the controller and returns
            it as float type value """
        limit = float(self.write_command("TEC:LIM:THI? "))
        return(limit)


    def set_THI_limit(self, THIlim):
        """ Sets the maximum temperature at which the output remains on """
        self.write_command("TEC:LIM:THI " + str(THIlim) + " ")
        sleep(0.1)
        if THIlim == self.read_THI_limit():
            print("Updated Temperature High limit to: " + str(THIlim))
            return True
        else:
            print("Failed to set Temperature High limit!")
            return False


    def read_TLO_limit(self):
        """ Queries the temperature limit of the controller and returns
            it as float type value """
        limit = float(self.write_command("TEC:LIM:TLO? "))
        return(limit)


    def set_TLO_limit(self, TLOlim):
        """ Sets the minimum temperature at which the output remains on """
        self.write_command("TEC:LIM:TLO " + str(TLOlim) + " ")
        sleep(0.1)
        if TLOlim == self.read_TLO_limit():
            print("Updated Temperature Low limit to: " + str(TLOlim))
            return True
        else:
            print("Failed to set Tempearture Low limit!")
            return False


    def read_fan(self):
        """ Queries the controller for the status of the fan output
            speed returns str type OFF, SLOW, MEDIUM, FAST, or 4.0 to 12.0 in V
            mode returns int type 1, 2, or 3 (2 is always on)
            delay returns int type 1 to 240 in minutes """
        response = self.write_command("TEC:FAN? ")
        response = response.split(",")
        speed = response[0]
        mode = int(response[1])
        delay = int(response[2])
        return(speed, mode, delay)


    def set_fan(self, speed, mode, delay = None):
        """ Sets controller fan settings by taking 3 arguments 
            speed takes str value OFF, SLOW, MEDIUM, FAST, or 4.0 to 12.0 in V
            mode takes int type 1, 2, or 3 (2 is always on)
            delay takes int type 1 to 240 in minutes 
            recomend: arroyo.set_fan(12,2) """
        if not delay:
            self.write_command("TEC:FAN " + 
                               str(speed) + "," + 
                               str(mode))
        else:
            self.write_command("TEC:FAN " + 
                               str(speed) + "," + 
                               str(mode) + "," +
                               str(delay))
        sleep(0.1)
        speed_new, mode_new, delay_new = self.read_fan()
        
        if str(speed) == str(speed_new):
            print("Updated fan speed to: " + str(speed))
        else:
            print("Failed to update fan speed!")
        if int(mode) == mode_new:
            print("Updated fan mode to: " + str(mode))
        else:
            print("Failed to update fan mode!")
        if delay:
            if int(delay) == delay_new:
                print("Updated fan delay to: " + str(delay))
            else:
                print("Failed to update fan delay!")
        return()


    def read_mode(self):
        """ Queries the operation mode of the controller 
            Returns 1 of 3 string values:
                T   Temperature
                R   Resistance
                ITE Current """
        response = self.write_command("TEC:MODE? ").split("\r")[0]
        return(response)


    def set_mode(self, mode):
        """ Sets the operation mode of the controller 
            Takes 1 of 3 string values:
                T   Temperature
                R   Resistance
                ITE Current """
        self.write_command("TEC:MODE:" + mode + " ")
        return True


    def read_current(self):
        """ Queries the measured output value of the current
            Returns a float type value """
        response = float(self.write_command("TEC:ITE? "))
        return(response)


    def read_set_current(self):
        """ Queries the set point value of the current
            Returns a float type value """
        response = float(self.write_command("TEC:SET:ITE? "))
        return(response)


    def set_current(self, set_point):
        """ """
        self.write_command("TEC:ITE " + str(set_point) + " ")
        return True


    def read_current_limit(self):
        """ Queries the maximum current output of the controller
            Returns a float type value """
        response = float(self.write_command("TEC:LIM:ITE? "))
        return(response)


    def set_current_limit(self, limit):
        """ Sets the maximum current output of the controller
            Takes a float type value up to 10 """
        self.write_command("TEC:LIM:ITE " + str(limit) + " ")
        return True


    def vbulk(self):
        """ Queries the unit's supply voltage """
        response = float(self.write_command("TEC:VBULK? "))
        return(response)


    def read_voltage(self):
        """ Queries the measured output value of the voltage
            Returns a float type value """
        response = float(self.write_command("TEC:V? "))
        return(response)


    def read_voltage_limit(self):
        """ Queries the voltage limit of the controller and returns
            it as float type value 
            Only available for v3.X firmware """
        limit = float(self.write_command("TEC:LIM:V? "))
        return(limit)


    def set_voltage_limit(self, vlim):
        """ Sets the maximum voltage over the peltier modules
            Only available for v3.X firmware """
        print("Voltage limit is set to: " + 
              str(self.read_voltage_limit()) + " Volts")
        self.write_command("TEC:LIM:V " + str(vlim) + " ")
        if float(vlim) == self.read_voltage_limit():
            print("Updated voltage limit to: " + str(vlim) + " Volts")
            return True
        else:
            print("Failed to set voltage limit!")
            return False


    def read_heatcool(self):
        """ Queries the unit heat/cool mode. Retunrs string type value:
                BOTH
                HEAT 
                COOL """
        mode = self.write_command("TEC:HEATCOOL? ").split("\r")[0]
        return(mode)


    def set_heatcool(self, mode):
        """ Sets the heat/cool mode of the unit. Command takes one of three 
            string type values:
                BOTH
                HEAT
                COOL """
        print("Heat/cool mode is set to: " + 
              str(self.read_heatcool()))    
        self.write_command("TEC:HEATCOOL " + str(mode))
        if str(mode) == self.read_heatcool():
            print("Updated heat/cool mode to: " + str(mode))
            return True
        else:
            print("Failed to set heat/cool mode!")
            return False


    def read_autotune(self):
        """ Queries autotune result since boot-up """
        response = int(self.write_command("TEC:AUTOTUNE? ").split("\r")[0])
        if response == 0:
            print("No AutoTune has been performed since last power-up")
            return(0)
        elif response == 1:
            print("AutoTune in process")
            return(1)
        elif response == 2:
            print("Last AutoTune failed")
            return(2)
        elif response == 3:
            print("Last AutoTune successful")
            return(3)
        else:
            print("COM error in read_autotune function")
            return(None)
    
    
    def autotune(self, test_point):
        """ The TEC:AUTOTUNE command is used to start the AutoTune process, 
        using the temperature parameter as the AutoTune point. The current and
        temperature limits should be properly setup prior to starting AutoTune.
        
        Takes one float type variable as the set point to be tested."""
        self.read_autotune()
        self.write_command("TEC:AUTOTUNE " + str(test_point) + " ")
        sleep(0.5)
        self.read_autotune()
        return()


    def read_autotunestate(self):
        """ Work in progress, feel free to write this one if you need it. :) """
        return()

    
    # ============================================================================
    # LASER CONTROL METHODS
    # ============================================================================
    
    def laser_read_current(self):
        """ Queries the measured laser diode current (LDI)
            Returns a float value in Amps (converted from mA) """
        try:
            response = self.write_command("LASER:LDI?")
            current_ma = float(response.split('\r')[0])
            # Convert mA to Amps
            return current_ma / 1000.0
        except ValueError:
            # Try alternative command format
            response = self.write_command("LASER:I?")
            current_ma = float(response.split('\r')[0])
            # Convert mA to Amps
            return current_ma / 1000.0
    
    def laser_read_set_current(self):
        """ Queries the laser diode current set point (LDI)
            Returns a float value in Amps (converted from mA) """
        try:
            response = self.write_command("LASER:SET:LDI?")
            current_ma = float(response.split('\r')[0])
            # Convert mA to Amps
            return current_ma / 1000.0
        except ValueError:
            # Try alternative command format
            response = self.write_command("LASER:SET:I?")
            current_ma = float(response.split('\r')[0])
            # Convert mA to Amps
            return current_ma / 1000.0
    
    def laser_set_current(self, current):
        """ Sets the laser diode current set point
            Parameters:
            -----------
            current : float
                Current set point in Amps (will be converted to mA) """
        # Convert Amps to mA for device
        current_ma = float(current) * 1000.0
        command = "LASER:LDI " + str(current_ma)
        print(f"DEBUG: Setting laser current: {current}A -> {current_ma}mA (command: {command})")
        self.write_command(command)
        return True
    
    def laser_read_voltage(self):
        """ Queries the measured laser diode voltage (LDV)
            Returns a float value in Volts """
        response = self.write_command("LASER:LDV?")
        return float(response.split('\r')[0])
    
    def laser_read_set_voltage(self):
        """ Queries the laser diode voltage set point (LDV)
            Returns a float value in Volts """
        response = self.write_command("LASER:SET:LDV?")
        return float(response.split('\r')[0])
    
    def laser_set_voltage(self, voltage):
        """ Sets the laser diode voltage set point
            Parameters:
            -----------
            voltage : float
                Voltage set point in Volts """
        self.write_command("LASER:LDV " + str(voltage))
        return True
    
    def laser_read_output(self):
        """ Checks if the laser output is enabled or disabled
            Returns 1 for enabled (ON) and 0 for disabled (OFF) """
        response = self.write_command("LASER:OUTPUT?")
        return int(response.split('\r')[0])
    
    def laser_set_output(self, value):
        """ Sets the laser output to on or off
            Parameters:
            -----------
            value : int
                1 sets the laser output to ON
                0 sets the laser output to OFF """
        if value not in [0, 1]:
            raise ValueError("Output value must be 0 (OFF) or 1 (ON)")
        
        self.write_command("LASER:OUTPUT " + str(value))
        return True
    
    def laser_read_mode(self):
        """ Queries the laser operation mode
            Returns string value such as: LDV, LDI, MDP, MDI, PULSE, ICW, BURST, TRIG, etc. """
        response = self.write_command("LASER:MODE?")
        return response.split('\r')[0].strip()
    
    def laser_set_mode(self, mode):
        """ Sets the laser operation mode
            Parameters:
            -----------
            mode : str
                Mode string: LDV, LDI, MDP, MDI, PULSE, ICW, BURST, TRIG, etc. """
        valid_modes = ['LDV', 'LDI', 'MDP', 'MDI', 'PULSE', 'ICW', 'CW', 'BURST', 'TRIG', 
                      'ILBW', 'IHBW']
        if mode.upper() not in valid_modes:
            print(f"Warning: Mode '{mode}' may not be valid. Valid modes: {valid_modes}")
        
        self.write_command("LASER:MODE:" + mode.upper())
        return True
    
    def laser_read_current_limit(self):
        """ Queries the maximum laser diode current limit
            Returns a float value in Amps (converted from mA) """
        response = self.write_command("LASER:LIMIT:LDI?")
        limit_ma = float(response.split('\r')[0])
        # Convert mA to Amps
        return limit_ma / 1000.0
    
    def laser_set_current_limit(self, limit_ma):
        """ Sets the maximum laser diode current limit
            Parameters:
            -----------
            limit_ma : float
                Current limit in mA (will be converted to integer for command) """
        # Convert to integer (device doesn't accept decimals)
        limit_ma_int = int(round(limit_ma))
        command = "LASER:LIMIT:LDI " + str(limit_ma_int)
        print(f"DEBUG: Setting laser current limit: {limit_ma}mA -> {limit_ma_int}mA (command: {command})")
        self.write_command(command)
        return True
    
    def laser_read_voltage_limit(self):
        """ Queries the maximum laser diode voltage limit
            Returns a float value in Volts """
        response = self.write_command("LASER:LIMIT:LDV?")
        return float(response.split('\r')[0])
    
    def laser_set_voltage_limit(self, limit):
        """ Sets the maximum laser diode voltage limit
            Parameters:
            -----------
            limit : float
                Voltage limit in Volts """
        print("Laser voltage limit is set to: " + str(self.laser_read_voltage_limit()))
        self.write_command("LASER:LIMIT:LDV " + str(limit))
        sleep(0.1)
        if abs(float(limit) - self.laser_read_voltage_limit()) < 0.001:
            print("Updated laser voltage limit to: " + str(limit) + " V")
            return True
        else:
            print("Failed to set laser voltage limit!")
            return False
    
    def laser_read_monitor_diode_current(self):
        """ Queries the monitor diode current (MDI)
            Returns a float value in Amps or mA """
        try:
            response = self.write_command("LASER:MDI?")
            return float(response.split('\r')[0])
        except ValueError:
            # Try alternative command format
            response = self.write_command("LASER:IPD?")
            return float(response.split('\r')[0])
    
    def laser_read_set_monitor_diode_current(self):
        """ Queries the monitor diode current set point (MDI)
            Returns a float value in Amps or mA """
        try:
            response = self.write_command("LASER:SET:MDI?")
            return float(response.split('\r')[0])
        except ValueError:
            response = self.write_command("LASER:SET:IPD?")
            return float(response.split('\r')[0])
    
    def laser_set_monitor_diode_current(self, current):
        """ Sets the monitor diode current set point (MDI)
            Parameters:
            -----------
            current : float
                Monitor diode current set point in Amps or mA """
        self.write_command("LASER:MDI " + str(current))
        return True
    
    def laser_read_monitor_diode_power(self):
        """ Queries the monitor diode power (MDP)
            Returns a float value in mW or W (depending on device) """
        response = self.write_command("LASER:MDP?")
        return float(response.split('\r')[0])
    
    def laser_read_set_monitor_diode_power(self):
        """ Queries the monitor diode power set point (MDP)
            Returns a float value in mW or W """
        response = self.write_command("LASER:SET:MDP?")
        return float(response.split('\r')[0])
    
    def laser_set_monitor_diode_power(self, power):
        """ Sets the monitor diode power set point (MDP)
            Parameters:
            -----------
            power : float
                Monitor diode power set point in mW or W """
        self.write_command("LASER:MDP " + str(power))
        return True
    
    def laser_read_monitor_diode_power_limit(self):
        """ Queries the monitor diode power limit
            Returns a float value in mW or W """
        response = self.write_command("LASER:LIMIT:MDP?")
        return float(response.split('\r')[0])
    
    def laser_set_monitor_diode_power_limit(self, limit):
        """ Sets the monitor diode power limit
            Parameters:
            -----------
            limit : float
                Monitor diode power limit in mW or W """
        self.write_command("LASER:LIMIT:MDP " + str(limit))
        return True
    
    def laser_read_tolerance(self):
        """ Queries the laser tolerance criteria
            Returns tuple of (tolerance, time_window) """
        response = self.write_command("LASER:TOLERANCE?")
        parts = response.split(',')
        tolerance = float(parts[0])
        time_window = float(parts[1].split('\r')[0])
        return (tolerance, time_window)
    
    def laser_set_tolerance(self, tolerance, time_window):
        """ Sets the laser tolerance criteria
            Parameters:
            -----------
            tolerance : float
                Tolerance value (units depend on mode)
            time_window : float
                Time window in seconds (0.1 to 50 seconds) """
        print("Previous laser tolerances: " + str(self.laser_read_tolerance()))
        self.write_command("LASER:TOLERANCE " + str(tolerance) + ", " + str(time_window))
        sleep(0.1)
        print("New laser tolerances: " + str(self.laser_read_tolerance()))
        return
    
    def laser_read_temperature(self):
        """ Queries the laser temperature
            Returns a float value in Celsius """
        response = self.write_command("LASER:T?")
        return float(response.split('\r')[0])
    
    def laser_read_temperature_high_limit(self):
        """ Queries the laser temperature high limit
            Returns a float value in Celsius """
        response = self.write_command("LASER:LIMIT:THIGH?")
        return float(response.split('\r')[0])
    
    def laser_set_temperature_high_limit(self, limit):
        """ Sets the laser temperature high limit
            Parameters:
            -----------
            limit : float
                Temperature high limit in Celsius """
        self.write_command("LASER:LIMIT:THIGH " + str(limit))
        return True
    
    def laser_read_temperature_low_limit(self):
        """ Queries the laser temperature low limit
            Returns a float value in Celsius """
        response = self.write_command("LASER:LIMIT:TLOW?")
        return float(response.split('\r')[0])
    
    def laser_set_temperature_low_limit(self, limit):
        """ Sets the laser temperature low limit
            Parameters:
            -----------
            limit : float
                Temperature low limit in Celsius """
        self.write_command("LASER:LIMIT:TLOW " + str(limit))
        return True
    
    def laser_read_frequency(self):
        """ Queries the laser frequency (for pulsed modes)
            Returns a float value in Hz """
        response = self.write_command("LASER:F?")
        return float(response.split('\r')[0])
    
    def laser_set_frequency(self, frequency):
        """ Sets the laser frequency (for pulsed modes)
            Parameters:
            -----------
            frequency : float
                Frequency in Hz """
        self.write_command("LASER:F " + str(frequency))
        sleep(0.1)
        print("Set laser frequency to: " + str(frequency) + " Hz")
        return
    
    def laser_read_pulse_width(self):
        """ Queries the laser pulse width (for pulsed modes)
            Returns a float value in seconds """
        response = self.write_command("LASER:PW?")
        return float(response.split('\r')[0])
    
    def laser_set_pulse_width(self, pulse_width):
        """ Sets the laser pulse width (for pulsed modes)
            Parameters:
            -----------
            pulse_width : float
                Pulse width in seconds """
        self.write_command("LASER:PW " + str(pulse_width))
        sleep(0.1)
        print("Set laser pulse width to: " + str(pulse_width) + " s")
        return
    
    def laser_read_resistance(self):
        """ Queries the laser resistance
            Returns a float value in Ohms """
        response = self.write_command("LASER:R?")
        return float(response.split('\r')[0])
    
    def laser_read_photodiode_bias(self):
        """ Queries the photodiode bias voltage
            Returns a float value in Volts """
        response = self.write_command("LASER:PDBIAS?")
        return float(response.split('\r')[0])
    
    def laser_set_photodiode_bias(self, bias):
        """ Sets the photodiode bias voltage
            Parameters:
            -----------
            bias : float
                Photodiode bias voltage in Volts """
        self.write_command("LASER:PDBIAS " + str(bias))
        sleep(0.1)
        print("Set photodiode bias to: " + str(bias) + " V")
        return
    
    def laser_read_constants(self):
        """ Queries the laser sensor constants (for temperature/resistance sensors)
            Returns array of floats [A, B, C] """
        response = self.write_command("LASER:CONST?")
        parts = response.split(',')
        return np.array([float(p.split('\r')[0]) for p in parts])
    
    def laser_set_constants(self, A, B, C):
        """ Sets the laser sensor constants
            Parameters:
            -----------
            A, B, C : float
                Sensor constants """
        print("Previous laser constants: " + str(self.laser_read_constants()))
        self.write_command("LASER:CONST " + str(A) + ", " + str(B) + ", " + str(C))
        sleep(0.1)
        print("New laser constants: " + str(self.laser_read_constants()))
        return
    
    def laser_read_range(self):
        """ Queries the laser current range setting
            Returns string value indicating the range """
        response = self.write_command("LASER:RANGE?")
        return response.split('\r')[0].strip()
    
    def laser_set_range(self, range_value):
        """ Sets the laser current range
            Parameters:
            -----------
            range_value : str or int
                Range setting (device-specific) """
        self.write_command("LASER:RANGE " + str(range_value))
        sleep(0.1)
        print("Set laser range to: " + str(range_value))
        return
        
        
