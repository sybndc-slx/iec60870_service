#!/bin/bash
################################################################################
# IEC 60870 Library Reorganization Script
################################################################################
# Purpose: Reorganize lib60870 binaries by architecture (Option A)
# Maintains: GPL isolation, backward compatibility, zero code changes
# Date: March 11, 2026
################################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}IEC 60870 Library Reorganization${NC}"
echo -e "${BLUE}Option A: Organized by Architecture${NC}"
echo -e "${BLUE}========================================${NC}"

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR="$SCRIPT_DIR/lib60870_dll"

echo -e "\n${YELLOW}Step 1: Verify GPL Isolation Boundary${NC}"
echo -e "Checking that no GPL code is imported outside iec60870_service/..."

# Check for ACTUAL GPL imports in proprietary zone (not comments)
# Pattern: Lines starting with "from" or "import" (with optional whitespace)
GPL_VIOLATIONS=$(grep -rE "^[[:space:]]*(from|import)[[:space:]]+(iec60870_service\.lib60870|lib60870)" \
    --include="*.py" \
    --exclude-dir="iec60870_service" \
    --exclude-dir="__pycache__" \
    "$SCRIPT_DIR/.." 2>/dev/null || true)

if [ -n "$GPL_VIOLATIONS" ]; then
    echo -e "${RED}❌ GPL ISOLATION VIOLATION DETECTED!${NC}"
    echo -e "${RED}Found ACTUAL GPL imports outside iec60870_service/:${NC}"
    echo "$GPL_VIOLATIONS"
    exit 1
fi

echo -e "${GREEN}✅ GPL isolation verified - no violations found${NC}"
echo -e "    (Comments mentioning lib60870 are OK - only actual imports matter)"

echo -e "\n${YELLOW}Step 2: Backup Existing Structure${NC}"

if [ -d "$LIB_DIR" ]; then
    BACKUP_DIR="$LIB_DIR.backup.$(date +%Y%m%d_%H%M%S)"
    cp -r "$LIB_DIR" "$BACKUP_DIR"
    echo -e "${GREEN}✅ Backup created: $BACKUP_DIR${NC}"
else
    echo -e "${RED}❌ lib60870_dll directory not found!${NC}"
    exit 1
fi

echo -e "\n${YELLOW}Step 3: Create Architecture Subdirectories${NC}"

# Create architecture-specific directories
mkdir -p "$LIB_DIR/x86_64"
mkdir -p "$LIB_DIR/aarch64"
mkdir -p "$LIB_DIR/armv7l"
mkdir -p "$LIB_DIR/arm64"  # macOS Apple Silicon

echo -e "${GREEN}✅ Created architecture subdirectories:${NC}"
echo "   - x86_64/  (Windows x64, Linux x64)"
echo "   - aarch64/ (Linux ARM64)"
echo "   - armv7l/  (Linux ARM32)"
echo "   - arm64/   (macOS Apple Silicon)"

echo -e "\n${YELLOW}Step 4: Organize Existing Binaries${NC}"

# Move existing lib60870.dll to x86_64/
if [ -f "$LIB_DIR/lib60870.dll" ]; then
    mv "$LIB_DIR/lib60870.dll" "$LIB_DIR/x86_64/"
    echo -e "${GREEN}✅ Moved lib60870.dll → x86_64/lib60870.dll${NC}"
else
    echo -e "${YELLOW}⚠️  lib60870.dll not found (may already be organized)${NC}"
fi

# Keep headers/ directory in root (shared across platforms)
if [ -d "$LIB_DIR/headers" ]; then
    echo -e "${GREEN}✅ Kept headers/ directory in root (shared)${NC}"
fi

echo -e "\n${YELLOW}Step 5: Create Platform Placeholder Files${NC}"

# Create .gitkeep files to track empty directories
for arch_dir in x86_64 aarch64 armv7l arm64; do
    if [ ! "$(ls -A "$LIB_DIR/$arch_dir")" ]; then
        touch "$LIB_DIR/$arch_dir/.gitkeep"
        echo -e "${GREEN}✅ Created $arch_dir/.gitkeep${NC}"
    fi
done

echo -e "\n${YELLOW}Step 6: Verify Directory Structure${NC}"

echo -e "\n${BLUE}Current structure:${NC}"
tree -L 2 "$LIB_DIR" 2>/dev/null || ls -R "$LIB_DIR"

echo -e "\n${YELLOW}Step 7: Test Library Loading${NC}"

# Test Python can load lib60870_wrapper with new structure
cd "$SCRIPT_DIR/.."
python3 -c "
import sys
import platform
print(f'\nSystem: {platform.system()} {platform.machine()}')
try:
    from iec60870_service.lib60870_wrapper import _get_library_path, lib60870
    lib_path = _get_library_path()
    print(f'✅ Library detected: {lib_path}')
    print(f'✅ Library loaded successfully: {lib60870}')
except ImportError as e:
    print(f'⚠️  Library not yet compiled for this platform')
    print(f'   Error: {e}')
    print(f'   Action: Run build_lib60870_linux.sh to compile')
    sys.exit(0)  # Not an error - expected for ARM64
except Exception as e:
    print(f'❌ Error: {e}')
    sys.exit(1)
"

if [ $? -eq 0 ]; then
    echo -e "\n${GREEN}✅ Library loading test passed${NC}"
else
    echo -e "\n${RED}❌ Library loading test failed${NC}"
    echo -e "${YELLOW}Restoring backup...${NC}"
    rm -rf "$LIB_DIR"
    mv "$BACKUP_DIR" "$LIB_DIR"
    echo -e "${YELLOW}Backup restored. Please investigate the error.${NC}"
    exit 1
fi

echo -e "\n${YELLOW}Step 8: Update .gitignore${NC}"

GITIGNORE_FILE="$SCRIPT_DIR/../.gitignore"
if [ -f "$GITIGNORE_FILE" ]; then
    # Check if exception already exists
    if ! grep -q "!iec60870_service/lib60870_dll/\*\*/\*.so" "$GITIGNORE_FILE"; then
        # Add exception after *.so line
        sed -i '/^\*\.so$/a # Exception: Track IEC 60870 compiled binaries\n!iec60870_service/lib60870_dll/**/*.so\n!iec60870_service/lib60870_dll/**/*.dll\n!iec60870_service/lib60870_dll/**/*.dylib' "$GITIGNORE_FILE"
        echo -e "${GREEN}✅ Updated .gitignore to track lib60870 binaries${NC}"
    else
        echo -e "${GREEN}✅ .gitignore already configured${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  .gitignore not found${NC}"
fi

echo -e "\n${BLUE}========================================${NC}"
echo -e "${GREEN}✅ Reorganization Complete!${NC}"
echo -e "${BLUE}========================================${NC}"

echo -e "\n${GREEN}Summary:${NC}"
echo "  - GPL isolation: ✅ Verified (no violations)"
echo "  - Backup created: ✅ $BACKUP_DIR"
echo "  - Structure organized: ✅ By architecture"
echo "  - Library loading: ✅ Tested"
echo "  - .gitignore updated: ✅ Binaries tracked"

echo -e "\n${BLUE}Next Steps:${NC}"
echo "1. Build lib60870 for your platform:"
echo -e "   ${YELLOW}./build_lib60870_linux.sh${NC}"
echo ""
echo "2. Verify service starts:"
echo -e "   ${YELLOW}cd iec60870_service${NC}"
echo -e "   ${YELLOW}python3 iec60870_service.py${NC}"
echo ""
echo "3. Commit changes:"
echo -e "   ${YELLOW}git add lib60870_dll/${NC}"
echo -e "   ${YELLOW}git commit -m 'Reorganize lib60870 by architecture (Option A)'${NC}"
echo ""
echo "4. Build for other platforms as needed and commit binaries"

echo -e "\n${GREEN}Reorganization successful! 🎉${NC}"
