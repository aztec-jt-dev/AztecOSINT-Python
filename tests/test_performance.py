import pytest
from nexus_osint.models.database import OSINTDatabase
import mongomock

@pytest.fixture
def db_for_perf():
    # Setup mock DB for benchmark
    client = mongomock.MongoClient()
    db = OSINTDatabase("mongodb://localhost", db_name="perf_test")
    db.client = client
    db.db = client["perf_test"]
    db.cases = db.db.cases
    # Seed with some data
    for i in range(100):
        db.create_case(f"Case {i}", f"Desc {i}")
    return db

def test_list_cases_performance(benchmark, db_for_perf):
    """Benchmark the list_cases DB call."""
    benchmark(db_for_perf.list_cases)

def test_add_entity_performance(benchmark, db_for_perf):
    """Benchmark adding a new entity."""
    case_id = db_for_perf.create_case("Perf Case", "")
    entity_data = {
        "entity_type": "person",
        "names": [{"val": "Perf Test User", "type": "legal"}]
    }
    
    # We benchmark the add function itself
    # Since it writes to DB, it's a good candidate.
    benchmark(db_for_perf.add_or_update_entity, **entity_data, case_id=case_id)
