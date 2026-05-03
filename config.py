import os
from typing import Optional, List

class Config:
    APP_NAME = "Screenshot OCR Tool"
    VERSION = "2.0.0"
    
    TESSERACT_PATH = r"D:\Tesseract-OCR\tesseract.exe"
    
    HOTKEY = "<ctrl>+<shift>+a"
    
    SCREENSHOT_COLOR = "#00ff00"
    SCREENSHOT_BG = "black"
    SCREENSHOT_ALPHA = 0.3
    
    RESULT_WINDOW_SIZE = "600x500"
    RESULT_FONT = ("Microsoft YaHei", 11)
    
    ANNOTATION_COLORS: List[str] = [
        "#ff0000",
        "#00ff00",
        "#0000ff",
        "#ffff00",
        "#ff00ff",
        "#00ffff"
    ]
    DEFAULT_ANNOTATION_COLOR = "#ff0000"
    DEFAULT_LINE_WIDTH = 3
    DEFAULT_TEXT_SIZE = 16
    DEFAULT_MOSAIC_BLOCK = 10
    
    TOOLBAR_BG = "#2d2d2d"
    TOOLBAR_BTN_BG = "#3d3d3d"
    TOOLBAR_BTN_ACTIVE = "#555555"
    TOOLBAR_ACCENT = "#0078d4"
    
    HISTORY_MAX_SIZE = 50
    
    MIN_SELECTION_SIZE = 20
    
    OCR_ENABLE_PREPROCESS = True
    OCR_ENHANCE_CONTRAST = 1.8
    OCR_ENHANCE_SHARPNESS = 2.5
    OCR_MIN_SCALE = 600
    OCR_MAX_SCALE = 3000
    
    @classmethod
    def set_tesseract_path(cls, path: str) -> None:
        if os.path.exists(path):
            cls.TESSERACT_PATH = path
        else:
            raise FileNotFoundError(f"Tesseract executable not found at: {path}")
    
    @classmethod
    def get_tesseract_cmd(cls) -> str:
        if cls.TESSERACT_PATH:
            return cls.TESSERACT_PATH
        
        common_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
        ]
        
        for path in common_paths:
            if os.path.exists(path):
                return path
        
        return "tesseract"
