import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import Config


class TestConfig:
    
    def test_default_values(self):
        assert Config.APP_NAME == "Screenshot OCR Tool"
        assert Config.VERSION == "2.0.0"
        assert Config.HOTKEY == "<ctrl>+<shift>+a"
        assert Config.RESULT_WINDOW_SIZE == "600x500"
        assert len(Config.ANNOTATION_COLORS) == 6
        assert Config.DEFAULT_ANNOTATION_COLOR == "#ff0000"
    
    def test_tesseract_path_default(self):
        assert Config.TESSERACT_PATH == r"D:\Tesseract-OCR\tesseract.exe"
    
    @patch('os.path.exists')
    def test_set_tesseract_path_valid(self, mock_exists):
        mock_exists.return_value = True
        test_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        Config.set_tesseract_path(test_path)
        assert Config.TESSERACT_PATH == test_path
    
    @patch('os.path.exists')
    def test_set_tesseract_path_invalid(self, mock_exists):
        mock_exists.return_value = False
        test_path = r"C:\nonexistent\path\tesseract.exe"
        with pytest.raises(FileNotFoundError):
            Config.set_tesseract_path(test_path)
    
    def test_ocr_settings(self):
        assert Config.OCR_ENABLE_PREPROCESS == True
        assert Config.OCR_ENHANCE_CONTRAST == 1.8
        assert Config.OCR_ENHANCE_SHARPNESS == 2.5
        assert Config.OCR_MIN_SCALE == 600
        assert Config.OCR_MAX_SCALE == 3000
    
    def test_screenshot_settings(self):
        assert Config.SCREENSHOT_COLOR == "#00ff00"
        assert Config.MIN_SELECTION_SIZE == 20
        assert Config.HISTORY_MAX_SIZE == 50
    
    @patch('os.path.exists')
    def test_get_tesseract_cmd_custom_path(self, mock_exists):
        mock_exists.return_value = True
        Config.TESSERACT_PATH = r"C:\Custom\Tesseract\tesseract.exe"
        result = Config.get_tesseract_cmd()
        assert result == r"C:\Custom\Tesseract\tesseract.exe"
    
    @patch('os.path.exists')
    def test_get_tesseract_cmd_auto_detect(self, mock_exists):
        Config.TESSERACT_PATH = ""
        
        def mock_exists_side_effect(path):
            if path == r"C:\Program Files\Tesseract-OCR\tesseract.exe":
                return True
            return False
        
        mock_exists.side_effect = mock_exists_side_effect
        result = Config.get_tesseract_cmd()
        assert result == r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    
    @patch('os.path.exists')
    def test_get_tesseract_cmd_fallback(self, mock_exists):
        Config.TESSERACT_PATH = ""
        mock_exists.return_value = False
        result = Config.get_tesseract_cmd()
        assert result == "tesseract"
