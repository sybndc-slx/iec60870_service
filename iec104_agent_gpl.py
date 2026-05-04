"""
IEC-104 (TCP/IP) Protocol Agent
================================

IEC 60870-5-104: TCP/IP SCADA protocol

This agent handles TCP-specific communication for IEC-104 devices.
Shares ASDU parsing logic with IEC-101 via iec_common.py.

Transport: TCP/IP (port 2404)
Link Layer: None (application layer only)
Protocol: Client/Server with APCI flow control

Key Features:
- TCP socket connection
- STARTDT/STOPDT commands (data transfer control)
- APCI flow control (k, w parameters)
- Testframe/Heartbeat (t3 timeout)
- Automatic reconnection

Author: UXPilot DevOps Team
Version: 2.0.0 (Split from unified IEC 60870 agent)
"""

import threading
import time
import logging
from typing import Dict, Optional, Any, Callable, Tuple
from datetime import datetime

# Import shared IEC protocol logic (local to iec60870_service)
from iec_common import (
    IECProtocolBase,
    M_SP_NA_1, M_DP_NA_1, M_ME_NB_1, M_ME_NC_1, M_IT_NA_1,
    C_IC_NA_1, COT_ACTIVATION, COT_INTERROGATED_BY_STATION
)

# Stub debug functions (used by GPL agent)
def debug_print(msg, component=None):
    logging.debug(f"[{component}] {msg}" if component else msg)
def debug_error(msg, component=None):
    logging.error(f"[{component}] {msg}" if component else msg)
def debug_warning(msg, component=None ):
    logging.warning(f"[{component}] {msg}" if component else msg)
def debug_info(msg, component=None):
    logging.info(f"[{component}] {msg}" if component else msg)

# IEC 60870-5 library: lib60870 via ctypes bindings (local to iec60870_service)
try:
    import lib60870_wrapper as lib60870
    LIB60870_AVAILABLE = True
    logging.info("✅ lib60870 loaded for IEC-104")
except ImportError as e:
    logging.warning(f"⚠️ lib60870 not available for IEC-104: {e}")
    LIB60870_AVAILABLE = False

logger = logging.getLogger(__name__)


class IEC104Agent(IECProtocolBase):
    """
    IEC-104 TCP/IP Agent
    
    Handles TCP-specific communication for IEC 60870-5-104 protocol.
    Inherits ASDU parsing from IECProtocolBase.
    
    Thread Safety:
    - self.connection_lock: Protects connect/disconnect operations
    - self.data_lock: Protects received_data dictionary
    - Callbacks execute in library thread context
    """
    
    def __init__(self):
        """Initialize IEC-104 agent"""
        super().__init__()
        
        self.connections: Dict[str, Any] = {}  # device_id -> connection object
        self.connection_lock = threading.Lock()
        self.data_lock = threading.Lock()
        
        # Data cache: {device_id: {ioa: {value, quality, timestamp, cot, type_id}}}
        self.received_data: Dict[str, Dict[int, Dict[str, Any]]] = {}
        
        # Connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Data callbacks
        self.data_callbacks: Dict[str, Callable] = {}
        
        # ⭐ CRITICAL: Store callbacks to prevent garbage collection
        self.asdu_callbacks: Dict[str, Any] = {}
        self.connection_callbacks: Dict[str, Any] = {}
        
        logger.info("🔌 IEC-104 TCP/IP Agent initialized")
        
        if not LIB60870_AVAILABLE:
            logger.error("❌ lib60870 not available - IEC-104 features disabled")
    
    def connect(self, device_id: str, config: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Establish TCP connection to IEC-104 device
        
        Args:
            device_id: Unique device identifier
            config: Configuration dict with keys:
                - host: IP address or hostname
                - port: TCP port (default 2404)
                - common_address: ASDU common address
                - cot_size: COT size (1 or 2 bytes)
                - ca_size: CA size (1 or 2 bytes)
                - ioa_size: IOA size (1, 2, or 3 bytes)
                - k: Max unacknowledged APDUs (default 12)
                - w: Ack window (default 8)
                - t0_timeout: Connection timeout (default 30)
                - t1_timeout: Send/receive timeout (default 15)
                - t2_timeout: Ack timeout (default 10)
                - t3_timeout: Testframe timeout (default 20)
                
        Returns:
            (success: bool, message: str)
        """
        with self.connection_lock:
            if not LIB60870_AVAILABLE:
                return False, "lib60870 library not available"
            
            if device_id in self.connections:
                return False, f"Device {device_id} already connected"
            
            try:
                # Extract TCP configuration
                host = config.get('host')
                port = config.get('port', 2404)
                
                if not host:
                    return False, "Host IP required for IEC-104"
                
                debug_info(f"🔌 Connecting to IEC-104 device {device_id}:", component="iec60870")
                debug_info(f"   TCP: {host}:{port}", component="iec60870")
                
                # Create APCI parameters
                apci_params = lib60870.CS104_APCIParameters()
                apci_params.k = config.get('k', 12)
                apci_params.w = config.get('w', 8)
                apci_params.t0 = config.get('t0_timeout', 30)
                apci_params.t1 = config.get('t1_timeout', 15)
                apci_params.t2 = config.get('t2_timeout', 10)
                apci_params.t3 = config.get('t3_timeout', 20)
                
                debug_info(f"   APCI: k={apci_params.k}, w={apci_params.w}", component="iec60870")
                debug_info(f"   Timeouts: t0={apci_params.t0}s, t1={apci_params.t1}s, t2={apci_params.t2}s, t3={apci_params.t3}s", component="iec60870")
                
                # Create connection
                connection = lib60870.CS104_Connection_create(
                    host.encode('utf-8'),
                    port
                )
                
                if not connection:
                    return False, f"Failed to create connection to {host}:{port}"
                
                # Set APCI parameters
                lib60870.CS104_Connection_setAPCIParameters(connection, apci_params)
                
                # Set Application Layer parameters
                al_params = lib60870.CS104_AppLayerParameters()
                al_params.sizeOfTypeId = 1
                al_params.sizeOfVSQ = 1
                al_params.sizeOfCOT = config.get('cot_size', 2)
                al_params.originatorAddress = 0
                al_params.sizeOfCA = config.get('ca_size', 2)
                al_params.sizeOfIOA = config.get('ioa_size', 3)
                al_params.maxSizeOfASDU = 253  # Standard maximum ASDU size
                
                lib60870.CS104_Connection_setAppLayerParameters(connection, al_params)
                
                # Register ASDU callback
                asdu_callback = self._create_asdu_callback(device_id)
                lib60870.CS104_Connection_setASDUReceivedHandler(connection, asdu_callback, None)
                self.asdu_callbacks[device_id] = asdu_callback
                
                # Register connection state callback
                conn_callback = self._create_connection_handler(device_id)
                lib60870.CS104_Connection_setConnectionHandler(connection, conn_callback, None)
                self.connection_callbacks[device_id] = conn_callback
                
                # Connect (blocking with timeout)
                debug_info(f"🔌 Establishing TCP connection to {host}:{port}...", component="iec60870")
                connected = lib60870.CS104_Connection_connect(connection)
                
                if not connected:
                    lib60870.CS104_Connection_destroy(connection)
                    return False, f"TCP connection failed to {host}:{port}"
                
                debug_info(f"✅ TCP connection established", component="iec60870")
                
                # Send STARTDT to activate data transfer
                debug_info(f"📡 Sending STARTDT...", component="iec60870")
                lib60870.CS104_Connection_sendStartDT(connection)
                
                # Store connection
                self.connections[device_id] = {
                    'connection': connection,
                    'host': host,
                    'port': port
                }
                
                # Initialize connection metadata
                self.connection_metadata[device_id] = {
                    'connected': True,
                    'connection_time': time.time(),
                    'common_address': config.get('common_address', 1),
                    'cot_size': config.get('cot_size', 2),
                    'ca_size': config.get('ca_size', 2),
                    'ioa_size': config.get('ioa_size', 3),
                    'gi_pending': False,
                    'gi_complete': False,
                    'gi_start_time': 0.0
                }
                
                # Send General Interrogation
                debug_info(f"📡 Sending General Interrogation...", component="iec60870")
                if not self._send_general_interrogation(device_id):
                    logger.warning(f"⚠️ General Interrogation failed for {device_id}")
                
                # ⭐ Send Counter Interrogation for Type 15/37 integrated totals
                # CI retrieves counter values that don't respond to GI
                debug_info(f"📊 Sending Counter Interrogation for Type 15/37 counters...", component="iec60870")
                time.sleep(0.1)  # Brief delay between GI and CI commands
                if not self._send_counter_interrogation(device_id):
                    logger.warning(f"⚠️ Counter Interrogation failed for {device_id}")
                
                return True, f"Connected to {host}:{port}"
                
            except Exception as e:
                logger.error(f"❌ IEC-104 connection error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                if device_id in self.connections:
                    self._cleanup_connection(device_id)
                return False, f"Connection error: {str(e)}"
    
    def disconnect(self, device_id: str) -> Tuple[bool, str]:
        """Disconnect from IEC-104 device"""
        with self.connection_lock:
            if device_id not in self.connections:
                return False, f"Device {device_id} not connected"
            
            try:
                conn_obj = self.connections[device_id]
                connection = conn_obj['connection']
                
                # Send STOPDT to stop data transfer
                lib60870.CS104_Connection_sendStopDT(connection)
                
                # Close connection
                lib60870.CS104_Connection_close(connection)
                
                # Destroy connection
                lib60870.CS104_Connection_destroy(connection)
                
                # Cleanup
                host = conn_obj.get('host', 'unknown')
                port = conn_obj.get('port', 2404)
                
                del self.connections[device_id]
                if device_id in self.connection_metadata:
                    del self.connection_metadata[device_id]
                if device_id in self.data_callbacks:
                    del self.data_callbacks[device_id]
                if device_id in self.asdu_callbacks:
                    del self.asdu_callbacks[device_id]
                if device_id in self.connection_callbacks:
                    del self.connection_callbacks[device_id]
                
                logger.info(f"Disconnected {device_id} (on {host}:{port})")
                return True, f"Disconnected from {device_id}"
                
            except Exception as e:
                logger.error(f"❌ Disconnect error: {e}")
                return False, f"Disconnect error: {str(e)}"
    
    def poll_device(self, device_id: str) -> Dict[int, Dict[str, Any]]:
        """
        Get latest data for device
        
        Returns:
            Dict mapping IOA -> {value, quality, timestamp, cot, type_id}
        """
        with self.data_lock:
            return self.received_data.get(device_id, {}).copy()
    
    def register_data_callback(self, device_id: str, callback: Callable):
        """Register callback for data updates"""
        self.data_callbacks[device_id] = callback
    
    def clear_device_data(self, device_id: str) -> None:
        """Clear cached data for a device (call on disconnect to remove stale values)"""
        with self.data_lock:
            if device_id in self.received_data:
                del self.received_data[device_id]
                logger.info(f"🧹 [IEC-104] Cleared cached data for device {device_id}")
    
    def is_connected(self, device_id: str) -> bool:
        """Check if device is currently connected"""
        return device_id in self.connections
    
    def _create_asdu_callback(self, device_id: str) -> Callable:
        """Create ASDU received callback"""
        def asdu_callback(parameter, address, asdu):
            try:
                self._handle_asdu(device_id, asdu)
                return True
            except Exception as e:
                logger.error(f"❌ ASDU callback error: {e}")
                return True
        
        return lib60870.CS101_ASDUReceivedHandler(asdu_callback)
    
    def _create_connection_handler(self, device_id: str) -> Callable:
        """Create connection state change callback"""
        def connection_handler(parameter, connection, event):
            try:
                event_names = {
                    0: "OPENED",
                    1: "CLOSED",
                    2: "STARTDT_CON_RECEIVED",
                    3: "STOPDT_CON_RECEIVED",
                    4: "FAILED"
                }
                event_name = event_names.get(event, f"UNKNOWN_{event}")
                
                debug_info(f"🔗 Connection event for {device_id}: {event_name}", component="iec60870")
                
                if device_id in self.connection_metadata:
                    if event == 0:  # OPENED
                        self.connection_metadata[device_id]['connected'] = True
                    elif event == 1 or event == 4:  # CLOSED or FAILED
                        self.connection_metadata[device_id]['connected'] = False
                        logger.warning(f"⚠️ Connection closed for {device_id} - clearing cached data")
                        
                        # Clear cached data immediately
                        with self.data_lock:
                            if device_id in self.received_data:
                                del self.received_data[device_id]
                                debug_info(f"🧹 [CONNECTION CLOSED] Cleared cached data for {device_id}", component="iec60870")
                    elif event == 2:  # STARTDT_CON_RECEIVED
                        debug_info(f"✅ STARTDT confirmed for {device_id} - data transfer activated", component="iec60870")
                    elif event == 3:  # STOPDT_CON_RECEIVED
                        debug_info(f"⏸️ STOPDT confirmed for {device_id} - data transfer stopped", component="iec60870")
            except Exception as e:
                logger.error(f"❌ Connection handler error: {e}")
        
        return lib60870.CS104_ConnectionHandler(connection_handler)
    
    def _send_general_interrogation(self, device_id: str) -> bool:
        """Send General Interrogation command"""
        try:
            conn_obj = self.connections.get(device_id)
            if not conn_obj:
                return False
            
            connection = conn_obj['connection']
            metadata = self.connection_metadata.get(device_id, {})
            ca = metadata.get('common_address', 1)
            
            debug_info(f"📡 Sending General Interrogation: CA={ca}, QOI=20", component="iec60870")
            
            # Send GI command
            lib60870.CS104_Connection_sendInterrogationCommand(
                connection,
                lib60870.COT_ACTIVATION,
                ca,
                20  # QOI = 20 (station interrogation)
            )
            
            # Mark GI as pending
            if device_id in self.connection_metadata:
                self.connection_metadata[device_id]['gi_pending'] = True
                self.connection_metadata[device_id]['gi_start_time'] = time.time()
            
            debug_info(f"✅ General Interrogation sent to {device_id}", component="iec60870")
            return True
            
        except Exception as e:
            logger.error(f"❌ GI command error: {e}")
            return False
    
    def _send_counter_interrogation(self, device_id: str) -> bool:
        """
        Send Counter Interrogation command for Type 15/37 integrated totals
        
        This command requests the RTU to send current counter values for all
        configured Type 15 (M_IT_NA_1) and Type 37 (M_IT_TB_1) data points.
        
        According to IEC 60870-5-104 specification:
        - QCC (Qualifier of Counter Interrogation Command) = 5 (Request counter group 1)
        - COT = 6 (Activation)
        - Response COT = 37 (Requested by counter interrogation)
        
        Args:
            device_id: Unique device identifier
            
        Returns:
            bool: True if command sent successfully, False otherwise
        """
        try:
            conn_obj = self.connections.get(device_id)
            if not conn_obj:
                logger.warning(f"⚠️ Cannot send Counter Interrogation - device {device_id} not connected")
                return False
            
            connection = conn_obj['connection']
            metadata = self.connection_metadata.get(device_id, {})
            ca = metadata.get('common_address', 1)
            
            # QCC (Qualifier of Counter Interrogation Command)
            # 5 = Request counter group 1 (standard for all counters)
            qcc = 5
            
            debug_info(f"📊 Sending Counter Interrogation: CA={ca}, QCC={qcc}", component="iec60870")
            
            # Send Counter Interrogation command
            success = lib60870.CS104_Connection_sendCounterInterrogationCommand(
                connection,
                lib60870.COT_ACTIVATION,  # COT = 6
                ca,
                qcc
            )
            
            if success:
                debug_info(f"✅ Counter Interrogation sent to {device_id} (for Type 15/37 counters)", component="iec60870")
            else:
                logger.error(f"❌ Failed to send Counter Interrogation to {device_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"❌ Counter Interrogation command error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def _handle_asdu(self, device_id: str, asdu):
        """Handle received ASDU"""
        try:
            type_id = lib60870.CS101_ASDU_getTypeID(asdu)
            cot = lib60870.CS101_ASDU_getCOT(asdu)
            ca = lib60870.CS101_ASDU_getCA(asdu)
            num_elements = lib60870.CS101_ASDU_getNumberOfElements(asdu)
            
            debug_info(f"📋 ASDU: Type={type_id}, COT={cot}, CA={ca}, Elements={num_elements}", component="iec60870")
            
            # Check if this is GI termination (COT=10)
            if cot == 10:  # COT_ACTTERM - GI termination
                debug_info(f"✅ GI termination received for {device_id}", component="iec60870")
                if device_id in self.connection_metadata:
                    self.connection_metadata[device_id]['gi_complete'] = True
                    self.connection_metadata[device_id]['gi_pending'] = False
            
            # Get configured IOAs for this device to filter output
            configured_ioas = set()
            try:
                from database import get_iec104_items
                conn_obj = self.connections.get(device_id)
                if conn_obj and 'device_db_id' in conn_obj:
                    device_db_id = conn_obj['device_db_id']
                    configured_items = get_iec104_items(device_db_id)
                    configured_ioas = {item['ioa'] for item in configured_items}
            except Exception as e:
                debug_warning(f"⚠️ Could not fetch configured IOAs for {device_id}: {e}", component="iec60870")
            
            # Parse information objects
            for i in range(num_elements):
                io = lib60870.CS101_ASDU_getElement(asdu, i)
                if not io:
                    continue
                
                ioa = lib60870.InformationObject_getObjectAddress(io)
                
                # Parse using shared logic from IECProtocolBase
                parsed_data = self.parse_information_object(type_id, io, lib60870)
                
                if parsed_data:
                    # Store in data cache
                    with self.data_lock:
                        if device_id not in self.received_data:
                            self.received_data[device_id] = {}
                        
                        self.received_data[device_id][ioa] = {
                            'value': parsed_data['value'],
                            'quality': parsed_data['quality'],
                            'quality_flags': parsed_data['quality_flags'],
                            'quality_byte': parsed_data.get('quality_byte', 0),
                            'timestamp': datetime.now().isoformat(),
                            'cot': cot,
                            'type_id': type_id
                        }
                    
                    # Only log IOAs that are in configured list (clean INFO logging)
                    if ioa in configured_ioas:
                        # Format value: strings in quotes, numbers plain
                        value_str = f"'{parsed_data['value']}'" if isinstance(parsed_data['value'], str) else str(parsed_data['value'])
                        logger.info(f"[{device_id}] Type {type_id} - {ioa} - {value_str}")
                    
                    # Call data callback if registered
                    if device_id in self.data_callbacks:
                        try:
                            self.data_callbacks[device_id](ioa, parsed_data)
                        except Exception as e:
                            logger.error(f"❌ Data callback error: {e}")
        
        except Exception as e:
            logger.error(f"❌ ASDU handling error: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def _cleanup_connection(self, device_id: str):
        """Clean up connection resources"""
        try:
            conn_obj = self.connections.get(device_id)
            if conn_obj and 'connection' in conn_obj:
                connection = conn_obj['connection']
                lib60870.CS104_Connection_close(connection)
                lib60870.CS104_Connection_destroy(connection)
                del self.connections[device_id]
            
            # Cleanup metadata and callbacks
            if device_id in self.connection_metadata:
                del self.connection_metadata[device_id]
            if device_id in self.data_callbacks:
                del self.data_callbacks[device_id]
            if device_id in self.asdu_callbacks:
                del self.asdu_callbacks[device_id]
            if device_id in self.connection_callbacks:
                del self.connection_callbacks[device_id]
            
            # CRITICAL: Clear cached data to prevent stale values showing after disconnect
            with self.data_lock:
                if device_id in self.received_data:
                    del self.received_data[device_id]
                    logger.info(f"🧹 [IEC-104] Cleared cached received_data for {device_id}")
            
            logger.info(f"🧹 Cleaned up connection for {device_id}")
            
        except Exception as e:
            logger.error(f"❌ Cleanup error: {e}")
