import logging
from typing import Optional, List, Dict, Any, Tuple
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
    def preprocess_for_ocr(image: Image.Image) -> Image.Image:
        try:
            processed = image.copy()
            
            if processed.mode != 'RGB':
                processed = processed.convert('RGB')
            
            width, height = processed.size
            target_height = 600
            
            if height < target_height:
                scale = target_height / height
                new_width = int(width * scale)
                new_height = target_height
                logger.info(f"Upscaling image from {width}x{height} to {new_width}x{new_height}")
                processed = processed.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            enhancer = ImageEnhance.Contrast(processed)
            processed = enhancer.enhance(1.5)
            
            enhancer = ImageEnhance.Sharpness(processed)
            processed = enhancer.enhance(2.0)
            
            return processed
            
        except Exception as e:
            logger.warning(f"Image preprocessing failed: {e}")
            return image


class OCREngine(ABC):
    @abstractmethod
    def recognize(self, image: Image.Image) -> str:
        pass
    
    @abstractmethod
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        pass


class TesseractEngine(OCREngine):
    def __init__(self):
        self._tesseract_cmd = Config.get_tesseract_cmd()
        self._languages = self._get_available_languages()
        self._language_string = self._get_language_string()
        
    def _get_available_languages(self) -> List[str]:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            langs = pytesseract.get_languages()
            logger.info(f"Available Tesseract languages: {langs}")
            return langs
        except Exception as e:
            logger.warning(f"Could not get Tesseract languages: {e}")
            return []
            
    def _get_language_string(self) -> str:
        if 'chi_sim' in self._languages:
            if 'eng' in self._languages:
                return 'chi_sim+eng'
            return 'chi_sim'
        elif 'chi_tra' in self._languages:
            if 'eng' in self._languages:
                return 'chi_tra+eng'
            return 'chi_tra'
        elif 'eng' in self._languages:
            return 'eng'
        else:
            if self._languages:
                logger.warning(f"Using first available language: {self._languages[0]}")
                return self._languages[0]
            logger.warning("No languages found, using default 'eng'")
            return 'eng'
        
    def _check_tesseract_available(self) -> None:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
            logger.info(f"Tesseract path: {self._tesseract_cmd}")
            logger.info(f"Using language: {self._language_string}")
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
            
    def _get_tesseract_config(self, for_data: bool = False) -> str:
        config_parts = [
            '--psm 6',
            '--oem 3',
            '-c preserve_interword_spaces=1',
            '-c page_separator=""',
        ]
        
        config_str = ' '.join(config_parts)
        logger.debug(f"Tesseract config: {config_str}")
        
        return config_str
    
    def _try_different_psm_modes(
        self, 
        image: Image.Image, 
        lang: str
    ) -> Tuple[str, float]:
        psm_modes = [
            (6, "假设单一均匀块"),
            (11, "稀疏文本"),
            (3, "全自动分页"),
            (7, "把图像视为单行文本"),
        ]
        
        best_text = ""
        best_score = 0.0
        best_psm = 6
        
        for psm, description in psm_modes:
            try:
                config = f'--psm {psm} --oem 3 -c preserve_interword_spaces=1 -c page_separator=""'
                
                text = pytesseract.image_to_string(
                    image,
                    lang=lang,
                    config=config
                ).strip()
                
                score = self._score_text(text)
                
                logger.debug(f"PSM {psm} ({description}): score={score:.2f}, len={len(text)}")
                
                if score > best_score:
                    best_score = score
                    best_text = text
                    best_psm = psm
                    
            except Exception as e:
                logger.warning(f"PSM {psm} failed: {e}")
                continue
        
        if best_text:
            logger.info(f"Best PSM mode: {best_psm} with score {best_score:.2f}")
        
        return best_text, best_score
    
    def _score_text(self, text: str) -> float:
        if not text:
            return 0.0
        
        score = 0.0
        
        score += min(len(text) * 0.1, 10.0)
        
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        score += min(chinese_chars * 0.5, 30.0)
        
        alpha_chars = sum(1 for c in text if c.isalpha())
        score += min(alpha_chars * 0.3, 15.0)
        
        digit_chars = sum(1 for c in text if c.isdigit())
        score += min(digit_chars * 0.2, 10.0)
        
        lines = text.split('\n')
        if len(lines) >= 2:
            score += min(len(lines) * 2.0, 10.0)
        
        spaces = text.count(' ')
        if spaces > 0:
            score += 5.0
        
        valid_ratio = (chinese_chars + alpha_chars + digit_chars + spaces) / max(len(text), 1)
        if valid_ratio > 0.5:
            score += 10.0
        
        return score
    
    def recognize(self, image: Image.Image) -> str:
        self._check_tesseract_available()
        
        try:
            processed_image = ImagePreprocessor.preprocess_for_ocr(image)
            lang = self._language_string
            
            logger.info(f"Starting OCR recognition (lang={lang})...")
            
            text, score = self._try_different_psm_modes(processed_image, lang)
            
            if not text:
                logger.warning("No text recognized with processed image, trying original...")
                text, score = self._try_different_psm_modes(image, lang)
            
            if not text:
                logger.warning("No text recognized, trying simple config...")
                try:
                    text = pytesseract.image_to_string(
                        processed_image,
                        lang=lang,
                        config='--psm 6 --oem 3'
                    ).strip()
                except Exception as e:
                    logger.warning(f"Simple config also failed: {e}")
            
            if not text:
                logger.warning("No text recognized at all")
            else:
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
            processed_image = ImagePreprocessor.preprocess_for_ocr(image)
            lang = self._language_string
            
            logger.info(f"Starting OCR recognition with details (lang={lang})...")
            
            raw_text, score = self._try_different_psm_modes(processed_image, lang)
            
            if not raw_text:
                raw_text = pytesseract.image_to_string(
                    image,
                    lang=lang,
                    config='--psm 6 --oem 3'
                ).strip()
            
            try:
                data = pytesseract.image_to_data(
                    processed_image,
                    lang=lang,
                    config=self._get_tesseract_config(for_data=True),
                    output_type=pytesseract.Output.DICT
                )
                boxes = self._extract_text_boxes(data)
                formatted_text = self._format_text_with_layout(boxes)
            except Exception as e:
                logger.warning(f"Failed to get detailed data: {e}")
                boxes = []
                formatted_text = raw_text
            
            logger.info(f"OCR with details completed, text length: {len(formatted_text) if formatted_text else len(raw_text)}")
            
            return {
                "text": formatted_text if formatted_text else raw_text,
                "raw_text": raw_text,
                "boxes": boxes,
                "engine": "tesseract",
                "language": lang,
                "confidence_score": score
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
            
        lines: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
        
        for box in boxes:
            line_key = (box.get("block_num", 0), box.get("line_num", 0))
            if line_key not in lines:
                lines[line_key] = []
            lines[line_key].append(box)
        
        if not lines:
            return " ".join([b["text"] for b in boxes])
            
        formatted_lines = []
        prev_line_bottom = 0
        prev_block_num = -1
        
        for line_key in sorted(lines.keys()):
            block_num, line_num = line_key
            line_boxes = sorted(lines[line_key], key=lambda x: x.get("left", 0))
            line_text = []
            last_right = 0
            line_bottom = 0
            
            for box in line_boxes:
                left = box.get("left", 0)
                width = box.get("width", 0)
                box_bottom = box.get("top", 0) + box.get("height", 0)
                line_bottom = max(line_bottom, box_bottom)
                
                if last_right > 0:
                    gap = left - last_right
                    if gap > 30:
                        line_text.append("    ")
                    elif gap > 10:
                        line_text.append(" ")
                
                line_text.append(box["text"])
                last_right = left + width
            
            if prev_block_num >= 0 and block_num != prev_block_num:
                formatted_lines.append("")
            elif prev_line_bottom > 0 and line_num > 0:
                line_gap = line_boxes[0].get("top", 0) - prev_line_bottom
                if line_gap > 20:
                    formatted_lines.append("")
            
            formatted_lines.append("".join(line_text))
            prev_line_bottom = line_bottom
            prev_block_num = block_num
        
        result = "\n".join(formatted_lines)
        return result.strip()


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
    with_details: bool = True
) -> Optional[str]:
    try:
        ocr_engine = OCREngineFactory.create(engine)
        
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
