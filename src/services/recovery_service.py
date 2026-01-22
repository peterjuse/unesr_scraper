import time
from typing import Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    UnexpectedAlertPresentException,
    WebDriverException
)

from ..config.settings import Config
from ..core.driver_factory import FirefoxDriverFactory
from ..utils.logger import setup_logger

logger = setup_logger(__name__)

class RecoveryScraper:
    def __init__(self, email: str, max_retries: int = None, headless: bool = False):
        self.email = email
        self.max_retries = max_retries or Config.SCRAPER.DEFAULT_RETRIES
        self.headless = headless
        self.driver: Optional[webdriver.Firefox] = None
        self.wait: Optional[WebDriverWait] = None

    def _init_driver(self):
        self.driver = FirefoxDriverFactory.create_driver(self.headless)
        self.wait = WebDriverWait(self.driver, Config.SCRAPER.EXPLICIT_WAIT)

    def _refresh_page(self):
        """Refreshes the page safely."""
        logger.info("Refrescando la página para nuevo intento limpio... 🔄")
        self.driver.refresh()
        time.sleep(Config.SCRAPER.REFRESH_WAIT)

    def _navigate_to_forgot_password(self):
        """Navigates to the forgot password section."""
        logger.info("Buscando botón de recuperación...")
        forgot_btn_xpath = "//button[contains(., 'Olvidaste tu contraseña')]"
        forgot_btn = self.wait.until(EC.element_to_be_clickable((By.XPATH, forgot_btn_xpath)))
        
        try:
            forgot_btn.click()
        except ElementClickInterceptedException:
            logger.warning("Click interceptado, forzando click con JS...")
            self.driver.execute_script("arguments[0].click();", forgot_btn)
            
        logger.info("Acceso a sección de recuperación completado ✅")
        time.sleep(1) # Small animation wait

    def _fill_email_form(self):
        """Fills and submits the email form."""
        logger.info("Esperando campo de correo...")
        email_input = self.wait.until(EC.visibility_of_element_located((
            By.XPATH, "//input[@type='email' or contains(@aria-label, 'email')]"
        )))
        
        email_input.clear()
        email_input.send_keys(self.email)
        logger.info(f"Correo {self.email} ingresado 📧")

        submit_btn = self.driver.find_element(
            By.XPATH, 
            "//button[contains(., 'Enviar') or contains(., 'Recuperar') or contains(., 'Aceptar')]"
        )
        submit_btn.click()
        logger.info("Formulario enviado 📤")

    def _check_results(self) -> bool:
        """
        Analyzes the result of the submission.
        Returns:
            bool: True if success, False if retry needed.
        """
        time.sleep(2) # Wait for response/animations
        
        # 1. Check Quasar Notifications
        try:
            notification = self.driver.find_element(By.CLASS_NAME, "q-notification")
            notify_text = notification.text.lower()
            logger.info(f"🔔 Notificación: {notification.text}")
            
            if any(x in notify_text for x in ["límite", "error", "superado"]):
                logger.error("❌ Error/Límite detectado en notificación.")
                return False
            elif any(x in notify_text for x in ["enviado", "exitosamente", "éxito"]):
                logger.info(f"🎉 ¡ÉXITO! Mensaje confirmado: {notification.text}")
                return True
        except NoSuchElementException:
            pass

        # 2. Check Native Alerts
        try:
            alert = self.driver.switch_to.alert
            alert_text = alert.text.lower()
            logger.warning(f"Alerta nativa: {alert.text}")
            alert.accept()
            
            if any(x in alert_text for x in ["límite", "error"]):
                return False
            # If unknown alert, might be success, but let's assume unknown for now or implement stricter checks
        except:
            pass
            
        # 3. Check Page Source for text
        page_source = self.driver.page_source.lower()
        if "enviado" in page_source or "revisa tu correo" in page_source:
             logger.info("🎉 ¡ÉXITO! Confirmación encontrada en el texto de la página.")
             return True

        logger.warning("No se detectó confirmación clara, asumiendo fallo temporal.")
        return False

    def run(self):
        """Executes the recovery process loop."""
        try:
            self._init_driver()
            url = Config.SCRAPER.BASE_URL
            
            attempt = 1
            while attempt <= self.max_retries:
                try:
                    logger.info(f"🔄 Intento #{attempt} de {self.max_retries}")
                    
                    if attempt == 1:
                        logger.info(f"Navegando a {url}")
                        self.driver.get(url)
                    else:
                        self._refresh_page()

                    self._navigate_to_forgot_password()
                    time.sleep(2) # Transition wait
                    self._fill_email_form()
                    
                    if self._check_results():
                        logger.info("✅ Proceso terminado exitosamente.")
                        break
                        
                    attempt += 1

                except (TimeoutException, NoSuchElementException) as e:
                    logger.error(f"⏳ Tiempo agotado o elemento no encontrado. Reintentando...")
                    attempt += 1
                except UnexpectedAlertPresentException:
                    logger.warning("Alerta inesperada interrumpió el flujo. Reintentando...")
                    attempt += 1
                except Exception as e:
                    logger.critical(f"💥 Error crítico en intento #{attempt}: {str(e)}")
                    attempt += 1
            
            if attempt > self.max_retries:
                logger.error("⛔ Se alcanzó el número máximo de intentos sin éxito.")

        except Exception as e:
            logger.critical(f"Fallo fatal en el servicio: {e}")
        finally:
            if self.driver:
                logger.info("Cerrando navegador... 👋")
                self.driver.quit()
