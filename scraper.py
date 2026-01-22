import argparse
import logging
import time
import sys
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from selenium import webdriver
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    UnexpectedAlertPresentException
)
from webdriver_manager.firefox import GeckoDriverManager

# Configuración de Logging para que sepas qué está pasando
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] 🤖 %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

def get_firefox_driver(headless: bool = False) -> webdriver.Firefox:
    """Configura y levanta la instancia del navegador Firefox."""
    options = Options()
    if headless:
        options.add_argument("--headless")
    
    # Opciones para mejorar la estabilidad en conexiones lentas
    options.set_preference("dom.webdriver.enabled", False)
    options.set_preference('useAutomationExtension', False)
    
    # Especificar la ruta del binario de Firefox explícitamente para evitar errores
    options.binary_location = "/usr/bin/firefox"

    # Opciones adicionales para estabilidad en Linux
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    
    # Identificador del hilo actual para logging y paths únicos
    thread_name = threading.current_thread().name
    logger.info(f"[{thread_name}] Levantando Firefox... 🦊 (Headless: {headless})")
    
    # FIX: Configurar TMPDIR único por hilo para evitar colisiones
    user_home = os.path.expanduser("~")
    # Limpiar nombre del hilo para usar en path
    safe_thread_name = "".join(x for x in thread_name if x.isalnum())
    tmp_path = os.path.join(user_home, f"tmp_firefox_{safe_thread_name}")
    os.makedirs(tmp_path, exist_ok=True)
    os.environ["TMPDIR"] = tmp_path
    logger.info(f"[{thread_name}] TMPDIR configurado a: {tmp_path}")

    # Usamos GeckoDriverManager para gestionar el driver automáticamente
    driver_path = GeckoDriverManager().install()
    service = FirefoxService(executable_path=driver_path)
    
    try:
        driver = webdriver.Firefox(service=service, options=options)
    except Exception as e:
        logger.error(f"Error al iniciar Firefox: {e}")
        raise e
        
    return driver

def run_recovery_process(email: str, headless: bool = False, max_retries: int = 50) -> None:
    """
    Intenta realizar el proceso de recuperación de contraseña.
    Si falla por la alerta específica, reintenta.
    """
    driver: Optional[webdriver.Firefox] = None
    url = "https://sgavue.unesr.edu.ve/#/"

    try:
        driver = get_firefox_driver(headless=headless)
        wait = WebDriverWait(driver, 15)  # 15 segundos de espera explicita

        attempt = 1
        while attempt <= max_retries:
            try:
                logger.info(f"🔄 Intento #{attempt} de {max_retries}")
                
                if attempt == 1:
                    logger.info(f"Navegando a {url}")
                    driver.get(url)
                else:
                    logger.info("🔄 Refrescando la página para nuevo intento limpio...")
                    driver.refresh()
                    # Pequeña pausa para asegurar que el navegador procese el refresh
                    time.sleep(3)

                # 1. Esperar y Clic en '¿Olvidaste tu contraseña?'
                logger.info("Buscando botón de recuperación...")
                
                # Buscamos el botón que contiene el texto exacto
                forgot_btn_xpath = "//button[contains(., 'Olvidaste tu contraseña')]"
                
                forgot_btn = wait.until(EC.element_to_be_clickable((By.XPATH, forgot_btn_xpath)))
                # A veces en frameworks JS el click nativo falla si hay overlays, usamos JS execution como fallback
                try:
                    forgot_btn.click()
                except ElementClickInterceptedException:
                    logger.warning("Click interceptado, forzando click con JS...")
                    driver.execute_script("arguments[0].click();", forgot_btn)

                logger.info("Click en 'Olvidaste tu contraseña' realizado ✅")
                
                # Esperamos a que la interfaz cambie (transition de Vue)
                time.sleep(2)

                # 2. Esperar al input del correo
                logger.info("Esperando campo de correo...")
                # Buscamos un input de tipo email o text que sea visible. 
                # En Quasar a veces el input está dentro de estructuras complejas.
                email_input = wait.until(EC.visibility_of_element_located((
                    By.XPATH, "//input[@type='email' or contains(@aria-label, 'email')]"
                )))
                
                email_input.clear()
                email_input.send_keys(email)
                logger.info(f"Correo {email} ingresado 📧")

                # 3. Click en Enviar / Aceptar
                # Buscamos el botón de submit cercano
                submit_btn = driver.find_element(By.XPATH, "//button[contains(., 'Enviar') or contains(., 'Recuperar') or contains(., 'Aceptar')]")
                submit_btn.click()
                logger.info("Formulario enviado, esperando respuesta... ⏳")

                # 4. Análisis del resultado (La parte crítica)
                # Aquí esperamos a ver qué pasa: Alerta de error, Alerta de éxito, o cambio de página.
                
                # Esperamos brevemente para ver si sale una alerta nativa o un modal de Vue/Bootstrap
                time.sleep(2) 

                # Intentar capturar notificaciones de Quasar (Toasts)
                try:
                    notification = driver.find_element(By.CLASS_NAME, "q-notification")
                    notify_text = notification.text.lower()
                    logger.info(f"🔔 Notificación detectada: {notification.text}")
                    
                    if "límite" in notify_text or "error" in notify_text or "superado" in notify_text:
                        logger.error("❌ Límite excedido o error detectado en notificación.")
                        logger.info("Refrescando página para reintentar...")
                        attempt += 1
                        continue
                    elif "enviado" in notify_text or "exitosamente" in notify_text:
                        logger.info(f"🎉 ¡ÉXITO! Mensaje: {notification.text}")
                        break
                except NoSuchElementException:
                    logger.info("No se detectaron notificaciones flotantes.")

                # Chequeo de Alertas del Navegador (Popups JS nativos)
                try:
                    alert = driver.switch_to.alert
                    alert_text = alert.text
                    logger.warning(f"Alerta detectada: {alert_text}")
                    
                    if "límite" in alert_text.lower() or "error" in alert_text.lower():
                        logger.error("❌ Límite excedido o error de conexión detectado.")
                        alert.accept() # Cerramos la alerta
                        logger.info("Refrescando página para reintentar...")
                        attempt += 1
                        continue # Vuelve al inicio del while
                    else:
                        logger.info(f"⚠️ Alerta desconocida (¿Éxito?): {alert_text}")
                        alert.accept()
                        break # Asumimos que algo diferente pasó, terminamos
                except:
                    # Si no hay alerta nativa, buscamos mensajes en el DOM (modales de Vue)
                    pass

                # Si llegamos aquí sin errores obvios, verificamos si cambió la URL o hay mensaje de éxito
                page_source = driver.page_source.lower()
                if "enviado" in page_source or "revisa tu correo" in page_source:
                    logger.info("🎉 ¡ÉXITO! Parece que el correo fue enviado.")
                    break
                
                # Si no pasó nada claro, asumimos fallo de carga y reintentamos
                logger.warning("No se detectó confirmación clara, reintentando...")
                attempt += 1

            except (TimeoutException, NoSuchElementException) as e:
                logger.error(f"⏳ Tiempo de espera agotado o elemento no encontrado: {e}")
                logger.info("La página probablemente no cargó bien. Refrescando...")
                attempt += 1
            except UnexpectedAlertPresentException:
                logger.warning("Alerta inesperada cerró el flujo. Reintentando.")
                attempt += 1
            except Exception as e:
                logger.error(f"💥 Error crítico: {e}")
                # En errores críticos no esperados, quizás quieras pausar o salir
                attempt += 1
        
        if attempt > max_retries:
            logger.error("⛔ Se alcanzó el número máximo de intentos sin éxito.")

    finally:
        if driver:
            logger.info("Cerrando navegador... 👋")
            driver.quit()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scraper de Recuperación UNESR 🎓")
    parser.add_argument("--email", required=True, type=str, help="Email a recuperar")
    parser.add_argument("--retries", default=50, type=int, help="Número máximo de reintentos por hilo")
    parser.add_argument("--headless", action="store_true", help="Ejecutar en modo headless (sin interfaz gráfica)")
    parser.add_argument("--threads", default=1, type=int, help="Número de hilos simultáneos (paralelismo)")
    
    args = parser.parse_args()
    
    if args.threads > 1:
        logger.info(f"🚀 Iniciando ejecución paralela con {args.threads} hilos...")
        with ThreadPoolExecutor(max_workers=args.threads) as executor:
            for i in range(args.threads):
                executor.submit(run_recovery_process, args.email, args.headless, args.retries)
    else:
        run_recovery_process(args.email, args.headless, args.retries)