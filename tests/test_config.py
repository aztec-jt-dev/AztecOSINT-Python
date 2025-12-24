import unittest
import unittest.mock
import os
import json
from pathlib import Path
from nexus_osint.services.config import ConfigService

class TestConfigService(unittest.TestCase):
    def setUp(self):
        # Point config to a temp location for testing
        self.patcher = unittest.mock.patch('nexus_osint.services.config.ConfigService.APP_NAME', 'nexus_osint_test')
        self.patcher.start()
        
        self.config_service = ConfigService()
        
        # Ensure fresh start
        if self.config_service.config_dir.exists():
            import shutil
            shutil.rmtree(self.config_service.config_dir)

    def tearDown(self):
        if self.config_service.config_dir.exists():
            import shutil
            shutil.rmtree(self.config_service.config_dir)
        self.patcher.stop()

    def test_default_values(self):
        # Updated to match actual defaults in config.py
        self.assertEqual(self.config_service.get("local_db"), "mongodb://localhost:27017/")
        self.assertEqual(self.config_service.get("db_host"), "aztecosint.lnvc8ed.mongodb.net")
        self.assertTrue(self.config_service.get("use_atlas"))

    def test_save_and_load(self):
        self.config_service.set("use_atlas", False)
        self.config_service.save()
        
        # New instance to simulate restart
        new_service = ConfigService()
        
        self.assertEqual(new_service.get("use_atlas"), False)

    def test_api_keys_persistence(self):
        self.config_service.set("api_keys", {"shodan": "test_key"})
        self.config_service.save()
        self.assertEqual(self.config_service.get("api_keys")["shodan"], "test_key")
