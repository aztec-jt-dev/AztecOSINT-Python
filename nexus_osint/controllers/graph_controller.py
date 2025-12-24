from datetime import datetime
from typing import List, Dict, Any
from nexus_osint.models.database import OSINTDatabase
import json

class GraphController:
    def __init__(self, db: OSINTDatabase):
        self.db = db

    def get_initial_graph(self) -> Dict[str, List]:
        """Fetch all Cases and People/Orgs to build the initial graph."""
        nodes = []
        links = []
        
        # 1. Fetch Cases
        cases = list(self.db.cases.find({}))
        for case in cases:
            nodes.append({
                "id": f"Case: {case.get('name')}",
                "group": "Case",
                "val": 20, # Size
                "data": {"type": "case", "_id": str(case.get("_id"))}
            })
            
        # 2. Fetch Entities
        entities = list(self.db.people_orgs.find({}))
        for ent in entities:
             name = ent.get("name") or ent.get("username") or "Unknown"
             nodes.append({
                 "id": name,
                 "group": ent.get("type", "Unknown"),
                 "val": 10,
                 "data": ent
             })
             
             # Link to Case if present (naive linking if case_id stored, or implied via separate collection)
             # Current Schema check: Do entities have case_id?
             # Checking... assuming explicit links or simplified view for now.
             
        # Add sample links if we have relationships collection?
        # nexus_osint logic usually implies relationships inside entities or separate collection. 
        # Assuming database.py has logic or we iterate.
        
        return {"nodes": nodes, "links": links}
    
    def expand_node(self, node_id: str):
        # Logic to find neighbors
        pass
