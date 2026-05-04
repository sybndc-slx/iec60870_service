"""
IEC-101 (Serial) Protocol Agent
================================

IEC 60870-5-101: Serial SCADA protocol (RS-232/RS-485)

This agent handles serial-specific communication for IEC-101 devices.
Shares ASDU parsing logic with IEC-104 via iec_common.py.

Transport: Serial (COM ports)
Link Layer: Balanced or Unbalanced mode
Protocol: Master/Slave with Class 1/2 polling

Key Features:
- Serial port configuration (baud, parity, stop bits)
- Link layer state machine (RESET_LINK → REQUEST_LINK_STATUS → AVAILABLE)
- Manual polling via CS101_Master_run() (10ms interval)
- General Interrogation with Class 2 polling
- FreyrSCADA compatibility (CA=0 for GI)

Author: UXPilot DevOps Team
Version: 2.0.0 (Split from unified IEC 60870 agent)
"""

import threading
import time
import logging
import ctypes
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
def debug_warning(msg, component=None):
    logging.warning(f"[{component}] {msg}" if component else msg)
def debug_info(msg, component=None):
    logging.info(f"[{component}] {msg}" if component else msg)

# IEC 60870-5 library: lib60870 via ctypes bindings (local to iec60870_service)
try:
    import lib60870_wrapper as lib60870
    LIB60870_AVAILABLE = True
    logging.info("✅ lib60870 loaded for IEC-101")
except ImportError as e:
    logging.warning(f"⚠️ lib60870 not available for IEC-101: {e}")
    LIB60870_AVAILABLE = False

logger = logging.getLogger(__name__)


class IEC101Agent(IECProtocolBase):
    """
    IEC-101 Serial Agent
    
    Handles serial-specific communication for IEC 60870-5-101 protocol.
    Inherits ASDU parsing from IECProtocolBase.
    
    Thread Safety:
    - self.connection_lock: Protects connect/disconnect operations
    - self.data_lock: Protects received_data dictionary
    - Callbacks execute in library thread context
    """
    
    def __init__(self):
        """Initialize IEC-101 agent
        
        ⭐ MULTI-DEVICE PORT SHARING (Modbus RTU Pattern):
        - port_masters: One CS101_Master per serial port (shared resource)
        - device_contexts: Per-device configuration (link_address differentiator)
        - Sequential polling enforced by device_monitor (iec101_workers = 1)
        """
        super().__init__()
        
        # ⭐ NEW: Shared masters per port (like Modbus RTU master-per-port)
        self.port_masters: Dict[str, Dict[str, Any]] = {}  # serial_port -> {master, serial_port_obj, devices: [device_ids]}
        
        # ⭐ NEW: Device-specific contexts (like Modbus RTU device configs)
        self.device_contexts: Dict[str, Dict[str, Any]] = {}  # device_id -> {serial_port, link_address, device_db_id, ...}
        
        # DEPRECATED: Old per-device connections (kept for backward compatibility during transition)
        # Will be removed after all deprecated methods are cleaned up
        self.connections: Dict[str, Dict] = {}
        
        self.connection_lock = threading.Lock()
        self.data_lock = threading.Lock()
        
        # Data cache: {device_id: {ioa: {value, quality, timestamp, cot, type_id}}}
        self.received_data: Dict[str, Dict[int, Dict[str, Any]]] = {}
        
        # Connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Data callbacks
        self.data_callbacks: Dict[str, Callable] = {}
        
        # ⭐ CRITICAL: Store callbacks to prevent garbage collection
        # Changed to per-port (since callbacks are per master)
        self.link_state_callbacks: Dict[str, Any] = {}  # serial_port -> callback
        self.asdu_callbacks: Dict[str, Any] = {}        # serial_port -> callback
        self.raw_message_callbacks: Dict[str, Any] = {} # serial_port -> callback
        
        logger.info("🔌 IEC-101 Serial Agent initialized (Multi-device port sharing enabled)")
        
        if not LIB60870_AVAILABLE:
            logger.error("❌ lib60870 not available - IEC-101 features disabled")
    
    def connect(self, device_id: str, config: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Establish connection to IEC-101 device (SHARED MASTER PATTERN)
        
        ⭐ MULTI-DEVICE PORT SHARING (Modbus RTU Pattern):
        - Creates ONE master per serial port (shared resource)
        - Multiple devices differentiated by link_address (like slave_id)
        - Each device registers its link_address with the shared master
        - Sequential polling enforced by device_monitor.py (iec101_workers = 1)
        
        Args:
            device_id: Unique device identifier
            config: Configuration dict with keys:
                - serial_port: COM port (e.g., "COM9")
                - baud_rate: Baud rate (e.g., 9600)
                - parity: Parity ('N', 'E', 'O')
                - stop_bits: Stop bits (1 or 2)
                - link_address: Slave link address (DIFFERENTIATOR - like Modbus slave_id)
                - address_length: Link address length (1 or 2 bytes)
                - link_layer_mode: 'balanced' or 'unbalanced'
                - common_address: ASDU common address
                - cot_size: COT size (1 or 2 bytes)
                - ca_size: CA size (1 or 2 bytes)
                - ioa_size: IOA size (1, 2, or 3 bytes)
                
        Returns:
            (success: bool, message: str)
        """
        with self.connection_lock:
            if not LIB60870_AVAILABLE:
                return False, "lib60870 library not available"
            
            if device_id in self.device_contexts:
                return False, f"Device {device_id} already connected"
            
            try:
                # Extract serial configuration
                serial_port = config.get('serial_port')
                baud_rate = config.get('baud_rate', 9600)
                parity = config.get('parity', 'N')
                stop_bits = config.get('stop_bits', 1)
                link_address = config.get('link_address', 1)
                mode = config.get('link_layer_mode', 'unbalanced')
                
                debug_print(f"🔌 Connecting IEC-101 device {device_id}:", component="iec60870")
                debug_print(f"   Serial: {serial_port} @ {baud_rate} baud", component="iec60870")
                debug_print(f"   Config: {parity}-{stop_bits}, Link Addr: {link_address}, Mode: {mode}", component="iec60870")
                
                # ⭐ STEP 1: Create or reuse shared master for this port
                port_master_created = False
                if serial_port not in self.port_masters:
                    # First device on this port - create master
                    debug_print(f"🔧 Creating NEW shared master for {serial_port}", component="iec60870")
                    
                    # Create SerialPort object
                    data_bits = 8  # IEC-101 uses 8 data bits
                    parity_char = parity[0].upper().encode('utf-8')[0]
                    
                    serial_port_obj = lib60870.SerialPort_create(
                        serial_port.encode('utf-8'),
                        baud_rate,
                        data_bits,
                        parity_char,
                        stop_bits
                    )
                    
                    if not serial_port_obj:
                        return False, f"Failed to create serial port {serial_port}"
                    
                    # Open the serial port
                    port_opened = lib60870.SerialPort_open(serial_port_obj)
                    if not port_opened:
                        lib60870.SerialPort_destroy(serial_port_obj)
                        return False, f"Failed to open {serial_port} - port may be in use or doesn't exist"
                    
                    debug_print(f"✅ Serial port opened: {serial_port}", component="iec60870")
                    
                    # Configure Link Layer Parameters
                    ll_params = lib60870.LinkLayerParameters()
                    ll_params.addressLength = config.get('address_length', 2)  # FreyrSCADA: 2 bytes
                    ll_params.timeoutForAck = config.get('ack_timeout_ms', 1000)
                    ll_params.timeoutRepeat = config.get('repeat_timeout_ms', 1000)
                    ll_params.useSingleCharACK = config.get('use_single_char_ack', True)
                    ll_params.timeoutLinkState = config.get('link_status_timeout_ms', 5000)
                    
                    # Configure Application Layer Parameters
                    al_params = lib60870.CS101_AppLayerParameters()
                    al_params.sizeOfTypeId = 1
                    al_params.sizeOfVSQ = 1
                    al_params.sizeOfCOT = config.get('cot_size', 2)  # FreyrSCADA: 2 bytes
                    al_params.originatorAddress = 0
                    al_params.sizeOfCA = config.get('ca_size', 2)  # FreyrSCADA: 2 bytes
                    al_params.sizeOfIOA = config.get('ioa_size', 3)
                    al_params.maxSizeOfASDU = 254
                    
                    # Create CS101_Master
                    link_mode = 0 if mode.lower() == 'balanced' else 1  # 0=BALANCED, 1=UNBALANCED
                    master = lib60870.CS101_Master_create(
                        serial_port_obj,
                        ctypes.pointer(ll_params),
                        ctypes.pointer(al_params),
                        link_mode
                    )
                    
                    if not master:
                        lib60870.SerialPort_destroy(serial_port_obj)
                        return False, "Failed to create CS101_Master"
                    
                    # Register callbacks (per PORT, not per device)
                    asdu_callback = self._create_asdu_callback_shared(serial_port)
                    lib60870.CS101_Master_setASDUReceivedHandler(master, asdu_callback, None)
                    self.asdu_callbacks[serial_port] = asdu_callback
                    
                    link_callback = self._create_link_state_callback_shared(serial_port)
                    lib60870.CS101_Master_setLinkLayerStateChanged(master, link_callback, None)
                    self.link_state_callbacks[serial_port] = link_callback
                    
                    raw_msg_callback = self._create_raw_message_callback_shared(serial_port)
                    lib60870.CS101_Master_setRawMessageHandler(master, raw_msg_callback, None)
                    self.raw_message_callbacks[serial_port] = raw_msg_callback
                    
                    # Store shared master
                    self.port_masters[serial_port] = {
                        'master': master,
                        'serial_port_obj': serial_port_obj,
                        'port': serial_port,
                        'baud_rate': baud_rate,
                        'parity': parity,
                        'stop_bits': stop_bits,
                        'mode': mode,
                        'devices': [],  # List of device_ids using this port
                        'running': False,
                        'link_state': 'IDLE',
                        'link_ready': False
                    }
                    
                    port_master_created = True
                    logger.debug(f"✅ Shared master created for {serial_port}")
                
                else:
                    logger.debug(f"♻️ Reusing existing shared master for {serial_port}")
                
                # ⭐ STEP 2: Register this device's link_address with the shared master
                port_master = self.port_masters[serial_port]
                master = port_master['master']
                
                # Add this slave to the master's polling list
                lib60870.CS101_Master_addSlave(master, link_address)
                debug_print(f"✅ Slave added: link_address={link_address} on {serial_port}", component="iec60870")
                
                # ⭐ STEP 3: Store device context (like Modbus RTU device config)
                self.device_contexts[device_id] = {
                    'device_db_id': config.get('device_db_id'),  # Database ID for querying items
                    'serial_port': serial_port,
                    'link_address': link_address,
                    'mode': mode,
                    'common_address': config.get('common_address', 1),
                    'cot_size': config.get('cot_size', 2),
                    'ca_size': config.get('ca_size', 2),
                    'ioa_size': config.get('ioa_size', 3),
                    'polling_mode': config.get('polling_mode', 'gi'),
                    'poll_interval_seconds': config.get('poll_interval_seconds', 5)
                }
                
                # Add device to port's device list
                port_master['devices'].append(device_id)
                
                # Initialize connection metadata
                self.connection_metadata[device_id] = {
                    'link_state': 'IDLE',
                    'link_ready': False,
                    'link_state_time': time.time(),
                    'gi_pending': False,
                    'gi_acknowledged': False,
                    'gi_complete': False,
                    'gi_start_time': 0.0,
                    'last_gi_time': 0.0,
                    'connection_established_time': time.time(),
                    'common_address': config.get('common_address', 1),
                    'link_address': link_address,
                    'cot_size': config.get('cot_size', 2),
                    'ca_size': config.get('ca_size', 2),
                    'ioa_size': config.get('ioa_size', 3),
                    'polling_mode': config.get('polling_mode', 'gi'),
                    'poll_interval_seconds': config.get('poll_interval_seconds', 5)
                }
                
                # ⭐ STEP 4: Start polling thread if this is the first device on the port
                if port_master_created:
                    self._start_polling_shared(serial_port)
                    time.sleep(0.2)  # Give polling thread time to start
                    
                    # Wait for link establishment (unbalanced mode only)
                    if mode.lower() == 'unbalanced':
                        debug_print(f"⏳ Waiting for link establishment on {serial_port}...", component="iec60870")
                        if not self._wait_for_link_ready_shared(serial_port, timeout_sec=5.0):
                            logger.error(f"❌ Link establishment timeout for {serial_port}")
                            # Cleanup this device (don't destroy shared master yet)
                            del self.device_contexts[device_id]
                            port_master['devices'].remove(device_id)
                            # If this was the only device, cleanup the master too
                            if len(port_master['devices']) == 0:
                                self._cleanup_port_master(serial_port)
                            return False, "Link establishment timeout"
                        debug_print(f"✅ Link established on {serial_port}", component="iec60870")
                
                # Log final configuration
                debug_print(f"🔧 Device {device_id} Configuration:", component="iec60870")
                debug_print(f"   Serial: {serial_port} @ {baud_rate} baud, {parity}-8-{stop_bits}", component="iec60870")
                debug_print(f"   Link Address: {link_address} (Mode: {mode.upper()})", component="iec60870")
                debug_print(f"   Common Address: {config.get('common_address', 1)}", component="iec60870")
                debug_print(f"   Devices on {serial_port}: {port_master['devices']}", component="iec60870")
                
                return True, f"Connected to {serial_port} @ {baud_rate} baud (link_address={link_address})"
                
            except Exception as e:
                logger.error(f"❌ IEC-101 connection error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                # Cleanup on failure
                if device_id in self.device_contexts:
                    del self.device_contexts[device_id]
                if serial_port in self.port_masters:
                    if device_id in self.port_masters[serial_port]['devices']:
                        self.port_masters[serial_port]['devices'].remove(device_id)
                    # If no devices left on this port, cleanup master
                    if len(self.port_masters[serial_port]['devices']) == 0:
                        self._cleanup_port_master(serial_port)
                return False, f"Connection error: {str(e)}"
    
    def disconnect(self, device_id: str) -> Tuple[bool, str]:
        """Disconnect IEC-101 device (shared master pattern)"""
        with self.connection_lock:
            if device_id not in self.device_contexts:
                return False, f"Device {device_id} not connected"
            
            try:
                ctx = self.device_contexts[device_id]
                serial_port = ctx['serial_port']
                link_address = ctx['link_address']
                
                # Remove device from port's device list
                if serial_port in self.port_masters:
                    port_master = self.port_masters[serial_port]
                    if device_id in port_master['devices']:
                        port_master['devices'].remove(device_id)
                    
                    # If this was the last device on the port, cleanup master
                    if len(port_master['devices']) == 0:
                        logger.info(f"🧹 Last device on {serial_port} - cleaning up shared master")
                        self._cleanup_port_master(serial_port)
                    else:
                        debug_print(f"♻️ {serial_port} still has devices: {port_master['devices']}", component="iec60870")
                
                # Remove device context
                del self.device_contexts[device_id]
                
                # Cleanup metadata and data
                if device_id in self.connection_metadata:
                    del self.connection_metadata[device_id]
                if device_id in self.data_callbacks:
                    del self.data_callbacks[device_id]
                with self.data_lock:
                    if device_id in self.received_data:
                        del self.received_data[device_id]
                
                # Get device_name for clean disconnect message
                ctx_name = ctx.get('device_name', device_id)
                logger.info(f"Disconnected {ctx_name} (link_addr={link_address} on {serial_port})")
                return True, f"Disconnected from {serial_port}"
                
            except Exception as e:
                logger.error(f"❌ Disconnect error: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return False, f"Disconnect error: {str(e)}"
    
    def send_general_interrogation(self, device_id: str) -> bool:
        """
        Public method to send General Interrogation command
        
        Called by device_monitor for periodic GI in 'gi' polling mode.
        
        Args:
            device_id: Device identifier
            
        Returns:
            bool: True if GI sent successfully
        """
        return self._send_general_interrogation(device_id)
    
    def poll_device(self, device_id: str) -> Dict[int, Dict[str, Any]]:
        """
        Get latest data for device - FILTERED to only return currently configured IOAs
        
        This prevents stale IOA data from appearing after device edits.
        Example: Device edited from 40 IOAs → 5 IOAs, only returns those 5 configured IOAs.
        
        Returns:
            Dict mapping IOA -> {value, quality, timestamp, cot, type_id}
        """
        with self.data_lock:
            # Get ALL cached data for this device
            all_cached_data = self.received_data.get(device_id, {})
            
            # Get currently configured IOAs from database to filter cached data
            try:
                from database import get_iec101_items
                ctx = self.device_contexts.get(device_id)
                if ctx and 'device_db_id' in ctx:
                    device_db_id = ctx['device_db_id']
                    configured_items = get_iec101_items(device_db_id)
                    configured_ioas = {item['ioa'] for item in configured_items}
                    
                    # FILTER: Only return IOAs that are currently configured
                    filtered_data = {
                        ioa: data.copy() 
                        for ioa, data in all_cached_data.items() 
                        if ioa in configured_ioas
                    }
                    
                    debug_print(f"🔍 [IEC-101] Filtered cache for {device_id}: {len(all_cached_data)} total → {len(filtered_data)} configured IOAs", component="iec60870")
                    return filtered_data
                else:
                    # No database ID - return all data (backward compatibility)
                    return all_cached_data.copy()
                    
            except Exception as filter_error:
                # If filtering fails, log and return all data (fail-safe)
                logger.warning(f"⚠️ [IEC-101] Cache filtering failed for {device_id}: {filter_error}")
                return all_cached_data.copy()
    
    def register_data_callback(self, device_id: str, callback: Callable):
        """Register callback for data updates"""
        self.data_callbacks[device_id] = callback
    
    def clear_device_data(self, device_id: str) -> None:
        """Clear cached data for a device (call on disconnect to remove stale values)"""
        with self.data_lock:
            if device_id in self.received_data:
                del self.received_data[device_id]
                logger.info(f"🧹 [IEC-101] Cleared cached data for device {device_id}")
    
    def poll_device(self, device_id: str) -> dict:
        """
        Poll device and return current cached data (for device_monitor continuous polling)
        
        Similar to IEC-104: Just return cached data that arrives via ASDU callbacks.
        Data is already updated by GI + spontaneous updates + counter interrogation.
        """
        with self.data_lock:
            return self.received_data.get(device_id, {}).copy()
    
    def is_connected(self, device_id: str) -> bool:
        """Check if device is currently connected"""
        return device_id in self.device_contexts
    
    # ========================================================================
    # NEW: Shared Callback Factories (Port-based, Multi-device Pattern)
    # ========================================================================
    
    def _create_asdu_callback_shared(self, serial_port: str) -> Callable:
        """
        Create ASDU callback for shared master (handles all devices on port)
        
        The callback receives data from the lib60870 master and routes it to
        the appropriate device based on link_address in the ASDU header.
        """
        def asdu_callback(parameter, address, asdu):
            try:
                # The 'address' parameter contains link_address from link layer
                link_address = address
                
                # Find device_id for this link_address on this port
                port_master = self.port_masters.get(serial_port, {})
                device_id = None
                for did in port_master.get('devices', []):
                    ctx = self.device_contexts.get(did, {})
                    if ctx.get('link_address') == link_address:
                        device_id = did
                        break
                
                if not device_id:
                    # Log unroutable ASDU at DEBUG level
                    configured_addresses = {ctx.get('link_address'): did for did in port_master.get('devices', []) for ctx in [self.device_contexts.get(did, {})]}
                    debug_print(f"⚠️ ASDU received for unknown link_address {link_address} on {serial_port}", component="iec60870")
                    debug_print(f"⚠️ Available devices: {configured_addresses}", component="iec60870")
                    return True
                
                debug_print(f"📡 ASDU routed to {device_id} (link_addr={link_address})", component="iec60870")
                self._handle_asdu(device_id, asdu)
                return True
            except Exception as e:
                logger.error(f"❌ Shared ASDU callback error on {serial_port}: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return True
        
        return lib60870.CS101_ASDUReceivedHandler(asdu_callback)
    
    def _create_link_state_callback_shared(self, serial_port: str) -> Callable:
        """
        Create link state callback for shared master (affects all devices on port)
        
        Link state changes affect ALL devices on the port since they share
        the same physical connection.
        """
        def link_state_callback(parameter, address, state):
            try:
                state_names = {0: "IDLE", 1: "ERROR", 2: "BUSY", 3: "AVAILABLE"}
                state_name = state_names.get(state, f"UNKNOWN_{state}")
                
                logger.debug(f"🔗 Link state change on {serial_port}: {state_name} (addr={address})")
                
                # Update port master state
                if serial_port in self.port_masters:
                    self.port_masters[serial_port]['link_state'] = state_name
                    self.port_masters[serial_port]['link_ready'] = (state == 3)  # AVAILABLE
                
                # Update ALL devices on this port
                port_master = self.port_masters.get(serial_port, {})
                for device_id in port_master.get('devices', []):
                    if device_id in self.connection_metadata:
                        self.connection_metadata[device_id]['link_state'] = state_name
                        self.connection_metadata[device_id]['link_state_time'] = time.time()
                        self.connection_metadata[device_id]['link_ready'] = (state == 3)
                        
                        if state == 3:  # AVAILABLE
                            logger.debug(f"✅ Link AVAILABLE for {device_id}")
                
                # CRITICAL: Handle ERROR state (disconnect all devices on port)
                if state == 1:  # ERROR
                    logger.error(f"❌ Link ERROR on {serial_port} - disconnecting all devices")
                    for device_id in list(port_master.get('devices', [])):
                        # Clear cached data for each device
                        with self.data_lock:
                            if device_id in self.received_data:
                                del self.received_data[device_id]
                                logger.info(f"🧹 [LINK ERROR] Cleared data for {device_id}")
                    
                    # Cleanup port master (will remove all devices)
                    self._cleanup_port_master(serial_port)
            
            except Exception as e:
                logger.error(f"❌ Shared link state callback error on {serial_port}: {e}")
                import traceback
                logger.error(traceback.format_exc())
        
        return lib60870.CS101_LinkLayerStateChangedHandler(link_state_callback)
    
    def _create_raw_message_callback_shared(self, serial_port: str) -> Callable:
        """Create raw message callback for shared master (frame diagnostics)"""
        def raw_msg_callback(parameter, msg, msg_size, sent):
            try:
                # Frame logging disabled by default to reduce noise
                # Uncomment for debugging:
                # direction = "TX →" if sent else "RX ←"
                # hex_bytes = ' '.join([f'{msg[i]:02X}' for i in range(min(msg_size, 32))])
                # if msg_size > 32:
                #     hex_bytes += f"... ({msg_size} bytes total)"
                # logger.info(f"📡 {direction} [{serial_port}]: {hex_bytes}")
                pass
            except Exception as e:
                logger.error(f"❌ Raw message callback error on {serial_port}: {e}")
        
        return lib60870.CS101_RawMessageHandler(raw_msg_callback)
    
    # ========================================================================
    # NEW: Port Master Lifecycle Methods (Shared Resource Management)
    # ========================================================================
    
    def _start_polling_shared(self, serial_port: str):
        """
        Start IEC-101 polling thread for shared master on port
        
        One polling thread per port handles ALL devices on that port.
        CS101_Master_run() processes all registered slaves.
        """
        def polling_loop():
            port_master = self.port_masters.get(serial_port)
            if not port_master:
                logger.error(f"❌ Cannot start polling - port master not found for {serial_port}")
                return
            
            master = port_master['master']
            port_master['running'] = True
            
            logger.debug(f"🔄 IEC-101 shared polling started for {serial_port}")
            logger.debug(f"   Devices on port: {port_master.get('devices', [])}")
            
            error_count = 0
            max_consecutive_errors = 10
            
            while port_master.get('running', False) and serial_port in self.port_masters:
                try:
                    # Process protocol state machine (handles ALL slaves on port)
                    lib60870.CS101_Master_run(master)
                    
                    error_count = 0
                    time.sleep(0.01)  # 10ms
                except Exception as e:
                    error_count += 1
                    logger.error(f"❌ Shared polling error #{error_count} on {serial_port}: {e}")
                    if error_count >= max_consecutive_errors:
                        logger.error(f"❌ Max errors reached on {serial_port} - stopping polling")
                        break
                    time.sleep(0.1)
            
            logger.debug(f"🛑 IEC-101 shared polling stopped for {serial_port}")
        
        thread = threading.Thread(target=polling_loop, daemon=True, name=f"IEC101-Port-{serial_port}")
        thread.start()
    
    def _wait_for_link_ready_shared(self, serial_port: str, timeout_sec: float = 5.0) -> bool:
        """Wait for link layer to become AVAILABLE on shared master"""
        start_time = time.time()
        last_state = None
        
        logger.debug(f"⏳ Waiting up to {timeout_sec}s for link on {serial_port}...")
        
        while time.time() - start_time < timeout_sec:
            port_master = self.port_masters.get(serial_port, {})
            current_state = port_master.get('link_state', 'UNKNOWN')
            
            # Log state changes
            if current_state != last_state:
                elapsed = time.time() - start_time
                logger.debug(f"   [{elapsed:.1f}s] Link state: {current_state}")
                last_state = current_state
            
            if port_master.get('link_ready'):
                logger.debug(f"✅ Link AVAILABLE on {serial_port} after {time.time() - start_time:.2f}s")
                return True
            time.sleep(0.1)
        
        # Timeout - log final state
        final_master = self.port_masters.get(serial_port, {})
        final_state = final_master.get('link_state', 'UNKNOWN')
        logger.debug(f"❌ Link establishment timeout on {serial_port} after {timeout_sec}s")
        logger.debug(f"   Final state: {final_state}")
        logger.debug(f"   💡 Troubleshooting:")
        logger.debug(f"      1. Check server simulator is running and configured as SLAVE")
        logger.debug(f"      2. Verify link address matches server config")
        logger.debug(f"      3. Confirm link layer mode (balanced/unbalanced) matches server")
        logger.debug(f"      4. Check serial port settings (baud, parity, stop bits)")
        
        return False
    
    def _cleanup_port_master(self, serial_port: str):
        """
        Clean up shared master resources for a port
        
        Called when:
        - Last device on port disconnects
        - Link ERROR occurs
        - Connection fails during setup
        """
        try:
            port_master = self.port_masters.get(serial_port)
            if not port_master:
                logger.debug(f"Port master for {serial_port} already cleaned up")
                return
            
            logger.debug(f"🧹 Cleaning up shared master for {serial_port}")
            
            # Stop polling thread
            port_master['running'] = False
            time.sleep(0.2)  # Let thread exit gracefully
            
            # Destroy master and serial port
            if 'master' in port_master:
                try:
                    lib60870.CS101_Master_destroy(port_master['master'])
                    logger.debug(f"   ✅ CS101_Master destroyed")
                except Exception as e:
                    logger.warning(f"   ⚠️ Error destroying master: {e}")
            
            if 'serial_port_obj' in port_master:
                try:
                    lib60870.SerialPort_destroy(port_master['serial_port_obj'])
                    logger.debug(f"   ✅ SerialPort destroyed")
                except Exception as e:
                    logger.warning(f"   ⚠️ Error destroying serial port: {e}")
            
            # Remove all devices on this port
            for device_id in list(port_master.get('devices', [])):
                if device_id in self.device_contexts:
                    del self.device_contexts[device_id]
                if device_id in self.connection_metadata:
                    del self.connection_metadata[device_id]
                if device_id in self.data_callbacks:
                    del self.data_callbacks[device_id]
                with self.data_lock:
                    if device_id in self.received_data:
                        del self.received_data[device_id]
                logger.debug(f"   ✅ Removed device context: {device_id}")
            
            # Remove callbacks (per port)
            if serial_port in self.asdu_callbacks:
                del self.asdu_callbacks[serial_port]
            if serial_port in self.link_state_callbacks:
                del self.link_state_callbacks[serial_port]
            if serial_port in self.raw_message_callbacks:
                del self.raw_message_callbacks[serial_port]
            
            # Remove port master
            del self.port_masters[serial_port]
            
            logger.debug(f"✅ Cleaned up shared master for {serial_port}")
            
        except Exception as e:
            logger.error(f"❌ Port master cleanup error on {serial_port}: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    # ========================================================================
    # OLD: Device-specific callbacks (DEPRECATED - will be removed)
    # ========================================================================
    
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
    
    def _create_link_state_callback(self, device_id: str) -> Callable:
        """Create link layer state change callback"""
        def link_state_callback(parameter, address, state):
            try:
                state_names = {
                    0: "IDLE",
                    1: "ERROR",
                    2: "BUSY",
                    3: "AVAILABLE"
                }
                state_name = state_names.get(state, f"UNKNOWN_{state}")
                
                logger.debug(f"🔗 Link state change for {device_id}: {state_name} (addr={address})")
                
                if device_id in self.connection_metadata:
                    self.connection_metadata[device_id]['link_state'] = state_name
                    self.connection_metadata[device_id]['link_state_time'] = time.time()
                    
                    if state == 3:  # AVAILABLE
                        self.connection_metadata[device_id]['link_ready'] = True
                        logger.debug(f"✅ Link AVAILABLE for {device_id}")
                    elif state == 1:  # ERROR - CRITICAL: Trigger disconnect
                        logger.error(f"❌ Link ERROR detected for {device_id} - clearing connection")
                        self.connection_metadata[device_id]['link_ready'] = False
                        
                        # CRITICAL: Clear cached data immediately so poll_device() returns empty dict
                        with self.data_lock:
                            if device_id in self.received_data:
                                del self.received_data[device_id]
                                logger.info(f"🧹 [LINK ERROR] Cleared cached data for {device_id}")
                        
                        # CRITICAL: Remove from connections so is_connected() returns False
                        with self.connection_lock:
                            if device_id in self.connections:
                                conn_obj = self.connections[device_id]
                                conn_obj['running'] = False
                                # Clean up connection objects (but don't call full disconnect to avoid deadlock)
                                try:
                                    if 'master' in conn_obj:
                                        lib60870.CS101_Master_destroy(conn_obj['master'])
                                    if 'serial_port' in conn_obj:
                                        lib60870.SerialPort_destroy(conn_obj['serial_port'])
                                except Exception as cleanup_err:
                                    logger.warning(f"Cleanup error during link ERROR: {cleanup_err}")
                                del self.connections[device_id]
                                logger.info(f"🧹 [LINK ERROR] Removed connection for {device_id}")
            except Exception as e:
                logger.error(f"❌ Link state callback error: {e}")
        
        return lib60870.CS101_LinkLayerStateChangedHandler(link_state_callback)
    
    def _create_raw_message_callback(self, device_id: str) -> Callable:
        """Create raw message handler for frame-level diagnostics"""
        def raw_msg_callback(parameter, msg, msg_size, sent):
            try:
                # Frame logging disabled to reduce terminal noise
                # Uncomment below for debugging communication issues:
                # direction = "TX →" if sent else "RX ←"
                # hex_bytes = ' '.join([f'{msg[i]:02X}' for i in range(min(msg_size, 32))])
                # if msg_size > 32:
                #     hex_bytes += f"... ({msg_size} bytes total)"
                # logger.info(f"📡 {direction} [{device_id}]: {hex_bytes}")
                pass
            except Exception as e:
                logger.error(f"Raw message callback error: {e}")
        
        return lib60870.CS101_RawMessageHandler(raw_msg_callback)
    
    def _start_polling(self, device_id: str):
        """Start IEC-101 protocol state machine polling thread"""
        def polling_loop():
            conn_obj = self.connections.get(device_id)
            if not conn_obj:
                return
            
            master = conn_obj['master']
            conn_obj['running'] = True
            
            logger.debug(f"🔄 IEC-101 polling started for {device_id}")
            
            error_count = 0
            max_consecutive_errors = 10
            
            while conn_obj.get('running', False) and device_id in self.connections:
                try:
                    # Process protocol state machine
                    lib60870.CS101_Master_run(master)
                    
                    # GI mode only - no continuous polling
                    # General Interrogation is triggered by device_monitor based on poll_interval_seconds
                    
                    error_count = 0
                    time.sleep(0.01)  # 10ms
                except Exception as e:
                    error_count += 1
                    logger.error(f"❌ Polling error #{error_count}: {e}")
                    if error_count >= max_consecutive_errors:
                        break
                    time.sleep(0.1)
            
            logger.info(f"� IEC-101 polling stopped for {device_id}")
        
        thread = threading.Thread(target=polling_loop, daemon=True, name=f"IEC101-Poll-{device_id}")
        thread.start()
    
    def _wait_for_link_ready(self, device_id: str, timeout_sec: float = 5.0) -> bool:
        """Wait for link layer to become AVAILABLE"""
        start_time = time.time()
        last_state = None
        
        logger.debug(f"⏳ Waiting up to {timeout_sec}s for link to become AVAILABLE...")
        
        while time.time() - start_time < timeout_sec:
            metadata = self.connection_metadata.get(device_id, {})
            current_state = metadata.get('link_state', 'UNKNOWN')
            
            # Log state changes
            if current_state != last_state:
                elapsed = time.time() - start_time
                logger.debug(f"   [{elapsed:.1f}s] Link state: {current_state}")
                last_state = current_state
            
            if metadata.get('link_ready'):
                logger.debug(f"✅ Link AVAILABLE after {time.time() - start_time:.2f}s")
                return True
            time.sleep(0.1)
        
        # Timeout - log final state
        final_metadata = self.connection_metadata.get(device_id, {})
        final_state = final_metadata.get('link_state', 'UNKNOWN')
        logger.error(f"❌ Link establishment timeout after {timeout_sec}s - Final state: {final_state}")
        logger.error(f"   💡 Troubleshooting:")
        logger.error(f"      1. Check server simulator is running and configured as SLAVE")
        logger.error(f"      2. Verify link address matches server config")
        logger.error(f"      3. Confirm link layer mode (balanced/unbalanced) matches server")
        logger.error(f"      4. Check serial port settings (baud, parity, stop bits)")
        
        return False
    
    def _send_general_interrogation(self, device_id: str) -> bool:
        """Send General Interrogation command"""
        try:
            # Get device context
            ctx = self.device_contexts.get(device_id)
            if not ctx:
                logger.error(f"❌ GI failed: No context for {device_id}")
                return False
            
            serial_port = ctx['serial_port']
            link_address = ctx['link_address']
            
            # Get shared master
            port_master = self.port_masters.get(serial_port)
            if not port_master:
                logger.error(f"❌ GI failed: No port master for {serial_port}")
                return False
            
            master = port_master['master']
            
            # FreyrSCADA compatibility: Use CA=0 (broadcast)
            ca = 0
            logger.debug(f"📡 Sending General Interrogation: CA={ca}, QOI=20")
            
            # Verify channel is ready
            channel_ready = lib60870.CS101_Master_isChannelReady(master, link_address)
            if not channel_ready:
                logger.debug(f"⏳ Waiting for channel to become ready...")
                wait_start = time.time()
                while time.time() - wait_start < 2.0:
                    if lib60870.CS101_Master_isChannelReady(master, link_address):
                        break
                    time.sleep(0.1)
            
            # Send GI command
            lib60870.CS101_Master_sendInterrogationCommand(
                master,
                lib60870.COT_ACTIVATION,
                ca,
                20  # QOI = 20 (station interrogation)
            )
            
            # Request Class 2 data
            lib60870.CS101_Master_pollSingleSlave(master, link_address)
            
            # Mark GI as pending and track send time
            if device_id in self.connection_metadata:
                self.connection_metadata[device_id]['gi_pending'] = True
                self.connection_metadata[device_id]['gi_start_time'] = time.time()
                self.connection_metadata[device_id]['last_gi_time'] = time.time()  # ⭐ Track last GI send
            
            logger.debug(f"✅ General Interrogation sent to {device_id}")
            
            # ⭐ ALSO send Counter Interrogation for Type 15/37 counter items
            logger.debug(f"🔍 [PRE-CI] GI complete for {device_id}, about to trigger counter interrogation...")
            time.sleep(0.1)  # Brief delay between commands
            self._send_counter_interrogation(device_id)
            logger.debug(f"🔍 [POST-CI] Counter interrogation call completed for {device_id}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ GI command error: {e}")
            return False
    
    def _send_counter_interrogation(self, device_id: str) -> bool:
        """
        Send Counter Interrogation command (C_CI_NA_1) for Type 15/37 counter items
        
        Counter Interrogation retrieves integrated totals:
        - Type 15 (M_IT_NA_1): Integrated totals without timestamp
        - Type 37 (M_IT_TB_1): Integrated totals with CP56Time2a timestamp
        
        These don't respond to General Interrogation and require explicit CI or Read commands.
        
        NOTE: FreyrSCADA's Counter Interrogation is unreliable (only returns partial data).
        Using Read commands as primary method.
        """
        logger.debug(f"🔍 [ENTRY-CI] _send_counter_interrogation() called for {device_id}")
        try:
            # Get device context
            ctx = self.device_contexts.get(device_id)
            if not ctx:
                logger.error(f"❌ Counter Interrogation failed: No context for {device_id}")
                return False
            
            serial_port = ctx['serial_port']
            link_address = ctx['link_address']
            
            # Get shared master
            port_master = self.port_masters.get(serial_port)
            if not port_master:
                logger.error(f"❌ Counter Interrogation failed: No port master for {serial_port}")
                return False
            
            master = port_master['master']
            
            # ⭐ Use CA=1 (actual common address) instead of broadcast
            # Counter Interrogation needs specific CA to work properly
            metadata = self.connection_metadata.get(device_id, {})
            ca = metadata.get('common_address', 1)
            
            # ⭐ SKIP Counter Interrogation - FreyrSCADA implementation is buggy
            # It only returns partial data. Use Read commands instead.
            logger.debug(f"📖 [CI] Skipping Counter Interrogation (unreliable), using Read commands for {device_id}")
            
            # Send individual Read commands for all counter IOAs
            self._send_counter_read_commands(device_id, ca)
            
            logger.debug(f"✅ [CI] Counter Read commands sent to {device_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Counter Interrogation error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False
    
    def _send_counter_read_commands(self, device_id: str, ca: int):
        """
        Send Read commands for Type 15 and Type 37 counter IOAs
        
        Primary method for retrieving counter data from FreyrSCADA servers.
        Sends individual Read commands for each configured Type 15 and Type 37 item.
        Polls after EACH command to ensure responses are captured.
        """
        logger.debug(f"🔍 [ENTRY-READ] _send_counter_read_commands() called for {device_id}, CA={ca}")
        try:
            # Get device context and port master (NEW: shared master pattern)
            ctx = self.device_contexts.get(device_id)
            if not ctx:
                logger.warning(f"⚠️ No context for {device_id}, cannot send Read commands")
                return
            
            device_db_id = ctx.get('device_db_id')
            if not device_db_id:
                logger.warning(f"⚠️ No database ID for {device_id}, cannot send Read commands")
                return
            
            serial_port = ctx['serial_port']
            port_master = self.port_masters.get(serial_port)
            if not port_master:
                logger.warning(f"⚠️ No port master for {serial_port}, cannot send Read commands")
                return
            
            # Get all configured Type 15 and Type 37 items from database
            from database import get_iec101_items
            items = get_iec101_items(device_db_id)
            type15_items = [item for item in items if item.get('type_id') == 15]
            type37_items = [item for item in items if item.get('type_id') == 37]
            
            if not type15_items and not type37_items:
                logger.debug(f"📊 [CI] No Type 15/37 counter items configured for {device_id}, skipping Read commands")
                return
            
            master = port_master['master']
            link_address = ctx['link_address']
            
            total_items = len(type15_items) + len(type37_items)
            logger.debug(f"📖 [CI] Sending Read commands for {total_items} counter IOAs (Type 15: {len(type15_items)}, Type 37: {len(type37_items)})")
            
            # ⭐ Send Read commands ONE AT A TIME with per-IOA logging
            # FreyrSCADA requires sequential Read commands (batch sending fails)
            
            # Send Read commands for Type 15 items
            for item in type15_items:
                ioa = item.get('ioa')
                tag_name = item.get('tag_name', f'IOA_{ioa}')
                try:
                    logger.debug(f"📤 [READ-CMD] Sending Type 15 Read: CA={ca}, IOA={ioa} ({tag_name})")
                    lib60870.CS101_Master_sendReadCommand(master, ca, ioa)
                    lib60870.CS101_Master_pollSingleSlave(master, link_address)
                    time.sleep(0.15)  # Longer delay to observe responses
                except Exception as read_err:
                    logger.warning(f"⚠️ Failed to send Read command for IOA {ioa}: {read_err}")
            
            # Send Read commands for Type 37 items
            for item in type37_items:
                ioa = item.get('ioa')
                tag_name = item.get('tag_name', f'IOA_{ioa}')
                try:
                    logger.debug(f"📤 [READ-CMD] Sending Type 37 Read: CA={ca}, IOA={ioa} ({tag_name})")
                    lib60870.CS101_Master_sendReadCommand(master, ca, ioa)
                    lib60870.CS101_Master_pollSingleSlave(master, link_address)
                    time.sleep(0.15)  # Longer delay to observe responses
                except Exception as read_err:
                    logger.warning(f"⚠️ Failed to send Read command for IOA {ioa}: {read_err}")
            
            # Final poll to catch any stragglers
            for _ in range(2):
                lib60870.CS101_Master_pollSingleSlave(master, link_address)
                time.sleep(0.05)
            
            logger.debug(f"✅ [CI] Completed sending Read commands for Type 15/37 counters")
            
        except Exception as e:
            logger.warning(f"⚠️ Counter Read commands error: {e}")
    
    def _handle_asdu(self, device_id: str, asdu):
        """Handle received ASDU"""
        try:
            type_id = lib60870.CS101_ASDU_getTypeID(asdu)
            cot = lib60870.CS101_ASDU_getCOT(asdu)
            ca = lib60870.CS101_ASDU_getCA(asdu)
            num_elements = lib60870.CS101_ASDU_getNumberOfElements(asdu)
            
            debug_print(f"📋 ASDU: device={device_id}, Type={type_id}, COT={cot}, CA={ca}, Elements={num_elements}", component="iec60870")
            
            # Check if this is GI termination (COT=10)
            if cot == 10:  # COT_ACTTERM - GI termination
                debug_info(f"✅ GI termination received for {device_id}", component="iec60870")
                if device_id in self.connection_metadata:
                    self.connection_metadata[device_id]['gi_complete'] = True
                    self.connection_metadata[device_id]['gi_pending'] = False
            
            # Get configured IOAs for this device to filter output
            configured_ioas = set()
            try:
                from database import get_iec101_items
                ctx = self.device_contexts.get(device_id)
                if ctx and 'device_db_id' in ctx:
                    device_db_id = ctx['device_db_id']
                    configured_items = get_iec101_items(device_db_id)
                    configured_ioas = {item['ioa'] for item in configured_items}
            except Exception as e:
                debug_warning(f"⚠️ Could not fetch configured IOAs for {device_id}: {e}", component="iec60870")
            
            # Parse information objects
            for i in range(num_elements):
                io = lib60870.CS101_ASDU_getElement(asdu, i)
                if not io:
                    continue
                
                ioa = lib60870.InformationObject_getObjectAddress(io)
                
                debug_print(f"📌 IOA: device={device_id}, Type={type_id}, IOA={ioa}", component="iec60870")
                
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
                            'type_id': type_id,
                            'server_timestamp': parsed_data.get('server_timestamp')  # Time-tagged types (30, 36, 37)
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
            if conn_obj:
                # Stop polling
                conn_obj['running'] = False
                time.sleep(0.2)  # Let thread exit
                
                # Destroy master and serial port
                if 'master' in conn_obj:
                    lib60870.CS101_Master_destroy(conn_obj['master'])
                if 'serial_port' in conn_obj:
                    lib60870.SerialPort_destroy(conn_obj['serial_port'])
                
                del self.connections[device_id]
            
            # Cleanup metadata and callbacks
            if device_id in self.connection_metadata:
                del self.connection_metadata[device_id]
            if device_id in self.data_callbacks:
                del self.data_callbacks[device_id]
            if device_id in self.asdu_callbacks:
                del self.asdu_callbacks[device_id]
            if device_id in self.link_state_callbacks:
                del self.link_state_callbacks[device_id]
            if device_id in self.raw_message_callbacks:
                del self.raw_message_callbacks[device_id]
            
            # CRITICAL: Clear cached data to prevent stale values showing after disconnect
            with self.data_lock:
                if device_id in self.received_data:
                    del self.received_data[device_id]
                    logger.info(f"🧹 [IEC-101] Cleared cached received_data for {device_id}")
            
            logger.info(f"🧹 Cleaned up connection for {device_id}")
            
        except Exception as e:
            logger.error(f"❌ Cleanup error: {e}")
