import sys

# Define the substrings to search for - ORDER MATTERS! Longest first to avoid substring matches
keywords = [
    # Longer keywords first to prevent substring matching
    "SDFFCE_PN0P_", "SDFFCE_PP0P_", "SDFFCE_PP1P_", "SDFFE_PN0P_", "SDFFE_PP0P_",
    "SDFFE_PP1P_", "SDFFE_PN0N_", "SDFFE_PN1N_", "SDFF_PN0_", "SDFF_PP0_", 
    "SDFF_PN1_", "DFFE_PP_", "DFFE_PN_", "DFF_PP0_", "DFF_P_", "DFF_N_",
    "ANDNOT_", "ORNOT_", "NAND_", "XNOR_", "AND_", "NOR_", "NOT_", "XOR_", "OR_", "MUX_",
    "SR_NN_", "SR_NP_", "SR_PN_", "SR_PP_"
]

def find_matching_lines(filename):
    """Count gate instances, avoiding double-counting due to substring matches"""
    total_count = 0
    keyword_counts = {key: 0 for key in keywords}
    
    try:
        with open(filename, 'r') as file:
            for line_number, line in enumerate(file, 1):
                stripped = line.strip()
                
                # Skip comments and non-gate lines
                if not stripped or stripped.startswith('//') or stripped.startswith('/*'):
                    continue
                    
                # Check if line starts with any gate prefix (most accurate method)
                gate_found = False
                for keyword in keywords:
                    if stripped.startswith(keyword):
                        keyword_counts[keyword] += 1
                        total_count += 1
                        gate_found = True
                        break  # Only count the first (most specific) match

        
        print(f"Total gates found: {total_count}")
        for keyword in keywords:
            gate_name = keyword.strip('_')
            print(f"{gate_name}: {keyword_counts[keyword]}")
            
    except FileNotFoundError:
        print(f"File not found: {filename}")
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python gate_count.py <netlist_file>")
        sys.exit(1)
    
    find_matching_lines(sys.argv[1])