#!/bin/bash
# Fedora Setup Script for AztecOSINT
set -e

echo "=== AztecOSINT Fedora/KDE Setup ==="

echo "[*] Installing System Dependencies..."
# Install Python, MongoDB, Kitty, git, wget, and basic build tools
# Added Tesseract for OCR and PHP/SSH for CamPhish
sudo dnf install -y python3-pip python3-devel gcc mongodb-server kitty git wget tar tesseract tesseract-langpack-eng php openssh-clients

echo "[*] Enabling MongoDB Service..."
sudo systemctl enable --now mongod

echo "[*] Installing Python Dependencies..."
pip install -e .

echo "[*] Installing OSINT Tools..."

# 1. PyPI Tools
echo "    -> Installing PyPI tools (Sherlock, Maigret, Holehe, h8mail, Ignorant)..."
pip install sherlock-project maigret holehe h8mail ignorant
pip install socialscan instaloader gallery-dl dnstwist pymeta3 pytesseract exifread Pillow

# 2. Git Cloned Tools
TOOLS_DIR="tools"
mkdir -p $TOOLS_DIR

install_git_tool() {
    name=$1
    url=$2
    if [ ! -d "$TOOLS_DIR/$name" ]; then
        echo "    -> Cloning $name..."
        git clone $url "$TOOLS_DIR/$name"
        if [ -f "$TOOLS_DIR/$name/requirements.txt" ]; then
             pip install -r "$TOOLS_DIR/$name/requirements.txt"
        fi
    else
        echo "    -> $name already installed."
    fi
}

install_git_tool "photon" "https://github.com/s0md3v/Photon.git"
install_git_tool "sublist3r" "https://github.com/aboul3la/Sublist3r.git"
install_git_tool "metagoofil" "https://github.com/laramies/metagoofil.git"
install_git_tool "blackbird" "https://github.com/p1ngul1n0/blackbird.git"
install_git_tool "toutatis" "https://github.com/megadose/toutatis.git"
install_git_tool "seeker" "https://github.com/thewhiteh4t/seeker.git"
install_git_tool "twint" "https://github.com/twintproject/twint.git"
install_git_tool "crosslinked" "https://github.com/m8r0wn/CrossLinked.git"
install_git_tool "teletracker" "https://github.com/tsale/TeleTracker.git"
install_git_tool "cloudenum" "https://github.com/initstring/cloud_enum.git"
install_git_tool "whatsmyname" "https://github.com/WebBreacher/WhatsMyName.git"

# NEW: CamPhish & DaProfiler
install_git_tool "camphish" "https://github.com/techchipnet/CamPhish.git"
install_git_tool "daprofiler" "https://github.com/daprofiler/DaProfiler.git"

# 3. Go Tools (Amass, Nuclei)
echo "    -> Installing Go Tools..."
sudo dnf install -y golang
export GOPATH=$HOME/go
export PATH=$PATH:$GOPATH/bin
go install -v github.com/owasp-amass/amass/v4/...@master
go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest

# 4. PhoneInfoga (Binary)
if [ ! -f "$TOOLS_DIR/phoneinfoga" ]; then
    echo "    -> Installing PhoneInfoga..."
    wget https://github.com/sundowndev/phoneinfoga/releases/latest/download/phoneinfoga_Linux_x86_64.tar.gz -O phoneinfoga.tar.gz
    tar -xf phoneinfoga.tar.gz -C "$TOOLS_DIR"
    rm phoneinfoga.tar.gz
    chmod +x "$TOOLS_DIR/phoneinfoga"
fi

echo "[*] Setup Complete."