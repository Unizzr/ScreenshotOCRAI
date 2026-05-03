import logging
from typing import Optional, Callable
from pynput import keyboard
from config import Config

logger = logging.getLogger(__name__)

class HotkeyManager:
    def __init__(self):
        self.listener: Optional[keyboard.GlobalHotKeys] = None
        self._callbacks: dict = {}
        self._is_running: bool = False
        
    def register(self, hotkey: str, callback: Callable) -> None:
        if not callable(callback):
            raise ValueError("Callback must be callable")
            
        self._callbacks[hotkey] = callback
        logger.info(f"Registered hotkey: {hotkey}")
        
    def unregister(self, hotkey: str) -> None:
        if hotkey in self._callbacks:
            del self._callbacks[hotkey]
            logger.info(f"Unregistered hotkey: {hotkey}")
            
    def start(self) -> None:
        if self._is_running:
            logger.warning("Hotkey listener already running")
            return
            
        if not self._callbacks:
            logger.warning("No hotkeys registered")
            return
            
        try:
            self.listener = keyboard.GlobalHotKeys(self._callbacks)
            self.listener.start()
            self._is_running = True
            logger.info("Hotkey listener started")
        except Exception as e:
            logger.error(f"Failed to start hotkey listener: {e}")
            raise
            
    def stop(self) -> None:
        if self.listener:
            try:
                self.listener.stop()
                self.listener = None
            except Exception as e:
                logger.error(f"Error stopping hotkey listener: {e}")
                
        self._is_running = False
        logger.info("Hotkey listener stopped")
        
    @property
    def is_running(self) -> bool:
        return self._is_running

class KeyboardMonitor:
    def __init__(self):
        self.listener: Optional[keyboard.Listener] = None
        self._on_press: Optional[Callable] = None
        self._on_release: Optional[Callable] = None
        self._is_running: bool = False
        
    def set_callbacks(
        self,
        on_press: Optional[Callable] = None,
        on_release: Optional[Callable] = None
    ) -> None:
        self._on_press = on_press
        self._on_release = on_release
        
    def start(self) -> None:
        if self._is_running:
            return
            
        try:
            self.listener = keyboard.Listener(
                on_press=self._on_press,
                on_release=self._on_release
            )
            self.listener.start()
            self._is_running = True
            logger.info("Keyboard monitor started")
        except Exception as e:
            logger.error(f"Failed to start keyboard monitor: {e}")
            raise
            
    def stop(self) -> None:
        if self.listener:
            try:
                self.listener.stop()
                self.listener = None
            except Exception as e:
                logger.error(f"Error stopping keyboard monitor: {e}")
                
        self._is_running = False
        logger.info("Keyboard monitor stopped")
        
    @property
    def is_running(self) -> bool:
        return self._is_running

def create_hotkey_manager(callback: Callable, hotkey: str = None) -> HotkeyManager:
    manager = HotkeyManager()
    key = hotkey or Config.HOTKEY
    manager.register(key, callback)
    return manager
