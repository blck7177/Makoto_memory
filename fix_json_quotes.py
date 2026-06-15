#!/usr/bin/env python3
import json

# Read the file
with open('core/Memory_Generation/test_data/conversation.jsonl', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace curly quotes with straight quotes
replacements = [
    ('"', '"'),  # Left curly double quote
    ('"', '"'),  # Right curly double quote
    (''', "'"),  # Left curly single quote
    (''', "'"),  # Right curly single quote
]

for old, new in replacements:
    content = content.replace(old, new)

# Write back
with open('core/Memory_Generation/test_data/conversation.jsonl', 'w', encoding='utf-8') as f:
    f.write(content)

# Validate
try:
    with open('core/Memory_Generation/test_data/conversation.jsonl', 'r', encoding='utf-8') as f:
        data = json.load(f)
    print(f'✓ File is now valid JSON with {len(data)} entries')
except json.JSONDecodeError as e:
    print(f'✗ Still has JSON Error: {e}')
    print(f'  Line: {e.lineno}, Column: {e.colno}')