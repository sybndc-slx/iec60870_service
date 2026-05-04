"""
IEC 60870-5 Common Protocol Logic
==================================

Shared Application Layer ASDU parsing for IEC-101 and IEC-104.

This module contains protocol logic that is IDENTICAL between IEC-101 (Serial)
and IEC-104 (TCP/IP), following the DRY principle.

Scope:
- ASDU structure parsing (Type ID, COT, CA, IOA)
- Quality descriptor bit decoding
- Data type conversions
- Protocol constants
- Command construction (GI, clock sync)

NOT included (transport-specific):
- Serial port handling (IEC-101 only)
- TCP socket handling (IEC-104 only)
- Link layer state machines (IEC-101 only)
- Connection lifecycle management

Supported ASDU Types (as per specification):
- M_SP_NA_1 (1): Single Point Information
- M_DP_NA_1 (3): Double Point Information
- M_ME_NB_1 (11): Measured Value, Scaled
- M_ME_NC_1 (13): Measured Value, Short Floating Point
- M_IT_NA_1 (15): Integrated Totals (Counters)

Author: UXPilot DevOps Team
Version: 2.0.0 (IEC-101/104 Protocol Split)
"""

import logging
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)

# ==================== PROTOCOL CONSTANTS ====================

# Type IDs (ASDU Type Identification)
M_SP_NA_1 = 1    # Single-point information
M_DP_NA_1 = 3    # Double-point information
M_ME_NB_1 = 11   # Measured value, scaled
M_ME_NC_1 = 13   # Measured value, short floating point
M_IT_NA_1 = 15   # Integrated totals (counter)
M_SP_TB_1 = 30   # Single-point information with time tag CP56Time2a
M_ME_TF_1 = 36   # Measured value, short floating point with time tag CP56Time2a
M_IT_TB_1 = 37   # Integrated totals with time tag CP56Time2a

# Control Type IDs (Commands)
C_SC_NA_1 = 45   # Single command
C_DC_NA_1 = 46   # Double command
C_IC_NA_1 = 100  # General Interrogation (GI)
C_CI_NA_1 = 101  # Counter Interrogation (for Type 15 counters)
C_CS_NA_1 = 103  # Clock synchronization

# Cause of Transmission (COT)
COT_PERIODIC = 1          # Periodic update
COT_SPONTANEOUS = 3       # Spontaneous data change
COT_ACTIVATION = 6        # Activation (command response)
COT_ACTIVATION_CON = 7    # Activation confirmation
COT_DEACTIVATION = 8      # Deactivation
COT_INTERROGATED_BY_STATION = 20  # General Interrogation response
COT_UNKNOWN_TYPE_ID = 44  # Unknown Type ID error
COT_UNKNOWN_COT = 45      # Unknown COT error
COT_UNKNOWN_CA = 46       # Unknown Common Address error
COT_UNKNOWN_IOA = 47      # Unknown IOA error

# Quality Descriptor Flags
QDS_INVALID = 0x80        # IV - Invalid
QDS_NOT_TOPICAL = 0x40    # NT - Not Topical
QDS_SUBSTITUTED = 0x20    # SB - Substituted
QDS_BLOCKED = 0x10        # BL - Blocked
QDS_OVERFLOW = 0x01       # OV - Overflow

# Supported Type IDs for validation
SUPPORTED_TYPE_IDS = [
    M_SP_NA_1,   # Type 1: Single Point
    M_DP_NA_1,   # Type 3: Double Point
    M_ME_NB_1,   # Type 11: Scaled Value
    M_ME_NC_1,   # Type 13: Float Value
    M_IT_NA_1,   # Type 15: Integrated Totals (Counters)
    M_SP_TB_1,   # Type 30: Single Point with CP56Time2a
    M_ME_TF_1,   # Type 36: Float Value with CP56Time2a
    M_IT_TB_1,   # Type 37: Integrated Totals with CP56Time2a
    C_IC_NA_1,   # Type 100: General Interrogation (command ACK)
    C_CI_NA_1    # Type 101: Counter Interrogation (command ACK)
]


# ==================== BASE CLASS ====================

class IECProtocolBase:
    """
    Base class for IEC-101 and IEC-104 agents
    
    Provides shared ASDU parsing and quality descriptor decoding.
    Subclasses (IEC101Agent, IEC104Agent) implement transport-specific connection logic.
    """
    
    def __init__(self):
        """Initialize base protocol handler"""
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def parse_asdu_type_id(self, type_id: int) -> bool:
        """
        Validate Type ID is supported
        
        Args:
            type_id: ASDU Type ID
            
        Returns:
            True if supported, False otherwise
        """
        if type_id not in SUPPORTED_TYPE_IDS:
            self.logger.warning(f"⚠️ Unsupported ASDU Type ID: {type_id} (not in scope)")
            return False
        return True
    
    def parse_information_object_m_sp_na_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_SP_NA_1 (Type 1): Single Point Information
        
        Values:
        - 0 = OFF
        - 1 = ON
        
        Args:
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Dict with value (str: "OFF" or "ON"), quality (str), quality_flags (dict)
        """
        try:
            # Use correct function for Single Point (not MeasuredValueShort!)
            value = lib60870.SinglePointInformation_getValue(io)  # Returns bool (0 or 1)
            quality = lib60870.SinglePointInformation_getQuality(io)
            
            # Convert to readable text (like Double Point does)
            result = {
                'value': "ON" if value else "OFF",  # Display as ON/OFF instead of 1/0
                'quality': self.quality_to_string(quality),
                'quality_flags': self.parse_quality_byte(quality),
                'quality_byte': quality
            }
            
            self.logger.debug(f"✅ M_SP_NA_1 parsed: value={result['value']}, quality={result['quality']}")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ M_SP_NA_1 parsing error: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None
    
    def parse_information_object_m_dp_na_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_DP_NA_1 (Type 3): Double Point Information
        
        States:
        - 0: INTERMEDIATE
        - 1: OFF
        - 2: ON
        - 3: INDETERMINATE
        
        Args:
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Dict with value (str), quality (str), quality_flags (dict)
        """
        try:
            value = lib60870.DoublePointInformation_getValue(io)  # 0-3
            quality = lib60870.DoublePointInformation_getQuality(io)
            
            states = ["INTERMEDIATE", "OFF", "ON", "INDETERMINATE"]
            
            return {
                'value': states[value] if 0 <= value < 4 else f"UNKNOWN_{value}",
                'quality': self.quality_to_string(quality),
                'quality_flags': self.parse_quality_byte(quality),
                'quality_byte': quality
            }
        except Exception as e:
            self.logger.error(f"❌ M_DP_NA_1 parsing error: {e}")
            return None
    
    def parse_information_object_m_me_nb_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_ME_NB_1 (Type 11): Measured Value, Scaled
        
        Range: -32768 to +32767 (signed 16-bit integer)
        
        Args:
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Dict with value (int), quality (str), quality_flags (dict)
        """
        try:
            value = lib60870.MeasuredValueScaled_getValue(io)  # int16
            quality = lib60870.MeasuredValueScaled_getQuality(io)
            
            return {
                'value': int(value),
                'quality': self.quality_to_string(quality),
                'quality_flags': self.parse_quality_byte(quality),
                'quality_byte': quality
            }
        except Exception as e:
            self.logger.error(f"❌ M_ME_NB_1 parsing error: {e}")
            return None
    
    def parse_information_object_m_me_nc_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_ME_NC_1 (Type 13): Measured Value, Short Floating Point
        
        IEEE 754 32-bit float, formatted to MAX 4 decimal places
        
        Args:
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Dict with value (float, 4 decimals), quality (str), quality_flags (dict)
        """
        try:
            raw_value = lib60870.MeasuredValueShort_getValue(io)  # float32
            quality = lib60870.MeasuredValueShort_getQuality(io)
            
            # Format to 4 decimals (ASDU specification requirement)
            formatted_value = round(raw_value, 4)
            
            return {
                'value': formatted_value,
                'quality': self.quality_to_string(quality),
                'quality_flags': self.parse_quality_byte(quality),
                'quality_byte': quality
            }
        except Exception as e:
            self.logger.error(f"❌ M_ME_NC_1 parsing error: {e}")
            return None
    
    def parse_information_object_m_it_na_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_IT_NA_1 (Type 15): Integrated Totals (Counter)
        
        Binary Counter Reading (BCR) structure:
        - Counter Value: 32-bit signed integer
        - Sequence Number: 0-31 (bits 0-4 of byte 5)
        - Carry (CY): Counter overflow flag (bit 5)
        - Adjusted (CA): Counter was reset/adjusted (bit 6)
        - Invalid (IV): Data quality invalid (bit 7)
        
        Args:
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Dict with value (int), quality (str), quality_flags (dict), sequence (int)
        """
        try:
            # Get BinaryCounterReading struct from IntegratedTotals
            bcr = lib60870.IntegratedTotals_getBCR(io)
            
            # Extract counter value (32-bit signed integer)
            value = lib60870.BinaryCounterReading_getValue(bcr)
            
            # Extract sequence number (0-31)
            sequence = lib60870.BinaryCounterReading_getSequenceNumber(bcr)
            
            # Extract quality flags
            has_carry = lib60870.BinaryCounterReading_hasCarry(bcr)
            is_adjusted = lib60870.BinaryCounterReading_isAdjusted(bcr)
            is_invalid = lib60870.BinaryCounterReading_isInvalid(bcr)
            
            # Determine quality based on IV (Invalid) bit
            # In IEC 60870-5-101, IV=1 means data is invalid
            quality = 0x80 if is_invalid else 0x00  # 0x80 = Invalid bit set
            
            quality_flags = {
                'invalid': is_invalid,
                'carry': has_carry,  # Counter overflow
                'adjusted': is_adjusted,  # Counter was reset/adjusted
                'sequence': sequence
            }
            
            return {
                'value': int(value),
                'quality': 'Bad' if is_invalid else 'Good',
                'quality_flags': quality_flags,
                'quality_byte': quality,
                'sequence': sequence
            }
        except Exception as e:
            self.logger.error(f"❌ M_IT_NA_1 parsing error: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None
    
    def parse_cp56time2a_to_iso(self, timestamp_ptr, lib60870) -> Optional[str]:
        """
        Parse CP56Time2a timestamp to ISO 8601 format
        
        Args:
            timestamp_ptr: ctypes POINTER to sCP56Time2a struct
            lib60870: Library module reference
            
        Returns:
            ISO datetime string "YYYY-MM-DDTHH:MM:SS.mmm" or None if invalid
        """
        if not timestamp_ptr:
            return None
        
        try:
            millisecond = lib60870.CP56Time2a_getMillisecond(timestamp_ptr)
            second = lib60870.CP56Time2a_getSecond(timestamp_ptr)
            minute = lib60870.CP56Time2a_getMinute(timestamp_ptr)
            hour = lib60870.CP56Time2a_getHour(timestamp_ptr)
            day = lib60870.CP56Time2a_getDayOfMonth(timestamp_ptr)
            month = lib60870.CP56Time2a_getMonth(timestamp_ptr)
            year = lib60870.CP56Time2a_getYear(timestamp_ptr)
            
            # Build ISO 8601 timestamp: YYYY-MM-DDTHH:MM:SS.mmm
            iso_timestamp = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}.{millisecond:03d}"
            return iso_timestamp
        except Exception as e:
            self.logger.error(f"❌ CP56Time2a parsing error: {e}")
            return None
    
    def parse_information_object_m_sp_tb_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_SP_TB_1 (Type 30): Single-point information with time tag CP56Time2a
        
        Structure:
        - Single Point (on/off state): 1 byte
        - Quality Descriptor: 1 byte
        - CP56Time2a timestamp: 7 bytes
        
        Returns:
            {
                'value': bool,
                'quality': str ('Good', 'Bad', etc.),
                'quality_flags': dict,
                'quality_byte': int,
                'server_timestamp': str (ISO format)
            }
        """
        try:
            # Get value (reuse existing Single Point parser logic)
            value = lib60870.SinglePointInformation_getValue(io)
            
            # Get quality descriptor
            quality = lib60870.SinglePointInformation_getQuality(io)
            quality_str = self.quality_to_string(quality)
            quality_flags = self.parse_quality_byte(quality)
            
            # Get timestamp
            timestamp_ptr = lib60870.SinglePointWithCP56Time2a_getTimestamp(io)
            server_timestamp = self.parse_cp56time2a_to_iso(timestamp_ptr, lib60870)
            
            return {
                'value': "ON" if value else "OFF",  # String format like Type 1
                'quality': quality_str,
                'quality_flags': quality_flags,
                'quality_byte': quality,
                'server_timestamp': server_timestamp
            }
        except Exception as e:
            self.logger.error(f"❌ M_SP_TB_1 parsing error: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None
    
    def parse_information_object_m_me_tf_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_ME_TF_1 (Type 36): Measured value, short floating point with time tag CP56Time2a
        
        Structure:
        - Float value: 4 bytes (IEEE 754 single precision)
        - Quality Descriptor: 1 byte
        - CP56Time2a timestamp: 7 bytes
        
        Returns:
            {
                'value': float,
                'quality': str ('Good', 'Bad', etc.),
                'quality_flags': dict,
                'quality_byte': int,
                'server_timestamp': str (ISO format)
            }
        """
        try:
            # Get value (reuse existing Float parser logic)
            value = lib60870.MeasuredValueShort_getValue(io)
            value = round(value, 4)  # Round to 4 decimal places
            
            # Get quality descriptor
            quality = lib60870.MeasuredValueShort_getQuality(io)
            quality_str = self.quality_to_string(quality)
            quality_flags = self.parse_quality_byte(quality)
            
            # Get timestamp
            timestamp_ptr = lib60870.MeasuredValueShortWithCP56Time2a_getTimestamp(io)
            server_timestamp = self.parse_cp56time2a_to_iso(timestamp_ptr, lib60870)
            
            return {
                'value': value,
                'quality': quality_str,
                'quality_flags': quality_flags,
                'quality_byte': quality,
                'server_timestamp': server_timestamp
            }
        except Exception as e:
            self.logger.error(f"❌ M_ME_TF_1 parsing error: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None
    
    def parse_information_object_m_it_tb_1(self, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse M_IT_TB_1 (Type 37): Integrated totals with time tag CP56Time2a
        
        Structure:
        - Binary Counter Reading (BCR): 5 bytes
          - Counter value: 4 bytes (signed 32-bit)
          - Sequence + flags: 1 byte
        - CP56Time2a timestamp: 7 bytes
        
        Returns:
            {
                'value': int,
                'quality': str ('Good', 'Bad', etc.),
                'quality_flags': dict,
                'quality_byte': int,
                'sequence': int,
                'server_timestamp': str (ISO format)
            }
        """
        try:
            # Get Binary Counter Reading (reuse existing BCR logic)
            bcr = lib60870.IntegratedTotals_getBCR(io)
            if not bcr:
                self.logger.error("❌ Failed to get BCR from Type 37 object")
                return None
            
            # Extract counter value
            value = lib60870.BinaryCounterReading_getValue(bcr)
            
            # Extract BCR flags
            sequence = lib60870.BinaryCounterReading_getSequenceNumber(bcr)
            has_carry = lib60870.BinaryCounterReading_hasCarry(bcr)
            is_adjusted = lib60870.BinaryCounterReading_isAdjusted(bcr)
            is_invalid = lib60870.BinaryCounterReading_isInvalid(bcr)
            
            # Build quality string based on BCR flags
            quality_issues = []
            if is_invalid:
                quality_issues.append("Invalid")
            if has_carry:
                quality_issues.append("Carry")
            if is_adjusted:
                quality_issues.append("Adjusted")
            
            quality = "Bad" if is_invalid else "Good"
            if quality_issues:
                quality = ", ".join(quality_issues)
            
            quality_flags = {
                'invalid': is_invalid,
                'carry': has_carry,
                'adjusted': is_adjusted,
                'sequence': sequence
            }
            
            # Get timestamp
            timestamp_ptr = lib60870.IntegratedTotalsWithCP56Time2a_getTimestamp(io)
            server_timestamp = self.parse_cp56time2a_to_iso(timestamp_ptr, lib60870)
            
            return {
                'value': value,
                'quality': quality,
                'quality_flags': quality_flags,
                'quality_byte': 0x80 if is_invalid else 0x00,  # Map invalid to QDS_INVALID
                'sequence': sequence,
                'server_timestamp': server_timestamp
            }
        except Exception as e:
            self.logger.error(f"❌ M_IT_TB_1 parsing error: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return None
    
    def parse_information_object(self, type_id: int, io: Any, lib60870) -> Optional[Dict[str, Any]]:
        """
        Parse Information Object based on Type ID
        
        Args:
            type_id: ASDU Type ID
            io: InformationObject from lib60870
            lib60870: Library module reference
            
        Returns:
            Parsed data dict or None if unsupported/error
        """
        if not self.parse_asdu_type_id(type_id):
            return None
        
        # Dispatch to specific parser
        if type_id == M_SP_NA_1:
            return self.parse_information_object_m_sp_na_1(io, lib60870)
        elif type_id == M_DP_NA_1:
            return self.parse_information_object_m_dp_na_1(io, lib60870)
        elif type_id == M_ME_NB_1:
            return self.parse_information_object_m_me_nb_1(io, lib60870)
        elif type_id == M_ME_NC_1:
            return self.parse_information_object_m_me_nc_1(io, lib60870)
        elif type_id == M_IT_NA_1:
            return self.parse_information_object_m_it_na_1(io, lib60870)
        elif type_id == M_SP_TB_1:
            return self.parse_information_object_m_sp_tb_1(io, lib60870)
        elif type_id == M_ME_TF_1:
            return self.parse_information_object_m_me_tf_1(io, lib60870)
        elif type_id == M_IT_TB_1:
            return self.parse_information_object_m_it_tb_1(io, lib60870)
        elif type_id in [C_IC_NA_1, C_CI_NA_1]:
            # Type 100/101 are command acknowledgments - don't parse as data
            self.logger.debug(f"✅ Command acknowledgment Type {type_id} received")
            return None
        else:
            self.logger.warning(f"⚠️ Type ID {type_id} in scope but no parser implemented")
            return None
    
    def quality_to_string(self, quality_byte: int) -> str:
        """
        Convert quality descriptor byte to human-readable string
        
        Quality Byte Flags (IEC 60870-5 standard):
        - 0x80 (128): IV - Invalid
        - 0x40 (64): NT - Not Topical (old data)
        - 0x20 (32): SB - Substituted (manual entry)
        - 0x10 (16): BL - Blocked (forced value)
        - 0x01 (1): OV - Overflow (value out of range)
        
        Args:
            quality_byte: Quality descriptor byte (0-255)
            
        Returns:
            "Good" if quality_byte == 0, else pipe-separated flags
        """
        if quality_byte == 0:
            return "Good"
        
        flags = []
        if quality_byte & QDS_INVALID:
            flags.append("INVALID")
        if quality_byte & QDS_NOT_TOPICAL:
            flags.append("NOT_TOPICAL")
        if quality_byte & QDS_SUBSTITUTED:
            flags.append("SUBSTITUTED")
        if quality_byte & QDS_BLOCKED:
            flags.append("BLOCKED")
        if quality_byte & QDS_OVERFLOW:
            flags.append("OVERFLOW")
        
        return "|".join(flags) if flags else f"QUALITY_0x{quality_byte:02X}"
    
    def parse_quality_byte(self, quality_byte: int) -> Dict[str, int]:
        """
        Parse quality descriptor byte into individual flag dictionary
        
        Args:
            quality_byte: Quality descriptor byte (0-255)
            
        Returns:
            Dict with keys: invalid, not_topical, substituted, blocked, overflow (0 or 1)
        """
        return {
            'invalid': 1 if (quality_byte & QDS_INVALID) else 0,
            'not_topical': 1 if (quality_byte & QDS_NOT_TOPICAL) else 0,
            'substituted': 1 if (quality_byte & QDS_SUBSTITUTED) else 0,
            'blocked': 1 if (quality_byte & QDS_BLOCKED) else 0,
            'overflow': 1 if (quality_byte & QDS_OVERFLOW) else 0
        }
    
    def format_float_value(self, value: float, decimals: int = 4) -> str:
        """
        Format float value to specified decimal places, removing trailing zeros
        
        Args:
            value: Float value to format
            decimals: Max decimal places (default 4 per IEC spec)
            
        Returns:
            Formatted string
        """
        formatted = f"{value:.{decimals}f}".rstrip('0').rstrip('.')
        return formatted
    
    def build_general_interrogation_command(self, ca: int, qoi: int = 20) -> Dict[str, Any]:
        """
        Build General Interrogation (GI) command parameters
        
        Args:
            ca: Common Address (use 0 for broadcast, or configured CA)
            qoi: Qualifier of Interrogation (20 = station interrogation)
            
        Returns:
            Dict with command parameters
        """
        return {
            'type_id': C_IC_NA_1,
            'ca': ca,
            'cot': COT_ACTIVATION,
            'ioa': 0,  # Not used for GI
            'qoi': qoi
        }
    
    def is_quality_good(self, quality_byte: int) -> bool:
        """
        Check if quality is good (no flags set)
        
        Args:
            quality_byte: Quality descriptor byte
            
        Returns:
            True if quality_byte == 0 (Good), False otherwise
        """
        return quality_byte == 0
