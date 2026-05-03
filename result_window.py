import tkinter as tk
from tkinter import messagebox, scrolledtext
from typing import Optional, Callable
from config import Config
import logging
import threading

logger = logging.getLogger(__name__)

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
            messagebox.showerror("错误", f"显示结果窗口失败：\n{str(e)}")
            
    def _create_window(self) -> None:
        if self.parent:
            self.window = tk.Toplevel(self.parent)
        else:
            self.window = tk.Tk()
            self.window.withdraw()
            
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
        
        self._create_context_menu()
        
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
            self.window.quit()
            self.window.destroy()
            self.window = None

class LoadingWindow:
    def __init__(
        self,
        title: str = "处理中",
        message: str = "正在识别文字，请稍候...",
        parent: Optional[tk.Tk] = None
    ):
        self.title = title
        self.message = message
        self.parent = parent
        self.window: Optional[tk.Toplevel] = None
        self._is_running = False
        
    def show(self) -> None:
        if self._is_running:
            return
            
        try:
            if self.parent:
                self.window = tk.Toplevel(self.parent)
            else:
                self.window = tk.Tk()
                self.window.withdraw()
                
            self._is_running = True
            self._create_window()
            
            if not self.parent:
                self.window.mainloop()
                
        except Exception as e:
            logger.error(f"Failed to show loading window: {e}")
            
    def _create_window(self) -> None:
        self.window.title(self.title)
        self.window.geometry("350x120")
        self.window.resizable(False, False)
        self.window.configure(bg="#f5f5f5")
        
        self.window.attributes("-topmost", True)
        self.window.attributes("-toolwindow", True)
        
        frame = tk.Frame(self.window, bg="#f5f5f5", padx=20, pady=20)
        frame.pack(fill=tk.BOTH, expand=True)
        
        self.label = tk.Label(
            frame,
            text=self.message,
            font=("Microsoft YaHei", 11),
            bg="#f5f5f5",
            fg="#333333"
        )
        self.label.pack(pady=(0, 10))
        
        self.progress = tk.Label(
            frame,
            text="●",
            font=("Microsoft YaHei", 16),
            bg="#f5f5f5",
            fg="#0078d4"
        )
        self.progress.pack()
        
        self._animate_progress()
        
        self.window.deiconify()
        self.window.lift()
        
    def _animate_progress(self) -> None:
        if not self._is_running or not self.window:
            return
            
        current = self.progress.cget("text")
        dots = current.count("●")
        dots = (dots + 1) % 4
        new_text = "●" * (dots + 1)
        self.progress.config(text=new_text)
        
        self.window.after(300, self._animate_progress)
        
    def close(self) -> None:
        self._is_running = False
        
        if self.window:
            try:
                self.window.quit()
                self.window.destroy()
            except Exception as e:
                logger.error(f"Error closing loading window: {e}")
            finally:
                self.window = None

def show_result(
    text: str,
    title: str = "OCR 识别结果",
    on_close: Optional[Callable] = None
) -> None:
    window = ResultWindow(text=text, title=title, on_close=on_close)
    window.show()

def show_error(
    message: str,
    title: str = "错误"
) -> None:
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message)
        root.destroy()
    except Exception as e:
        logger.error(f"Failed to show error dialog: {e}")
        print(f"Error: {message}")

def show_info(
    message: str,
    title: str = "提示"
) -> None:
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo(title, message)
        root.destroy()
    except Exception as e:
        logger.error(f"Failed to show info dialog: {e}")
        print(f"Info: {message}")
