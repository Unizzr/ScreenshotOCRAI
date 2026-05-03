import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from typing import List, Dict, Any
from PIL import Image, ImageEnhance, ImageFilter

sys.path.insert(0, str(Path(__file__).parent.parent))

from ocr import (
    ImagePreprocessor,
    FastImagePreprocessor,
    TesseractEngine,
    FastOCREngine,
    OCREngineFactory,
    OCREngine,
    recognize_image
)
from exceptions import (
    TesseractNotFoundError,
    RecognitionError
)
from config import Config


class TestImagePreprocessor:
    
    def test_preprocess_for_ocr_disabled(self, sample_text_image):
        result = ImagePreprocessor.preprocess_for_ocr(sample_text_image, enable_preprocess=False)
        assert result is not None
    
    def test_preprocess_for_ocr_enabled(self, sample_text_image):
        result = ImagePreprocessor.preprocess_for_ocr(sample_text_image, enable_preprocess=True)
        assert result is not None
        assert result.mode == 'RGB'
    
    def test_create_variants(self, sample_text_image):
        variants = ImagePreprocessor.create_variants(sample_text_image)
        assert len(variants) > 0
        for name, img in variants:
            assert isinstance(name, str)
            assert isinstance(img, Image.Image)
    
    def test_enhance_image_small_image(self):
        small_img = Image.new('RGB', (100, 50), color='white')
        result = ImagePreprocessor._enhance_image(small_img)
        assert result.width >= 600 or result.height >= 600
    
    def test_enhance_image_large_image(self):
        large_img = Image.new('RGB', (4000, 3000), color='white')
        result = ImagePreprocessor._enhance_image(large_img)
        assert result.width <= 3000 and result.height <= 3000


class TestFastImagePreprocessor:
    
    def test_preprocess_for_ocr(self, sample_text_image):
        result = FastImagePreprocessor.preprocess_for_ocr(sample_text_image)
        assert result is not None
        assert result.mode == 'RGB'
    
    def test_enhance_image_fast(self, sample_text_image):
        result = FastImagePreprocessor._enhance_image_fast(sample_text_image)
        assert result is not None


class TestOCREngineFactory:
    
    def test_register_engine(self):
        class MockEngine(OCREngine):
            def recognize(self, image):
                return "test"
            def recognize_with_details(self, image):
                return {"text": "test"}
        
        OCREngineFactory.register_engine("mock", MockEngine)
        assert "mock" in OCREngineFactory.get_available_engines()
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_create_known_engine(self, mock_check):
        mock_check.return_value = None
        engine = OCREngineFactory.create("tesseract")
        assert isinstance(engine, TesseractEngine)
    
    def test_create_unknown_engine(self):
        with pytest.raises(ValueError):
            OCREngineFactory.create("nonexistent_engine")
    
    def test_get_available_engines(self):
        engines = OCREngineFactory.get_available_engines()
        assert "tesseract" in engines
        assert "tesseract_fast" in engines


class TestTesseractEngine:
    
    @patch('pytesseract.pytesseract.tesseract_cmd', new_callable=lambda: Config.get_tesseract_cmd())
    @patch('pytesseract.get_tesseract_version')
    @patch('pytesseract.get_languages')
    def test_check_tesseract_available_success(self, mock_langs, mock_version, mock_cmd):
        mock_version.return_value = '5.0.0'
        mock_langs.return_value = ['eng', 'chi_sim']
        
        engine = TesseractEngine(preprocess=False)
        assert 'eng' in engine._languages
        assert 'chi_sim' in engine._languages
    
    @patch('pytesseract.get_tesseract_version')
    def test_check_tesseract_available_failure(self, mock_version):
        from pytesseract import TesseractNotFoundError as PTError
        mock_version.side_effect = PTError
        
        with pytest.raises(TesseractNotFoundError):
            TesseractEngine(preprocess=False)
    
    @patch('pytesseract.image_to_string')
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_recognize_success(self, mock_check, mock_ocr, sample_text_image):
        mock_ocr.return_value = "Hello World 你好世界"
        mock_check.return_value = None
        
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng', 'chi_sim']
        engine._language_string = 'chi_sim+eng'
        
        result = engine.recognize(sample_text_image)
        
        assert "Hello" in result
        assert mock_ocr.called
    
    @patch('pytesseract.image_to_string')
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_recognize_empty_result(self, mock_check, mock_ocr, blank_image):
        mock_ocr.return_value = "   "
        mock_check.return_value = None
        
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng']
        engine._language_string = 'eng'
        
        result = engine.recognize(blank_image)
        assert result == "" or result.strip() == ""
    
    @patch('pytesseract.image_to_string')
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_recognize_with_details(self, mock_check, mock_ocr, sample_text_image):
        mock_ocr.return_value = "Test text"
        mock_check.return_value = None
        
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng']
        engine._language_string = 'eng'
        
        result = engine.recognize_with_details(sample_text_image)
        
        assert "text" in result
        assert "engine" in result
        assert "language" in result
        assert result["engine"] == "tesseract"
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_score_recognition_empty(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng']
        score = engine._score_recognition("")
        assert score == 0.0
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_score_recognition_chinese(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['chi_sim']
        score = engine._score_recognition("你好世界")
        assert score > 0.0
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_score_recognition_mixed(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['chi_sim', 'eng']
        score = engine._score_recognition("Hello 你好 123")
        assert score > 0.0
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_get_language_string_priority(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['chi_sim', 'eng']
        lang_str = engine._get_language_string()
        assert 'chi_sim' in lang_str
        assert 'eng' in lang_str


class TestFastOCREngine:
    
    @patch.object(FastOCREngine, '_check_tesseract_available')
    def test_recognize(self, mock_check, sample_text_image):
        with patch('pytesseract.image_to_string') as mock_ocr:
            mock_ocr.return_value = "Fast test result"
            mock_check.return_value = None
            
            engine = FastOCREngine(preprocess=False)
            engine._languages = ['eng']
            engine._language_string = 'eng'
            
            result = engine.recognize(sample_text_image)
            assert "Fast" in result
    
    @patch.object(FastOCREngine, '_check_tesseract_available')
    def test_recognize_with_details(self, mock_check, sample_text_image):
        with patch('pytesseract.image_to_string') as mock_ocr:
            mock_ocr.return_value = "Test"
            mock_check.return_value = None
            
            engine = FastOCREngine(preprocess=False)
            engine._languages = ['eng']
            engine._language_string = 'eng'
            
            result = engine.recognize_with_details(sample_text_image)
            assert result["engine"] == "tesseract_fast"


class TestRecognitionScenarios:
    
    def test_blank_image_recognition(self, blank_image):
        with patch.object(TesseractEngine, '_check_tesseract_available'), \
             patch('pytesseract.image_to_string') as mock_ocr:
            
            mock_ocr.return_value = ""
            engine = TesseractEngine(preprocess=True)
            engine._languages = ['eng']
            engine._language_string = 'eng'
            
            result = engine.recognize(blank_image)
            assert result == ""
    
    def test_multi_line_image(self, multi_line_text_image):
        with patch.object(TesseractEngine, '_check_tesseract_available'), \
             patch('pytesseract.image_to_string') as mock_ocr:
            
            mock_ocr.return_value = "第一行\n第二行\n第三行"
            engine = TesseractEngine(preprocess=True)
            engine._languages = ['chi_sim', 'eng']
            engine._language_string = 'chi_sim+eng'
            
            result = engine.recognize(multi_line_text_image)
            assert "\n" in result or len(result.splitlines()) > 1


class TestPSMConfigs:
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_build_config_default(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng']
        config = engine._build_config(psm=6)
        assert '--psm 6' in config
        assert '--oem 3' in config
    
    @patch.object(TesseractEngine, '_check_tesseract_available')
    def test_build_config_various_psm(self, mock_check):
        mock_check.return_value = None
        engine = TesseractEngine(preprocess=False)
        engine._languages = ['eng']
        
        for psm in [3, 6, 7, 8, 11, 13]:
            config = engine._build_config(psm=psm)
            assert f'--psm {psm}' in config
