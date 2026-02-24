#!/bin/bash
#
# WSPR Transmitter Installation Script
# For Raspberry Pi 5 with SI5351
#

set -e  # Exit on error

echo "======================================"
echo "WSPR Transmitter Installation"
echo "======================================"
echo ""

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/cpuinfo 2>/dev/null; then
    echo "⚠️  Warning: This doesn't appear to be a Raspberry Pi"
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed"
    echo "   Install it with: sudo apt-get install python3"
    exit 1
fi

echo "✓ Python 3 found: $(python3 --version)"

# Install system dependencies
echo ""
echo "📦 Installing system dependencies..."
sudo apt-get update
sudo apt-get install -y python3-pip python3-venv i2c-tools python3-lgpio

# Check if I2C is enabled
if ! ls /dev/i2c-* &> /dev/null; then
    echo ""
    echo "⚠️  I2C is not enabled!"
    echo ""
    echo "To enable I2C:"
    echo "  1. Run: sudo raspi-config"
    echo "  2. Navigate to: Interface Options -> I2C"
    echo "  3. Select 'Yes' to enable I2C"
    echo "  4. Reboot your Raspberry Pi"
    echo ""
    read -p "Would you like to enable I2C now? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        sudo raspi-config nonint do_i2c 0
        echo "✓ I2C enabled. You will need to reboot."
    fi
else
    echo "✓ I2C is enabled"
fi

# Create virtual environment
echo ""
echo "🐍 Creating Python virtual environment..."
if [ -d "env" ]; then
    echo "   Virtual environment already exists"
else
    python3 -m venv --system-site-packages env
    echo "✓ Virtual environment created"
fi

# Activate virtual environment and install dependencies
echo ""
echo "📚 Installing Python dependencies..."
source env/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "✓ Installation complete!"
echo ""

# Check for SI5351
echo "🔍 Checking for SI5351 on I2C bus..."
if command -v i2cdetect &> /dev/null; then
    if i2cdetect -y 1 | grep -q "60\|61"; then
        echo "✓ SI5351 detected on I2C bus!"
        
        # Test the SI5351
        echo ""
        read -p "Would you like to test the SI5351 now? (y/n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            echo ""
            echo "Testing SI5351..."
            python si5351_controller.py || true
        fi
    else
        echo "⚠️  SI5351 not detected on I2C bus"
        echo ""
        echo "Please check your wiring:"
        echo "  SI5351 VIN  -> Raspberry Pi 3.3V"
        echo "  SI5351 GND  -> Raspberry Pi GND"
        echo "  SI5351 SCL  -> Raspberry Pi GPIO 3 (Pin 5)"
        echo "  SI5351 SDA  -> Raspberry Pi GPIO 2 (Pin 3)"
        echo ""
        echo "After connecting, run: sudo i2cdetect -y 1"
    fi
else
    echo "⚠️  i2cdetect not available (install with: sudo apt-get install i2c-tools)"
fi

echo ""
echo "======================================"
echo "Setup Complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo "  1. Activate the virtual environment:"
echo "     source env/bin/activate"
echo ""
echo "  2. Edit your callsign and grid square in the command:"
echo "     python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m"
echo ""
echo "  3. For help:"
echo "     python wspr_transmitter.py --help"
echo ""
echo "See README.md for full documentation."
echo ""
