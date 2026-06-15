#!/usr/bin/env python3
import json
import sys
from pathlib import Path

def clean_json_structure(input_file, output_file=None):
    """Clean and format JSON file with proper indentation."""
    
    # Read the JSON file
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        print(f"Successfully loaded JSON from {input_file}")
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON: {e}")
        return False
    except FileNotFoundError:
        print(f"File not found: {input_file}")
        return False
    
    # Determine output file
    if output_file is None:
        output_file = input_file
    
    # Write cleaned JSON with proper formatting
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=False)
        print(f"Successfully cleaned and saved JSON to {output_file}")
        
        # Print basic structure info
        print(f"\nJSON Structure Overview:")
        print(f"- Type: {type(data).__name__}")
        if isinstance(data, dict):
            print(f"- Keys: {list(data.keys())}")
            for key, value in data.items():
                if isinstance(value, list):
                    print(f"  - {key}: list with {len(value)} items")
                elif isinstance(value, dict):
                    print(f"  - {key}: dict with {len(value)} keys")
                else:
                    print(f"  - {key}: {type(value).__name__}")
        elif isinstance(data, list):
            print(f"- Length: {len(data)} items")
            if data:
                print(f"- First item type: {type(data[0]).__name__}")
        
        return True
    except Exception as e:
        print(f"Error writing cleaned JSON: {e}")
        return False

if __name__ == "__main__":
    input_file = "/Users/jieye/Memory/container/core/Memory_Generation/test_data/test_graph_result_20250813_190421.json"
    
    # Clean the file (overwrite original)
    success = clean_json_structure(input_file)
    
    if success:
        print("\n✓ JSON file has been cleaned and properly formatted")
    else:
        print("\n✗ Failed to clean JSON file")
        sys.exit(1)