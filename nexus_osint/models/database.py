from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Union
from pymongo import MongoClient
from bson import ObjectId

import urllib.parse

class OSINTDatabase:
    def __init__(self, connection_string: str = None, host: str = None, user: str = None, pw: str = None, db_name: str = "AztecOSINT"):
        # If host looks like a full URI, use it as connection_string
        if host and (host.startswith("mongodb://") or host.startswith("mongodb+srv://")):
            connection_string = host
            host = None # Prevent invalid reconstruction

        # Construct URI if components provided
        if not connection_string and host and user and pw:
            escaped_user = urllib.parse.quote_plus(user)
            escaped_pw = urllib.parse.quote_plus(pw)
            connection_string = f"mongodb+srv://{escaped_user}:{escaped_pw}@{host}/?appName={db_name}"
        elif not connection_string:
            connection_string = "mongodb://localhost:27017/"

        try:
            self.client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)
            self.db = self.client[db_name]
            # Verify connection
            self.client.admin.command('ping')
        except Exception as e:
            print(f"CRITICAL: Database connection failed: {e}")
            raise

        self.people_orgs = self.db.people_orgs
        self.sources = self.db.sources
        self.objects = self.db.objects
        self.cases = self.db.cases
        self.documents = self.db.documents
        self.case_notes = self.db.case_notes
        
        # Init Time Series Collection for Audit
        try:
            if "audit_logs" not in self.db.list_collection_names():
                self.db.create_collection("audit_logs", timeseries={
                    "timeField": "timestamp",
                    "metaField": "case_id",
                    "granularity": "seconds"
                })
        except Exception as e:
            # Handle existing case conflicts or version issues silently
            pass
        
        self.audit_logs = self.db.audit_logs
        self.system_info = self.db.system_info
        self._ensure_schema_version()
        
    def _ensure_schema_version(self):
        """Ensure system_info has version."""
        if self.system_info.count_documents({"key": "schema_version"}) == 0:
            self.system_info.insert_one({
                "key": "schema_version",
                "val": "1.0",
                "updated_at": datetime.now(timezone.utc)
            })

    def get_schema_version(self) -> str:
        doc = self.system_info.find_one({"key": "schema_version"})
        return doc.get("val", "Unknown") if doc else "1.0"

    # --- Audit & Notes ---

    def log_activity(self, case_id: str, activity_type: str, details: str):
        """Logs an activity to the time-series audit trail."""
        doc = {
            "timestamp": datetime.now(timezone.utc),
            "case_id": ObjectId(case_id) if case_id else "system",
            "type": activity_type,
            "details": details
        }
        self.audit_logs.insert_one(doc)

    def add_case_note(self, case_id: str, content: str, author: str = "analyst") -> str:
        doc = {
            "case_id": ObjectId(case_id),
            "content": content, # Markdown
            "author": author,
            "timestamp": datetime.now(timezone.utc)
        }
        result = self.case_notes.insert_one(doc)
        return str(result.inserted_id)

    def get_case_notes(self, case_id: str) -> List[Dict]:
        return list(self.case_notes.find({"case_id": ObjectId(case_id)}).sort("timestamp", 1))

    # --- Migration & Settings ---

    def check_connection(self) -> bool:
        try:
            self.client.admin.command('ping')
            return True
        except Exception:
            return False

    def get_stats(self) -> Dict[str, int]:
        return {
            "entities": self.people_orgs.count_documents({}),
            "cases": self.cases.count_documents({}),
            "documents": self.documents.count_documents({}),
            "notes": self.case_notes.count_documents({}),
            "audit_logs": self.audit_logs.count_documents({}),
            "schema_version": self.get_schema_version()
        }

    def compare_databases(self, target_uri: str) -> Dict[str, Any]:
        """Compares current DB with a target DB."""
        target_client = MongoClient(target_uri)
        target_db = target_client["nexus_osint"]
        
        comparison = {}
        source_stats = self.get_stats()
        
        for coll_name in ["people_orgs", "cases", "documents", "case_notes"]:
            source_count = getattr(self, coll_name).count_documents({})
            target_count = target_db[coll_name].count_documents({})
            comparison[coll_name] = {
                "source": source_count,
                "target": target_count,
                "diff": source_count - target_count
            }
        return comparison

    def migrate_data(self, target_uri: str) -> Dict[str, int]:
        """
        Migrates data from current DB to a target DB (e.g., Atlas).
        Simple implementation: Loop and upsert.
        """
        target_client = MongoClient(target_uri)
        target_db = target_client["nexus_osint"]
        stats = {"migrated": 0, "errors": 0}
        
        # Collections to migrate
        collections = {
            "people_orgs": self.people_orgs,
            "cases": self.cases,
            "documents": self.documents,
            "case_notes": self.case_notes,
            "sources": self.sources
        }
        
        try:
            for name, col in collections.items():
                target_col = target_db[name]
                cursor = col.find({})
                for doc in cursor:
                    # Update if exists, else insert. Use _id as key.
                    target_col.replace_one({"_id": doc["_id"]}, doc, upsert=True)
                    stats["migrated"] += 1
        except Exception as e:
            stats["errors"] += 1
            print(f"Migration Error: {e}")
            
        return stats

    def seed_sample_data(self) -> bool:
        """Seed the database with sample 'johndoe' data."""
        try:
            from nexus_osint.models.sample_data import SampleDataGenerator
            
            # 1. Create Sample Case
            profile = SampleDataGenerator.get_user_profile()
            case_id = self.cases.insert_one(profile).inserted_id
            
            # 2. Create Entities
            entities = SampleDataGenerator.get_entities()
            entity_ids = []
            for e in entities:
                e["case_id"] = case_id
                eid = self.people_orgs.insert_one(e).inserted_id
                entity_ids.append(eid)
            
            # 3. Link Entities to Case
            self.cases.update_one({"_id": case_id}, {"$set": {"entities": entity_ids}})
            
            # 4. Create Relationships (Graph Links)
            relationships = SampleDataGenerator.get_relationships()
            # We don't have a separate links collection yet, usually stored in entities or graph structure
            # For now, just logging or creating audit trail
            
            self.audit_logs.insert_one({
                "action": "SEED_DATA",
                "timestamp": datetime.now(),
                "details": "Database seeded with sample data"
            })
            
            return True
        except Exception as e:
            print(f"Error seeding data: {e}")
            return False

    def reset_database(self) -> bool:
        """Drop all collections and re-initialize."""
        try:
            self.client.drop_database(self.db.name)
            # Re-init collections
            # Note: The original __init__ method handles collection creation.
            # For a full reset, you might want to re-run parts of __init__ or
            # ensure collections are created on first access.
            # For simplicity, we'll just re-assign db and let subsequent operations
            # implicitly create collections or rely on the next app startup.
            self.db = self.client[self.db.name] # Re-assign to ensure it's fresh
            # Re-initialize specific collections if they are not created on first access
            self.people_orgs = self.db.people_orgs
            self.sources = self.db.sources
            self.objects = self.db.objects
            self.cases = self.db.cases
            self.documents = self.db.documents
            self.case_notes = self.db.case_notes
            # Re-create audit_logs if it was dropped
            try:
                if "audit_logs" not in self.db.list_collection_names():
                    self.db.create_collection("audit_logs", timeseries={
                        "timeField": "timestamp",
                        "metaField": "case_id",
                        "granularity": "seconds"
                    })
            except Exception:
                pass
            self.audit_logs = self.db.audit_logs

            return True
        except Exception as e:
            print(f"Error resetting database: {e}")
            return False

    def export_backup(self, path: str, fmt: str = "json") -> bool:
        """Export database backup."""
        try:
            if fmt == "mongodump":
                import subprocess
                # This requires mongodump to be installed and accessible in PATH
                # Assuming self.client.options.get('uri') or similar is available for connection string
                # For simplicity, using a placeholder for URI if not directly available
                connection_string = self.client.options.get('uri') or "mongodb://localhost:27017/"
                subprocess.run(["mongodump", f"--uri={connection_string}", f"--db={self.db.name}", f"--archive={path}", "--gzip"], check=True)
            else:
                import json
                from bson.json_util import dumps
                data = {}
                for col_name in self.db.list_collection_names():
                    data[col_name] = list(self.db[col_name].find())
                
                with open(path, 'w') as f:
                    f.write(dumps(data, indent=2))
            return True
        except Exception as e:
            print(f"Error exporting backup: {e}")
            return False

    # --- Document Management ---
    
    def add_document(self, case_id: str, file_path: str, file_type: str, ocr_text: str = "", metadata: Dict = None) -> str:
        doc = {
            "case_id": ObjectId(case_id),
            "file_path": file_path,
            "type": file_type,
            "ocr_text": ocr_text,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc)
        }
        result = self.documents.insert_one(doc)
        return str(result.inserted_id)

    def list_case_documents(self, case_id: str) -> List[Dict]:
        return list(self.documents.find({"case_id": ObjectId(case_id)}).sort("created_at", -1))

    # --- Relationships ---

    def add_relationship(self, from_id: str, to_id: str, relation_type: str):
        """Adds a directed relationship between two entities."""
        # Add to 'from' entity
        self.people_orgs.update_one(
            {"_id": ObjectId(from_id)},
            {"$addToSet": {"relationships": {
                "target_id": ObjectId(to_id),
                "type": relation_type,
                "date_added": datetime.now(timezone.utc)
            }}}
        )
        # Add inverse to 'to' entity (optional, but good for bidirectional graph)
        self.people_orgs.update_one(
            {"_id": ObjectId(to_id)},
            {"$addToSet": {"relationships": {
                "target_id": ObjectId(from_id),
                "type": f"linked_from_{relation_type}",
                "date_added": datetime.now(timezone.utc)
            }}}
        )

    # --- Case Management ---

    def create_case(self, name: str, description: str = "", tags: List[str] = None, profile_data: Dict[str, str] = None) -> str:
        doc = {
            "name": name,
            "description": description,
            "tags": tags or [],
            "profile": profile_data or {}, # Stores primary_name, primary_email, primary_domain, etc.
            "created_at": datetime.now(timezone.utc),
            "status": "active",
            "entities": []  # List of ObjectIds
        }
        result = self.cases.insert_one(doc)
        return str(result.inserted_id)

    def list_cases(self) -> List[Dict]:
        return list(self.cases.find().sort("created_at", -1))

    def get_case(self, case_id: str) -> Optional[Dict]:
        return self.cases.find_one({"_id": ObjectId(case_id)})

    def delete_case(self, case_id: str) -> bool:
        result = self.cases.delete_one({"_id": ObjectId(case_id)})
        return result.deleted_count > 0

    def add_entity_to_case(self, case_id: str, entity_id: str):
        self.cases.update_one(
            {"_id": ObjectId(case_id)},
            {"$addToSet": {"entities": ObjectId(entity_id)}}
        )

    # --- Entity Management ---

    def add_source(self, url: str, reliability_score: float, archive_type: str) -> str:
        doc = {
            "source_url": url,
            "reliability_score": reliability_score,
            "archive_type": archive_type,
            "created_at": datetime.now(timezone.utc)
        }
        result = self.sources.insert_one(doc)
        return str(result.inserted_id)

    def add_or_update_entity(self, 
                             entity_type: str,
                             names: List[Dict[str, Any]], 
                             digital_footprint: Dict[str, List[Dict[str, Any]]] = None,
                             employment: List[Dict[str, Any]] = None,
                             metadata: Dict[str, Any] = None,
                             case_id: str = None) -> str:
        doc = {
            "type": entity_type,
            "names": names,
            "digital_footprint": digital_footprint or {"emails": [], "phones": []},
            "employment": employment or [],
            "metadata": metadata or {
                "last_updated": datetime.now(timezone.utc),
                "source_reliability": "U0"
            }
        }
        
        # If part of a case, we can tag it here or just link it in the case doc.
        # Linking in case doc is better for grouping, but tagging here helps filtering.
        if case_id:
            doc["case_id"] = ObjectId(case_id)

        result = self.people_orgs.insert_one(doc)
        oid = str(result.inserted_id)
        
        if case_id:
            self.add_entity_to_case(case_id, oid)
            
        return oid

    def update_confidence(self, entity_id: str, field_path: str, new_score: float, source_id: str):
        self.people_orgs.update_one(
            {"_id": ObjectId(entity_id)},
            {"$set": {
                "metadata.last_updated": datetime.now(timezone.utc),
                f"{field_path}.score": new_score,
                f"{field_path}.source_id": ObjectId(source_id)
            }}
        )

    def find_connections(self, entity_id: str, depth: int = 1) -> List[Dict]:
        pipeline = [
            {"$match": {"_id": ObjectId(entity_id)}},
            {
                "$graphLookup": {
                    "from": "people_orgs",
                    "startWith": "$employment.org_id",
                    "connectFromField": "employment.org_id",
                    "connectToField": "employment.org_id",
                    "as": "connections",
                    "maxDepth": depth,
                    "restrictSearchWithMatch": { "_id": { "$ne": ObjectId(entity_id) } }
                }
            }
        ]
        return list(self.people_orgs.aggregate(pipeline))

    def get_entity(self, entity_id: str):
        return self.people_orgs.find_one({"_id": ObjectId(entity_id)})

    def search_entities(self, query: str):
        return list(self.people_orgs.find({"names.val": {"$regex": query, "$options": "i"}}).limit(100))
