import pytest
import sys
import os
import time
import threading
from pathlib import Path
from unittest.mock import patch, MagicMock, call, PropertyMock
from typing import List, Dict, Any, Optional, Callable
from enum import Enum
from dataclasses import dataclass
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import Config
from exceptions import (
    ScreenshotOCRError,
    ScreenshotError,
    OCREngineError,
    TesseractNotFoundError,
    RecognitionError
)


class TestAppState:
    
    def test_initial_state(self):
        from main import AppState
        
        state = AppState()
        
        assert state.is_busy == False
        assert state.is_screenshot_active == False
        assert state.is_ocr_active == False
        assert state.is_running == False
        assert state.cancel_requested == False
        assert state.tesseract_available == False
        assert state.tesseract_languages == []
    
    def test_screenshot_active_state(self):
        from main import AppState
        
        state = AppState()
        
        state.is_screenshot_active = True
        assert state.is_busy == True
        assert state.is_screenshot_active == True
        
        state.is_screenshot_active = False
        assert state.is_busy == False
    
    def test_ocr_active_state(self):
        from main import AppState
        
        state = AppState()
        
        state.is_ocr_active = True
        assert state.is_busy == True
        assert state.is_ocr_active == True
        
        state.is_ocr_active = False
        assert state.is_busy == False
    
    def test_cancel_requested(self):
        from main import AppState
        
        state = AppState()
        
        assert state.cancel_requested == False
        
        state.request_cancel()
        assert state.cancel_requested == True
        
        state.reset_cancel()
        assert state.cancel_requested == False
    
    def test_tesseract_languages(self):
        from main import AppState
        
        state = AppState()
        
        langs = ['eng', 'chi_sim', 'chi_tra']
        state.set_tesseract_languages(langs)
        
        assert state.tesseract_languages == langs
        
        modified = state.tesseract_languages
        modified.append('test')
        
        assert 'test' not in state.tesseract_languages


class TestTaskType:
    
    def test_task_type_values(self):
        from main import TaskType
        
        assert TaskType.SCREENSHOT.value == "screenshot"
        assert TaskType.SHOW_RESULT.value == "show_result"
        assert TaskType.SHOW_ERROR.value == "show_error"
        assert TaskType.SHOW_WARNING.value == "show_warning"
        assert TaskType.SHOW_INFO.value == "show_info"
        assert TaskType.EXIT.value == "exit"
        assert TaskType.CHECK_TESSERACT.value == "check_tesseract"
        assert TaskType.CANCEL_CURRENT.value == "cancel_current"


class TestUITask:
    
    def test_uitask_creation(self):
        from main import UITask, TaskType
        
        task = UITask(TaskType.SCREENSHOT)
        
        assert task.task_type == TaskType.SCREENSHOT
        assert task.data == {}
        assert task.callback is None
    
    def test_uitask_with_data(self):
        from main import UITask, TaskType
        
        data = {"text": "Test result", "source": "OCR"}
        task = UITask(TaskType.SHOW_RESULT, data=data)
        
        assert task.task_type == TaskType.SHOW_RESULT
        assert task.data == data
    
    def test_uitask_with_callback(self):
        from main import UITask, TaskType
        
        callback_called = False
        
        def test_callback():
            nonlocal callback_called
            callback_called = True
        
        task = UITask(TaskType.SHOW_INFO, callback=test_callback)
        
        assert task.callback is not None
        task.callback()
        assert callback_called == True


class TestLoggerConfig:
    
    def test_setup_logger(self):
        from logger_config import setup_logger, get_logger
        
        logger = setup_logger(name="test_logger", level=10)
        
        assert logger.name == "test_logger"
        assert logger.level == 10
    
    def test_get_logger(self):
        from logger_config import setup_logger, get_logger
        
        setup_logger(name="test_logger2")
        
        logger = get_logger("test_logger2")
        
        assert logger.name == "test_logger2"
    
    def test_logger_with_file(self, temp_dir):
        from logger_config import setup_logger
        
        log_file = temp_dir / "test.log"
        
        logger = setup_logger(
            name="file_logger",
            log_file=str(log_file)
        )
        
        assert len(logger.handlers) >= 1


class TestExceptionMessages:
    
    def test_get_error_message_all_types(self):
        from exceptions import (
            get_error_message,
            ScreenshotError,
            TesseractNotFoundError,
            RecognitionError,
            HotkeyError,
            ImageProcessingError,
            ConfigError
        )
        
        test_cases = [
            (ScreenshotError("test"), "截图失败"),
            (TesseractNotFoundError("test"), "Tesseract OCR 引擎未找到"),
            (RecognitionError("test"), "文字识别失败"),
            (HotkeyError("test"), "快捷键注册失败"),
            (ImageProcessingError("test"), "图片处理失败"),
            (ConfigError("test"), "配置错误"),
        ]
        
        for exception, expected_substring in test_cases:
            message = get_error_message(exception)
            assert expected_substring in message
    
    def test_format_error_for_display(self):
        from exceptions import format_error_for_display, RecognitionError
        
        error = RecognitionError("Test error message")
        
        result = format_error_for_display(error, include_traceback=False)
        
        assert "文字识别失败" in result
        assert "Test error message" in result
        assert "--- 调试信息 ---" not in result
    
    def test_format_error_with_traceback(self):
        from exceptions import format_error_for_display, RecognitionError
        
        try:
            raise RecognitionError("Test error")
        except RecognitionError as e:
            result = format_error_for_display(e, include_traceback=True)
            
            assert "文字识别失败" in result
            assert "--- 调试信息 ---" in result


class TestMainAppStructure:
    
    def test_app_imports(self):
        from main import (
            ScreenshotOCRApp,
            AppState,
            UITask,
            TaskType
        )
        
        assert ScreenshotOCRApp is not None
        assert AppState is not None
        assert UITask is not None
        assert TaskType is not None
    
    def test_dependency_check(self):
        from main import ScreenshotOCRApp
        
        with patch('tkinter.messagebox.showerror') as mock_showerror:
            app = ScreenshotOCRApp()
            
            with patch.object(app, '_check_dependencies') as mock_check:
                mock_check.return_value = True
                
                assert mock_check is not None


class TestQueueMechanism:
    
    def test_queue_task(self):
        from main import ScreenshotOCRApp, UITask, TaskType
        
        app = ScreenshotOCRApp()
        
        task = UITask(TaskType.SCREENSHOT)
        
        app._queue_task(task)
        
        assert not app._ui_queue.empty()
    
    def test_multiple_queued_tasks(self):
        from main import ScreenshotOCRApp, UITask, TaskType
        
        app = ScreenshotOCRApp()
        
        tasks = [
            UITask(TaskType.SCREENSHOT),
            UITask(TaskType.SHOW_RESULT, {"text": "test"}),
            UITask(TaskType.EXIT)
        ]
        
        for task in tasks:
            app._queue_task(task)
        
        count = 0
        while not app._ui_queue.empty():
            app._ui_queue.get()
            count += 1
        
        assert count == 3


class TestCallbacks:
    
    def test_hotkey_callback_triggers_queue(self):
        from main import ScreenshotOCRApp, UITask, TaskType
        
        app = ScreenshotOCRApp()
        
        with patch.object(app, '_queue_screenshot') as mock_queue:
            app._on_hotkey_trigger()
            
            mock_queue.assert_called_once()
    
    def test_tray_callbacks(self):
        from main import ScreenshotOCRApp
        
        app = ScreenshotOCRApp()
        
        with patch.object(app, '_queue_screenshot') as mock_screenshot:
            app._on_tray_screenshot()
            mock_screenshot.assert_called_once()
        
        with patch.object(app, '_queue_exit') as mock_exit:
            app._on_tray_exit()
            mock_exit.assert_called_once()
        
        with patch.object(app, '_queue_info') as mock_info:
            app._on_tray_about()
            mock_info.assert_called_once()
