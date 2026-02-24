# WSPR Transmitter for Raspberry Pi 5 with SI5351

A Python-based WSPR (Weak Signal Propagation Reporter) transmitter using an Adafruit SI5351 clock generator breakout board. This project was created as an alternative to WsprryPi for Raspberry Pi 5, which has significantly different hardware architecture.

## 📡 What is WSPR?

WSPR is a digital radio communication protocol designed for testing propagation paths using very low power transmissions. It operates by transmitting a series of precisely-timed tones that encode your callsign, location, and power level.

**WSPR Specifications:**
- 162 symbols transmitted over ~110.6 seconds
- 4-FSK modulation with 1.4648 Hz tone spacing
- Transmissions start at 1 second into even UTC minutes (00:01, 02:01, 04:01, etc.)
- Typical power levels: 100mW to 5W

## 🔧 Hardware Requirements

### Required Components

1. **Raspberry Pi 5** (or other Raspberry Pi with I2C support)
2. **Adafruit SI5351 Clock Generator Breakout Board**
   - Product link: https://www.adafruit.com/product/2045 or 5640
   - 3 independently-controllable clock outputs
   - 8 kHz to 160 MHz+ frequency range
   - I2C interface (0x60 default address)
3. **Low-pass filter** (required for clean RF output)
4. **Antenna** appropriate for your chosen band

### Wiring (I2C Connection)

Connect the SI5351 to your Raspberry Pi's I2C pins:

```
SI5351 Breakout          Raspberry Pi 5
-----------------        ------------------
VIN        ----------->  3.3V (Pin 1 or 17)
GND        ----------->  GND  (Pin 6, 9, 14, etc.)
SCL        ----------->  SCL  (GPIO 3 / Pin 5)
SDA        ----------->  SDA  (GPIO 2 / Pin 3)
```

**⚠️ LOW-PASS FILTER REQUIRED FOR ON-AIR OPERATION:** 

The SI5351 outputs a **SQUARE WAVE**, not a sine wave. This contains strong odd harmonics (3rd, 5th, 7th, etc.) and creates spurious emissions. **For on-air transmissions:**
- A low-pass filter is **required** to comply with FCC regulations
- Harmonics can cause interference to other services
- Your transmission quality and decode success will be better with proper filtering

**For testing into a dummy load** near your receiver, the system can work without a filter, though you may see some spurious signals. However, **never transmit on-air without a proper low-pass filter.**

For 20m (14 MHz), use a filter with ~20-25 MHz cutoff and at least -40 dB attenuation at 42 MHz.

## 📦 Installation

### 1. Enable I2C on Raspberry Pi

```bash
sudo raspi-config
# Navigate to: Interface Options -> I2C -> Enable
```

Or edit the boot configuration file and ensure this line is present:

**Raspberry Pi 5:**
```bash
sudo nano /boot/firmware/config.txt
```

**Older Raspberry Pi models:**
```bash
sudo nano /boot/config.txt
```

Ensure this line is uncommented (no # at the beginning):
```
dtparam=i2c_arm=on
```

**Reboot after enabling I2C** for changes to take effect:
```bash
sudo reboot
```

### 2. Install System Dependencies

```bash
sudo apt-get update
sudo apt-get install -y python3-pip python3-venv i2c-tools python3-lgpio
```

**Note for Raspberry Pi 5:** The `python3-lgpio` package is required for GPIO/I2C access on the new BCM2712 chip.

### 3. Verify I2C Connection

**Raspberry Pi 5:**
```bash
sudo i2cdetect -y 13
```

**Older Raspberry Pi models:**
```bash
sudo i2cdetect -y 1
```

You should see the SI5351 at address 0x60 (or 0x61). On Raspberry Pi 5, the output will show many addresses - look specifically for 0x60:
```
     0  1  2  3  4  5  6  7  8  9  a  b  c  d  e  f
00:          -- -- -- -- -- -- -- -- -- -- -- -- --
10: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
20: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
30: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
40: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
50: -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
60: 60 -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
70: -- -- -- -- -- -- -- --
```

### 4. Set Up Python Environment

```bash
cd /home/erica/repos/wsprpy

# Create virtual environment with access to system packages
python3 -m venv --system-site-packages env

# Activate virtual environment
source env/bin/activate

# Install Python dependencies
pip install -r requirements.txt
```

**Note:** The `--system-site-packages` flag allows the virtual environment to access `python3-lgpio` installed at the system level.

## 🚀 Usage

### Basic Command Line Usage

```bash
# Activate the virtual environment
source env/bin/activate

# Transmit on 20m band
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m

# Transmit on specific frequency
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -f 14097100

# Transmit once and exit
# Transmit once with your calibrated PPM correction
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --once --ppm -24.4

# Transmit 5 times with PPM correction (use your calibrated value)
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m -n 5 --ppm -24.4

# Test tone for 30 seconds
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --tone --tone-duration 30

# Test tone offset +1 kHz (easier to find on receiver, useful for calibration)
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30

# Continuous test tone (Ctrl+C to stop)
python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --tone
```

### Command Line Options

```
Required:
  -c, --callsign CALL      Your amateur radio callsign
  -g, --grid GRID          Maidenhead grid square (4 characters, e.g., EN16)
  -p, --power POWER        TX power in dBm (e.g., 20 = 100mW)
  -b, --band BAND          WSPR band (e.g., 20m, 40m, 30m)
    OR
  -f, --frequency FREQ     Frequency in Hz (e.g., 14097100)

Optional:
  --ppm PPM                PPM correction for SI5351 crystal (default: 0)
  -n, --count N            Number of transmissions (default: continuous)
  --once                   Transmit once and exit
  --tone                   Transmit test tone (continuous carrier)
  --tone-duration SECONDS  Test tone duration in seconds (default: infinite)
  --tone-offset HZ         Frequency offset in Hz for test tone (e.g., 1000)
  -h, --help               Show help message
```

### Common WSPR Frequencies

| Band  | Frequency (Hz) | Frequency (MHz) |
|-------|----------------|-----------------|
| 160m  | 1,838,100      | 1.838100        |
| 80m   | 3,570,100      | 3.570100        |
| 60m   | 5,288,700      | 5.288700        |
| 40m   | 7,040,100      | 7.040100        |
| 30m   | 10,140,200     | 10.140200       |
| 20m   | 14,097,100     | 14.097100       |
| 17m   | 18,106,100     | 18.106100       |
| 15m   | 21,096,100     | 21.096100       |
| 12m   | 24,926,100     | 24.926100       |
| 10m   | 28,126,100     | 28.126100       |
| 6m    | 50,294,500     | 50.294500       |

### Power Levels (dBm to Watts)

| dBm | Milliwatts | Watts   |
|-----|------------|---------|
| 0   | 1 mW       | 0.001 W |
| 10  | 10 mW      | 0.01 W  |
| 13  | 20 mW      | 0.02 W  |
| 17  | 50 mW      | 0.05 W  |
| 20  | 100 mW     | 0.1 W   |
| 23  | 200 mW     | 0.2 W   |
| 27  | 500 mW     | 0.5 W   |
| 30  | 1000 mW    | 1.0 W   |

## 🧪 Testing the System

### 1. Test the SI5351 Connection

```bash
python si5351_controller.py
```

This will configure the SI5351 and cycle through the 4 WSPR tones for 1 second each.

### 2. Test the WSPR Encoder

```bash
python wspr_encoder.py
```

This will generate and display the 162 WSPR symbols for the test callsign/grid.

### 3. Transmit a Test Tone

**Transmit a continuous carrier for 30 seconds:**
```bash
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-duration 30
```

**Test tone with +1000 Hz offset and PPM correction (easier to identify on receiver):**
```bash
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30 --ppm YOUR_PPM
```
This transmits 1 kHz above the WSPR frequency, making it easy to distinguish from actual WSPR signals.

**Continuous test tone (press Ctrl+C to stop):**
```bash
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone
```

Test tone mode is useful for:
- Verifying your antenna and transmission setup
- Measuring actual output frequency with an SDR
- Checking for harmonics with a spectrum analyzer
- Validating low-pass filter performance
- **Using `--tone-offset` to distinguish your signal from WSPR traffic**

### 4. Run a Single WSPR Transmission

```bash
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --once
```

## 📊 Monitoring Your Transmissions

Your WSPR transmissions can be received and reported by stations around the world. Check these sites to see your reports:

- **WSPRnet:** http://wsprnet.org/olddb
  - Search for your callsign to see who received your signal
  - View propagation maps
  - Analyze signal reports

- **PSK Reporter:** https://pskreporter.info/pskmap.html
  - Alternative WSPR reporting database
  - Good visualization tools

## ⚙️ Calibration (PPM Correction)

The SI5351 uses a 25 MHz crystal oscillator, which may have a small frequency error. **Calibration is highly recommended** for accurate WSPR transmissions.

### Step-by-Step Calibration Process

1. **Transmit a test tone with offset** (easier to identify):
   ```bash
   python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30
   ```
   This transmits at 14.098100 MHz (1 kHz above the 20m WSPR frequency).

2. **Measure the actual frequency** using an SDR, frequency counter, or calibrated receiver.

3. **Calculate the PPM correction**:
   ```
   PPM = (Measured Frequency - Expected Frequency) / Expected Frequency × 1,000,000
   ```
   
   **Example:** If you measure 14.095800 MHz when expecting 14.098100 MHz:
   ```
   PPM = (14.095800 - 14.098100) / 14.098100 × 1,000,000 = -163 ppm
   ```

4. **Test with the PPM correction**:
   ```bash
   python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30 --ppm -163
   ```

5. **Refine the calibration** by measuring again and adjusting:
   - If still off, recalculate: `New_PPM = Old_PPM + Error_PPM`
   - Repeat until frequency is within ±20 Hz

6. **Use the calibrated PPM value** for all transmissions:
   ```bash
   python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --ppm -24.4
   ```

### Typical PPM Values

- Most SI5351 crystals: -50 to +50 ppm
- After calibration: Within ±2 ppm accuracy
- Temperature affects PPM (recalibrate if environment changes significantly)

## 🛡️ Legal & Safety

### Amateur Radio License Required

**⚠️ YOU MUST BE A LICENSED AMATEUR RADIO OPERATOR TO TRANSMIT.**

In the United States, this requires an FCC amateur radio license. Other countries have similar licensing requirements.

### Compliance Notes

- Use appropriate low-pass filters
- Ensure your transmissions comply with your license privileges
- Observe power limits for your license class
- Monitor for interference to other services
- Follow good amateur radio practices

### Safety

- Never transmit with an antenna disconnected (can damage SI5351)
- Keep RF exposure within safe limits (FCC OET Bulletin 65)
- Use proper shielding and grounding

## 🔧 Troubleshooting

### "Failed to initialize SI5351" or "Remote I/O error"

- **Verify I2C is enabled** in `/boot/firmware/config.txt` (Pi 5) or `/boot/config.txt` (older models)
  - Line should read: `dtparam=i2c_arm=on` (no # at the beginning)
  - Reboot after changing: `sudo reboot`
- Check I2C wiring (SDA, SCL, VIN, GND)
  - GPIO 2 (SDA) and GPIO 3 (SCL) on pin header
  - 3.3V power, not 5V
- Verify I2C device is detected:
  - Pi 5: `i2cget -y 13 0x60 0x00`
  - Older Pi: `i2cget -y 1 0x60 0x00`
  - Should return a value (e.g., `0x00`), not "Read failed"
- Check SI5351 I2C address (default is 0x60, some boards use 0x61)

### "No module named 'adafruit_si5351'"

- Activate virtual environment: `source env/bin/activate`
- Reinstall dependencies: `pip install -r requirements.txt`

### Timing Issues / Late Symbols

- Close other programs to reduce CPU load
- Consider running with elevated priority:
  ```bash
  sudo nice -n -10 python wspr_transmitter.py ...
  ```

### Frequency Drift

- Use PPM correction: `--ppm XX.X`
- Ensure good thermal stability (keep SI5351 cool)
- The SI5351 may need ~5 minutes warm-up time for best stability

### WSJT-X Not Decoding / Multiple Lines on Waterfall

**Symptoms:** You see multiple lines on the waterfall (spaced ~60 Hz apart), or signal appears as constant tone without frequency shifts. WSJT-X shows no decodes.

**Possible Causes:**

1. **Constant tone (no frequency shifting)** - The SI5351 frequency updates were working correctly
   - This issue has been fixed in the code (fractional dividers are now used for WSPR tones)
   
2. **Multiple lines spaced ~60 Hz apart:**
   - 60 Hz ground loop or power supply ripple
   - Add 100-470 µF capacitor across SI5351 VIN/GND
   - Use separate power source or different outlet for Raspberry Pi
   - Check for ground loops in audio connections

3. **Low-pass filter (for on-air transmissions):**
   - While local testing into a dummy load may work, proper on-air operation requires filtering
   - Install a low-pass filter for your band between SI5351 CLK0 and antenna
   - For 20m: Use a filter with ~20-25 MHz cutoff, -40 dB attenuation at 42 MHz
   - Commercial options: Mini-Circuits BLP-21.4+, QRP Labs LPF kits
   - DIY: Search for "Chebyshev low-pass filter" designs for your band

## 📚 Project Structure

```
wsprpy/
├── README.md                    # This file
├── requirements.txt             # Python dependencies
├── config.ini.example           # Example configuration file
├── wspr_encoder.py              # WSPR message encoding
├── si5351_controller.py         # SI5351 frequency control
├── wspr_transmitter.py          # Main transmitter script
└── env/                         # Python virtual environment
```

## 🔗 References

- **WSPR Protocol:** http://wsprnet.org/drupal/wsprnet/help
- **SI5351 Datasheet:** https://www.silabs.com/documents/public/data-sheets/Si5351-B.pdf
- **Adafruit SI5351 Guide:** https://learn.adafruit.com/adafruit-si5351-clock-generator-breakout
- **WSPRnet:** http://wsprnet.org/
- **PSK Reporter:** https://pskreporter.info/

## 📝 License

This project is provided for educational and amateur radio experimentation purposes.

## 🙏 Acknowledgments

- Based on the WSPR protocol by K1JT (Joe Taylor)
- Inspired by the WsprryPi project
- Uses Adafruit's excellent SI5351 Python library

## ⚡ Quick Start Summary

```bash
# 1. Wire SI5351 to Raspberry Pi I2C pins
# 2. Enable I2C and install dependencies
sudo raspi-config  # Enable I2C
sudo apt-get install -y python3-pip python3-venv i2c-tools python3-lgpio
cd /home/erica/repos/wsprpy
python3 -m venv --system-site-packages env
source env/bin/activate
pip install -r requirements.txt

# 3. Test the hardware
python si5351_controller.py

# 4. Calibrate the crystal (IMPORTANT for accurate frequency)
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30
# Measure frequency on receiver, calculate PPM, then test with correction:
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --tone --tone-offset 1000 --tone-duration 30 --ppm YOUR_PPM

# 5. Start transmitting (use your calibrated PPM value!)
python wspr_transmitter.py -c YOUR_CALL -g YOUR_GRID -p 20 -b 20m --ppm YOUR_PPM
```

---

**73 and good DX!** 📻✨
