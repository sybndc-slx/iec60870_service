# IEC 60870 Service - Troubleshooting Guide

**Version**: v1.4.1  
**Date**: February 25, 2026  
**Purpose**: Common issues, solutions, and diagnostic procedures

---

## Table of Contents

1. [Quick Diagnostics](#quick-diagnostics)
2. [Startup Issues](#startup-issues)
3. [Connection Problems](#connection-problems)
4. [Performance Issues](#performance-issues)
5. [Logging Issues](#logging-issues)
6. [Correlation ID Tracing](#correlation-id-tracing)
7. [Memory Leaks](#memory-leaks)
8. [Service Restart Procedures](#service-restart-procedures)

---

## Quick Diagnostics

### Health Check Matrix

Run these commands to quickly diagnose service health:

```powershell
# 1. Check service is running
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live"
# Expected: {"status": "alive"}

# 2. Check service is ready
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/ready"
# Expected: {"status": "ready"}

# 3. Check detailed health
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
# Expected: {"status": "healthy", ...}

# 4. Check metrics
Invoke-WebRequest -Uri "http://127.0.0.1:5001/metrics"
# Expected: Prometheus metrics text
```

### Log Inspection

```powershell
# View last 50 lines of log
Get-Content iec60870_service\logs\iec60870_service.log -Tail 50

# Search for errors
Get-Content iec60870_service\logs\iec60870_service.log | Select-String "ERROR|CRITICAL"

# Follow logs in real-time
Get-Content iec60870_service\logs\iec60870_service.log -Wait -Tail 20
```

### Process Check

```powershell
# Windows - Find IEC 60870 service process
Get-Process python | Where-Object {$_.Path -like "*venv312*"}

# Check memory usage
Get-Process python | Select-Object Name, CPU, @{Name="Memory(MB)";Expression={$_.WS / 1MB}}

# Check listening ports
Get-NetTCPConnection -LocalPort 5001 -State Listen
```

---

## Startup Issues

### Issue 1: Port Already in Use

**Symptom**:
```
OSError: [WinError 10048] Only one usage of each socket address (protocol/network address/port) is normally permitted
```

**Diagnosis**:
```powershell
# Find process using port 5001
Get-NetTCPConnection -LocalPort 5001 | Select-Object OwningProcess
$pid = (Get-NetTCPConnection -LocalPort 5001).OwningProcess
Get-Process -Id $pid
```

**Solution 1 - Kill conflicting process**:
```powershell
Stop-Process -Id $pid -Force
```

**Solution 2 - Change port**:
```json
// setup_config.json
{
  "iec60870_service_port": 5002
}
```

**Solution 3 - Wait for port release** (if process is shutting down):
```powershell
# Wait 5 seconds
Start-Sleep -Seconds 5
# Try starting service again
```

### Issue 2: ModuleNotFoundError

**Symptom**:
```
ModuleNotFoundError: No module named 'flask_cors'
```

**Diagnosis**:
```powershell
# Check if venv is activated
Get-ChildItem Env:VIRTUAL_ENV
# Should show: C:\Users\[Username]\venv312

# List installed packages
pip list | Select-String "flask"
```

**Solution**:
```powershell
# Activate venv
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"

# Install missing packages
pip install -r requirements.txt

# Verify installation
python -c "import flask_cors; print('OK')"
```

### Issue 3: Import Error - lib60870.NET.dll

**Symptom**:
```
System.DllNotFoundException: Unable to load DLL 'lib60870.NET.dll'
```

**Diagnosis**:
```powershell
# Check if DLL exists
Test-Path "freyrscada\lib60870.NET-3.2.1\lib60870.NET\bin\Release\net462\lib60870.NET.dll"
```

**Solution - Windows**:
```powershell
# Copy DLL to service directory
Copy-Item "freyrscada\lib60870.NET-3.2.1\lib60870.NET\bin\Release\net462\lib60870.NET.dll" `
          -Destination "iec60870_service\"

# Add to PATH
$env:PATH += ";$PWD\freyrscada\lib60870.NET-3.2.1\lib60870.NET\bin\Release\net462"
```

**Solution - Linux**:
```bash
# Install lib60870-C
cd freyrscada
./install_lib60870_linux.sh

# Update LD_LIBRARY_PATH
export LD_LIBRARY_PATH=/usr/local/lib:$LD_LIBRARY_PATH
```

### Issue 4: Permission Denied

**Symptom**:
```
PermissionError: [Errno 13] Permission denied: 'iec60870_service/logs/iec60870_service.log'
```

**Diagnosis**:
```powershell
# Check file permissions
icacls iec60870_service\logs\iec60870_service.log

# Check directory permissions
icacls iec60870_service\logs
```

**Solution - Windows**:
```powershell
# Grant full control to current user
icacls iec60870_service\logs /grant "$env:USERNAME:(OI)(CI)F" /T

# Remove read-only attribute
attrib -r iec60870_service\logs\*.* /s
```

**Solution - Linux**:
```bash
# Change ownership
sudo chown -R $USER:$USER iec60870_service/logs

# Set permissions
chmod 750 iec60870_service/logs
chmod 640 iec60870_service/logs/*.log
```

---

## Connection Problems

### Issue 1: Connection Refused

**Symptom**:
```
requests.exceptions.ConnectionError: HTTPConnectionPool(host='127.0.0.1', port=5001): 
Max retries exceeded with url: /health (Caused by NewConnectionError('<urllib3.connection.HTTPConnection object at 0x...>: 
Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it'))
```

**Diagnosis**:
```powershell
# Step 1: Check if service is running
Get-Process python | Where-Object {$_.Path -like "*venv312*"}

# Step 2: Check if port is listening
Test-NetConnection -ComputerName 127.0.0.1 -Port 5001

# Step 3: Check service logs
Get-Content iec60870_service\logs\iec60870_service.log -Tail 50
```

**Solution 1 - Service not running**:
```powershell
# Start service manually
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"
cd iec60870_service
python iec60870_service.py
```

**Solution 2 - Firewall blocking**:
```powershell
# Add firewall rule (run as Administrator)
New-NetFirewallRule -DisplayName "IEC 60870 Service" `
                    -Direction Inbound `
                    -Protocol TCP `
                    -LocalPort 5001 `
                    -Action Allow
```

**Solution 3 - Service crashed on startup**:
```powershell
# Check error logs
Get-Content iec60870_service\logs\iec60870_service.log | Select-String "ERROR|CRITICAL"

# Start with verbose logging
$env:LOG_LEVEL = "DEBUG"
python iec60870_service.py
```

### Issue 2: Timeout Errors

**Symptom**:
```
requests.exceptions.ReadTimeout: HTTPConnectionPool(host='127.0.0.1', port=5001): 
Read timed out. (read timeout=5)
```

**Diagnosis**:
```powershell
# Check service response time
Measure-Command { Invoke-RestMethod -Uri "http://127.0.0.1:5001/health" }

# Check CPU usage
Get-Process python | Select-Object CPU, @{Name="Memory(MB)";Expression={$_.WS / 1MB}}

# Check metrics for slow endpoints
Invoke-RestMethod -Uri "http://127.0.0.1:5001/metrics"
```

**Solution 1 - Increase client timeout**:
```python
import requests
response = requests.get('http://127.0.0.1:5001/health', timeout=30)
```

**Solution 2 - Service overloaded**:
```powershell
# Restart service
# (See Service Restart Procedures section)

# Reduce load (disable expensive features)
# Edit setup_config.json to reduce polling frequency
```

**Solution 3 - Deadlock/hang**:
```powershell
# Get thread dump (Linux)
kill -QUIT <pid>

# Force kill and restart (Windows)
Stop-Process -Name python -Force
python iec60870_service.py
```

### Issue 3: 503 Service Unavailable

**Symptom**:
```
HTTP 503: {"status": "not_ready", "checks": {"memory_ok": false}}
```

**Diagnosis**:
```powershell
# Check readiness details
$response = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/ready"
$response | ConvertTo-Json

# Check resource usage
$response.resources
```

**Solution - Memory exceeded**:
```powershell
# Restart service to free memory
# (See Service Restart Procedures section)

# Increase memory limit (if legitimate usage)
# Edit iec60870_service.py:
# MEMORY_LIMIT_MB = 1000  # Increase from 500 MB
```

**Solution - CPU exceeded**:
```powershell
# Check for runaway loops
Get-Process python | Select-Object CPU

# Restart service
# (See Service Restart Procedures section)
```

---

## Performance Issues

### Issue 1: High Latency

**Symptom**: Response times > 100ms

**Diagnosis**:
```powershell
# Check average latency
$metrics = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
$metrics.metrics.avg_latency_ms

# Check slow endpoints from logs
Get-Content iec60870_service\logs\iec60870_service.log | 
  Select-String "latency_ms" | 
  Select-String -Pattern '"latency_ms"\s*:\s*([0-9]+\.[0-9]+)' |
  ForEach-Object { if ($_.Line -match '([0-9]+\.[0-9]+)') { [double]$matches[1] } } |
  Measure-Object -Average -Maximum
```

**Solution 1 - Database optimization**:
```python
# Add indexes to frequently queried tables
# (in database.py)
cursor.execute("CREATE INDEX IF NOT EXISTS idx_item_values_device_id ON iec101_item_values(device_id)")
```

**Solution 2 - Caching**:
```python
# Cache health check results
from functools import lru_cache

@lru_cache(maxsize=1)
def get_cached_health():
    return get_health_status()
```

**Solution 3 - Async processing**:
```python
# Move expensive operations to background thread
import threading
threading.Thread(target=expensive_operation).start()
```

### Issue 2: High Memory Usage

**Symptom**: Memory usage > 500 MB

**Diagnosis**:
```powershell
# Check current memory
$metrics = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
$metrics.resources.memory_mb

# Track memory over time
1..10 | ForEach-Object {
    $mem = (Invoke-RestMethod -Uri "http://127.0.0.1:5001/health").resources.memory_mb
    Write-Output "$(Get-Date -Format 'HH:mm:ss'): $mem MB"
    Start-Sleep -Seconds 5
}
```

**Solution 1 - Memory leak detection**:
```python
# Add to iec60870_service.py
import tracemalloc
tracemalloc.start()

# After operations
snapshot = tracemalloc.take_snapshot()
top_stats = snapshot.statistics('lineno')
for stat in top_stats[:10]:
    print(stat)
```

**Solution 2 - Clear caches**:
```python
# Add endpoint to clear caches
@app.route('/admin/clear_cache', methods=['POST'])
def clear_cache():
    import gc
    gc.collect()
    return jsonify({"status": "cache_cleared"})
```

**Solution 3 - Restart service periodically**:
```powershell
# Schedule nightly restart (Task Scheduler)
# Action: powershell.exe
# Arguments: -File "C:\path\to\restart_iec60870_service.ps1"
```

### Issue 3: High CPU Usage

**Symptom**: CPU usage > 50% sustained

**Diagnosis**:
```powershell
# Check CPU usage
$metrics = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
$metrics.resources.cpu_percent

# Profile CPU usage (Python)
python -m cProfile -o output.prof iec60870_service.py
```

**Solution 1 - Reduce polling frequency**:
```json
// In device configs (database)
{
  "poll_interval_seconds": 10  // Increase from 5
}
```

**Solution 2 - Optimize hot paths**:
```python
# Use profiler to find bottlenecks
# snakeviz output.prof

# Optimize identified functions
# (use vectorization, caching, etc.)
```

**Solution 3 - Offload work**:
```python
# Move CPU-intensive tasks to separate process
from multiprocessing import Process
Process(target=heavy_computation).start()
```

---

## Logging Issues

### Issue 1: No Logs Generated

**Symptom**: Empty or missing log files

**Diagnosis**:
```powershell
# Check if log directory exists
Test-Path iec60870_service\logs

# Check log file
Test-Path iec60870_service\logs\iec60870_service.log

# Check file size
(Get-Item iec60870_service\logs\iec60870_service.log).Length
```

**Solution 1 - Create directory**:
```powershell
New-Item -Path iec60870_service\logs -ItemType Directory -Force
```

**Solution 2 - Check log level**:
```json
// setup_config.json
{
  "log_level": "INFO"  // Not "CRITICAL" or "NONE"
}
```

**Solution 3 - Check handler configuration**:
```python
# Verify handlers
import logging
logger = logging.getLogger('iec60870_service')
print(f"Handlers: {logger.handlers}")
print(f"Level: {logger.level}")
```

### Issue 2: Log Rotation Not Working

**Symptom**: Single log file grows beyond 10 MB

**Diagnosis**:
```powershell
# Check log file size
Get-ChildItem iec60870_service\logs\*.log | Select-Object Name, @{Name="Size(MB)";Expression={$_.Length / 1MB}}

# Check for rotated files
Get-ChildItem iec60870_service\logs\iec60870_service.log.*
```

**Solution**:
```python
# Verify RotatingFileHandler configuration
import logging.handlers
handler = logging.handlers.RotatingFileHandler(
    'iec60870_service/logs/iec60870_service.log',
    maxBytes=10 * 1024 * 1024,  # 10 MB
    backupCount=5
)

# Force rotation (for testing)
handler.doRollover()
```

### Issue 3: JSON Parse Errors in Logs

**Symptom**: Cannot parse log entries as JSON

**Diagnosis**:
```powershell
# Test JSON parsing
Get-Content iec60870_service\logs\iec60870_service.log -Tail 5 | ForEach-Object {
    try {
        $_ | ConvertFrom-Json | Out-Null
        Write-Output "OK: $_"
    } catch {
        Write-Output "ERROR: $_"
    }
}
```

**Common Causes**:
1. Multiline stack traces
2. Unescaped quotes in log messages
3. Mixed JSON and plaintext (startup banner)

**Solution**:
```python
# Ensure all log messages use JSONFormatter
# Check file_handler in iec60870_service.py
file_handler.setFormatter(JSONFormatter())

# Filter invalid JSON lines
valid_logs = []
with open('iec60870_service.log', 'r') as f:
    for line in f:
        try:
            valid_logs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
```

---

## Correlation ID Tracing

### Tracing a Request End-to-End

**Scenario**: Client reports issue, provides correlation ID

**Step 1: Extract logs for correlation ID**:
```powershell
# Find all log entries for correlation ID
Get-Content iec60870_service\logs\iec60870_service.log | 
  Select-String "test-correlation-123" | 
  ForEach-Object {
    $_ | ConvertFrom-Json | ConvertTo-Json -Depth 10
  }
```

**Expected Output**:
```json
{
  "timestamp": "2026-02-25T05:13:17.078382Z",
  "level": "INFO",
  "message": "Request started: GET /health",
  "correlation_id": "test-correlation-123",
  "endpoint": "health_check",
  "method": "GET",
  "path": "/health"
}
{
  "timestamp": "2026-02-25T05:13:17.183942Z",
  "level": "INFO",
  "message": "Request completed: GET /health 200",
  "correlation_id": "test-correlation-123",
  "latency_ms": 105.56,
  "status_code": 200
}
```

**Step 2: Analyze request timeline**:
```powershell
# Calculate request duration
$logs = Get-Content iec60870_service\logs\iec60870_service.log | 
  Select-String "test-correlation-123" | 
  ForEach-Object { $_ | ConvertFrom-Json }

$start = [datetime]::Parse($logs[0].timestamp)
$end = [datetime]::Parse($logs[-1].timestamp)
$duration = ($end - $start).TotalMilliseconds
Write-Output "Request duration: $duration ms"
```

**Step 3: Check for errors**:
```powershell
# Find errors for this correlation ID
Get-Content iec60870_service\logs\iec60870_service.log | 
  Select-String "test-correlation-123" | 
  Select-String "ERROR|WARNING|CRITICAL"
```

### Generating Correlation ID for Testing

```python
import uuid
import requests

# Generate correlation ID
correlation_id = str(uuid.uuid4())
print(f"Correlation ID: {correlation_id}")

# Make request with correlation ID
response = requests.get(
    'http://127.0.0.1:5001/health',
    headers={'X-Correlation-ID': correlation_id}
)

# Verify response header
print(f"Response Correlation ID: {response.headers['X-Correlation-ID']}")
assert response.headers['X-Correlation-ID'] == correlation_id
```

### Cross-Service Tracing

**Scenario**: Request spans multiple services

```python
# Service A (IEC 60870 Service)
correlation_id = request.headers.get('X-Correlation-ID') or str(uuid.uuid4())
g.correlation_id = correlation_id

# Forward to Service B
response = requests.get(
    'http://service-b:8000/api/data',
    headers={'X-Correlation-ID': correlation_id}
)

# Service B will use same correlation ID
# Search both services' logs for correlation_id to trace full flow
```

---

## Memory Leaks

### Detecting Memory Leaks

**Method 1: Monitor memory over time**:
```powershell
# Run for 1 hour, check every 5 minutes
1..12 | ForEach-Object {
    $mem = (Invoke-RestMethod -Uri "http://127.0.0.1:5001/health").resources.memory_mb
    $timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    "$timestamp,$mem" | Out-File -Append memory_log.csv
    Start-Sleep -Seconds 300
}

# Analyze trend
Import-Csv memory_log.csv -Header "Timestamp","MemoryMB" | 
  Measure-Object -Property MemoryMB -Average -Maximum -Minimum
```

**Method 2: Python tracemalloc**:
```python
# Add to iec60870_service.py
import tracemalloc
tracemalloc.start()

# After running for a while
snapshot = tracemalloc.take_snapshot()
top_stats = snapshot.statistics('lineno')

for stat in top_stats[:10]:
    print(f"{stat.filename}:{stat.lineno}: {stat.size / 1024:.1f} KB")
```

**Method 3: objgraph**:
```python
import objgraph

# Show most common types
objgraph.show_most_common_types(limit=20)

# Track growth
objgraph.show_growth(limit=10)
```

### Common Memory Leak Causes

**Cause 1: Circular references**:
```python
# Example leak
class Handler:
    def __init__(self):
        self.callback = self.handle_event  # Circular reference
    
    def handle_event(self):
        pass

# Solution
class Handler:
    def __init__(self):
        self.callback = None  # Break reference
```

**Cause 2: Unclosed connections**:
```python
# Example leak
def query_device():
    conn = connect_to_device()
    data = conn.read()
    return data  # Connection not closed!

# Solution
def query_device():
    conn = None
    try:
        conn = connect_to_device()
        data = conn.read()
        return data
    finally:
        if conn:
            conn.close()
```

**Cause 3: Growing caches**:
```python
# Example leak
cache = {}
def get_data(key):
    if key not in cache:
        cache[key] = expensive_operation(key)  # Unbounded growth
    return cache[key]

# Solution (use LRU cache)
from functools import lru_cache

@lru_cache(maxsize=128)
def get_data(key):
    return expensive_operation(key)
```

---

## Service Restart Procedures

### Graceful Restart

**Method 1: Using Service Manager**:
```python
from iec60870_service_manager import get_service_manager

manager = get_service_manager()

# Stop service
print("Stopping service...")
manager.stop_service()

# Wait for shutdown
import time
time.sleep(5)

# Start service
print("Starting service...")
manager.start_service()

# Verify
if manager.is_running():
    print(f"Service restarted successfully (PID: {manager.get_pid()})")
```

**Method 2: PowerShell Script**:
```powershell
# restart_iec60870_service.ps1
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
cd $scriptDir

# Stop service
Write-Host "Stopping IEC 60870 service..."
Get-Process python | Where-Object {$_.Path -like "*venv312*"} | Stop-Process -Force
Start-Sleep -Seconds 5

# Start service
Write-Host "Starting IEC 60870 service..."
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"
Start-Process python -ArgumentList "iec60870_service\iec60870_service.py" -NoNewWindow
Start-Sleep -Seconds 10

# Verify
Write-Host "Verifying service health..."
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live" -TimeoutSec 5
    Write-Host "Service online: $($health.status)"
} catch {
    Write-Host "ERROR: Service failed to start" -ForegroundColor Red
    exit 1
}
```

### Emergency Restart (Service Hung)

```powershell
# Kill all Python processes (use with caution!)
Stop-Process -Name python -Force

# Wait for cleanup
Start-Sleep -Seconds 5

# Restart service
& "C:\Users\[Username]\venv312\Scripts\Activate.ps1"
cd iec60870_service
python iec60870_service.py
```

### Scheduled Restart (Preventive)

**Windows Task Scheduler**:
1. Open Task Scheduler
2. Create Basic Task: "IEC 60870 Service Nightly Restart"
3. Trigger: Daily at 3:00 AM
4. Action: Start a program
   - Program: `powershell.exe`
   - Arguments: `-File "C:\path\to\restart_iec60870_service.ps1"`

**Linux cron**:
```bash
# Add to crontab
0 3 * * * /path/to/restart_iec60870_service.sh
```

---

## Escalation Procedures

### When to Escalate

Escalate to development team if:
1. Service crashes repeatedly (>3 times in 1 hour)
2. Memory leak > 100 MB/hour growth
3. Critical errors in logs (`CRITICAL` level)
4. Security incidents (unauthorized access)
5. Data corruption

### Information to Collect

Before escalating, collect:
1. **Service version**: `curl http://127.0.0.1:5001/health | jq .version`
2. **Error logs**: Last 200 lines of `iec60870_service.log`
3. **System info**: OS version, Python version, RAM/CPU specs
4. **Reproduction steps**: How to trigger the issue
5. **Correlation IDs**: For specific failed requests
6. **Health check output**: `curl http://127.0.0.1:5001/health`

### Contact Information

- **Email**: support@uxpilot.io
- **Slack**: #iec60870-support
- **On-call**: (see internal wiki)

---

**Document Version**: 1.0  
**Author**: UXPilot DevMan Edge Team  
**Last Updated**: February 25, 2026
