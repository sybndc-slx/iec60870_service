# IEC 60870-5 REST API Service (GPL Zone)

**License**: GNU General Public License v3.0 (GPL-3.0)  
**Purpose**: GPL-contaminated IEC 60870-5-101/104 protocol implementation isolation  
**Created**: February 24, 2026  
**Phase**: Phase 1 - GPL Zone Creation

---

## ⚠️ IMPORTANT: GPL LICENSE NOTICE

**This directory and all its contents are licensed under GPL 3.0 due to mandatory integration with lib60870.dll (GPL-3.0).**

All code, documentation, and binaries in this directory **MUST** be distributed under GPL 3.0 terms:
- ✅ Source code must be provided to anyone receiving binaries
- ✅ Modifications must also be GPL-3.0 licensed
- ✅ Cannot be integrated into proprietary closed-source software
- ✅ Must include full GPL 3.0 license text (see LICENSE_GPL3.txt when created)

**Parent Project License**: The main UXPilot DevMan Edge application (outside this directory) remains under proprietary license. This GPL isolation allows the proprietary codebase to use IEC 60870-5 functionality via REST API without GPL contamination.

---

## 📁 Directory Structure

```
iec60870_service/
├── README.md                       # This file - GPL zone documentation
├── LICENSE_GPL3.txt               # Full GPL 3.0 license text (to be created)
├── requirements.txt               # Python dependencies (to be created)
├── config.json                    # Service configuration (to be created)
├── iec60870_service.py            # Flask REST API server (to be created)
├── lib60870_wrapper.py            # ctypes bindings for lib60870.dll (to be moved)
├── iec_common.py                  # Shared IEC-101/104 parsing logic (to be moved)
│
├── lib60870_dll/                  # GPL-3.0 binary and C headers
│   ├── lib60870.dll               # Official lib60870 C library (to be moved)
│   └── headers/                   # C header files for reference
│       ├── cs101_information_objects.h
│       ├── cs101_master.h
│       ├── cs101_slave.h
│       ├── cs104_connection.h
│       ├── cs104_slave.h
│       ├── iec60870_common.h
│       ├── iec60870_master.h
│       ├── iec60870_slave.h
│       └── link_layer_parameters.h
│
└── logs/                          # Service-specific log files
    └── iec60870_service.log       # REST API request/response logs
```

---

## 🎯 Purpose & Architecture

### Why This Directory Exists

**Problem**: The main UXPilot DevMan Edge application uses lib60870.dll (GPL-3.0) for IEC 60870-5-101/104 protocol support. Directly importing GPL code into proprietary software violates GPL license terms.

**Solution**: Isolate ALL GPL-contaminated code in this separate service that communicates with the main application via REST API (HTTP). This architectural boundary ensures:
1. ✅ GPL code never imported by proprietary code (network boundary)
2. ✅ Main application remains proprietary (no GPL contamination)
3. ✅ GPL compliance achieved (this service is open-source)
4. ✅ IEC 60870-5 functionality preserved (REST API provides same features)

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│ Main Application (Proprietary License)                      │
│ ├── app.py (Flask Web Server)                               │
│ ├── device_monitor.py (Device Polling)                      │
│ └── database.py (SQLite Database)                           │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP REST API (localhost:5001)
                       │ NO GPL CONTAMINATION
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ iec60870_service/ (GPL 3.0 License) ◄── YOU ARE HERE        │
│ ├── iec60870_service.py (Flask REST API Server)             │
│ │   └── Endpoints: /api/iec101/*, /api/iec104/*             │
│ ├── lib60870_wrapper.py (ctypes bindings)                   │
│ ├── iec_common.py (ASDU parsing)                            │
│ └── lib60870_dll/lib60870.dll (GPL binary)                  │
└─────────────────────────────────────────────────────────────┘
```

**Key Principle**: The network boundary (HTTP REST API) acts as a license firewall. Proprietary code calls HTTP endpoints; GPL code processes requests and returns JSON responses. No direct code linking occurs.

---

## 🔌 REST API Endpoints (To Be Implemented)

### IEC-101 (Serial) Endpoints

**POST /api/iec101/connect**
- Request: `{device_id, com_port, baud_rate, parity, link_address, common_address, ...}`
- Response: `{success: true, message: "Connected to COM9"}`
- Action: Creates CS101_Master, opens serial port

**POST /api/iec101/poll**
- Request: `{device_id}`
- Response: `{success: true, values: {ioa: {value, quality, timestamp, cot, type_id}, ...}}`
- Action: Sends General Interrogation (GI), returns ASDU data

**POST /api/iec101/disconnect**
- Request: `{device_id}`
- Response: `{success: true, message: "Disconnected from COM9"}`
- Action: Closes serial port, destroys CS101_Master

### IEC-104 (TCP/IP) Endpoints

**POST /api/iec104/connect**
- Request: `{device_id, host, port, common_address, k, w, t0, t1, t2, t3, ...}`
- Response: `{success: true, message: "Connected to 192.168.0.180:2404"}`
- Action: Creates CS104_Connection, connects TCP socket

**POST /api/iec104/poll**
- Request: `{device_id}`
- Response: `{success: true, values: {ioa: {value, quality, timestamp, cot, type_id}, ...}}`
- Action: Sends General Interrogation (GI), returns ASDU data

**POST /api/iec104/disconnect**
- Request: `{device_id}`
- Response: `{success: true, message: "Disconnected from 192.168.0.180:2404"}`
- Action: Closes TCP socket, destroys CS104_Connection

### Health Check

**GET /health**
- Response: `{status: "healthy", service: "IEC 60870-5 REST API", version: "1.0.0", uptime_seconds: 12345}`
- Action: Returns service health status

---

## 🚀 Service Startup (Future)

```bash
# Install dependencies
cd iec60870_service
pip install -r requirements.txt

# Start REST API service (runs on localhost:5001)
python iec60870_service.py

# Test health check
curl http://localhost:5001/health
```

---

## 📊 Implementation Status

### Phase 1: GPL Zone Creation (Current)

- [x] **Task 1**: Create directory structure
  - [x] iec60870_service/ (root directory)
  - [x] iec60870_service/lib60870_dll/ (DLL container)
  - [x] iec60870_service/lib60870_dll/headers/ (C headers)
  - [x] iec60870_service/logs/ (service logs)
  - [x] .gitkeep files (preserve empty directories in git)
  - [x] README.md (this file)

- [ ] **Task 2**: Move GPL files to GPL zone
  - [ ] `git mv agent/lib60870_wrapper.py iec60870_service/`
  - [ ] `git mv agent/iec_common.py iec60870_service/`
  - [ ] `git mv lib60870_dll iec60870_service/lib60870_dll`

- [ ] **Task 3**: Update file paths
  - [ ] Edit DLL_PATH in lib60870_wrapper.py (line 13)
  - [ ] Test: `python -c "from iec60870_service.lib60870_wrapper import lib60870"`

- [ ] **Task 4**: Create service files
  - [ ] iec60870_service.py (~800 lines - Flask REST API)
  - [ ] config.json (service configuration)
  - [ ] requirements.txt (Flask, Flask-CORS)
  - [ ] LICENSE_GPL3.txt (full GPL 3.0 text)

- [ ] **Task 5**: Test service startup
  - [ ] Install dependencies
  - [ ] Start service
  - [ ] Test /health endpoint

- [ ] **Task 6**: Commit and document
  - [ ] Git commit Phase 1 changes
  - [ ] Create PHASE_1_COMPLETE.md
  - [ ] Push to remote

---

## 🔧 Technical Details

### GPL Contamination Chain

**lib60870.dll (GPL 3.0)**  
↓ Loaded via ctypes.CDLL()  
**lib60870_wrapper.py** (GPL-contaminated by direct DLL usage)  
↓ Imported by  
**iec_common.py** (GPL-contaminated - receives lib60870 objects as parameters)  
↓ Inherited by  
**iec101_agent.py / iec104_agent.py** (WILL BE REFACTORED TO USE HTTP)

**Current State** (BEFORE Phase 1):
- All contaminated files in main workspace
- Proprietary code directly imports GPL code
- ❌ GPL violation risk

**After Phase 1** (GPL Zone Created):
- All contaminated files moved to iec60870_service/
- Main app uses HTTP client (requests library)
- ✅ GPL compliance achieved

### Supported IEC 60870-5 Type IDs

| Type ID | C Constant | Description | Value Type |
|---------|------------|-------------|------------|
| 1 | M_SP_NA_1 | Single Point (Digital Input) | Boolean |
| 3 | M_DP_NA_1 | Double Point (Status Input) | 0/1/2/3 |
| 11 | M_ME_NB_1 | Scaled Value | int16 |
| 13 | M_ME_NC_1 | Short Float (IEEE 754) | float32 |
| 15 | M_IT_NA_1 | Integrated Total (Counter) | int32 |
| 30 | M_SP_TB_1 | Single Point + CP56Time2a | Boolean + timestamp |
| 36 | M_ME_TF_1 | Short Float + CP56Time2a | float32 + timestamp |
| 37 | M_IT_TB_1 | Integrated Total + CP56Time2a | int32 + timestamp |

### Quality Descriptor Flags

| Bit | Flag | Meaning |
|-----|------|---------|
| 0 | IV | Invalid - Data not reliable |
| 3 | NT | Not Topical - Data is old/stale |
| 4 | SB | Substituted - Data replaced by operator |
| 5 | BL | Blocked - Data blocked from transmission |
| 7 | OV | Overflow - Value exceeded measurement range |

---

## 📚 References

- **lib60870 GitHub**: https://github.com/mz-automation/lib60870 (Official C library)
- **IEC 60870-5-101/104 Standard**: International Electrotechnical Commission (IEC)
- **GPL 3.0 License**: https://www.gnu.org/licenses/gpl-3.0.en.html
- **Phase 0 Documentation**:
  - PHASE_0_CODE_AUDIT.md (GPL contamination analysis)
  - PHASE_0_DEPENDENCY_MAPPING.md (Import chain analysis)
  - PHASE_0_BASELINE_TEST_RESULTS.md (Current implementation baseline)
  - IEC60870_REST_API_RESTRUCTURING.md (Complete restructuring plan)

---

## 🛡️ Security Considerations

⚠️ **This service runs on localhost only** (127.0.0.1:5001)
- NOT exposed to external networks
- Accessible only from main application on same machine
- No authentication required (localhost trust model)

⚠️ **Serial Port Security** (IEC-101)
- Direct hardware access (COM ports)
- Requires OS-level permissions on Windows/Linux
- No encryption (RS-232/485 physical layer)

⚠️ **TCP Security** (IEC-104)
- Plain TCP (no TLS/SSL in lib60870.dll)
- Credentials and data transmitted unencrypted
- Recommend VPN or isolated SCADA network

---

## 📝 Development Notes

### Performance Targets (from Phase 0 Baseline)

- **HTTP Overhead**: <10ms per request (localhost)
- **IEC-101 Poll Cycle**: 270-1070ms (serial latency dominant)
- **IEC-104 Poll Cycle**: 24-114ms (TCP faster than serial)
- **Memory Usage**: <100 MB for REST API service
- **CPU Usage**: <10% baseline, <30% during polls
- **Concurrent Devices**: Support 10+ devices simultaneously

### Known Limitations (from Phase 0)

1. ⚠️ **FreyrSCADA Compatibility**: Some simulators require CA=0 for GI (not station CA)
2. ⚠️ **No Control Commands**: Only GI implemented (no C_SC_NA_1, C_DC_NA_1, C_SE_NB_1)
3. ⚠️ **No Event Subscription**: Polling-based only (no spontaneous events)
4. ⚠️ **No TLS Support**: IEC-104 TCP connections unencrypted
5. ⚠️ **Single-Threaded IEC-101**: Sequential polling (Phase 6 optimization)

### Rollback Procedure (if Phase 1-7 fails)

```bash
# Restore pre-restructuring state
git reset --hard v1.6.0-pre-rest-api

# Restore database (if needed)
Copy-Item "backups/device_configs_backup_pre_rest_api_20260224_133414.db" "device_configs.db" -Force

# Restart application
python app.py
```

---

**Last Updated**: February 24, 2026 (Phase 1 Task 1 Complete)  
**Status**: Directory structure created, awaiting GPL file migration  
**Next Step**: Phase 1 Task 2 - Move GPL files to this directory
