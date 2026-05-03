import tkinter as tk
from tkinter import messagebox, scrolledtext
from typing import Optional, Callable
from config import Config
import logging

logger = logging.getLogger(__name__)

class ResultWindowManager:
    def __init__(self, parent: Optional[tk.Tk] = None):
        self.parent = parent
        self._current_window: Optional[tk.Toplevel] = None
        self._is_showing = False
        
    def show_result(self, text: str, title: str = "OCR 识别结果") -> bool:
        logger.info(f"Showing result window, text length: {len(text)}")
        
        try:
            if self._current_window:
                try:
                    self._current_window.destroy()
                except Exception as e:
                    logger.warning(f"Error destroying previous window: {e}")
                    
            self._current_window = tk.Toplevel(self.parent)
            self._is_showing = True
            
            self._create_window(self._current_window, text, title)
            
            return True
            
        except Exception as e:
            logger.error(f"Error showing result window: {e}", exc_info=True)
            return False
            
    def _create_window(self, window: tk.Toplevel, text: str, title: str):
        window.title(title)
        window.geometry(Config.RESULT_WINDOW_SIZE)
        window.minsize(400, 300)
        window.configure(bg="#f5f5f5")
        
        window.attributes("-topmost", True)
        
        self._create_widgets(window, text)
        
        window.protocol("WM_DELETE_WINDOW", lambda: self._on_window_close(window))
        window.bind("<Escape>", lambda e: self._on_window_close(window))
        window.bind("<Control-c>", lambda e: self._copy_to_clipboard(window, text))
        
        window.deiconify()
        window.lift()
        window.focus_force()
        
        logger.info("Result window created")
        
    def _create_widgets(self, window: tk.Toplevel, text: str):
        main_frame = tk.Frame(window, bg="#f5f5f5", padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        header_frame = tk.Frame(main_frame, bg="#f5f5f5")
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = tk.Label(
            header_frame,
            text="识别结果",
            font=("Microsoft YaHei", 14, "bold"),
            bg="#f5f5f5",
            fg="#333333"
        )
        title_label.pack(side=tk.LEFT)
        
        char_count_label = tk.Label(
            header_frame,
            text=f"共 {len(text)} 个字符",
            font=("Microsoft YaHei", 9),
            bg="#f5f5f5",
            fg="#666666"
        )
        char_count_label.pack(side=tk.RIGHT)
        
        text_frame = tk.Frame(main_frame, bg="white", relief=tk.SOLID, bd=1)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        text_widget = scrolledtext.ScrolledText(
            text_frame,
            font=Config.RESULT_FONT,
            bg="white",
            fg="#333333",
            wrap=tk.WORD,
            padx=10,
            pady=10,
            relief=tk.FLAT,
            insertbackground="#333333",
            selectbackground="#0078d4",
            selectforeground="white"
        )
        text_widget.pack(fill=tk.BOTH, expand=True)
        
        text_widget.insert(tk.END, text)
        text_widget.config(state=tk.DISABLED)
        
        window.text_widget = text_widget
        window.result_text = text
        
        self._create_context_menu(window, text_widget)
        
        text_widget.bind("<Button-3>", lambda e: self._show_context_menu(window, e))
        
        button_frame = tk.Frame(main_frame, bg="#f5f5f5")
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        copy_button = tk.Button(
            button_frame,
            text="复制全部 (Ctrl+C)",
            font=("Microsoft YaHei", 10),
            bg="#0078d4",
            fg="white",
            activebackground="#106ebe",
            activeforeground="white",
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor="hand2",
            command=lambda: self._copy_to_clipboard(window, text)
        )
        copy_button.pack(side=tk.LEFT, padx=(0, 10))
        
        close_button = tk.Button(
            button_frame,
            text="关闭 (ESC)",
            font=("Microsoft YaHei", 10),
            bg="#e0e0e0",
            fg="#333333",
            activebackground="#d0d0d0",
            activeforeground="#333333",
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor="hand2",
            command=lambda: self._on_window_close(window)
        )
        close_button.pack(side=tk.LEFT)
        
        copy_status = tk.Label(
            button_frame,
            text="",
            font=("Microsoft YaHei", 9),
            bg="#f5f5f5",
            fg="#28a745"
        )
        copy_status.pack(side=tk.RIGHT)
        window.copy_status = copy_status
        
    def _create_context_menu(self, window: tk.Toplevel, text_widget: scrolledtext.ScrolledText):
        context_menu = tk.Menu(window, tearoff=0)
        context_menu.add_command(
            label="复制", 
            command=lambda: self._copy_selection(window, text_widget)
        )
        context_menu.add_command(
            label="复制全部", 
            command=lambda: self._copy_to_clipboard(window, window.result_text)
        )
        context_menu.add_separator()
        context_menu.add_command(
            label="全选", 
            command=lambda: self._select_all(window, text_widget)
        )
        window.context_menu = context_menu
        
    def _show_context_menu(self, window: tk.Toplevel, event: tk.Event):
        try:
            window.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            window.context_menu.grab_release()
            
    def _copy_selection(self, window: tk.Toplevel, text_widget: scrolledtext.ScrolledText):
        try:
            selected_text = text_widget.get(tk.SEL_FIRST, tk.SEL_LAST)
            if selected_text:
                window.clipboard_clear()
                window.clipboard_append(selected_text)
                self._show_copy_status(window, "已复制选中内容")
                logger.info(f"Copied selection: {len(selected_text)} chars")
        except tk.TclError:
            pass
            
    def _select_all(self, window: tk.Toplevel, text_widget: scrolledtext.ScrolledText):
        text_widget.config(state=tk.NORMAL)
        text_widget.tag_add(tk.SEL, "1.0", tk.END)
        text_widget.mark_set(tk.INSERT, "1.0")
        text_widget.see(tk.INSERT)
        text_widget.config(state=tk.DISABLED)
        
    def _copy_to_clipboard(self, window: tk.Toplevel, text: str) -> None:
        if not text:
            self._show_copy_status(window, "没有可复制的内容")
            return
            
        try:
            window.clipboard_clear()
            window.clipboard_append(text)
            window.update()
            
            self._show_copy_status(window, "✓ 已复制到剪贴板")
            logger.info(f"Copied to clipboard: {len(text)} chars")
            
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            self._show_copy_status(window, "复制失败")
            
    def _show_copy_status(self, window: tk.Toplevel, message: str) -> None:
        if hasattr(window, 'copy_status'):
            window.copy_status.config(text=message)
            window.after(2000, lambda: window.copy_status.config(text=""))
        
    def _on_window_close(self, window: tk.Toplevel) -> None:
        logger.info("Result window closing")
        self._is_showing = False
        
        try:
            window.quit()
            window.destroy()
        except Exception as e:
            logger.error(f"Error closing result window: {e}")
            
        if self._current_window is window:
            self._current_window = None
            
    @property
    def is_showing(self) -> bool:
        return self._is_showing

class ResultWindow:
    def __init__(
        self,
        text: str = "",
        title: str = "OCR 识别结果",
        on_close: Optional[Callable] = None,
        parent: Optional[tk.Tk] = None
    ):
        self.text = text
        self.title = title
        self.on_close = on_close
        self.parent = parent
        self.window: Optional[tk.Toplevel] = None
        self._is_showing = False
        
    def show(self) -> None:
        if self._is_showing:
            logger.warning("Result window already showing")
            return
            
        try:
            self._create_window()
            self._is_showing = True
            self.window.mainloop()
        except Exception as e:
            logger.error(f"Failed to show result window: {e}")
            try:
                root = tk.Tk()
                root.withdraw()
                messagebox.showerror("错误", f"显示结果窗口失败：\n{str(e)}")
                root.destroy()
            except Exception:
                pass
            
    def _create_window(self) -> None:
        if self.parent:
            self.window = tk.Toplevel(self.parent)
        else:
            self.window = tk.Toplevel()
            
        self.window.title(self.title)
        self.window.geometry(Config.RESULT_WINDOW_SIZE)
        self.window.minsize(400, 300)
        self.window.configure(bg="#f5f5f5")
        
        self.window.attributes("-topmost", True)
        
        self._create_widgets()
        
        self.window.protocol("WM_DELETE_WINDOW", self._on_window_close)
        self.window.bind("<Escape>", lambda e: self._on_window_close())
        self.window.bind("<Control-c>", lambda e: self._copy_to_clipboard())
        
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()
        
        logger.info("Result window created")
        
    def _create_widgets(self) -> None:
        main_frame = tk.Frame(self.window, bg="#f5f5f5", padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        header_frame = tk.Frame(main_frame, bg="#f5f5f5")
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = tk.Label(
            header_frame,
            text="识别结果",
            font=("Microsoft YaHei", 14, "bold"),
            bg="#f5f5f5",
            fg="#333333"
        )
        title_label.pack(side=tk.LEFT)
        
        char_count_label = tk.Label(
            header_frame,
            text=f"共 {len(self.text)} 个字符",
            font=("Microsoft YaHei", 9),
            bg="#f5f5f5",
            fg="#666666"
        )
        char_count_label.pack(side=tk.RIGHT)
        
        text_frame = tk.Frame(main_frame, bg="white", relief=tk.SOLID, bd=1)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.text_widget = scrolledtext.ScrolledText(
            text_frame,
            font=Config.RESULT_FONT,
            bg="white",
            fg="#333333",
            wrap=tk.WORD,
            padx=10,
            pady=10,
            relief=tk.FLAT,
            insertbackground="#333333",
            selectbackground="#0078d4",
            selectforeground="white"
        )
        self.text_widget.pack(fill=tk.BOTH, expand=True)
        
        self.text_widget.insert(tk.END, self.text)
        self.text_widget.config(state=tk.DISABLED)
        
        self._create_context_menu()
        self.text_widget.bind("<Button-3>", self._show_context_menu)
        
        button_frame = tk.Frame(main_frame, bg="#f5f5f5")
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        copy_button = tk.Button(
            button_frame,
            text="复制全部 (Ctrl+C)",
            font=("Microsoft YaHei", 10),
            bg="#0078d4",
            fg="white",
            activebackground="#106ebe",
            activeforeground="white",
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor="hand2",
            command=self._copy_to_clipboard
        )
        copy_button.pack(side=tk.LEFT, padx=(0, 10))
        
        close_button = tk.Button(
            button_frame,
            text="关闭 (ESC)",
            font=("Microsoft YaHei", 10),
            bg="#e0e0e0",
            fg="#333333",
            activebackground="#d0d0d0",
            activeforeground="#333333",
            relief=tk.FLAT,
            padx=20,
            pady=8,
            cursor="hand2",
            command=self._on_window_close
        )
        close_button.pack(side=tk.LEFT)
        
        self.copy_status = tk.Label(
            button_frame,
            text="",
            font=("Microsoft YaHei", 9),
            bg="#f5f5f5",
            fg="#28a745"
        )
        self.copy_status.pack(side=tk.RIGHT)
        
    def _create_context_menu(self) -> None:
        self.context_menu = tk.Menu(self.window, tearoff=0)
        self.context_menu.add_command(label="复制", command=self._copy_selection)
        self.context_menu.add_command(label="复制全部", command=self._copy_to_clipboard)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="全选", command=self._select_all)
        
    def _show_context_menu(self, event: tk.Event) -> None:
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()
            
    def _copy_selection(self) -> None:
        try:
            selected_text = self.text_widget.get(tk.SEL_FIRST, tk.SEL_LAST)
            if selected_text:
                self.window.clipboard_clear()
                self.window.clipboard_append(selected_text)
                self._show_copy_status("已复制选中内容")
                logger.info(f"Copied selection: {len(selected_text)} chars")
        except tk.TclError:
            pass
            
    def _select_all(self) -> None:
        self.text_widget.config(state=tk.NORMAL)
        self.text_widget.tag_add(tk.SEL, "1.0", tk.END)
        self.text_widget.mark_set(tk.INSERT, "1.0")
        self.text_widget.see(tk.INSERT)
        self.text_widget.config(state=tk.DISABLED)
        
    def _copy_to_clipboard(self) -> None:
        if not self.text:
            self._show_copy_status("没有可复制的内容")
            return
            
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(self.text)
            self.window.update()
            
            self._show_copy_status("✓ 已复制到剪贴板")
            logger.info(f"Copied to clipboard: {len(self.text)} chars")
            
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            self._show_copy_status("复制失败")
            
    def _show_copy_status(self, message: str) -> None:
        self.copy_status.config(text=message)
        self.copy_status.after(2000, lambda: self.copy_status.config(text=""))
        
    def _on_window_close(self) -> None:
        logger.info("Result window closing")
        self._is_showing = False
        
        if self.on_close:
            try:
                self.on_close()
            except Exception as e:
                logger.error(f"Error in on_close callback: {e}")
                
        if self.window:
            try:
                self.window.quit()
                self.window.destroy()
            except Exception as e:
                logger.error(f"Error destroying result window: {e}")
            self.window = None

def show_result_safe(
    parent: tk.Tk,
    text: str,
    title: str = "OCR 识别结果"
) -> bool:
    manager = ResultWindowManager(parent)
    return manager.show_result(text, title)
