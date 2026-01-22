import os
from dataclasses import dataclass

@dataclass
class BrowserConfig:
    HEADLESS: bool = False
    WINDOW_SIZE: str = "1920,1080"
    BINARY_LOCATION: str = "/usr/bin/firefox"
    USER_AGENT: str = "Mozilla/5.0 (X11; Linux x86_64; rv:100.0) Gecko/20100101 Firefox/100.0"

@dataclass
class ScraperConfig:
    BASE_URL: str = "https://sgavue.unesr.edu.ve/#/"
    DEFAULT_RETRIES: int = 50
    EXPLICIT_WAIT: int = 15
    POLL_FREQUENCY: float = 0.5
    REFRESH_WAIT: int = 3

class Config:
    BROWSER = BrowserConfig()
    SCRAPER = ScraperConfig()
    
    @staticmethod
    def get_tmp_dir(thread_name: str) -> str:
        """Generates a thread-safe temporary directory path."""
        user_home = os.path.expanduser("~")
        safe_name = "".join(x for x in thread_name if x.isalnum())
        return os.path.join(user_home, f"tmp_firefox_{safe_name}")
