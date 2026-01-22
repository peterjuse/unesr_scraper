import os
import threading
from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options
from webdriver_manager.firefox import GeckoDriverManager
from ..config.settings import Config
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

class FirefoxDriverFactory:
    """Factory class to create configured Firefox WebDriver instances."""

    @staticmethod
    def create_driver(headless: bool = False) -> webdriver.Firefox:
        """
        Creates and configures a Firefox WebDriver instance.
        
        Args:
            headless: Whether to run the browser in headless mode.
            
        Returns:
            A configured webdriver.Firefox instance.
        """
        thread_name = threading.current_thread().name
        logger.info(f"Initializing Firefox Driver (Headless: {headless})")

        options = Options()
        if headless:
            options.add_argument("--headless")

        # Stability options
        options.set_preference("dom.webdriver.enabled", False)
        options.set_preference('useAutomationExtension', False)
        options.binary_location = Config.BROWSER.BINARY_LOCATION

        # Linux specific options
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument(f"--window-size={Config.BROWSER.WINDOW_SIZE}")

        # Thread-safe TMPDIR configuration
        tmp_path = Config.get_tmp_dir(thread_name)
        os.makedirs(tmp_path, exist_ok=True)
        os.environ["TMPDIR"] = tmp_path
        logger.debug(f"TMPDIR set to: {tmp_path}")

        try:
            # Install driver (cached)
            driver_path = GeckoDriverManager().install()
            service = FirefoxService(executable_path=driver_path)
            
            driver = webdriver.Firefox(service=service, options=options)
            return driver
        except Exception as e:
            logger.error(f"Failed to initialize Firefox driver: {e}")
            raise
