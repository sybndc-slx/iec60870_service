"""
lib60870 ctypes Python Wrapper
Auto-generated Python bindings for lib60870 C library

This module provides Python access to the lib60870 IEC 60870-5-101/104 library
using ctypes for direct C function calls.

Platform Support:
- Windows: lib60870.dll (x86_64)
- Linux: lib60870.so (x86_64, ARM64, ARMv7)
- macOS: lib60870.dylib (x86_64, Apple Silicon)
"""
import ctypes
import os
import platform
from pathlib import Path

# ============================================================================
# Cross-Platform Library Loading
# ============================================================================

def _get_library_path():
    """
    Determine platform-specific library path
    
    Directory structure:
    lib60870_dll/
    ├── lib60870.dll         # Windows x86_64
    ├── lib60870.so          # Linux (primary)
    ├── lib60870.dylib       # macOS
    ├── x86_64/              # Architecture-specific (optional)
    │   ├── lib60870.dll
    │   └── lib60870.so
    ├── aarch64/             # ARM64 Linux
    │   └── lib60870.so
    └── armv7l/              # ARM32 Linux
        └── lib60870.so
    
    Returns:
        Path: Full path to platform-specific library
        
    Raises:
        ImportError: If library not found for current platform
    """
    system = platform.system()
    machine = platform.machine()
    
    # Normalize architecture names
    arch_map = {
        'x86_64': 'x86_64',
        'AMD64': 'x86_64',
        'aarch64': 'aarch64',
        'arm64': 'aarch64',
        'armv7l': 'armv7l',
        'armv7': 'armv7l',
    }
    arch = arch_map.get(machine, machine)
    
    # Determine library filename
    if system == 'Windows':
        lib_name = 'lib60870.dll'
    elif system == 'Linux':
        lib_name = 'lib60870.so'
    elif system == 'Darwin':  # macOS
        lib_name = 'lib60870.dylib'
    else:
        raise ImportError(
            f'Unsupported operating system: {system}\n'
            f'lib60870 supports: Windows, Linux, macOS'
        )
    
    base_dir = Path(__file__).parent / 'lib60870_dll'
    
    # Search priority:
    # 1. Architecture-specific subdirectory
    # 2. Root directory (platform-agnostic fallback)
    search_paths = [
        base_dir / arch / lib_name,      # e.g., lib60870_dll/aarch64/lib60870.so
        base_dir / lib_name,              # e.g., lib60870_dll/lib60870.so
    ]
    
    for lib_path in search_paths:
        if lib_path.exists():
            return lib_path
    
    # Library not found - generate helpful error message
    raise ImportError(
        f'lib60870 library not found for {system} ({arch})\n'
        f'Searched paths:\n' +
        '\n'.join(f'  - {p}' for p in search_paths) +
        f'\n\nTo build lib60870 for your platform:\n'
        f'  1. Linux/ARM: Run build_lib60870_linux.sh\n'
        f'  2. Windows: Run build_lib60870_ctypes.ps1\n'
        f'  3. Manual: See iec60870_service/lib60870_dll/README.md'
    )

# Load platform-specific library
DLL_PATH = _get_library_path()
lib60870 = ctypes.CDLL(str(DLL_PATH))

# Log successful load (for debugging)
import logging
logger = logging.getLogger(__name__)
logger.info(f'✅ Loaded lib60870: {DLL_PATH} ({platform.system()} {platform.machine()})')

# ============================================================================
# Type Definitions (Opaque Pointers)
# ============================================================================
class CS104_Connection(ctypes.Structure):
    """IEC 60870-5-104 TCP/IP connection handle"""
    pass

class CS101_Master(ctypes.Structure):
    """IEC 60870-5-101 serial master handle"""
    pass

class CS104_APCIParameters(ctypes.Structure):
    """APCI parameters for IEC-104"""
    _fields_ = [
        ('k', ctypes.c_int),      # Max unconfirmed APDUs received
        ('w', ctypes.c_int),      # Latest ACK after w APDUs
        ('t0', ctypes.c_int),     # Connection establishment timeout (s)
        ('t1', ctypes.c_int),     # Send/receive timeout (s)
        ('t2', ctypes.c_int),     # Acknowledgment timeout (s)
        ('t3', ctypes.c_int),     # Test frame timeout (s)
    ]

class CS101_AppLayerParameters(ctypes.Structure):
    """Application layer parameters for IEC-101/104"""
    _fields_ = [
        ('sizeOfTypeId', ctypes.c_int),
        ('sizeOfVSQ', ctypes.c_int),
        ('sizeOfCOT', ctypes.c_int),
        ('originatorAddress', ctypes.c_int),
        ('sizeOfCA', ctypes.c_int),
        ('sizeOfIOA', ctypes.c_int),
        ('maxSizeOfASDU', ctypes.c_int),  # ⭐ CRITICAL FIX: Missing field caused VSQ=0 bug!
    ]

# CS104 specific - Application Layer Parameters type (shared with CS101)
CS104_AppLayerParameters = CS101_AppLayerParameters

class LinkLayerParameters(ctypes.Structure):
    """Link layer parameters for IEC-101 serial communication"""
    _fields_ = [
        ('addressLength', ctypes.c_int),        # Length of link layer address (1 or 2 byte)
        ('timeoutForAck', ctypes.c_int),        # Timeout for link layer ACK in ms
        ('timeoutRepeat', ctypes.c_int),        # Timeout for repeated message transmission in ms
        ('useSingleCharACK', ctypes.c_bool),    # Use single char ACK (FC=0) or RESP_NO_USER_DATA (FC=9)
        ('timeoutLinkState', ctypes.c_int),     # Interval to repeat REQUEST_LINK_STATUS after timeout (ms)
    ]

class sCP56Time2a(ctypes.Structure):
    """IEC 60870-5 7-byte timestamp"""
    _fields_ = [
        ('encodedValue', ctypes.c_uint8 * 7),
    ]

# Quality descriptor flags
class IEC60870_QUALITY(ctypes.c_uint8):
    """Quality descriptor byte"""
    pass

# Callback function types
# CS101_ASDUReceivedHandler: bool (*)(void* parameter, int address, CS101_ASDU asdu)
CS101_ASDUReceivedHandler = ctypes.CFUNCTYPE(
    ctypes.c_bool,      # Return type
    ctypes.c_void_p,    # parameter
    ctypes.c_int,       # address
    ctypes.c_void_p     # CS101_ASDU
)

# CS101_LinkLayerStateChangedHandler: void (*)(void* parameter, int address, int state)
CS101_LinkLayerStateChangedHandler = ctypes.CFUNCTYPE(
    None,               # Return type
    ctypes.c_void_p,    # parameter
    ctypes.c_int,       # address
    ctypes.c_int        # state
)

# CS101_RawMessageHandler: void (*)(void* parameter, uint8_t* msg, int msgSize, bool sent)
CS101_RawMessageHandler = ctypes.CFUNCTYPE(
    None,                           # Return type
    ctypes.c_void_p,                # parameter
    ctypes.POINTER(ctypes.c_uint8), # msg (byte array)
    ctypes.c_int,                   # msgSize
    ctypes.c_bool                   # sent (True=TX, False=RX)
)

# CS104_ConnectionHandler: void (*)(void* parameter, CS104_Connection connection, CS104_ConnectionEvent event)
CS104_ConnectionHandler = ctypes.CFUNCTYPE(
    None,               # Return type
    ctypes.c_void_p,    # parameter
    ctypes.c_void_p,    # CS104_Connection
    ctypes.c_int        # event
)

# ============================================================================
# IEC 60870-5-104 (TCP/IP) Functions
# ============================================================================

# Connection management
lib60870.CS104_Connection_create.argtypes = [ctypes.c_char_p, ctypes.c_int]
lib60870.CS104_Connection_create.restype = ctypes.POINTER(CS104_Connection)

lib60870.CS104_Connection_destroy.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_destroy.restype = None

lib60870.CS104_Connection_connect.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_connect.restype = ctypes.c_bool

lib60870.CS104_Connection_close.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_close.restype = None

lib60870.CS104_Connection_setAPCIParameters.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.POINTER(CS104_APCIParameters)
]
lib60870.CS104_Connection_setAPCIParameters.restype = None

lib60870.CS104_Connection_setConnectTimeout.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_int
]
lib60870.CS104_Connection_setConnectTimeout.restype = None

# Data transfer control
lib60870.CS104_Connection_sendStartDT.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_sendStartDT.restype = None

lib60870.CS104_Connection_sendStopDT.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_sendStopDT.restype = None

# General interrogation (GI)
lib60870.CS104_Connection_sendInterrogationCommand.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_uint8,  # COT
    ctypes.c_int,     # CA
    ctypes.c_uint8   # QOI
]
lib60870.CS104_Connection_sendInterrogationCommand.restype = ctypes.c_bool

# Counter interrogation
lib60870.CS104_Connection_sendCounterInterrogationCommand.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_uint8,  # COT
    ctypes.c_int,     # CA
    ctypes.c_uint8   # QCC
]
lib60870.CS104_Connection_sendCounterInterrogationCommand.restype = ctypes.c_bool

# Clock synchronization
lib60870.CS104_Connection_sendClockSyncCommand.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_int,                           # CA
    ctypes.POINTER(sCP56Time2a)            # newTime
]
lib60870.CS104_Connection_sendClockSyncCommand.restype = ctypes.c_bool

# Test commands
lib60870.CS104_Connection_sendTestCommand.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_int  # CA
]
lib60870.CS104_Connection_sendTestCommand.restype = ctypes.c_bool

lib60870.CS104_Connection_sendTestCommandWithTimestamp.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_int,                    # CA
    ctypes.c_uint16,                 # Test sequence counter
    ctypes.POINTER(sCP56Time2a)     # Timestamp
]
lib60870.CS104_Connection_sendTestCommandWithTimestamp.restype = ctypes.c_bool

# Control commands - Use sendProcessCommandEx (modern API)
lib60870.CS104_Connection_sendProcessCommandEx.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_uint8,  # COT
    ctypes.c_int,     # CA
    ctypes.c_void_p  # InformationObject
]
lib60870.CS104_Connection_sendProcessCommandEx.restype = ctypes.c_bool

# Read data
lib60870.CS104_Connection_sendReadCommand.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_int,  # CA
    ctypes.c_int   # IOA
]
lib60870.CS104_Connection_sendReadCommand.restype = ctypes.c_bool

# Send ASDU
lib60870.CS104_Connection_sendASDU.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.c_void_p  # CS101_ASDU
]
lib60870.CS104_Connection_sendASDU.restype = ctypes.c_bool

# Callbacks - ASDU received
lib60870.CS104_Connection_setASDUReceivedHandler.argtypes = [
    ctypes.POINTER(CS104_Connection),
    CS101_ASDUReceivedHandler,  # Callback
    ctypes.c_void_p              # Parameter
]
lib60870.CS104_Connection_setASDUReceivedHandler.restype = None

# Callbacks - Connection state
lib60870.CS104_Connection_setConnectionHandler.argtypes = [
    ctypes.POINTER(CS104_Connection),
    CS104_ConnectionHandler,  # Callback
    ctypes.c_void_p           # Parameter
]
lib60870.CS104_Connection_setConnectionHandler.restype = None

# Application layer parameters
lib60870.CS104_Connection_setAppLayerParameters.argtypes = [
    ctypes.POINTER(CS104_Connection),
    ctypes.POINTER(CS101_AppLayerParameters)
]
lib60870.CS104_Connection_setAppLayerParameters.restype = None

lib60870.CS104_Connection_getAppLayerParameters.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_getAppLayerParameters.restype = ctypes.POINTER(CS101_AppLayerParameters)

# Get APCI parameters
lib60870.CS104_Connection_getAPCIParameters.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_getAPCIParameters.restype = ctypes.POINTER(CS104_APCIParameters)

# Connection status checks
lib60870.CS104_Connection_isTransmitBufferFull.argtypes = [ctypes.POINTER(CS104_Connection)]
lib60870.CS104_Connection_isTransmitBufferFull.restype = ctypes.c_bool

# ============================================================================
# IEC 60870-5-101 (Serial) Functions
# ============================================================================

# Serial port configuration
lib60870.SerialPort_create.argtypes = [
    ctypes.c_char_p,  # Port name
    ctypes.c_int,     # Baud rate
    ctypes.c_uint8,   # Data bits
    ctypes.c_char,    # Parity ('E', 'O', 'N')
    ctypes.c_uint8    # Stop bits
]
lib60870.SerialPort_create.restype = ctypes.c_void_p

lib60870.SerialPort_destroy.argtypes = [ctypes.c_void_p]
lib60870.SerialPort_destroy.restype = None

# SerialPort_open: Open the serial port (CRITICAL - must call after create!)
lib60870.SerialPort_open.argtypes = [ctypes.c_void_p]
lib60870.SerialPort_open.restype = ctypes.c_bool  # Returns true if successful

# SerialPort_close: Close the serial port
lib60870.SerialPort_close.argtypes = [ctypes.c_void_p]
lib60870.SerialPort_close.restype = None

# SerialPort_write: Write data to serial port
lib60870.SerialPort_write.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint8), ctypes.c_int, ctypes.c_int]
lib60870.SerialPort_write.restype = ctypes.c_int

# SerialPort_getBaudRate: Get configured baud rate
lib60870.SerialPort_getBaudRate.argtypes = [ctypes.c_void_p]
lib60870.SerialPort_getBaudRate.restype = ctypes.c_int

# Master creation (unbalanced/balanced mode)
lib60870.CS101_Master_create.argtypes = [
    ctypes.c_void_p,  # SerialPort
    ctypes.c_void_p,  # LinkLayerParameters
    ctypes.c_void_p,  # AppLayerParameters
    ctypes.c_int      # IEC60870_LinkLayerMode (0=BALANCED, 1=UNBALANCED)
]
lib60870.CS101_Master_create.restype = ctypes.POINTER(CS101_Master)

lib60870.CS101_Master_destroy.argtypes = [ctypes.POINTER(CS101_Master)]
lib60870.CS101_Master_destroy.restype = None

# Protocol state machine
lib60870.CS101_Master_run.argtypes = [ctypes.POINTER(CS101_Master)]
lib60870.CS101_Master_run.restype = None

lib60870.CS101_Master_start.argtypes = [ctypes.POINTER(CS101_Master)]
lib60870.CS101_Master_start.restype = None

lib60870.CS101_Master_stop.argtypes = [ctypes.POINTER(CS101_Master)]
lib60870.CS101_Master_stop.restype = None

# Slave management
lib60870.CS101_Master_addSlave.argtypes = [ctypes.POINTER(CS101_Master), ctypes.c_int]
lib60870.CS101_Master_addSlave.restype = None

lib60870.CS101_Master_pollSingleSlave.argtypes = [ctypes.POINTER(CS101_Master), ctypes.c_int]
lib60870.CS101_Master_pollSingleSlave.restype = None

lib60870.CS101_Master_useSlaveAddress.argtypes = [ctypes.POINTER(CS101_Master), ctypes.c_int]
lib60870.CS101_Master_useSlaveAddress.restype = None

lib60870.CS101_Master_setOwnAddress.argtypes = [ctypes.POINTER(CS101_Master), ctypes.c_int]
lib60870.CS101_Master_setOwnAddress.restype = None

# Commands
lib60870.CS101_Master_sendInterrogationCommand.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_uint8,  # COT
    ctypes.c_int,    # CA
    ctypes.c_uint8   # QOI
]
lib60870.CS101_Master_sendInterrogationCommand.restype = None

lib60870.CS101_Master_sendCounterInterrogationCommand.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_uint8,  # COT
    ctypes.c_int,    # CA
    ctypes.c_uint8   # QCC
]
lib60870.CS101_Master_sendCounterInterrogationCommand.restype = None

lib60870.CS101_Master_sendReadCommand.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_int,  # CA
    ctypes.c_int   # IOA
]
lib60870.CS101_Master_sendReadCommand.restype = None

lib60870.CS101_Master_sendProcessCommand.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_uint8,  # COT
    ctypes.c_int,    # CA
    ctypes.c_void_p  # InformationObject
]
lib60870.CS101_Master_sendProcessCommand.restype = None

lib60870.CS101_Master_sendASDU.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_void_p  # CS101_ASDU
]
lib60870.CS101_Master_sendASDU.restype = None

# Callbacks
lib60870.CS101_Master_setASDUReceivedHandler.argtypes = [
    ctypes.POINTER(CS101_Master),
    CS101_ASDUReceivedHandler,  # Callback function
    ctypes.c_void_p   # User parameter
]
lib60870.CS101_Master_setASDUReceivedHandler.restype = None

lib60870.CS101_Master_setLinkLayerStateChanged.argtypes = [
    ctypes.POINTER(CS101_Master),
    CS101_LinkLayerStateChangedHandler,  # Callback function
    ctypes.c_void_p   # User parameter
]
lib60870.CS101_Master_setLinkLayerStateChanged.restype = None

lib60870.CS101_Master_setRawMessageHandler.argtypes = [
    ctypes.POINTER(CS101_Master),
    CS101_RawMessageHandler,  # Callback function
    ctypes.c_void_p   # User parameter
]
lib60870.CS101_Master_setRawMessageHandler.restype = None

# Utility functions
lib60870.CS101_Master_isChannelReady.argtypes = [
    ctypes.POINTER(CS101_Master),
    ctypes.c_int  # Address
]
lib60870.CS101_Master_isChannelReady.restype = ctypes.c_bool

lib60870.CS101_Master_sendLinkLayerTestFunction.argtypes = [ctypes.POINTER(CS101_Master)]
lib60870.CS101_Master_sendLinkLayerTestFunction.restype = None

# ============================================================================
# Information Objects (Data Types)
# ============================================================================

# M_SP_NA_1 (Type 1): Single-point information
lib60870.SinglePointInformation_create.argtypes = [
    ctypes.c_void_p,  # Previous object
    ctypes.c_int,     # IOA
    ctypes.c_bool,    # Value
    ctypes.c_uint8    # Quality
]
lib60870.SinglePointInformation_create.restype = ctypes.c_void_p

lib60870.SinglePointInformation_getValue.argtypes = [ctypes.c_void_p]
lib60870.SinglePointInformation_getValue.restype = ctypes.c_bool

lib60870.SinglePointInformation_getQuality.argtypes = [ctypes.c_void_p]
lib60870.SinglePointInformation_getQuality.restype = ctypes.c_uint8

# M_DP_NA_1 (Type 3): Double-point information
lib60870.DoublePointInformation_create.argtypes = [
    ctypes.c_void_p,  # Previous object
    ctypes.c_int,     # IOA
    ctypes.c_int,     # Value (0=intermediate, 1=OFF, 2=ON, 3=invalid)
    ctypes.c_uint8    # Quality
]
lib60870.DoublePointInformation_create.restype = ctypes.c_void_p

lib60870.DoublePointInformation_getValue.argtypes = [ctypes.c_void_p]
lib60870.DoublePointInformation_getValue.restype = ctypes.c_int

lib60870.DoublePointInformation_getQuality.argtypes = [ctypes.c_void_p]
lib60870.DoublePointInformation_getQuality.restype = ctypes.c_uint8

# M_ME_NA_1 (Type 9): Measured value, normalized
lib60870.MeasuredValueNormalized_create.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_float,
    ctypes.c_uint8
]
lib60870.MeasuredValueNormalized_create.restype = ctypes.c_void_p

lib60870.MeasuredValueNormalized_getValue.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueNormalized_getValue.restype = ctypes.c_float

lib60870.MeasuredValueNormalized_getQuality.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueNormalized_getQuality.restype = ctypes.c_uint8

# M_ME_NB_1 (Type 11): Measured value, scaled
lib60870.MeasuredValueScaled_create.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_uint8
]
lib60870.MeasuredValueScaled_create.restype = ctypes.c_void_p

lib60870.MeasuredValueScaled_getValue.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueScaled_getValue.restype = ctypes.c_int

lib60870.MeasuredValueScaled_getQuality.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueScaled_getQuality.restype = ctypes.c_uint8

# M_ME_NC_1 (Type 13): Measured value, short floating point
lib60870.MeasuredValueShort_create.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_float,
    ctypes.c_uint8
]
lib60870.MeasuredValueShort_create.restype = ctypes.c_void_p

lib60870.MeasuredValueShort_getValue.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueShort_getValue.restype = ctypes.c_float

lib60870.MeasuredValueShort_getQuality.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueShort_getQuality.restype = ctypes.c_uint8

# M_IT_NA_1 (Type 15): Integrated totals (Binary Counter)
lib60870.IntegratedTotals_create.argtypes = [
    ctypes.c_void_p,  # Previous object
    ctypes.c_int,     # IOA
    ctypes.c_void_p,  # BinaryCounterReading (struct pointer)
    ctypes.c_uint8    # Quality
]
lib60870.IntegratedTotals_create.restype = ctypes.c_void_p

lib60870.IntegratedTotals_getBCR.argtypes = [ctypes.c_void_p]
lib60870.IntegratedTotals_getBCR.restype = ctypes.c_void_p  # Returns BinaryCounterReading*

lib60870.BinaryCounterReading_getValue.argtypes = [ctypes.c_void_p]
lib60870.BinaryCounterReading_getValue.restype = ctypes.c_int32

lib60870.BinaryCounterReading_getSequenceNumber.argtypes = [ctypes.c_void_p]
lib60870.BinaryCounterReading_getSequenceNumber.restype = ctypes.c_int

lib60870.BinaryCounterReading_hasCarry.argtypes = [ctypes.c_void_p]
lib60870.BinaryCounterReading_hasCarry.restype = ctypes.c_bool

lib60870.BinaryCounterReading_isAdjusted.argtypes = [ctypes.c_void_p]
lib60870.BinaryCounterReading_isAdjusted.restype = ctypes.c_bool

lib60870.BinaryCounterReading_isInvalid.argtypes = [ctypes.c_void_p]
lib60870.BinaryCounterReading_isInvalid.restype = ctypes.c_bool

# Note: IntegratedTotals quality is embedded in the BCR struct via IV bit
# Good quality = isInvalid() returns False

# ============================================================================
# Time-tagged Information Objects (with CP56Time2a)
# ============================================================================

# Type 30: M_SP_TB_1 - Single Point with CP56Time2a
lib60870.SinglePointWithCP56Time2a_getTimestamp.argtypes = [ctypes.c_void_p]
lib60870.SinglePointWithCP56Time2a_getTimestamp.restype = ctypes.POINTER(sCP56Time2a)

# Type 36: M_ME_TF_1 - Measured Short Float with CP56Time2a
lib60870.MeasuredValueShortWithCP56Time2a_getTimestamp.argtypes = [ctypes.c_void_p]
lib60870.MeasuredValueShortWithCP56Time2a_getTimestamp.restype = ctypes.POINTER(sCP56Time2a)

# Type 37: M_IT_TB_1 - Integrated Totals with CP56Time2a
lib60870.IntegratedTotalsWithCP56Time2a_getTimestamp.argtypes = [ctypes.c_void_p]
lib60870.IntegratedTotalsWithCP56Time2a_getTimestamp.restype = ctypes.POINTER(sCP56Time2a)

# ============================================================================
# Control Commands
# ============================================================================

# C_SC_NA_1 (Type 45): Single command
lib60870.SingleCommand_create.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_bool,
    ctypes.c_bool,  # Select
    ctypes.c_int    # QU (qualifier)
]
lib60870.SingleCommand_create.restype = ctypes.c_void_p

# C_SE_NC_1 (Type 50): Setpoint command, short floating point
lib60870.SetpointCommandShort_create.argtypes = [
    ctypes.c_void_p,
    ctypes.c_int,
    ctypes.c_float,
    ctypes.c_bool,  # Select
    ctypes.c_int    # QL (qualifier)
]
lib60870.SetpointCommandShort_create.restype = ctypes.c_void_p

# ============================================================================
# ASDU (Application Service Data Unit) Functions
# ============================================================================

lib60870.CS101_ASDU_getTypeID.argtypes = [ctypes.c_void_p]
lib60870.CS101_ASDU_getTypeID.restype = ctypes.c_uint8

lib60870.CS101_ASDU_getCA.argtypes = [ctypes.c_void_p]
lib60870.CS101_ASDU_getCA.restype = ctypes.c_int

lib60870.CS101_ASDU_getCOT.argtypes = [ctypes.c_void_p]
lib60870.CS101_ASDU_getCOT.restype = ctypes.c_uint8

lib60870.CS101_ASDU_getNumberOfElements.argtypes = [ctypes.c_void_p]
lib60870.CS101_ASDU_getNumberOfElements.restype = ctypes.c_int

lib60870.CS101_ASDU_getElement.argtypes = [ctypes.c_void_p, ctypes.c_int]
lib60870.CS101_ASDU_getElement.restype = ctypes.c_void_p

# Information object accessors
lib60870.InformationObject_getObjectAddress.argtypes = [ctypes.c_void_p]
lib60870.InformationObject_getObjectAddress.restype = ctypes.c_int

# ============================================================================
# Quality Flags Helper Functions
# ============================================================================

def parse_quality(quality_byte):
    """Parse IEC 60870-5 quality descriptor byte"""
    return {
        'INVALID': bool(quality_byte & 0x80),      # IV - Invalid
        'NOT_TOPICAL': bool(quality_byte & 0x40),  # NT - Not topical
        'SUBSTITUTED': bool(quality_byte & 0x20),  # SB - Substituted
        'BLOCKED': bool(quality_byte & 0x10),      # BL - Blocked
        'OVERFLOW': bool(quality_byte & 0x01),     # OV - Overflow
    }

def quality_is_good(quality_byte):
    """Check if quality is good (no critical flags)"""
    return (quality_byte & 0x80) == 0  # IV bit must be 0

# ============================================================================
# Timestamp Functions
# ============================================================================

lib60870.CP56Time2a_getMillisecond.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getMillisecond.restype = ctypes.c_int

lib60870.CP56Time2a_getSecond.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getSecond.restype = ctypes.c_int

lib60870.CP56Time2a_getMinute.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getMinute.restype = ctypes.c_int

lib60870.CP56Time2a_getHour.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getHour.restype = ctypes.c_int

lib60870.CP56Time2a_getDayOfMonth.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getDayOfMonth.restype = ctypes.c_int

lib60870.CP56Time2a_getMonth.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getMonth.restype = ctypes.c_int

lib60870.CP56Time2a_getYear.argtypes = [ctypes.POINTER(sCP56Time2a)]
lib60870.CP56Time2a_getYear.restype = ctypes.c_int

# ============================================================================
# Constants
# ============================================================================

# Type IDs (common data types)
M_SP_NA_1 = 1   # Single-point information
M_DP_NA_1 = 3   # Double-point information
M_ME_NA_1 = 9   # Measured value, normalized
M_ME_NB_1 = 11  # Measured value, scaled
M_ME_NC_1 = 13  # Measured value, short floating point
M_IT_NA_1 = 15  # Integrated totals
M_SP_TB_1 = 30  # Single-point with timestamp
M_ME_TD_1 = 34  # Measured normalized with timestamp
M_ME_TE_1 = 35  # Measured scaled with timestamp
M_ME_TF_1 = 36  # Measured short float with timestamp
C_SC_NA_1 = 45  # Single command
C_DC_NA_1 = 46  # Double command
C_SE_NA_1 = 48  # Setpoint normalized
C_SE_NB_1 = 49  # Setpoint scaled
C_SE_NC_1 = 50  # Setpoint short floating point
C_IC_NA_1 = 100 # Interrogation command
C_CI_NA_1 = 101 # Counter interrogation
C_RD_NA_1 = 102 # Read command

# Cause of Transmission (COT)
COT_PERIODIC = 1
COT_BACKGROUND_SCAN = 2
COT_SPONTANEOUS = 3
COT_INITIALIZED = 4
COT_REQUEST = 5
COT_ACTIVATION = 6
COT_ACTIVATION_CON = 7
COT_DEACTIVATION = 8
COT_DEACTIVATION_CON = 9
COT_ACTIVATION_TERMINATION = 10
COT_INTERROGATED_BY_STATION = 20
COT_INTERROGATED_BY_GROUP_1 = 21
COT_INTERROGATED_BY_GROUP_2 = 22

# Quality of Interrogation
QOI_STATION = 20  # Station interrogation (all data)
QOI_GROUP_1 = 21  # Group 1 interrogation
QOI_GROUP_2 = 22  # Group 2 interrogation

# ============================================================================
# Module-Level Function Exports (for compatibility with agent code)
# ============================================================================

# Export raw DLL functions for direct use
CS104_Connection_create = lib60870.CS104_Connection_create
CS104_Connection_destroy = lib60870.CS104_Connection_destroy
CS104_Connection_connect = lib60870.CS104_Connection_connect
CS104_Connection_close = lib60870.CS104_Connection_close
CS104_Connection_setAPCIParameters = lib60870.CS104_Connection_setAPCIParameters
CS104_Connection_getAPCIParameters = lib60870.CS104_Connection_getAPCIParameters
CS104_Connection_setAppLayerParameters = lib60870.CS104_Connection_setAppLayerParameters
CS104_Connection_getAppLayerParameters = lib60870.CS104_Connection_getAppLayerParameters
CS104_Connection_setConnectTimeout = lib60870.CS104_Connection_setConnectTimeout
CS104_Connection_sendStartDT = lib60870.CS104_Connection_sendStartDT
CS104_Connection_sendStopDT = lib60870.CS104_Connection_sendStopDT
CS104_Connection_sendInterrogationCommand = lib60870.CS104_Connection_sendInterrogationCommand
CS104_Connection_sendCounterInterrogationCommand = lib60870.CS104_Connection_sendCounterInterrogationCommand
CS104_Connection_sendClockSyncCommand = lib60870.CS104_Connection_sendClockSyncCommand
CS104_Connection_sendTestCommand = lib60870.CS104_Connection_sendTestCommand
CS104_Connection_sendTestCommandWithTimestamp = lib60870.CS104_Connection_sendTestCommandWithTimestamp
CS104_Connection_sendProcessCommandEx = lib60870.CS104_Connection_sendProcessCommandEx
CS104_Connection_sendReadCommand = lib60870.CS104_Connection_sendReadCommand
CS104_Connection_sendASDU = lib60870.CS104_Connection_sendASDU
CS104_Connection_setASDUReceivedHandler = lib60870.CS104_Connection_setASDUReceivedHandler
CS104_Connection_setConnectionHandler = lib60870.CS104_Connection_setConnectionHandler
CS104_Connection_isTransmitBufferFull = lib60870.CS104_Connection_isTransmitBufferFull

# CS101 Master functions
SerialPort_create = lib60870.SerialPort_create
SerialPort_destroy = lib60870.SerialPort_destroy
SerialPort_open = lib60870.SerialPort_open
SerialPort_close = lib60870.SerialPort_close
SerialPort_write = lib60870.SerialPort_write
SerialPort_getBaudRate = lib60870.SerialPort_getBaudRate
CS101_Master_create = lib60870.CS101_Master_create
CS101_Master_destroy = lib60870.CS101_Master_destroy
CS101_Master_run = lib60870.CS101_Master_run
CS101_Master_start = lib60870.CS101_Master_start
CS101_Master_stop = lib60870.CS101_Master_stop
CS101_Master_addSlave = lib60870.CS101_Master_addSlave
CS101_Master_pollSingleSlave = lib60870.CS101_Master_pollSingleSlave
CS101_Master_useSlaveAddress = lib60870.CS101_Master_useSlaveAddress
CS101_Master_setOwnAddress = lib60870.CS101_Master_setOwnAddress
CS101_Master_sendInterrogationCommand = lib60870.CS101_Master_sendInterrogationCommand
CS101_Master_sendCounterInterrogationCommand = lib60870.CS101_Master_sendCounterInterrogationCommand
CS101_Master_sendReadCommand = lib60870.CS101_Master_sendReadCommand
CS101_Master_sendProcessCommand = lib60870.CS101_Master_sendProcessCommand
CS101_Master_sendASDU = lib60870.CS101_Master_sendASDU
CS101_Master_setASDUReceivedHandler = lib60870.CS101_Master_setASDUReceivedHandler
CS101_Master_setLinkLayerStateChanged = lib60870.CS101_Master_setLinkLayerStateChanged
CS101_Master_setRawMessageHandler = lib60870.CS101_Master_setRawMessageHandler
CS101_Master_isChannelReady = lib60870.CS101_Master_isChannelReady
CS101_Master_sendLinkLayerTestFunction = lib60870.CS101_Master_sendLinkLayerTestFunction

# Information object functions
InformationObject_getObjectAddress = lib60870.InformationObject_getObjectAddress
SinglePointInformation_getValue = lib60870.SinglePointInformation_getValue
SinglePointInformation_getQuality = lib60870.SinglePointInformation_getQuality
DoublePointInformation_getValue = lib60870.DoublePointInformation_getValue
DoublePointInformation_getQuality = lib60870.DoublePointInformation_getQuality
MeasuredValueNormalized_getValue = lib60870.MeasuredValueNormalized_getValue
MeasuredValueNormalized_getQuality = lib60870.MeasuredValueNormalized_getQuality
MeasuredValueScaled_getValue = lib60870.MeasuredValueScaled_getValue
MeasuredValueScaled_getQuality = lib60870.MeasuredValueScaled_getQuality
MeasuredValueShort_getValue = lib60870.MeasuredValueShort_getValue
MeasuredValueShort_getQuality = lib60870.MeasuredValueShort_getQuality
IntegratedTotals_getBCR = lib60870.IntegratedTotals_getBCR
BinaryCounterReading_getValue = lib60870.BinaryCounterReading_getValue
BinaryCounterReading_getSequenceNumber = lib60870.BinaryCounterReading_getSequenceNumber
BinaryCounterReading_hasCarry = lib60870.BinaryCounterReading_hasCarry
BinaryCounterReading_isAdjusted = lib60870.BinaryCounterReading_isAdjusted
BinaryCounterReading_isInvalid = lib60870.BinaryCounterReading_isInvalid

# Time-tagged type timestamp getters
SinglePointWithCP56Time2a_getTimestamp = lib60870.SinglePointWithCP56Time2a_getTimestamp
MeasuredValueShortWithCP56Time2a_getTimestamp = lib60870.MeasuredValueShortWithCP56Time2a_getTimestamp
IntegratedTotalsWithCP56Time2a_getTimestamp = lib60870.IntegratedTotalsWithCP56Time2a_getTimestamp

# CP56Time2a timestamp parsing functions
CP56Time2a_getMillisecond = lib60870.CP56Time2a_getMillisecond
CP56Time2a_getSecond = lib60870.CP56Time2a_getSecond
CP56Time2a_getMinute = lib60870.CP56Time2a_getMinute
CP56Time2a_getHour = lib60870.CP56Time2a_getHour
CP56Time2a_getDayOfMonth = lib60870.CP56Time2a_getDayOfMonth
CP56Time2a_getMonth = lib60870.CP56Time2a_getMonth
CP56Time2a_getYear = lib60870.CP56Time2a_getYear

# Control command functions
SingleCommand_create = lib60870.SingleCommand_create
SetpointCommandShort_create = lib60870.SetpointCommandShort_create

# ASDU functions
CS101_ASDU_getTypeID = lib60870.CS101_ASDU_getTypeID
CS101_ASDU_getCA = lib60870.CS101_ASDU_getCA
CS101_ASDU_getCOT = lib60870.CS101_ASDU_getCOT
CS101_ASDU_getNumberOfElements = lib60870.CS101_ASDU_getNumberOfElements
CS101_ASDU_getElement = lib60870.CS101_ASDU_getElement

print('[OK] lib60870 ctypes wrapper loaded successfully')
print(f'[INFO] DLL Path: {DLL_PATH}')
print('[INFO] IEC-104 (TCP/IP) + IEC-101 (Serial) support enabled')
