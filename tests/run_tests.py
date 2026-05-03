import sys
import os
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pytest
import argparse


def parse_args():
    parser = argparse.ArgumentParser(description='Run Screenshot OCR Tool Tests')
    parser.add_argument(
        '--unit',
        action='store_true',
        help='Run only unit tests'
    )
    parser.add_argument(
        '--integration',
        action='store_true',
        help='Run only integration tests'
    )
    parser.add_argument(
        '--performance',
        action='store_true',
        help='Run only performance tests'
    )
    parser.add_argument(
        '--stability',
        action='store_true',
        help='Run only stability tests'
    )
    parser.add_argument(
        '--module',
        type=str,
        default=None,
        help='Run tests for specific module (config, exceptions, ocr, screenshot, hotkey, tray, result, main, stability)'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose output'
    )
    parser.add_argument(
        '--html',
        type=str,
        default=None,
        help='Generate HTML report to specified file'
    )
    return parser.parse_args()


def get_test_files(args):
    tests_dir = Path(__file__).parent
    
    if args.module:
        module_map = {
            'config': 'test_config.py',
            'exceptions': 'test_exceptions.py',
            'ocr': 'test_ocr.py',
            'screenshot': 'test_screenshot.py',
            'hotkey': 'test_hotkey.py',
            'tray': 'test_tray.py',
            'result': 'test_result_window.py',
            'main': 'test_main.py',
            'stability': 'test_stability.py',
        }
        if args.module in module_map:
            return [str(tests_dir / module_map[args.module])]
        else:
            print(f"Unknown module: {args.module}")
            print(f"Available modules: {', '.join(module_map.keys())}")
            sys.exit(1)
    
    test_files = []
    
    if args.unit:
        test_files.extend([
            str(tests_dir / 'test_config.py'),
            str(tests_dir / 'test_exceptions.py'),
            str(tests_dir / 'test_screenshot.py'),
        ])
    elif args.integration:
        test_files.extend([
            str(tests_dir / 'test_ocr.py'),
            str(tests_dir / 'test_hotkey.py'),
            str(tests_dir / 'test_tray.py'),
            str(tests_dir / 'test_result_window.py'),
            str(tests_dir / 'test_main.py'),
        ])
    elif args.performance:
        test_files.extend([
            str(tests_dir / 'test_stability.py'),
        ])
    elif args.stability:
        test_files.extend([
            str(tests_dir / 'test_stability.py'),
        ])
    else:
        test_files = [str(tests_dir)]
    
    return test_files


def main():
    args = parse_args()
    
    print("=" * 60)
    print("Screenshot OCR Tool - Test Runner")
    print("=" * 60)
    
    test_files = get_test_files(args)
    
    pytest_args = test_files
    
    if args.verbose:
        pytest_args.extend(['-v', '--tb=short'])
    else:
        pytest_args.extend(['-v'])
    
    if args.html:
        pytest_args.extend([f'--html={args.html}', '--self-contained-html'])
    
    print(f"\nRunning tests: {test_files}")
    print("-" * 60)
    
    exit_code = pytest.main(pytest_args)
    
    print("\n" + "=" * 60)
    if exit_code == 0:
        print("All tests passed!")
    else:
        print(f"Tests failed with exit code: {exit_code}")
    print("=" * 60)
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
