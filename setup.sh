#!/usr/bin/env bash
# AMEFA Complete Setup - Automatic Installation of All Dependencies
# This script checks and installs everything needed to run AMEFA
# Usage: bash setup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/scripts/bootstrap_env.sh"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

INSTALLED_COUNT=0
SKIPPED_COUNT=0

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  AMEFA Complete Setup - Automatic Dependency Installer        ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Detect OS
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    OS="linux"
    PKG_MANAGER="apt-get"
elif [[ "$OSTYPE" == "darwin"* ]]; then
    OS="macos"
    PKG_MANAGER="brew"
else
    echo -e "${RED}Unsupported OS: $OSTYPE${NC}"
    exit 1
fi

echo "Detected OS: $OS"
echo ""

# Helper function to check and install
check_and_install() {
    local name=$1
    local command=$2
    local install_cmd=$3
    
    echo -e "${YELLOW}Checking $name...${NC}"
    
    if command -v "$command" &> /dev/null; then
        version=$($command --version 2>&1 | head -1)
        echo -e "${GREEN}✓ $name already installed: $version${NC}"
        ((SKIPPED_COUNT++))
        return 0
    else
        echo -e "${RED}✗ $name not found - installing...${NC}"
        
        if [ -z "$install_cmd" ]; then
            echo -e "${YELLOW}Manual installation required.${NC}"
            return 1
        fi
        
        echo -e "${CYAN}  Running: $install_cmd${NC}"
        eval "$install_cmd"
        echo -e "${GREEN}✓ $name installed successfully${NC}"
        ((INSTALLED_COUNT++))
        return 0
    fi
}

# ── 1. Check Git ──────────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 1/7: Checking Git${NC}"
echo "═══════════════════════════════════════════════════════════════"

check_and_install "Git" "git" ""
if [ $? -ne 0 ]; then
    echo -e "${RED}Git is required. Install with:${NC}"
    if [ "$OS" == "linux" ]; then
        echo "  sudo apt-get install git"
    else
        echo "  brew install git"
    fi
    exit 1
fi

# ── 2. Check Python ───────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 2/7: Checking Python 3.9+${NC}"
echo "═══════════════════════════════════════════════════════════════"

if command -v python3 &> /dev/null; then
    python3_version=$(python3 --version)
    echo -e "${GREEN}✓ Python already installed: $python3_version${NC}"
    ((SKIPPED_COUNT++))
else
    echo -e "${RED}✗ Python 3 not found - installing...${NC}"
    
    if [ "$OS" == "linux" ]; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-venv python3-pip
    else
        brew install python3
    fi
    echo -e "${GREEN}✓ Python 3 installed${NC}"
    ((INSTALLED_COUNT++))
fi

# ── 3. Check Docker ───────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 3/7: Checking Docker${NC}"
echo "═══════════════════════════════════════════════════════════════"

docker_found=0
if command -v docker &> /dev/null; then
    docker_version=$(docker --version)
    echo -e "${GREEN}✓ Docker already installed: $docker_version${NC}"
    ((SKIPPED_COUNT++))
    docker_found=1
else
    echo -e "${RED}✗ Docker not found${NC}"
    
    if [ "$OS" == "linux" ]; then
        echo -e "${CYAN}  Installing Docker...${NC}"
        curl -fsSL https://get.docker.com -o get-docker.sh
        sudo sh get-docker.sh
        sudo usermod -aG docker $USER
        echo -e "${GREEN}✓ Docker installed${NC}"
        echo -e "${YELLOW}  NOTE: Log out and back in for Docker group to take effect${NC}"
    else
        echo -e "${YELLOW}  Download Docker Desktop from: https://www.docker.com/products/docker-desktop/${NC}"
        echo -e "${YELLOW}  (Homebrew version lacks some features. Desktop version recommended)${NC}"
    fi
    ((INSTALLED_COUNT++))
fi

# ── 4. Create .env ────────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 4/7: Creating .env configuration${NC}"
echo "═══════════════════════════════════════════════════════════════"

if [[ ! -f ".env" ]]; then
    echo -e "${CYAN}Creating .env from .env.example...${NC}"
    cp ".env.example" ".env"
    echo -e "${GREEN}✓ .env created${NC}"
    ((INSTALLED_COUNT++))
else
    echo -e "${GREEN}✓ .env already exists${NC}"
    ((SKIPPED_COUNT++))
fi

ensure_jwt_secrets ".env"

# ── 5. Create .venv ──────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 5/7: Creating Python virtual environment${NC}"
echo "═══════════════════════════════════════════════════════════════"

if [[ ! -d ".venv" ]]; then
    echo -e "${CYAN}Creating .venv...${NC}"
    python3 -m venv .venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
    ((INSTALLED_COUNT++))
    
    echo -e "${CYAN}Activating and upgrading pip...${NC}"
    source .venv/bin/activate
    python -m pip install --upgrade pip setuptools wheel --quiet
    echo -e "${GREEN}✓ pip upgraded${NC}"
else
    echo -e "${GREEN}✓ .venv already exists${NC}"
    ((SKIPPED_COUNT++))
    source .venv/bin/activate
fi

# ── 6. Check Java (for Android) ───────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${CYAN}Step 6/7: Checking Java 17 (for Android development)${NC}"
echo "═══════════════════════════════════════════════════════════════"

java_found=0
if command -v java &> /dev/null; then
    java_version=$(java -version 2>&1 | head -1)
    if [[ $java_version == *"17"* ]] || [[ $java_version == *"18"* ]] || [[ $java_version == *"19"* ]] || [[ $java_version == *"20"* ]] || [[ $java_version == *"21"* ]]; then
        echo -e "${GREEN}✓ Java already installed: $java_version${NC}"
        ((SKIPPED_COUNT++))
        java_found=1
    fi
fi

if [ $java_found -eq 0 ]; then
    echo -e "${RED}✗ Java 17+ not found${NC}"
    
    if [ "$OS" == "linux" ]; then
        echo -e "${CYAN}  Installing OpenJDK 17...${NC}"
        sudo apt-get install -y openjdk-17-jdk
        echo -e "${GREEN}✓ Java 17 installed${NC}"
    else
        echo -e "${YELLOW}  Download from: https://adoptium.net/${NC}"
        echo -e "${YELLOW}  Or: brew install openjdk@17${NC}"
    fi
    ((INSTALLED_COUNT++))
fi

# ── 7. Summary ────────────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════════════"
echo -e "${GREEN}Setup Complete!${NC}"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "Summary:"
echo -e "  ${GREEN}✓ Dependencies checked/installed: $INSTALLED_COUNT${NC}"
echo -e "  ${GREEN}✓ Dependencies already present: $SKIPPED_COUNT${NC}"
echo ""

if [ $docker_found -eq 0 ] && [ "$OS" == "macos" ]; then
    echo -e "${YELLOW}⚠️  Docker Desktop still needs to be installed manually:${NC}"
    echo -e "   https://www.docker.com/products/docker-desktop/${NC}"
    echo ""
fi

echo -e "${CYAN}Next: Start the backend with:${NC}"
echo "  bash start.sh"
echo ""
echo -e "${CYAN}Or view the full setup guide:${NC}"
echo "  https://github.com/joseangelalvarez/Amefa/blob/main/SETUP.md"
echo ""
