#!/usr/bin/env python3

import sys
import re

def main():
    if len(sys.argv) != 2:
        print("Usage: python script.py filename")
        sys.exit(1)
    
    filename = sys.argv[1]
    base_offset = None
    output_lines = []
    
    try:
        with open(filename, 'r') as file:
            for line in file:
                line = line.strip()
                
                if line.startswith('@'):
                    # Extract hex number from @ line
                    hex_addr = line[1:]  # Remove @ prefix
                    
                    if base_offset is None:
                        # First @ line - store as base offset
                        base_offset = int(hex_addr, 16)
                        output_lines.append("@00000000")
                    else:
                        # Subtract base offset from current address, then shift right by 1
                        current_addr = int(hex_addr, 16)
                        adjusted_addr = (current_addr - base_offset) >> 1  # Divide by 2
                        output_lines.append(f"@{adjusted_addr:08X}")
                
                else:
                    # Process hex bytes - pair them and swap endianness
                    bytes_in_line = line.split()
                    
                    # Clean bytes and remove empty entries
                    clean_bytes = []
                    for byte in bytes_in_line:
                        clean_byte = byte.strip().upper()
                        if clean_byte:  # Skip empty strings
                            clean_bytes.append(clean_byte)
                    
                    # Process bytes in pairs, swapping endianness
                    for i in range(0, len(clean_bytes), 2):
                        if i + 1 < len(clean_bytes):
                            # Pair available - swap byte order (little-endian to big-endian)
                            byte1 = clean_bytes[i]      # Low byte
                            byte2 = clean_bytes[i + 1]  # High byte
                            word = byte2 + byte1        # Swap: high byte first
                            output_lines.append(word)
                        else:
                            # Odd byte at end - pad with 00
                            byte1 = clean_bytes[i]
                            word = "00" + byte1         # Pad high byte with 00
                            output_lines.append(word)
        
        # Write back to the original file
        with open(filename, 'w') as file:
            for line in output_lines:
                file.write(line + '\n')
                
        print(f"Processed {filename} - converted bytes to words with endianness swap and address translation")
                
    except FileNotFoundError:
        print(f"Error: File '{filename}' not found")
        sys.exit(1)
    except ValueError as e:
        print(f"Error: Invalid hex value - {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()