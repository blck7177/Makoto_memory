"""
Generate UUID-based nodes with parent-child relationships
Creates interconnected nodes for categories and entities with explanations
"""

import os
import json
import uuid
from typing import Dict, List, Any
from datetime import datetime


class UUIDNodeGenerator:
    """
    Generate UUID-based nodes with hierarchical relationships
    """
    
    def __init__(self):
        """Initialize the UUID node generator"""
        # Track all generated UUIDs for validation
        self.uuid_mapping = {}  # term -> uuid
        self.nodes = []  # All generated nodes
        
    def generate_uuid(self, term: str) -> str:
        """
        Generate and track UUID for a term
        
        Args:
            term: The term (category or entity)
            
        Returns:
            Generated UUID string
        """
        if term not in self.uuid_mapping:
            self.uuid_mapping[term] = str(uuid.uuid4())
        return self.uuid_mapping[term]
    
    def create_category_node(self, category_name: str, explanation_data: Dict[str, str]) -> Dict[str, Any]:
        """
        Create a node for a category (母系)
        
        Args:
            category_name: Name of the category
            explanation_data: Contains explanation and question
            
        Returns:
            Category node dictionary
        """
        node = {
            "id": self.generate_uuid(category_name),
            "name": category_name,
            "type": "category",  # 标记为母系类别
            "level": "parent",
            "explanation": explanation_data.get("explanation", ""),
            "question": explanation_data.get("question", f"什么是{category_name}？"),
            "children": [],  # Will be filled with child UUIDs
            "parent": None,  # Categories have no parent
            "created_at": datetime.now().isoformat()
        }
        return node
    
    def create_entity_node(self, entity_name: str, 
                          parent_category: str,
                          parent_uuid: str,
                          explanation_data: Dict[str, str]) -> Dict[str, Any]:
        """
        Create a node for an entity (子系)
        
        Args:
            entity_name: Name of the entity
            parent_category: Name of parent category
            parent_uuid: UUID of parent category
            explanation_data: Contains explanation and question
            
        Returns:
            Entity node dictionary
        """
        node = {
            "id": self.generate_uuid(entity_name),
            "name": entity_name,
            "type": "entity",  # 标记为实体
            "level": "child",
            "explanation": explanation_data.get("explanation", ""),
            "question": explanation_data.get("question", f"什么是{entity_name}？"),
            "children": [],  # Entities typically have no children
            "parent": parent_uuid,  # Reference to parent category UUID
            "parent_name": parent_category,  # Keep parent name for reference
            "created_at": datetime.now().isoformat()
        }
        return node
    
    def build_node_graph(self, reorganized_entities: Dict[str, List[str]], 
                        explanations: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
        """
        Build complete node graph with all relationships
        
        Args:
            reorganized_entities: Categories and their entities
            explanations: Explanations and questions for all terms
            
        Returns:
            Complete node graph structure
        """
        all_nodes = []
        category_nodes = {}
        
        # First pass: Create all category nodes
        for category_name in reorganized_entities.keys():
            explanation_data = explanations.get(category_name, {})
            category_node = self.create_category_node(category_name, explanation_data)
            category_nodes[category_name] = category_node
            all_nodes.append(category_node)
        
        # Second pass: Create entity nodes and link to parents
        for category_name, entities in reorganized_entities.items():
            parent_node = category_nodes[category_name]
            parent_uuid = parent_node["id"]
            
            for entity_name in entities:
                explanation_data = explanations.get(entity_name, {})
                entity_node = self.create_entity_node(
                    entity_name, 
                    category_name,
                    parent_uuid,
                    explanation_data
                )
                
                # Add child UUID to parent's children list
                parent_node["children"].append(entity_node["id"])
                
                all_nodes.append(entity_node)
        
        # Create the final structure
        result = {
            "metadata": {
                "total_nodes": len(all_nodes),
                "total_categories": len(category_nodes),
                "total_entities": len(all_nodes) - len(category_nodes),
                "generated_at": datetime.now().isoformat()
            },
            "nodes": all_nodes,
            "uuid_mapping": self.uuid_mapping,
            "relationships": self.build_relationships_summary(all_nodes)
        }
        
        return result
    
    def build_relationships_summary(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Build a summary of all relationships for easy traversal
        
        Args:
            nodes: All generated nodes
            
        Returns:
            Relationships summary
        """
        relationships = {
            "parent_to_children": {},  # parent_uuid -> [child_uuids]
            "child_to_parent": {},     # child_uuid -> parent_uuid
            "name_to_uuid": {},        # name -> uuid
            "uuid_to_name": {}         # uuid -> name
        }
        
        for node in nodes:
            node_id = node["id"]
            node_name = node["name"]
            
            # Build name mappings
            relationships["name_to_uuid"][node_name] = node_id
            relationships["uuid_to_name"][node_id] = node_name
            
            # Build parent-child relationships
            if node["type"] == "category":
                relationships["parent_to_children"][node_id] = node["children"]
            elif node["type"] == "entity" and node["parent"]:
                relationships["child_to_parent"][node_id] = node["parent"]
        
        return relationships
    
    def create_graph_visualization_data(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Create data structure suitable for graph visualization
        
        Args:
            nodes: All generated nodes
            
        Returns:
            Graph visualization data
        """
        viz_nodes = []
        viz_edges = []
        
        for node in nodes:
            # Node for visualization
            viz_node = {
                "id": node["id"],
                "label": node["name"],
                "group": node["type"],  # category or entity
                "title": node["explanation"][:100] + "..." if len(node["explanation"]) > 100 else node["explanation"]
            }
            viz_nodes.append(viz_node)
            
            # Edges for parent-child relationships
            if node["parent"]:
                viz_edge = {
                    "from": node["parent"],
                    "to": node["id"],
                    "arrows": "to"
                }
                viz_edges.append(viz_edge)
        
        return {
            "nodes": viz_nodes,
            "edges": viz_edges
        }


def main():
    """Main function to generate UUID nodes"""
    try:
        # Read reorganized entities
        entities_file = os.path.join(os.path.dirname(__file__), 's2_reorganized_entities.json')
        
        print(f"[UUID Node Generation] Reading reorganized entities from: {entities_file}")
        
        if not os.path.exists(entities_file):
            print("[Error] s2_reorganized_entities.json not found. Please run s2_reorganize_entities.py first.")
            return
        
        with open(entities_file, 'r', encoding='utf-8') as f:
            reorganized_entities = json.load(f)
        
        # Read explanations
        explanations_file = os.path.join(os.path.dirname(__file__), 's3_explanations.json')
        
        print(f"[UUID Node Generation] Reading explanations from: {explanations_file}")
        
        if not os.path.exists(explanations_file):
            print("[Error] s3_explanations.json not found. Please run s3_generate_explanations.py first.")
            return
        
        with open(explanations_file, 'r', encoding='utf-8') as f:
            explanations_data = json.load(f)
        
        explanations = explanations_data.get("explanations", {})
        
        # Generate UUID nodes
        generator = UUIDNodeGenerator()
        node_graph = generator.build_node_graph(reorganized_entities, explanations)
        
        # Add visualization data
        node_graph["visualization"] = generator.create_graph_visualization_data(node_graph["nodes"])
        
        # Save complete node graph
        output_file = os.path.join(os.path.dirname(__file__), 's4_uuid_nodes.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(node_graph, f, ensure_ascii=False, indent=2)
        
        print(f"\n[UUID Node Generation] Results saved to: {output_file}")
        
        # Print statistics
        print(f"\n[UUID Node Generation] Statistics:")
        print(f"  - Total nodes created: {node_graph['metadata']['total_nodes']}")
        print(f"  - Category nodes: {node_graph['metadata']['total_categories']}")
        print(f"  - Entity nodes: {node_graph['metadata']['total_entities']}")
        
        # Print sample nodes
        print(f"\n[UUID Node Generation] Sample nodes:")
        for node in node_graph["nodes"][:3]:
            print(f"\n  Node: {node['name']}")
            print(f"    UUID: {node['id']}")
            print(f"    Type: {node['type']}")
            print(f"    Level: {node['level']}")
            if node['parent']:
                print(f"    Parent: {node['parent_name']} ({node['parent']})")
            if node['children']:
                print(f"    Children count: {len(node['children'])}")
        
        # Save a simplified mapping file for easy reference
        mapping_file = os.path.join(os.path.dirname(__file__), 's4_uuid_mapping.json')
        simplified_mapping = {
            "name_to_uuid": node_graph["uuid_mapping"],
            "categories": {name: uuid for name, uuid in node_graph["uuid_mapping"].items() 
                         if name in reorganized_entities.keys()},
            "entities": {name: uuid for name, uuid in node_graph["uuid_mapping"].items() 
                        if name not in reorganized_entities.keys()}
        }
        
        with open(mapping_file, 'w', encoding='utf-8') as f:
            json.dump(simplified_mapping, f, ensure_ascii=False, indent=2)
        
        print(f"\n[UUID Node Generation] UUID mapping saved to: {mapping_file}")
        
        return node_graph
        
    except Exception as e:
        print(f"[UUID Node Generation Error] Failed to generate UUID nodes: {str(e)}")
        raise


if __name__ == "__main__":
    # Run the main function
    main()