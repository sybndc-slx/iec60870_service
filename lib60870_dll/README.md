# lib60870 Platform-Specific Binaries

This directory contains **pre-compiled** lib60870 C library binaries for different platforms.

**🎯 Zero-setup deployment:** Clone the repository and run - no compilation needed!

## Directory Structure

```
lib60870_dll/
├── README.md                 # This file
├── x86_64/                   # x86_64 (64-bit Intel/AMD)
│   ├── lib60870.dll          # Windows x86_64
│   └── lib60870.so           # Linux x86_64
├── aarch64/                  # ARM64 Linux (Raspberry Pi 4, NVIDIA Jetson, Orange Pi)
│   └── lib60870.so           # ✅ Pre-compiled, ready to use
├── armv7l/                   # ARM32 Linux (Raspberry Pi 3)
│   └── lib60870.so
└── arm64/                    # macOS Apple Silicon (M1/M2/M3)
    └── lib60870.dylib
```

## Pre-Compiled Binaries Status

| Platform | Architecture | Library Name | Size | Status |
|----------|-------------|--------------|------|--------|
| **Windows** | x86_64 | `lib60870.dll` | 175 KB | ⚠️ To be added |
| **Linux** | x86_64 | `lib60870.so` | ~400 KB | ⚠️ To be added |
| **Linux** | **ARM64 (aarch64)** | **lib60870.so** | **393 KB** | **✅ Included** |
| **Linux** | ARMv7 (armv7l) | `lib60870.so` | ~380 KB | ⚠️ To be added |
| **macOS** | Apple Silicon (M1/M2) | `lib60870.dylib` | ~390 KB | ⚠️ To be added |

**✅ Included**: Binary is committed to repository, works out-of-the-box  
**⚠️ To be added**: Build locally or wait for next release

## Platform Auto-Detection

The `lib60870_wrapper.py` module automatically detects your platform and loads the correct binary:

```python
# Automatically detects and loads:
# - Windows x86_64 → lib60870_dll/x86_64/lib60870.dll
# - Linux x86_64 → lib60870_dll/x86_64/lib60870.so
# - Linux ARM64 → lib60870_dll/aarch64/lib60870.so (✅ Ready!)
# - macOS M1/M2 → lib60870_dll/arm64/lib60870.dylib
```

## If Your Platform Binary is Missing

If you need a platform not yet included in the repository:

### Linux (x86_64, ARM64, ARMv7)

**Quick Start (Auto-detects architecture):**
```bash
cd iec60870_service
chmod +x build_lib60870_linux.sh

# Build for current architecture (automatically creates architecture subdirectory)
./build_lib60870_linux.sh

# Examples:
# - On ARM64 system → outputs to lib60870_dll/aarch64/lib60870.so
# - On x86_64 system → outputs to lib60870_dll/x86_64/lib60870.so
# - On ARMv7 system → outputs to lib60870_dll/armv7l/lib60870.so
```

**Cross-compile from different architecture:**
```bash
# Cross-compile for ARM64 (from x86_64 host)
./build_lib60870_linux.sh arm64

# Cross-compile for ARMv7 (from x86_64 host)
./build_lib60870_linux.sh armv7
```

**Build time:**
- Native build: ~2-3 minutes
- Cross-compile: ~5-8 minutes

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

### Build Script Reports "Library Not Found" (But Build Succeeded)

**Symptoms:**
```bash
[100%] Built target lib60870-shared
❌ Build failed: lib60870 library not found
```

**Cause:** CMake outputs the library to `build/src/liblib60870.so` but older versions of the build script checked the wrong directory.

**Solution 1 (Recommended) - Update build script:**
```bash
# Get latest version from repository
git pull origin feature/iec60870
# Or download latest build_lib60870_linux.sh from GitHub

# Re-run build
./build_lib60870_linux.sh
```

**Solution 2 - Manual installation (if build script still fails):**
```bash
# Navigate to build output directory
cd lib60870_build/lib60870-C/build/src

# Check if library exists
ls -lh liblib60870.so

# Manually copy to correct location (replace <arch> with your architecture)
# For ARM64:
mkdir -p ../../../../lib60870_dll/aarch64
cp liblib60870.so ../../../../lib60870_dll/aarch64/lib60870.so

# For x86_64:
mkdir -p ../../../../lib60870_dll/x86_64
cp liblib60870.so ../../../../lib60870_dll/x86_64/lib60870.so

# Clean up build directory
cd ../../../../
rm -rf lib60870_build

# Verify installation
python -c "from lib60870_wrapper import lib60870; print('✅ Library loads successfully')"
```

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
