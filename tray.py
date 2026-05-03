import logging
import threading
from typing import Optional, Callable
from config import Config

try:
    import pystray
    from PIL import Image as PILImage
    PystrayAvailable = True
except ImportError:
    PystrayAvailable = False
    pystray = None
    PILImage = None

logger = logging.getLogger(__name__)

class TrayIcon:
    def __init__(
        self,
        on_screenshot: Optional[Callable] = None,
        on_exit: Optional[Callable] = None,
        on_show_about: Optional[Callable] = None
    ):
        self.on_screenshot = on_screenshot
        self.on_exit = on_exit
        self.on_show_about = on_show_about
        self.icon: Optional[pystray.Icon] = None
        self._thread: Optional[threading.Thread] = None
        self._is_running: bool = False
        
    def _create_menu(self) -> tuple:
        menu_items = []
        
        if self.on_screenshot:
            menu_items.append(
                pystray.MenuItem(
                    "截图识别",
                    self._on_screenshot_click,
                    default=True
                )
            )
            
        menu_items.append(pystray.Menu.SEPARATOR)
        
        if self.on_show_about:
            menu_items.append(
                pystray.MenuItem(
                    "关于",
                    self._on_about_click
                )
            )
            
        menu_items.append(
            pystray.MenuItem(
                "退出",
                self._on_exit_click
            )
        )
        
        return tuple(menu_items)
        
    def _create_icon_image(self):
        if PILImage is None:
            return None
            
        img = PILImage.new('RGB', (64, 64), color='#0078d4')
        
        try:
            from PIL import ImageDraw, ImageFont
            draw = ImageDraw.Draw(img)
            
            try:
                font = ImageFont.truetype("msyh.ttc", 36)
            except:
                font = ImageFont.load_default()
                
            bbox = draw.textbbox((0, 0), "OCR", font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            x = (64 - text_width) // 2
            y = (64 - text_height) // 2
            
            draw.text((x, y), "OCR", fill="white", font=font)
        except Exception as e:
            logger.warning(f"Failed to draw icon text: {e}")
            
        return img
        
    def _on_screenshot_click(self, icon, item):
        logger.info("Tray menu: Screenshot clicked")
        if self.on_screenshot:
            try:
                self.on_screenshot()
            except Exception as e:
                logger.error(f"Error in screenshot callback: {e}")
                
    def _on_about_click(self, icon, item):
        logger.info("Tray menu: About clicked")
        if self.on_show_about:
            try:
                self.on_show_about()
            except Exception as e:
                logger.error(f"Error in about callback: {e}")
                
    def _on_exit_click(self, icon, item):
        logger.info("Tray menu: Exit clicked")
        self.stop()
        
        if self.on_exit:
            try:
                self.on_exit()
            except Exception as e:
                logger.error(f"Error in exit callback: {e}")
                
    def _run_icon(self):
        try:
            icon_image = self._create_icon_image()
            menu = self._create_menu()
            
            self.icon = pystray.Icon(
                "ScreenshotOCR",
                icon_image,
                f"{Config.APP_NAME} {Config.VERSION}",
                menu
            )
            
            self._is_running = True
            logger.info("Tray icon starting...")
            self.icon.run()
            
        except Exception as e:
            logger.error(f"Error running tray icon: {e}")
            self._is_running = False
            
    def start(self) -> bool:
        if not PystrayAvailable:
            logger.warning("pystray not available, tray icon disabled")
            return False
            
        if self._is_running:
            logger.warning("Tray icon already running")
            return False
            
        self._thread = threading.Thread(target=self._run_icon, daemon=True)
        self._thread.start()
        
        return True
        
    def stop(self) -> None:
        if self.icon and self._is_running:
            try:
                self.icon.stop()
            except Exception as e:
                logger.error(f"Error stopping tray icon: {e}")
                
        self._is_running = False
        logger.info("Tray icon stopped")
        
    def show_notification(self, title: str, message: str) -> bool:
        if not self.icon or not self._is_running:
            return False
            
        try:
            self.icon.notify(message, title)
            logger.info(f"Notification shown: {title}")
            return True
        except Exception as e:
            logger.warning(f"Failed to show notification: {e}")
            return False
            
    @property
    def is_running(self) -> bool:
        return self._is_running
        
    @property
    def is_available(self) -> bool:
        return PystrayAvailable

def create_tray_icon(
    on_screenshot: Optional[Callable] = None,
    on_exit: Optional[Callable] = None,
    on_show_about: Optional[Callable] = None
) -> TrayIcon:
    return TrayIcon(
        on_screenshot=on_screenshot,
        on_exit=on_exit,
        on_show_about=on_show_about
    )
