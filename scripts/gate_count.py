import sys

# Define the substrings to search for
keywords = ["AND_", "OR_", "NOT_", "NAND_", "NOR_","MUX_", "XOR_", "ANDNOT_", "ORNOT_","XNOR_","DFFE_PP_","DFF_P_","SDFFCE_PN0P_","SDFF_PN0_","SDFFE_PN0P_","SDFFE_PP0P_","SDFFE_PP1P_","SDFFE_PN0N_","SDFF_PP0_","SDFFCE_PP0P_","SDFF_PN1_", "SDFFCE_PP1P_","DFFE_PN_", "SDFFE_PN1N_"]


def find_matching_lines(filename):
    # Initialize counts
    total_count = 0
    keyword_counts = {key: 0 for key in keywords}

    try:
        with open(filename, 'r') as file:
            for line_number, line in enumerate(file, 1):
                for keyword in keywords:
                    if keyword in line:
                        keyword_counts[keyword] += line.count(keyword)
                        total_count += line.count(keyword)
        print(f"Total gates found: {total_count}")
        for keyword in keywords:
            print(f"{keyword.strip('_')}: {keyword_counts[keyword]}")

    except FileNotFoundError:
        print(f"File not found: {filename}")
    except Exception as e:
        print(f"An error occurred: {e}")

# Replace with your actual file
file = sys.argv[1]
find_matching_lines(file)
