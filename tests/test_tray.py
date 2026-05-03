import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, Mock
from typing import Optional, Callable

sys.path.insert(0, str(Path(__file__).parent.parent))

from tray import (
    TrayIconManager,
    create_tray_icon,
    PYSTRAY_AVAILABLE
)
from config import Config


class TestTrayIconManager:
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_initialization(self):
        def on_screenshot():
            pass
        
        def on_exit():
            pass
        
        def on_about():
            pass
        
        manager = TrayIconManager(
            on_screenshot=on_screenshot,
            on_exit=on_exit,
            on_about=on_about
        )
        
        assert manager.on_screenshot == on_screenshot
        assert manager.on_exit == on_exit
        assert manager.on_about == on_about
        assert manager.icon is None
        assert manager._thread is None
        assert manager._is_running == False
        assert manager._stop_requested == False
    
    @patch('tray.PYSTRAY_AVAILABLE', False)
    def test_start_when_pystray_unavailable(self):
        manager = TrayIconManager()
        result = manager.start()
        
        assert result == False
        assert manager._is_running == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('pystray.Icon')
    def test_start_success(self, mock_icon_class):
        mock_icon = MagicMock()
        mock_icon_class.return_value = mock_icon
        
        manager = TrayIconManager()
        
        result = manager.start()
        
        assert result == True
        assert manager._thread is not None
        assert manager._thread.daemon == True
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_start_already_running(self):
        manager = TrayIconManager()
        manager._is_running = True
        
        result = manager.start()
        
        assert result == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('pystray.Icon')
    def test_stop_success(self, mock_icon_class):
        mock_icon = MagicMock()
        mock_icon_class.return_value = mock_icon
        
        manager = TrayIconManager()
        manager.start()
        manager.icon = mock_icon
        manager._is_running = True
        
        manager.stop()
        
        assert manager._is_running == False
        assert manager._stop_requested == True
        mock_icon.stop.assert_called_once()
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_stop_without_running(self):
        manager = TrayIconManager()
        
        manager.stop()
        
        assert manager._is_running == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('PIL.Image.new')
    def test_create_icon_image(self, mock_image_new):
        mock_img = MagicMock()
        mock_image_new.return_value = mock_img
        
        manager = TrayIconManager()
        result = manager._create_icon_image()
        
        assert result is not None
        mock_image_new.assert_called_once_with('RGB', (64, 64), color='#0078d4')
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('pystray.MenuItem')
    @patch('pystray.Menu')
    def test_create_menu(self, mock_menu, mock_menu_item):
        def on_screenshot():
            pass
        
        def on_exit():
            pass
        
        def on_about():
            pass
        
        manager = TrayIconManager(
            on_screenshot=on_screenshot,
            on_exit=on_exit,
            on_about=on_about
        )
        
        menu = manager._create_menu()
        
        assert menu is not None
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_handle_screenshot_callback(self):
        callback_called = False
        
        def on_screenshot():
            nonlocal callback_called
            callback_called = True
        
        manager = TrayIconManager(on_screenshot=on_screenshot)
        manager._stop_requested = False
        
        manager._handle_screenshot(Mock(), Mock())
        
        assert callback_called == True
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_handle_screenshot_when_stopped(self):
        callback_called = False
        
        def on_screenshot():
            nonlocal callback_called
            callback_called = True
        
        manager = TrayIconManager(on_screenshot=on_screenshot)
        manager._stop_requested = True
        
        manager._handle_screenshot(Mock(), Mock())
        
        assert callback_called == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_handle_about_callback(self):
        callback_called = False
        
        def on_about():
            nonlocal callback_called
            callback_called = True
        
        manager = TrayIconManager(on_about=on_about)
        manager._stop_requested = False
        
        manager._handle_about(Mock(), Mock())
        
        assert callback_called == True
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_handle_exit_callback(self):
        callback_called = False
        
        def on_exit():
            nonlocal callback_called
            callback_called = True
        
        manager = TrayIconManager(on_exit=on_exit)
        
        manager._handle_exit(Mock(), Mock())
        
        assert callback_called == True
        assert manager._stop_requested == True
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_show_notification_success(self):
        manager = TrayIconManager()
        mock_icon = MagicMock()
        manager.icon = mock_icon
        manager._is_running = True
        manager._stop_requested = False
        
        result = manager.show_notification("Title", "Message")
        
        assert result == True
        mock_icon.notify.assert_called_once()
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_show_notification_when_not_running(self):
        manager = TrayIconManager()
        
        result = manager.show_notification("Title", "Message")
        
        assert result == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_show_notification_when_stopped(self):
        manager = TrayIconManager()
        manager.icon = MagicMock()
        manager._is_running = True
        manager._stop_requested = True
        
        result = manager.show_notification("Title", "Message")
        
        assert result == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_is_running_property(self):
        manager = TrayIconManager()
        assert manager.is_running == False
        
        manager._is_running = True
        assert manager.is_running == True
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_is_available_property(self):
        manager = TrayIconManager()
        assert manager.is_available == True
    
    @patch('tray.PYSTRAY_AVAILABLE', False)
    def test_is_available_property_when_unavailable(self):
        manager = TrayIconManager()
        assert manager.is_available == False


class TestCreateTrayIcon:
    
    def test_create_tray_icon(self):
        def on_screenshot():
            pass
        
        def on_exit():
            pass
        
        def on_about():
            pass
        
        manager = create_tray_icon(
            on_screenshot=on_screenshot,
            on_exit=on_exit,
            on_about=on_about
        )
        
        assert isinstance(manager, TrayIconManager)
        assert manager.on_screenshot == on_screenshot
        assert manager.on_exit == on_exit
        assert manager.on_about == on_about
    
    def test_create_tray_icon_without_callbacks(self):
        manager = create_tray_icon()
        
        assert isinstance(manager, TrayIconManager)
        assert manager.on_screenshot is None
        assert manager.on_exit is None
        assert manager.on_about is None


class TestTrayIconScenarios:
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('pystray.Icon')
    def test_exception_handling_in_run_icon(self, mock_icon_class):
        mock_icon = MagicMock()
        mock_icon.run.side_effect = Exception("Test error")
        mock_icon_class.return_value = mock_icon
        
        manager = TrayIconManager()
        
        manager._run_icon()
        
        assert manager._is_running == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    def test_exception_handling_in_handle_screenshot(self):
        def on_screenshot():
            raise Exception("Callback error")
        
        manager = TrayIconManager(on_screenshot=on_screenshot)
        manager._stop_requested = False
        
        manager._handle_screenshot(Mock(), Mock())
        
        assert manager._stop_requested == False
    
    @patch('tray.PYSTRAY_AVAILABLE', True)
    @patch('pystray.MenuItem')
    def test_create_menu_without_callbacks(self, mock_menu_item):
        manager = TrayIconManager()
        
        menu = manager._create_menu()
        
        assert menu is not None
