import pytest
import sys
import os
import gc
import time
import shutil
import tempfile
import logging
from typing import Generator, List
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def force_close_file_handles() -> None:
    gc.collect()
    time.sleep(0.05)
    gc.collect()


def safe_remove_file(file_path: Path, max_retries: int = 5, retry_delay: float = 0.1) -> bool:
    if not file_path.exists():
        return True
    
    for attempt in range(max_retries):
        try:
            if file_path.is_file():
                try:
                    file_path.unlink()
                except PermissionError:
                    if attempt < max_retries - 1:
                        force_close_file_handles()
                        time.sleep(retry_delay)
                        continue
                    raise
            return True
        except (PermissionError, OSError):
            if attempt < max_retries - 1:
                force_close_file_handles()
                time.sleep(retry_delay)
            else:
                return False
    
    return False


def safe_rmtree(dir_path: Path, max_retries: int = 5, retry_delay: float = 0.1) -> bool:
    if not dir_path.exists():
        return True
    
    def _remove_readonly(func, path, excinfo):
        import stat
        os.chmod(path, stat.S_IWUSR)
        func(path)
    
    for attempt in range(max_retries):
        try:
            if dir_path.is_dir():
                try:
                    shutil.rmtree(dir_path, onerror=_remove_readonly)
                except PermissionError:
                    if attempt < max_retries - 1:
                        force_close_file_handles()
                        time.sleep(retry_delay)
                        continue
                    raise
            return True
        except (PermissionError, OSError, shutil.Error) as e:
            if attempt < max_retries - 1:
                force_close_file_handles()
                time.sleep(retry_delay)
            else:
                return False
    
    return False


def cleanup_log_handlers() -> None:
    for logger_name in logging.root.manager.loggerDict:
        logger = logging.getLogger(logger_name)
        handlers_to_remove = []
        for handler in logger.handlers:
            if isinstance(handler, logging.FileHandler):
                try:
                    handler.close()
                    handlers_to_remove.append(handler)
                except Exception:
                    pass
        for handler in handlers_to_remove:
            logger.removeHandler(handler)


class TempDirectoryManager:
    def __init__(self, prefix: str = "pytest_"):
        self.prefix = prefix
        self._temp_dirs: List[Path] = []
        self._temp_files: List[Path] = []
    
    def mkdtemp(self, suffix: str = "", prefix: str = None) -> Path:
        prefix = prefix or self.prefix
        temp_dir = Path(tempfile.mkdtemp(suffix=suffix, prefix=prefix))
        self._temp_dirs.append(temp_dir)
        return temp_dir
    
    def mktemp(self, suffix: str = "", prefix: str = None) -> Path:
        prefix = prefix or self.prefix
        fd, temp_path = tempfile.mkstemp(suffix=suffix, prefix=prefix)
        os.close(fd)
        temp_file = Path(temp_path)
        self._temp_files.append(temp_file)
        return temp_file
    
    def cleanup(self) -> None:
        cleanup_log_handlers()
        force_close_file_handles()
        
        for temp_file in self._temp_files:
            try:
                safe_remove_file(temp_file)
            except Exception:
                pass
        
        for temp_dir in self._temp_dirs:
            try:
                safe_rmtree(temp_dir)
            except Exception:
                pass
        
        self._temp_files.clear()
        self._temp_dirs.clear()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False


_temp_manager: TempDirectoryManager = None


@pytest.fixture(scope="session")
def project_path() -> Path:
    return Path(__file__).parent.parent


@pytest.fixture(scope="session")
def temp_manager() -> Generator[TempDirectoryManager, None, None]:
    global _temp_manager
    _temp_manager = TempDirectoryManager()
    yield _temp_manager
    _temp_manager.cleanup()
    _temp_manager = None


@pytest.fixture(scope="session")
def temp_dir(temp_manager: TempDirectoryManager) -> Generator[Path, None, None]:
    temp_dir_path = temp_manager.mkdtemp(prefix="pytest_session_")
    yield temp_dir_path


@pytest.fixture(scope="function")
def function_temp_dir(temp_manager: TempDirectoryManager) -> Generator[Path, None, None]:
    temp_dir_path = temp_manager.mkdtemp(prefix="pytest_func_")
    yield temp_dir_path


@pytest.fixture(scope="function")
def sample_text_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (400, 100), color='white')
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("msyh.ttc", 24)
    except Exception:
        font = ImageFont.load_default()
    
    draw.text((20, 30), "Hello World 你好世界", fill='black', font=font)
    draw.text((20, 60), "1234567890", fill='black', font=font)
    
    try:
        yield img
    finally:
        try:
            img.close()
        except Exception:
            pass
        force_close_file_handles()


@pytest.fixture(scope="function")
def blank_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (400, 100), color='white')
    try:
        yield img
    finally:
        try:
            img.close()
        except Exception:
            pass
        force_close_file_handles()


@pytest.fixture(scope="function")
def blurry_image(sample_text_image: Image.Image) -> Generator[Image.Image, None, None]:
    from PIL import ImageFilter
    blurry = sample_text_image.filter(ImageFilter.GaussianBlur(radius=2))
    try:
        yield blurry
    finally:
        try:
            blurry.close()
        except Exception:
            pass
        force_close_file_handles()


@pytest.fixture(scope="function")
def multi_line_text_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (600, 300), color='white')
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("msyh.ttc", 20)
    except Exception:
        font = ImageFont.load_default()
    
    lines = [
        "第一行：这是一个测试图片",
        "第二行：包含多行文本",
        "第三行：用于测试OCR识别",
        "Fourth line: English text for testing"
    ]
    
    y = 30
    for line in lines:
        draw.text((30, y), line, fill='black', font=font)
        y += 50
    
    try:
        yield img
    finally:
        try:
            img.close()
        except Exception:
            pass
        force_close_file_handles()


def pytest_sessionfinish(session, exitstatus):
    global _temp_manager
    if _temp_manager:
        _temp_manager.cleanup()
        _temp_manager = None
    
    cleanup_log_handlers()
    force_close_file_handles()


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    cleanup_log_handlers()
    force_close_file_handles()
