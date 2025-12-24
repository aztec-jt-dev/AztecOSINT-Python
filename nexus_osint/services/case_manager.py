"""
Case Manager Service - MongoDB-backed case management with CRUD operations.

Handles all case persistence, querying, filtering, and lifecycle management.
"""

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from nexus_osint.models.case_schemas import (
    Case, CaseStatus, CaseType, CasePriority,
    CaseFilter, CaseSort, CaseSortField
)

logger = logging.getLogger(__name__)


class CaseManager:
    """
    Manages OSINT case lifecycle with MongoDB persistence.
    
    Features:
    - Create, read, update, delete cases
    - Search and filter with complex queries
    - Auto-save functionality
    - Case statistics
    - Archive/restore operations
    """
    
    def __init__(self, mongo_uri: str, database_name: str = "Nexus"):
        """
        Initialize Case Manager.
        
        Args:
            mongo_uri: MongoDB connection string
            database_name: Database name
        """
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
        self.collection_name = "cases"
    
    async def connect(self):
        """Connect to MongoDB."""
        if not self.client:
            self.client = AsyncIOMotorClient(self.mongo_uri)
            self.db = self.client[self.database_name]
            
            # Create indexes
            await self._create_indexes()
            
            logger.info("CaseManager connected to MongoDB")
    
    async def _create_indexes(self):
        """Create database indexes for performance."""
        collection = self.db[self.collection_name]
        
        # Compound index for common queries
        await collection.create_index([
            ("status", ASCENDING),
            ("is_archived", ASCENDING),
            ("updated_at", DESCENDING)
        ])
        
        # Text index for search
        await collection.create_index([
            ("name", "text"),
            ("description", "text"),
            ("tags", "text")
        ])
        
        # Individual indexes
        await collection.create_index("case_number", unique=True, sparse=True)
        await collection.create_index("investigator", ASCENDING)
        await collection.create_index("created_at", DESCENDING)
        await collection.create_index("is_pinned", ASCENDING)
        
        logger.info("Case indexes created")
    
    async def create_case(self, case: Case) -> str:
        """
        Create a new case.
        
        Args:
            case: Case object to create
        
        Returns:
            Case ID
        """
        await self.connect()
        
        # Generate case number if not provided
        if not case.case_number:
            case.case_number = await self._generate_case_number()
        
        # Convert to MongoDB document
        doc = case.to_mongo()
        
        # Insert
        result = await self.db[self.collection_name].insert_one(doc)
        
        case_id = str(result.inserted_id)
        logger.info(f"Created case: {case_id} ({case.name})")
        
        return case_id
    
    async def get_case(self, case_id: str) -> Optional[Case]:
        """
        Get case by ID.
        
        Args:
            case_id: Case ID
        
        Returns:
            Case object or None
        """
        await self.connect()
        
        from bson import ObjectId
        
        doc = await self.db[self.collection_name].find_one({"_id": ObjectId(case_id)})
        
        if doc:
            return Case.from_mongo(doc)
        
        return None
    
    async def update_case(self, case_id: str, updates: Dict[str, Any]) -> bool:
        """
        Update case fields.
        
        Args:
            case_id: Case ID
            updates: Field updates
        
        Returns:
            Success boolean
        """
        await self.connect()
        
        from bson import ObjectId
        
        # Always update timestamp
        updates["updated_at"] = datetime.utcnow()
        
        result = await self.db[self.collection_name].update_one(
            {"_id": ObjectId(case_id)},
            {"$set": updates}
        )
        
        if result.modified_count > 0:
            logger.info(f"Updated case: {case_id}")
            return True
        
        return False
    
    async def delete_case(self, case_id: str, soft_delete: bool = True) -> bool:
        """
        Delete case (soft delete by default).
        
        Args:
            case_id: Case ID
            soft_delete: If True, archive instead of delete
        
        Returns:
            Success boolean
        """
        await self.connect()
        
        from bson import ObjectId
        
        if soft_delete:
            # Archive instead of delete
            return await self.update_case(case_id, {
                "is_archived": True,
                "status": CaseStatus.ARCHIVED
            })
        else:
            # Hard delete
            result = await self.db[self.collection_name].delete_one(
                {"_id": ObjectId(case_id)}
            )
            
            if result.deleted_count > 0:
                logger.info(f"Deleted case: {case_id}")
                return True
        
        return False
    
    async def list_cases(
        self,
        filter_criteria: Optional[CaseFilter] = None,
        sort_config: Optional[CaseSort] = None,
        limit: int = 100,
        skip: int = 0
    ) -> List[Case]:
        """
        List cases with filtering and sorting.
        
        Args:
            filter_criteria: Filter options
            sort_config: Sort configuration
            limit: Maximum results
            skip: Results to skip (pagination)
        
        Returns:
            List of cases
        """
        await self.connect()
        
        # Build query
        query = self._build_query(filter_criteria)
        
        # Build sort
        sort_field = sort_config.field.value if sort_config else "updated_at"
        sort_direction = ASCENDING if (sort_config and sort_config.ascending) else DESCENDING
        
        # Execute query
        cursor = self.db[self.collection_name].find(query).sort(sort_field, sort_direction).skip(skip).limit(limit)
        
        cases = []
        async for doc in cursor:
            cases.append(Case.from_mongo(doc))
        
        logger.debug(f"Listed {len(cases)} cases")
        
        return cases
    
    def _build_query(self, filter_criteria: Optional[CaseFilter]) -> Dict[str, Any]:
        """Build MongoDB query from filter criteria."""
        query = {}
        
        if not filter_criteria:
            # Default: only non-archived
            return {"is_archived": False}
        
        # Archived filter
        query["is_archived"] = filter_criteria.is_archived
        
        # Status filter
        if filter_criteria.status:
            query["status"] = {"$in": [s.value for s in filter_criteria.status]}
        
        # Type filter
        if filter_criteria.case_type:
            query["case_type"] = {"$in": [t.value for t in filter_criteria.case_type]}
        
        # Priority filter
        if filter_criteria.priority:
            query["priority"] = {"$in": [p.value for p in filter_criteria.priority]}
        
        # Investigator filter
        if filter_criteria.investigator:
            query["investigator"] = filter_criteria.investigator
        
        # Tags filter (match any tag)
        if filter_criteria.tags:
            query["tags"] = {"$in": filter_criteria.tags}
        
        # Pinned filter
        if filter_criteria.is_pinned is not None:
            query["is_pinned"] = filter_criteria.is_pinned
        
        # Search term (text search)
        if filter_criteria.search_term:
            query["$text"] = {"$search": filter_criteria.search_term}
        
        # Date range
        if filter_criteria.created_after or filter_criteria.created_before:
            date_query = {}
            if filter_criteria.created_after:
                date_query["$gte"] = filter_criteria.created_after
            if filter_criteria.created_before:
                date_query["$lte"] = filter_criteria.created_before
            query["created_at"] = date_query
        
        return query
    
    async def search_cases(self, search_term: str, limit: int = 20) -> List[Case]:
        """
        Search cases by text.
        
        Args:
            search_term: Search query
            limit: Max results
        
        Returns:
            Matching cases
        """
        filter_criteria = CaseFilter(search_term=search_term)
        return await self.list_cases(filter_criteria, limit=limit)
    
    async def get_case_stats(self) -> Dict[str, Any]:
        """
        Get case statistics.
        
        Returns:
            Statistics dictionary
        """
        await self.connect()
        
        collection = self.db[self.collection_name]
        
        # Count by status
        pipeline = [
            {"$match": {"is_archived": False}},
            {"$group": {
                "_id": "$status",
                "count": {"$sum": 1}
            }}
        ]
        
        status_counts = {}
        async for result in collection.aggregate(pipeline):
            status_counts[result["_id"]] = result["count"]
        
        # Total counts
        total = await collection.count_documents({"is_archived": False})
        archived = await collection.count_documents({"is_archived": True})
        pinned = await collection.count_documents({"is_pinned": True, "is_archived": False})
        
        stats = {
            "total_active": total,
            "total_archived": archived,
            "pinned": pinned,
            "by_status": status_counts
        }
        
        logger.debug(f"Case stats: {stats}")
        
        return stats
    
    async def _generate_case_number(self) -> str:
        """Generate unique case number."""
        await self.connect()
        
        # Count existing cases
        count = await self.db[self.collection_name].count_documents({})
        
        # Format: CS-YYYYMMDD-NNNN
        date_str = datetime.utcnow().strftime("%Y%m%d")
        case_num = f"CS-{date_str}-{count+1:04d}"
        
        return case_num
    
    async def duplicate_case(self, case_id: str, new_name: str) -> Optional[str]:
        """
        Duplicate a case as a template.
        
        Args:
            case_id: Source case ID
            new_name: Name for new case
        
        Returns:
            New case ID or None
        """
        # Get source case
        source = await self.get_case(case_id)
        
        if not source:
            return None
        
        # Create new case from template
        new_case = Case(
            name=new_name,
            case_type=source.case_type,
            description=f"Duplicated from: {source.name}",
            investigator=source.investigator,
            tags=source.tags.copy(),
            settings=source.settings.copy()
        )
        
        return await self.create_case(new_case)
    
    def close(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("CaseManager connection closed")
