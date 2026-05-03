import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageGrab, ImageDraw, ImageFont, ImageFilter
from typing import Optional, Tuple, List, Dict, Any, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from config import Config
import logging
import copy
import math

logger = logging.getLogger(__name__)


class ToolType(Enum):
    SELECT = "select"
    RECTANGLE = "rectangle"
    ARROW = "arrow"
    PENCIL = "pencil"
    TEXT = "text"
    MOSAIC = "mosaic"


class AnnotationType(Enum):
    RECTANGLE = "rectangle"
    ARROW = "arrow"
    PENCIL = "pencil"
    TEXT = "text"
    MOSAIC = "mosaic"


@dataclass
class Annotation:
    type: AnnotationType
    points: List[Tuple[int, int]]
    color: str
    width: int
    text: str = ""
    font_size: int = 16
    mosaic_block: int = 12
    canvas_ids: List[int] = field(default_factory=list)


@dataclass
class SelectionState:
    x1: int = 0
    y1: int = 0
    x2: int = 0
    y2: int = 0
    is_selected: bool = False
    
    @property
    def width(self) -> int:
        return abs(self.x2 - self.x1)
    
    @property
    def height(self) -> int:
        return abs(self.y2 - self.y1)
    
    @property
    def min_x(self) -> int:
        return min(self.x1, self.x2)
    
    @property
    def max_x(self) -> int:
        return max(self.x1, self.x2)
    
    @property
    def min_y(self) -> int:
        return min(self.y1, self.y2)
    
    @property
    def max_y(self) -> int:
        return max(self.y1, self.y2)
    
    def contains(self, x: int, y: int, padding: int = 0) -> bool:
        return (self.min_x - padding <= x <= self.max_x + padding and
                self.min_y - padding <= y <= self.max_y + padding)
    
    def to_tuple(self) -> Tuple[int, int, int, int]:
        return (self.min_x, self.min_y, self.max_x, self.max_y)


class HistoryStack:
    def __init__(self, max_size: int = 50):
        self._stack: List[List[Annotation]] = []
        self._current_index: int = -1
        self._max_size: int = max_size
    
    def push(self, state: List[Annotation]) -> None:
        state_copy = copy.deepcopy(state)
        
        if self._current_index < len(self._stack) - 1:
            self._stack = self._stack[:self._current_index + 1]
        
        self._stack.append(state_copy)
        
        if len(self._stack) > self._max_size:
            self._stack.pop(0)
        else:
            self._current_index += 1
    
    def undo(self) -> Optional[List[Annotation]]:
        if self._current_index > 0:
            self._current_index -= 1
            return copy.deepcopy(self._stack[self._current_index])
        return None
    
    def redo(self) -> Optional[List[Annotation]]:
        if self._current_index < len(self._stack) - 1:
            self._current_index += 1
            return copy.deepcopy(self._stack[self._current_index])
        return None
    
    def can_undo(self) -> bool:
        return self._current_index > 0
    
    def can_redo(self) -> bool:
        return self._current_index < len(self._stack) - 1
    
    def clear(self) -> None:
        self._stack = []
        self._current_index = -1


class ResizeHandle:
    def __init__(self, position: str, size: int = 10):
        self.position = position
        self.size = size
        self.canvas_id: int = None
        self.x: int = 0
        self.y: int = 0
    
    def get_cursor(self) -> str:
        cursors = {
            "nw": "top_left_corner", "n": "top_side", "ne": "top_right_corner",
            "w": "left_side", "e": "right_side",
            "sw": "bottom_left_corner", "s": "bottom_side", "se": "bottom_right_corner"
        }
        return cursors.get(self.position, "cross")
    
    def contains(self, x: int, y: int) -> bool:
        half = self.size
        return (self.x - half <= x <= self.x + half and
                self.y - half <= y <= self.y + half)
    
    def get_rect(self) -> Tuple[int, int, int, int]:
        half = self.size // 2
        return (self.x - half, self.y - half, self.x + half, self.y + half)


class ScreenshotTool:
    ANNOTATION_COLORS = ["#ff0000", "#00ff00", "#0000ff", "#ffff00", "#ff00ff", "#00ffff"]
    DEFAULT_COLOR = "#ff0000"
    DEFAULT_LINE_WIDTH = 3
    DEFAULT_TEXT_SIZE = 16
    DEFAULT_MOSAIC_BLOCK = 12
    
    TOOL_INFO = {
        ToolType.SELECT: ("选择", "选择或调整截图区域"),
        ToolType.RECTANGLE: ("矩形", "绘制矩形框"),
        ToolType.ARROW: ("箭头", "绘制箭头"),
        ToolType.PENCIL: ("画笔", "自由绘制"),
        ToolType.TEXT: ("文字", "添加文字标注"),
        ToolType.MOSAIC: ("马赛克", "模糊敏感区域"),
    }
    
    def __init__(self, parent: Optional[tk.Tk] = None):
        self.parent = parent
        self.root: Optional[tk.Toplevel] = None
        self.canvas: Optional[tk.Canvas] = None
        
        self.screenshot_image: Optional[Image.Image] = None
        self.photo: Optional[ImageTk.PhotoImage] = None
        self.result: Optional[Image.Image] = None
        self._cancelled: bool = False
        
        self.selection = SelectionState()
        self._is_dragging: bool = False
        self._drag_origin_x: int = 0
        self._drag_origin_y: int = 0
        self._drag_mode: Optional[str] = None
        
        self._current_tool: ToolType = ToolType.SELECT
        self._current_color: str = self.DEFAULT_COLOR
        self._line_width: int = self.DEFAULT_LINE_WIDTH
        self._text_size: int = self.DEFAULT_TEXT_SIZE
        self._mosaic_block: int = self.DEFAULT_MOSAIC_BLOCK
        
        self._is_annotating: bool = False
        self._annotation_start: Tuple[int, int] = (0, 0)
        self._temp_annotation_ids: List[int] = []
        self._pencil_points: List[Tuple[int, int]] = []
        
        self._annotations: List[Annotation] = []
        self._history: HistoryStack = HistoryStack()
        
        self._toolbar: Optional[tk.Frame] = None
        self._tool_buttons: Dict[ToolType, tk.Button] = {}
        self._color_buttons: List[tk.Button] = []
        self._undo_button: Optional[tk.Button] = None
        self._redo_button: Optional[tk.Button] = None
        
        self._info_label_id: Optional[int] = None
        self._instruction_label_id: Optional[int] = None
        
        self._selection_rect_id: Optional[int] = None
        self._overlay_ids: List[int] = []
        self._resize_handles: List[ResizeHandle] = []
        self._handle_size: int = 8
        
        self._mouse_x: int = 0
        self._mouse_y: int = 0
        
        self._min_size: int = 20
        self._border_threshold: int = 15
        
        self._text_input_window: Optional[tk.Toplevel] = None
        self._text_input_entry: Optional[tk.Entry] = None
        self._pending_text_pos: Tuple[int, int] = (0, 0)
    
    def capture(self) -> Optional[Image.Image]:
        self.result = None
        self._cancelled = False
        self._annotations = []
        self._history.clear()
        self._current_tool = ToolType.SELECT
        
        try:
            logger.info("Starting screenshot capture...")
            self._capture_screen()
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            messagebox.showerror("截图失败", f"无法捕获屏幕：\n{str(e)}")
            return None
        
        try:
            self._create_screenshot_window()
            
            if self.root:
                logger.info("Entering screenshot window mainloop...")
                self.root.mainloop()
                logger.info("Screenshot window mainloop exited")
                
        except Exception as e:
            logger.error(f"Error in screenshot window: {e}", exc_info=True)
            try:
                if self.root:
                    self.root.destroy()
            except Exception:
                pass
        
        return self.result
    
    def _capture_screen(self) -> None:
        import platform
        if platform.system() == 'Windows':
            try:
                from PIL import ImageGrab
                self.screenshot_image = ImageGrab.grab(all_screens=True)
            except Exception as e:
                logger.warning(f"ImageGrab.grab failed: {e}, trying alternative method")
                self._capture_screen_win32()
        else:
            self.screenshot_image = ImageGrab.grab(all_screens=True)
        
        logger.info(f"Screenshot captured: {self.screenshot_image.size}")
    
    def _capture_screen_win32(self) -> None:
        try:
            import win32gui
            import win32ui
            import win32con
            import win32api
            
            hdesktop = win32gui.GetDesktopWindow()
            left, top, right, bottom = win32gui.GetWindowRect(hdesktop)
            width = right - left
            height = bottom - top
            
            hwndDC = win32gui.GetWindowDC(hdesktop)
            mfcDC = win32ui.CreateDCFromHandle(hwndDC)
            saveDC = mfcDC.CreateCompatibleDC()
            
            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            
            saveDC.SelectObject(saveBitMap)
            
            result = saveDC.BitBlt((0, 0), (width, height), mfcDC, (left, top), win32con.SRCCOPY)
            
            bmpinfo = saveBitMap.GetInfo()
            bmpstr = saveBitMap.GetBitmapBits(True)
            
            self.screenshot_image = Image.frombuffer(
                'RGB',
                (bmpinfo['bmWidth'], bmpinfo['bmHeight']),
                bmpstr, 'raw', 'BGRX', 0, 1
            )
            
            win32gui.DeleteObject(saveBitMap.GetHandle())
            saveDC.DeleteDC()
            mfcDC.DeleteDC()
            win32gui.ReleaseDC(hdesktop, hwndDC)
            
        except Exception as e2:
            logger.error(f"Alternative screenshot method also failed: {e2}")
            raise
    
    def _create_screenshot_window(self) -> None:
        if self.parent:
            self.root = tk.Toplevel(self.parent)
        else:
            self.root = tk.Toplevel()
        
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        self.root.geometry(f"{screen_width}x{screen_height}+0+0")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(cursor="cross")
        
        logger.info(f"Screen size: {screen_width}x{screen_height}")
        
        self.canvas = tk.Canvas(
            self.root,
            width=screen_width,
            height=screen_height,
            highlightthickness=0,
            cursor="cross"
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        try:
            self.photo = ImageTk.PhotoImage(self.screenshot_image)
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo, tags="screenshot")
        except Exception as e:
            logger.error(f"Failed to display screenshot on canvas: {e}")
            messagebox.showerror("错误", f"显示截图失败：\n{str(e)}")
            self._close_window()
            return
        
        self._create_overlay(screen_width, screen_height)
        self._create_labels(screen_width, screen_height)
        self._init_resize_handles()
        self._create_toolbar(screen_width, screen_height)
        self._bind_events()
        
        self._history.push([])
        
        logger.info("Screenshot window created successfully")
    
    def _create_overlay(self, width: int, height: int) -> None:
        self._overlay_ids = []
        overlay_id = self.canvas.create_rectangle(
            0, 0, width, height,
            fill="black",
            stipple="gray25",
            outline="",
            tags="overlay"
        )
        self._overlay_ids.append(overlay_id)
    
    def _create_labels(self, screen_width: int, screen_height: int) -> None:
        self._instruction_label_id = self.canvas.create_text(
            screen_width // 2, 25,
            text="拖动鼠标选择区域 | ESC取消 | 底部工具栏可添加标注",
            fill="white",
            font=("Microsoft YaHei", 14, "bold"),
            tags="instruction"
        )
        
        self._info_label_id = self.canvas.create_text(
            20, screen_height - 80,
            text="鼠标位置: (0, 0)",
            fill="#00ff00",
            font=("Microsoft YaHei", 11, "bold"),
            anchor=tk.NW,
            tags="info_label"
        )
    
    def _init_resize_handles(self) -> None:
        positions = ["nw", "n", "ne", "w", "e", "sw", "s", "se"]
        self._resize_handles = [ResizeHandle(pos, self._handle_size) for pos in positions]
    
    def _create_toolbar(self, screen_width: int, screen_height: int) -> None:
        toolbar_height = 60
        toolbar_width = 850
        toolbar_y = screen_height - toolbar_height - 15
        
        self._toolbar = tk.Frame(
            self.root,
            bg="#2b2b2b",
            relief=tk.RAISED,
            bd=3
        )
        
        toolbar_x = (screen_width - toolbar_width) // 2
        self._toolbar.place(
            x=toolbar_x,
            y=toolbar_y,
            width=toolbar_width,
            height=toolbar_height
        )
        
        left_frame = tk.Frame(self._toolbar, bg="#2b2b2b")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        tk.Label(
            left_frame,
            text="工具:",
            bg="#2b2b2b",
            fg="white",
            font=("Microsoft YaHei", 10)
        ).pack(side=tk.LEFT, padx=5)
        
        tools = [
            (ToolType.SELECT, "⌗", "选择区域"),
            (ToolType.RECTANGLE, "□", "矩形框"),
            (ToolType.ARROW, "➤", "箭头"),
            (ToolType.PENCIL, "✎", "画笔"),
            (ToolType.TEXT, "T", "文字"),
            (ToolType.MOSAIC, "▓", "马赛克"),
        ]
        
        for tool_type, icon, tooltip in tools:
            btn = tk.Button(
                left_frame,
                text=icon,
                font=("Segoe UI Symbol", 16),
                bg="#404040",
                fg="white",
                activebackground="#555555",
                activeforeground="white",
                relief=tk.FLAT,
                padx=12,
                pady=8,
                cursor="hand2",
                command=lambda t=tool_type: self._set_tool(t)
            )
            btn.pack(side=tk.LEFT, padx=3)
            self._tool_buttons[tool_type] = btn
            self._add_tooltip(btn, tooltip)
        
        self._tool_buttons[ToolType.SELECT].config(bg="#0078d4")
        
        sep1 = tk.Frame(self._toolbar, bg="#555555", width=2)
        sep1.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        
        color_frame = tk.Frame(self._toolbar, bg="#2b2b2b")
        color_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        tk.Label(
            color_frame,
            text="颜色:",
            bg="#2b2b2b",
            fg="white",
            font=("Microsoft YaHei", 10)
        ).pack(side=tk.LEFT, padx=5)
        
        for i, color in enumerate(self.ANNOTATION_COLORS):
            btn = tk.Button(
                color_frame,
                text="",
                bg=color,
                width=3,
                height=1,
                relief=tk.RAISED,
                bd=1,
                cursor="hand2",
                command=lambda c=color: self._set_color(c)
            )
            btn.pack(side=tk.LEFT, padx=2)
            self._color_buttons.append(btn)
            if color == self._current_color:
                btn.config(relief=tk.SUNKEN, bd=2)
        
        sep2 = tk.Frame(self._toolbar, bg="#555555", width=2)
        sep2.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        
        history_frame = tk.Frame(self._toolbar, bg="#2b2b2b")
        history_frame.pack(side=tk.LEFT, fill=tk.Y)
        
        self._undo_button = tk.Button(
            history_frame,
            text="↶ 撤销",
            font=("Microsoft YaHei", 10),
            bg="#404040",
            fg="gray",
            activebackground="#555555",
            activeforeground="white",
            relief=tk.FLAT,
            padx=8,
            pady=8,
            cursor="hand2",
            command=self._undo,
            state=tk.DISABLED
        )
        self._undo_button.pack(side=tk.LEFT, padx=3)
        self._add_tooltip(self._undo_button, "撤销 (Ctrl+Z)")
        
        self._redo_button = tk.Button(
            history_frame,
            text="↷ 重做",
            font=("Microsoft YaHei", 10),
            bg="#404040",
            fg="gray",
            activebackground="#555555",
            activeforeground="white",
            relief=tk.FLAT,
            padx=8,
            pady=8,
            cursor="hand2",
            command=self._redo,
            state=tk.DISABLED
        )
        self._redo_button.pack(side=tk.LEFT, padx=3)
        self._add_tooltip(self._redo_button, "重做 (Ctrl+Y)")
        
        sep3 = tk.Frame(self._toolbar, bg="#555555", width=2)
        sep3.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        
        complete_frame = tk.Frame(self._toolbar, bg="#2b2b2b")
        complete_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=10)
        
        cancel_btn = tk.Button(
            complete_frame,
            text="取消 (ESC)",
            font=("Microsoft YaHei", 10),
            bg="#555555",
            fg="white",
            activebackground="#666666",
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            pady=8,
            cursor="hand2",
            command=self._on_escape
        )
        cancel_btn.pack(side=tk.LEFT, padx=5)
        
        complete_btn = tk.Button(
            complete_frame,
            text="✓ 完成截图",
            font=("Microsoft YaHei", 10, "bold"),
            bg="#0078d4",
            fg="white",
            activebackground="#106ebe",
            activeforeground="white",
            relief=tk.FLAT,
            padx=15,
            pady=8,
            cursor="hand2",
            command=self._confirm_selection
        )
        complete_btn.pack(side=tk.LEFT, padx=5)
    
    def _add_tooltip(self, widget: tk.Widget, text: str) -> None:
        def enter(event):
            tooltip = tk.Toplevel(widget)
            tooltip.overrideredirect(True)
            tooltip.attributes("-topmost", True)
            
            x = widget.winfo_rootx() + widget.winfo_width() // 2
            y = widget.winfo_rooty() - 30
            
            tooltip.geometry(f"+{x}+{y}")
            
            label = tk.Label(
                tooltip,
                text=text,
                bg="#ffffe0",
                fg="black",
                font=("Microsoft YaHei", 9),
                relief=tk.SOLID,
                bd=1,
                padx=5,
                pady=2
            )
            label.pack()
            
            widget.tooltip = tooltip
        
        def leave(event):
            if hasattr(widget, 'tooltip'):
                widget.tooltip.destroy()
                del widget.tooltip
        
        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)
    
    def _bind_events(self) -> None:
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<FocusOut>", self._on_focus_out)
        self.root.bind("<Return>", self._on_return_key)
        self.root.bind("<KP_Enter>", self._on_return_key)
        self.root.bind("<Control-z>", lambda e: self._undo())
        self.root.bind("<Control-y>", lambda e: self._redo())
        self.root.bind("<Control-Shift-Z>", lambda e: self._redo())
        
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
    
    def _set_tool(self, tool: ToolType) -> None:
        self._current_tool = tool
        
        for tool_type, btn in self._tool_buttons.items():
            btn.config(bg="#404040" if tool_type != tool else "#0078d4")
        
        cursor = "cross"
        if tool == ToolType.SELECT:
            cursor = "cross"
        elif tool == ToolType.TEXT:
            cursor = "xterm"
        
        self.canvas.configure(cursor=cursor)
    
    def _set_color(self, color: str) -> None:
        self._current_color = color
        
        for btn in self._color_buttons:
            bg = btn.cget("bg")
            if bg == color:
                btn.config(relief=tk.SUNKEN, bd=2)
            else:
                btn.config(relief=tk.RAISED, bd=1)
    
    def _update_undo_redo_buttons(self) -> None:
        if self._undo_button:
            if self._history.can_undo():
                self._undo_button.config(fg="white", state=tk.NORMAL)
            else:
                self._undo_button.config(fg="gray", state=tk.DISABLED)
        
        if self._redo_button:
            if self._history.can_redo():
                self._redo_button.config(fg="white", state=tk.NORMAL)
            else:
                self._redo_button.config(fg="gray", state=tk.DISABLED)
    
    def _on_click(self, event: tk.Event) -> None:
        x, y = event.x, event.y
        self._mouse_x, self._mouse_y = x, y
        
        if self._current_tool == ToolType.SELECT:
            self._handle_select_click(x, y)
        elif self._current_tool == ToolType.TEXT:
            self._start_text_input(x, y)
        else:
            self._start_annotation(x, y)
    
    def _handle_select_click(self, x: int, y: int) -> None:
        if self.selection.is_selected:
            handle = self._get_handle_at(x, y)
            if handle:
                self._drag_mode = handle.position
                self._is_dragging = True
                self._drag_origin_x, self._drag_origin_y = x, y
                return
            
            if self.selection.contains(x, y):
                self._drag_mode = "move"
                self._is_dragging = True
                self._drag_origin_x, self._drag_origin_y = x, y
                return
        
        self.selection.x1 = x
        self.selection.y1 = y
        self.selection.x2 = x
        self.selection.y2 = y
        self._is_dragging = True
        self._drag_mode = "create"
        self.selection.is_selected = False
    
    def _start_annotation(self, x: int, y: int) -> None:
        self._is_annotating = True
        self._annotation_start = (x, y)
        self._temp_annotation_ids = []
        self._pencil_points = [(x, y)]
    
    def _start_text_input(self, x: int, y: int) -> None:
        if self._text_input_window:
            try:
                self._text_input_window.destroy()
            except:
                pass
        
        self._pending_text_pos = (x, y)
        
        self._text_input_window = tk.Toplevel(self.root)
        self._text_input_window.overrideredirect(True)
        self._text_input_window.attributes("-topmost", True)
        
        entry_frame = tk.Frame(self._text_input_window, bg="white", relief=tk.SOLID, bd=2)
        entry_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(
            entry_frame,
            text="输入文字:",
            bg="white",
            fg="black",
            font=("Microsoft YaHei", 9)
        ).pack(side=tk.LEFT, padx=5)
        
        self._text_input_entry = tk.Entry(
            entry_frame,
            font=("Microsoft YaHei", self._text_size),
            bg="white",
            fg="black",
            insertbackground="black",
            relief=tk.FLAT,
            width=20
        )
        self._text_input_entry.pack(side=tk.LEFT, padx=5, pady=5)
        self._text_input_entry.focus_set()
        
        confirm_btn = tk.Button(
            entry_frame,
            text="确定",
            font=("Microsoft YaHei", 9),
            bg="#0078d4",
            fg="white",
            relief=tk.FLAT,
            padx=8,
            cursor="hand2",
            command=self._on_text_confirm
        )
        confirm_btn.pack(side=tk.LEFT, padx=5)
        
        window_width = 350
        window_height = 45
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        pos_x = min(x, screen_width - window_width)
        pos_y = min(y, screen_height - window_height)
        
        self._text_input_window.geometry(f"{window_width}x{window_height}+{pos_x}+{pos_y}")
        
        self._text_input_entry.bind("<Return>", self._on_text_confirm)
        self._text_input_entry.bind("<Escape>", self._on_text_cancel)
    
    def _on_text_confirm(self, event: tk.Event = None) -> None:
        if not self._text_input_entry:
            return
        
        text = self._text_input_entry.get()
        if text.strip():
            annotation = Annotation(
                type=AnnotationType.TEXT,
                points=[self._pending_text_pos],
                color=self._current_color,
                width=self._text_size,
                text=text,
                font_size=self._text_size
            )
            self._add_annotation(annotation)
        
        self._close_text_input()
    
    def _on_text_cancel(self, event: tk.Event = None) -> None:
        self._close_text_input()
    
    def _close_text_input(self) -> None:
        if self._text_input_window:
            try:
                self._text_input_window.destroy()
            except:
                pass
            self._text_input_window = None
            self._text_input_entry = None
    
    def _on_drag(self, event: tk.Event) -> None:
        x, y = event.x, event.y
        self._mouse_x, self._mouse_y = x, y
        
        if self._is_dragging and self._current_tool == ToolType.SELECT:
            self._handle_select_drag(x, y)
        elif self._is_annotating:
            self._handle_annotation_drag(x, y)
        
        self._update_info_label()
    
    def _handle_select_drag(self, x: int, y: int) -> None:
        dx = x - self._drag_origin_x
        dy = y - self._drag_origin_y
        
        if self._drag_mode == "create":
            self.selection.x2 = x
            self.selection.y2 = y
            if self.selection.width >= self._min_size or self.selection.height >= self._min_size:
                self.selection.is_selected = True
        elif self._drag_mode == "move":
            self.selection.x1 += dx
            self.selection.y1 += dy
            self.selection.x2 += dx
            self.selection.y2 += dy
        else:
            self._resize_selection(self._drag_mode, dx, dy)
        
        self._drag_origin_x, self._drag_origin_y = x, y
        self._update_selection_display()
    
    def _resize_selection(self, mode: str, dx: int, dy: int) -> None:
        if mode == "nw":
            self.selection.x1 += dx
            self.selection.y1 += dy
        elif mode == "n":
            self.selection.y1 += dy
        elif mode == "ne":
            self.selection.x2 += dx
            self.selection.y1 += dy
        elif mode == "w":
            self.selection.x1 += dx
        elif mode == "e":
            self.selection.x2 += dx
        elif mode == "sw":
            self.selection.x1 += dx
            self.selection.y2 += dy
        elif mode == "s":
            self.selection.y2 += dy
        elif mode == "se":
            self.selection.x2 += dx
            self.selection.y2 += dy
    
    def _handle_annotation_drag(self, x: int, y: int) -> None:
        for item_id in self._temp_annotation_ids:
            try:
                self.canvas.delete(item_id)
            except:
                pass
        self._temp_annotation_ids = []
        
        if self._current_tool == ToolType.RECTANGLE:
            rect_id = self.canvas.create_rectangle(
                self._annotation_start[0], self._annotation_start[1],
                x, y,
                outline=self._current_color,
                width=self._line_width,
                tags="temp_annotation"
            )
            self._temp_annotation_ids.append(rect_id)
        
        elif self._current_tool == ToolType.ARROW:
            arrow_ids = self._draw_arrow(
                self._annotation_start[0], self._annotation_start[1],
                x, y,
                self._current_color,
                self._line_width
            )
            self._temp_annotation_ids.extend(arrow_ids)
        
        elif self._current_tool == ToolType.PENCIL:
            self._pencil_points.append((x, y))
            if len(self._pencil_points) >= 2:
                points_flat = []
                for p in self._pencil_points:
                    points_flat.extend(p)
                
                line_id = self.canvas.create_line(
                    *points_flat,
                    fill=self._current_color,
                    width=self._line_width,
                    capstyle=tk.ROUND,
                    smooth=True,
                    tags="temp_annotation"
                )
                self._temp_annotation_ids.append(line_id)
        
        elif self._current_tool == ToolType.MOSAIC:
            mosaic_id = self._draw_mosaic_preview(
                self._annotation_start[0], self._annotation_start[1],
                x, y
            )
            if mosaic_id:
                self._temp_annotation_ids.append(mosaic_id)
    
    def _draw_arrow(
        self, 
        x1: int, y1: int, 
        x2: int, y2: int, 
        color: str, 
        width: int
    ) -> List[int]:
        ids = []
        
        line_id = self.canvas.create_line(
            x1, y1, x2, y2,
            fill=color,
            width=width,
            capstyle=tk.ROUND,
            tags="temp_annotation"
        )
        ids.append(line_id)
        
        arrow_length = 15 + width * 3
        arrow_angle = math.pi / 6
        
        angle = math.atan2(y2 - y1, x2 - x1)
        
        arrow_x1 = x2 - arrow_length * math.cos(angle - arrow_angle)
        arrow_y1 = y2 - arrow_length * math.sin(angle - arrow_angle)
        arrow_x2 = x2 - arrow_length * math.cos(angle + arrow_angle)
        arrow_y2 = y2 - arrow_length * math.sin(angle + arrow_angle)
        
        poly_id = self.canvas.create_polygon(
            x2, y2, arrow_x1, arrow_y1, arrow_x2, arrow_y2,
            fill=color,
            outline=color,
            tags="temp_annotation"
        )
        ids.append(poly_id)
        
        return ids
    
    def _draw_mosaic_preview(self, x1: int, y1: int, x2: int, y2: int) -> Optional[int]:
        min_x, max_x = min(x1, x2), max(x1, x2)
        min_y, max_y = min(y1, y2), max(y1, y2)
        
        if max_x - min_x < 5 or max_y - min_y < 5:
            return None
        
        return self.canvas.create_rectangle(
            min_x, min_y, max_x, max_y,
            outline=self._current_color,
            width=2,
            dash=(5, 5),
            stipple="gray25",
            fill="gray",
            tags="temp_annotation"
        )
    
    def _on_release(self, event: tk.Event) -> None:
        x, y = event.x, event.y
        
        if self._is_dragging:
            self._is_dragging = False
            self._drag_mode = None
            if self.selection.width >= self._min_size or self.selection.height >= self._min_size:
                self.selection.is_selected = True
        
        if self._is_annotating:
            self._is_annotating = False
            self._finalize_annotation(x, y)
        
        self._update_selection_display()
        self._update_info_label()
    
    def _finalize_annotation(self, x: int, y: int) -> None:
        for item_id in self._temp_annotation_ids:
            try:
                self.canvas.delete(item_id)
            except:
                pass
        self._temp_annotation_ids = []
        
        annotation = None
        
        if self._current_tool == ToolType.RECTANGLE:
            if abs(x - self._annotation_start[0]) >= 5 or abs(y - self._annotation_start[1]) >= 5:
                annotation = Annotation(
                    type=AnnotationType.RECTANGLE,
                    points=[self._annotation_start, (x, y)],
                    color=self._current_color,
                    width=self._line_width
                )
        
        elif self._current_tool == ToolType.ARROW:
            if abs(x - self._annotation_start[0]) >= 5 or abs(y - self._annotation_start[1]) >= 5:
                annotation = Annotation(
                    type=AnnotationType.ARROW,
                    points=[self._annotation_start, (x, y)],
                    color=self._current_color,
                    width=self._line_width
                )
        
        elif self._current_tool == ToolType.PENCIL:
            if len(self._pencil_points) >= 2:
                annotation = Annotation(
                    type=AnnotationType.PENCIL,
                    points=self._pencil_points.copy(),
                    color=self._current_color,
                    width=self._line_width
                )
        
        elif self._current_tool == ToolType.MOSAIC:
            if abs(x - self._annotation_start[0]) >= 5 or abs(y - self._annotation_start[1]) >= 5:
                annotation = Annotation(
                    type=AnnotationType.MOSAIC,
                    points=[self._annotation_start, (x, y)],
                    color="",
                    width=0,
                    mosaic_block=self._mosaic_block
                )
        
        if annotation:
            self._add_annotation(annotation)
        
        self._pencil_points = []
    
    def _add_annotation(self, annotation: Annotation) -> None:
        self._annotations.append(annotation)
        self._draw_annotation(annotation)
        self._history.push(self._annotations)
        self._update_undo_redo_buttons()
    
    def _draw_annotation(self, annotation: Annotation) -> None:
        annotation.canvas_ids = []
        
        if annotation.type == AnnotationType.RECTANGLE:
            if len(annotation.points) >= 2:
                canvas_id = self.canvas.create_rectangle(
                    annotation.points[0][0], annotation.points[0][1],
                    annotation.points[1][0], annotation.points[1][1],
                    outline=annotation.color,
                    width=annotation.width,
                    tags="annotation"
                )
                annotation.canvas_ids.append(canvas_id)
        
        elif annotation.type == AnnotationType.ARROW:
            if len(annotation.points) >= 2:
                line_id = self.canvas.create_line(
                    annotation.points[0][0], annotation.points[0][1],
                    annotation.points[1][0], annotation.points[1][1],
                    fill=annotation.color,
                    width=annotation.width,
                    capstyle=tk.ROUND,
                    tags="annotation"
                )
                annotation.canvas_ids.append(line_id)
                
                x1, y1 = annotation.points[0]
                x2, y2 = annotation.points[1]
                arrow_length = 15 + annotation.width * 3
                arrow_angle = math.pi / 6
                
                angle = math.atan2(y2 - y1, x2 - x1)
                
                arrow_x1 = x2 - arrow_length * math.cos(angle - arrow_angle)
                arrow_y1 = y2 - arrow_length * math.sin(angle - arrow_angle)
                arrow_x2 = x2 - arrow_length * math.cos(angle + arrow_angle)
                arrow_y2 = y2 - arrow_length * math.sin(angle + arrow_angle)
                
                poly_id = self.canvas.create_polygon(
                    x2, y2, arrow_x1, arrow_y1, arrow_x2, arrow_y2,
                    fill=annotation.color,
                    outline=annotation.color,
                    tags="annotation"
                )
                annotation.canvas_ids.append(poly_id)
        
        elif annotation.type == AnnotationType.PENCIL:
            if len(annotation.points) >= 2:
                points_flat = []
                for p in annotation.points:
                    points_flat.extend(p)
                
                canvas_id = self.canvas.create_line(
                    *points_flat,
                    fill=annotation.color,
                    width=annotation.width,
                    capstyle=tk.ROUND,
                    smooth=True,
                    tags="annotation"
                )
                annotation.canvas_ids.append(canvas_id)
        
        elif annotation.type == AnnotationType.TEXT:
            if annotation.points and annotation.text:
                x, y = annotation.points[0]
                canvas_id = self.canvas.create_text(
                    x, y,
                    text=annotation.text,
                    fill=annotation.color,
                    font=("Microsoft YaHei", annotation.font_size, "bold"),
                    anchor=tk.NW,
                    tags="annotation"
                )
                annotation.canvas_ids.append(canvas_id)
        
        elif annotation.type == AnnotationType.MOSAIC:
            if len(annotation.points) >= 2:
                x1, y1 = annotation.points[0]
                x2, y2 = annotation.points[1]
                min_x, max_x = min(x1, x2), max(x1, x2)
                min_y, max_y = min(y1, y2), max(y1, y2)
                
                try:
                    region = self.screenshot_image.crop((min_x, min_y, max_x, max_y))
                    block_size = annotation.mosaic_block
                    
                    small_width = max(1, region.width // block_size)
                    small_height = max(1, region.height // block_size)
                    
                    small = region.resize(
                        (small_width, small_height),
                        Image.Resampling.NEAREST
                    )
                    mosaic = small.resize(region.size, Image.Resampling.NEAREST)
                    
                    self._mosaic_photo = ImageTk.PhotoImage(mosaic)
                    canvas_id = self.canvas.create_image(
                        min_x, min_y,
                        anchor=tk.NW,
                        image=self._mosaic_photo,
                        tags="annotation"
                    )
                    annotation.canvas_ids.append(canvas_id)
                    
                    border_id = self.canvas.create_rectangle(
                        min_x, min_y, max_x, max_y,
                        outline="gray",
                        width=1,
                        tags="annotation"
                    )
                    annotation.canvas_ids.append(border_id)
                    
                except Exception as e:
                    logger.warning(f"Failed to draw mosaic: {e}")
    
    def _undo(self) -> None:
        previous_state = self._history.undo()
        if previous_state is not None:
            self._annotations = previous_state
            self._redraw_annotations()
            self._update_undo_redo_buttons()
    
    def _redo(self) -> None:
        next_state = self._history.redo()
        if next_state is not None:
            self._annotations = next_state
            self._redraw_annotations()
            self._update_undo_redo_buttons()
    
    def _redraw_annotations(self) -> None:
        self.canvas.delete("annotation")
        
        for annotation in self._annotations:
            self._draw_annotation(annotation)
    
    def _get_handle_at(self, x: int, y: int) -> Optional[ResizeHandle]:
        for handle in self._resize_handles:
            if handle.contains(x, y):
                return handle
        return None
    
    def _update_selection_display(self) -> None:
        if self._selection_rect_id:
            try:
                self.canvas.delete(self._selection_rect_id)
            except:
                pass
        
        for handle in self._resize_handles:
            if handle.canvas_id:
                try:
                    self.canvas.delete(handle.canvas_id)
                except:
                    pass
                handle.canvas_id = None
        
        for overlay_id in self._overlay_ids:
            try:
                self.canvas.delete(overlay_id)
            except:
                pass
        
        if self.selection.is_selected and (self.selection.width >= self._min_size or self.selection.height >= self._min_size):
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            
            x1, y1 = self.selection.min_x, self.selection.min_y
            x2, y2 = self.selection.max_x, self.selection.max_y
            
            self._overlay_ids = []
            
            if x1 > 0:
                overlay = self.canvas.create_rectangle(
                    0, 0, x1, screen_height,
                    fill="black",
                    stipple="gray25",
                    outline="",
                    tags="selection_overlay"
                )
                self._overlay_ids.append(overlay)
            if x2 < screen_width:
                overlay = self.canvas.create_rectangle(
                    x2, 0, screen_width, screen_height,
                    fill="black",
                    stipple="gray25",
                    outline="",
                    tags="selection_overlay"
                )
                self._overlay_ids.append(overlay)
            if y1 > 0:
                overlay = self.canvas.create_rectangle(
                    x1, 0, x2, y1,
                    fill="black",
                    stipple="gray25",
                    outline="",
                    tags="selection_overlay"
                )
                self._overlay_ids.append(overlay)
            if y2 < screen_height:
                overlay = self.canvas.create_rectangle(
                    x1, y2, x2, screen_height,
                    fill="black",
                    stipple="gray25",
                    outline="",
                    tags="selection_overlay"
                )
                self._overlay_ids.append(overlay)
            
            self._selection_rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline="#00ff00",
                width=2,
                tags="selection"
            )
            
            self._update_resize_handles(x1, y1, x2, y2)
    
    def _update_resize_handles(self, x1: int, y1: int, x2: int, y2: int) -> None:
        cx = (x1 + x2) // 2
        cy = (y1 + y2) // 2
        
        handle_positions = {
            "nw": (x1, y1),
            "n": (cx, y1),
            "ne": (x2, y1),
            "w": (x1, cy),
            "e": (x2, cy),
            "sw": (x1, y2),
            "s": (cx, y2),
            "se": (x2, y2),
        }
        
        for handle in self._resize_handles:
            handle.x, handle.y = handle_positions[handle.position]
            rect = handle.get_rect()
            handle.canvas_id = self.canvas.create_rectangle(
                rect[0], rect[1], rect[2], rect[3],
                fill="white",
                outline="#00ff00",
                width=1,
                tags="resize_handle"
            )
    
    def _update_info_label(self) -> None:
        if self.selection.is_selected:
            x1, y1 = self.selection.min_x, self.selection.min_y
            x2, y2 = self.selection.max_x, self.selection.max_y
            w, h = self.selection.width, self.selection.height
            
            text = f"位置: ({x1}, {y1}) - ({x2}, {y2}) | 尺寸: {w} × {h}"
        else:
            text = f"鼠标位置: ({self._mouse_x}, {self._mouse_y})"
        
        try:
            self.canvas.itemconfig(self._info_label_id, text=text)
        except:
            pass
    
    def _on_canvas_motion(self, event: tk.Event) -> None:
        x, y = event.x, event.y
        self._mouse_x, self._mouse_y = x, y
        
        if self._current_tool == ToolType.SELECT and self.selection.is_selected:
            handle = self._get_handle_at(x, y)
            if handle:
                self.canvas.configure(cursor=handle.get_cursor())
            elif self.selection.contains(x, y):
                self.canvas.configure(cursor="fleur")
            else:
                self.canvas.configure(cursor="cross")
        
        self._update_info_label()
    
    def _on_focus_out(self, event: tk.Event) -> None:
        logger.debug("Screenshot window lost focus")
    
    def _on_return_key(self, event: tk.Event) -> None:
        logger.info("Return key pressed")
        self._confirm_selection()
    
    def _on_escape(self, event: tk.Event = None) -> None:
        if self._text_input_window:
            self._close_text_input()
            return
        
        logger.info("Screenshot cancelled by user (ESC)")
        self._cancelled = True
        self.result = None
        self._close_window()
    
    def _confirm_selection(self) -> None:
        self._close_text_input()
        
        if not self.selection.is_selected:
            logger.info("No selection made")
            messagebox.showinfo("提示", "请先选择截图区域\n拖动鼠标框选要截图的区域")
            return
        
        x1, y1, x2, y2 = self.selection.to_tuple()
        
        if self.selection.width < self._min_size or self.selection.height < self._min_size:
            logger.warning("Selection too small")
            messagebox.showwarning("提示", "选择区域太小")
            return
        
        logger.info(f"Cropping screenshot: ({x1}, {y1}) to ({x2}, {y2})")
        
        try:
            self.result = self.screenshot_image.crop((x1, y1, x2, y2))
            
            if self._annotations:
                self.result = self._apply_annotations_to_image(self.result, x1, y1)
            
            logger.info(f"Cropped image size: {self.result.size}")
        except Exception as e:
            logger.error(f"Failed to crop screenshot: {e}")
            messagebox.showerror("错误", f"截图裁剪失败：\n{str(e)}")
            self.result = None
        
        self._close_window()
    
    def _apply_annotations_to_image(
        self, 
        image: Image.Image, 
        offset_x: int, 
        offset_y: int
    ) -> Image.Image:
        result = image.copy()
        draw = ImageDraw.Draw(result)
        
        for annotation in self._annotations:
            if annotation.type == AnnotationType.RECTANGLE:
                if len(annotation.points) >= 2:
                    x1 = annotation.points[0][0] - offset_x
                    y1 = annotation.points[0][1] - offset_y
                    x2 = annotation.points[1][0] - offset_x
                    y2 = annotation.points[1][1] - offset_y
                    draw.rectangle(
                        [x1, y1, x2, y2],
                        outline=annotation.color,
                        width=annotation.width
                    )
            
            elif annotation.type == AnnotationType.ARROW:
                if len(annotation.points) >= 2:
                    x1 = annotation.points[0][0] - offset_x
                    y1 = annotation.points[0][1] - offset_y
                    x2 = annotation.points[1][0] - offset_x
                    y2 = annotation.points[1][1] - offset_y
                    
                    draw.line([x1, y1, x2, y2], fill=annotation.color, width=annotation.width)
                    
                    arrow_length = 15 + annotation.width * 3
                    arrow_angle = math.pi / 6
                    
                    angle = math.atan2(y2 - y1, x2 - x1)
                    
                    arrow_x1 = x2 - arrow_length * math.cos(angle - arrow_angle)
                    arrow_y1 = y2 - arrow_length * math.sin(angle - arrow_angle)
                    arrow_x2 = x2 - arrow_length * math.cos(angle + arrow_angle)
                    arrow_y2 = y2 - arrow_length * math.sin(angle + arrow_angle)
                    
                    draw.polygon(
                        [(x2, y2), (arrow_x1, arrow_y1), (arrow_x2, arrow_y2)],
                        fill=annotation.color
                    )
            
            elif annotation.type == AnnotationType.PENCIL:
                if len(annotation.points) >= 2:
                    points = [
                        (p[0] - offset_x, p[1] - offset_y) 
                        for p in annotation.points
                    ]
                    draw.line(
                        points,
                        fill=annotation.color,
                        width=annotation.width
                    )
            
            elif annotation.type == AnnotationType.TEXT:
                if annotation.points and annotation.text:
                    x = annotation.points[0][0] - offset_x
                    y = annotation.points[0][1] - offset_y
                    try:
                        font = ImageFont.truetype("msyh.ttc", annotation.font_size)
                    except:
                        try:
                            font = ImageFont.truetype("arial.ttf", annotation.font_size)
                        except:
                            font = ImageFont.load_default()
                    
                    draw.text(
                        (x, y),
                        annotation.text,
                        fill=annotation.color,
                        font=font
                    )
            
            elif annotation.type == AnnotationType.MOSAIC:
                if len(annotation.points) >= 2:
                    x1 = max(0, min(annotation.points[0][0], annotation.points[1][0]) - offset_x)
                    y1 = max(0, min(annotation.points[0][1], annotation.points[1][1]) - offset_y)
                    x2 = min(result.width, max(annotation.points[0][0], annotation.points[1][0]) - offset_x)
                    y2 = min(result.height, max(annotation.points[0][1], annotation.points[1][1]) - offset_y)
                    
                    if x2 > x1 and y2 > y1:
                        try:
                            region = result.crop((x1, y1, x2, y2))
                            block_size = annotation.mosaic_block
                            
                            small_width = max(1, region.width // block_size)
                            small_height = max(1, region.height // block_size)
                            
                            small = region.resize(
                                (small_width, small_height),
                                Image.Resampling.NEAREST
                            )
                            mosaic = small.resize(region.size, Image.Resampling.NEAREST)
                            result.paste(mosaic, (x1, y1))
                        except Exception as e:
                            logger.warning(f"Failed to apply mosaic: {e}")
        
        return result
    
    def _close_window(self) -> None:
        logger.info("Closing screenshot window...")
        
        self._close_text_input()
        
        if self.root:
            try:
                self.root.quit()
            except Exception as e:
                logger.warning(f"Error quitting mainloop: {e}")
            
            try:
                self.root.destroy()
            except Exception as e:
                logger.warning(f"Error destroying window: {e}")
            
            self.root = None
            self.canvas = None
            self._toolbar = None
        
        logger.info("Screenshot window closed")


def take_screenshot() -> Optional[Image.Image]:
    tool = ScreenshotTool()
    return tool.capture()
