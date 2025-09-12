#!/usr/bin/env python3

import os
import pandas as pd
from pathlib import Path

def consolidate_gate_counts():
    """
    Consolidate gate_count.csv files from multiple folders into a single CSV.
    Each folder's gate count becomes a column named after the folder.
    """
    
    current_dir = Path('.')
    consolidated_data = None
    folder_names = []
    
    # Get all directories in current directory
    folders = [item for item in current_dir.iterdir() 
               if item.is_dir() and not item.name.startswith('.')]
    
    if not folders:
        print("No folders found in current directory")
        return
    
    print(f"Found {len(folders)} folders: {[f.name for f in folders]}")
    
    # Process each folder
    for folder in sorted(folders):  # Sort for consistent column order
        gate_count_file = folder / 'gate_count.csv'
        
        if gate_count_file.exists():
            print(f"Processing {folder.name}...")
            
            try:
                # Read the gate_count.csv file
                df = pd.read_csv(gate_count_file)
                
                # Verify expected columns exist
                if 'Version' not in df.columns or 'Gate Count' not in df.columns:
                    print(f"Warning: {folder.name}/gate_count.csv doesn't have expected columns")
                    continue
                
                # Rename 'Gate Count' column to folder name
                df_renamed = df[['Version', 'Gate Count']].copy()
                df_renamed = df_renamed.rename(columns={'Gate Count': folder.name})
                
                # Merge with consolidated data
                if consolidated_data is None:
                    consolidated_data = df_renamed
                else:
                    consolidated_data = pd.merge(consolidated_data, df_renamed, 
                                               on='Version', how='outer')
                
                folder_names.append(folder.name)
                
            except Exception as e:
                print(f"Error processing {folder.name}: {str(e)}")
        else:
            print(f"Warning: {folder.name}/gate_count.csv not found")
    
    # Save consolidated data
    if consolidated_data is not None and not consolidated_data.empty:
        # Sort by Version to ensure proper order
        consolidated_data = consolidated_data.sort_values('Version').reset_index(drop=True)
        
        output_file = 'consolidated_gate_counts.csv'
        consolidated_data.to_csv(output_file, index=False)
        
        print(f"\nConsolidation complete!")
        print(f"Output saved to: {output_file}")
        print(f"Columns: Version, {', '.join(sorted(folder_names))}")
        print(f"Total rows: {len(consolidated_data)}")
        
        # Show preview of the data
        print(f"\nPreview of consolidated data:")
        print(consolidated_data.head())
        
    else:
        print("No valid data found to consolidate")

if __name__ == "__main__":
    consolidate_gate_counts()