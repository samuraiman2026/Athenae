import pytest
from athenae.utils.string_processing import reverse_string

def test_reverse_string_standard():
    """Verify standard alphanumeric reversal."""
    assert reverse_string("Athenae") == "eanehtA"

def test_reverse_string_empty():
    """Verify empty string handling."""
    assert reverse_string("") == ""

def test_reverse_string_type_error():
    """Verify that non-string inputs raise TypeError."""
    with pytest.raises(TypeError):
        reverse_string(12345)
