# IEC 60870 Service - Operational Runbook

**Version**: v1.4.1  
**Date**: February 25, 2026  
**Purpose**: Day-to-day operations, monitoring, and incident response

---

## Table of Contents

1. [Daily Health Checks](#daily-health-checks)
2. [Log Monitoring](#log-monitoring)
3. [Metrics Dashboard Setup](#metrics-dashboard-setup)
4. [Backup Procedures](#backup-procedures)
5. [Incident Response](#incident-response)
6. [Maintenance Windows](#maintenance-windows)
7. [Escalation Paths](#escalation-paths)

---

## Daily Health Checks

### Morning Health Check (Daily at 9:00 AM)

**Duration**: 5 minutes  
**Frequency**: Daily  
**Responsibility**: Operations Team

#### Checklist

- [ ] **1. Service Status**
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live"
  ```
  **Expected**: `{"status": "alive"}`  
  **Action if failed**: [Service Down Incident Response](#service-down)

- [ ] **2. Readiness Check**
  ```powershell
  Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/ready"
  ```
  **Expected**: `{"status": "ready", "checks": {"memory_ok": true, "cpu_ok": true}}`  
  **Action if failed**: [Performance Degradation Response](#performance-degradation)

- [ ] **3. Resource Usage**
  ```powershell
  $health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
  Write-Output "Memory: $($health.resources.memory_mb) MB"
  Write-Output "CPU: $($health.resources.cpu_percent)%"
  ```
  **Thresholds**:
  - Memory < 400 MB ✅
  - Memory 400-500 MB ⚠️ (Monitor)
  - Memory > 500 MB ❌ (Investigate)
  - CPU < 50% ✅
  - CPU 50-80% ⚠️ (Monitor)
  - CPU > 80% ❌ (Investigate)

- [ ] **4. Error Rate**
  ```powershell
  $health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
  $total = $health.metrics.total_requests
  $failed = $health.metrics.failed_requests
  $errorRate = if ($total -gt 0) { ($failed / $total) * 100 } else { 0 }
  Write-Output "Error Rate: $errorRate%"
  ```
  **Thresholds**:
  - Error rate < 1% ✅
  - Error rate 1-5% ⚠️ (Monitor)
  - Error rate > 5% ❌ (Investigate)

- [ ] **5. Log File Size**
  ```powershell
  Get-ChildItem iec60870_service\logs\*.log | 
    Select-Object Name, @{Name="Size(MB)";Expression={$_.Length / 1MB}} |
    Format-Table -AutoSize
  ```
  **Expected**: Main log < 10 MB, rotated files present  
  **Action if > 9 MB**: Monitor for rotation within next hour

- [ ] **6. Active Connections**
  ```powershell
  $health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
  Write-Output "IEC 101: $($health.connections.iec101)"
  Write-Output "IEC 104: $($health.connections.iec104)"
  ```
  **Expected**: Matches configured device count  
  **Action if mismatch**: Check device configurations

### Weekly Health Check (Every Monday at 9:00 AM)

**Duration**: 15 minutes  
**Frequency**: Weekly  
**Responsibility**: Operations Team

#### Additional Checks

- [ ] **7. Log Archive**
  ```powershell
  # Check rotated log count
  $rotatedLogs = Get-ChildItem iec60870_service\logs\iec60870_service.log.* | Measure-Object
  Write-Output "Rotated logs: $($rotatedLogs.Count)"
  ```
  **Expected**: 0-5 rotated files  
  **Action**: Archive old logs to long-term storage

- [ ] **8. Disk Space**
  ```powershell
  Get-PSDrive C | Select-Object Used, Free, @{Name="PercentFree";Expression={($_.Free / ($_.Used + $_.Free)) * 100}}
  ```
  **Threshold**: Free space > 10%  
  **Action if low**: Clean up old logs, archives

- [ ] **9. Security Audit Log Review**
  ```powershell
  Get-Content logs\security_audit.log -Tail 100 | Select-String "FAILED|LOCKOUT"
  ```
  **Action if found**: Investigate failed login attempts

- [ ] **10. Performance Trend Analysis**
  ```powershell
  # Extract average latency from last 7 days
  Get-Content iec60870_service\logs\iec60870_service.log* | 
    Select-String "latency_ms" | 
    Select-Object -First 1000 |
    ForEach-Object {
      if ($_ -match '"latency_ms"\s*:\s*([0-9.]+)') {
        [double]$matches[1]
      }
    } | Measure-Object -Average -Maximum
  ```
  **Expected**: Average < 50ms, Max < 200ms  
  **Action if exceeded**: Review slow endpoints

---

## Log Monitoring

### Real-Time Log Monitoring

**Use Cases**:
- Troubleshooting active issues
- Monitoring deployments
- Debugging specific requests

**Command**:
```powershell
# Follow logs in real-time
Get-Content iec60870_service\logs\iec60870_service.log -Wait -Tail 20

# Filter for errors only
Get-Content iec60870_service\logs\iec60870_service.log -Wait -Tail 50 | 
  Select-String "ERROR|CRITICAL"

# Filter for specific correlation ID
Get-Content iec60870_service\logs\iec60870_service.log -Wait -Tail 100 | 
  Select-String "test-correlation-123"
```

### Log Analysis Queries

**1. Error Summary (Last 24 Hours)**:
```powershell
$yesterday = (Get-Date).AddDays(-1)
Get-Content iec60870_service\logs\iec60870_service.log | 
  ForEach-Object {
    try {
      $log = $_ | ConvertFrom-Json
      if ([datetime]$log.timestamp -gt $yesterday -and $log.level -in @('ERROR', 'CRITICAL', 'WARNING')) {
        $log
      }
    } catch {}
  } | Group-Object -Property message | 
  Select-Object Count, Name | 
  Sort-Object -Property Count -Descending | 
  Format-Table -AutoSize
```

**2. Slow Requests (Latency > 100ms)**:
```powershell
Get-Content iec60870_service\logs\iec60870_service.log | 
  ForEach-Object {
    try {
      $log = $_ | ConvertFrom-Json
      if ($log.latency_ms -and $log.latency_ms -gt 100) {
        [PSCustomObject]@{
          Timestamp = $log.timestamp
          Path = $log.path
          Latency = $log.latency_ms
          CorrelationID = $log.correlation_id
        }
      }
    } catch {}
  } | Format-Table -AutoSize
```

**3. Request Volume by Endpoint**:
```powershell
Get-Content iec60870_service\logs\iec60870_service.log | 
  ForEach-Object {
    try {
      $log = $_ | ConvertFrom-Json
      if ($log.endpoint) {
        $log.endpoint
      }
    } catch {}
  } | Group-Object | 
  Select-Object Count, Name | 
  Sort-Object -Property Count -Descending | 
  Format-Table -AutoSize
```

### Log Retention Policy

**Retention Guidelines**:
- **Active logs**: Last 60 MB (6 files × 10 MB)
- **Weekly archives**: Last 4 weeks
- **Monthly archives**: Last 12 months
- **Long-term storage**: >1 year (compressed)

**Archive Script** (Run weekly):
```powershell
# archive_logs.ps1
$archiveDir = "\\nas\iec60870_logs\archives"
$timestamp = Get-Date -Format "yyyy-MM-dd"

# Copy rotated logs
Get-ChildItem iec60870_service\logs\iec60870_service.log.* | 
  ForEach-Object {
    $destName = "iec60870_service_${timestamp}_$($_.Name)"
    Copy-Item $_.FullName -Destination "$archiveDir\$destName"
    Compress-Archive -Path "$archiveDir\$destName" -DestinationPath "$archiveDir\${destName}.zip"
    Remove-Item "$archiveDir\$destName"
  }

# Clean up old archives (>90 days)
Get-ChildItem $archiveDir -Filter "*.zip" | 
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-90) } | 
  Remove-Item
```

---

## Metrics Dashboard Setup

### Prometheus Setup

**1. Configure Prometheus** (`prometheus.yml`):
```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'iec60870-service'
    scrape_interval: 10s
    static_configs:
      - targets: ['127.0.0.1:5001']
    metrics_path: '/metrics'
    scheme: http
```

**2. Start Prometheus**:
```powershell
prometheus.exe --config.file=prometheus.yml
```

**3. Verify scraping**:
```
http://localhost:9090/targets
```

### Grafana Dashboard

**1. Add Prometheus data source**:
- URL: `http://localhost:9090`
- Access: Server (default)
- Save & Test

**2. Import dashboard**:
- Dashboard ID: (custom)
- JSON: See `grafana_dashboard.json`

**3. Key panels**:

**Panel 1: Service Uptime**
```promql
iec60870_service_up
```

**Panel 2: Request Rate**
```promql
rate(iec60870_requests_total[5m])
```

**Panel 3: Error Rate**
```promql
rate(iec60870_requests_failed[5m]) / rate(iec60870_requests_total[5m]) * 100
```

**Panel 4: Average Latency**
```promql
iec60870_request_latency_ms
```

**Panel 5: Memory Usage**
```promql
iec60870_memory_mb
```

**Panel 6: CPU Usage**
```promql
iec60870_cpu_percent
```

**Panel 7: Active Connections**
```promql
iec60870_iec101_connections + iec60870_iec104_connections
```

### Alerting Rules

**Prometheus alerts** (`alerts.yml`):
```yaml
groups:
  - name: iec60870_service
    interval: 30s
    rules:
      - alert: ServiceDown
        expr: iec60870_service_up == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "IEC 60870 service is down"
          description: "Service has been down for more than 1 minute"
      
      - alert: HighErrorRate
        expr: rate(iec60870_requests_failed[5m]) / rate(iec60870_requests_total[5m]) > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value | humanizePercentage }} (threshold: 5%)"
      
      - alert: HighLatency
        expr: iec60870_request_latency_ms > 200
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High request latency"
          description: "Average latency is {{ $value }}ms (threshold: 200ms)"
      
      - alert: HighMemoryUsage
        expr: iec60870_memory_mb > 500
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High memory usage"
          description: "Memory usage is {{ $value }}MB (threshold: 500MB)"
      
      - alert: HighCpuUsage
        expr: iec60870_cpu_percent > 80
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High CPU usage"
          description: "CPU usage is {{ $value }}% (threshold: 80%)"
```

**Alert destinations**:
- Email: ops-team@uxpilot.io
- Slack: #iec60870-alerts
- PagerDuty: On-call engineer (critical only)

---

## Backup Procedures

### Configuration Backup

**Daily** (Automated):
```powershell
# backup_config.ps1
$backupDir = "\\nas\iec60870_backups\config"
$timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"

# Backup configuration files
$filesToBackup = @(
    "setup_config.json",
    "company_code.txt",
    "plant_code.txt",
    "SerialNumber.txt",
    "device_configs.db"
)

foreach ($file in $filesToBackup) {
    if (Test-Path $file) {
        $destName = "${file}_${timestamp}"
        Copy-Item $file -Destination "$backupDir\$destName"
    }
}

# Compress backup
Compress-Archive -Path "$backupDir\*${timestamp}*" -DestinationPath "$backupDir\backup_${timestamp}.zip"
Remove-Item "$backupDir\*${timestamp}*" -Exclude "*.zip"

# Retain last 30 days
Get-ChildItem $backupDir -Filter "*.zip" | 
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | 
  Remove-Item
```

### Database Backup

**Weekly** (Automated):
```powershell
# backup_database.ps1
$backupDir = "\\nas\iec60870_backups\database"
$timestamp = Get-Date -Format "yyyy-MM-dd"

# Stop service for consistent backup
& "C:\path\to\stop_iec60870_service.ps1"
Start-Sleep -Seconds 5

# Backup database
Copy-Item "device_configs.db" -Destination "$backupDir\device_configs_${timestamp}.db"

# Start service
& "C:\path\to\start_iec60870_service.ps1"

# Compress backup
Compress-Archive -Path "$backupDir\device_configs_${timestamp}.db" -DestinationPath "$backupDir\database_${timestamp}.zip"
Remove-Item "$backupDir\device_configs_${timestamp}.db"

# Retain last 12 weeks
Get-ChildItem $backupDir -Filter "*.zip" | 
  Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-84) } | 
  Remove-Item
```

### Restore Procedures

**Restore Configuration**:
```powershell
# 1. Stop service
& "C:\path\to\stop_iec60870_service.ps1"

# 2. Extract backup
$backupFile = "\\nas\iec60870_backups\config\backup_2026-02-25_093000.zip"
Expand-Archive -Path $backupFile -DestinationPath ".\restore_temp" -Force

# 3. Restore files
Copy-Item "restore_temp\*" -Destination "." -Force

# 4. Verify
Get-Content setup_config.json

# 5. Start service
& "C:\path\to\start_iec60870_service.ps1"

# 6. Cleanup
Remove-Item "restore_temp" -Recurse
```

**Restore Database**:
```powershell
# 1. Stop service
& "C:\path\to\stop_iec60870_service.ps1"

# 2. Backup current database (safety)
Copy-Item "device_configs.db" -Destination "device_configs_before_restore.db"

# 3. Extract and restore
$backupFile = "\\nas\iec60870_backups\database\database_2026-02-25.zip"
Expand-Archive -Path $backupFile -DestinationPath ".\restore_temp" -Force
Copy-Item "restore_temp\device_configs_*.db" -Destination "device_configs.db" -Force

# 4. Start service
& "C:\path\to\start_iec60870_service.ps1"

# 5. Verify
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"

# 6. Cleanup
Remove-Item "restore_temp" -Recurse
```

---

## Incident Response

### Service Down

**Severity**: Critical  
**Response Time**: 5 minutes  
**Escalation**: Immediate

#### Response Steps

**1. Verify service is down**:
```powershell
# Check health endpoint
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live" -TimeoutSec 5
    Write-Output "Service is UP"
} catch {
    Write-Output "Service is DOWN"
}

# Check process
Get-Process python | Where-Object {$_.Path -like "*venv312*"}
```

**2. Check logs for crash cause**:
```powershell
Get-Content iec60870_service\logs\iec60870_service.log -Tail 100 | 
  Select-String "ERROR|CRITICAL"
```

**3. Attempt restart**:
```powershell
# Start service
& "C:\path\to\start_iec60870_service.ps1"

# Verify
Start-Sleep -Seconds 10
Invoke-RestMethod -Uri "http://127.0.0.1:5001/health/live"
```

**4. If restart fails**:
- Check port availability: `Test-NetConnection -Port 5001`
- Check dependencies: `pip list | Select-String "Flask"`
- Check disk space: `Get-PSDrive C`
- **Escalate** to development team with logs

**5. Document incident**:
- Time of outage
- Duration
- Root cause
- Actions taken
- Resolution

### Performance Degradation

**Severity**: Medium  
**Response Time**: 30 minutes  
**Escalation**: If unresolved in 2 hours

#### Response Steps

**1. Identify bottleneck**:
```powershell
$health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"

# Check resources
Write-Output "Memory: $($health.resources.memory_mb) MB"
Write-Output "CPU: $($health.resources.cpu_percent)%"

# Check latency
Write-Output "Avg Latency: $($health.metrics.avg_latency_ms) ms"
```

**2. Check for slow endpoints**:
```powershell
# Extract slow requests from logs
Get-Content iec60870_service\logs\iec60870_service.log | 
  ForEach-Object {
    try {
      $log = $_ | ConvertFrom-Json
      if ($log.latency_ms -gt 100) {
        [PSCustomObject]@{
          Path = $log.path
          Latency = $log.latency_ms
          Timestamp = $log.timestamp
        }
      }
    } catch {}
  } | Format-Table -AutoSize
```

**3. Mitigation actions**:
```powershell
# Option 1: Clear caches (if available)
Invoke-RestMethod -Uri "http://127.0.0.1:5001/admin/clear_cache" -Method POST

# Option 2: Restart service
& "C:\path\to\restart_iec60870_service.ps1"

# Option 3: Reduce load (temporarily disable non-critical devices)
```

**4. Monitor improvement**:
```powershell
# Check every 5 minutes for 30 minutes
1..6 | ForEach-Object {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
    $timestamp = Get-Date -Format "HH:mm:ss"
    Write-Output "$timestamp - Latency: $($health.metrics.avg_latency_ms)ms, Memory: $($health.resources.memory_mb)MB"
    Start-Sleep -Seconds 300
}
```

### High Error Rate

**Severity**: Medium  
**Response Time**: 15 minutes  
**Escalation**: If error rate > 10%

#### Response Steps

**1. Check error rate**:
```powershell
$health = Invoke-RestMethod -Uri "http://127.0.0.1:5001/health"
$errorRate = ($health.metrics.failed_requests / $health.metrics.total_requests) * 100
Write-Output "Error Rate: $errorRate%"
```

**2. Identify error types**:
```powershell
Get-Content iec60870_service\logs\iec60870_service.log | 
  ForEach-Object {
    try {
      $log = $_ | ConvertFrom-Json
      if ($log.status_code -ge 400) {
        [PSCustomObject]@{
          StatusCode = $log.status_code
          Path = $log.path
          Message = $log.message
          CorrelationID = $log.correlation_id
        }
      }
    } catch {}
  } | Group-Object -Property StatusCode | 
  Select-Object Name, Count | 
  Sort-Object -Property Count -Descending
```

**3. Check for patterns**:
- Specific endpoint failing?
- Specific time window?
- Related to recent deployment?

**4. Mitigation**:
- If specific endpoint: Disable temporarily
- If deployment related: Rollback deployment
- If infrastructure issue: Check database, network, external services

---

## Maintenance Windows

### Scheduled Maintenance

**Frequency**: Monthly  
**Duration**: 2 hours  
**Window**: First Sunday of month, 2:00 AM - 4:00 AM

#### Pre-Maintenance Checklist

- [ ] Announce maintenance 3 days in advance
- [ ] Backup configuration and database
- [ ] Review change list
- [ ] Prepare rollback plan
- [ ] Verify monitoring is active

#### Maintenance Tasks

1. **Update service** (if new version available)
2. **Database maintenance** (vacuum, reindex)
3. **Log cleanup** (archive old logs)
4. **Certificate renewal** (if needed)
5. **Security patches** (OS, Python, dependencies)

#### Post-Maintenance Checklist

- [ ] Verify service health
- [ ] Run smoke tests
- [ ] Monitor for 1 hour
- [ ] Document changes
- [ ] Close maintenance window

### Emergency Maintenance

**Trigger**: Critical security patch or severe bug

**Process**:
1. **Assess urgency** (can it wait for scheduled window?)
2. **Notify stakeholders** (minimum 1 hour notice)
3. **Prepare rollback plan**
4. **Execute with approval**
5. **Monitor closely**

---

## Escalation Paths

### Level 1: Operations Team

**Response**: 0-30 minutes  
**Handles**:
- Routine health checks
- Service restarts
- Basic troubleshooting
- Log analysis

**Escalate to Level 2 if**:
- Service won't start after 3 restart attempts
- Performance degradation unresolved in 2 hours
- Unknown errors in logs

### Level 2: Platform Engineering

**Response**: 30-120 minutes  
**Handles**:
- Complex troubleshooting
- Configuration changes
- Infrastructure issues
- Performance tuning

**Escalate to Level 3 if**:
- Bug in service code
- Database corruption
- Security incident
- Architectural issue

### Level 3: Development Team

**Response**: 2-24 hours (depending on severity)  
**Handles**:
- Code bugs
- Architecture changes
- New feature requests
- Critical patches

**Contact**:
- Email: dev-team@uxpilot.io
- Slack: #iec60870-dev
- On-call: (see internal wiki)

---

## Summary

### Daily Tasks
- Morning health check (9:00 AM)
- Monitor alerts throughout day
- Review error logs before EOD

### Weekly Tasks
- Monday comprehensive health check
- Log archival (Sunday night)
- Performance trend analysis

### Monthly Tasks
- Scheduled maintenance window
- Backup verification
- Capacity planning review

### Quarterly Tasks
- Disaster recovery drill
- Security audit
- Documentation review

---

**Document Version**: 1.0  
**Author**: UXPilot DevMan Edge Team  
**Last Updated**: February 25, 2026
