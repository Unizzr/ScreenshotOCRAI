import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, call, PropertyMock
from typing import Optional, Callable

sys.path.insert(0, str(Path(__file__).parent.parent))

from result_window import (
    ResultWindowManager,
    ResultWindow,
    show_result_safe
)
from config import Config


class TestResultWindowManager:
    
    def test_initialization(self):
        manager = ResultWindowManager()
        assert manager.parent is None
        assert manager._current_window is None
        assert manager._is_showing == False
    
    @patch('tkinter.Toplevel')
    @patch('result_window.ResultWindowManager._create_window')
    def test_show_result_success(self, mock_create, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        test_text = "Test OCR Result"
        
        result = manager.show_result(test_text, "Test Title")
        
        assert result == True
        assert manager._is_showing == True
        assert manager._current_window is not None
        mock_create.assert_called_once_with(mock_window, test_text, "Test Title")
    
    @patch('tkinter.Toplevel')
    def test_show_result_replaces_previous(self, mock_toplevel):
        old_window = MagicMock()
        new_window = MagicMock()
        mock_toplevel.return_value = new_window
        
        manager = ResultWindowManager()
        manager._current_window = old_window
        
        with patch.object(manager, '_create_window'):
            manager.show_result("New Text")
        
        old_window.destroy.assert_called_once()
        assert manager._current_window == new_window
    
    @patch('tkinter.Toplevel')
    def test_show_result_exception_handling(self, mock_toplevel):
        mock_toplevel.side_effect = Exception("Test error")
        
        manager = ResultWindowManager()
        
        result = manager.show_result("Test")
        
        assert result == False
        assert manager._is_showing == False
    
    @patch('tkinter.Toplevel')
    def test_on_window_close(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("Test")
        
        assert manager._is_showing == True
        
        manager._on_window_close(mock_window)
        
        assert manager._is_showing == False
        mock_window.destroy.assert_called_once()
    
    @patch('tkinter.Toplevel')
    def test_on_window_close_wrong_window(self, mock_toplevel):
        mock_window1 = MagicMock()
        mock_window2 = MagicMock()
        mock_toplevel.return_value = mock_window1
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("Test")
        
        manager._on_window_close(mock_window2)
        
        assert manager._current_window == mock_window1
    
    @patch('tkinter.Toplevel')
    def test_on_window_close_exception_handling(self, mock_toplevel):
        mock_window = MagicMock()
        mock_window.destroy.side_effect = Exception("Test error")
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("Test")
        
        manager._on_window_close(mock_window)
        
        assert manager._is_showing == False
    
    def test_is_showing_property(self):
        manager = ResultWindowManager()
        assert manager.is_showing == False
        
        manager._is_showing = True
        assert manager.is_showing == True


class TestResultWindow:
    
    def test_initialization(self):
        test_text = "Test OCR Result"
        test_title = "Custom Title"
        
        def on_close_callback():
            pass
        
        window = ResultWindow(
            text=test_text,
            title=test_title,
            on_close=on_close_callback
        )
        
        assert window.text == test_text
        assert window.title == test_title
        assert window.on_close == on_close_callback
        assert window.window is None
        assert window._is_showing == False
    
    @patch('tkinter.Toplevel')
    def test_show_success(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        window = ResultWindow(text="Test")
        
        with patch.object(window, '_create_window'):
            with patch.object(mock_window, 'mainloop'):
                window.show()
        
        assert window._is_showing == True
    
    @patch('tkinter.Toplevel')
    def test_show_already_showing(self, mock_toplevel):
        window = ResultWindow(text="Test")
        window._is_showing = True
        
        window.show()
        
        mock_toplevel.assert_not_called()
    
    @patch('tkinter.Toplevel')
    def test_on_window_close_with_callback(self, mock_toplevel):
        callback_called = False
        
        def on_close():
            nonlocal callback_called
            callback_called = True
        
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        window = ResultWindow(text="Test", on_close=on_close)
        window.window = mock_window
        
        window._on_window_close()
        
        assert callback_called == True
        assert window._is_showing == False
        mock_window.destroy.assert_called_once()
    
    @patch('tkinter.Toplevel')
    def test_on_window_close_without_callback(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        window = ResultWindow(text="Test")
        window.window = mock_window
        
        window._on_window_close()
        
        assert window._is_showing == False
        mock_window.destroy.assert_called_once()


class TestShowResultSafe:
    
    @patch('result_window.ResultWindowManager')
    def test_show_result_safe(self, mock_manager_class):
        mock_manager = MagicMock()
        mock_manager.show_result.return_value = True
        mock_manager_class.return_value = mock_manager
        
        mock_parent = MagicMock()
        test_text = "Test Text"
        test_title = "Test Title"
        
        result = show_result_safe(mock_parent, test_text, test_title)
        
        mock_manager_class.assert_called_once_with(mock_parent)
        mock_manager.show_result.assert_called_once_with(test_text, test_title)
        assert result == True


class TestResultWindowScenarios:
    
    @patch('tkinter.Toplevel')
    def test_copy_to_clipboard_with_text(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("Test Text")
        
        manager._copy_to_clipboard(mock_window, "Test Text")
        
        mock_window.clipboard_clear.assert_called_once()
        mock_window.clipboard_append.assert_called_once_with("Test Text")
    
    @patch('tkinter.Toplevel')
    def test_copy_to_clipboard_empty(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("")
        
        manager._copy_to_clipboard(mock_window, "")
        
        mock_window.clipboard_clear.assert_not_called()
    
    @patch('tkinter.Toplevel')
    def test_copy_to_clipboard_exception_handling(self, mock_toplevel):
        mock_window = MagicMock()
        mock_window.clipboard_clear.side_effect = Exception("Test error")
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_window'):
            manager.show_result("Test")
        
        manager._copy_to_clipboard(mock_window, "Test Text")
    
    @patch('tkinter.Toplevel')
    def test_window_size_configuration(self, mock_toplevel):
        mock_window = MagicMock()
        mock_toplevel.return_value = mock_window
        
        manager = ResultWindowManager()
        
        with patch.object(manager, '_create_widgets'):
            manager._create_window(mock_window, "Test", "Title")
        
        mock_window.title.assert_called_once_with("Title")
        mock_window.geometry.assert_called_once_with(Config.RESULT_WINDOW_SIZE)
        mock_window.minsize.assert_called_once_with(400, 300)
