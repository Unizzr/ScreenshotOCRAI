# Screenshot OCR Tool - 测试指南

## 测试概述

本测试套件为截图OCR工具提供了全面的测试覆盖，包括单元测试、集成测试、性能测试和稳定性测试。

### 测试覆盖范围

1. **启动与后台功能测试**
2. **全局快捷键测试**
3. **截图交互测试**
4. **截图工具栏测试**
5. **OCR识别测试**
6. **结果弹窗测试**
7. **线程与稳定性测试**
8. **异常处理测试**

---

## 环境准备

### 安装测试依赖

```bash
pip install pytest pytest-html
```

### 项目结构

```
ScreenshotOCRAI/
├── main.py
├── config.py
├── exceptions.py
├── ocr.py
├── screenshot.py
├── hotkey.py
├── tray.py
├── result_window.py
├── logger_config.py
├── requirements.txt
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── pytest.ini
    ├── run_tests.py
    ├── TEST_GUIDE.md
    ├── test_config.py
    ├── test_exceptions.py
    ├── test_ocr.py
    ├── test_screenshot.py
    ├── test_hotkey.py
    ├── test_tray.py
    ├── test_result_window.py
    ├── test_main.py
    └── test_stability.py
```

---

## 运行测试

### 基础命令

```bash
# 运行所有测试
cd tests
python run_tests.py

# 或使用pytest直接运行
pytest -v
```

### 按类型运行测试

```bash
# 运行单元测试
python run_tests.py --unit

# 运行集成测试
python run_tests.py --integration

# 运行性能测试
python run_tests.py --performance

# 运行稳定性测试
python run_tests.py --stability
```

### 按模块运行测试

```bash
# 运行配置模块测试
python run_tests.py --module config

# 运行OCR模块测试
python run_tests.py --module ocr

# 运行截图模块测试
python run_tests.py --module screenshot

# 运行快捷键模块测试
python run_tests.py --module hotkey

# 运行托盘图标测试
python run_tests.py --module tray

# 运行结果窗口测试
python run_tests.py --module result

# 运行主应用测试
python run_tests.py --module main

# 运行稳定性测试
python run_tests.py --module stability
```

### 生成HTML报告

```bash
# 生成HTML测试报告
python run_tests.py --html report.html
```

---

## 详细测试用例说明

### 1. 启动与后台功能测试

**测试文件**: `test_main.py`, `test_config.py`, `test_tray.py`

#### 1.1 启动速度测试

**测试目的**: 验证应用启动时间在合理范围内

**测试方法**:
```python
# 实际运行时测量
import time
start_time = time.time()
# 初始化应用
app = ScreenshotOCRApp()
elapsed = time.time() - start_time
assert elapsed < 5.0  # 应在5秒内启动
```

**测试覆盖率**:
- `test_main.py::TestAppState::test_initial_state` - 验证初始状态
- `test_main.py::TestMainAppStructure::test_app_imports` - 验证模块导入
- `test_config.py::TestConfig::test_default_values` - 验证配置加载

#### 1.2 托盘图标测试

**测试文件**: `test_tray.py`

**测试用例**:

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 初始化测试 | `test_initialization` | 托盘管理器正确初始化 |
| 启动/停止测试 | `test_start_success`, `test_stop_success` | 托盘图标正确启动和停止 |
| 菜单回调测试 | `test_handle_screenshot_callback` | 菜单项触发正确的回调 |
| 通知功能测试 | `test_show_notification_success` | 通知正确显示 |
| 异常处理测试 | `test_exception_handling_in_run_icon` | 异常情况正确处理 |

**测试覆盖率**:
- 托盘图标创建和销毁
- 菜单项功能
- 通知功能
- 多线程处理

#### 1.3 后台常驻测试

**测试目的**: 验证应用在后台持续运行

**测试方法**:
- 验证主线程不阻塞
- 验证后台线程正确运行
- 验证状态管理线程安全

**测试覆盖率**:
- `test_stability.py::TestThreadSafety` - 线程安全测试
- `test_main.py::TestAppState` - 状态管理测试

#### 1.4 开机自启测试

**测试说明**: 开机自启功能需要系统级测试，建议手动验证:

1. 检查Windows注册表启动项
2. 检查任务管理器启动标签

---

### 2. 全局快捷键测试

**测试文件**: `test_hotkey.py`

#### 2.1 快捷键注册测试

**测试用例**:

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 注册快捷键 | `test_register_callback` | 快捷键成功注册 |
| 无效回调处理 | `test_register_invalid_callback` | 无效回调抛出异常 |
| 注销快捷键 | `test_unregister_callback` | 快捷键成功注销 |
| 多次注册 | `test_register_same_hotkey_twice` | 后注册覆盖先注册 |

#### 2.2 快捷键触发测试

**测试用例**:

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 监听器启动/停止 | `test_start_success`, `test_stop_success` | 监听器正确启动和停止 |
| 重复启动处理 | `test_start_already_running` | 重复启动被忽略 |
| 无快捷键启动 | `test_start_no_callbacks` | 无快捷键不启动监听 |

#### 2.3 冲突测试

**测试目的**: 验证快捷键冲突时的处理

**测试方法**:
- 模拟快捷键已被占用
- 验证应用正确提示用户

**测试覆盖率**:
- `test_hotkey.py::TestHotkeyScenarios` - 多快捷键场景测试

#### 2.4 重复触发测试

**测试文件**: `test_stability.py::TestThreadSafety`

**测试用例**:
- 并发触发测试
- 线程安全验证

---

### 3. 截图交互测试

**测试文件**: `test_screenshot.py`

#### 3.1 选区状态测试

**测试类**: `TestSelectionState`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 初始化状态 | `test_initialization` | 选区状态正确初始化 |
| 尺寸计算 | `test_width_height` | 宽高正确计算 |
| 坐标计算 | `test_min_max_coordinates` | 最小/最大坐标正确 |
| 包含检测 | `test_contains`, `test_contains_with_padding` | 点是否在选区内正确检测 |
| 元组转换 | `test_to_tuple` | 选区正确转换为元组 |

#### 3.2 历史记录测试

**测试类**: `TestHistoryStack`, `TestHistoryScenarios`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 初始化 | `test_initialization` | 历史栈正确初始化 |
| 压栈操作 | `test_push_first_state`, `test_push_multiple_states` | 状态正确压入 |
| 撤销操作 | `test_undo_from_start`, `test_undo_multiple_states` | 撤销功能正常 |
| 重做操作 | `test_redo_from_start`, `test_redo_after_undo` | 重做功能正常 |
| 可撤销/可重做检测 | `test_can_undo`, `test_can_redo` | 状态检测正确 |
| 清空操作 | `test_clear` | 历史记录正确清空 |
| 撤销/重做循环 | `test_undo_redo_cycle` | 循环操作正常 |
| 深拷贝验证 | `test_push_creates_deep_copy` | 状态独立保存 |

#### 3.3 缩放手柄测试

**测试类**: `TestResizeHandle`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 初始化 | `test_initialization` | 缩放手柄正确初始化 |
| 光标类型 | `test_get_cursor` | 各位置光标类型正确 |
| 包含检测 | `test_contains` | 点是否在手柄内正确检测 |
| 矩形计算 | `test_get_rect` | 手柄矩形正确计算 |

---

### 4. 截图工具栏测试

**测试文件**: `test_screenshot.py`

#### 4.1 工具类型测试

**测试类**: `TestToolType`, `TestAnnotationType`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 工具类型值 | `test_tool_type_values` | 工具类型值正确 |
| 工具类型数量 | `test_tool_type_members` | 工具类型数量正确 |
| 标注类型值 | `test_annotation_type_values` | 标注类型值正确 |
| 标注类型数量 | `test_annotation_type_members` | 标注类型数量正确 |

#### 4.2 标注功能测试

**测试类**: `TestAnnotation`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 矩形标注 | `test_rectangle_annotation` | 矩形标注正确创建 |
| 箭头标注 | `test_arrow_annotation` | 箭头标注正确创建 |
| 画笔标注 | `test_pencil_annotation` | 画笔标注正确创建 |
| 文字标注 | `test_text_annotation` | 文字标注正确创建 |
| 马赛克标注 | `test_mosaic_annotation` | 马赛克标注正确创建 |

#### 4.3 撤销/重做测试

**测试类**: `TestHistoryStack`, `TestHistoryScenarios`

- 多步撤销/重做
- 边界情况处理
- 深拷贝验证

---

### 5. OCR识别测试

**测试文件**: `test_ocr.py`, `test_stability.py`

#### 5.1 图像预处理测试

**测试类**: `TestImagePreprocessor`, `TestFastImagePreprocessor`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 预处理启用/禁用 | `test_preprocess_for_ocr_disabled` | 可禁用预处理 |
| RGB转换 | `test_preprocess_for_ocr_enabled` | 图像转换为RGB |
| 变体创建 | `test_create_variants` | 创建多种图像变体 |
| 小图放大 | `test_enhance_image_small_image` | 小图正确放大 |
| 大图缩小 | `test_enhance_image_large_image` | 大图正确缩小 |

#### 5.2 OCR引擎测试

**测试类**: `TestOCREngineFactory`, `TestTesseractEngine`, `TestFastOCREngine`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 引擎注册 | `test_register_engine` | 新引擎可注册 |
| 引擎创建 | `test_create_known_engine` | 已知引擎可创建 |
| 未知引擎处理 | `test_create_unknown_engine` | 未知引擎抛出异常 |
| 引擎列表 | `test_get_available_engines` | 引擎列表正确 |
| Tesseract可用性检查 | `test_check_tesseract_available_success` | 可用性正确检测 |
| 识别功能 | `test_recognize_success` | 识别功能正常 |
| 空结果处理 | `test_recognize_empty_result` | 空结果正确处理 |
| 详细识别 | `test_recognize_with_details` | 详细识别结果正确 |

#### 5.3 中英文识别测试

**测试用例**:
- 中文文本识别
- 英文文本识别
- 混合文本识别
- 数字识别

**测试覆盖率**:
- `test_ocr.py::TestTesseractEngine::test_score_recognition_chinese`
- `test_ocr.py::TestTesseractEngine::test_score_recognition_mixed`

#### 5.4 模糊图测试

**测试文件**: `test_ocr.py`

**测试方法**:
- 高斯模糊图像预处理
- 对比度增强
- 锐化处理

**测试覆盖率**:
- `test_ocr.py::TestImagePreprocessor` - 预处理增强

#### 5.5 空白图测试

**测试类**: `TestRecognitionScenarios`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 空白图识别 | `test_blank_image_recognition` | 返回空字符串 |

#### 5.6 多行文本测试

**测试用例**:
- 多行文本排版
- 换行保留
- 段落分隔

**测试覆盖率**:
- `test_ocr.py::TestRecognitionScenarios::test_multi_line_image`

---

### 6. 结果弹窗测试

**测试文件**: `test_result_window.py`

#### 6.1 窗口显示测试

**测试类**: `TestResultWindowManager`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 初始化 | `test_initialization` | 窗口管理器正确初始化 |
| 显示成功 | `test_show_result_success` | 结果窗口正确显示 |
| 替换前窗口 | `test_show_result_replaces_previous` | 新窗口替换旧窗口 |
| 异常处理 | `test_show_result_exception_handling` | 异常情况正确处理 |

#### 6.2 复制功能测试

**测试类**: `TestResultWindowScenarios`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 正常复制 | `test_copy_to_clipboard_with_text` | 文本正确复制到剪贴板 |
| 空文本处理 | `test_copy_to_clipboard_empty` | 空文本不操作 |
| 异常处理 | `test_copy_to_clipboard_exception_handling` | 异常情况正确处理 |

#### 6.3 排版测试

**测试用例**:
- 多行文本显示
- 滚动条功能
- 窗口大小配置

**测试覆盖率**:
- `test_result_window.py::TestResultWindowScenarios::test_window_size_configuration`

#### 6.4 关闭功能测试

**测试类**: `TestResultWindowManager`, `TestResultWindow`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 正常关闭 | `test_on_window_close` | 窗口正确关闭 |
| 错误窗口处理 | `test_on_window_close_wrong_window` | 非当前窗口不影响 |
| 关闭异常处理 | `test_on_window_close_exception_handling` | 关闭异常正确处理 |
| 关闭回调 | `test_on_window_close_with_callback` | 关闭时触发回调 |

---

### 7. 线程与稳定性测试

**测试文件**: `test_stability.py`

#### 7.1 线程安全测试

**测试类**: `TestThreadSafety`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 并发快捷键触发 | `test_concurrent_hotkey_triggers` | 并发操作正确处理 |
| 线程池OCR | `test_thread_pool_executor_concurrent_ocr` | 多线程OCR正常 |
| 线程安全计数器 | `test_thread_safe_counter` | 计数器线程安全 |

#### 7.2 内存管理测试

**测试类**: `TestMemoryManagement`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 图像内存清理 | `test_image_memory_cleanup` | 图像内存正确释放 |
| 大图处理 | `test_large_image_processing` | 大图正确缩放 |

#### 7.3 错误恢复测试

**测试类**: `TestErrorRecovery`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| OCR错误恢复 | `test_ocr_recovery_after_error` | OCR失败后可恢复 |
| 截图错误恢复 | `test_screenshot_recovery` | 截图失败后可恢复 |

#### 7.4 性能基准测试

**测试类**: `TestPerformanceBaseline`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 预处理速度 | `test_image_preprocessing_speed` | 预处理速度达标 |
| 并发操作 | `test_concurrent_operations` | 并发操作性能达标 |

#### 7.5 长时间运行测试

**测试类**: `TestLongRunningOperations`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 持续操作 | `test_sustained_operation` | 长时间运行无泄漏 |
| 资源泄漏检测 | `test_resource_leak_detection` | 资源无明显泄漏 |

#### 7.6 边界情况测试

**测试类**: `TestEdgeCases`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 极小图像 | `test_very_small_image` | 小图正确处理 |
| 极大图像 | `test_very_large_image` | 大图正确处理 |
| 多种图像模式 | `test_different_image_modes` | 各种模式正确转换 |

---

### 8. 异常处理测试

**测试文件**: `test_exceptions.py`, `test_config.py`

#### 8.1 异常层次测试

**测试类**: `TestExceptions`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 异常层次结构 | `test_exception_hierarchy` | 继承关系正确 |
| 异常实例 | `test_exception_instances` | 实例关系正确 |

#### 8.2 错误消息测试

**测试类**: `TestExceptionMessages`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 截图错误 | `test_get_error_message_screenshot_error` | 消息正确 |
| Tesseract错误 | `test_get_error_message_tesseract_not_found` | 消息正确 |
| 识别错误 | `test_get_error_message_recognition_error` | 消息正确 |
| 快捷键错误 | `test_get_error_message_hotkey_error` | 消息正确 |
| 未知错误 | `test_get_error_message_unknown_error` | 消息正确 |
| 显示格式 | `test_format_error_for_display` | 格式正确 |
| 调试信息 | `test_format_error_with_traceback` | 调试信息正确 |

#### 8.3 配置错误测试

**测试类**: `TestConfig`

| 测试用例 | 测试方法 | 预期结果 |
|---------|---------|---------|
| 无效Tesseract路径 | `test_set_tesseract_path_invalid` | 抛出FileNotFoundError |
| 回退机制 | `test_get_tesseract_cmd_fallback` | 正确回退到默认值 |

---

## 手动测试指南

### 1. 启动与后台测试

**测试步骤**:
1. 运行 `python main.py`
2. 观察启动提示弹窗
3. 检查系统托盘是否出现图标
4. 打开任务管理器，确认进程持续运行
5. 右键托盘图标，测试各菜单项

**预期结果**:
- 启动时间 < 5秒
- 托盘图标正常显示
- 进程持续运行
- 菜单项功能正常

### 2. 快捷键测试

**测试步骤**:
1. 按下配置的快捷键（默认 Ctrl+Shift+A）
2. 观察是否触发截图
3. 快速连续按下快捷键多次
4. 测试其他程序同时使用相同快捷键

**预期结果**:
- 快捷键正确触发截图
- 快速连续触发不会崩溃
- 快捷键冲突有友好提示

### 3. 截图交互测试

**测试步骤**:
1. 触发截图
2. 框选一个区域
3. 拖动选区调整位置
4. 使用缩放手柄调整大小
5. 按ESC取消
6. 重新截图并完成

**预期结果**:
- 框选区域清晰可见
- 选区移动流畅
- 缩放功能正常
- ESC取消功能正常
- 完成后返回截图结果

### 4. 工具栏标注测试

**测试步骤**:
1. 触发截图并框选区域
2. 选择矩形工具，绘制矩形
3. 选择箭头工具，绘制箭头
4. 选择画笔工具，自由绘制
5. 选择文字工具，添加文字
6. 选择马赛克工具，模糊区域
7. 使用撤销/重做功能
8. 完成截图

**预期结果**:
- 所有标注工具可用
- 标注显示正确
- 撤销/重做功能正常
- 标注应用到最终截图

### 5. OCR识别测试

**测试步骤**:
1. 准备包含中英文的文本区域
2. 截图识别
3. 测试包含数字的文本
4. 测试多行文本
5. 测试模糊图像（可选）
6. 测试空白区域

**预期结果**:
- 中文识别准确
- 英文识别准确
- 数字识别准确
- 多行排版正确
- 空白区域有友好提示

### 6. 结果窗口测试

**测试步骤**:
1. 完成一次截图识别
2. 观察结果窗口
3. 点击"复制全部"按钮
4. 测试右键菜单
5. 测试Ctrl+C快捷键
6. 测试ESC关闭
7. 测试窗口大小调整

**预期结果**:
- 结果正确显示
- 复制功能正常
- 右键菜单可用
- 快捷键功能正常
- 窗口大小可调

### 7. 稳定性测试

**测试步骤**:
1. 连续截图识别10次
2. 快速连续触发快捷键
3. 长时间保持程序运行（30分钟以上）
4. 测试并发操作

**预期结果**:
- 无崩溃
- 无卡死
- 内存使用稳定
- 响应流畅

### 8. 异常场景测试

**测试步骤**:
1. 临时修改Tesseract路径为无效路径
2. 运行程序触发OCR
3. 恢复正确路径
4. 测试无屏幕权限（可选）
5. 测试系统资源不足（可选）

**预期结果**:
- 有友好的错误提示
- 程序不崩溃
- 恢复后可正常使用

---

## 测试覆盖率

### 已实现的测试

| 模块 | 测试文件 | 测试数量 |
|-----|---------|---------|
| 配置模块 | test_config.py | 9 |
| 异常处理 | test_exceptions.py | 11 |
| OCR模块 | test_ocr.py | 28 |
| 截图工具 | test_screenshot.py | 26 |
| 快捷键 | test_hotkey.py | 18 |
| 托盘图标 | test_tray.py | 20 |
| 结果窗口 | test_result_window.py | 16 |
| 主应用 | test_main.py | 12 |
| 稳定性 | test_stability.py | 16 |

**总计: 156个测试用例**

### 需手动测试的功能

1. **启动与后台**:
   - 实际启动时间测量
   - 托盘图标视觉检查
   - 开机自启测试

2. **截图交互**:
   - 实际鼠标操作测试
   - 视觉效果验证

3. **OCR识别**:
   - 实际识别准确率测试
   - 真实图像测试

4. **性能测试**:
   - 实际性能基准测试
   - 资源使用监控

---

## 常见问题

### 1. Tesseract未找到错误

**问题**: 测试时出现 `TesseractNotFoundError`

**解决**:
- 确保已安装Tesseract OCR
- 检查 `config.py` 中的 `TESSERACT_PATH` 配置
- 或设置环境变量

### 2. 测试依赖缺失

**问题**: 运行测试时出现导入错误

**解决**:
```bash
pip install pytest pytest-html
pip install -r requirements.txt
```

### 3. GUI测试限制

**问题**: 部分GUI测试无法在单元测试中完全模拟

**解决**:
- 运行手动测试
- 使用mock模拟GUI组件
- 参考手动测试指南

### 4. 性能测试波动

**问题**: 性能测试结果不稳定

**解决**:
- 多次运行取平均值
- 关闭其他占用资源的程序
- 使用更长的测试时间

---

## 扩展测试

### 添加新测试用例

1. 在对应测试文件中添加测试方法
2. 遵循命名约定 `test_<feature>`
3. 使用pytest fixtures
4. 运行测试验证

### 集成测试

对于需要真实环境的测试:
1. 准备测试图像
2. 配置测试环境
3. 运行完整流程测试
4. 验证最终结果

### 性能基准测试

建立性能基准:
1. 记录当前性能指标
2. 每次修改后对比
3. 监控性能变化

---

## 测试报告

### 生成报告

```bash
# 生成HTML报告
python run_tests.py --html test_report.html

# 或使用pytest
pytest --html=report.html --self-contained-html
```

### 报告内容

- 测试用例总数
- 通过/失败数量
- 失败详情
- 测试执行时间

---

## 最佳实践

1. **编写可维护的测试**:
   - 清晰的测试命名
   - 单一职责原则
   - 适当的注释

2. **使用Mock**:
   - 模拟外部依赖
   - 隔离测试单元
   - 提高测试速度

3. **测试数据管理**:
   - 使用fixtures
   - 避免硬编码
   - 清理测试数据

4. **持续测试**:
   - 每次修改后运行测试
   - 监控测试覆盖率
   - 及时修复失败测试

---

## 版本信息

- 测试框架: pytest
- 测试版本: 1.0.0
- 最后更新: 2026-05-03

---

如有问题或建议，请参考代码注释或联系开发团队。
