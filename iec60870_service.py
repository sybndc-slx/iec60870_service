"""
IEC 60870-5 REST API Service (GPL Zone)
========================================

Flask REST API service providing HTTP interface to GPL-licensed lib60870 library.

This service isolates GPL-contaminated code (lib60870, iec_common, lib60870_wrapper)
from the proprietary main application via HTTP REST API boundary.

License: GNU GPL v3.0 (due to lib60870.dll linkage)
Author: UXPilot DevOps Team
Version: 1.0.0
Date: February 24, 2026

Architecture:
    Proprietary App (app.py) ←HTTP→ iec60870_service.py (GPL) ←ctypes→ lib60870.dll (GPL)

REST API Endpoints:
    POST /api/iec101/connect      - Connect to IEC-101 serial device
    POST /api/iec101/poll         - Poll IEC-101 device data
    POST /api/iec101/disconnect   - Disconnect IEC-101 device
    POST /api/iec104/connect      - Connect to IEC-104 TCP device
    POST /api/iec104/poll         - Poll IEC-104 device data
    POST /api/iec104/disconnect   - Disconnect IEC-104 device
    GET  /health                  - Service health check
    GET  /api/version             - Service version info

Supported Type IDs:
    - Type 1 (M_SP_NA_1): Single Point
    - Type 3 (M_DP_NA_1): Double Point
    - Type 11 (M_ME_NB_1): Measured Value (Scaled)
    - Type 13 (M_ME_NC_1): Measured Value (Float)
    - Type 15 (M_IT_NA_1): Integrated Totals (Counter)
    - Type 30 (M_SP_TB_1): Single Point with Time Tag
    - Type 36 (M_ME_TF_1): Measured Value (Float) with Time Tag
    - Type 37 (M_IT_TD_1): Integrated Totals with Time Tag

Performance Targets:
    - HTTP Overhead: <10ms per request
    - Memory Footprint: <100 MB
    - Connection Limit: 50 concurrent devices
"""

import sys
import os
import json
import logging
import traceback
from pathlib import Path
from typing import Dict, Any, Tuple
from datetime import datetime

from flask import Flask, request, jsonify
from flask_cors import CORS

# ============================================================================
# GPL Zone Imports (Safe - Same GPL License Context)
# ============================================================================
# Add iec60870_service to path for imports
service_dir = Path(__file__).parent
sys.path.insert(0, str(service_dir))

try:
    # Import GPL-licensed modules from local directory
    from iec_common import IECProtocolBase
    import lib60870_wrapper  # Test DLL loading
    IEC_MODULES_AVAILABLE = True
    print("[OK] GPL modules loaded successfully (iec_common, lib60870_wrapper)")
except ImportError as e:
    IEC_MODULES_AVAILABLE = False
    print(f"[ERROR] Failed to load GPL modules: {e}")
    traceback.print_exc()

# Import agents AFTER lib60870_wrapper is loaded
try:
    # These imports from agent/ folder - will be updated in Phase 2
    # For now, we'll create local agent classes
    pass
except Exception as e:
    print(f"[WARN] Agent import issue: {e}")

# ============================================================================
# Configuration
# ============================================================================
SERVICE_VERSION = "1.0.0"
SERVICE_NAME = "IEC 60870-5 REST API Service"
SERVICE_PORT = 5001  # Different from main app (5000)

# Load service configuration
config_path = service_dir / 'config.json'
if config_path.exists():
    with open(config_path, 'r') as f:
        SERVICE_CONFIG = json.load(f)
else:
    SERVICE_CONFIG = {
        'host': '127.0.0.1',  # localhost only (no external access)
        'port': SERVICE_PORT,
        'debug': False,
        'log_level': 'INFO',
        'max_connections': 50,
        'request_timeout': 30
    }

# ============================================================================
# Logging Configuration
# ============================================================================
log_dir = service_dir / 'logs'
log_dir.mkdir(exist_ok=True)

# Configure logging with UTF-8 encoding for file, ASCII-safe for console
file_handler = logging.FileHandler(log_dir / 'iec60870_service.log', encoding='utf-8')
file_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s'))

console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s'))

logging.basicConfig(
    level=getattr(logging, SERVICE_CONFIG.get('log_level', 'INFO')),
    handlers=[file_handler, console_handler]
)

logger = logging.getLogger('iec60870_service')

# ============================================================================
# Flask App Initialization
# ============================================================================
app = Flask(__name__)
CORS(app)  # Enable CORS for cross-origin requests

# ============================================================================
# In-Memory Agent Instances (Singleton Pattern)
# ============================================================================
# These will be initialized on first use
_iec101_agent = None
_iec104_agent = None
_agent_lock = None

def get_iec101_agent():
    """Get or create IEC-101 agent instance (singleton)"""
    global _iec101_agent
    if _iec101_agent is None:
        if not IEC_MODULES_AVAILABLE:
            raise RuntimeError("IEC modules not available - lib60870 not loaded")
        
        # Import IEC101Agent from local GPL implementation (Phase 3)
        try:
            # Phase 3: Import GPL agent from iec60870_service/ (GPL zone)
            from iec101_agent_gpl import IEC101Agent
            _iec101_agent = IEC101Agent()
            logger.info("[OK] IEC-101 GPL agent initialized")
        except ImportError as e:
            logger.error(f"[ERROR] Failed to import IEC101Agent: {e}")
            raise RuntimeError(f"IEC-101 agent not available: {e}")
    
    return _iec101_agent

def get_iec104_agent():
    """Get or create IEC-104 agent instance (singleton)"""
    global _iec104_agent
    if _iec104_agent is None:
        if not IEC_MODULES_AVAILABLE:
            raise RuntimeError("IEC modules not available - lib60870 not loaded")
        
        # Import IEC104Agent from local GPL implementation (Phase 3)
        try:
            # Phase 3: Import GPL agent from iec60870_service/ (GPL zone)
            from iec104_agent_gpl import IEC104Agent
            _iec104_agent = IEC104Agent()
            logger.info("[OK] IEC-104 GPL agent initialized")
        except ImportError as e:
            logger.error(f"[ERROR] Failed to import IEC104Agent: {e}")
            raise RuntimeError(f"IEC-104 agent not available: {e}")
    
    return _iec104_agent

# ============================================================================
# REST API Endpoints
# ============================================================================

@app.route('/health', methods=['GET'])
def health_check():
    """
    Health check endpoint
    
    Returns:
        200: Service healthy
        500: Service unhealthy (modules not loaded)
    """
    try:
        status = {
            'service': SERVICE_NAME,
            'version': SERVICE_VERSION,
            'status': 'healthy' if IEC_MODULES_AVAILABLE else 'unhealthy',
            'modules_loaded': IEC_MODULES_AVAILABLE,
            'timestamp': datetime.now().isoformat()
        }
        
        if IEC_MODULES_AVAILABLE:
            # Check agent connectivity
            status['iec101_available'] = _iec101_agent is not None
            status['iec104_available'] = _iec104_agent is not None
            
            if _iec101_agent:
                status['iec101_connections'] = len(_iec101_agent.device_contexts)
            if _iec104_agent:
                status['iec104_connections'] = len(_iec104_agent.connections)
        
        return jsonify(status), 200
    
    except Exception as e:
        logger.error(f"Health check error: {e}")
        return jsonify({
            'service': SERVICE_NAME,
            'status': 'error',
            'error': str(e)
        }), 500

@app.route('/api/version', methods=['GET'])
def get_version():
    """Get service version info"""
    return jsonify({
        'service': SERVICE_NAME,
        'version': SERVICE_VERSION,
        'build_date': '2026-02-24',
        'license': 'GPL-3.0',
        'supported_protocols': ['IEC 60870-5-101', 'IEC 60870-5-104'],
        'supported_type_ids': [1, 3, 11, 13, 15, 30, 36, 37]
    }), 200

# ============================================================================
# IEC-101 Endpoints (Serial)
# ============================================================================

@app.route('/api/iec101/connect', methods=['POST'])
def iec101_connect():
    """
    Connect to IEC-101 serial device
    
    Request Body (JSON):
        {
            "device_id": "DID123456",
            "config": {
                "serial_port": "COM3",
                "baud_rate": 9600,
                "parity": "EVEN",  # "NONE", "EVEN", "ODD"
                "stop_bits": 1,
                "data_bits": 8,
                "link_address": 1,
                "common_address": 1,
                "cot_size": 2,
                "ca_size": 2,
                "ioa_size": 3,
                "device_db_id": 123  # Database device ID
            }
        }
    
    Returns:
        200: {"success": true, "message": "Connected to COM3"}
        400: {"success": false, "error": "Missing required fields"}
        500: {"success": false, "error": "Connection error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        config = data.get('config')
        
        if not device_id or not config:
            return jsonify({
                'success': False,
                'error': 'Missing required fields: device_id, config'
            }), 400
        
        # Get IEC-101 agent
        agent = get_iec101_agent()
        
        # Connect
        logger.info(f"[CONNECT] [IEC-101 REST] Connecting device {device_id}...")
        success, message = agent.connect(device_id, config)
        
        if success:
            logger.info(f"[OK] [IEC-101 REST] {message}")
            return jsonify({'success': True, 'message': message}), 200
        else:
            logger.warning(f"[WARN] [IEC-101 REST] {message}")
            return jsonify({'success': False, 'error': message}), 500
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-101 REST] Connect error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/iec101/poll', methods=['POST'])
def iec101_poll():
    """
    Poll IEC-101 device data
    
    Request Body (JSON):
        {
            "device_id": "DID123456"
        }
    
    Returns:
        200: {
            "success": true,
            "device_id": "DID123456",
            "data": {
                "100": {
                    "value": 1.0,
                    "quality": {"IV": false, "NT": false, "SB": false, "BL": false, "OV": false},
                    "timestamp": 1708750800.123,
                    "cot": 3,
                    "type_id": 1
                },
                "200": { ... }
            },
            "timestamp": "2026-02-24T14:00:00.123456"
        }
        400: {"success": false, "error": "Missing device_id"}
        500: {"success": false, "error": "Poll error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        
        if not device_id:
            return jsonify({'success': False, 'error': 'Missing required field: device_id'}), 400
        
        # Get IEC-101 agent
        agent = get_iec101_agent()
        
        # Poll device data
        device_data = agent.poll_device(device_id)
        
        # Convert IOA keys to strings for JSON serialization
        data_dict = {str(ioa): values for ioa, values in device_data.items()}
        
        logger.debug(f"[POLL] [IEC-101 REST] Polled {len(data_dict)} data points from {device_id}")
        
        return jsonify({
            'success': True,
            'device_id': device_id,
            'data': data_dict,
            'timestamp': datetime.now().isoformat()
        }), 200
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-101 REST] Poll error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/iec101/disconnect', methods=['POST'])
def iec101_disconnect():
    """
    Disconnect IEC-101 device
    
    Request Body (JSON):
        {
            "device_id": "DID123456"
        }
    
    Returns:
        200: {"success": true, "message": "Disconnected from COM3"}
        400: {"success": false, "error": "Missing device_id"}
        500: {"success": false, "error": "Disconnect error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        
        if not device_id:
            return jsonify({'success': False, 'error': 'Missing required field: device_id'}), 400
        
        # Get IEC-101 agent
        agent = get_iec101_agent()
        
        # Disconnect
        logger.info(f"[DISCONNECT] [IEC-101 REST] Disconnecting device {device_id}...")
        success, message = agent.disconnect(device_id)
        
        if success:
            logger.info(f"[OK] [IEC-101 REST] {message}")
            return jsonify({'success': True, 'message': message}), 200
        else:
            logger.warning(f"[WARN] [IEC-101 REST] {message}")
            return jsonify({'success': False, 'error': message}), 500
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-101 REST] Disconnect error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# IEC-104 Endpoints (TCP/IP)
# ============================================================================

@app.route('/api/iec104/connect', methods=['POST'])
def iec104_connect():
    """
    Connect to IEC-104 TCP/IP device
    
    Request Body (JSON):
        {
            "device_id": "DID123457",
            "config": {
                "host": "192.168.1.100",
                "port": 2404,
                "common_address": 1,
                "cot_size": 2,
                "ca_size": 2,
                "ioa_size": 3,
                "k": 12,  # APCI parameter k (unacknowledged APDUs)
                "w": 8,   # APCI parameter w (acknowledgement window)
                "t0": 30, # Connection establishment timeout
                "t1": 15, # Send/recv timeout
                "t2": 10, # Acknowledgement timeout
                "t3": 20  # Testframe timeout
            }
        }
    
    Returns:
        200: {"success": true, "message": "Connected to 192.168.1.100:2404"}
        400: {"success": false, "error": "Missing required fields"}
        500: {"success": false, "error": "Connection error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        config = data.get('config')
        
        if not device_id or not config:
            return jsonify({
                'success': False,
                'error': 'Missing required fields: device_id, config'
            }), 400
        
        # Get IEC-104 agent
        agent = get_iec104_agent()
        
        # Connect
        logger.info(f"[CONNECT] [IEC-104 REST] Connecting device {device_id}...")
        success, message = agent.connect(device_id, config)
        
        if success:
            logger.info(f"[OK] [IEC-104 REST] {message}")
            return jsonify({'success': True, 'message': message}), 200
        else:
            logger.warning(f"[WARN] [IEC-104 REST] {message}")
            return jsonify({'success': False, 'error': message}), 500
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-104 REST] Connect error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/iec104/poll', methods=['POST'])
def iec104_poll():
    """
    Poll IEC-104 device data
    
    Request Body (JSON):
        {
            "device_id": "DID123457"
        }
    
    Returns:
        200: {
            "success": true,
            "device_id": "DID123457",
            "data": {
                "100": {
                    "value": 1.0,
                    "quality": {"IV": false, "NT": false, "SB": false, "BL": false, "OV": false},
                    "timestamp": 1708750800.123,
                    "cot": 3,
                    "type_id": 1
                },
                "200": { ... }
            },
            "timestamp": "2026-02-24T14:00:00.123456"
        }
        400: {"success": false, "error": "Missing device_id"}
        500: {"success": false, "error": "Poll error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        
        if not device_id:
            return jsonify({'success': False, 'error': 'Missing required field: device_id'}), 400
        
        # Get IEC-104 agent
        agent = get_iec104_agent()
        
        # Poll device data
        device_data = agent.poll_device(device_id)
        
        # Convert IOA keys to strings for JSON serialization
        data_dict = {str(ioa): values for ioa, values in device_data.items()}
        
        logger.debug(f"[POLL] [IEC-104 REST] Polled {len(data_dict)} data points from {device_id}")
        
        return jsonify({
            'success': True,
            'device_id': device_id,
            'data': data_dict,
            'timestamp': datetime.now().isoformat()
        }), 200
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-104 REST] Poll error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/iec104/disconnect', methods=['POST'])
def iec104_disconnect():
    """
    Disconnect IEC-104 device
    
    Request Body (JSON):
        {
            "device_id": "DID123457"
        }
    
    Returns:
        200: {"success": true, "message": "Disconnected from 192.168.1.100:2404"}
        400: {"success": false, "error": "Missing device_id"}
        500: {"success": false, "error": "Disconnect error message"}
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
        
        device_id = data.get('device_id')
        
        if not device_id:
            return jsonify({'success': False, 'error': 'Missing required field: device_id'}), 400
        
        # Get IEC-104 agent
        agent = get_iec104_agent()
        
        # Disconnect
        logger.info(f"[DISCONNECT] [IEC-104 REST] Disconnecting device {device_id}...")
        success, message = agent.disconnect(device_id)
        
        if success:
            logger.info(f"[OK] [IEC-104 REST] {message}")
            return jsonify({'success': True, 'message': message}), 200
        else:
            logger.warning(f"[WARN] [IEC-104 REST] {message}")
            return jsonify({'success': False, 'error': message}), 500
    
    except Exception as e:
        logger.error(f"[ERROR] [IEC-104 REST] Disconnect error: {e}")
        logger.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500

# ============================================================================
# Error Handlers
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({
        'success': False,
        'error': 'Endpoint not found',
        'available_endpoints': [
            'GET /health',
            'GET /api/version',
            'POST /api/iec101/connect',
            'POST /api/iec101/poll',
            'POST /api/iec101/disconnect',
            'POST /api/iec104/connect',
            'POST /api/iec104/poll',
            'POST /api/iec104/disconnect'
        ]
    }), 404

@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    logger.error(f"Internal server error: {error}")
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500

# ============================================================================
# Server Startup
# ============================================================================

def print_startup_banner():
    """Print ASCII art startup banner"""
    banner = f"""
╔══════════════════════════════════════════════════════════════════╗
║                                                                  ║
║   IEC 60870-5 REST API Service (GPL Zone)                       ║
║   Version: {SERVICE_VERSION:<54} ║
║   License: GNU GPL v3.0 (lib60870 linkage)                      ║
║                                                                  ║
║   *** GPL CONTAMINATION ZONE ***                                ║
║   This service MUST NOT be directly imported by proprietary     ║
║   code. Use HTTP REST API only.                                 ║
║                                                                  ║
║   Supported Protocols:                                          ║
║   - IEC 60870-5-101 (Serial RS-232/RS-485)                      ║
║   - IEC 60870-5-104 (TCP/IP)                                    ║
║                                                                  ║
║   Supported Type IDs:                                           ║
║   - 1, 3, 11, 13, 15, 30, 36, 37                                ║
║                                                                  ║
║   REST API Endpoints:                                           ║
║   - GET  /health                                                ║
║   - GET  /api/version                                           ║
║   - POST /api/iec101/connect                                    ║
║   - POST /api/iec101/poll                                       ║
║   - POST /api/iec101/disconnect                                 ║
║   - POST /api/iec104/connect                                    ║
║   - POST /api/iec104/poll                                       ║
║   - POST /api/iec104/disconnect                                 ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
    """
    print(banner)

if __name__ == '__main__':
    print_startup_banner()
    
    # Check module availability
    if not IEC_MODULES_AVAILABLE:
        logger.error("[ERROR] IEC modules not available - service will have limited functionality")
        logger.error("[ERROR] Check that lib60870.dll is present in lib60870_dll/ directory")
    else:
        logger.info("[OK] IEC modules loaded successfully")
    
    # Start Flask server
    host = SERVICE_CONFIG.get('host', '127.0.0.1')
    port = SERVICE_CONFIG.get('port', SERVICE_PORT)
    debug = SERVICE_CONFIG.get('debug', False)
    
    logger.info(f"[START] Starting IEC 60870-5 REST API Service on {host}:{port}")
    logger.info(f"[INFO] Logs: {log_dir / 'iec60870_service.log'}")
    
    try:
        app.run(
            host=host,
            port=port,
            debug=debug,
            threaded=True,  # Handle concurrent requests
            use_reloader=False  # Disable reloader to prevent duplicate agents
        )
    except Exception as e:
        logger.error(f"[ERROR] Failed to start service: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)
