# IEC 60870 Service Deployment Guide

**Version**: v1.4.1  
**Date**: February 25, 2026  
**Target**: Production & Development Environments

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Installation](#installation)
3. [Configuration](#configuration)
4. [Service Startup](#service-startup)
5. [Health Check Verification](#health-check-verification)
6. [Troubleshooting](#troubleshooting)
7. [Security Considerations](#security-considerations)
8. [Monitoring Setup](#monitoring-setup)

---

## Prerequisites

### System Requirements

**Operating System**:
- Windows 10/11 or Windows Server 2019+
- Linux (Ubuntu 20.04+, RHEL 8+, Debian 11+)
- macOS 11+ (Big Sur or later)

**Hardware**:
- **CPU**: 2+ cores recommended
- **RAM**: 4 GB minimum, 8 GB recommended
- **Disk**: 10 GB free space (for logs and data)
- **Network**: Stable connection, ports 5001 (HTTP) must be available

### Software Dependencies

**Python**:
- **Version**: Python 3.12+ required
- **Verification**:
  ```powershell
  python --version
  # Should output: Python 3.12.x
  ```

**Virtual Environment**:
- **Tool**: `venv` (built-in with Python 3.12)
- **Location**: `C:\Users\[Username]\venv312\` (recommended on Windows)

**Required Python Packages**:
```
Flask==3.0.0
flask-cors==4.0.0
psutil==5.9.5
requests==2.31.0
pyserial==3.5
```

---

## Installation

### Step 1: Clone Repository

```powershell
# Windows PowerShell
cd C:\Users\[Username]\Desktop
git clone https://github.com/uxpilot/datacollector.git
cd Datacollector
```

```bash
# Linux/macOS
cd ~/projects
git clone https://github.com/uxpilot/datacollector.git
cd Datacollector
```

### Step 2: Create Virtual Environment

**Windows**:
```powershell
# Create virtual environment
python -m venv C:\Users\[Username]\venv312

# Activate venv
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Verify activation
(venv312) PS C:\Users\[Username]\Desktop\Datacollector>
```

**Linux/macOS**:
```bash
# Create virtual environment
python3.12 -m venv ~/venv312

# Activate venv
source ~/venv312/bin/activate

# Verify activation
(venv312) user@host:~/projects/Datacollector$
```

### Step 3: Install Dependencies

```powershell
# Activate venv first (see Step 2)
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Upgrade pip
python -m pip install --upgrade pip

# Install requirements
pip install -r requirements.txt

# Verify installation
pip list | Select-String "Flask|psutil|pyserial"
```

**Expected Output**:
```
Flask                  3.0.0
flask-cors             4.0.0
psutil                 5.9.5
pyserial               3.5
```

### Step 4: Install IEC 60870 Libraries

**Windows**:
```powershell
# Navigate to freyrscada directory
cd freyrscada\lib60870.NET-3.2.1\lib60870.NET\bin\Release\net462

# Verify DLLs exist
dir lib60870.NET.dll

# Return to project root
cd ..\..\..\..\..\..
```

**Linux**:
```bash
# Install lib60870-C (required for Linux)
cd freyrscada
./install_lib60870_linux.sh

# Verify installation
ldconfig -p | grep lib60870
```

### Step 5: Verify Installation

```powershell
# Activate venv
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Run verification script
python -c "from iec60870_service_manager import IEC60870ServiceManager; print('Installation OK')"
```

**Expected Output**: `Installation OK`

---

## Configuration

### Service Configuration File

**File**: `setup_config.json`

**Location**: `C:\Users\[Username]\Desktop\Datacollector\setup_config.json`

**Key Settings**:

```json
{
  "mqtt_broker": "mqtt.uxpilot.io",
  "mqtt_port": 8883,
  "mqtt_use_tls": true,
  "mqtt_username": "edge_device",
  "mqtt_password": "CHANGE_ME",
  "company_code": "SOLX123",
  "plant_code": "003baf94-4a91-4bc4-9f91-96d3ab8d8799",
  "edge_serial": "EDGE001",
  "log_level": "INFO",
  "iec60870_service_port": 5001,
  "iec60870_service_host": "127.0.0.1"
}
```

**Configuration Options**:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `mqtt_broker` | string | `"mqtt.uxpilot.io"` | MQTT broker hostname or IP |
| `mqtt_port` | integer | `8883` | MQTT broker port (8883 for TLS, 1883 for plain) |
| `mqtt_use_tls` | boolean | `true` | Enable TLS encryption |
| `mqtt_username` | string | `""` | MQTT authentication username |
| `mqtt_password` | string | `""` | MQTT authentication password |
| `company_code` | string | `""` | UNS company UUID (from UNS API) |
| `plant_code` | string | `""` | UNS plant UUID (from UNS API) |
| `edge_serial` | string | `""` | Edge device serial number |
| `log_level` | string | `"INFO"` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `iec60870_service_port` | integer | `5001` | IEC 60870 service HTTP port |
| `iec60870_service_host` | string | `"127.0.0.1"` | Service bind address (`0.0.0.0` for external access) |

### Environment-Specific Configuration

**Development**:
```json
{
  "log_level": "DEBUG",
  "iec60870_service_host": "127.0.0.1",
  "mqtt_use_tls": false
}
```

**Production**:
```json
{
  "log_level": "INFO",
  "iec60870_service_host": "0.0.0.0",
  "mqtt_use_tls": true
}
```

### Company/Plant Code Files

**Files**:
- `company_code.txt` - UNS company UUID (for MQTT topics)
- `company_name.txt` - Company display name (for UI)
- `plant_code.txt` - UNS plant UUID (for MQTT topics)
- `plant_name.txt` - Plant display name (for UI)
- `SerialNumber.txt` - Edge device serial number

**Example**:
```powershell
# Set company code
"SOLX123" | Out-File -Encoding ASCII -NoNewline company_code.txt

# Set plant code
"003baf94-4a91-4bc4-9f91-96d3ab8d8799" | Out-File -Encoding ASCII -NoNewline plant_code.txt

# Set serial number
"EDGE001" | Out-File -Encoding ASCII -NoNewline SerialNumber.txt
```

**⚠️ CRITICAL**: MQTT topics use `company_code` and `plant_code` (UUIDs), NOT names!

---

## Service Startup

### Method 1: Automatic Startup (Recommended for Production)

The IEC 60870 service is automatically managed by the main application.

```powershell
# Activate venv
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Start main application (auto-starts IEC 60870 service)
python app.py
```

**Expected Output**:
```
 * Serving Flask app 'app'
 * Debug mode: off
INFO: IEC 60870 Service Manager initialized
INFO: Starting IEC 60870 service...
INFO: Service started successfully on http://127.0.0.1:5001
```

### Method 2: Manual Startup (Development/Testing)

```powershell
# Activate venv
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Start service manually
cd iec60870_service
python iec60870_service.py
```

**Expected Output**:
```
=========================================================
     IEC 60870 Service - UXPilot DevMan Edge
=========================================================
Version: v1.4.1
Build Date: 2025-12-10
Service Port: 5001
=========================================================

INFO: Logging configured - JSON format enabled
INFO: Service starting on http://127.0.0.1:5001
 * Serving Flask app 'iec60870_service'
 * Debug mode: off
 * Running on http://127.0.0.1:5001
```

### Method 3: Service Manager API

```python
from iec60870_service_manager import get_service_manager

# Get singleton manager instance (auto-starts)
manager = get_service_manager(auto_start=True)

# Check service status
if manager.is_running():
    print(f"Service running on PID {manager.get_pid()}")
    print(f"Port: {manager.get_port()}")
else:
    print("Service not running")

# Stop service
manager.stop_service()
```

### Service Verification

**Check Process**:
```powershell
# Windows
Get-Process python | Where-Object {$_.MainWindowTitle -like "*iec60870*"}

# Linux/macOS
ps aux | grep iec60870_service.py
```

**Check Port**:
```powershell
# Windows
Test-NetConnection -ComputerName 127.0.0.1 -Port 5001

# Linux/macOS
nc -zv 127.0.0.1 5001
```

---

## Health Check Verification

### 1. Liveness Check

**Endpoint**: `GET /health/live`

**Purpose**: Verify service is responding (Kubernetes liveness probe)

```powershell
# PowerShell
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live"

# cURL
curl http://127.0.0.1:5001/health/live
```

**Expected Response** (200 OK):
```json
{
  "status": "alive",
  "timestamp": "2026-02-25T05:13:17.078Z"
}
```

**Failure Response** (503 Service Unavailable):
Service not responding or crashed.

### 2. Readiness Check

**Endpoint**: `GET /health/ready`

**Purpose**: Verify service is ready to handle traffic (Kubernetes readiness probe)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/ready"
```

**Expected Response** (200 OK):
```json
{
  "status": "ready",
  "checks": {
    "modules_loaded": true,
    "memory_ok": true,
    "cpu_ok": true
  },
  "resources": {
    "memory_mb": 47.32,
    "cpu_percent": 2.5
  },
  "timestamp": "2026-02-25T05:13:17.078Z"
}
```

**Failure Response** (503 Service Unavailable):
```json
{
  "status": "not_ready",
  "checks": {
    "modules_loaded": true,
    "memory_ok": false,
    "cpu_ok": true
  },
  "resources": {
    "memory_mb": 512.45,
    "cpu_percent": 3.2
  },
  "timestamp": "2026-02-25T05:13:17.078Z"
}
```

**Readiness Criteria**:
- Modules loaded: IEC 101/104 modules imported successfully
- Memory < 500 MB
- CPU < 90%

### 3. Comprehensive Health Check

**Endpoint**: `GET /health`

**Purpose**: Detailed service status with metrics

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
```

**Expected Response** (200 OK):
```json
{
  "status": "healthy",
  "uptime_seconds": 3600,
  "modules": {
    "iec101": "loaded",
    "iec104": "loaded"
  },
  "connections": {
    "iec101": 0,
    "iec104": 0
  },
  "resources": {
    "memory_mb": 47.32,
    "cpu_percent": 2.5
  },
  "metrics": {
    "total_requests": 156,
    "failed_requests": 3,
    "avg_latency_ms": 12.45
  },
  "timestamp": "2026-02-25T05:13:17.078Z"
}
```

### 4. Prometheus Metrics

**Endpoint**: `GET /metrics`

**Purpose**: Prometheus-compatible metrics for monitoring

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:5001/metrics"
```

**Expected Response** (200 OK, `text/plain`):
```
# HELP iec60870_service_up Service availability (1=up, 0=down)
# TYPE iec60870_service_up gauge
iec60870_service_up 1

# HELP iec60870_uptime_seconds Service uptime in seconds
# TYPE iec60870_uptime_seconds counter
iec60870_uptime_seconds 3600

# HELP iec60870_requests_total Total number of requests
# TYPE iec60870_requests_total counter
iec60870_requests_total 156

# HELP iec60870_requests_failed Total number of failed requests
# TYPE iec60870_requests_failed counter
iec60870_requests_failed 3

# HELP iec60870_request_latency_ms Average request latency
# TYPE iec60870_request_latency_ms gauge
iec60870_request_latency_ms 12.45

# HELP iec60870_memory_mb Memory usage in MB
# TYPE iec60870_memory_mb gauge
iec60870_memory_mb 47.32

# HELP iec60870_cpu_percent CPU usage percentage
# TYPE iec60870_cpu_percent gauge
iec60870_cpu_percent 2.5

# HELP iec60870_iec101_connections Active IEC 101 connections
# TYPE iec60870_iec101_connections gauge
iec60870_iec101_connections 0

# HELP iec60870_iec104_connections Active IEC 104 connections
# TYPE iec60870_iec104_connections gauge
iec60870_iec104_connections 0
```

---

## Troubleshooting

### Issue 1: Service Won't Start

**Symptom**: Service fails to start or exits immediately

**Possible Causes**:
1. Port 5001 already in use
2. Missing dependencies
3. Permission issues

**Solutions**:

**Check Port Availability**:
```powershell
# Windows
Get-NetTCPConnection -LocalPort 5001

# Linux/macOS
lsof -i :5001
```

**Kill Conflicting Process**:
```powershell
# Windows
Stop-Process -Id <PID> -Force

# Linux/macOS
kill <PID>
```

**Verify Dependencies**:
```powershell
pip install -r requirements.txt --upgrade
```

### Issue 2: Module Import Errors

**Symptom**: `ModuleNotFoundError: No module named 'flask_cors'`

**Solution**:
```powershell
# Activate venv first!
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Install missing package
pip install flask-cors

# Verify installation
python -c "import flask_cors; print('OK')"
```

### Issue 3: Connection Refused

**Symptom**: `ConnectionRefusedError: [WinError 10061] No connection could be made`

**Possible Causes**:
1. Service not running
2. Firewall blocking port 5001
3. Wrong IP address

**Solutions**:

**Check Service Status**:
```powershell
# Windows
Get-Process python

# Linux/macOS
ps aux | grep python
```

**Check Firewall** (Windows):
```powershell
# Add firewall rule
New-NetFirewallRule -DisplayName "IEC 60870 Service" -Direction Inbound -Protocol TCP -LocalPort 5001 -Action Allow
```

**Check Bind Address**:
```json
// setup_config.json
{
  "iec60870_service_host": "0.0.0.0"  // Listen on all interfaces
}
```

### Issue 4: High Memory Usage

**Symptom**: Memory usage > 500 MB

**Solutions**:

1. **Check for memory leaks**:
   ```python
   import psutil
   process = psutil.Process()
   print(f"Memory: {process.memory_info().rss / 1024 / 1024:.2f} MB")
   ```

2. **Restart service periodically** (temporary workaround)

3. **Review logs** for excessive data retention

### Issue 5: Logs Not Writing

**Symptom**: No log files in `iec60870_service/logs/`

**Solutions**:

1. **Check directory permissions**:
   ```powershell
   # Windows
   icacls iec60870_service\logs

   # Create if missing
   mkdir iec60870_service\logs -Force
   ```

2. **Check log level**:
   ```json
   // setup_config.json
   {
     "log_level": "INFO"  // Not "SILENT" or "NONE"
   }
   ```

3. **Verify handler configuration**:
   ```python
   import logging
   logger = logging.getLogger('iec60870_service')
   print(logger.handlers)  # Should show FileHandler and StreamHandler
   ```

---

## Security Considerations

### Network Security

1. **Bind to localhost only** (default):
   ```json
   {"iec60870_service_host": "127.0.0.1"}
   ```

2. **Use firewall rules** to restrict access:
   ```powershell
   # Windows - Allow only from specific IP
   New-NetFirewallRule -DisplayName "IEC 60870" -RemoteAddress 192.168.1.100 -LocalPort 5001 -Action Allow
   ```

3. **Enable TLS** for MQTT:
   ```json
   {
     "mqtt_use_tls": true,
     "mqtt_port": 8883
   }
   ```

### Authentication

**Current**: No authentication on REST API (internal service)

**Future**: Add API key authentication for external access:
```python
@app.before_request
def check_api_key():
    if request.headers.get('X-API-Key') != os.getenv('API_KEY'):
        abort(401)
```

### File Permissions

**Windows**:
```powershell
# Restrict log directory
$Acl = Get-Acl "iec60870_service\logs"
$Acl.SetAccessRuleProtection($true, $false)
Set-Acl "iec60870_service\logs" $Acl
```

**Linux**:
```bash
chmod 750 iec60870_service/logs
chown iec60870:iec60870 iec60870_service/logs
```

---

## Monitoring Setup

### Kubernetes Deployment

**Deployment YAML**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: iec60870-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app: iec60870-service
  template:
    metadata:
      labels:
        app: iec60870-service
    spec:
      containers:
      - name: iec60870-service
        image: uxpilot/iec60870-service:v1.4.1
        ports:
        - containerPort: 5001
        livenessProbe:
          httpGet:
            path: /health/live
            port: 5001
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /health/ready
            port: 5001
          initialDelaySeconds: 10
          periodSeconds: 5
          timeoutSeconds: 3
          failureThreshold: 2
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "512Mi"
            cpu: "500m"
```

### Prometheus Monitoring

**Prometheus Config** (`prometheus.yml`):
```yaml
scrape_configs:
  - job_name: 'iec60870-service'
    scrape_interval: 15s
    metrics_path: '/metrics'
    static_configs:
      - targets: ['127.0.0.1:5001']
```

### Grafana Dashboard

**Import Dashboard**: See `grafana_dashboard.json` (separate file)

**Key Metrics**:
- Request rate (requests/sec)
- Error rate (%)
- Latency (p50, p95, p99)
- Memory usage (MB)
- CPU usage (%)
- Active connections (IEC 101/104)

---

## Next Steps

After successful deployment:

1. ✅ Verify health checks
2. ✅ Configure monitoring alerts
3. ✅ Set up log aggregation
4. ✅ Test IEC 101/104 device connections
5. ✅ Review security settings
6. ✅ Document custom configurations

For troubleshooting, see [TROUBLESHOOTING_GUIDE.md](./TROUBLESHOOTING_GUIDE.md)

---

**Document Version**: 1.0  
**Author**: UXPilot DevMan Edge Team  
**Last Updated**: February 25, 2026
