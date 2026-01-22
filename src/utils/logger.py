import logging
import sys
import threading

def setup_logger(name: str = __name__) -> logging.Logger:
    """Configures and returns a thread-safe logger instance."""
    logger = logging.getLogger(name)
    
    # Only add handlers if they haven't been added yet to avoid duplicates
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] [%(threadName)s] 🤖 %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
        
    return logger
