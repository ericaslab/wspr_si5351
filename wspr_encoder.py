"""WSPR message encoder - generates 162 4-FSK symbols from callsign, grid, and power.
Copyright (C) 2026 Erica Zavaleta

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; version 2 of the License.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
"""

import numpy as np


class WsprEncoder:
    # 162-bit synchronization vector
    SYNC_VECTOR = np.array([
        1, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 1, 1, 0, 0, 0,
        1, 0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0,
        0, 1, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 0, 0, 1, 1,
        0, 1, 0, 0, 0, 1, 1, 0, 1, 0, 0, 0, 0, 1, 1, 0, 1, 0,
        1, 0, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0, 1, 1, 0, 0, 0, 1,
        1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1,
        0, 0, 1, 1, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 0, 1,
        1, 1, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0, 0, 0, 0,
        0, 0, 0, 1, 1, 0, 1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0, 0
    ], dtype=np.uint8)
    
    MSG_SIZE = 162
    
    def __init__(self, callsign: str, grid_locator: str, power_dbm: int):
        if not callsign or len(callsign) > 6:
            raise ValueError("Callsign must be 1-6 characters")
        if len(grid_locator) != 4:
            raise ValueError("Grid locator must be exactly 4 characters")
        if not (0 <= power_dbm <= 60):
            raise ValueError("Power must be between 0 and 60 dBm")
        
        self.callsign = callsign.upper()
        self.grid_locator = grid_locator.upper()
        self.power_dbm = power_dbm
        self.symbols = self._generate_symbols()
    
    @staticmethod
    def _get_character_value(ch: str) -> int:
        """Map character to WSPR numeric value: 0-9, A-Z→10-35, space→36."""
        if ch.isdigit():
            return ord(ch) - ord('0')
        elif ch.isalpha():
            return 10 + ord(ch.upper()) - ord('A')
        elif ch == ' ':
            return 36
        return 0
    
    @staticmethod
    def _calculate_parity(value: int) -> int:
        """Return parity (0 or 1) of set bits in value."""
        parity = 0
        while value:
            parity ^= 1
            value &= value - 1
        return parity
    
    @staticmethod
    def _reverse_bits(byte: int) -> int:
        """Reverse the bits in a byte."""
        result = 0
        for _ in range(8):
            result = (result << 1) | (byte & 1)
            byte >>= 1
        return result
    
    def _generate_symbols(self) -> np.ndarray:
        """Generate 162 WSPR symbols from callsign, grid, and power."""
        # Pad callsign and align based on digit position
        call = [' '] * 6
        
        if len(self.callsign) >= 2 and self.callsign[1].isdigit():
            # Numeric second character: shift right
            for i, ch in enumerate(self.callsign[:5]):
                call[i + 1] = ch
        elif len(self.callsign) >= 3 and self.callsign[2].isdigit():
            # Numeric third character: use as-is
            for i, ch in enumerate(self.callsign[:6]):
                call[i] = ch
        
        # Encode callsign into integer N
        N = self._get_character_value(call[0])
        N = N * 36 + self._get_character_value(call[1])
        N = N * 10 + self._get_character_value(call[2])
        N = N * 27 + self._get_character_value(call[3]) - 10
        N = N * 27 + self._get_character_value(call[4]) - 10
        N = N * 27 + self._get_character_value(call[5]) - 10
        
        # Encode grid locator and power into integer M
        M1 = (179 - 10 * (ord(self.grid_locator[0]) - ord('A')) - 
              (ord(self.grid_locator[2]) - ord('0'))) * 180 + \
             (10 * (ord(self.grid_locator[1]) - ord('A'))) + \
             (ord(self.grid_locator[3]) - ord('0'))
        M = M1 * 128 + self.power_dbm + 64
        
        # Initialize symbols with sync vector
        symbols = self.SYNC_VECTOR.copy()
        
        # Convolutional encoding with bit-reversed interleaving
        # We maintain a running index and find the next valid reversed address each time
        reg = 0
        bit_index = 0  # Tracks where we are in the 256-value bit-reversed sequence
        
        def get_next_address():
            """Find the next index whose bit-reversal is < 162"""
            nonlocal bit_index
            while True:
                reversed_val = self._reverse_bits(bit_index)
                bit_index += 1
                if reversed_val < self.MSG_SIZE:
                    return reversed_val
        
        # Encode N (callsign) - 28 bits
        for i in range(27, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            if N & (1 << i):
                reg |= 1
            
            # Two symbols per bit
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
        
        # Encode M (grid + power) - 22 bits
        for i in range(21, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            if M & (1 << i):
                reg |= 1
            
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
        
        # Final encoding - 31 zero bits flush through shift register
        for i in range(30, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            
            addr = get_next_address()
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
        
        return symbols
    
    def get_symbols(self) -> np.ndarray:
        return self.symbols


if __name__ == "__main__":
    # Test the encoder
    encoder = WsprEncoder("W7WXR", "EN16", 20)
    symbols = encoder.get_symbols()
    
    print(f"Callsign: {encoder.callsign}")
    print(f"Grid: {encoder.grid_locator}")
    print(f"Power: {encoder.power_dbm} dBm")
    print(f"\nGenerated {len(symbols)} symbols:")
    print(symbols)
    print(f"\nSymbol range: {symbols.min()} to {symbols.max()}")
