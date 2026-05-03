import os
from typing import Optional

class Config:
    APP_NAME = "Screenshot OCR Tool"
    VERSION = "1.0.0"
    
    TESSERACT_PATH = r"D:\Tesseract-OCR\tesseract.exe"
    
    HOTKEY = "<ctrl>+<shift>+a"
    
    SCREENSHOT_COLOR = "#00ff00"
    SCREENSHOT_BG = "black"
    SCREENSHOT_ALPHA = 0.3
    
    RESULT_WINDOW_SIZE = "600x500"
    RESULT_FONT = ("Microsoft YaHei", 11)
    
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
