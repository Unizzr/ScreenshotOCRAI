import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageGrab
from typing import Optional, Tuple
from config import Config
import logging

logger = logging.getLogger(__name__)

class ScreenshotTool:
    def __init__(self):
        self.root: Optional[tk.Toplevel] = None
        self.start_x: int = 0
        self.start_y: int = 0
        self.current_x: int = 0
        self.current_y: int = 0
        self.rect_id: Optional[int] = None
        self.canvas: Optional[tk.Canvas] = None
        self.screenshot_image: Optional[Image.Image] = None
        self.result: Optional[Image.Image] = None
        self._is_dragging: bool = False
        self._resize_mode: Optional[str] = None
        self._min_size: int = 20
        self._border_size: int = 8
        
    def capture(self) -> Optional[Image.Image]:
        self.result = None
        
        try:
            logger.info("Starting screenshot capture...")
            self.screenshot_image = ImageGrab.grab(all_screens=True)
            logger.info(f"Screenshot captured: {self.screenshot_image.size}")
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            messagebox.showerror("截图失败", f"无法捕获屏幕：\n{str(e)}")
            return None
        
        self._create_screenshot_window()
        self.root.mainloop()
        
        return self.result
    
    def _create_screenshot_window(self):
        self.root = tk.Toplevel()
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.configure(cursor="cross")
        
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<Motion>", self._on_motion)
        
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        self.canvas = tk.Canvas(
            self.root,
            width=screen_width,
            height=screen_height,
            highlightthickness=0,
            cursor="cross"
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        self.photo = ImageTk.PhotoImage(self.screenshot_image)
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        
        self.canvas.create_rectangle(
            0, 0, screen_width, screen_height,
            fill=Config.SCREENSHOT_BG,
            stipple="gray25",
            tags="overlay"
        )
        
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.root.bind("<Key>", self._on_key)
        
        self.instruction = self.canvas.create_text(
            screen_width // 2, 30,
            text="鼠标拖拽选择区域 | ESC取消 | 回车确认",
            fill="white",
            font=("Microsoft YaHei", 14, "bold"),
            tags="instruction"
        )
        
        self.size_label = None
        
    def _on_click(self, event: tk.Event):
        x, y = event.x, event.y
        
        if self.rect_id and self._is_in_border(x, y):
            self._resize_mode = self._get_resize_mode(x, y)
            self._is_dragging = True
            self.start_x, self.start_y = x, y
            return
        
        self.start_x = x
        self.start_y = y
        self.current_x = x
        self.current_y = y
        self._is_dragging = True
        self._resize_mode = None
        
        if self.rect_id:
            self.canvas.delete(self.rect_id)
            self.canvas.delete("selection_overlay")
            self.rect_id = None
            
    def _on_drag(self, event: tk.Event):
        if not self._is_dragging:
            return
        
        x, y = event.x, event.y
        
        if self._resize_mode and self.rect_id:
            self._resize_selection(x, y)
        else:
            self.current_x = x
            self.current_y = y
            self._update_selection()
            
    def _on_release(self, event: tk.Event):
        self._is_dragging = False
        self._resize_mode = None
        
    def _on_motion(self, event: tk.Event):
        pass
        
    def _on_canvas_motion(self, event: tk.Event):
        x, y = event.x, event.y
        
        if self.rect_id:
            if self._is_in_border(x, y):
                cursor = self._get_cursor_for_mode(self._get_resize_mode(x, y))
                self.canvas.configure(cursor=cursor)
            else:
                self.canvas.configure(cursor="fleur")
        else:
            self.canvas.configure(cursor="cross")
            
    def _is_in_border(self, x: int, y: int) -> bool:
        if not self.rect_id:
            return False
            
        coords = self.canvas.coords(self.rect_id)
        if not coords or len(coords) < 4:
            return False
            
        x1, y1, x2, y2 = coords
        border = self._border_size
        
        return (
            (x <= x1 + border and x >= x1 - border) or
            (x >= x2 - border and x <= x2 + border) or
            (y <= y1 + border and y >= y1 - border) or
            (y >= y2 - border and y <= y2 + border)
        )
        
    def _get_resize_mode(self, x: int, y: int) -> str:
        if not self.rect_id:
            return "move"
            
        coords = self.canvas.coords(self.rect_id)
        x1, y1, x2, y2 = coords
        border = self._border_size
        
        on_left = x <= x1 + border
        on_right = x >= x2 - border
        on_top = y <= y1 + border
        on_bottom = y >= y2 - border
        
        if on_left and on_top:
            return "nw"
        elif on_right and on_top:
            return "ne"
        elif on_left and on_bottom:
            return "sw"
        elif on_right and on_bottom:
            return "se"
        elif on_left:
            return "w"
        elif on_right:
            return "e"
        elif on_top:
            return "n"
        elif on_bottom:
            return "s"
        else:
            return "move"
            
    def _get_cursor_for_mode(self, mode: str) -> str:
        cursors = {
            "nw": "top_left_corner",
            "ne": "top_right_corner",
            "sw": "bottom_left_corner",
            "se": "bottom_right_corner",
            "n": "top_side",
            "s": "bottom_side",
            "w": "left_side",
            "e": "right_side",
            "move": "fleur"
        }
        return cursors.get(mode, "cross")
        
    def _resize_selection(self, x: int, y: int):
        if not self.rect_id:
            return
            
        coords = self.canvas.coords(self.rect_id)
        x1, y1, x2, y2 = coords
        dx = x - self.start_x
        dy = y - self.start_y
        
        new_x1, new_y1, new_x2, new_y2 = x1, y1, x2, y2
        
        if self._resize_mode == "move":
            new_x1 = x1 + dx
            new_y1 = y1 + dy
            new_x2 = x2 + dx
            new_y2 = y2 + dy
        elif self._resize_mode == "w":
            new_x1 = max(0, x1 + dx)
        elif self._resize_mode == "e":
            new_x2 = x2 + dx
        elif self._resize_mode == "n":
            new_y1 = max(0, y1 + dy)
        elif self._resize_mode == "s":
            new_y2 = y2 + dy
        elif self._resize_mode == "nw":
            new_x1 = max(0, x1 + dx)
            new_y1 = max(0, y1 + dy)
        elif self._resize_mode == "ne":
            new_x2 = x2 + dx
            new_y1 = max(0, y1 + dy)
        elif self._resize_mode == "sw":
            new_x1 = max(0, x1 + dx)
            new_y2 = y2 + dy
        elif self._resize_mode == "se":
            new_x2 = x2 + dx
            new_y2 = y2 + dy
            
        if abs(new_x2 - new_x1) >= self._min_size and abs(new_y2 - new_y1) >= self._min_size:
            self.start_x, self.start_y = x, y
            self.canvas.coords(self.rect_id, new_x1, new_y1, new_x2, new_y2)
            self._update_selection_overlay(new_x1, new_y1, new_x2, new_y2)
            self._update_size_label(new_x1, new_y1, new_x2, new_y2)
            
    def _update_selection(self):
        x1, y1 = min(self.start_x, self.current_x), min(self.start_y, self.current_y)
        x2, y2 = max(self.start_x, self.current_x), max(self.start_y, self.current_y)
        
        if x2 - x1 < self._min_size or y2 - y1 < self._min_size:
            return
            
        if self.rect_id:
            self.canvas.coords(self.rect_id, x1, y1, x2, y2)
        else:
            self.rect_id = self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline=Config.SCREENSHOT_COLOR,
                width=2,
                tags="selection"
            )
            
        self._update_selection_overlay(x1, y1, x2, y2)
        self._update_size_label(x1, y1, x2, y2)
        
    def _update_selection_overlay(self, x1: int, y1: int, x2: int, y2: int):
        self.canvas.delete("selection_overlay")
        
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        overlay_fill = Config.SCREENSHOT_BG
        
        if x1 > 0:
            self.canvas.create_rectangle(
                0, 0, x1, screen_height,
                fill=overlay_fill,
                stipple="gray25",
                outline="",
                tags="selection_overlay"
            )
        if x2 < screen_width:
            self.canvas.create_rectangle(
                x2, 0, screen_width, screen_height,
                fill=overlay_fill,
                stipple="gray25",
                outline="",
                tags="selection_overlay"
            )
        if y1 > 0:
            self.canvas.create_rectangle(
                x1, 0, x2, y1,
                fill=overlay_fill,
                stipple="gray25",
                outline="",
                tags="selection_overlay"
            )
        if y2 < screen_height:
            self.canvas.create_rectangle(
                x1, y2, x2, screen_height,
                fill=overlay_fill,
                stipple="gray25",
                outline="",
                tags="selection_overlay"
            )
            
    def _update_size_label(self, x1: int, y1: int, x2: int, y2: int):
        if self.size_label:
            self.canvas.delete(self.size_label)
            
        width = abs(x2 - x1)
        height = abs(y2 - y1)
        
        label_y = min(y1 - 25, self.root.winfo_screenheight() - 50)
        if label_y < 0:
            label_y = y2 + 5
            
        self.size_label = self.canvas.create_text(
            (x1 + x2) // 2, label_y,
            text=f"{width} x {height}",
            fill=Config.SCREENSHOT_COLOR,
            font=("Microsoft YaHei", 10, "bold"),
            tags="size_label"
        )
        
    def _on_key(self, event: tk.Event):
        if event.keysym == "Escape":
            self._on_escape(event)
        elif event.keysym == "Return":
            self._confirm_selection()
            
    def _on_escape(self, event: tk.Event):
        logger.info("Screenshot cancelled by user")
        self.result = None
        self._close_window()
        
    def _confirm_selection(self):
        if not self.rect_id:
            messagebox.showwarning("提示", "请先选择一个区域")
            return
            
        coords = self.canvas.coords(self.rect_id)
        if not coords or len(coords) < 4:
            return
            
        x1, y1, x2, y2 = coords
        
        if abs(x2 - x1) < self._min_size or abs(y2 - y1) < self._min_size:
            messagebox.showwarning("提示", "选择区域太小")
            return
            
        left = int(min(x1, x2))
        top = int(min(y1, y2))
        right = int(max(x1, x2))
        bottom = int(max(y1, y2))
        
        try:
            logger.info(f"Cropping screenshot: ({left}, {top}) to ({right}, {bottom})")
            self.result = self.screenshot_image.crop((left, top, right, bottom))
            logger.info(f"Cropped image size: {self.result.size}")
        except Exception as e:
            logger.error(f"Failed to crop screenshot: {e}")
            messagebox.showerror("错误", f"截图裁剪失败：\n{str(e)}")
            self.result = None
            
        self._close_window()
        
    def _close_window(self):
        if self.root:
            self.root.quit()
            self.root.destroy()
            self.root = None
            self.canvas = None
            self.rect_id = None
            
def take_screenshot() -> Optional[Image.Image]:
    tool = ScreenshotTool()
    return tool.capture()
