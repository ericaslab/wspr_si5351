"""
SI5351 frequency controller for WSPR transmissions.
Copyright (C) 2026 Erica Zavaleta

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; version 2 of the License.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""

import time
import board
import busio
import adafruit_si5351


class SI5351Controller:
    # WSPR timing constants
    WSPR_SYMBOL_TIME = 8192.0 / 12000.0  # ~0.683 seconds per symbol
    WSPR_TONE_SPACING = 12000.0 / 8192.0  # ~1.4648 Hz
    
    def __init__(self, i2c_address=0x60, i2c_bus=1):
        # Use explicit bus number to support Pi 5 (bus 13) and older models (bus 1)
        from Adafruit_PureIO import smbus
        self.i2c = busio.I2C(board.SCL, board.SDA, frequency=100000)
        self.i2c._i2c._i2c_bus = smbus.SMBus(i2c_bus)
        
        try:
            self.si5351 = adafruit_si5351.SI5351(self.i2c, address=i2c_address)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize SI5351: {e}")
        
        self.base_frequency = 0
        self.pll_frequency = 0
        self.clock_divider = 0
        self.ppm_correction = 0.0
        
    def _configure_pll(self, frequency_hz):
        """Program PLL A and Clock 0 for the given output frequency."""
        actual_xtal = 25_000_000 * (1.0 + self.ppm_correction / 1_000_000.0)
        
        divider = int(round(750_000_000 / frequency_hz))
        divider = max(6, min(1800, divider))
        
        pll_multiplier = (frequency_hz * divider) / actual_xtal
        if not (15 <= pll_multiplier <= 90):
            pll_multiplier = max(15.0, min(90.0, pll_multiplier))
            divider = int(round(actual_xtal * pll_multiplier / frequency_hz))
        
        pll_mult_int = int(pll_multiplier)
        pll_mult_num = int((pll_multiplier - pll_mult_int) * 1048575)
        
        self.si5351.pll_a.configure_fractional(pll_mult_int, pll_mult_num, 1048575)
        self.si5351.clock_0.configure_integer(self.si5351.pll_a, divider)
        
        self.pll_frequency = actual_xtal * pll_multiplier
        self.clock_divider = divider

    def configure_for_wspr(self, frequency_hz: float, ppm_correction: float = 0.0):
        """Configure SI5351 PLL and clock divider for the given WSPR frequency."""
        if not (8000 <= frequency_hz <= 160000000):
            raise ValueError("Frequency must be between 8 kHz and 160 MHz")
        
        self.base_frequency = frequency_hz
        self.ppm_correction = ppm_correction
        
        self._configure_pll(frequency_hz)
        
        # Recompute for display
        actual_xtal = 25_000_000 * (1.0 + ppm_correction / 1_000_000.0)
        pll_multiplier = self.pll_frequency / actual_xtal
        
        print(f"SI5351 configured:")
        print(f"  Base frequency: {frequency_hz / 1e6:.6f} MHz")
        if ppm_correction != 0:
            print(f"  PPM correction: {ppm_correction} ppm")
            print(f"  Actual crystal: {actual_xtal / 1e6:.6f} MHz (nominal: 25.000000 MHz)")
        print(f"  PLL A: {self.pll_frequency / 1e6:.6f} MHz (mult: {pll_multiplier:.6f})")
        print(f"  Clock divider: {self.clock_divider}")
        print(f"  Actual output: {self.pll_frequency / self.clock_divider / 1e6:.6f} MHz")
        
    def set_frequency(self, frequency_hz: float):
        """Set output frequency. Reconfigures PLL for large changes, fractional divider for small."""
        current_freq = self.pll_frequency / self.clock_divider
        
        if abs(frequency_hz - current_freq) > 100:
            self._configure_pll(frequency_hz)
        else:
            # Small change (WSPR tones ~1.5 Hz apart) - use fractional divider
            divider_value = self.pll_frequency / frequency_hz
            divider_int = max(6, min(1800, int(divider_value)))
            divider_num = int((divider_value - divider_int) * 1048575)
            
            self.si5351.clock_0.configure_fractional(self.si5351.pll_a, divider_int, 
                                                     divider_num, 1048575)
            self.clock_divider = divider_int + (divider_num / 1048575)
    
    def transmit_symbol(self, symbol: int):
        """Set the SI5351 output to the frequency for the given WSPR symbol (0-3)."""
        if not (0 <= symbol <= 3):
            raise ValueError("Symbol must be 0, 1, 2, or 3")
        
        freq_offset = symbol * self.WSPR_TONE_SPACING
        tx_freq = self.base_frequency + freq_offset
        
        self.set_frequency(tx_freq)
    
    def enable_output(self):
        self.si5351.outputs_enabled = True
        print("SI5351 output enabled")
    
    def disable_output(self):
        self.si5351.outputs_enabled = False
        print("SI5351 output disabled")
    
    def get_symbol_time(self) -> float:
        return self.WSPR_SYMBOL_TIME
    
    def get_tone_spacing(self) -> float:
        return self.WSPR_TONE_SPACING


if __name__ == "__main__":
    print("Testing SI5351 Controller for WSPR")
    print("=" * 50)
    
    try:
        controller = SI5351Controller()
        
        wspr_20m = 14097100
        controller.configure_for_wspr(wspr_20m)
        
        print(f"\nSymbol time: {controller.get_symbol_time():.6f} seconds")
        print(f"Tone spacing: {controller.get_tone_spacing():.6f} Hz")
        
        controller.enable_output()
        
        print("\nTesting WSPR tones (1 second each):")
        for symbol in range(4):
            tone_freq = wspr_20m + symbol * controller.WSPR_TONE_SPACING
            print(f"  Symbol {symbol}: {tone_freq / 1e6:.6f} MHz")
            controller.transmit_symbol(symbol)
            time.sleep(1)
        
        controller.disable_output()
        
        print("\nTest completed successfully!")
        
    except Exception as e:
        print(f"\nError: {e}")
        print("\nMake sure:")
        print("  1. SI5351 is connected to I2C (SDA/SCL)")
        print("  2. I2C is enabled on your Raspberry Pi")
        print("  3. You have the correct permissions (try with sudo)")
