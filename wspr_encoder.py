"""
WSPR Message Encoder

This module encodes callsign, grid locator, and power information into
162 WSPR symbols for transmission.

Based on the WSPR protocol specification:
- 162 symbols transmitted over ~110.6 seconds
- 4-FSK modulation with 1.4648 Hz tone spacing
- Symbol values: 0, 1, 2, or 3

Copyright © 2026 Erica - WSPR Python Implementation
"""

import numpy as np


class WsprEncoder:
    """
    WSPR message encoder that generates 162 symbols from callsign, 
    grid locator, and power level.
    """
    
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
        """
        Initialize WSPR encoder with transmission parameters.
        
        Args:
            callsign: Amateur radio callsign (e.g., "W7WXR")
            grid_locator: Maidenhead grid square, 4 characters (e.g., "EN16")
            power_dbm: Transmission power in dBm (e.g., 20 for 100mW)
        
        Raises:
            ValueError: If parameters are invalid
        """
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
        """
        Convert a character to its numeric value for WSPR encoding.
        
        Args:
            ch: Single character (digit, letter, or space)
        
        Returns:
            Numeric value: 0-9 for digits, 10-35 for letters, 36 for space
        """
        if ch.isdigit():
            return ord(ch) - ord('0')
        elif ch.isalpha():
            return 10 + ord(ch.upper()) - ord('A')
        elif ch == ' ':
            return 36
        return 0
    
    @staticmethod
    def _calculate_parity(value: int) -> int:
        """
        Calculate parity bit for convolutional encoding.
        
        Args:
            value: Integer value to calculate parity for
        
        Returns:
            Parity bit (0 or 1)
        """
        parity = 0
        while value:
            parity ^= 1
            value &= value - 1
        return parity
    
    @staticmethod
    def _reverse_bits(byte: int) -> int:
        """
        Reverse the bits in a byte.
        
        Args:
            byte: Input byte (0-255)
        
        Returns:
            Byte with reversed bit order
        """
        result = 0
        for _ in range(8):
            result = (result << 1) | (byte & 1)
            byte >>= 1
        return result
    
    def _reverse_address(self, index: int) -> int:
        """
        Calculate reversed bit address for symbol interleaving.
        
        Args:
            index: Current address index
        
        Returns:
            Reversed bit address within valid range
        """
        while True:
            reversed_val = self._reverse_bits(index) >> 1
            if reversed_val < self.MSG_SIZE:
                return reversed_val
            index += 1
    
    def _generate_symbols(self) -> np.ndarray:
        """
        Generate 162 WSPR symbols from callsign, grid locator, and power.
        
        Returns:
            NumPy array of 162 symbols (values 0-3)
        """
        # Prepare callsign (pad with spaces and align properly)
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
        
        # Convolutional encoding
        reg = 0
        reverse_index = 0
        
        # Encode N (callsign)
        for i in range(27, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            if N & (1 << i):
                reg |= 1
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            reverse_index += 1
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
            reverse_index += 1
        
        # Encode M (grid + power)
        for i in range(21, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            if M & (1 << i):
                reg |= 1
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            reverse_index += 1
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
            reverse_index += 1
        
        # Final encoding (31 iterations)
        for i in range(30, -1, -1):
            reg = (reg << 1) & 0xFFFFFFFF
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xF2D05351)
            reverse_index += 1
            
            addr = self._reverse_address(reverse_index)
            symbols[addr] += 2 * self._calculate_parity(reg & 0xE4613C47)
            reverse_index += 1
        
        return symbols
    
    def get_symbols(self) -> np.ndarray:
        """
        Get the generated WSPR symbols.
        
        Returns:
            NumPy array of 162 symbols (values 0-3)
        """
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
