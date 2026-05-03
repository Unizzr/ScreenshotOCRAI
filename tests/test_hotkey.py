import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, call
from typing import Optional, Callable

sys.path.insert(0, str(Path(__file__).parent.parent))

from hotkey import (
    HotkeyManager,
    KeyboardMonitor,
    create_hotkey_manager
)
from config import Config


class TestHotkeyManager:
    
    def test_initialization(self):
        manager = HotkeyManager()
        assert manager.listener is None
        assert manager._callbacks == {}
        assert manager._is_running == False
    
    def test_register_callback(self):
        manager = HotkeyManager()
        
        def test_callback():
            pass
        
        manager.register("<ctrl>+<shift>+a", test_callback)
        assert "<ctrl>+<shift>+a" in manager._callbacks
        assert manager._callbacks["<ctrl>+<shift>+a"] == test_callback
    
    def test_register_invalid_callback(self):
        manager = HotkeyManager()
        
        with pytest.raises(ValueError):
            manager.register("<ctrl>+<shift>+a", "not_callable")
    
    def test_unregister_callback(self):
        manager = HotkeyManager()
        
        def test_callback():
            pass
        
        manager.register("<ctrl>+<shift>+a", test_callback)
        assert "<ctrl>+<shift>+a" in manager._callbacks
        
        manager.unregister("<ctrl>+<shift>+a")
        assert "<ctrl>+<shift>+a" not in manager._callbacks
    
    def test_unregister_nonexistent(self):
        manager = HotkeyManager()
        manager.unregister("<ctrl>+<shift>+x")
        assert manager._callbacks == {}
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_start_success(self, mock_hotkeys):
        mock_listener = MagicMock()
        mock_hotkeys.return_value = mock_listener
        
        manager = HotkeyManager()
        
        def test_callback():
            pass
        
        manager.register("<ctrl>+<shift>+a", test_callback)
        manager.start()
        
        assert manager._is_running == True
        assert manager.listener is not None
        mock_listener.start.assert_called_once()
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_start_already_running(self, mock_hotkeys):
        manager = HotkeyManager()
        
        def test_callback():
            pass
        
        manager.register("<ctrl>+<shift>+a", test_callback)
        manager._is_running = True
        
        manager.start()
        
        mock_hotkeys.assert_not_called()
    
    def test_start_no_callbacks(self):
        manager = HotkeyManager()
        manager.start()
        assert manager._is_running == False
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_stop_success(self, mock_hotkeys):
        mock_listener = MagicMock()
        mock_hotkeys.return_value = mock_listener
        
        manager = HotkeyManager()
        
        def test_callback():
            pass
        
        manager.register("<ctrl>+<shift>+a", test_callback)
        manager.start()
        manager.stop()
        
        assert manager._is_running == False
        mock_listener.stop.assert_called_once()
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_stop_without_listener(self, mock_hotkeys):
        manager = HotkeyManager()
        manager.stop()
        assert manager._is_running == False
    
    def test_is_running_property(self):
        manager = HotkeyManager()
        assert manager.is_running == False
        
        manager._is_running = True
        assert manager.is_running == True


class TestKeyboardMonitor:
    
    def test_initialization(self):
        monitor = KeyboardMonitor()
        assert monitor.listener is None
        assert monitor._on_press is None
        assert monitor._on_release is None
        assert monitor._is_running == False
    
    def test_set_callbacks(self):
        monitor = KeyboardMonitor()
        
        def on_press(key):
            pass
        
        def on_release(key):
            pass
        
        monitor.set_callbacks(on_press=on_press, on_release=on_release)
        assert monitor._on_press == on_press
        assert monitor._on_release == on_release
    
    @patch('pynput.keyboard.Listener')
    def test_start_success(self, mock_listener_class):
        mock_listener = MagicMock()
        mock_listener_class.return_value = mock_listener
        
        monitor = KeyboardMonitor()
        
        def on_press(key):
            pass
        
        monitor.set_callbacks(on_press=on_press)
        monitor.start()
        
        assert monitor._is_running == True
        assert monitor.listener is not None
        mock_listener.start.assert_called_once()
    
    @patch('pynput.keyboard.Listener')
    def test_start_already_running(self, mock_listener_class):
        monitor = KeyboardMonitor()
        monitor._is_running = True
        
        monitor.start()
        
        mock_listener_class.assert_not_called()
    
    @patch('pynput.keyboard.Listener')
    def test_stop_success(self, mock_listener_class):
        mock_listener = MagicMock()
        mock_listener_class.return_value = mock_listener
        
        monitor = KeyboardMonitor()
        
        def on_press(key):
            pass
        
        monitor.set_callbacks(on_press=on_press)
        monitor.start()
        monitor.stop()
        
        assert monitor._is_running == False
        mock_listener.stop.assert_called_once()
    
    def test_is_running_property(self):
        monitor = KeyboardMonitor()
        assert monitor.is_running == False
        
        monitor._is_running = True
        assert monitor.is_running == True


class TestCreateHotkeyManager:
    
    def test_create_with_default_hotkey(self):
        with patch.object(HotkeyManager, 'register') as mock_register:
            def test_callback():
                pass
            
            manager = create_hotkey_manager(test_callback)
            
            assert isinstance(manager, HotkeyManager)
            mock_register.assert_called_once()
            
            call_args = mock_register.call_args
            assert call_args[0][1] == test_callback
    
    def test_create_with_custom_hotkey(self):
        with patch.object(HotkeyManager, 'register') as mock_register:
            def test_callback():
                pass
            
            hotkey = "<ctrl>+<alt>+s"
            manager = create_hotkey_manager(test_callback, hotkey=hotkey)
            
            mock_register.assert_called_once()
            
            call_args = mock_register.call_args
            assert call_args[0][0] == hotkey
            assert call_args[0][1] == test_callback


class TestHotkeyScenarios:
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_multiple_registrations(self, mock_hotkeys):
        mock_listener = MagicMock()
        mock_hotkeys.return_value = mock_listener
        
        manager = HotkeyManager()
        
        def callback1():
            pass
        
        def callback2():
            pass
        
        manager.register("<ctrl>+<shift>+a", callback1)
        manager.register("<ctrl>+<shift>+b", callback2)
        
        assert len(manager._callbacks) == 2
        assert "<ctrl>+<shift>+a" in manager._callbacks
        assert "<ctrl>+<shift>+b" in manager._callbacks
    
    @patch('pynput.keyboard.GlobalHotKeys')
    def test_register_same_hotkey_twice(self, mock_hotkeys):
        manager = HotkeyManager()
        
        def callback1():
            pass
        
        def callback2():
            pass
        
        manager.register("<ctrl>+<shift>+a", callback1)
        manager.register("<ctrl>+<shift>+a", callback2)
        
        assert manager._callbacks["<ctrl>+<shift>+a"] == callback2
    
    def test_exception_handling_in_stop(self):
        manager = HotkeyManager()
        manager.listener = MagicMock()
        manager.listener.stop.side_effect = Exception("Test error")
        manager._is_running = True
        
        manager.stop()
        
        assert manager._is_running == False
