import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageGrab
from typing import Optional, Tuple
from config import Config
import logging

logger = logging.getLogger(__name__)

class ScreenshotTool:
    def __init__(self, parent: Optional[tk.Tk] = None):
        self.parent = parent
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
        self._cancelled: bool = False
        
    def capture(self) -> Optional[Image.Image]:
        self.result = None
        self._cancelled = False
        
        try:
            logger.info("Starting screenshot capture...")
            
            import platform
            if platform.system() == 'Windows':
                try:
                    from PIL import ImageGrab
                    self.screenshot_image = ImageGrab.grab(all_screens=True)
                except Exception as e:
                    logger.warning(f"ImageGrab.grab failed: {e}, trying alternative method")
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
            else:
                self.screenshot_image = ImageGrab.grab(all_screens=True)
                
            logger.info(f"Screenshot captured: {self.screenshot_image.size}")
            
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
    
    def _create_screenshot_window(self):
        if self.parent:
            self.root = tk.Toplevel(self.parent)
        else:
            self.root = tk.Toplevel()
            
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.configure(cursor="cross")
        
        self.root.focus_force()
        self.root.lift()
        
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<Motion>", self._on_motion)
        self.root.bind("<FocusOut>", self._on_focus_out)
        
        try:
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            logger.info(f"Screen size: {screen_width}x{screen_height}")
        except Exception as e:
            logger.error(f"Failed to get screen size: {e}")
            screen_width = 1920
            screen_height = 1080
        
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
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        except Exception as e:
            logger.error(f"Failed to display screenshot on canvas: {e}")
            messagebox.showerror("错误", f"显示截图失败：\n{str(e)}")
            self._close_window()
            return
        
        try:
            self.canvas.create_rectangle(
                0, 0, screen_width, screen_height,
                fill=Config.SCREENSHOT_BG,
                stipple="gray25",
                tags="overlay"
            )
        except Exception as e:
            logger.warning(f"Failed to create overlay: {e}")
        
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.root.bind("<Key>", self._on_key)
        self.root.bind("<Return>", self._on_return_key)
        self.root.bind("<KP_Enter>", self._on_return_key)
        
        try:
            self.instruction = self.canvas.create_text(
                screen_width // 2, 30,
                text="鼠标拖拽选择区域 | ESC取消 | 回车确认",
                fill="white",
                font=("Microsoft YaHei", 14, "bold"),
                tags="instruction"
            )
        except Exception as e:
            logger.warning(f"Failed to create instruction text: {e}")
        
        self.size_label = None
        
        logger.info("Screenshot window created successfully")
        
    def _on_focus_out(self, event: tk.Event):
        logger.debug("Screenshot window lost focus")
        
    def _on_return_key(self, event: tk.Event):
        logger.info("Return key pressed")
        self._confirm_selection()
        
    def _on_click(self, event: tk.Event):
        x, y = event.x, event.y
        logger.debug(f"Click at ({x}, {y})")
        
        if self.rect_id and self._is_in_border(x, y):
            self._resize_mode = self._get_resize_mode(x, y)
            self._is_dragging = True
            self.start_x, self.start_y = x, y
            logger.debug(f"Resize mode: {self._resize_mode}")
            return
        
        self.start_x = x
        self.start_y = y
        self.current_x = x
        self.current_y = y
        self._is_dragging = True
        self._resize_mode = None
        
        if self.rect_id:
            try:
                self.canvas.delete(self.rect_id)
                self.canvas.delete("selection_overlay")
            except Exception as e:
                logger.warning(f"Failed to delete previous selection: {e}")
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
            
        try:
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
        except Exception as e:
            logger.warning(f"Error in _is_in_border: {e}")
            return False
        
    def _get_resize_mode(self, x: int, y: int) -> str:
        if not self.rect_id:
            return "move"
            
        try:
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
        except Exception as e:
            logger.warning(f"Error in _get_resize_mode: {e}")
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
            
        try:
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
        except Exception as e:
            logger.warning(f"Error in _resize_selection: {e}")
            
    def _update_selection(self):
        try:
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
        except Exception as e:
            logger.warning(f"Error in _update_selection: {e}")
        
    def _update_selection_overlay(self, x1: int, y1: int, x2: int, y2: int):
        try:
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
        except Exception as e:
            logger.warning(f"Error in _update_selection_overlay: {e}")
            
    def _update_size_label(self, x1: int, y1: int, x2: int, y2: int):
        try:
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
        except Exception as e:
            logger.warning(f"Error in _update_size_label: {e}")
        
    def _on_key(self, event: tk.Event):
        if event.keysym == "Escape":
            self._on_escape(event)
        elif event.keysym == "Return":
            self._confirm_selection()
            
    def _on_escape(self, event: tk.Event = None):
        logger.info("Screenshot cancelled by user (ESC)")
        self._cancelled = True
        self.result = None
        self._close_window()
        
    def _confirm_selection(self):
        if not self.rect_id:
            logger.info("No selection made, showing warning")
            messagebox.showwarning("提示", "请先选择一个区域")
            return
            
        try:
            coords = self.canvas.coords(self.rect_id)
            if not coords or len(coords) < 4:
                logger.warning("Invalid selection coordinates")
                return
                
            x1, y1, x2, y2 = coords
            
            if abs(x2 - x1) < self._min_size or abs(y2 - y1) < self._min_size:
                logger.warning("Selection too small")
                messagebox.showwarning("提示", "选择区域太小")
                return
                
            left = int(min(x1, x2))
            top = int(min(y1, y2))
            right = int(max(x1, x2))
            bottom = int(max(y1, y2))
            
            logger.info(f"Cropping screenshot: ({left}, {top}) to ({right}, {bottom})")
            
            try:
                self.result = self.screenshot_image.crop((left, top, right, bottom))
                logger.info(f"Cropped image size: {self.result.size}")
            except Exception as e:
                logger.error(f"Failed to crop screenshot: {e}")
                messagebox.showerror("错误", f"截图裁剪失败：\n{str(e)}")
                self.result = None
                
        except Exception as e:
            logger.error(f"Error in _confirm_selection: {e}")
            messagebox.showerror("错误", f"确认选区失败：\n{str(e)}")
            
        self._close_window()
        
    def _close_window(self):
        logger.info("Closing screenshot window...")
        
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
            self.rect_id = None
            
        logger.info("Screenshot window closed")

def take_screenshot() -> Optional[Image.Image]:
    tool = ScreenshotTool()
    return tool.capture()
