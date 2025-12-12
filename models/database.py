"""
Database operations for SQL Server
"""

import pyodbc
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import logging


class DatabaseError(Exception):
    """Exception raised for database-related errors"""
    pass


class DatabaseManager:
    """Manages SQL Server database operations"""
    
    def __init__(self, server: str = "451-srv-ipssql1\\ipssqlsrv", database: str = "IPSMES"):
        """
        Initialize database manager
        
        Args:
            server: SQL Server name
            database: Database name
        """
        self.server = server
        self.database = database
        self.connection_string = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"Trusted_Connection=yes;"
        )
        self.conn: Optional[pyodbc.Connection] = None
        self.logger = logging.getLogger(__name__)
    
    def connect(self) -> bool:
        """
        Connect to database
        
        Returns:
            True if successful, False otherwise
        """
        try:
            self.conn = pyodbc.connect(self.connection_string, timeout=10)
            self.logger.info(f"Connected to database: {self.server}/{self.database}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to connect to database: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from database"""
        if self.conn:
            self.conn.close()
            self.conn = None
            self.logger.info("Disconnected from database")
    
    def is_connected(self) -> bool:
        """Check if connected to database"""
        return self.conn is not None
    
    def create_test_record(self, metadata: Dict[str, Any], recipe=None) -> Optional[int]:
        """
        Create a new test record in the database
        
        Args:
            metadata: Dictionary with operator_name, laser_sn, pn, vbg_sn, vbg_efficiency
            recipe: Recipe object to save with test (optional)
        
        Returns:
            Test ID if successful, None otherwise
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            # Check if Tests table exists, create if not
            self._ensure_tables_exist()
            
            sql = """
                INSERT INTO Tests (OperatorName, StationName, LaserSN, PN, VBGSN, VBGEfficiency, 
                                  VBGStartTime, StabilityTestStartTime, StartTime, Status)
                OUTPUT INSERTED.TestID
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            # Get timestamps from metadata
            vbg_start_time = metadata.get('vbg_start_time')
            stability_test_start_time = metadata.get('stability_test_start_time')
            
            cursor.execute(sql, (
                metadata.get('operator_name', ''),
                metadata.get('station_name', ''),
                metadata.get('laser_sn', ''),
                metadata.get('pn', ''),
                metadata.get('vbg_sn', ''),
                metadata.get('vbg_efficiency', 0.0),
                vbg_start_time if isinstance(vbg_start_time, datetime) else None,
                stability_test_start_time if isinstance(stability_test_start_time, datetime) else None,
                datetime.now(),  # StartTime (test execution start)
                'RUNNING'
            ))
            
            test_id = cursor.fetchone()[0]
            
            # Save recipe if provided
            if recipe:
                try:
                    self.save_recipe(test_id, recipe)
                    self.logger.info(f"Recipe '{recipe.recipe_name}' saved for test {test_id}")
                except Exception as e:
                    self.logger.error(f"Failed to save recipe for test {test_id}: {e}")
                    # Don't fail the entire test creation if recipe save fails
                    # But log it so user knows
            else:
                self.logger.warning(f"No recipe provided for test {test_id} - recipe will not be saved")
            
            self.conn.commit()
            self.logger.info(f"Created test record with ID: {test_id}")
            return test_id
            
        except Exception as e:
            self.logger.error(f"Error creating test record: {e}")
            if self.conn:
                self.conn.rollback()
            raise DatabaseError(f"Failed to create test record: {e}")
    
    def save_recipe(self, test_id: int, recipe) -> bool:
        """
        Save recipe used for a test
        
        Args:
            test_id: Test ID
            recipe: Recipe object
        
        Returns:
            True if successful
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            sql = """
                INSERT INTO Recipes (TestID, RecipeName, MinTemp, MaxTemp, TempIncrement, WaitTimeMs,
                    SetCurrentMa, InitTemp, CenterWavelength, Span, Sampling, Resolution, Sensitivity, ContinuousScan,
                    FWHM_LL, FWHM_UL, FWHM_Enable,
                    SMSR_LL, SMSR_UL, SMSR_Enable,
                    DeltaWL_LL, DeltaWL_UL, DeltaWL_Enable)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            
            # Get resolution (use resolution field if available, fallback to sampling for backward compatibility)
            resolution = getattr(recipe, 'resolution', recipe.sampling) if hasattr(recipe, 'resolution') else recipe.sampling
            if resolution <= 0:
                resolution = 0.001  # Default resolution
            
            # Get sensitivity (default to MID if not set)
            sensitivity = getattr(recipe, 'sensitivity', 'MID') if hasattr(recipe, 'sensitivity') else 'MID'
            
            cursor.execute(sql, (
                test_id,
                recipe.recipe_name,
                recipe.min_temp,
                recipe.max_temp,
                recipe.temp_increment,
                recipe.wait_time_ms,
                recipe.set_current_ma,
                recipe.init_temp,
                recipe.center_wavelength if hasattr(recipe, 'center_wavelength') else 785.0,
                recipe.span,
                recipe.sampling,  # Legacy field - kept for backward compatibility
                resolution,
                sensitivity,
                recipe.continuous_scan,
                recipe.fwhm_lower_limit,
                recipe.fwhm_upper_limit,
                recipe.fwhm_enable,
                recipe.smsr_lower_limit,
                recipe.smsr_upper_limit,
                recipe.smsr_enable,
                recipe.delta_wl_per_deg_c_lower_limit,
                recipe.delta_wl_per_deg_c_upper_limit,
                recipe.delta_wl_per_deg_c_enable
            ))
            
            self.conn.commit()
            self.logger.info(f"Saved recipe for test {test_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error saving recipe: {e}")
            if self.conn:
                self.conn.rollback()
            raise DatabaseError(f"Failed to save recipe: {e}")
    
    def log_measurement(self, test_id: int, temperature: float, fwhm: float,
                       smsr: Optional[float] = None, peak_wavelength: Optional[float] = None) -> bool:
        """
        Log a measurement to the database
        
        Args:
            test_id: Test ID
            temperature: Temperature in Celsius
            fwhm: FWHM in nm
            smsr: SMSR in dB (optional)
            peak_wavelength: Peak wavelength in nm (optional)
        
        Returns:
            True if successful
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            sql = """
                INSERT INTO Measurements (TestID, Temperature, FWHM, SMSR, PeakWavelength, Timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """
            
            cursor.execute(sql, (
                test_id,
                temperature,
                fwhm,
                smsr,
                peak_wavelength,
                datetime.now()
            ))
            
            self.conn.commit()
            return True
            
        except Exception as e:
            self.logger.error(f"Error logging measurement: {e}")
            if self.conn:
                self.conn.rollback()
            raise DatabaseError(f"Failed to log measurement: {e}")
    
    def update_test_status(self, test_id: int, status: str, pass_fail: Optional[bool] = None) -> bool:
        """
        Update test status and pass/fail result
        
        Args:
            test_id: Test ID
            status: Status string (COMPLETED, ABORTED, ERROR)
            pass_fail: Pass/fail result (True/False/None)
        
        Returns:
            True if successful
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            sql = """
                UPDATE Tests
                SET Status = ?, PassFail = ?, EndTime = ?
                WHERE TestID = ?
            """
            
            cursor.execute(sql, (
                status,
                pass_fail,
                datetime.now() if status in ['COMPLETED', 'ABORTED', 'ERROR'] else None,
                test_id
            ))
            
            self.conn.commit()
            self.logger.info(f"Updated test {test_id}: status={status}, pass_fail={pass_fail}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error updating test status: {e}")
            if self.conn:
                self.conn.rollback()
            raise DatabaseError(f"Failed to update test status: {e}")
    
    def _ensure_tables_exist(self):
        """Ensure database tables exist, create if they don't"""
        if not self.conn:
            return
        
        try:
            cursor = self.conn.cursor()
            
            # Check if Tests table exists
            cursor.execute("""
                IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND type in (N'U'))
                CREATE TABLE Tests (
                    TestID INT IDENTITY(1,1) PRIMARY KEY,
                    OperatorName NVARCHAR(100),
                    StationName NVARCHAR(100),
                    LaserSN NVARCHAR(100),
                    PN NVARCHAR(100),
                    VBGSN NVARCHAR(100),
                    VBGEfficiency FLOAT,
                    VBGStartTime DATETIME,
                    StabilityTestStartTime DATETIME,
                    StartTime DATETIME,
                    EndTime DATETIME,
                    Status NVARCHAR(50),
                    PassFail BIT
                )
            """)
            
            # Check if Measurements table exists
            cursor.execute("""
                IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Measurements]') AND type in (N'U'))
                CREATE TABLE Measurements (
                    MeasurementID INT IDENTITY(1,1) PRIMARY KEY,
                    TestID INT FOREIGN KEY REFERENCES Tests(TestID),
                    Temperature FLOAT,
                    FWHM FLOAT,
                    SMSR FLOAT,
                    PeakWavelength FLOAT,
                    Timestamp DATETIME
                )
            """)
            
            # Check if Recipes table exists (for storing recipe used in test)
            cursor.execute("""
                IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND type in (N'U'))
                CREATE TABLE Recipes (
                    RecipeID INT IDENTITY(1,1) PRIMARY KEY,
                    TestID INT FOREIGN KEY REFERENCES Tests(TestID),
                    RecipeName NVARCHAR(200),
                    MinTemp FLOAT,
                    MaxTemp FLOAT,
                    TempIncrement FLOAT,
                    WaitTimeMs FLOAT,
                    SetCurrentMa FLOAT,
                    InitTemp FLOAT,
                    CenterWavelength FLOAT,
                    Span FLOAT,
                    Sampling FLOAT,
                    Resolution FLOAT,
                    Sensitivity NVARCHAR(50),
                    ContinuousScan BIT,
                    FWHM_LL FLOAT,
                    FWHM_UL FLOAT,
                    FWHM_Enable BIT,
                    SMSR_LL FLOAT,
                    SMSR_UL FLOAT,
                    SMSR_Enable BIT,
                    DeltaWL_LL FLOAT,
                    DeltaWL_UL FLOAT,
                    DeltaWL_Enable BIT
                )
            """)
            
            # Add new columns to Tests table if table exists but columns don't (for existing databases)
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND name = 'StationName')
                    ALTER TABLE Tests ADD StationName NVARCHAR(100)
                """)
            except Exception as e:
                self.logger.warning(f"Could not add StationName column (may already exist): {e}")
            
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND name = 'VBGStartTime')
                    ALTER TABLE Tests ADD VBGStartTime DATETIME
                """)
            except Exception as e:
                self.logger.warning(f"Could not add VBGStartTime column (may already exist): {e}")
            
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Tests]') AND name = 'StabilityTestStartTime')
                    ALTER TABLE Tests ADD StabilityTestStartTime DATETIME
                """)
            except Exception as e:
                self.logger.warning(f"Could not add StabilityTestStartTime column (may already exist): {e}")
            
            # Add new columns if table exists but columns don't (for existing databases)
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND name = 'CenterWavelength')
                    ALTER TABLE Recipes ADD CenterWavelength FLOAT DEFAULT 785.0
                """)
            except Exception as e:
                self.logger.warning(f"Could not add CenterWavelength column (may already exist): {e}")
            
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND name = 'Resolution')
                    ALTER TABLE Recipes ADD Resolution FLOAT DEFAULT 0.001
                """)
            except Exception as e:
                self.logger.warning(f"Could not add Resolution column (may already exist): {e}")
            
            try:
                cursor.execute("""
                    IF EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND type in (N'U'))
                    AND NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Recipes]') AND name = 'Sensitivity')
                    ALTER TABLE Recipes ADD Sensitivity NVARCHAR(50) DEFAULT 'MID'
                """)
            except Exception as e:
                self.logger.warning(f"Could not add Sensitivity column (may already exist): {e}")
            
            self.conn.commit()
            self.logger.info("Database tables verified/created")
            
        except Exception as e:
            self.logger.warning(f"Could not verify/create tables: {e}")
            # Don't raise - allow application to continue even if table creation fails
            # (tables might already exist or user might not have CREATE permissions)
    
    def search_tests_by_serial_number(self, serial_number: str, search_laser_sn: bool = True, search_vbg_sn: bool = True) -> List[Dict[str, Any]]:
        """
        Search for tests by Laser SN or VBG SN
        
        Args:
            serial_number: Serial number to search for
            search_laser_sn: Search in LaserSN field
            search_vbg_sn: Search in VBGSN field
        
        Returns:
            List of test records (dictionaries) ordered by most recent first
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            conditions = []
            params = []
            
            if search_laser_sn and search_vbg_sn:
                sql = """
                    SELECT TestID, OperatorName, StationName, LaserSN, PN, VBGSN, VBGEfficiency,
                           VBGStartTime, StabilityTestStartTime, StartTime, EndTime, Status, PassFail
                    FROM Tests
                    WHERE LaserSN = ? OR VBGSN = ?
                    ORDER BY StartTime DESC
                """
                params = [serial_number, serial_number]
            elif search_laser_sn:
                sql = """
                    SELECT TestID, OperatorName, StationName, LaserSN, PN, VBGSN, VBGEfficiency,
                           VBGStartTime, StabilityTestStartTime, StartTime, EndTime, Status, PassFail
                    FROM Tests
                    WHERE LaserSN = ?
                    ORDER BY StartTime DESC
                """
                params = [serial_number]
            elif search_vbg_sn:
                sql = """
                    SELECT TestID, OperatorName, StationName, LaserSN, PN, VBGSN, VBGEfficiency,
                           VBGStartTime, StabilityTestStartTime, StartTime, EndTime, Status, PassFail
                    FROM Tests
                    WHERE VBGSN = ?
                    ORDER BY StartTime DESC
                """
                params = [serial_number]
            else:
                return []
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            # Convert to list of dictionaries
            tests = []
            for row in rows:
                test = {
                    'test_id': row[0],
                    'operator_name': row[1] or '',
                    'station_name': row[2] or '',
                    'laser_sn': row[3] or '',
                    'pn': row[4] or '',
                    'vbg_sn': row[5] or '',
                    'vbg_efficiency': row[6] if row[6] is not None else 0.0,
                    'vbg_start_time': row[7],
                    'stability_test_start_time': row[8],
                    'start_time': row[9],
                    'end_time': row[10],
                    'status': row[11] or '',
                    'pass_fail': bool(row[12]) if row[12] is not None else None
                }
                tests.append(test)
            
            return tests
            
        except Exception as e:
            self.logger.error(f"Error searching tests by serial number: {e}")
            raise DatabaseError(f"Failed to search tests: {e}")
    
    def get_measurements_for_test(self, test_id: int) -> List[Dict[str, Any]]:
        """
        Get all measurements for a specific test
        
        Args:
            test_id: Test ID
        
        Returns:
            List of measurement records (dictionaries) ordered by timestamp
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            sql = """
                SELECT Temperature, FWHM, SMSR, PeakWavelength, Timestamp
                FROM Measurements
                WHERE TestID = ?
                ORDER BY Timestamp ASC
            """
            
            cursor.execute(sql, (test_id,))
            rows = cursor.fetchall()
            
            # Convert to list of dictionaries
            measurements = []
            for row in rows:
                measurement = {
                    'temperature': row[0],
                    'fwhm': row[1],
                    'smsr': row[2] if row[2] is not None else None,
                    'peak_wavelength': row[3] if row[3] is not None else None,
                    'timestamp': row[4]
                }
                measurements.append(measurement)
            
            return measurements
            
        except Exception as e:
            self.logger.error(f"Error getting measurements for test {test_id}: {e}")
            raise DatabaseError(f"Failed to get measurements: {e}")
    
    def get_laser_serial_numbers(self) -> List[Dict[str, Any]]:
        """
        Get Laser Serial Numbers and Part Numbers from v_GeneratedPN view
        
        Returns:
            List of dictionaries with 'laser_sn' and 'partnumber' keys
        """
        if not self.conn:
            raise DatabaseError("Not connected to database")
        
        try:
            cursor = self.conn.cursor()
            
            sql = """
                SELECT [IPS Laser Serial #] as LaserSN,
                       COALESCE([IPS Part Number], [TestPN]) as partnumber
                FROM [IPSMES].[dbo].[v_GeneratedPN]
                ORDER BY [IPS Laser Serial #]
            """
            
            cursor.execute(sql)
            rows = cursor.fetchall()
            
            # Convert to list of dictionaries
            results = []
            for row in rows:
                result = {
                    'laser_sn': row[0] if row[0] else '',
                    'partnumber': row[1] if row[1] else ''
                }
                results.append(result)
            
            return results
            
        except Exception as e:
            self.logger.error(f"Error getting laser serial numbers: {e}")
            raise DatabaseError(f"Failed to get laser serial numbers: {e}")

