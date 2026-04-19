#!/usr/bin/env python3
"""WSPR transmitter using SI5351 clock generator over I2C.
Copyright (C) 2026 Erica Zavaleta

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; version 2 of the License.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""

import argparse
import time
import signal
import sys
from datetime import datetime, timezone
from wspr_encoder import WsprEncoder
from si5351_controller import SI5351Controller


class WSPRTransmitter:
    def __init__(self, callsign: str, grid_locator: str, power_dbm: int,
                 frequency_hz: float, ppm_correction: float = 0.0, i2c_bus: int = 1):
        self.callsign = callsign
        self.grid_locator = grid_locator
        self.power_dbm = power_dbm
        self.frequency_hz = frequency_hz
        self.ppm_correction = ppm_correction
        
        print("Encoding WSPR message...")
        self.encoder = WsprEncoder(callsign, grid_locator, power_dbm)
        self.symbols = self.encoder.get_symbols()
        print(f"  Generated {len(self.symbols)} symbols")
        
        print("\nInitializing SI5351...")
        self.controller = SI5351Controller(i2c_bus=i2c_bus)
        self.controller.configure_for_wspr(frequency_hz, ppm_correction)
        
        self.running = False
        self.transmission_count = 0
        
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        print("\n\nShutting down...")
        self.running = False
        self.controller.disable_output()
        sys.exit(0)
    
    def wait_for_even_minute(self):
        """Wait until 1 second into the next even UTC minute."""
        while True:
            now = datetime.now(timezone.utc)
            minute = now.minute
            second = now.second
            
            if minute % 2 == 0:
                # We're in an even minute
                if second == 1 and now.microsecond < 500000:
                    # We're at second 1, ready to transmit!
                    return now
                elif second > 1 or (second == 1 and now.microsecond >= 500000):
                    # We're past the transmission window, wait for next even minute
                    seconds_until_next = 120 - second + 1
                else:
                    # Wait until 1 second into this minute (second is 0)
                    seconds_until_next = 1 - second - (now.microsecond / 1000000.0)
                    if seconds_until_next <= 0.05:
                        # Very close, wait a tiny bit more and check again
                        time.sleep(0.01)
                        continue
            else:
                # We're in an odd minute, wait for the next even minute
                seconds_until_next = 60 - second + 1
            
            # Account for microseconds
            sleep_time = seconds_until_next - (now.microsecond / 1000000.0)
            
            if sleep_time > 0.1:
                print(f"\rWaiting {sleep_time:.1f}s for next transmission window...", end='', flush=True)
                time.sleep(min(sleep_time - 0.1, 1.0))
            else:
                time.sleep(0.01)
    
    def transmit_once(self):
        """Transmit one complete WSPR message (162 symbols, ~110.6 seconds)."""
        symbol_time = self.controller.get_symbol_time()
        total_time = symbol_time * len(self.symbols)
        
        self.transmission_count += 1
        
        print(f"\n{'=' * 70}")
        print(f"Transmission #{self.transmission_count}")
        print(f"{'=' * 70}")
        print(f"Callsign:     {self.callsign}")
        print(f"Grid:         {self.grid_locator}")
        print(f"Power:        {self.power_dbm} dBm")
        print(f"Frequency:    {self.frequency_hz / 1e6:.6f} MHz")
        print(f"Duration:     {total_time:.1f} seconds ({len(self.symbols)} symbols)")
        
        start_time = self.wait_for_even_minute()
        
        print(f"\n\nStarting transmission at {start_time.strftime('%H:%M:%S')} UTC")
        print(f"Tone spacing: {self.controller.get_tone_spacing():.4f} Hz")
        print(f"Symbol time:  {symbol_time:.3f} seconds")
        print("-" * 70)
        
        self.controller.enable_output()
        time.sleep(0.05)
        
        try:
            start_timestamp = time.monotonic()
            
            for i, symbol in enumerate(self.symbols):
                if not self.running:
                    break
                
                target_time = start_timestamp + (i * symbol_time)
                self.controller.transmit_symbol(symbol)
                
                # Progress indicator
                if (i + 1) % 27 == 0 or i == 0:
                    elapsed = time.monotonic() - start_timestamp
                    progress = ((i + 1) / len(self.symbols)) * 100
                    freq_offset = symbol * self.controller.get_tone_spacing()
                    print(f"Symbol {i+1:3d}/{len(self.symbols)} [{progress:5.1f}%] "
                          f"| Value: {symbol} | Offset: {freq_offset:+6.3f} Hz | "
                          f"Elapsed: {elapsed:6.1f}s")
                
                sleep_time = target_time - time.monotonic()
                if sleep_time > 0:
                    time.sleep(sleep_time)
                elif sleep_time < -0.1:
                    # We're running late
                    print(f"  WARNING: Running {-sleep_time:.3f}s late at symbol {i+1}")
            
            actual_duration = time.monotonic() - start_timestamp
            print("-" * 70)
            print(f"Transmission complete!")
            print(f"Expected duration: {total_time:.2f}s")
            print(f"Actual duration:   {actual_duration:.2f}s")
            print(f"Timing error:      {actual_duration - total_time:+.3f}s")
            
        finally:
            self.controller.disable_output()
    
    def transmit_continuous(self, max_transmissions: int = None):
        self.running = True
        
        print("\n" + "=" * 70)
        print("WSPR CONTINUOUS TRANSMITTER")
        print("=" * 70)
        print("\nPress Ctrl+C to stop")
        
        try:
            count = 0
            while self.running:
                if max_transmissions and count >= max_transmissions:
                    break
                
                self.transmit_once()
                count += 1
                
                if self.running:
                    print(f"\nWaiting for next transmission window...")
                    time.sleep(2)  # Brief pause between transmissions
        
        except KeyboardInterrupt:
            print("\n\nTransmission stopped by user.")
        finally:
            self.controller.disable_output()
            print(f"\nTotal transmissions: {self.transmission_count}")
    
    def transmit_test_tone(self, duration: int = None, frequency_offset: float = 0.0):
        self.running = True
        
        test_freq = self.frequency_hz + frequency_offset
        
        print("\n" + "=" * 70)
        print("TEST TONE MODE")
        print("=" * 70)
        print(f"Base Freq:    {self.frequency_hz / 1e6:.6f} MHz")
        if frequency_offset != 0:
            print(f"Offset:       {frequency_offset:+.1f} Hz")
            print(f"Test Freq:    {test_freq / 1e6:.6f} MHz  ← TRANSMITTING HERE")
        else:
            print(f"Test Freq:    {test_freq / 1e6:.6f} MHz")
        print(f"PPM:          {self.ppm_correction}")
        if duration:
            print(f"Duration:     {duration} seconds")
        else:
            print(f"Duration:     Continuous (press Ctrl+C to stop)")
        print("=" * 70)
        print("\nWARNING: This transmits a continuous carrier.")
        print("Ensure your antenna is properly connected and filtered.")
        print("\n" + "=" * 70)
        
        print("\nStarting in: ", end='', flush=True)
        for i in range(5, 0, -1):
            print(f"{i}... ", end='', flush=True)
            time.sleep(1)
        print("TRANSMITTING!\n")
        
        start_time = time.monotonic()
        try:
            if frequency_offset != 0:
                self.controller.set_frequency(test_freq)
            else:
                self.controller.transmit_symbol(0)
            
            self.controller.enable_output()
            print(f"Transmitting at {test_freq / 1e6:.6f} MHz")
            if frequency_offset != 0:
                print(f"Offset from WSPR center: {frequency_offset:+.1f} Hz")
            print("Press Ctrl+C to stop\n")
            
            if duration:
                while self.running and (time.monotonic() - start_time) < duration:
                    elapsed = time.monotonic() - start_time
                    remaining = duration - elapsed
                    print(f"\rElapsed: {elapsed:.1f}s | Remaining: {remaining:.1f}s   ", 
                          end='', flush=True)
                    time.sleep(0.1)
                print()  # New line after completion
            else:
                while self.running:
                    elapsed = time.monotonic() - start_time
                    print(f"\rTransmitting... Elapsed: {elapsed:.1f}s   ", 
                          end='', flush=True)
                    time.sleep(0.1)
        
        except KeyboardInterrupt:
            print("\n\nTest tone stopped by user.")
        finally:
            self.controller.disable_output()
            total_time = time.monotonic() - start_time
            print(f"\nTest tone transmitted for {total_time:.1f} seconds.")


# Common WSPR frequencies (in Hz)
WSPR_FREQUENCIES = {
    "2190m": 136000,
    "630m":  474200,
    "160m":  1838100,
    "80m":   3570100,
    "60m":   5288700,
    "40m":   7040100,
    "30m":   10140200,
    "20m":   14097100,
    "17m":   18106100,
    "15m":   21096100,
    "12m":   24926100,
    "10m":   28126100,
    "6m":    50294500,
    "2m":    144490500,
}


def main():
    parser = argparse.ArgumentParser(
        description="WSPR Transmitter using SI5351",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Common WSPR Frequencies:
{chr(10).join(f"  {band:>6s}: {freq/1e6:10.6f} MHz" for band, freq in WSPR_FREQUENCIES.items())}

Examples:
  # Transmit WSPR on 20m
  python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m
  
  # Transmit test tone for 30 seconds
  python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --tone --tone-duration 30
  
  # Test tone offset +1000 Hz from WSPR frequency
  python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -b 20m --tone --tone-offset 1000
  
  # Continuous test tone (press Ctrl+C to stop)
  python wspr_transmitter.py -c W7WXR -g EN16 -p 20 -f 14097100 --tone
        """
    )
    
    parser.add_argument("-c", "--callsign", required=True,
                        help="Your amateur radio callsign")
    parser.add_argument("-g", "--grid", required=True,
                        help="Maidenhead grid square (4 characters, e.g., EN16)")
    parser.add_argument("-p", "--power", type=int, required=True,
                        help="TX power in dBm (e.g., 20 = 100mW, 23 = 200mW, 27 = 500mW)")
    
    freq_group = parser.add_mutually_exclusive_group(required=True)
    freq_group.add_argument("-b", "--band", choices=WSPR_FREQUENCIES.keys(),
                           help="WSPR band (e.g., 20m)")
    freq_group.add_argument("-f", "--frequency", type=float,
                           help="Frequency in Hz (e.g., 14097100)")
    
    parser.add_argument("--ppm", type=float, default=0.0,
                        help="PPM correction for SI5351 crystal (default: 0)")
    parser.add_argument("--i2c-bus", type=int, default=1,
                        help="I2C bus number (default: 1)")
    parser.add_argument("-n", "--count", type=int,
                        help="Number of transmissions (default: continuous)")
    parser.add_argument("--once", action="store_true",
                        help="Transmit once and exit")
    parser.add_argument("--tone", action="store_true",
                        help="Transmit test tone (continuous carrier) instead of WSPR")
    parser.add_argument("--tone-duration", type=int, metavar="SECONDS",
                        help="Test tone duration in seconds (default: infinite)")
    parser.add_argument("--tone-offset", type=float, metavar="HZ", default=0.0,
                        help="Frequency offset in Hz for test tone (e.g., 1000 for +1kHz)")
    
    args = parser.parse_args()
    
    if args.band:
        frequency = WSPR_FREQUENCIES[args.band]
    else:
        frequency = args.frequency
    
    try:
        transmitter = WSPRTransmitter(
            args.callsign.upper(),
            args.grid.upper(),
            args.power,
            frequency,
            args.ppm,
            args.i2c_bus
        )
        
        if args.tone:
            transmitter.transmit_test_tone(args.tone_duration, args.tone_offset)
        elif args.once:
            transmitter.running = True
            transmitter.transmit_once()
        else:
            transmitter.transmit_continuous(args.count)
        
        return 0
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
