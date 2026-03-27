import unittest
from unittest.mock import patch, MagicMock
import threading
import time
from tools.skills.runtime.registry import discover_skills, load_skill_entrypoint

from tools.skills.publisher.execute import execute
from tools.skills.publisher.publisher import (
    start_publisher,
    send_note,
    send_note_tagged,
    send_dm,
    publish_event
)

class TestPublisherSkill(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Mock the publisher system
        cls.original_start_publisher = start_publisher
        cls.original_send_note = send_note
        cls.original_send_dm = send_dm
        
        # Replace with mocks
        start_publisher = MagicMock()
        send_note = MagicMock()
        send_dm = MagicMock()
    
    @classmethod
    def tearDownClass(cls):
        # Restore original functions
        start_publisher = cls.original_start_publisher
        send_note = cls.original_send_note
        send_dm = cls.original_send_dm
    
    def test_manifest_structure(self):
        """Test that the skill has proper manifest structure."""
        from tools.skills.publisher.manifest import manifest
        self.assertEqual(manifest["name"], "publisher")
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["entrypoint"], "execute.py")
    
    def test_execute_basic(self):
        """Test basic execute function."""
        result = execute("Hello Nostr!")
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)
    
    def test_execute_empty(self):
        """Test execute with empty message."""
        result = execute("")
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)
    
    def test_skill_discovery(self):
        """Test that the skill can be discovered by the runtime."""
        skills = discover_skills()
        self.assertIn("publisher", skills)
        
        publisher_skill = skills["publisher"]
        self.assertIn("name", publisher_skill)
        self.assertIn("version", publisher_skill)
        self.assertIn("entrypoint", publisher_skill)
    
    def test_skill_loading(self):
        """Test that the skill can be loaded."""
        skills = discover_skills()
        publisher_skill = skills["publisher"]
        
        entrypoint = load_skill_entrypoint(publisher_skill)
        self.assertIsNotNone(entrypoint)
        self.assertTrue(callable(entrypoint))
    
    @patch('tools.skills.publisher.publisher.start_publisher')
    @patch('tools.skills.publisher.publisher.send_note')
    def test_execute_calls_publisher(self, mock_send_note, mock_start_publisher):
        """Test that execute calls the publisher functions."""
        execute("Test message")
        
        mock_start_publisher.assert_called_once()
        mock_send_note.assert_called_once()
    
    @patch('tools.skills.publisher.publisher.start_publisher')
    @patch('tools.skills.publisher.publisher.send_note')
    def test_execute_with_empty_message(self, mock_send_note, mock_start_publisher):
        """Test execute with empty message."""
        result = execute("")
        
        # Should still call start_publisher but not send_note
        mock_start_publisher.assert_called_once()
        mock_send_note.assert_not_called()
        
        self.assertIsInstance(result, str)
        self.assertTrue(len(result) > 0)
    
    def test_llm_integration_structure(self):
        """Test that LLM integration module exists and has required functions."""
        import tools.skills.publisher.llm_integration
        
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "llm_routing_prompt"))
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "gerald_persona_prompt"))
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "call_llm"))
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "decide_action"))
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "gerald_reply"))
        self.assertTrue(hasattr(tools.skills.publisher.llm_integration, "process_user_message"))
    
    def test_config_structure(self):
        """Test that config module exists and has required configuration."""
        from tools.skills.publisher.config import PUBLISHER_CONFIG
        
        self.assertIn("relay_url", PUBLISHER_CONFIG)
        self.assertIn("ping_interval", PUBLISHER_CONFIG)
        self.assertIn("ping_timeout", PUBLISHER_CONFIG)
        self.assertIn("reconnect_delay", PUBLISHER_CONFIG)
        self.assertIn("max_retries", PUBLISHER_CONFIG)
    
    def test_event_builder_structure(self):
        """Test that event_builder module exists and has required functions."""
        import tools.skills.publisher.event_builder
        
        self.assertTrue(hasattr(tools.skills.publisher.event_builder, "create_note_event"))
        self.assertTrue(hasattr(tools.skills.publisher.event_builder, "create_tagged_note_event"))
        self.assertTrue(hasattr(tools.skills.publisher.event_builder, "create_dm_event"))
    
    def test_websocket_handler_structure(self):
        """Test that websocket_handler module exists and has required functions."""
        import tools.skills.publisher.websocket_handler
        
        self.assertTrue(hasattr(tools.skills.publisher.websocket_handler, "on_open"))
        self.assertTrue(hasattr(tools.skills.publisher.websocket_handler, "on_close"))
        self.assertTrue(hasattr(tools.skills.publisher.websocket_handler, "on_error"))
        self.assertTrue(hasattr(tools.skills.publisher.websocket_handler, "on_message"))
        self.assertTrue(hasattr(tools.skills.publisher.websocket_handler, "publisher_loop"))
    
    def test_queue_manager_structure(self):
        """Test that queue_manager module exists and has required functions."""
        import tools.skills.publisher.queue_manager
        
        self.assertTrue(hasattr(tools.skills.publisher.queue_manager, "queue_consumer"))

if __name__ == '__main__':
    unittest.main()