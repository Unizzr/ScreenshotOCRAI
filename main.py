import sys
import os
import threading
import logging
import queue
from typing import Optional, Callable, Any, Dict, List
from dataclasses import dataclass, field
from enum import Enum
import tkinter as tk
from tkinter import messagebox
import time

from config import Config
from logger_config import setup_logger
from exceptions import (
    ScreenshotOCRError,
    ScreenshotError, 
    OCREngineError, 
    TesseractNotFoundError,
    RecognitionError,
    get_error_message
)
from screenshot import ScreenshotTool
from ocr import OCREngineFactory, TesseractEngine, FastOCREngine
from result_window import ResultWindowManager
from hotkey import HotkeyManager
from tray import TrayIconManager

logger = setup_logger(
    name="screenshot_ocr",
    level=logging.INFO
)

class TaskType(Enum):
    SCREENSHOT = "screenshot"
    SHOW_RESULT = "show_result"
    SHOW_ERROR = "show_error"
    SHOW_WARNING = "show_warning"
    SHOW_INFO = "show_info"
    EXIT = "exit"
    CHECK_TESSERACT = "check_tesseract"
    CANCEL_CURRENT = "cancel_current"

@dataclass
class UITask:
    task_type: TaskType
    data: Dict[str, Any] = None
    callback: Callable = None
    
    def __post_init__(self):
        if self.data is None:
            self.data = {}

class AppState:
    def __init__(self):
        self._is_screenshot_active = False
        self._is_ocr_active = False
        self._is_running = False
        self._lock = threading.Lock()
        self._tesseract_available = False
        self._tesseract_languages: List[str] = []
        self._cancel_requested = False
        self._current_ocr_thread: Optional[threading.Thread] = None
        
    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._is_screenshot_active or self._is_ocr_active
    
    @property
    def is_screenshot_active(self) -> bool:
        with self._lock:
            return self._is_screenshot_active
            
    @is_screenshot_active.setter
    def is_screenshot_active(self, value: bool):
        with self._lock:
            self._is_screenshot_active = value
            
    @property
    def is_ocr_active(self) -> bool:
        with self._lock:
            return self._is_ocr_active
            
    @is_ocr_active.setter
    def is_ocr_active(self, value: bool):
        with self._lock:
            self._is_ocr_active = value
            
    @property
    def cancel_requested(self) -> bool:
        with self._lock:
            return self._cancel_requested
            
    def request_cancel(self):
        with self._lock:
            self._cancel_requested = True
            
    def reset_cancel(self):
        with self._lock:
            self._cancel_requested = False
            
    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._is_running
            
    @is_running.setter
    def is_running(self, value: bool):
        with self._lock:
            self._is_running = value
            
    @property
    def tesseract_available(self) -> bool:
        with self._lock:
            return self._tesseract_available
            
    @tesseract_available.setter
    def tesseract_available(self, value: bool):
        with self._lock:
            self._tesseract_available = value
            
    @property
    def tesseract_languages(self) -> List[str]:
        with self._lock:
            return self._tesseract_languages.copy()
            
    def set_tesseract_languages(self, langs: List[str]):
        with self._lock:
            self._tesseract_languages = list(langs)

class ScreenshotOCRApp:
    def __init__(self):
        self.state = AppState()
        
        self.root: Optional[tk.Tk] = None
        self._ui_queue: queue.Queue = queue.Queue()
        self._check_interval: int = 50
        
        self.hotkey_manager: Optional[HotkeyManager] = None
        self.tray_manager: Optional[TrayIconManager] = None
        self.result_manager: Optional[ResultWindowManager] = None
        
    def _init_tk_root(self):
        if self.root is not None:
            return
            
        logger.info("Initializing tkinter root in main thread...")
        
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(Config.APP_NAME)
        
        self.root.protocol("WM_DELETE_WINDOW", self._on_root_close)
        
        logger.info("tkinter root initialized")
        
    def _on_root_close(self):
        logger.info("Root window close requested")
        self._queue_exit()
        
    def _process_ui_queue(self):
        try:
            while True:
                task = self._ui_queue.get_nowait()
                
                if task is None:
                    continue
                    
                if isinstance(task, UITask):
                    self._execute_ui_task(task)
                else:
                    logger.warning(f"Unknown task type in queue: {type(task)}")
                    
        except queue.Empty:
            pass
            
        if self.root and self.state.is_running:
            self.root.after(self._check_interval, self._process_ui_queue)
            
    def _execute_ui_task(self, task: UITask):
        try:
            logger.debug(f"Executing UI task: {task.task_type}")
            
            if task.task_type == TaskType.SCREENSHOT:
                self._do_screenshot()
                
            elif task.task_type == TaskType.SHOW_RESULT:
                text = task.data.get("text", "")
                self._do_show_result(text)
                
            elif task.task_type == TaskType.SHOW_ERROR:
                message = task.data.get("message", "")
                title = task.data.get("title", "错误")
                messagebox.showerror(title, message)
                
            elif task.task_type == TaskType.SHOW_WARNING:
                message = task.data.get("message", "")
                title = task.data.get("title", "警告")
                messagebox.showwarning(title, message)
                
            elif task.task_type == TaskType.SHOW_INFO:
                message = task.data.get("message", "")
                title = task.data.get("title", "提示")
                messagebox.showinfo(title, message)
                
            elif task.task_type == TaskType.EXIT:
                self._do_exit()
                
            elif task.task_type == TaskType.CHECK_TESSERACT:
                self._do_check_tesseract()
                
            if task.callback:
                try:
                    task.callback()
                except Exception as e:
                    logger.error(f"Error in task callback: {e}")
                    
        except Exception as e:
            logger.error(f"Error executing UI task {task.task_type}: {e}", exc_info=True)
            
    def _queue_task(self, task: UITask):
        self._ui_queue.put(task)
        
    def _queue_screenshot(self):
        logger.info("Screenshot requested")
        self._queue_task(UITask(TaskType.SCREENSHOT))
        
    def _queue_result(self, text: str):
        self._queue_task(UITask(
            TaskType.SHOW_RESULT,
            {"text": text}
        ))
        
    def _queue_error(self, message: str, title: str = "错误"):
        self._queue_task(UITask(
            TaskType.SHOW_ERROR,
            {"message": message, "title": title}
        ))
        
    def _queue_warning(self, message: str, title: str = "警告"):
        self._queue_task(UITask(
            TaskType.SHOW_WARNING,
            {"message": message, "title": title}
        ))
        
    def _queue_info(self, message: str, title: str = "提示"):
        self._queue_task(UITask(
            TaskType.SHOW_INFO,
            {"message": message, "title": title}
        ))
        
    def _queue_exit(self):
        self._queue_task(UITask(TaskType.EXIT))
        
    def _queue_check_tesseract(self):
        self._queue_task(UITask(TaskType.CHECK_TESSERACT))
        
    def _do_screenshot(self):
        logger.info("Starting screenshot in main thread...")
        
        if self.state.is_screenshot_active:
            logger.info("Screenshot already active, skipping")
            return
            
        if self.state.is_ocr_active:
            logger.info("OCR is active, but allowing new screenshot request")
        
        self.state.is_screenshot_active = True
        self.state.reset_cancel()
        
        try:
            tool = ScreenshotTool(self.root)
            screenshot = tool.capture()
            
            if screenshot is None:
                logger.info("Screenshot cancelled by user")
                self.state.is_screenshot_active = False
                return
                
            logger.info(f"Screenshot captured: {screenshot.size}")
            self.state.is_screenshot_active = False
            self.state.is_ocr_active = True
            
            thread = threading.Thread(
                target=self._ocr_worker,
                args=(screenshot,),
                daemon=True
            )
            thread.start()
            
        except Exception as e:
            logger.error(f"Screenshot error: {e}", exc_info=True)
            self._queue_error(f"截图失败：\n{str(e)}", "截图错误")
            self.state.is_screenshot_active = False
            
    def _ocr_worker(self, screenshot):
        logger.info("Starting OCR in background thread...")
        start_time = time.time()
        
        try:
            if not self.state.tesseract_available:
                logger.warning("Tesseract not available, checking...")
                self._check_tesseract_worker()
                
                if not self.state.tesseract_available:
                    self._queue_error(
                        "Tesseract OCR 引擎未找到！\n\n"
                        "请确保已安装 Tesseract OCR 并添加中文语言包。\n"
                        "下载地址：https://github.com/UB-Mannheim/tesseract/wiki",
                        "OCR 引擎缺失"
                    )
                    self.state.is_ocr_active = False
                    return
                    
            try:
                engine = FastOCREngine(preprocess=True)
                text = engine.recognize(screenshot)
                
                if not text or not text.strip():
                    logger.warning("No text recognized")
                    self._queue_warning(
                        "未能识别到任何文字。\n\n"
                        "请确保截图区域包含清晰的文字。",
                        "识别结果"
                    )
                    self.state.is_ocr_active = False
                    return
                
                elapsed = time.time() - start_time
                logger.info(f"OCR completed in {elapsed:.2f}s, text length: {len(text)}")
                self._queue_result(text)
                
            except TesseractNotFoundError as e:
                logger.error(f"Tesseract not found: {e}")
                self._queue_error(str(e), "OCR 引擎缺失")
                
            except RecognitionError as e:
                logger.error(f"Recognition error: {e}")
                self._queue_error(str(e), "识别失败")
                
            except OCREngineError as e:
                logger.error(f"OCR engine error: {e}")
                self._queue_error(get_error_message(e), "OCR 错误")
                
            except Exception as e:
                logger.error(f"Unexpected OCR error: {e}", exc_info=True)
                self._queue_error(f"识别失败：\n{str(e)}", "错误")
                
        finally:
            try:
                screenshot.close()
            except Exception:
                pass
            self.state.is_ocr_active = False
            
    def _do_show_result(self, text: str):
        logger.info("Showing result window in main thread...")
        
        try:
            if self.result_manager is None:
                self.result_manager = ResultWindowManager(self.root)
                
            self.result_manager.show_result(text)
            
        except Exception as e:
            logger.error(f"Error showing result: {e}", exc_info=True)
            messagebox.showerror("错误", f"显示结果失败：\n{str(e)}")
            
    def _do_check_tesseract(self):
        logger.info("Checking Tesseract in main thread...")
        
        thread = threading.Thread(
            target=self._check_tesseract_worker,
            daemon=True
        )
        thread.start()
        
    def _check_tesseract_worker(self):
        try:
            import pytesseract
            
            tesseract_cmd = Config.get_tesseract_cmd()
            logger.info(f"Checking Tesseract at: {tesseract_cmd}")
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            
            try:
                version = pytesseract.get_tesseract_version()
                logger.info(f"Tesseract version: {version}")
                self.state.tesseract_available = True
            except Exception as e:
                logger.error(f"Could not get Tesseract version: {e}")
                self.state.tesseract_available = False
                
            try:
                langs = pytesseract.get_languages()
                logger.info(f"Available languages: {langs}")
                self.state.set_tesseract_languages(langs)
                
                has_chinese = 'chi_sim' in langs or 'chi_tra' in langs
                if not has_chinese:
                    logger.warning("Chinese language pack not found")
                    self._queue_warning(
                        "检测到未安装中文语言包！\n\n"
                        "Tesseract 需要中文语言包才能识别中文。\n\n"
                        "解决方法：\n"
                        "1. 重新安装 Tesseract，勾选中文语言包\n"
                        "2. 或下载 chi_sim.traineddata 放到 tessdata 目录",
                        "语言包警告"
                    )
                    
            except Exception as e:
                logger.warning(f"Could not get languages: {e}")
                
        except Exception as e:
            logger.error(f"Tesseract check failed: {e}")
            self.state.tesseract_available = False
            
    def _check_dependencies(self) -> bool:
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
            messagebox.showerror("依赖缺失", error_msg)
            return False
            
        return True
        
    def _setup_hotkey(self):
        try:
            self.hotkey_manager = HotkeyManager()
            self.hotkey_manager.register(Config.HOTKEY, self._on_hotkey_trigger)
            self.hotkey_manager.start()
            logger.info(f"Hotkey registered: {Config.HOTKEY}")
        except Exception as e:
            logger.error(f"Failed to setup hotkey: {e}")
            self._queue_warning(
                f"快捷键注册失败：{str(e)}\n\n"
                f"快捷键 {Config.HOTKEY} 可能被其他程序占用。\n"
                f"请尝试修改配置文件 config.py 中的 HOTKEY 设置，\n"
                f"或通过系统托盘菜单使用截图功能。",
                "快捷键注册失败"
            )
            
    def _setup_tray(self):
        try:
            self.tray_manager = TrayIconManager(
                on_screenshot=self._on_tray_screenshot,
                on_exit=self._on_tray_exit,
                on_about=self._on_tray_about
            )
            
            if self.tray_manager.is_available:
                self.tray_manager.start()
                logger.info("Tray icon started")
            else:
                logger.warning("Tray icon not available (pystray not installed)")
                self._queue_info(
                    "提示：未安装 pystray，系统托盘功能将不可用。\n\n"
                    "如需系统托盘功能，请运行：\n"
                    "pip install pystray",
                    "提示"
                )
                
        except Exception as e:
            logger.error(f"Failed to setup tray icon: {e}")
            
    def _on_hotkey_trigger(self):
        logger.info("Hotkey triggered from background thread")
        self._queue_screenshot()
        
    def _on_tray_screenshot(self):
        logger.info("Tray screenshot requested")
        self._queue_screenshot()
        
    def _on_tray_exit(self):
        logger.info("Tray exit requested")
        self._queue_exit()
        
    def _on_tray_about(self):
        logger.info("Tray about requested")
        self._queue_info(
            f"{Config.APP_NAME}\n"
            f"版本: {Config.VERSION}\n\n"
            f"一个轻量级的桌面截图OCR工具\n\n"
            f"快捷键: {Config.HOTKEY}\n"
            f"OCR引擎: Tesseract\n\n"
            f"支持中英文混合识别\n"
            f"支持多行文本排版还原",
            "关于"
        )
        
    def _do_exit(self):
        logger.info("Exiting application...")
        self.state.is_running = False
        
        if self.hotkey_manager:
            try:
                self.hotkey_manager.stop()
            except Exception as e:
                logger.error(f"Error stopping hotkey manager: {e}")
                
        if self.tray_manager:
            try:
                self.tray_manager.stop()
            except Exception as e:
                logger.error(f"Error stopping tray manager: {e}")
                
        if self.root:
            try:
                self.root.quit()
                self.root.destroy()
            except Exception as e:
                logger.error(f"Error destroying root window: {e}")
                
        logger.info("Application stopped")
        sys.exit(0)
        
    def start(self) -> None:
        logger.info(f"Starting {Config.APP_NAME} v{Config.VERSION}")
        
        if not self._check_dependencies():
            sys.exit(1)
            
        self._init_tk_root()
        
        self._queue_check_tesseract()
        
        self._setup_hotkey()
        
        self._setup_tray()
        
        self.state.is_running = True
        
        self._queue_info(
            f"{Config.APP_NAME} 已启动！\n\n"
            f"快捷键: {Config.HOTKEY}\n"
            f"图标已添加到系统托盘",
            "启动成功"
        )
        
        self.root.after(self._check_interval, self._process_ui_queue)
        
        logger.info("Entering main loop...")
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            logger.info("Received KeyboardInterrupt")
            self._do_exit()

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
                f"请检查日志获取更多信息。"
            )
            root.destroy()
        except Exception:
            pass
        sys.exit(1)

if __name__ == "__main__":
    main()
