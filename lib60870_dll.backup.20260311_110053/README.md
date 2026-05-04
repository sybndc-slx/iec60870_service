# lib60870 Platform-Specific Binaries

This directory contains compiled lib60870 C library binaries for different platforms.

## Directory Structure

```
lib60870_dll/
├── README.md                 # This file
├── lib60870.dll              # Windows x86_64 (current)
├── lib60870.so               # Linux x86_64 or native (to be built)
├── lib60870.dylib            # macOS (to be built)
├── x86_64/                   # Optional: x86_64-specific builds
│   ├── lib60870.dll
│   └── lib60870.so
├── aarch64/                  # ARM64 Linux (e.g., Raspberry Pi 4, NVIDIA Jetson)
│   └── lib60870.so
└── armv7l/                   # ARM32 Linux (e.g., Raspberry Pi 3)
    └── lib60870.so
```

## Supported Platforms

| Platform | Architecture | Library Name | Status |
|----------|-------------|--------------|--------|
| **Windows** | x86_64 | `lib60870.dll` | ✅ Available |
| **Linux** | x86_64 | `lib60870.so` | ⚠️ Build required |
| **Linux** | ARM64 (aarch64) | `lib60870.so` | ⚠️ Build required |
| **Linux** | ARMv7 (armv7l) | `lib60870.so` | ⚠️ Build required |
| **macOS** | x86_64 | `lib60870.dylib` | ⚠️ Build required |
| **macOS** | Apple Silicon (M1/M2) | `lib60870.dylib` | ⚠️ Build required |

## Building lib60870 for Your Platform

### Linux (x86_64, ARM64, ARMv7)

**Quick Start:**
```bash
cd iec60870_service
chmod +x build_lib60870_linux.sh

# Build for current architecture
./build_lib60870_linux.sh

# Cross-compile for ARM64
./build_lib60870_linux.sh arm64

# Cross-compile for ARMv7
./build_lib60870_linux.sh armv7
```

**Manual Build (Linux):**
```bash
# Install dependencies
sudo apt-get update
sudo apt-get install build-essential cmake git

# Clone lib60870 repository
git clone https://github.com/mz-automation/lib60870
cd lib60870/lib60870-C

# Configure and build
mkdir build && cd build
cmake .. -DBUILD_SHARED_LIBS=ON -DBUILD_EXAMPLES=OFF
make -j$(nproc)

# Copy to lib60870_dll directory
cp lib60870.so /path/to/Datacollector-main/iec60870_service/lib60870_dll/
```

**Cross-Compilation (ARM):**
```bash
# Install ARM cross-compiler
sudo apt-get install gcc-aarch64-linux-gnu g++-aarch64-linux-gnu  # ARM64
# OR
sudo apt-get install gcc-arm-linux-gnueabihf g++-arm-linux-gnueabihf  # ARMv7

# Configure for ARM64
cmake .. -DBUILD_SHARED_LIBS=ON \
         -DCMAKE_SYSTEM_NAME=Linux \
         -DCMAKE_SYSTEM_PROCESSOR=aarch64 \
         -DCMAKE_C_COMPILER=aarch64-linux-gnu-gcc

# OR configure for ARMv7
cmake .. -DBUILD_SHARED_LIBS=ON \
         -DCMAKE_SYSTEM_NAME=Linux \
         -DCMAKE_SYSTEM_PROCESSOR=armv7 \
         -DCMAKE_C_COMPILER=arm-linux-gnueabihf-gcc

make -j$(nproc)
```

### Windows

**Using PowerShell Script:**
```powershell
cd iec60870_service
.\build_lib60870_ctypes.ps1
```

**Manual Build (Visual Studio):**
```cmd
REM Install Visual Studio 2022 with C++ tools
git clone https://github.com/mz-automation/lib60870
cd lib60870\lib60870-C
mkdir build
cd build
cmake .. -G "Visual Studio 17 2022" -A x64 -DBUILD_SHARED_LIBS=ON
cmake --build . --config Release
copy Release\lib60870.dll \path\to\Datacollector-main\iec60870_service\lib60870_dll\
```

### macOS

```bash
# Install Xcode Command Line Tools
xcode-select --install

# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install CMake
brew install cmake

# Clone and build
git clone https://github.com/mz-automation/lib60870
cd lib60870/lib60870-C
mkdir build && cd build
cmake .. -DBUILD_SHARED_LIBS=ON -DBUILD_EXAMPLES=OFF
make -j$(sysctl -n hw.ncpu)

# Copy to lib60870_dll directory
cp lib60870.dylib /path/to/Datacollector-main/iec60870_service/lib60870_dll/
```

## Verifying the Build

**Linux/macOS:**
```bash
# Check library architecture
file lib60870_dll/lib60870.so
# Expected: ELF 64-bit LSB shared object, x86-64 (or ARM aarch64, armv7l)

# Check library dependencies
ldd lib60870_dll/lib60870.so
# Should only show system libraries (libc, libm, libpthread)

# Test Python import
python -c "from iec60870_service.lib60870_wrapper import lib60870; print('✅ lib60870 loaded successfully')"
```

**Windows:**
```powershell
# Check library architecture
dumpbin /HEADERS lib60870_dll\lib60870.dll | Select-String "machine"
# Expected: machine (x64)

# Test Python import
python -c "from iec60870_service.lib60870_wrapper import lib60870; print('✅ lib60870 loaded successfully')"
```

## ARM System-Specific Notes

### Raspberry Pi (ARM64)
```bash
# Raspberry Pi OS 64-bit (Bullseye/Bookworm)
uname -m  # Should show: aarch64

sudo apt-get install build-essential cmake git
cd iec60870_service
./build_lib60870_linux.sh
```

### Raspberry Pi (ARMv7)
```bash
# Raspberry Pi OS 32-bit
uname -m  # Should show: armv7l

sudo apt-get install build-essential cmake git
cd iec60870_service
./build_lib60870_linux.sh
```

### NVIDIA Jetson (ARM64)
```bash
# Jetson Nano, Xavier, Orin (JetPack)
uname -m  # Should show: aarch64

sudo apt-get install build-essential cmake git
cd iec60870_service
./build_lib60870_linux.sh
```

### Industrial ARM Systems (reComputer, etc.)
```bash
# Check your architecture first
uname -m  # aarch64 (64-bit) or armv7l (32-bit)

# Build for native architecture
cd iec60870_service
./build_lib60870_linux.sh
```

## Serial Port Permissions (Linux)

For IEC-101 serial communication:

```bash
# Add user to dialout group
sudo usermod -a -G dialout $USER

# OR create udev rule for specific devices
echo 'KERNEL=="ttyUSB*", MODE="0666"' | sudo tee /etc/udev/rules.d/99-serial.rules
sudo udevadm control --reload-rules

# Log out and log back in for group changes to take effect
```

## Troubleshooting

### Library Not Found Error
```python
ImportError: lib60870.so not found at /path/to/lib60870_dll/lib60870.so
```
**Solution:** Build lib60870 for your platform using the build script.

### Architecture Mismatch
```
OSError: /path/to/lib60870.so: cannot open shared object file: No such file or directory
```
**Solution:** Verify you compiled for the correct architecture:
```bash
file lib60870_dll/lib60870.so
# Should match your system's architecture (use 'uname -m' to check)
```

### Missing Dependencies (Linux)
```
lib60870.so: undefined symbol: pthread_create
```
**Solution:** Install required development libraries:
```bash
sudo apt-get install libc6-dev libpthread-stubs0-dev
```

### Serial Port Access Denied (IEC-101)
```
PermissionError: [Errno 13] Permission denied: '/dev/ttyUSB0'
```
**Solution:** Add user to `dialout` group (see Serial Port Permissions above).

## Pre-Built Binaries (Community)

If you need pre-built binaries for your platform, check:

1. **Official lib60870 Releases:** https://github.com/mz-automation/lib60870/releases
2. **Community Binaries:** (Coming soon - submit your builds!)
3. **Docker Images:** Use pre-configured containers with all dependencies

## Contributing Binaries

If you successfully build lib60870 for a platform not listed here, please contribute:

1. Fork the repository
2. Add your compiled binary to the appropriate subdirectory
3. Update this README with build instructions
4. Submit a pull request

**File naming convention:**
- `lib60870_dll/aarch64/lib60870.so` - ARM64 Linux
- `lib60870_dll/armv7l/lib60870.so` - ARMv7 Linux
- `lib60870_dll/x86_64/lib60870.so` - x86_64 Linux

## License

lib60870 C library: **GNU GPL v3.0** (MZ Automation GmbH)  
This README and build scripts: **MIT License** (UXPilot DevMan Edge)

**Important:** The GPL license applies to the compiled library files (`.dll`, `.so`, `.dylib`). The Python wrapper and REST API service use HTTP communication to prevent GPL license propagation to the main application.

## References

- **lib60870 GitHub:** https://github.com/mz-automation/lib60870
- **IEC 60870-5 Standard:** ITU-T Recommendation T.104
- **MZ Automation:** https://www.mz-automation.de/

---

**Last Updated:** March 11, 2026  
**Maintainer:** UXPilot DevOps Team
