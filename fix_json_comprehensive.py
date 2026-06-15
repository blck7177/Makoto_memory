#!/usr/bin/env python3
import json
import re

# Read the file
with open('core/Memory_Generation/test_data/conversation.jsonl', 'r', encoding='utf-8') as f:
    content = f.read()

# First, escape quotes that are inside the values
# This is tricky because we need to preserve the JSON structure quotes

# Split by lines and process each line
lines = content.split('\n')
fixed_lines = []

for line in lines:
    # If it's a response or user_input line
    if '"response":' in line or '"user_input":' in line:
        # Find the value part (between : " and ",)
        match = re.match(r'(\s*"(?:response|user_input)":\s*")(.*)("),$', line)
        if match:
            prefix = match.group(1)
            value = match.group(2)
            suffix = match.group(3) + ','
            
            # In the value, escape any unescaped quotes
            # Replace " with \" but not if it's already escaped
            value = value.replace('\\"', '___ESCAPED_QUOTE___')  # Temporarily mark already escaped quotes
            value = value.replace('"', '\\"')  # Escape unescaped quotes
            value = value.replace('___ESCAPED_QUOTE___', '\\"')  # Restore already escaped quotes
            
            line = prefix + value + suffix
    
    fixed_lines.append(line)

# Join back
content = '\n'.join(fixed_lines)

# Write back
with open('core/Memory_Generation/test_data/conversation.jsonl', 'w', encoding='utf-8') as f:
    f.write(content)

# Validate
try:
    with open('core/Memory_Generation/test_data/conversation.jsonl', 'r', encoding='utf-8') as f:
        data = json.load(f)
    print(f'✓ File is now valid JSON with {len(data)} entries')
    print(f'✓ First entry has keys: {list(data[0].keys())}')
except json.JSONDecodeError as e:
    print(f'✗ Still has JSON Error: {e}')
    print(f'  Line: {e.lineno}, Column: {e.colno}')
    
    # Show the problematic line
    with open('core/Memory_Generation/test_data/conversation.jsonl', 'r') as f:
        lines = f.readlines()
        if e.lineno <= len(lines):
            print(f'  Content: {lines[e.lineno-1][:200]}...')