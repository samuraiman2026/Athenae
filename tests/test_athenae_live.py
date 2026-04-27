import os
import json
import pytest
from unittest.mock import MagicMock, patch
from athenae_live import AthenaeLive, ORCHESTRATORS, COLORS

class TestAthenaeLive:
    @patch("tkinter.Tk")
    @patch("tkinter.Frame")
    @patch("tkinter.Label")
    @patch("tkinter.Text")
    @patch("tkinter.Scrollbar")
    @patch("PIL.Image.open")
    @patch("os.path.exists")
    def test_initialization(self, mock_exists, mock_img, mock_sb, mock_text, mock_label, mock_frame, mock_tk):
        """Test that AthenaeLive initializes with correct default values and UI components."""
        mock_exists.return_value = False
        app = AthenaeLive()
        assert app.last_stage is None
        assert "import os" in app.last_output
        # Verify right panel header
        mock_label.assert_any_call(app.right_panel, text="ANALYSIS PROGRESS", fg=COLORS["text_silver"], 
                                     bg=COLORS["bg_dark"], font=("Helvetica Neue", 9, "bold"))

    @patch("tkinter.Tk")
    def test_orchestrator_data(self, mock_tk):
        """Test that all stages have required metadata."""
        required_keys = {"name", "role", "icon", "quote"}
        for stage, info in ORCHESTRATORS.items():
            assert required_keys.issubset(info.keys()), f"Stage {stage} missing keys"
            assert info["name"].upper() == info["name"].upper() # Just checking existence

    @patch("athenae_live.AthenaeLive.update_output")
    @patch("athenae_live.AthenaeLive.fade_in")
    @patch("PIL.Image.open")
    @patch("tkinter.Tk")
    def test_show_orchestrator_updates_labels(self, mock_tk, mock_img, mock_fade, mock_update, tmp_path):
        """Test that show_orchestrator updates UI labels correctly."""
        with patch("athenae_live.tk.Label") as mock_label_cls:
            app = AthenaeLive()
            # Manually mock labels to verify config calls
            app.name_label = MagicMock()
            app.role_label = MagicMock()
            app.quote_label = MagicMock()
            app.icon_label = MagicMock()
            
            app.show_orchestrator("Research", "Hello")
            
            app.name_label.config.assert_called_with(text="THALES")
            app.role_label.config.assert_called_with(text="The Investigator")
            app.quote_label.config.assert_called_with(text='"Searching the depths of the existing code to find its origin."')

    @patch("tkinter.Tk")
    def test_update_output_deduplication(self, mock_tk):
        """Test that update_output doesn't refresh if the content is identical."""
        app = AthenaeLive()
        app.output_text = MagicMock()
        
        app.update_output("same code")
        assert app.last_output == "same code"
        assert app.output_text.delete.called
        
        app.output_text.delete.reset_mock()
        app.update_output("same code")
        assert not app.output_text.delete.called

    @patch("tkinter.Tk")
    def test_state_file_edge_cases(self, mock_tk, tmp_path):
        """Test handling of missing or malformed state files."""
        app = AthenaeLive()
        app.state_file = str(tmp_path / ".nonexistent_state.json")
        
        # Should not raise exception
        app.update_loop() 
        
        # Malformed JSON
        malformed = tmp_path / ".malformed_state.json"
        malformed.write_text("{ invalid json")
        app.state_file = str(malformed)
        app.update_loop() # Should catch exception silently
