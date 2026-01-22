import argparse
import logging
from concurrent.futures import ThreadPoolExecutor
from src.services.recovery_service import RecoveryScraper
from src.config.settings import Config
from src.utils.logger import setup_logger

logger = setup_logger()

def start_scraper_thread(email: str, retries: int, headless: bool):
    """Worker function for threads."""
    scraper = RecoveryScraper(email, retries, headless)
    scraper.run()

def main():
    parser = argparse.ArgumentParser(description="Scraper de Recuperación UNESR 🎓")
    parser.add_argument("--email", required=True, type=str, help="Email a recuperar")
    parser.add_argument("--retries", default=Config.SCRAPER.DEFAULT_RETRIES, type=int, help="Intentos por hilo")
    parser.add_argument("--headless", action="store_true", help="Modo sin interfaz gráfica")
    parser.add_argument("--threads", default=1, type=int, help="Número de hilos simultáneos")
    
    args = parser.parse_args()
    
    logger.info(f"Iniciando proceso para: {args.email}")
    logger.info(f"Configuración: Threads={args.threads}, Retries={args.retries}, Headless={args.headless}")

    if args.threads > 1:
        logger.info(f"🚀 Iniciando ejecución paralela con {args.threads} hilos...")
        with ThreadPoolExecutor(max_workers=args.threads) as executor:
            for _ in range(args.threads):
                executor.submit(start_scraper_thread, args.email, args.retries, args.headless)
    else:
        start_scraper_thread(args.email, args.retries, args.headless)

if __name__ == "__main__":
    main()
