#!/bin/bash
################################################################################
# lib60870 Linux Build Script
################################################################################
# Purpose: Compile lib60870 C library for Linux (x86_64, ARM64, ARMv7)
# Usage:
#   ./build_lib60870_linux.sh              # Build for current architecture
#   ./build_lib60870_linux.sh arm64        # Cross-compile for ARM64
#   ./build_lib60870_linux.sh armv7        # Cross-compile for ARMv7
#
# Requirements:
#   - GCC/Clang compiler
#   - CMake >= 3.10
#   - Git (to clone lib60870 repo)
#
# Output: lib60870_dll/lib60870.so (or lib60870_dll/<arch>/lib60870.so)
################################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
LIB60870_REPO="https://github.com/mz-automation/lib60870"
LIB60870_VERSION="v2.3.2"  # Stable release (update as needed)
BUILD_DIR="$(pwd)/lib60870_build"
OUTPUT_DIR="$(pwd)/lib60870_dll"
TARGET_ARCH="${1:-native}"  # native, arm64, armv7

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}lib60870 Linux Build Script${NC}"
echo -e "${BLUE}========================================${NC}"

# Detect current architecture
CURRENT_ARCH=$(uname -m)
echo -e "${GREEN}Current system:${NC} $(uname -s) ${CURRENT_ARCH}"
echo -e "${GREEN}Target architecture:${NC} ${TARGET_ARCH}"

# Install dependencies
echo -e "\n${YELLOW}Checking dependencies...${NC}"

if ! command -v cmake &> /dev/null; then
    echo -e "${RED}❌ CMake not found. Install with:${NC}"
    echo "  sudo apt-get install cmake"
    exit 1
fi

if ! command -v gcc &> /dev/null; then
    echo -e "${RED}❌ GCC not found. Install with:${NC}"
    echo "  sudo apt-get install build-essential"
    exit 1
fi

echo -e "${GREEN}✅ Dependencies satisfied${NC}"

# Clone lib60870 repository
echo -e "\n${YELLOW}Cloning lib60870 repository...${NC}"

if [ -d "$BUILD_DIR" ]; then
    echo -e "${YELLOW}Build directory exists, removing...${NC}"
    rm -rf "$BUILD_DIR"
fi

git clone --depth 1 --branch "$LIB60870_VERSION" "$LIB60870_REPO" "$BUILD_DIR"
cd "$BUILD_DIR/lib60870-C"

# Configure build
echo -e "\n${YELLOW}Configuring CMake build...${NC}"

mkdir -p build
cd build

# Set cross-compilation flags if needed
CMAKE_FLAGS="-DBUILD_SHARED_LIBS=ON -DBUILD_EXAMPLES=OFF -DBUILD_TESTS=OFF"

case "$TARGET_ARCH" in
    arm64|aarch64)
        echo -e "${YELLOW}Cross-compiling for ARM64${NC}"
        CMAKE_FLAGS="$CMAKE_FLAGS -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=aarch64"
        CMAKE_FLAGS="$CMAKE_FLAGS -DCMAKE_C_COMPILER=aarch64-linux-gnu-gcc"
        ARCH_SUBDIR="aarch64"
        
        if ! command -v aarch64-linux-gnu-gcc &> /dev/null; then
            echo -e "${RED}❌ ARM64 cross-compiler not found. Install with:${NC}"
            echo "  sudo apt-get install gcc-aarch64-linux-gnu g++-aarch64-linux-gnu"
            exit 1
        fi
        ;;
    
    armv7|armv7l)
        echo -e "${YELLOW}Cross-compiling for ARMv7${NC}"
        CMAKE_FLAGS="$CMAKE_FLAGS -DCMAKE_SYSTEM_NAME=Linux -DCMAKE_SYSTEM_PROCESSOR=armv7"
        CMAKE_FLAGS="$CMAKE_FLAGS -DCMAKE_C_COMPILER=arm-linux-gnueabihf-gcc"
        ARCH_SUBDIR="armv7l"
        
        if ! command -v arm-linux-gnueabihf-gcc &> /dev/null; then
            echo -e "${RED}❌ ARMv7 cross-compiler not found. Install with:${NC}"
            echo "  sudo apt-get install gcc-arm-linux-gnueabihf g++-arm-linux-gnueabihf"
            exit 1
        fi
        ;;
    
    native|x86_64)
        echo -e "${YELLOW}Building for native architecture${NC}"
        # Determine subdirectory based on current architecture
        case "$CURRENT_ARCH" in
            aarch64|arm64)
                ARCH_SUBDIR="aarch64"
                echo -e "${GREEN}Detected native ARM64 (aarch64)${NC}"
                ;;
            armv7l|armv7)
                ARCH_SUBDIR="armv7l"
                echo -e "${GREEN}Detected native ARMv7${NC}"
                ;;
            x86_64|amd64)
                ARCH_SUBDIR="x86_64"
                echo -e "${GREEN}Detected native x86_64${NC}"
                ;;
            *)
                ARCH_SUBDIR=""
                echo -e "${YELLOW}Unknown native architecture: $CURRENT_ARCH (installing to root)${NC}"
                ;;
        esac
        ;;
    
    *)
        echo -e "${RED}❌ Unknown target architecture: $TARGET_ARCH${NC}"
        echo "Supported: native, arm64, armv7"
        exit 1
        ;;
esac

# Run CMake
cmake .. $CMAKE_FLAGS

# Compile
echo -e "\n${YELLOW}Compiling lib60870...${NC}"
make -j$(nproc)

# Verify build output (CMake may create liblib60870.so due to double "lib" prefix)
# Library is typically in src/ subdirectory
echo -e "\n${YELLOW}Searching for compiled library...${NC}"

# Search in common CMake output locations
SEARCH_PATHS=(
    "src/liblib60870.so"
    "src/lib60870.so"
    "liblib60870.so"
    "lib60870.so"
    "src/liblib60870.dylib"
    "src/lib60870.dylib"
    "liblib60870.dylib"
    "lib60870.dylib"
)

BUILD_OUTPUT=""
for path in "${SEARCH_PATHS[@]}"; do
    if [ -f "$path" ]; then
        BUILD_OUTPUT="$path"
        echo -e "${GREEN}✅ Found library: $path${NC}"
        break
    fi
done

if [ -z "$BUILD_OUTPUT" ]; then
    echo -e "${RED}❌ Build failed: lib60870 library not found${NC}"
    echo -e "${YELLOW}Searched in:${NC}"
    for path in "${SEARCH_PATHS[@]}"; do
        echo "  - $path"
    done
    echo -e "\n${YELLOW}Build directory contents:${NC}"
    find . -name "*.so" -o -name "*.dylib" | head -20
    exit 1
fi

# Copy to output directory
echo -e "\n${YELLOW}Installing lib60870...${NC}"

# Extract filename from path (in case BUILD_OUTPUT contains subdirectory)
BUILD_FILENAME=$(basename "$BUILD_OUTPUT")

# Determine target filename (strip double "lib" prefix if present)
if [[ "$BUILD_FILENAME" == liblib60870.* ]]; then
    TARGET_NAME="${BUILD_FILENAME#liblib}"  # liblib60870.so → lib60870.so
else
    TARGET_NAME="$BUILD_FILENAME"           # lib60870.so → lib60870.so
fi

if [ -n "$ARCH_SUBDIR" ]; then
    # Architecture-specific subdirectory
    OUTPUT_PATH="$OUTPUT_DIR/$ARCH_SUBDIR"
    mkdir -p "$OUTPUT_PATH"
    cp "$BUILD_OUTPUT" "$OUTPUT_PATH/$TARGET_NAME"
    echo -e "${GREEN}✅ Installed to: $OUTPUT_PATH/$TARGET_NAME${NC}"
else
    # Root directory (native build)
    cp "$BUILD_OUTPUT" "$OUTPUT_DIR/$TARGET_NAME"
    echo -e "${GREEN}✅ Installed to: $OUTPUT_DIR/$TARGET_NAME${NC}"
fi

# Cleanup
echo -e "\n${YELLOW}Cleaning up build directory...${NC}"
cd "$OUTPUT_DIR/.."
rm -rf "$BUILD_DIR"

# Verify installation
echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}✅ Build Complete!${NC}"
echo -e "${BLUE}========================================${NC}"

FINAL_LIB_PATH=""
if [ -n "$ARCH_SUBDIR" ]; then
    FINAL_LIB_PATH="$OUTPUT_DIR/$ARCH_SUBDIR/$TARGET_NAME"
else
    FINAL_LIB_PATH="$OUTPUT_DIR/$TARGET_NAME"
fi

ls -lh "$FINAL_LIB_PATH"

# Check library dependencies
echo -e "\n${YELLOW}Library dependencies:${NC}"
ldd "$FINAL_LIB_PATH" 2>/dev/null || file "$FINAL_LIB_PATH"

# Usage instructions
echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}Next Steps:${NC}"
echo -e "${BLUE}========================================${NC}"
echo -e "1. Test the service:"
echo -e "   ${YELLOW}cd iec60870_service${NC}"
echo -e "   ${YELLOW}python iec60870_service.py${NC}"
echo ""
echo -e "2. For serial port access (IEC-101):"
echo -e "   ${YELLOW}sudo usermod -a -G dialout \$USER${NC}"
echo -e "   ${YELLOW}# Log out and back in for group change${NC}"
echo ""
echo -e "3. Test IEC-101/104 agent:"
echo -e "   ${YELLOW}python -c 'from iec60870_service.lib60870_wrapper import lib60870; print(lib60870)'${NC}"
echo ""
echo -e "${GREEN}Build successful! 🎉${NC}"
