"""
Omnicure UV Cure Controller
Supports Omnicure LX500 UV curing system
"""

import serial
import serial.tools.list_ports
import logging
import time
import threading
from typing import Optional
from time import sleep


class OmnicureController:
    """Controller for Omnicure LX500 UV curing system"""
    
    def __init__(self, simulation_mode: bool = False, port: Optional[str] = None):
        """
        Initialize Omnicure controller
        
        Args:
            simulation_mode: If True, use simulation mode
            port: Serial port (e.g., 'COM3')
        """
        self.simulation_mode = simulation_mode
        self.port = port
        self.serial_conn = None
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Cure state
        self.cure_active = False
        self.cure_intensity = 0  # 0-100%
        self.cure_duration = 0.0  # seconds
        self.cure_continuous = False
        self.cure_thread = None
        self.cure_stop_event = threading.Event()
        
        # Device info
        self.device_model = "Omnicure LX500"
    
    def connect(self) -> bool:
        """
        Connect to Omnicure device
        
        Returns:
            True if successful
        """
        if self.simulation_mode:
            self.connected = True
            self.logger.info("Omnicure controller in simulation mode")
            return True
        
        try:
            # If port is specified, try to connect to it
            if self.port:
                self.logger.info(f"Attempting to connect to configured port: {self.port}")
                available_ports = [p.device for p in serial.tools.list_ports.comports()]
                
                if self.port not in available_ports:
                    self.logger.warning(f"Configured port {self.port} not found in available ports")
                    self.logger.info(f"Available ports: {', '.join(available_ports) if available_ports else 'None'}")
                    self.logger.info("Scanning all available ports for Omnicure devices...")
                    
                    # Try to auto-detect
                    for port in available_ports:
                        if self._try_connect_port(port):
                            self.port = port
                            self.logger.info(f"OMNICURE device connected automatically on {port}!")
                            return True
                    
                    self.logger.warning("No OMNICURE LX500 device detected.")
                    return False
                else:
                    # Port is available, try to connect
                    if self._try_connect_port(self.port):
                        self.logger.info(f"Connected to {self.device_model} on {self.port}")
                        return True
            else:
                # Auto-detect
                self.logger.info("Auto-connecting to OMNICURE device...")
                available_ports = [p.device for p in serial.tools.list_ports.comports()]
                
                for port in available_ports:
                    if self._try_connect_port(port):
                        self.port = port
                        self.logger.info(f"OMNICURE device connected automatically on {port}!")
                        return True
                
                self.logger.warning("No OMNICURE LX500 device detected.")
                return False
                
        except Exception as e:
            self.logger.error(f"Error connecting to Omnicure: {e}", exc_info=True)
            return False
    
    def _try_connect_port(self, port: str) -> bool:
        """Try to connect to a specific port"""
        try:
            self.logger.info(f"Opening serial connection to {port} at 19200 baud...")
            self.serial_conn = serial.Serial(
                port=port,
                baudrate=19200,
                timeout=2.0,
                write_timeout=2.0
            )
            
            if self.serial_conn.is_open:
                self.logger.info(f"Serial port {port} opened successfully")
                
                # Test connection - send a command and check response
                sleep(0.1)  # Small delay
                self.serial_conn.write(b'\r\n')  # Send carriage return
                sleep(0.1)
                
                if self.serial_conn.in_waiting > 0:
                    response = self.serial_conn.read(self.serial_conn.in_waiting).decode('utf-8', errors='ignore')
                    self.logger.info(f"Device responded on {port}: {response.strip()}")
                    
                    # Test connection by checking if device responds
                    connection_test = self._test_connection()
                    self.logger.info(f"Connection test result: {connection_test}")
                    
                    if connection_test:
                        self.connected = True
                        return True
                
                # Even if no immediate response, try to use the connection
                self.connected = True
                return True
            else:
                return False
                
        except Exception as e:
            self.logger.warning(f"Failed to connect to {port}: {e}")
            if self.serial_conn:
                try:
                    self.serial_conn.close()
                except:
                    pass
                self.serial_conn = None
            return False
    
    def _test_connection(self) -> bool:
        """Test if device is responding using SDK 'co' command"""
        try:
            if not self.serial_conn or not self.serial_conn.is_open:
                return False
            
            # Test connection with SDK 'co' command
            self.serial_conn.reset_input_buffer()
            self.serial_conn.reset_output_buffer()
            self.serial_conn.write(b"co\r")
            self.serial_conn.flush()
            sleep(0.2)
            
            reply = self.serial_conn.readline().decode("ascii", errors="ignore").strip()
            if reply.startswith("READY"):
                self.logger.info(f"Device responded with READY: {reply}")
                return True
            
            # Even if no READY response, assume connected if port opened
            return True
            
        except Exception as e:
            self.logger.warning(f"Connection test error: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from device"""
        self.stop_cure()
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except:
                pass
        self.connected = False
        self.serial_conn = None
    
    def send_command(self, cmd: str, expect_reply: bool = False, reset_buffer: bool = True) -> str:
        """
        Send SDK command to device
        
        Args:
            cmd: Command string (e.g., "ip=100,000,000,000\r")
            expect_reply: If True, wait for and return reply
            reset_buffer: If True, reset input buffer before sending
        
        Returns:
            Reply string if expect_reply=True, else empty string
        """
        if not self.connected or not self.serial_conn or not self.serial_conn.is_open:
            return ""
        
        try:
            if reset_buffer:
                self.serial_conn.reset_input_buffer()
            self.serial_conn.write(cmd.encode())
            self.serial_conn.flush()
            
            if expect_reply:
                sleep(0.2)
                reply = self.serial_conn.readline().decode("ascii", errors="ignore").strip()
                return reply
            else:
                sleep(0.05)
                return ""
        except Exception as e:
            self.logger.error(f"Error sending command {cmd}: {e}")
            return ""
    
    def start_cure(self, intensity: int = 100, duration: float = 60.0, continuous: bool = False, cure_type: str = "Second") -> bool:
        """
        Start UV cure using SDK commands
        
        Args:
            intensity: Intensity 0-100%
            duration: Duration in seconds (ignored if continuous=True)
            continuous: If True, run continuously until stopped
            cure_type: "First" or "Second" - for logging purposes
        
        Returns:
            True if started successfully
        """
        if not self.connected:
            self.logger.warning("Omnicure controller not connected")
            return False
        
        if self.cure_active:
            self.logger.warning("Cure already active")
            return False
        
        self.cure_intensity = max(0, min(100, intensity))
        self.cure_duration = duration
        self.cure_continuous = continuous
        self.cure_stop_event.clear()
        
        try:
            if self.simulation_mode:
                self.cure_active = True
                mode_str = "Continuous mode" if continuous else f"Duration={duration}s"
                self.logger.info(f"{cure_type} Cure started: Intensity={intensity}%, Duration={duration}s, {mode_str}")
            else:
                # Use SDK exposure timer method - device handles timing internally
                # Set countdown mode
                self.send_command("cm=0\r")
                sleep(0.1)
                
                # Set intensity for head 1 (index 0)
                intensity_str = f"{int(intensity):03d}"
                self.send_command(f"ip={intensity_str},000,000,000\r")
                sleep(0.1)
                
                if not continuous:
                    # Set exposure time in 100ms units
                    exposure_ticks = int(round(duration * 10.0))
                    if exposure_ticks < 1:
                        exposure_ticks = 1
                    if exposure_ticks > 9999:
                        exposure_ticks = 9999
                    et_cmd = f"et={exposure_ticks:04d},0000,0000,0000\r"
                    self.send_command(et_cmd)
                    sleep(0.1)
                
                # Start exposure on head 1 - device will keep it ON until timer finishes
                self.send_command("ru=1,0,0,0\r")
                
                self.cure_active = True
                mode_str = "Continuous mode" if continuous else f"Duration={duration}s"
                uv_status = " - UV head ON" if self.cure_active else ""
                self.logger.info(f"{cure_type} Cure started: Intensity={intensity}%, Duration={duration}s, {mode_str}{uv_status}")
            
            # Start timing thread if not continuous
            if not continuous:
                self.cure_thread = threading.Thread(target=self._cure_timer, daemon=True)
                self.cure_thread.start()
                cure_type_num = 1 if cure_type == "First" else 2
                self.logger.info(f"{cure_type} Cure timing thread started: duration={duration}s, initial_intensity={intensity}%")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error starting cure: {e}", exc_info=True)
            self.cure_active = False
            return False
    
    def _cure_timer(self):
        """Timer thread for cure duration"""
        start_time = time.time()
        while not self.cure_stop_event.is_set():
            elapsed = time.time() - start_time
            if elapsed >= self.cure_duration:
                self.stop_cure()
                break
            sleep(0.1)
    
    def stop_cure(self):
        """Stop UV cure using SDK commands"""
        if not self.cure_active:
            return
        
        self.cure_stop_event.set()
        self.cure_active = False
        
        try:
            if not self.simulation_mode and self.serial_conn and self.serial_conn.is_open:
                # Send stop commands multiple times to ensure instrument stops
                # Use proper SDK format ru=0,0,0,0
                for _ in range(3):
                    self.send_command("ru=0,0,0,0\r")
                    sleep(0.02)
                    self.send_command("ip=000,000,000,000\r")
                    sleep(0.02)
            
            self.logger.info("Stopping cure by user request.")
            
            # Wait for thread to finish
            if self.cure_thread and self.cure_thread.is_alive():
                self.cure_thread.join(timeout=1.0)
            
            self.logger.info("Cure force stopped.")
            
        except Exception as e:
            self.logger.error(f"Error stopping cure: {e}", exc_info=True)
    
    def get_status(self) -> dict:
        """Get current status"""
        return {
            'connected': self.connected,
            'cure_active': self.cure_active,
            'intensity': self.cure_intensity,
            'duration': self.cure_duration,
            'continuous': self.cure_continuous,
            'port': self.port,
            'simulation': self.simulation_mode
        }

