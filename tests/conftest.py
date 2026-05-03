import pytest
import sys
import os
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import tempfile
import logging
from typing import Generator
from PIL import Image


@pytest.fixture(scope="session")
def project_path() -> Path:
    return Path(__file__).parent.parent


@pytest.fixture(scope="session")
def temp_dir() -> Generator[Path, None, None]:
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture(scope="function")
def sample_text_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (400, 100), color='white')
    from PIL import ImageDraw, ImageFont
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("msyh.ttc", 24)
    except:
        font = ImageFont.load_default()
    
    draw.text((20, 30), "Hello World 你好世界", fill='black', font=font)
    draw.text((20, 60), "1234567890", fill='black', font=font)
    yield img
    img.close()


@pytest.fixture(scope="function")
def blank_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (400, 100), color='white')
    yield img
    img.close()


@pytest.fixture(scope="function")
def blurry_image(sample_text_image: Image.Image) -> Generator[Image.Image, None, None]:
    from PIL import ImageFilter
    blurry = sample_text_image.filter(ImageFilter.GaussianBlur(radius=2))
    yield blurry
    blurry.close()


@pytest.fixture(scope="function")
def multi_line_text_image() -> Generator[Image.Image, None, None]:
    img = Image.new('RGB', (600, 300), color='white')
    from PIL import ImageDraw, ImageFont
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("msyh.ttc", 20)
    except:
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
    
    yield img
    img.close()
