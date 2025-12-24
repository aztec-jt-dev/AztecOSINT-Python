import pytest
import mongomock
from nexus_osint.models.database import OSINTDatabase
from datetime import datetime

@pytest.fixture
def mock_db():
    """
    Creates a mock OSINTDatabase instance using mongomock directly.
    """
    # Create a fresh mock client for every test
    client = mongomock.MongoClient()
    db_name = "test_nexus_osint"
    
    # We need to monkeypatch the OSINTDatabase to use this client
    # Instead of patching MongoClient globally, we just inject it.
    osint_db = OSINTDatabase("mongodb://localhost:27017", db_name=db_name)
    osint_db.client = client
    osint_db.db = client[db_name]
    osint_db.people_orgs = osint_db.db.people_orgs
    osint_db.sources = osint_db.db.sources
    osint_db.objects = osint_db.db.objects
    osint_db.cases = osint_db.db.cases
    osint_db.documents = osint_db.db.documents
    osint_db.case_notes = osint_db.db.case_notes
    osint_db.audit_logs = osint_db.db.audit_logs
    
    yield osint_db
    client.drop_database(db_name)

def test_add_entity(mock_db):
    """Test adding a new entity to the database."""
    names = [{"val": "John Doe", "type": "legal", "confidence": {"score": 1.0}}]
    entity_id = mock_db.add_or_update_entity(
        entity_type="person",
        names=names
    )
    
    assert entity_id is not None
    assert isinstance(entity_id, str)
    
    # Verify persistence
    saved_entity = mock_db.get_entity(entity_id)
    assert saved_entity["names"][0]["val"] == "John Doe"
    assert saved_entity["type"] == "person"

def test_search_entities(mock_db):
    """Test searching for entities by name."""
    # Seed data
    names = [{"val": "Jane Smith", "type": "legal", "confidence": {"score": 1.0}}]
    mock_db.add_or_update_entity("person", names)
    
    # Search positive match
    results = mock_db.search_entities("Jane")
    assert len(results) == 1
    assert results[0]["names"][0]["val"] == "Jane Smith"
    
    # Search negative match
    results = mock_db.search_entities("Zorp")
    assert len(results) == 0

def test_add_source(mock_db):
    """Test adding a source."""
    source_id = mock_db.add_source("https://example.com", 0.9, "web")
    assert source_id is not None
    
    # Verify in DB
    assert mock_db.sources.count_documents({}) == 1

def test_compare_databases(mock_db):
    """Test the diff logic between two database instances."""
    # Seed source
    mock_db.create_case("Source Case", "Source Desc")
    
    # Create a target mock DB
    # We use mongomock.patch to ensure MongoClient inside compare_databases is mocked
    with mongomock.patch(servers=(('localhost', 27017),)):
        target_uri = "mongodb://localhost:27017"
        diff = mock_db.compare_databases(target_uri)
        
        assert "cases" in diff
        assert "source" in diff["cases"]
        assert "target" in diff["cases"]