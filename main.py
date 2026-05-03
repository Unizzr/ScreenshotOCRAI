import sys
import os
import threading
import logging
import queue
from typing import Optional, Callable, Any
import tkinter as tk
from tkinter import messagebox

from config import Config
from logger_config import setup_logger
from exceptions import (
    ScreenshotError, 
    OCREngineError, 
    TesseractNotFoundError,
    RecognitionError,
    get_error_message
)
from screenshot import take_screenshot
from ocr import recognize_image, OCREngineFactory
from result_window import ResultWindow, LoadingWindow
from hotkey import HotkeyManager
from tray import create_tray_icon, TrayIcon

logger = setup_logger(
    name="screenshot_ocr",
    level=logging.INFO
)

class UITask:
    def __init__(self, func: Callable, *args, **kwargs):
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self.result = None
        self.exception = None
        self._done = threading.Event()
        
    def execute(self):
        try:
            self.result = self.func(*self.args, **self.kwargs)
        except Exception as e:
            self.exception = e
            logger.error(f"UI task execution error: {e}")
        finally:
            self._done.set()
            
    def wait(self, timeout: float = None):
        self._done.wait(timeout)
        if self.exception:
            raise self.exception
        return self.result

class ScreenshotOCRApp:
    def __init__(self):
        self.hotkey_manager: Optional[HotkeyManager] = None
        self.tray_icon: Optional[TrayIcon] = None
        self._is_running: bool = False
        self._is_busy: bool = False
        self._lock: threading.Lock = threading.Lock()
        
        self.root: Optional[tk.Tk] = None
        self._ui_queue: queue.Queue = queue.Queue()
        self._check_interval: int = 100
        
    def _init_tk_root(self):
        if self.root is None:
            logger.info("Initializing tkinter root...")
            self.root = tk.Tk()
            self.root.withdraw()
            self.root.title(Config.APP_NAME)
            
            self._process_ui_queue()
            
            logger.info("tkinter root initialized")
            
    def _process_ui_queue(self):
        try:
            while True:
                task = self._ui_queue.get_nowait()
                if task is None:
                    continue
                    
                if isinstance(task, UITask):
                    task.execute()
                else:
                    logger.warning(f"Unknown task type in queue: {type(task)}")
                    
        except queue.Empty:
            pass
            
        if self.root and self._is_running:
            self.root.after(self._check_interval, self._process_ui_queue)
            
    def _run_on_main_thread(self, func: Callable, *args, **kwargs) -> Any:
        if self.root is None:
            raise RuntimeError("Tkinter root not initialized")
            
        if threading.current_thread() is threading.main_thread():
            return func(*args, **kwargs)
            
        task = UITask(func, *args, **kwargs)
        self._ui_queue.put(task)
        
        return task.wait(timeout=30)
        
    def _show_info_safe(self, message: str, title: str = "提示"):
        def _show():
            messagebox.showinfo(title, message)
            
        self._run_on_main_thread(_show)
        
    def _show_error_safe(self, message: str, title: str = "错误"):
        def _show():
            messagebox.showerror(title, message)
            
        self._run_on_main_thread(_show)
        
    def _show_warning_safe(self, message: str, title: str = "警告"):
        def _show():
            messagebox.showwarning(title, message)
            
        self._run_on_main_thread(_show)
        
    def _show_result_window(self, text: str):
        def _show():
            window = ResultWindow(text=text, parent=self.root)
            window.show()
            
        self._run_on_main_thread(_show)
        
    def start(self) -> None:
        logger.info(f"Starting {Config.APP_NAME} v{Config.VERSION}")
        
        self._init_tk_root()
        
        self._check_dependencies()
        
        self._check_tesseract_available()
        
        self._setup_hotkey()
        
        self._setup_tray()
        
        self._is_running = True
        
        self._show_info_safe(
            f"{Config.APP_NAME} 已启动！\n\n"
            f"快捷键: {Config.HOTKEY}\n"
            f"图标已添加到系统托盘",
            "启动成功"
        )
        
        logger.info("Application is running in background")
        
        try:
            if self.root:
                self.root.mainloop()
        except KeyboardInterrupt:
            logger.info("Received KeyboardInterrupt")
            self.stop()
            
    def stop(self) -> None:
        logger.info("Stopping application...")
        self._is_running = False
        
        if self.hotkey_manager:
            try:
                self.hotkey_manager.stop()
            except Exception as e:
                logger.error(f"Error stopping hotkey manager: {e}")
            
        if self.tray_icon:
            try:
                self.tray_icon.stop()
            except Exception as e:
                logger.error(f"Error stopping tray icon: {e}")
            
        if self.root:
            try:
                self.root.quit()
                self.root.destroy()
            except Exception as e:
                logger.error(f"Error destroying root window: {e}")
                
        logger.info("Application stopped")
        sys.exit(0)
        
    def _check_dependencies(self) -> None:
        missing = []
        
        try:
            from PIL import Image
            logger.info("PIL: OK")
        except ImportError as e:
            logger.error(f"PIL not found: {e}")
            missing.append("Pillow")
            
        try:
            import pytesseract
            logger.info("pytesseract: OK")
        except ImportError as e:
            logger.error(f"pytesseract not found: {e}")
            missing.append("pytesseract")
            
        try:
            from pynput import keyboard
            logger.info("pynput: OK")
        except ImportError as e:
            logger.error(f"pynput not found: {e}")
            missing.append("pynput")
            
        if missing:
            error_msg = (
                "缺少以下依赖包：\n"
                f"{', '.join(missing)}\n\n"
                "请运行以下命令安装：\n"
                f"pip install {' '.join(missing)}"
            )
            self._show_error_safe(error_msg, "依赖缺失")
            sys.exit(1)
            
    def _check_tesseract_available(self) -> bool:
        try:
            import pytesseract
            from config import Config
            
            tesseract_cmd = Config.get_tesseract_cmd()
            logger.info(f"Checking Tesseract at: {tesseract_cmd}")
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            
            try:
                version = pytesseract.get_tesseract_version()
                logger.info(f"Tesseract version: {version}")
            except Exception as e:
                logger.warning(f"Could not get Tesseract version: {e}")
                
            try:
                langs = pytesseract.get_languages()
                logger.info(f"Available languages: {langs}")
                
                has_chinese = 'chi_sim' in langs or 'chi_tra' in langs
                has_english = 'eng' in langs
                
                if not has_english:
                    logger.warning("English language pack not found")
                    
                if not has_chinese:
                    logger.warning("Chinese language pack not found")
                    self._show_warning_safe(
                        "检测到未安装中文语言包！\n\n"
                        "Tesseract 需要中文语言包才能识别中文。\n\n"
                        "解决方法：\n"
                        "1. 重新安装 Tesseract，勾选中文语言包\n"
                        "2. 或下载 chi_sim.traineddata 放到 tessdata 目录\n\n"
                        "下载地址：https://github.com/tesseract-ocr/tessdata",
                        "语言包警告"
                    )
                    
            except Exception as e:
                logger.warning(f"Could not get languages: {e}")
                
            return True
            
        except Exception as e:
            logger.error(f"Tesseract check failed: {e}")
            self._show_error_safe(
                "Tesseract OCR 引擎未找到！\n\n"
                "请确保已安装 Tesseract OCR。\n\n"
                "下载地址：https://github.com/UB-Mannheim/tesseract/wiki\n\n"
                "安装时请勾选中文语言包，或手动下载 chi_sim.traineddata\n"
                "放到 Tesseract 的 tessdata 目录下。",
                "OCR 引擎缺失"
            )
            return False
            
    def _setup_hotkey(self) -> None:
        try:
            self.hotkey_manager = HotkeyManager()
            self.hotkey_manager.register(Config.HOTKEY, self._on_hotkey_trigger)
            self.hotkey_manager.start()
            logger.info(f"Hotkey registered: {Config.HOTKEY}")
        except Exception as e:
            logger.error(f"Failed to setup hotkey: {e}")
            self._show_warning_safe(
                f"快捷键注册失败：{str(e)}\n\n"
                f"快捷键 {Config.HOTKEY} 可能被其他程序占用。\n"
                f"请尝试修改配置文件 config.py 中的 HOTKEY 设置，\n"
                f"或通过系统托盘菜单使用截图功能。",
                "快捷键注册失败"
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
                self._show_info_safe(
                    "提示：未安装 pystray，系统托盘功能将不可用。\n\n"
                    "如需系统托盘功能，请运行：\n"
                    "pip install pystray",
                    "提示"
                )
                
        except Exception as e:
            logger.error(f"Failed to setup tray icon: {e}")
            
    def _on_hotkey_trigger(self) -> None:
        logger.info("Hotkey triggered")
        self._execute_screenshot_ocr()
        
    def _on_tray_screenshot(self) -> None:
        logger.info("Tray menu screenshot triggered")
        self._execute_screenshot_ocr()
        
    def _show_about(self) -> None:
        self._show_info_safe(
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
                if self.tray_icon and self.tray_icon.is_running:
                    try:
                        self.tray_icon.show_notification(
                            "正在处理中",
                            "请等待当前操作完成"
                        )
                    except Exception:
                        pass
                return
                
            self._is_busy = True
            
        thread = threading.Thread(target=self._screenshot_ocr_task, daemon=True)
        thread.start()
        
    def _screenshot_ocr_task(self) -> None:
        screenshot = None
        
        try:
            logger.info("Starting screenshot OCR task...")
            
            logger.info("Capturing screenshot...")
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
                    self._show_warning_safe(
                        "未能识别到任何文字。\n\n"
                        "可能的原因：\n"
                        "1. 截图区域不包含文字\n"
                        "2. 文字太小或模糊\n"
                        "3. 背景过于复杂\n\n"
                        "建议：确保截图区域包含清晰的文字。",
                        "识别结果"
                    )
                    return
                    
                logger.info(f"OCR completed, text length: {len(text)}")
                
                self._show_result_window(text)
                
            except TesseractNotFoundError as e:
                logger.error(f"Tesseract not found: {e}")
                self._show_error_safe(
                    "Tesseract OCR 引擎未找到！\n\n"
                    "请确保已安装 Tesseract OCR 并添加中文语言包。\n\n"
                    "下载地址：https://github.com/UB-Mannheim/tesseract/wiki\n\n"
                    "安装时请勾选中文语言包，或手动下载 chi_sim.traineddata\n"
                    "放到 Tesseract 的 tessdata 目录下。",
                    "OCR 引擎缺失"
                )
                
            except RecognitionError as e:
                logger.error(f"Recognition error: {e}")
                self._show_error_safe(
                    f"文字识别失败：\n{str(e)}\n\n"
                    f"请确保截图清晰，文字对比度高。",
                    "识别失败"
                )
                
            except OCREngineError as e:
                logger.error(f"OCR error: {e}")
                self._show_error_safe(get_error_message(e), "OCR 错误")
                
        except ScreenshotError as e:
            logger.error(f"Screenshot error: {e}")
            self._show_error_safe(get_error_message(e), "截图失败")
            
        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
            self._show_error_safe(
                f"发生未知错误：\n{str(e)}\n\n"
                f"请查看日志获取更多信息。",
                "错误"
            )
            
        finally:
            try:
                if screenshot:
                    screenshot.close()
            except Exception:
                pass
                
            with self._lock:
                self._is_busy = False

def main():
    app = ScreenshotOCRApp()
    
    try:
        app.start()
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "致命错误",
                f"程序发生严重错误：\n{str(e)}\n\n"
                f"请检查日志文件获取更多信息。"
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)

if __name__ == "__main__":
    main()
