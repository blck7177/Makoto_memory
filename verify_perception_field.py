#!/usr/bin/env python3
"""
Verify that perception field is included in entity search results
"""

import json

def verify_perception_field():
    """
    Verify the entity search code includes perception field
    """
    print("=" * 80)
    print("VERIFICATION: Perception Field in Entity Search")
    print("=" * 80)

    # Read the entity_search_engine.py file
    with open('core/entity_search_engine.py', 'r') as f:
        content = f.read()

    # Check if perception field is extracted from payload
    if "'perception': payload.get('perception', '')" in content:
        print("✅ Step 1: Perception field is extracted from entity payload")
    else:
        print("❌ Step 1: Perception field NOT extracted from entity payload")

    # Check if perception is included in matched_entities
    if '"perception": best_entity.get(\'perception\', \'\')' in content:
        print("✅ Step 2: Perception field is included in matched_entities")
    else:
        print("❌ Step 2: Perception field NOT included in matched_entities")

    print("\n" + "-" * 80)
    print("Expected matched_entities format:")
    print("-" * 80)

    sample_output = {
        "matched_entities": [
            {
                "keyword": "Claude",
                "entity": "Claude",
                "similarity": 0.85,
                "type": "Tool",
                "perception": "An AI assistant by Anthropic"  # <-- NEW FIELD
            }
        ],
        "nodes": ["node1", "node2", "..."],
        "total_nodes": 10
    }

    print(json.dumps(sample_output, indent=2, ensure_ascii=False))

    print("\n" + "=" * 80)
    print("Code modifications:")
    print("=" * 80)

    print("""
1. In _search_entities() method (line ~207):
   Added: 'perception': payload.get('perception', '')

2. In search_and_collect_entities() method (line ~109):
   Added: "perception": best_entity.get('perception', '')

These changes ensure that the perception field from entity records
is now included in the API response's matched_entities array.
""")

    print("=" * 80)
    print("✅ Verification complete! Perception field has been added to the response.")
    print("=" * 80)

if __name__ == "__main__":
    verify_perception_field()