"""
Omnicure LX500 Controller
Handles serial communication with Omnicure UV curing system
Exact implementation matching Tkinter code
"""

import serial
import serial.tools.list_ports
import logging
import time
from typing import Optional
from time import sleep


class OmnicureController:
    """Controller for Omnicure LX500 UV curing system"""
    
    PASSWORD = "1234@"
    
    def __init__(self, simulation_mode: bool = False, port: Optional[str] = None):
        """
        Initialize Omnicure controller
        
        Args:
            simulation_mode: If True, use simulation mode
            port: Serial port (e.g., 'COM3')
        """
        self.simulation_mode = simulation_mode
        self.port = port.strip() if port else None
        self.serial_conn = None
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Cure state
        self.cure_active = False
        self.current_cure = None  # 1 for first cure, 2 for second cure
        self.running = False
        self.timing_running = False
        
        # Device info
        self.device_model = "Omnicure LX500"
        
        if self.port:
            self.logger.info(f"OmnicureController initialized with port: {self.port}, simulation: {simulation_mode}")
        else:
            self.logger.info(f"OmnicureController initialized for auto-detect, simulation: {simulation_mode}")
    
    def connect(self) -> bool:
        """
        Connect to Omnicure device (exact match to Tkinter find_connect logic)
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.connected = True
            self.logger.info("Omnicure controller in simulation mode")
            return True
        
        # Close existing connection if any
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except:
                pass
            self.serial_conn = None
            self.connected = False
        
        ports_to_try = []
        
        # First, try the configured COM port from config file
        if self.port:
            available_ports = [p.device for p in serial.tools.list_ports.comports()]
            for p in available_ports:
                if p.upper() == self.port.upper():
                    ports_to_try.append(p)
                    break
        
        # If configured port not found or not specified, try all ports
        if not ports_to_try:
            ports_to_try = [p.device for p in serial.tools.list_ports.comports()]
        
        # Try each port (exact match to Tkinter find_connect)
        for port in ports_to_try:
            try:
                sp = serial.Serial(port, baudrate=19200, timeout=2, write_timeout=2)
                # Test connection with SDK 'co' command
                sp.reset_input_buffer()
                sp.reset_output_buffer()
                sp.write(b"co\r")
                sp.flush()
                sleep(0.2)
                reply = sp.readline().decode("ascii", errors="ignore").strip()
                if reply.startswith("READY"):
                    self.serial_conn = sp
                    self.connected = True
                    self.port = port
                    # Initialize device
                    self.send_command("cm=0\r", reset_buffer=True)  # Set countdown mode
                    self.logger.info(f"Connected to Omnicure on {port}")
                    return True
                else:
                    sp.close()
            except Exception as e:
                try:
                    if 'sp' in locals() and sp.is_open:
                        sp.close()
                except:
                    pass
                continue
        
        self.connected = False
        return False
    
    def disconnect(self):
        """Disconnect from Omnicure device"""
        if self.serial_conn and self.serial_conn.is_open:
            try:
                # Stop any running cure
                if self.running:
                    self.stop_cure()
                self.serial_conn.close()
            except:
                pass
        self.serial_conn = None
        self.connected = False
        self.logger.info("Omnicure controller disconnected")
    
    def send_command(self, cmd: str, expect_reply: bool = False, reset_buffer: bool = True) -> str:
        """
        Send command to Omnicure device (exact match to Tkinter send method)
        
        Args:
            cmd: Command string (should end with \r)
            expect_reply: If True, wait for and return reply
            reset_buffer: If True, reset input buffer before sending
            
        Returns:
            Reply string if expect_reply is True, empty string otherwise
        """
        if self.simulation_mode:
            return ""
        
        if not self.connected or not self.serial_conn or not self.serial_conn.is_open:
            return ""
        
        try:
            if reset_buffer:
                self.serial_conn.reset_input_buffer()
            self.serial_conn.write(cmd.encode())
            self.serial_conn.flush()
            if expect_reply:
                reply = self.serial_conn.readline().decode("ascii", errors="ignore").strip()
                return reply
            sleep(0.05)  # Exact match to Tkinter: time.sleep(0.05)
        except Exception:
            pass
        return ""
    
    def run_first_cure(self, total_time: float, pulse_pct: float, freq: float, ramp: float,
                      intensity_callback=None, time_callback=None):
        """
        Execute first cure sequence (exact match to Tkinter run_first)
        Called from background thread
        """
        try:
            pulse_time = total_time * (pulse_pct / 100)  # 60 seconds
            cw_time = total_time - pulse_time  # 60 seconds
            blink_time = 1 / (2 * freq)  # 0.25 seconds for freq=2
            time_per_step = pulse_time / 10  # 6 seconds per step
            
            start_time = time.perf_counter()
            self.timing_running = True
            
            pulsed_start = time.perf_counter()
            
            # Step 0: 5% to 10% over 6 seconds (increase 1% every 1.2 seconds)
            if self.running:
                for inc in range(6):  # 5→6→7→8→9→10
                    if not self.running:
                        break
                    intensity = 5 + inc
                    inc_start = time.perf_counter()
                    inc_duration = time_per_step / 5  # 1.2 seconds per increment
                    
                    while (time.perf_counter() - inc_start) < inc_duration and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink ON - use proper SDK format ru=1,0,0,0 for head 1
                        self.send_command(f"ip={intensity:03d},000,000,000\r")
                        sleep(0.05)  # Small delay to ensure intensity is set
                        self.send_command("ru=1,0,0,0\r")
                        # Fix lambda closure issue
                        current_int = intensity
                        if intensity_callback:
                            intensity_callback(current_int)
                        
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink OFF - use proper SDK format ru=0,0,0,0
                        self.send_command("ru=0,0,0,0\r")
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                    
                    if elapsed >= pulse_time:
                        break
            
            # Step 1: Stay at 10% for 6 seconds
            if self.running:
                step_start = time.perf_counter()
                while (time.perf_counter() - step_start) < time_per_step and self.running:
                    elapsed = time.perf_counter() - pulsed_start
                    if elapsed >= pulse_time:
                        break
                    
                    # Blink ON - use proper SDK format ru=1,0,0,0 for head 1
                    self.send_command("ip=010,000,000,000\r")
                    sleep(0.05)  # Small delay to ensure intensity is set
                    self.send_command("ru=1,0,0,0\r")
                    if intensity_callback:
                        intensity_callback(10)
                    
                    blink_start = time.perf_counter()
                    while (time.perf_counter() - blink_start) < blink_time and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        sleep(0.01)
                    
                    if elapsed >= pulse_time:
                        break
                    
                    # Blink OFF - use proper SDK format ru=0,0,0,0
                    self.send_command("ru=0,0,0,0\r")
                    blink_start = time.perf_counter()
                    while (time.perf_counter() - blink_start) < blink_time and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        sleep(0.01)
                    
                    if elapsed >= pulse_time:
                        break
            
            # Steps 2-9: 20%, 30%, 40%, ..., 100% (each for 6 seconds)
            if self.running:
                for step in range(2, 10):
                    if not self.running:
                        break
                    
                    intensity = min(20 + ((step - 2) * ramp), 100)
                    step_start = time.perf_counter()
                    
                    while (time.perf_counter() - step_start) < time_per_step and self.running:
                        elapsed = time.perf_counter() - pulsed_start
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink ON - use proper SDK format ru=1,0,0,0 for head 1
                        self.send_command(f"ip={int(intensity):03d},000,000,000\r")
                        sleep(0.05)  # Small delay to ensure intensity is set
                        self.send_command("ru=1,0,0,0\r")
                        # Fix lambda closure issue
                        current_int = intensity
                        if intensity_callback:
                            intensity_callback(int(current_int))
                        
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                        
                        # Blink OFF - use proper SDK format ru=0,0,0,0
                        self.send_command("ru=0,0,0,0\r")
                        blink_start = time.perf_counter()
                        while (time.perf_counter() - blink_start) < blink_time and self.running:
                            elapsed = time.perf_counter() - pulsed_start
                            if elapsed >= pulse_time:
                                break
                            sleep(0.01)
                        
                        if elapsed >= pulse_time:
                            break
                    
                    if elapsed >= pulse_time:
                        break
            
            # Continuous phase: 100% intensity, no blinking, for remaining time
            # Uses same SDK exposure timer method as second cure - device handles timing internally
            if self.running:
                # Set countdown mode
                self.send_command("cm=0\r")
                sleep(0.1)
                
                # Set intensity for head 1 (index 0) to 100%
                self.send_command("ip=100,000,000,000\r")
                sleep(0.1)
                
                # Set exposure time in 100ms units (remaining continuous time)
                remaining_time_100ms = int(round(cw_time * 10.0))
                if remaining_time_100ms < 1:
                    remaining_time_100ms = 1
                if remaining_time_100ms > 9999:
                    remaining_time_100ms = 9999
                et_cmd = f"et={remaining_time_100ms:04d},0000,0000,0000\r"
                self.send_command(et_cmd)
                sleep(0.1)
                
                # Start exposure on head 1 - device will keep it ON until timer finishes
                # No keep-alive needed - device internal timer handles it
                self.send_command("ru=1,0,0,0\r")
                if intensity_callback:
                    intensity_callback(100)
                
                # Poll exposure counter until it reaches 0 (same as second cure)
                while self.running:
                    elapsed_total = time.perf_counter() - start_time
                    if elapsed_total >= total_time:
                        break
                    
                    if time_callback:
                        time_callback(elapsed_total)
                    
                    # Check exposure counter (ec? returns countdown in 100ms units)
                    reply = self.send_command("ec?\r", expect_reply=True)
                    if reply.startswith("ec="):
                        try:
                            ticks = int(reply.split("=")[1].split(",")[0])
                            if ticks <= 0:
                                break  # Exposure complete - device automatically stops
                        except:
                            pass
                    
                    sleep(0.2)  # Poll every 200ms (same as second cure)
            
            self.finish_cure(1)
        except Exception as e:
            self.logger.error(f"Error in first cure: {e}")
            self.finish_cure(1)
    
    def run_second_cure(self, cure_time: float, intensity: float,
                       time_callback=None):
        """
        Execute second cure sequence (exact match to Tkinter run_second)
        Called from background thread
        """
        try:
            start_time = time.perf_counter()
            self.timing_running = True
            
            # Use SDK exposure timer method - device handles timing internally
            # Set countdown mode
            self.send_command("cm=0\r")
            sleep(0.1)
            
            # Set intensity for head 1 (index 0)
            intensity_str = f"{int(intensity):03}"
            self.send_command(f"ip={intensity_str},000,000,000\r")
            sleep(0.1)
            
            # Set exposure time in 100ms units
            exposure_ticks = int(round(cure_time * 10.0))
            if exposure_ticks < 1:
                exposure_ticks = 1
            if exposure_ticks > 9999:
                exposure_ticks = 9999
            et_cmd = f"et={exposure_ticks:04d},0000,0000,0000\r"
            self.send_command(et_cmd)
            sleep(0.1)
            
            # Start exposure on head 1 - device will keep it ON until timer finishes
            self.send_command("ru=1,0,0,0\r")
            
            # Poll exposure counter until it reaches 0
            while self.running:
                elapsed = time.perf_counter() - start_time
                if elapsed >= cure_time:
                    break
                
                if time_callback:
                    time_callback(elapsed)
                
                # Check exposure counter (ec? returns countdown in 100ms units)
                reply = self.send_command("ec?\r", expect_reply=True)
                if reply.startswith("ec="):
                    try:
                        ticks = int(reply.split("=")[1].split(",")[0])
                        if ticks <= 0:
                            break  # Exposure complete
                    except:
                        pass
                
                sleep(0.2)  # Poll every 200ms
            
            self.finish_cure(2)
        except Exception as e:
            self.logger.error(f"Error in second cure: {e}")
            self.finish_cure(2)
    
    def stop_cure(self):
        """Stop current cure (exact match to Tkinter stop_cure)"""
        if not self.running:
            return
        
        # Send stop commands multiple times - use proper SDK format ru=0,0,0,0
        for _ in range(3):
            self.send_command("ru=0,0,0,0\r", reset_buffer=False)
            sleep(0.02)
            self.send_command("ip=000,000,000,000\r", reset_buffer=False)
            sleep(0.02)
        
        self.running = False
        self.timing_running = False
        self.cure_active = False
        self.current_cure = None
    
    def finish_cure(self, cure_type: int):
        """Finish cure sequence (exact match to Tkinter finish)"""
        # Send stop commands multiple times to ensure instrument stops
        # Use proper SDK format ru=0,0,0,0
        for _ in range(3):
            self.send_command("ru=0,0,0,0\r", reset_buffer=False)
            sleep(0.02)
            self.send_command("ip=000,000,000,000\r", reset_buffer=False)
            sleep(0.02)
        
        self.running = False
        self.timing_running = False
        self.cure_active = False
        self.current_cure = None
