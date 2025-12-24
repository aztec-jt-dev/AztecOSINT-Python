import pytest
import mongomock
from nexus_osint.models.database import OSINTDatabase
from datetime import datetime
from bson import ObjectId

@pytest.fixture
def mock_db():
    client = mongomock.MongoClient()
    db = OSINTDatabase("mongodb://localhost:27017", db_name="test_nexus")
    db.client = client
    db.db = client["test_nexus"]
    db.cases = db.db.cases
    db.case_notes = db.db.case_notes
    db.audit_logs = db.db.audit_logs
    yield db
    client.drop_database("test_nexus")

def test_create_case(mock_db):
    cid = mock_db.create_case("Operation X", "Test Desc", tags=["urgent"])
    assert cid is not None
    
    case = mock_db.get_case(cid)
    assert case["name"] == "Operation X"
    assert "urgent" in case["tags"]
    assert case["status"] == "active"

def test_add_case_note(mock_db):
    cid = mock_db.create_case("Notes Test", "")
    nid = mock_db.add_case_note(cid, "# Header\nBody content", author="test_user")
    
    notes = mock_db.get_case_notes(cid)
    assert len(notes) == 1
    assert notes[0]["content"] == "# Header\nBody content"
    assert notes[0]["author"] == "test_user"

def test_audit_log(mock_db):
    # Time series mocking in mongomock is limited, but we test the insertion logic
    case_id = ObjectId()
    mock_db.log_activity(str(case_id), "tool_run", "Sherlock finished")
    
    # Verify collection exists and has doc (mongomock handles standard collections)
    logs = list(mock_db.audit_logs.find({"case_id": case_id}))
    assert len(logs) == 1
    assert logs[0]["type"] == "tool_run"
