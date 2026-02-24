"""
SI5351 Frequency Controller for WSPR

This module provides a simple interface to control the Adafruit SI5351
clock generator for WSPR transmissions.

The SI5351 generates precise frequencies needed for WSPR's 4-FSK modulation.

Copyright © 2026 Erica - WSPR Python Implementation
"""

import time
import board
import busio
import adafruit_si5351


class SI5351Controller:
    """
    Controller for SI5351 clock generator to produce WSPR frequencies.
    """
    
    # WSPR timing constants
    WSPR_SYMBOL_TIME = 8192.0 / 12000.0  # ~0.683 seconds per symbol
    WSPR_TONE_SPACING = 12000.0 / 8192.0  # ~1.4648 Hz
    
    def __init__(self, i2c_address=0x60, i2c_bus=1):
        """
        Initialize SI5351 controller.
        
        Args:
            i2c_address: I2C address of SI5351 (default 0x60)
            i2c_bus: I2C bus number (default 1 for Pi compatibility)
        """
        # Initialize I2C bus
        # Use explicit bus number instead of board.I2C() to support both
        # Raspberry Pi 5 (which has bus 13 on GPIO) and other models (bus 1)
        from Adafruit_PureIO import smbus
        self.i2c = busio.I2C(board.SCL, board.SDA, frequency=100000)
        # Override to use specified bus
        self.i2c._i2c._i2c_bus = smbus.SMBus(i2c_bus)
        
        # Initialize SI5351
        try:
            self.si5351 = adafruit_si5351.SI5351(self.i2c, address=i2c_address)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize SI5351: {e}")
        
        self.base_frequency = 0
        self.pll_frequency = 0
        self.clock_divider = 0
        self.ppm_correction = 0.0
        
    def configure_for_wspr(self, frequency_hz: float, ppm_correction: float = 0.0):
        """
        Configure SI5351 for WSPR transmission at the specified frequency.
        
        The SI5351 will be configured to support the base frequency plus
        the 4 WSPR tones (0, 1.46, 2.93, 4.39 Hz offsets).
        
        Args:
            frequency_hz: Base WSPR frequency in Hz (e.g., 14097100 for 20m)
            ppm_correction: PPM correction for crystal accuracy (default 0)
        
        Raises:
            ValueError: If frequency is out of range
        """
        if not (8000 <= frequency_hz <= 160000000):
            raise ValueError("Frequency must be between 8 kHz and 160 MHz")
        
        self.base_frequency = frequency_hz
        self.ppm_correction = ppm_correction
        
        # PPM correction will be applied by adjusting the programmed frequencies
        # The actual crystal frequency differs from nominal by the PPM amount
        # actual_crystal = nominal_crystal × (1 + ppm/1e6)
        # When the chip multiplies: actual_pll = actual_crystal × multiplier
        # To compensate, we need to adjust the multiplier calculation
        
        # Calculate actual crystal frequency
        nominal_xtal = 25000000
        actual_xtal = nominal_xtal * (1.0 + ppm_correction / 1000000.0)
        
        # Configure PLL A for the transmission frequency
        # We want actual_pll / divider = desired_frequency
        # where actual_pll = actual_xtal × multiplier
        
        target_pll_freq = 750000000  # Target actual PLL frequency
        divider = int(round(target_pll_freq / frequency_hz))
        
        # Constrain divider to valid range (6 to 1800)
        divider = max(6, min(1800, divider))
        
        # Calculate required actual PLL frequency for desired output
        required_actual_pll = frequency_hz * divider
        
        # Calculate multiplier needed to achieve this with the actual crystal
        # actual_pll = actual_xtal × multiplier (can be fractional)
        pll_multiplier = required_actual_pll / actual_xtal
        
        # Check if multiplier is in valid range (15 to 90)
        if not (15 <= pll_multiplier <= 90):
            # Adjust divider to bring multiplier into range
            if pll_multiplier < 15:
                pll_multiplier = 15
            elif pll_multiplier > 90:
                pll_multiplier = 90
            required_actual_pll = actual_xtal * pll_multiplier
            divider = int(round(required_actual_pll / frequency_hz))
        
        # Use fractional mode for precise frequency control
        # This allows non-integer PLL multipliers
        pll_mult_int = int(pll_multiplier)
        pll_mult_frac = pll_multiplier - pll_mult_int
        pll_mult_num = int(pll_mult_frac * 1048575)  # 20-bit fractional part
        pll_mult_denom = 1048575
        
        self.si5351.pll_a.configure_fractional(pll_mult_int, pll_mult_num, pll_mult_denom)
        
        # Configure Clock 0 to use PLL A
        self.si5351.clock_0.configure_integer(self.si5351.pll_a, divider)
        
        # Store configuration (use actual fractional PLL frequency)
        self.pll_frequency = actual_xtal * pll_multiplier
        self.clock_divider = divider
        
        print(f"SI5351 configured:")
        print(f"  Base frequency: {frequency_hz / 1e6:.6f} MHz")
        if ppm_correction != 0:
            print(f"  PPM correction: {ppm_correction} ppm")
            print(f"  Actual crystal: {actual_xtal / 1e6:.6f} MHz (nominal: 25.000000 MHz)")
        print(f"  PLL A: {self.pll_frequency / 1e6:.6f} MHz (mult: {pll_multiplier:.6f})")
        print(f"  Clock divider: {divider}")
        print(f"  Actual output: {self.pll_frequency / divider / 1e6:.6f} MHz")
        
    def set_frequency(self, frequency_hz: float):
        """
        Set the output frequency precisely.
        
        This is used to shift between WSPR tones during transmission.
        
        Args:
            frequency_hz: Desired output frequency in Hz
        """
        # Calculate actual crystal frequency with PPM correction
        nominal_xtal = 25000000
        actual_xtal = nominal_xtal * (1.0 + self.ppm_correction / 1000000.0)
        
        # For larger frequency changes (like test tones), reconfigure PLL
        # For small changes (WSPR tones ~1.5 Hz apart), just change divider
        current_freq = self.pll_frequency / self.clock_divider
        freq_change = abs(frequency_hz - current_freq)
        
        if freq_change > 100:  # > 100 Hz change, reconfigure PLL
            # Calculate required actual PLL for desired output
            target_pll_freq = 750000000
            divider = int(round(target_pll_freq / frequency_hz))
            divider = max(6, min(1800, divider))
            
            required_actual_pll = frequency_hz * divider
            pll_multiplier = required_actual_pll / actual_xtal
            
            # Check if multiplier is in valid range (15 to 90)
            if not (15 <= pll_multiplier <= 90):
                if pll_multiplier < 15:
                    pll_multiplier = 15
                elif pll_multiplier > 90:
                    pll_multiplier = 90
                required_actual_pll = actual_xtal * pll_multiplier
                divider = int(round(required_actual_pll / frequency_hz))
            
            # Use fractional mode for precise control
            pll_mult_int = int(pll_multiplier)
            pll_mult_frac = pll_multiplier - pll_mult_int
            pll_mult_num = int(pll_mult_frac * 1048575)
            pll_mult_denom = 1048575
            
            self.si5351.pll_a.configure_fractional(pll_mult_int, pll_mult_num, pll_mult_denom)
            self.si5351.clock_0.configure_integer(self.si5351.pll_a, divider)
            
            self.pll_frequency = actual_xtal * pll_multiplier
            self.clock_divider = divider
            
            actual_output = self.pll_frequency / divider
            print(f"[DEBUG] Reconfigured: actual_xtal={actual_xtal/1e6:.6f} MHz, "
                  f"mult={pll_multiplier:.6f}, PLL={self.pll_frequency/1e6:.6f} MHz, "
                  f"div={divider}, output={actual_output/1e6:.6f} MHz")
        else:
            # Small frequency change (WSPR tones ~1.5 Hz apart)
            # Use fractional divider for precise control
            divider_value = self.pll_frequency / frequency_hz
            divider_int = int(divider_value)
            divider_frac = divider_value - divider_int
            divider_num = int(divider_frac * 1048575)
            divider_denom = 1048575
            
            # Ensure divider is in valid range
            if divider_int < 6:
                divider_int = 6
            elif divider_int > 1800:
                divider_int = 1800
            
            self.si5351.clock_0.configure_fractional(self.si5351.pll_a, divider_int, 
                                                     divider_num, divider_denom)
            self.clock_divider = divider_int + (divider_num / divider_denom)
    
    def transmit_symbol(self, symbol: int):
        """
        Transmit a single WSPR symbol by setting the appropriate frequency.
        
        Args:
            symbol: WSPR symbol value (0, 1, 2, or 3)
        
        Raises:
            ValueError: If symbol is not 0-3
        """
        if not (0 <= symbol <= 3):
            raise ValueError("Symbol must be 0, 1, 2, or 3")
        
        # Calculate frequency offset for this symbol
        freq_offset = symbol * self.WSPR_TONE_SPACING
        tx_freq = self.base_frequency + freq_offset
        
        self.set_frequency(tx_freq)
    
    def enable_output(self):
        """Enable RF output from Clock 0."""
        self.si5351.outputs_enabled = True
        print("SI5351 output enabled")
    
    def disable_output(self):
        """Disable RF output."""
        self.si5351.outputs_enabled = False
        print("SI5351 output disabled")
    
    def get_symbol_time(self) -> float:
        """
        Get the duration of one WSPR symbol in seconds.
        
        Returns:
            Symbol duration in seconds (~0.683s)
        """
        return self.WSPR_SYMBOL_TIME
    
    def get_tone_spacing(self) -> float:
        """
        Get the WSPR tone spacing in Hz.
        
        Returns:
            Tone spacing in Hz (~1.4648 Hz)
        """
        return self.WSPR_TONE_SPACING


if __name__ == "__main__":
    # Test the SI5351 controller
    print("Testing SI5351 Controller for WSPR")
    print("=" * 50)
    
    try:
        controller = SI5351Controller()
        
        # Configure for 20m WSPR (14.097100 MHz)
        wspr_20m = 14097100
        controller.configure_for_wspr(wspr_20m)
        
        print(f"\nSymbol time: {controller.get_symbol_time():.6f} seconds")
        print(f"Tone spacing: {controller.get_tone_spacing():.6f} Hz")
        
        # Enable output
        controller.enable_output()
        
        # Test transmitting each tone for 1 second
        print("\nTesting WSPR tones (1 second each):")
        for symbol in range(4):
            tone_freq = wspr_20m + symbol * controller.WSPR_TONE_SPACING
            print(f"  Symbol {symbol}: {tone_freq / 1e6:.6f} MHz")
            controller.transmit_symbol(symbol)
            time.sleep(1)
        
        # Disable output
        controller.disable_output()
        
        print("\nTest completed successfully!")
        
    except Exception as e:
        print(f"\nError: {e}")
        print("\nMake sure:")
        print("  1. SI5351 is connected to I2C (SDA/SCL)")
        print("  2. I2C is enabled on your Raspberry Pi")
        print("  3. You have the correct permissions (try with sudo)")
