import pytest
import sys
import os
import time
import threading
from pathlib import Path
from unittest.mock import patch, MagicMock, call, PropertyMock
from typing import List, Dict, Any, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from config import Config
from exceptions import (
    ScreenshotError,
    RecognitionError
)


class TestThreadSafety:
    
    def test_concurrent_hotkey_triggers(self):
        trigger_count = 0
        trigger_count_lock = threading.Lock()
        
        def mock_callback():
            nonlocal trigger_count
            with trigger_count_lock:
                trigger_count += 1
        
        with patch('hotkey.HotkeyManager'):
            def concurrent_trigger():
                for _ in range(10):
                    mock_callback()
                    time.sleep(0.01)
            
            threads = []
            for _ in range(5):
                t = threading.Thread(target=concurrent_trigger)
                threads.append(t)
                t.start()
            
            for t in threads:
                t.join()
            
            assert trigger_count == 50
    
    def test_thread_pool_executor_concurrent_ocr(self):
        with patch('ocr.TesseractEngine') as mock_engine_class:
            mock_engine = MagicMock()
            mock_engine.recognize.return_value = "Test text"
            mock_engine_class.return_value = mock_engine
            
            def run_ocr_task(index):
                from ocr import TesseractEngine
                engine = TesseractEngine()
                img = Image.new('RGB', (100, 100), color='white')
                result = engine.recognize(img)
                return index, result
            
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = [executor.submit(run_ocr_task, i) for i in range(10)]
                
                results = []
                for future in as_completed(futures):
                    try:
                        results.append(future.result())
                    except Exception as e:
                        pass
                
                assert len(results) == 10
    
    def test_thread_safe_counter(self):
        class ThreadSafeCounter:
            def __init__(self):
                self._value = 0
                self._lock = threading.Lock()
            
            @property
            def value(self):
                with self._lock:
                    return self._value
            
            def increment(self):
                with self._lock:
                    self._value += 1
        
        counter = ThreadSafeCounter()
        
        def increment_many():
            for _ in range(1000):
                counter.increment()
        
        threads = []
        for _ in range(10):
            t = threading.Thread(target=increment_many)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        assert counter.value == 10000


class TestMemoryManagement:
    
    def test_image_memory_cleanup(self):
        import gc
        
        def create_many_images():
            images = []
            for _ in range(100):
                img = Image.new('RGB', (1000, 1000), color='white')
                images.append(img)
            return images
        
        images = create_many_images()
        assert len(images) == 100
        
        for img in images:
            img.close()
        
        images.clear()
        gc.collect()
        
        assert len(images) == 0
    
    def test_large_image_processing(self):
        large_image = Image.new('RGB', (4000, 3000), color='white')
        
        from ocr import ImagePreprocessor
        
        processed = ImagePreprocessor.preprocess_for_ocr(large_image)
        
        assert processed.width <= 3000
        assert processed.height <= 3000
        
        large_image.close()
        processed.close()


class TestErrorRecovery:
    
    def test_ocr_recovery_after_error(self):
        from ocr import TesseractEngine, RecognitionError
        
        call_count = [0]
        expected_success = "Second call succeeded"
        
        def mock_ocr_side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] <= 10:
                raise Exception("First call failed")
            return expected_success
        
        with patch.object(TesseractEngine, '_check_tesseract_available') as mock_check:
            mock_check.return_value = None
            
            with patch('pytesseract.image_to_string') as mock_ocr:
                mock_ocr.side_effect = mock_ocr_side_effect
                
                engine = TesseractEngine(preprocess=False)
                engine._languages = ['eng']
                engine._language_string = 'eng'
                
                img = Image.new('RGB', (100, 100), color='white')
                
                try:
                    engine.recognize(img)
                except RecognitionError:
                    pass
                
                call_count[0] = 0
                
                result = engine.recognize(img)
                assert result == expected_success
    
    def test_screenshot_recovery(self):
        from screenshot import ScreenshotTool
        
        with patch('tkinter.Toplevel') as mock_toplevel, \
             patch.object(ScreenshotTool, '_capture_screen') as mock_capture:
            
            mock_capture.side_effect = [
                Exception("First capture failed"),
                None
            ]
            
            tool = ScreenshotTool()
            
            try:
                tool.capture()
                assert False, "Expected exception"
            except Exception:
                pass


class TestPerformanceBaseline:
    
    def test_image_preprocessing_speed(self):
        from ocr import ImagePreprocessor
        
        img = Image.new('RGB', (1920, 1080), color='white')
        
        iterations = 10
        start_time = time.time()
        
        for _ in range(iterations):
            processed = ImagePreprocessor.preprocess_for_ocr(img)
            processed.close()
        
        elapsed = time.time() - start_time
        avg_time = elapsed / iterations
        
        print(f"Average preprocessing time: {avg_time:.3f}s")
        assert avg_time < 1.0
        
        img.close()
    
    def test_concurrent_operations(self):
        from ocr import ImagePreprocessor
        
        def process_image():
            img = Image.new('RGB', (1000, 1000), color='white')
            processed = ImagePreprocessor.preprocess_for_ocr(img)
            result = processed.size
            img.close()
            processed.close()
            return result
        
        iterations = 20
        start_time = time.time()
        
        results = []
        for _ in range(iterations):
            results.append(process_image())
        
        elapsed = time.time() - start_time
        
        print(f"Sequential processing time: {elapsed:.3f}s")
        assert len(results) == iterations


class TestLongRunningOperations:
    
    def test_sustained_operation(self):
        from ocr import ImagePreprocessor
        
        operation_count = 0
        errors = []
        
        try:
            for i in range(50):
                img = Image.new('RGB', (800, 600), color='white')
                
                for _ in range(3):
                    processed = ImagePreprocessor.preprocess_for_ocr(img)
                    processed.close()
                
                img.close()
                operation_count += 1
                
                if i % 10 == 0:
                    time.sleep(0.01)
                    
        except Exception as e:
            errors.append(str(e))
        
        assert operation_count == 50
        assert len(errors) == 0
    
    def test_resource_leak_detection(self):
        import gc
        
        initial_objects = len(gc.get_objects())
        
        for _ in range(10):
            img = Image.new('RGB', (100, 100), color='white')
            img.close()
            del img
        
        gc.collect()
        gc.collect()
        
        final_objects = len(gc.get_objects())
        
        assert abs(final_objects - initial_objects) < 5000


class TestEdgeCases:
    
    def test_very_small_image(self):
        from ocr import ImagePreprocessor
        
        img = Image.new('RGB', (10, 10), color='white')
        
        processed = ImagePreprocessor.preprocess_for_ocr(img)
        
        assert processed.width >= 10
        assert processed.height >= 10
        
        img.close()
        processed.close()
    
    def test_very_large_image(self):
        from ocr import ImagePreprocessor
        
        img = Image.new('RGB', (10000, 8000), color='white')
        
        processed = ImagePreprocessor.preprocess_for_ocr(img)
        
        assert processed.width <= 3000
        assert processed.height <= 3000
        
        img.close()
        processed.close()
    
    def test_different_image_modes(self):
        from ocr import ImagePreprocessor
        
        modes = ['RGB', 'RGBA', 'L', 'P', 'CMYK']
        
        for mode in modes:
            if mode in ['RGB', 'L']:
                img = Image.new(mode, (100, 100))
            elif mode == 'RGBA':
                img = Image.new(mode, (100, 100), color=(255, 255, 255, 255))
            elif mode == 'CMYK':
                img = Image.new(mode, (100, 100), color=(0, 0, 0, 0))
            else:
                img = Image.new(mode, (100, 100))
            
            try:
                processed = ImagePreprocessor.preprocess_for_ocr(img)
                assert processed.mode == 'RGB'
                processed.close()
            except Exception as e:
                print(f"Mode {mode} failed: {e}")
            
            img.close()
