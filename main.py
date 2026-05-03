import sys
import os
import threading
import logging
from typing import Optional

from config import Config
from logger_config import setup_logger
from exceptions import (
    ScreenshotError, 
    OCREngineError, 
    TesseractNotFoundError,
    get_error_message,
    format_error_for_display
)
from screenshot import take_screenshot
from ocr import recognize_image, OCREngineFactory
from result_window import show_result, show_error, show_info, LoadingWindow
from hotkey import HotkeyManager
from tray import create_tray_icon, TrayIcon

logger = setup_logger(
    name="screenshot_ocr",
    level=logging.INFO
)

class ScreenshotOCRApp:
    def __init__(self):
        self.hotkey_manager: Optional[HotkeyManager] = None
        self.tray_icon: Optional[TrayIcon] = None
        self._is_running: bool = False
        self._is_busy: bool = False
        self._lock: threading.Lock = threading.Lock()
        
    def start(self) -> None:
        logger.info(f"Starting {Config.APP_NAME} v{Config.VERSION}")
        
        self._check_dependencies()
        
        self._setup_hotkey()
        
        self._setup_tray()
        
        self._is_running = True
        
        show_info(
            f"{Config.APP_NAME} 已启动！\n\n"
            f"快捷键: {Config.HOTKEY}\n"
            f"图标已添加到系统托盘",
            "启动成功"
        )
        
        logger.info("Application is running in background")
        
        try:
            while self._is_running:
                import time
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received KeyboardInterrupt")
            self.stop()
            
    def stop(self) -> None:
        logger.info("Stopping application...")
        self._is_running = False
        
        if self.hotkey_manager:
            self.hotkey_manager.stop()
            
        if self.tray_icon:
            self.tray_icon.stop()
            
        logger.info("Application stopped")
        sys.exit(0)
        
    def _check_dependencies(self) -> None:
        try:
            from PIL import Image
            logger.info("PIL: OK")
        except ImportError as e:
            logger.error(f"PIL not found: {e}")
            show_error(
                "缺少依赖: Pillow\n"
                "请运行: pip install Pillow",
                "依赖缺失"
            )
            sys.exit(1)
            
        try:
            import pytesseract
            logger.info("pytesseract: OK")
        except ImportError as e:
            logger.error(f"pytesseract not found: {e}")
            show_error(
                "缺少依赖: pytesseract\n"
                "请运行: pip install pytesseract",
                "依赖缺失"
            )
            sys.exit(1)
            
        try:
            from pynput import keyboard
            logger.info("pynput: OK")
        except ImportError as e:
            logger.error(f"pynput not found: {e}")
            show_error(
                "缺少依赖: pynput\n"
                "请运行: pip install pynput",
                "依赖缺失"
            )
            sys.exit(1)
            
    def _setup_hotkey(self) -> None:
        try:
            self.hotkey_manager = HotkeyManager()
            self.hotkey_manager.register(Config.HOTKEY, self._on_hotkey_trigger)
            self.hotkey_manager.start()
            logger.info(f"Hotkey registered: {Config.HOTKEY}")
        except Exception as e:
            logger.error(f"Failed to setup hotkey: {e}")
            show_error(
                f"快捷键注册失败：{str(e)}\n"
                f"请尝试修改配置文件中的快捷键设置。",
                "错误"
            )
            
    def _setup_tray(self) -> None:
        try:
            self.tray_icon = create_tray_icon(
                on_screenshot=self._on_tray_screenshot,
                on_exit=self.stop,
                on_show_about=self._show_about
            )
            
            if self.tray_icon.is_available:
                self.tray_icon.start()
                logger.info("Tray icon started")
            else:
                logger.warning("Tray icon not available (pystray not installed)")
                
        except Exception as e:
            logger.error(f"Failed to setup tray icon: {e}")
            
    def _on_hotkey_trigger(self) -> None:
        logger.info("Hotkey triggered")
        self._execute_screenshot_ocr()
        
    def _on_tray_screenshot(self) -> None:
        logger.info("Tray menu screenshot triggered")
        self._execute_screenshot_ocr()
        
    def _show_about(self) -> None:
        show_info(
            f"{Config.APP_NAME}\n"
            f"版本: {Config.VERSION}\n\n"
            f"一个轻量级的桌面截图OCR工具\n\n"
            f"快捷键: {Config.HOTKEY}\n"
            f"OCR引擎: Tesseract\n\n"
            f"支持中英文混合识别\n"
            f"支持多行文本排版还原",
            "关于"
        )
        
    def _execute_screenshot_ocr(self) -> None:
        with self._lock:
            if self._is_busy:
                logger.warning("Operation already in progress")
                if self.tray_icon:
                    self.tray_icon.show_notification(
                        "正在处理中",
                        "请等待当前操作完成"
                    )
                return
                
            self._is_busy = True
            
        thread = threading.Thread(target=self._screenshot_ocr_task, daemon=True)
        thread.start()
        
    def _screenshot_ocr_task(self) -> None:
        try:
            logger.info("Starting screenshot OCR task...")
            
            screenshot = take_screenshot()
            
            if screenshot is None:
                logger.info("Screenshot cancelled by user")
                return
                
            logger.info(f"Screenshot captured: {screenshot.size}")
            
            try:
                logger.info("Starting OCR recognition...")
                
                text = recognize_image(screenshot, with_details=True)
                
                if text is None or not text.strip():
                    logger.warning("No text recognized")
                    show_error(
                        "未能识别到任何文字。\n"
                        "请确保截图区域包含清晰的文字。",
                        "识别结果"
                    )
                    return
                    
                logger.info(f"OCR completed, text length: {len(text)}")
                
                show_result(text)
                
            except TesseractNotFoundError as e:
                logger.error(f"Tesseract not found: {e}")
                show_error(
                    "Tesseract OCR 引擎未找到！\n\n"
                    "请确保已安装 Tesseract OCR 并添加中文语言包。\n"
                    "下载地址：https://github.com/UB-Mannheim/tesseract/wiki\n\n"
                    "安装时请勾选中文语言包，或手动下载 chi_sim.traineddata\n"
                    "放到 Tesseract 的 tessdata 目录下。",
                    "OCR 引擎缺失"
                )
                
            except OCREngineError as e:
                logger.error(f"OCR error: {e}")
                show_error(get_error_message(e), "识别失败")
                
        except ScreenshotError as e:
            logger.error(f"Screenshot error: {e}")
            show_error(get_error_message(e), "截图失败")
            
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            show_error(format_error_for_display(e), "错误")
            
        finally:
            with self._lock:
                self._is_busy = False

def main():
    app = ScreenshotOCRApp()
    
    try:
        app.start()
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        show_error(
            f"程序发生严重错误：\n{str(e)}\n\n"
            f"请检查日志文件获取更多信息。",
            "致命错误"
        )
        sys.exit(1)

if __name__ == "__main__":
    main()
