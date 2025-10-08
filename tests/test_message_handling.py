#!/usr/bin/env python3
"""
Unit tests for message handling functions in spin_workflow.py

Tests follow Test-Oriented Development principles:
- Test the critical message conversion logic
- Ensure proper JSON structure validation
- Verify ModelMessage compatibility
- Test error handling scenarios
"""

import sys
import os
import pytest
import json
from typing import List

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from app.agents.spin_workflow import convert_message_to_pydantic_json, prepare_message_history
from pydantic_ai.messages import ModelMessagesTypeAdapter, ModelMessage


class TestMessageHandling:
    """Test suite for message handling functions"""

    def test_convert_message_to_pydantic_json_basic(self):
        """Test basic string message conversion to JSON"""
        message = "Hello, I want to know about dental implants"
        result = convert_message_to_pydantic_json(message)

        # Should return valid JSON string
        assert isinstance(result, str)
        parsed = json.loads(result)

        # Should be a list (as expected by ModelMessagesTypeAdapter)
        assert isinstance(parsed, list)
        assert len(parsed) == 1

        # Check structure
        msg_obj = parsed[0]
        assert msg_obj["kind"] == "request"
        assert isinstance(msg_obj["parts"], list)
        assert len(msg_obj["parts"]) == 1
        assert msg_obj["parts"][0]["part_kind"] == "user_prompt_part"
        assert msg_obj["parts"][0]["text"] == message

    def test_convert_message_to_pydantic_json_special_chars(self):
        """Test message conversion with special characters"""
        message = "Olá! Quero mais informações sobre a Imersão em Implantodontia Digital!"
        result = convert_message_to_pydantic_json(message)

        parsed = json.loads(result)
        assert parsed[0]["parts"][0]["text"] == message

    def test_convert_message_to_pydantic_json_empty(self):
        """Test message conversion with empty string"""
        message = ""
        result = convert_message_to_pydantic_json(message)

        parsed = json.loads(result)
        assert parsed[0]["parts"][0]["text"] == ""

    def test_modelMessages_validation(self):
        """Test that converted JSON validates correctly with ModelMessagesTypeAdapter"""
        message = "Test message for validation"
        json_msg = convert_message_to_pydantic_json(message)

        # This should NOT raise an exception
        validated_msgs = ModelMessagesTypeAdapter.validate_json(json_msg)
        assert isinstance(validated_msgs, list)
        assert len(validated_msgs) == 1
        assert isinstance(validated_msgs[0], ModelMessage)

    def test_prepare_message_history_single_message(self):
        """Test preparing message history with single string message"""
        messages = ["Hello world"]
        result = prepare_message_history(messages)

        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], ModelMessage)

    def test_prepare_message_history_multiple_messages(self):
        """Test preparing message history with multiple string messages"""
        messages = [
            "First message",
            "Second message",
            "Third message"
        ]
        result = prepare_message_history(messages)

        assert isinstance(result, list)
        assert len(result) == 3
        for msg in result:
            assert isinstance(msg, ModelMessage)

    def test_prepare_message_history_empty_list(self):
        """Test preparing message history with empty list"""
        messages = []
        result = prepare_message_history(messages)

        assert isinstance(result, list)
        assert len(result) == 0

    def test_prepare_message_history_error_handling(self):
        """Test error handling in prepare_message_history"""
        # Include an invalid message that should be skipped
        messages = [
            "Valid message",
            None,  # This should cause an error and be skipped
            "Another valid message"
        ]

        # Should not raise exception, but should log warnings
        result = prepare_message_history(messages)

        # Should still process valid messages
        assert isinstance(result, list)
        assert len(result) == 1  # Only the first valid message should be processed

    def test_portuguese_message_handling(self):
        """Test message handling with Portuguese content (real use case)"""
        message = "Olá! Quero mais informações sobre a Imersão em Implantodontia Digital!"

        # Convert to JSON
        json_msg = convert_message_to_pydantic_json(message)

        # Validate with ModelMessagesTypeAdapter
        validated_msgs = ModelMessagesTypeAdapter.validate_json(json_msg)

        assert len(validated_msgs) == 1
        assert isinstance(validated_msgs[0], ModelMessage)

    def test_integration_prepare_and_validate(self):
        """Integration test: prepare_message_history should produce valid ModelMessages"""
        messages = [
            "Sou dentista especializado em prótese",
            "Tenho 10 anos de experiência",
            "Quero aprender implantodontia digital"
        ]

        result = prepare_message_history(messages)

        # All should be valid ModelMessage objects
        assert len(result) == 3
        for msg in result:
            assert isinstance(msg, ModelMessage)



if __name__ == "__main__":
    pytest.main([__file__, "-v"])


    