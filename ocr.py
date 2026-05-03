import logging
from typing import Optional, List, Dict, Any
from abc import ABC, abstractmethod
from PIL import Image
import pytesseract
from config import Config

logger = logging.getLogger(__name__)

class OCREngine(ABC):
    @abstractmethod
    def recognize(self, image: Image.Image) -> str:
        pass
    
    @abstractmethod
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        pass

class TesseractEngine(OCREngine):
    def __init__(self):
        self._setup_tesseract()
        
    def _setup_tesseract(self):
        tesseract_cmd = Config.get_tesseract_cmd()
        logger.info(f"Setting Tesseract path to: {tesseract_cmd}")
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        
    def _check_tesseract_available(self) -> bool:
        try:
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
            return True
        except Exception as e:
            logger.error(f"Tesseract not available: {e}")
            return False
            
    def _get_languages(self) -> str:
        return "chi_sim+eng"
        
    def recognize(self, image: Image.Image) -> str:
        if not self._check_tesseract_available():
            raise RuntimeError(
                "Tesseract OCR 引擎未找到！\n"
                "请确保已安装 Tesseract OCR 并添加到系统 PATH，\n"
                "或在配置中设置正确的 Tesseract 路径。\n\n"
                "下载地址：https://github.com/UB-Mannheim/tesseract/wiki"
            )
            
        try:
            logger.info("Starting OCR recognition...")
            
            text = pytesseract.image_to_string(
                image,
                lang=self._get_languages(),
                config="--psm 6"
            )
            
            text = text.strip()
            logger.info(f"OCR recognition completed, text length: {len(text)}")
            
            return text
            
        except pytesseract.TesseractNotFoundError:
            logger.error("Tesseract executable not found")
            raise RuntimeError(
                "Tesseract 可执行文件未找到！\n"
                "请确保已正确安装 Tesseract OCR。\n"
                "下载地址：https://github.com/UB-Mannheim/tesseract/wiki"
            )
        except Exception as e:
            logger.error(f"OCR recognition failed: {e}")
            raise RuntimeError(f"OCR 识别失败：\n{str(e)}")
            
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        if not self._check_tesseract_available():
            raise RuntimeError("Tesseract OCR 引擎未找到！")
            
        try:
            logger.info("Starting OCR recognition with details...")
            
            data = pytesseract.image_to_data(
                image,
                lang=self._get_languages(),
                config="--psm 6",
                output_type=pytesseract.Output.DICT
            )
            
            text = pytesseract.image_to_string(
                image,
                lang=self._get_languages(),
                config="--psm 6"
            ).strip()
            
            boxes = self._extract_text_boxes(data)
            formatted_text = self._format_text_with_layout(boxes)
            
            logger.info(f"OCR with details completed, text length: {len(formatted_text)}")
            
            return {
                "text": formatted_text,
                "raw_text": text,
                "boxes": boxes,
                "engine": "tesseract"
            }
            
        except Exception as e:
            logger.error(f"OCR recognition with details failed: {e}")
            raise RuntimeError(f"OCR 识别失败：\n{str(e)}")
            
    def _extract_text_boxes(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        boxes = []
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            text = data['text'][i]
            if text and text.strip():
                box = {
                    "text": text,
                    "left": int(data['left'][i]),
                    "top": int(data['top'][i]),
                    "width": int(data['width'][i]),
                    "height": int(data['height'][i]),
                    "conf": float(data['conf'][i]),
                    "line_num": int(data['line_num'][i]),
                    "word_num": int(data['word_num'][i])
                }
                boxes.append(box)
                
        return boxes
        
    def _format_text_with_layout(self, boxes: List[Dict[str, Any]]) -> str:
        if not boxes:
            return ""
            
        lines: Dict[int, List[Dict[str, Any]]] = {}
        for box in boxes:
            line_num = box["line_num"]
            if line_num not in lines:
                lines[line_num] = []
            lines[line_num].append(box)
            
        formatted_lines = []
        
        for line_num in sorted(lines.keys()):
            line_boxes = sorted(lines[line_num], key=lambda x: x["left"])
            line_text = []
            last_right = 0
            
            for box in line_boxes:
                if last_right > 0 and box["left"] - last_right > 20:
                    line_text.append("    ")
                line_text.append(box["text"])
                last_right = box["left"] + box["width"]
                
            formatted_lines.append("".join(line_text))
            
        return "\n".join(formatted_lines)

class OCREngineFactory:
    _engines: Dict[str, type] = {
        "tesseract": TesseractEngine
    }
    
    @classmethod
    def register_engine(cls, name: str, engine_class: type) -> None:
        cls._engines[name] = engine_class
        logger.info(f"Registered OCR engine: {name}")
        
    @classmethod
    def create(cls, engine_name: str = "tesseract") -> OCREngine:
        if engine_name not in cls._engines:
            raise ValueError(f"Unknown OCR engine: {engine_name}. Available: {list(cls._engines.keys())}")
            
        engine_class = cls._engines[engine_name]
        return engine_class()
        
    @classmethod
    def get_available_engines(cls) -> List[str]:
        return list(cls._engines.keys())

def recognize_image(
    image: Image.Image,
    engine: str = "tesseract",
    with_details: bool = False
) -> Optional[str]:
    try:
        ocr_engine = OCREngineFactory.create(engine)
        
        if with_details:
            result = ocr_engine.recognize_with_details(image)
            return result.get("text", "")
        else:
            return ocr_engine.recognize(image)
            
    except Exception as e:
        logger.error(f"OCR recognition error: {e}")
        return None

def register_custom_engine(name: str, engine_class: type) -> None:
    OCREngineFactory.register_engine(name, engine_class)
