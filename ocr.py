import logging
from typing import Optional, List, Dict, Any
from abc import ABC, abstractmethod
from PIL import Image, ImageEnhance, ImageFilter
import pytesseract
from config import Config
from exceptions import (
    OCREngineError,
    TesseractNotFoundError,
    RecognitionError,
    ImageProcessingError
)

logger = logging.getLogger(__name__)

class ImagePreprocessor:
    @staticmethod
    def preprocess(image: Image.Image) -> Image.Image:
        try:
            processed = image.copy()
            
            if processed.mode != 'RGB':
                processed = processed.convert('RGB')
                
            return processed
            
        except Exception as e:
            logger.warning(f"Image preprocessing failed: {e}")
            return image
            
    @staticmethod
    def enhance_contrast(image: Image.Image, factor: float = 1.5) -> Image.Image:
        try:
            enhancer = ImageEnhance.Contrast(image)
            return enhancer.enhance(factor)
        except Exception as e:
            logger.warning(f"Contrast enhancement failed: {e}")
            return image
            
    @staticmethod
    def enhance_sharpness(image: Image.Image, factor: float = 2.0) -> Image.Image:
        try:
            enhancer = ImageEnhance.Sharpness(image)
            return enhancer.enhance(factor)
        except Exception as e:
            logger.warning(f"Sharpness enhancement failed: {e}")
            return image
            
    @staticmethod
    def to_grayscale(image: Image.Image) -> Image.Image:
        try:
            return image.convert('L')
        except Exception as e:
            logger.warning(f"Grayscale conversion failed: {e}")
            return image
            
    @staticmethod
    def resize_if_needed(image: Image.Image, min_width: int = 300) -> Image.Image:
        try:
            width, height = image.size
            if width < min_width:
                scale = min_width / width
                new_width = int(width * scale)
                new_height = int(height * scale)
                return image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            return image
        except Exception as e:
            logger.warning(f"Resize failed: {e}")
            return image

class OCREngine(ABC):
    @abstractmethod
    def recognize(self, image: Image.Image) -> str:
        pass
    
    @abstractmethod
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        pass

class TesseractEngine(OCREngine):
    def __init__(self, preprocess: bool = True):
        self.preprocess = preprocess
        self._tesseract_cmd = Config.get_tesseract_cmd()
        self._languages = self._get_available_languages()
        
    def _get_available_languages(self) -> List[str]:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            langs = pytesseract.get_languages()
            logger.info(f"Available Tesseract languages: {langs}")
            return langs
        except Exception as e:
            logger.warning(f"Could not get Tesseract languages: {e}")
            return []
            
    def _check_tesseract_available(self) -> None:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
        except pytesseract.TesseractNotFoundError as e:
            logger.error(f"Tesseract not found at: {self._tesseract_cmd}")
            raise TesseractNotFoundError(
                f"Tesseract OCR 引擎未找到！\n\n"
                f"当前配置路径: {self._tesseract_cmd}\n\n"
                f"请确保已安装 Tesseract OCR。\n"
                f"下载地址：https://github.com/UB-Mannheim/tesseract/wiki\n\n"
                f"如需指定自定义路径，请修改 config.py 中的 TESSERACT_PATH。"
            ) from e
        except Exception as e:
            logger.error(f"Tesseract check failed: {e}")
            raise TesseractNotFoundError(
                f"Tesseract OCR 检查失败：{str(e)}\n\n"
                f"请确保已正确安装 Tesseract OCR。"
            ) from e
            
    def _get_language_string(self) -> str:
        preferred_order = ['chi_sim', 'chi_tra', 'eng']
        available = []
        
        for lang in preferred_order:
            if lang in self._languages:
                available.append(lang)
                
        if not available:
            if self._languages:
                logger.warning(f"Using first available language: {self._languages[0]}")
                return self._languages[0]
            else:
                logger.warning("No languages found, using default 'eng'")
                return 'eng'
                
        lang_str = '+'.join(available)
        logger.info(f"Using languages: {lang_str}")
        return lang_str
        
    def _get_tesseract_config(self, for_data: bool = False) -> str:
        config_parts = []
        
        config_parts.append('--psm 6')
        
        config_parts.append('--oem 3')
        
        config_str = ' '.join(config_parts)
        logger.debug(f"Tesseract config: {config_str}")
        
        return config_str
        
    def _preprocess_image(self, image: Image.Image) -> Image.Image:
        if not self.preprocess:
            return image
            
        try:
            processed = ImagePreprocessor.preprocess(image)
            processed = ImagePreprocessor.resize_if_needed(processed)
            return processed
        except Exception as e:
            logger.warning(f"Image preprocessing error: {e}")
            return image
            
    def recognize(self, image: Image.Image) -> str:
        self._check_tesseract_available()
        
        try:
            processed_image = self._preprocess_image(image)
            lang = self._get_language_string()
            config = self._get_tesseract_config()
            
            logger.info(f"Starting OCR recognition (lang={lang})...")
            
            text = pytesseract.image_to_string(
                processed_image,
                lang=lang,
                config=config
            )
            
            text = text.strip()
            logger.info(f"OCR recognition completed, text length: {len(text)}")
            
            return text
            
        except pytesseract.TesseractNotFoundError as e:
            logger.error("Tesseract executable not found during recognition")
            raise TesseractNotFoundError(
                "Tesseract 可执行文件未找到！\n"
                "请确保已正确安装 Tesseract OCR 并配置路径。"
            ) from e
            
        except Exception as e:
            logger.error(f"OCR recognition failed: {e}", exc_info=True)
            raise RecognitionError(
                f"文字识别失败：{str(e)}\n\n"
                f"请确保截图清晰，文字对比度高。"
            ) from e
            
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        self._check_tesseract_available()
        
        try:
            processed_image = self._preprocess_image(image)
            lang = self._get_language_string()
            config = self._get_tesseract_config(for_data=True)
            
            logger.info(f"Starting OCR recognition with details (lang={lang})...")
            
            data = pytesseract.image_to_data(
                processed_image,
                lang=lang,
                config=config,
                output_type=pytesseract.Output.DICT
            )
            
            raw_text = pytesseract.image_to_string(
                processed_image,
                lang=lang,
                config=config
            ).strip()
            
            boxes = self._extract_text_boxes(data)
            formatted_text = self._format_text_with_layout(boxes)
            
            logger.info(f"OCR with details completed, text length: {len(formatted_text)}")
            
            return {
                "text": formatted_text if formatted_text else raw_text,
                "raw_text": raw_text,
                "boxes": boxes,
                "engine": "tesseract",
                "language": lang
            }
            
        except pytesseract.TesseractNotFoundError as e:
            logger.error("Tesseract executable not found during detailed recognition")
            raise TesseractNotFoundError(
                "Tesseract 可执行文件未找到！\n"
                "请确保已正确安装 Tesseract OCR。"
            ) from e
            
        except Exception as e:
            logger.error(f"OCR recognition with details failed: {e}", exc_info=True)
            raise RecognitionError(
                f"文字识别失败：{str(e)}"
            ) from e
            
    def _extract_text_boxes(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        boxes = []
        
        if not data or 'text' not in data:
            return boxes
            
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            text = data['text'][i] if i < len(data['text']) else ""
            if text and text.strip():
                try:
                    box = {
                        "text": text,
                        "left": int(data.get('left', [0])[i]) if i < len(data.get('left', [])) else 0,
                        "top": int(data.get('top', [0])[i]) if i < len(data.get('top', [])) else 0,
                        "width": int(data.get('width', [0])[i]) if i < len(data.get('width', [])) else 0,
                        "height": int(data.get('height', [0])[i]) if i < len(data.get('height', [])) else 0,
                        "conf": float(data.get('conf', [-1])[i]) if i < len(data.get('conf', [])) else -1.0,
                        "line_num": int(data.get('line_num', [0])[i]) if i < len(data.get('line_num', [])) else 0,
                        "word_num": int(data.get('word_num', [0])[i]) if i < len(data.get('word_num', [])) else 0,
                        "block_num": int(data.get('block_num', [0])[i]) if i < len(data.get('block_num', [])) else 0,
                        "par_num": int(data.get('par_num', [0])[i]) if i < len(data.get('par_num', [])) else 0
                    }
                    boxes.append(box)
                except (IndexError, ValueError, TypeError) as e:
                    logger.warning(f"Error extracting box {i}: {e}")
                    continue
                    
        return boxes
        
    def _format_text_with_layout(self, boxes: List[Dict[str, Any]]) -> str:
        if not boxes:
            return ""
            
        lines: Dict[int, List[Dict[str, Any]]] = {}
        
        for box in boxes:
            line_key = box.get("line_num", 0)
            if line_key not in lines:
                lines[line_key] = []
            lines[line_key].append(box)
            
        if not lines:
            return " ".join([b["text"] for b in boxes])
            
        formatted_lines = []
        
        for line_num in sorted(lines.keys()):
            line_boxes = sorted(lines[line_num], key=lambda x: x.get("left", 0))
            line_text = []
            last_right = 0
            
            for box in line_boxes:
                left = box.get("left", 0)
                width = box.get("width", 0)
                
                if last_right > 0 and left - last_right > 15:
                    line_text.append("    ")
                    
                line_text.append(box["text"])
                last_right = left + width
                
            formatted_lines.append("".join(line_text))
            
        return "\n".join(formatted_lines)

class OCREngineFactory:
    _engines: Dict[str, type] = {
        "tesseract": TesseractEngine
    }
    
    @classmethod
    def register_engine(cls, name: str, engine_class: type) -> None:
        if not issubclass(engine_class, OCREngine):
            raise ValueError(f"Engine class must inherit from OCREngine")
            
        cls._engines[name] = engine_class
        logger.info(f"Registered OCR engine: {name}")
        
    @classmethod
    def create(cls, engine_name: str = "tesseract", **kwargs) -> OCREngine:
        if engine_name not in cls._engines:
            available = list(cls._engines.keys())
            raise ValueError(
                f"Unknown OCR engine: {engine_name}. "
                f"Available engines: {available}"
            )
            
        engine_class = cls._engines[engine_name]
        return engine_class(**kwargs)
        
    @classmethod
    def get_available_engines(cls) -> List[str]:
        return list(cls._engines.keys())

def recognize_image(
    image: Image.Image,
    engine: str = "tesseract",
    with_details: bool = True,
    preprocess: bool = True
) -> Optional[str]:
    try:
        ocr_engine = OCREngineFactory.create(engine, preprocess=preprocess)
        
        if with_details:
            result = ocr_engine.recognize_with_details(image)
            return result.get("text", "")
        else:
            return ocr_engine.recognize(image)
            
    except TesseractNotFoundError:
        raise
    except RecognitionError:
        raise
    except Exception as e:
        logger.error(f"OCR recognition error: {e}", exc_info=True)
        raise OCREngineError(f"OCR 识别失败：{str(e)}") from e

def register_custom_engine(name: str, engine_class: type) -> None:
    OCREngineFactory.register_engine(name, engine_class)
