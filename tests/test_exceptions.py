import pytest
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from exceptions import (
    ScreenshotOCRError,
    ScreenshotError,
    OCREngineError,
    TesseractNotFoundError,
    RecognitionError,
    HotkeyError,
    ConfigError,
    ImageProcessingError,
    get_error_message,
    format_error_for_display
)


class TestExceptions:
    
    def test_exception_hierarchy(self):
        assert issubclass(ScreenshotError, ScreenshotOCRError)
        assert issubclass(OCREngineError, ScreenshotOCRError)
        assert issubclass(TesseractNotFoundError, OCREngineError)
        assert issubclass(RecognitionError, OCREngineError)
        assert issubclass(HotkeyError, ScreenshotOCRError)
        assert issubclass(ConfigError, ScreenshotOCRError)
        assert issubclass(ImageProcessingError, ScreenshotOCRError)
    
    def test_exception_instances(self):
        err1 = ScreenshotError("截图失败")
        err2 = OCREngineError("OCR错误")
        err3 = TesseractNotFoundError("Tesseract未找到")
        err4 = RecognitionError("识别失败")
        
        assert isinstance(err1, ScreenshotOCRError)
        assert isinstance(err2, ScreenshotOCRError)
        assert isinstance(err3, OCREngineError)
        assert isinstance(err4, OCREngineError)
    
    def test_get_error_message_screenshot_error(self):
        err = ScreenshotError("测试截图错误")
        msg = get_error_message(err)
        assert "截图失败" in msg
        assert "测试截图错误" in msg
    
    def test_get_error_message_tesseract_not_found(self):
        err = TesseractNotFoundError("自定义路径错误")
        msg = get_error_message(err)
        assert "Tesseract OCR 引擎未找到" in msg
        assert "自定义路径错误" in msg
    
    def test_get_error_message_recognition_error(self):
        err = RecognitionError("图片质量差")
        msg = get_error_message(err)
        assert "文字识别失败" in msg
        assert "图片质量差" in msg
    
    def test_get_error_message_hotkey_error(self):
        err = HotkeyError("快捷键被占用")
        msg = get_error_message(err)
        assert "快捷键注册失败" in msg
        assert "快捷键被占用" in msg
    
    def test_get_error_message_unknown_error(self):
        err = ValueError("未知错误类型")
        msg = get_error_message(err)
        assert "发生未知错误" in msg
        assert "未知错误类型" in msg
    
    def test_format_error_for_display_without_traceback(self):
        err = RecognitionError("测试错误")
        msg = format_error_for_display(err, include_traceback=False)
        assert "文字识别失败" in msg
        assert "--- 调试信息 ---" not in msg
    
    def test_format_error_for_display_with_traceback(self):
        try:
            raise RecognitionError("测试错误")
        except RecognitionError as err:
            msg = format_error_for_display(err, include_traceback=True)
            assert "文字识别失败" in msg
            assert "--- 调试信息 ---" in msg
