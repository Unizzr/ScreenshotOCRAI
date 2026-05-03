import logging
import io
import os
from typing import Optional, List, Dict, Any, Tuple
from abc import ABC, abstractmethod
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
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
    def preprocess_for_ocr(
        image: Image.Image,
        enable_preprocess: bool = True
    ) -> Image.Image:
        if not enable_preprocess:
            return image.copy() if image.mode != 'RGB' else image
        
        try:
            return ImagePreprocessor._enhance_image(image)
        except Exception as e:
            logger.warning(f"Image preprocessing failed: {e}")
            return image.copy()
    
    @staticmethod
    def _enhance_image(image: Image.Image) -> Image.Image:
        processed = image.copy()
        
        if processed.mode != 'RGB':
            processed = processed.convert('RGB')
        
        width, height = processed.size
        target_min = 800
        target_max = 3000
        
        min_dim = min(width, height)
        max_dim = max(width, height)
        
        if min_dim < target_min:
            scale = target_min / min_dim
            new_width = int(width * scale)
            new_height = int(height * scale)
            logger.info(f"Upscaling image from {width}x{height} to {new_width}x{new_height}")
            processed = processed.resize((new_width, new_height), Image.Resampling.LANCZOS)
        elif max_dim > target_max:
            scale = target_max / max_dim
            new_width = int(width * scale)
            new_height = int(height * scale)
            logger.info(f"Downscaling image from {width}x{height} to {new_width}x{new_height}")
            processed = processed.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        enhancer = ImageEnhance.Contrast(processed)
        processed = enhancer.enhance(1.8)
        
        enhancer = ImageEnhance.Sharpness(processed)
        processed = enhancer.enhance(2.5)
        
        enhancer = ImageEnhance.Brightness(processed)
        processed = enhancer.enhance(1.1)
        
        return processed
    
    @staticmethod
    def create_variants(image: Image.Image) -> List[Tuple[str, Image.Image]]:
        variants = []
        
        variants.append(("original", image.copy()))
        
        enhanced = ImagePreprocessor._enhance_image(image)
        variants.append(("enhanced", enhanced))
        
        try:
            if image.mode != 'L':
                gray = image.convert('L')
            else:
                gray = image.copy()
            
            variants.append(("grayscale", gray))
            
            contrast = ImageEnhance.Contrast(gray).enhance(2.0)
            variants.append(("gray_high_contrast", contrast))
            
            autocontrast = ImageOps.autocontrast(gray)
            variants.append(("autocontrast", autocontrast))
            
        except Exception as e:
            logger.warning(f"Failed to create grayscale variants: {e}")
        
        return variants


class OCREngine(ABC):
    @abstractmethod
    def recognize(self, image: Image.Image) -> str:
        pass
    
    @abstractmethod
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        pass


class TesseractEngine(OCREngine):
    def __init__(self, preprocess: bool = True):
        self._preprocess = preprocess
        self._tesseract_cmd = Config.get_tesseract_cmd()
        self._languages: List[str] = []
        self._language_string = ""
        
        try:
            self._check_tesseract_available()
        except TesseractNotFoundError:
            raise
        except Exception as e:
            logger.warning(f"Tesseract not immediately available: {e}")
    
    def _check_tesseract_available(self) -> None:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
            logger.info(f"Tesseract path: {self._tesseract_cmd}")
            
            self._languages = pytesseract.get_languages()
            logger.info(f"Available Tesseract languages: {self._languages}")
            
            self._language_string = self._get_language_string()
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
    
    def _build_config(self, psm: int = 6) -> str:
        parts = [
            f'--psm {psm}',
            '--oem 3',
            '-c preserve_interword_spaces=1',
            '-c page_separator=""',
        ]
        return ' '.join(parts)
    
    def _try_recognize(
        self,
        image: Image.Image,
        lang: str,
        psm_modes: List[int] = None
    ) -> Tuple[str, float, int]:
        if psm_modes is None:
            psm_modes = [6, 11, 3, 4, 7, 8]
        
        psm_descriptions = {
            0: "方向检测仅",
            1: "自动分页+方向检测",
            2: "自动分页（无OSD）",
            3: "全自动分页",
            4: "单列可变大小",
            5: "统一块垂直对齐",
            6: "假设单一均匀块",
            7: "把图像视为单行文本",
            8: "把图像视为单个词",
            9: "把图像视为单个词（圆圈中）",
            10: "把图像视为单个字符",
            11: "稀疏文本",
            12: "稀疏文本+OSD",
            13: "原始行（处理特殊情况）",
        }
        
        best_text = ""
        best_score = 0.0
        best_psm = psm_modes[0]
        
        for psm in psm_modes:
            try:
                config = self._build_config(psm)
                description = psm_descriptions.get(psm, f"PSM {psm}")
                
                text = pytesseract.image_to_string(
                    image,
                    lang=lang,
                    config=config
                ).strip()
                
                score = self._score_recognition(text)
                
                logger.debug(f"PSM {psm} ({description}): score={score:.2f}, len={len(text)}")
                
                if score > best_score:
                    best_score = score
                    best_text = text
                    best_psm = psm
                    
            except Exception as e:
                logger.warning(f"PSM {psm} failed: {e}")
                continue
        
        if best_text:
            logger.info(f"Best PSM: {best_psm}, score: {best_score:.2f}")
        
        return best_text, best_score, best_psm
    
    def _score_recognition(self, text: str) -> float:
        if not text or not text.strip():
            return 0.0
        
        score = 0.0
        length = len(text)
        
        score += min(length * 0.05, 5.0)
        
        chinese_count = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        if chinese_count > 0:
            score += min(chinese_count * 0.5, 30.0)
        
        alpha_count = sum(1 for c in text if c.isalpha() and not ('\u4e00' <= c <= '\u9fff'))
        if alpha_count > 0:
            score += min(alpha_count * 0.3, 20.0)
        
        digit_count = sum(1 for c in text if c.isdigit())
        if digit_count > 0:
            score += min(digit_count * 0.2, 10.0)
        
        space_count = text.count(' ')
        if space_count > 0:
            score += 5.0
        
        line_count = text.count('\n')
        if line_count > 0:
            score += min(line_count * 2.0, 10.0)
        
        valid_chars = chinese_count + alpha_count + digit_count + space_count + line_count
        valid_ratio = valid_chars / max(length, 1)
        if valid_ratio > 0.6:
            score += 10.0
        elif valid_ratio > 0.4:
            score += 5.0
        
        return score
    
    def recognize(self, image: Image.Image) -> str:
        if not self._languages:
            self._check_tesseract_available()
        
        try:
            processed_image = ImagePreprocessor.preprocess_for_ocr(
                image, 
                enable_preprocess=self._preprocess
            )
            
            lang = self._language_string
            
            logger.info(f"Starting OCR recognition (lang={lang}, preprocess={self._preprocess})")
            
            variants = ImagePreprocessor.create_variants(processed_image)
            
            best_overall_text = ""
            best_overall_score = 0.0
            
            for var_name, var_image in variants:
                try:
                    text, score, _ = self._try_recognize(var_image, lang)
                    
                    logger.debug(f"Variant '{var_name}': best_score={score:.2f}")
                    
                    if score > best_overall_score:
                        best_overall_score = score
                        best_overall_text = text
                        
                except Exception as e:
                    logger.warning(f"Variant '{var_name}' failed: {e}")
                    continue
            
            if not best_overall_text:
                logger.warning("No text recognized, trying fallback...")
                try:
                    config = self._build_config(6)
                    best_overall_text = pytesseract.image_to_string(
                        processed_image,
                        lang=lang,
                        config=config
                    ).strip()
                except Exception as e:
                    logger.warning(f"Fallback also failed: {e}")
            
            if best_overall_text:
                logger.info(f"OCR completed successfully, text length: {len(best_overall_text)}")
            else:
                logger.warning("No text recognized from image")
            
            return best_overall_text
            
        except TesseractNotFoundError:
            raise
        except Exception as e:
            logger.error(f"OCR recognition failed: {e}", exc_info=True)
            raise RecognitionError(
                f"文字识别失败：{str(e)}\n\n"
                f"请确保截图清晰，文字对比度高。"
            ) from e
    
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        if not self._languages:
            self._check_tesseract_available()
        
        try:
            processed_image = ImagePreprocessor.preprocess_for_ocr(
                image, 
                enable_preprocess=self._preprocess
            )
            
            lang = self._language_string
            
            logger.info(f"Starting OCR with details (lang={lang})")
            
            raw_text = self.recognize(image)
            
            boxes: List[Dict[str, Any]] = []
            formatted_text = raw_text
            
            try:
                config = self._build_config(6)
                data = pytesseract.image_to_data(
                    processed_image,
                    lang=lang,
                    config=config,
                    output_type=pytesseract.Output.DICT
                )
                boxes = self._extract_boxes(data)
                formatted_text = self._format_with_layout(boxes)
                
                if not formatted_text:
                    formatted_text = raw_text
                    
            except Exception as e:
                logger.warning(f"Failed to get detailed data: {e}")
            
            return {
                "text": formatted_text if formatted_text else raw_text,
                "raw_text": raw_text,
                "boxes": boxes,
                "engine": "tesseract",
                "language": lang,
                "preprocessed": self._preprocess
            }
            
        except TesseractNotFoundError:
            raise
        except Exception as e:
            logger.error(f"OCR with details failed: {e}", exc_info=True)
            raise RecognitionError(
                f"文字识别失败：{str(e)}"
            ) from e
    
    def _extract_boxes(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        boxes = []
        
        if not data or 'text' not in data:
            return boxes
        
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            try:
                text = data['text'][i] if i < len(data['text']) else ""
                if text and text.strip():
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
                logger.debug(f"Error extracting box {i}: {e}")
                continue
        
        return boxes
    
    def _format_with_layout(self, boxes: List[Dict[str, Any]]) -> str:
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
        prev_block_num = -1
        
        for line_key in sorted(lines.keys()):
            block_num, line_num = line_key
            line_boxes = sorted(lines[line_key], key=lambda x: x.get("left", 0))
            
            line_parts = []
            last_right = 0
            
            for box in line_boxes:
                left = box.get("left", 0)
                width = box.get("width", 0)
                
                if last_right > 0:
                    gap = left - last_right
                    if gap > 40:
                        line_parts.append("    ")
                    elif gap > 15:
                        line_parts.append(" ")
                
                line_parts.append(box["text"])
                last_right = left + width
            
            if prev_block_num >= 0 and block_num != prev_block_num:
                formatted_lines.append("")
            
            formatted_lines.append("".join(line_parts))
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


class FastImagePreprocessor:
    @staticmethod
    def preprocess_for_ocr(
        image: Image.Image,
        enable_preprocess: bool = True
    ) -> Image.Image:
        if not enable_preprocess:
            return image.copy() if image.mode != 'RGB' else image
        
        try:
            return FastImagePreprocessor._enhance_image_fast(image)
        except Exception as e:
            logger.warning(f"Fast preprocessing failed: {e}")
            return image.copy()
    
    @staticmethod
    def _enhance_image_fast(image: Image.Image) -> Image.Image:
        processed = image.copy()
        
        if processed.mode != 'RGB':
            processed = processed.convert('RGB')
        
        width, height = processed.size
        target_min = 600
        target_max = 2000
        
        min_dim = min(width, height)
        max_dim = max(width, height)
        
        if min_dim < target_min:
            scale = target_min / min_dim
            new_width = int(width * scale)
            new_height = int(height * scale)
            processed = processed.resize((new_width, new_height), Image.Resampling.LANCZOS)
        elif max_dim > target_max:
            scale = target_max / max_dim
            new_width = int(width * scale)
            new_height = int(height * scale)
            processed = processed.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        enhancer = ImageEnhance.Contrast(processed)
        processed = enhancer.enhance(1.5)
        
        enhancer = ImageEnhance.Sharpness(processed)
        processed = enhancer.enhance(1.8)
        
        return processed


class FastOCREngine(OCREngine):
    def __init__(self, preprocess: bool = True):
        self._preprocess = preprocess
        self._tesseract_cmd = Config.get_tesseract_cmd()
        self._languages: List[str] = []
        self._language_string = ""
        
        try:
            self._check_tesseract_available()
        except TesseractNotFoundError:
            raise
        except Exception as e:
            logger.warning(f"Tesseract not immediately available: {e}")
    
    def _check_tesseract_available(self) -> None:
        try:
            pytesseract.pytesseract.tesseract_cmd = self._tesseract_cmd
            
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract version: {version}")
            
            self._languages = pytesseract.get_languages()
            logger.info(f"Available Tesseract languages: {self._languages}")
            
            self._language_string = self._get_language_string()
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
    
    def _build_config(self, psm: int = 6) -> str:
        parts = [
            f'--psm {psm}',
            '--oem 3',
            '-c preserve_interword_spaces=1',
            '-c page_separator=""',
        ]
        return ' '.join(parts)
    
    def recognize(self, image: Image.Image) -> str:
        if not self._languages:
            self._check_tesseract_available()
        
        try:
            processed_image = FastImagePreprocessor.preprocess_for_ocr(
                image, 
                enable_preprocess=self._preprocess
            )
            
            lang = self._language_string
            
            logger.info(f"Starting Fast OCR recognition (lang={lang})")
            
            config = self._build_config(6)
            text = pytesseract.image_to_string(
                processed_image,
                lang=lang,
                config=config
            ).strip()
            
            if not text:
                config = self._build_config(11)
                text = pytesseract.image_to_string(
                    processed_image,
                    lang=lang,
                    config=config
                ).strip()
            
            if not text:
                config = self._build_config(3)
                text = pytesseract.image_to_string(
                    processed_image,
                    lang=lang,
                    config=config
                ).strip()
            
            if text:
                logger.info(f"Fast OCR completed, text length: {len(text)}")
            else:
                logger.warning("Fast OCR: No text recognized from image")
            
            return text
            
        except TesseractNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Fast OCR recognition failed: {e}", exc_info=True)
            raise RecognitionError(
                f"文字识别失败：{str(e)}\n\n"
                f"请确保截图清晰，文字对比度高。"
            ) from e
    
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        text = self.recognize(image)
        return {
            "text": text,
            "raw_text": text,
            "boxes": [],
            "engine": "tesseract_fast",
            "language": self._language_string,
            "preprocessed": self._preprocess
        }


OCREngineFactory.register_engine("tesseract_fast", FastOCREngine)


def register_custom_engine(name: str, engine_class: type) -> None:
    OCREngineFactory.register_engine(name, engine_class)
