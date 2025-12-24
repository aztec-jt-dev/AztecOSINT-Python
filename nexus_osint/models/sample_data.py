from datetime import datetime
from bson import ObjectId

class SampleDataGenerator:
    @staticmethod
    def get_user_profile():
        return {
            "name": "Case 000: Operation Sample",
            "description": "Sample investigation data for demonstration purposes.",
            "status": "active",
            "created_at": datetime.now(),
            "updated_at": datetime.now(),
            "profile_data": {
                "primary_name": "John Doe",
                "primary_email": "john.doe@example.com",
                "primary_username": "johndoe123",
                "primary_phone": "+15550102"
            }
        }

    @staticmethod
    def get_entities():
        base_time = datetime.now()
        
        # Primary Target
        e1 = {
            "type": "person",
            "names": [{"val": "John Doe", "source": "manual"}, {"val": "Johnny D", "source": "twitter"}],
            "emails": [{"val": "john.doe@example.com", "source": "manual"}, {"val": "jdoe_dev@gmail.com", "source": "github"}],
            "usernames": [{"val": "johndoe123", "source": "twitter"}, {"val": "jd_coder", "source": "github"}],
            "phones": [{"val": "+15550102", "source": "whatsapp"}],
            "image_url": None,
            "confidence": 1.0,
            "notes": "Primary target. Software developer.",
            "created_at": base_time,
            "updated_at": base_time
        }
        
        # Connected Person
        e2 = {
            "type": "person",
            "names": [{"val": "Jane Smith", "source": "linkedin"}],
            "emails": [{"val": "jane.smith@acmecorp.com", "source": "website"}],
            "usernames": [{"val": "jsmith_marketing", "source": "twitter"}],
            "confidence": 0.8,
            "notes": "Colleague at Acme Corp.",
            "created_at": base_time,
            "updated_at": base_time
        }
        
        # Organization
        e3 = {
            "type": "org",
            "names": [{"val": "Acme Corp", "source": "manual"}],
            "domains": [{"val": "acmecorp.com", "source": "manual"}],
            "locations": [{"val": "San Francisco, CA", "source": "website"}],
            "confidence": 0.9,
            "notes": "Employer of target.",
            "created_at": base_time,
            "updated_at": base_time
        }
        
        # Server/Infrastructure
        e4 = {
            "type": "network",
            "names": [{"val": "Dev Server", "source": "shodan"}],
            "ips": [{"val": "192.168.1.100", "source": "shodan"}],
            "domains": [{"val": "dev.acmecorp.com", "source": "crt.sh"}],
            "vulns": [{"val": "CVE-2023-1234", "source": "nuclei"}],
            "confidence": 0.85,
            "notes": "Development server with open ports.",
            "created_at": base_time,
            "updated_at": base_time
        }
        
        return [e1, e2, e3, e4]

    @staticmethod
    def get_relationships():
        # returns tuples of (source_idx, target_idx, type)
        # indices refer to the list returned by get_entities
        return [
            (0, 1, "colleague"),
            (0, 2, "employee"),
            (1, 2, "employee"),
            (0, 3, "admin"),
            (3, 2, "owned_by")
        ]
