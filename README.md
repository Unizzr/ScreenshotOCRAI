# Screenshot OCR Tool

一个轻量级的桌面截图OCR工具，支持实时框选截图、自动文字识别、一键复制结果。

## 功能特性

- 📸 **手动框选截图** - 支持屏幕任意区域框选，实时预览，ESC取消重选
- 🔧 **拖拽调整** - 选择后可拖拽移动区域，八个方向边缘调整大小
- 🚀 **自动OCR识别** - 截图后自动调用Tesseract引擎识别文字
- 🌍 **中英文混合** - 支持中英文混合文本识别
- 📝 **排版还原** - 保留多行文本的原始排版格式
- 📋 **一键复制** - 识别结果一键复制到剪贴板
- ⌨️ **全局快捷键** - `Ctrl+Shift+A` 快速唤起截图功能
- 🖥️ **后台常驻** - 系统托盘运行，不占主界面
- 🔌 **可扩展架构** - 预留OCR引擎扩展接口

## 项目结构

```
ScreenshotOCRAI/
├── main.py              # 主程序入口
├── config.py            # 配置管理
├── screenshot.py        # 截图功能模块
├── ocr.py               # OCR识别模块（抽象工厂模式）
├── result_window.py     # 结果展示窗口
├── hotkey.py            # 全局快捷键管理
├── tray.py              # 系统托盘图标
├── exceptions.py        # 异常类定义
├── logger_config.py     # 日志配置
├── requirements.txt     # Python依赖
└── README.md            # 本说明文件
```

## 安装步骤

### 1. 安装 Python 依赖

```bash
pip install -r requirements.txt
```

依赖说明：
- `Pillow` - 图像处理和截图
- `pytesseract` - Tesseract OCR Python封装
- `pynput` - 全局快捷键监听
- `pywin32` - Windows系统API（仅Windows需要）

### 2. 安装 Tesseract OCR 引擎

#### Windows系统：

1. 下载安装包：https://github.com/UB-Mannheim/tesseract/wiki
2. 运行安装程序，**建议勾选中文语言包**（Chinese (Simplified)）
3. 记住安装路径（默认：`C:\Program Files\Tesseract-OCR\`）

#### 手动安装中文语言包：

如果安装时没有勾选中文语言包：

1. 下载 `chi_sim.traineddata`：https://github.com/tesseract-ocr/tessdata
2. 将文件复制到 Tesseract 的 `tessdata` 目录
   - 默认路径：`C:\Program Files\Tesseract-OCR\tessdata\`

### 3. 配置 Tesseract 路径

工具会自动检测以下路径的 Tesseract：
- `C:\Program Files\Tesseract-OCR\tesseract.exe`
- `C:\Program Files (x86)\Tesseract-OCR\tesseract.exe`
- `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe`

如果安装在其他位置，需要修改 `config.py`：

```python
# config.py
class Config:
    # ...
    # 设置你的 Tesseract 路径
    TESSERACT_PATH = r"D:\Tesseract-OCR\tesseract.exe"
```

## 使用方法

### 启动程序

```bash
python main.py
```

启动后会看到提示窗口，程序会：
- 注册全局快捷键 `Ctrl+Shift+A`
- 在系统托盘显示图标

### 使用截图功能

#### 方式一：全局快捷键

按下 `Ctrl+Shift+A` 即可唤起截图功能。

#### 方式二：系统托盘

1. 右键点击系统托盘图标
2. 选择「截图识别」

### 截图操作说明

进入截图模式后：

| 操作 | 说明 |
|------|------|
| 鼠标拖拽 | 框选截图区域 |
| ESC 键 | 取消截图 |
| Enter/Return | 确认截图 |
| 拖拽选框内部 | 移动整个选框 |
| 拖拽选框边缘 | 八个方向调整大小 |

框选时会显示：
- 绿色选框边框
- 实时尺寸显示（宽 x 高）
- 选中区域高亮，未选中区域半透明遮罩

### 查看识别结果

截图确认后，程序会自动：
1. 进行OCR文字识别
2. 弹出结果窗口

结果窗口功能：
- 显示识别的文字内容
- 显示字符数量
- **「复制全部」按钮** - 一键复制所有文字
- **右键菜单** - 支持复制选中、复制全部、全选
- **快捷键**：`Ctrl+C` 复制全部，`ESC` 关闭窗口

## 配置说明

在 `config.py` 中可以修改以下配置：

```python
class Config:
    # 应用信息
    APP_NAME = "Screenshot OCR Tool"
    VERSION = "1.0.0"
    
    # Tesseract 路径（设置后会覆盖自动检测）
    TESSERACT_PATH = None
    
    # 全局快捷键
    HOTKEY = "<ctrl>+<shift>+a"
    
    # 截图界面配置
    SCREENSHOT_COLOR = "#00ff00"    # 选框颜色
    SCREENSHOT_BG = "black"          # 遮罩颜色
    SCREENSHOT_ALPHA = 0.3           # 遮罩透明度
    
    # 结果窗口配置
    RESULT_WINDOW_SIZE = "600x500"   # 窗口大小
    RESULT_FONT = ("Microsoft YaHei", 11)  # 字体
```

### 快捷键格式说明

`pynput` 库的快捷键格式：
- 修饰键：`<ctrl>`, `<shift>`, `<alt>`, `<cmd>`
- 普通键：`a`, `b`, `1`, `2`, `f1`, `enter`, `space` 等

示例：
- `<ctrl>+<shift>+a` - Ctrl+Shift+A
- `<alt>+s` - Alt+S
- `<ctrl>+<alt>+z` - Ctrl+Alt+Z

## 扩展开发

### 自定义 OCR 引擎

项目采用**抽象工厂模式**设计，可以轻松添加新的OCR引擎。

#### 示例：添加百度OCR引擎

```python
from ocr import OCREngine, OCREngineFactory, register_custom_engine
from PIL import Image
from typing import Dict, Any

class BaiduOCREngine(OCREngine):
    """自定义百度OCR引擎示例"""
    
    def __init__(self, api_key: str, secret_key: str):
        self.api_key = api_key
        self.secret_key = secret_key
        # 初始化百度API客户端...
        
    def recognize(self, image: Image.Image) -> str:
        """实现识别接口"""
        # 调用百度OCR API
        # ...
        return "识别的文本"
        
    def recognize_with_details(self, image: Image.Image) -> Dict[str, Any]:
        """实现带详细信息的识别接口"""
        # 调用百度OCR API，返回详细位置信息
        # ...
        return {
            "text": "识别的文本",
            "raw_text": "原始文本",
            "boxes": [...],  # 文字位置信息
            "engine": "baidu"
        }

# 注册引擎
OCREngineFactory.register_engine("baidu", BaiduOCREngine)
# 或使用便捷函数
register_custom_engine("baidu", BaiduOCREngine)

# 使用自定义引擎
from ocr import recognize_image
text = recognize_image(image, engine="baidu")
```

#### 可用接口

| 方法 | 说明 |
|------|------|
| `OCREngineFactory.register_engine(name, class)` | 注册新引擎 |
| `OCREngineFactory.create(name)` | 创建引擎实例 |
| `OCREngineFactory.get_available_engines()` | 获取所有可用引擎 |
| `register_custom_engine(name, class)` | 便捷注册函数 |

### 事件回调扩展

主程序 `ScreenshotOCRApp` 类支持自定义回调：

```python
from main import ScreenshotOCRApp

class MyApp(ScreenshotOCRApp):
    def _on_hotkey_trigger(self):
        """自定义快捷键触发行为"""
        print("自定义处理...")
        super()._on_hotkey_trigger()
        
    def _show_about(self):
        """自定义关于窗口"""
        # 显示自定义关于窗口
        pass
```

## 常见问题

### Q1: 提示 "Tesseract OCR 引擎未找到"

**解决方法：**
1. 确认已安装 Tesseract OCR
2. 确认已安装中文语言包 `chi_sim.traineddata`
3. 检查 `config.py` 中的路径配置是否正确
4. 将 Tesseract 安装目录添加到系统 PATH 环境变量

### Q2: 快捷键无响应

**可能原因：**
- 快捷键被其他程序占用（如微信、QQ、输入法等）
- 程序没有管理员权限

**解决方法：**
1. 修改 `config.py` 中的 `HOTKEY` 配置
2. 尝试以管理员身份运行程序

### Q3: 识别准确率低

**提高准确率的建议：**
1. 确保截图清晰，文字对比度高
2. 尽量框选纯文字区域，避免复杂背景
3. 字体越大、越标准，识别率越高
4. 对于斜体、艺术字，Tesseract 效果有限

### Q4: 系统托盘不显示图标

**解决方法：**
1. 检查是否安装了 `pystray`：`pip install pystray`
2. 检查系统托盘设置，是否隐藏了图标

### Q5: 多显示器支持

工具使用 `PIL.ImageGrab.grab(all_screens=True)` 支持多显示器。如果遇到问题：
- 确保所有显示器分辨率和缩放设置一致
- 尝试将主显示器设为显示截图的显示器

## 技术栈

- **Python 3.8+**
- **GUI**: tkinter（Python内置）
- **截图**: Pillow (PIL)
- **OCR**: Tesseract + pytesseract
- **快捷键**: pynput
- **系统托盘**: pystray（可选）

## 性能说明

- **截图速度**: 即时（<0.1秒）
- **OCR速度**: 取决于文字数量，通常 1-3 秒
- **内存占用**: 后台运行约 30-50MB
- **CPU占用**: 仅截图和识别时短暂占用

## 更新日志

### v1.0.0 (2026-05-03)
- ✨ 初始版本发布
- 📸 实现手动框选截图功能
- 🔧 支持拖拽移动和边缘调整
- 🚀 集成 Tesseract OCR 引擎
- 🌍 支持中英文混合识别
- 📝 实现排版还原
- ⌨️ 全局快捷键功能
- 🖥️ 系统托盘后台运行
- 🔌 可扩展OCR引擎架构

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！

---

## 快速开始（TL;DR）

1. 安装 Tesseract OCR（含中文语言包）
2. `pip install -r requirements.txt`
3. `python main.py`
4. 按 `Ctrl+Shift+A` 截图
