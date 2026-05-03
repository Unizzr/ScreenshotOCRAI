class ScreenshotOCRError(Exception):
    pass

class ScreenshotError(ScreenshotOCRError):
    pass

class OCREngineError(ScreenshotOCRError):
    pass

class TesseractNotFoundError(OCREngineError):
    pass

class RecognitionError(OCREngineError):
    pass

class HotkeyError(ScreenshotOCRError):
    pass

class ConfigError(ScreenshotOCRError):
    pass

class ImageProcessingError(ScreenshotOCRError):
    pass

def get_error_message(error: Exception) -> str:
    error_messages = {
        TesseractNotFoundError: "Tesseract OCR 引擎未找到，请确保已正确安装并配置路径。",
        RecognitionError: "文字识别失败，请检查图片质量并重试。",
        ScreenshotError: "截图失败，请检查屏幕权限并重试。",
        HotkeyError: "快捷键注册失败，可能被其他程序占用。",
        ImageProcessingError: "图片处理失败，请检查图片格式。",
        ConfigError: "配置错误，请检查配置文件。",
    }
    
    for error_type, message in error_messages.items():
        if isinstance(error, error_type):
            return f"{message}\n\n详细信息: {str(error)}"
            
    return f"发生未知错误：\n{str(error)}"

def format_error_for_display(error: Exception, include_traceback: bool = False) -> str:
    message = get_error_message(error)
    
    if include_traceback:
        import traceback
        tb = traceback.format_exc()
        message += f"\n\n--- 调试信息 ---\n{tb}"
        
    return message
