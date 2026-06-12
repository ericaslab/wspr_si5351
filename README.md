# WSPR For SI5351 on RPi

## About

Very Low-power WSPR beacon built around a Raspberry Pi and an Adafruit SI5351 clock generator breakout. I had a spare Pi 5 sitting around and wanted to put it to use as a WSPR transmitter. The obvious choice was [WsprryPi](https://github.com/JamesP6000/WsprryPi), but that project drives RF directly from the Broadcom GPIO clock peripheral, which doesn't work on the Pi 5's BCM2712. Since the Pi 5 was the only one I had on hand, I used WsprryPi's WSPR encoding as a reference and wrote this to target the SI5351 over I2C instead.

You need a ham radio license to transmit. The SI5351 outputs a square wave, so a low-pass filter between CLK0 and your antenna is required for on-air use.

## How it works

The transmitter is split into three files:

- `wspr_encoder.py` takes a callsign, 4-character Maidenhead grid, and power level in dBm, then packs them into a 50-bit message. That message is convolutionally encoded (rate 1/2, constraint length 32, Layland-Lushbaugh polynomials) to produce 162 channel symbols. The symbols are interleaved using a bit-reversal permutation and combined with a sync vector to yield final symbol values of 0-3. Andy Talbot (G4JNT) wrote the definitive walkthrough of this process: [The WSPR Coding Process](https://swharden.com/software/FSKview/wspr/) ([original PDF](https://www.g4jnt.com/wspr_coding_process.pdf)).

- `si5351_controller.py` programs the SI5351's PLL and clock divider over I2C. For the initial setup it picks an integer divider and fractional PLL multiplier to land on the base WSPR frequency. During transmission, it switches between the four WSPR tones (~1.46 Hz apart) by adjusting the clock divider's fractional part, which avoids resetting the PLL on every symbol.

- `wspr_transmitter.py` ties it together. It waits for the start of an even UTC minute (WSPR's TX window), enables the SI5351 output, then steps through all 162 symbols at ~0.683 seconds each. It also has a test tone mode for calibration.

## Requirements

**Hardware:**
- Raspberry Pi (tested on Pi 5, should work on older models)
- Adafruit SI5351 Clock Generator Breakout ([product 2045](https://www.adafruit.com/product/2045) or 5640)
- Low-pass filter for your band
- Antenna

**Wiring:**

| SI5351 | Raspberry Pi |
|--------|-------------|
| VIN | 3.3V (Pin 1) |
| GND | GND (Pin 6) |
| SCL | GPIO 3 (Pin 5) |
| SDA | GPIO 2 (Pin 3) |

![SI5351 breakout on Raspberry Pi prototype board](assets/si5351_hardware.png)

**Software:**
- Python 3
- `python3-lgpio` (system package, required on Pi 5)
- `i2c-tools` (for verifying the I2C connection)

## Installation

Enable I2C if you haven't already:

```bash
sudo raspi-config
# Interface Options -> I2C -> Enable
# Reboot after enabling
```

Install system packages and set up the Python environment:

```bash
sudo apt-get update
sudo apt-get install -y python3-pip python3-venv i2c-tools python3-lgpio

cd /path/to/wspr_si5351
python3 -m venv --system-site-packages env
source env/bin/activate
pip install -r requirements.txt
```

The `--system-site-packages` flag is needed so the venv can see `python3-lgpio`.

Verify the SI5351 is visible on I2C (look for `60` in the output):

```bash
# Pi 5
sudo i2cdetect -y 13

# Older Pi models
sudo i2cdetect -y 1
```

## Usage

Always activate the venv first:

```bash
source env/bin/activate
```

### Arguments

```
Required (pick -b or -f, not both):
  -c, --callsign CALL       Callsign
  -g, --grid GRID           4-char Maidenhead grid
  -p, --power POWER         TX power in dBm
  -b, --band BAND           Band name (20m, 40m, etc.)
  -f, --frequency FREQ      Frequency in Hz

Optional:
  --ppm PPM                 Crystal PPM correction (default: 0)
  --i2c-bus BUS             I2C bus number (default: 1)
  -n, --count N             Number of transmissions (default: continuous)
  --once                    Transmit once and exit
  --tone                    Transmit a continuous carrier instead of WSPR
  --tone-duration SECONDS   How long to transmit the test tone
  --tone-offset HZ          Offset the test tone from the base frequency
```

### Supported bands

| Band | Frequency |
|------|-----------|
| 160m | 1.8381 MHz |
| 80m | 3.5701 MHz |
| 60m | 5.2887 MHz |
| 40m | 7.0401 MHz |
| 30m | 10.1402 MHz |
| 20m | 14.0971 MHz |
| 17m | 18.1061 MHz |
| 15m | 21.0961 MHz |
| 12m | 24.9261 MHz |
| 10m | 28.1261 MHz |
| 6m | 50.2945 MHz |
| 2m | 144.4905 MHz |

### Examples

```bash
# Transmit on 20m, continuous
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m

# Single transmission
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m --once

# 5 transmissions with PPM correction
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m -n 5 --ppm -24.4

# Specific frequency instead of band name
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -f 14097100

# 30-second test tone for calibration
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m --tone --tone-duration 30

# Test tone offset +1 kHz from WSPR center (easier to find on a receiver)
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m --tone --tone-offset 1000 --tone-duration 30

# Continuous test tone (Ctrl+C to stop)
python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m --tone
```

### Calibration

The SI5351's 25 MHz crystal will be off by some amount. To figure out the correction:

1. Transmit a test tone with a known offset so it's easy to spot on your receiver:
   ```bash
   python wspr_transmitter.py -c W1AW -g EN99 -p 10 -b 20m --tone --tone-offset 1000 --tone-duration 30
   ```
2. Measure the actual frequency with an SDR or frequency counter.
3. Calculate PPM: `(measured - expected) / expected * 1e6`
4. Pass it with `--ppm` on future runs. Iterate until you're within ~20 Hz.

## Troubleshooting

**"Failed to initialize SI5351" / "Remote I/O error"** -- Check that I2C is enabled (`dtparam=i2c_arm=on` in `/boot/firmware/config.txt` on Pi 5), wiring is correct (3.3V, not 5V), and the device shows up in `i2cdetect`.

**"No module named 'adafruit_si5351'"** -- Make sure the venv is activated (`source env/bin/activate`) and dependencies are installed (`pip install -r requirements.txt`).

**Timing warnings / late symbols** -- Reduce system load or run with `sudo nice -n -10`.

**Frequency drift** -- Use `--ppm`. Let the SI5351 warm up for a few minutes before calibrating.

**No decodes in WSJT-X** -- If you see multiple lines ~60 Hz apart on the waterfall, that's likely power supply ripple. Try a cap (100-470 uF) across VIN/GND on the SI5351, or a cleaner power supply.

## License

This project is licensed under the GNU General Public License v2.0. See [LICENSE](LICENSE) for the full text.

WSPR encoding derived from [WsprryPi](https://github.com/JamesP6000/WsprryPi) (GPLv2).
