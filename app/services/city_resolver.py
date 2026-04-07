# -*- coding: utf-8 -*-
"""Сервис для определения slug города через 2GIS."""
import re
import time
from typing import Optional, Dict
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from app.config import settings, CITIES_DATABASE
# Инвертированный словарь: название -> slug
CITIES_BY_NAME: Dict[str, str] = {
    name.lower(): slug for slug, name in CITIES_DATABASE.items()
}
class CityResolver:
    """Резолвер для определения slug города."""
    
    @staticmethod
    def resolve(city_name: str) -> Optional[str]:
        """
        Определяет slug города по названию.
        
        Сначала ищет в локальной базе, если не найден - 
        использует Selenium для поиска на 2GIS.
        
        Args:
            city_name: Название города (например, "Заинск", "Москва")
            
        Returns:
            Slug города (например, "zainsk", "moscow") или None если не найден
        """
        if not city_name or not city_name.strip():
            return None
        
        city_name = city_name.strip()
        city_name_lower = city_name.lower()
        
        # 1. Проверяем локальную базу по названию
        if city_name_lower in CITIES_BY_NAME:
            return CITIES_BY_NAME[city_name_lower]
        
        # 2. Проверяем, может уже передан slug
        if city_name_lower in CITIES_DATABASE:
            return city_name_lower
        
        # 3. Ищем через Selenium
        return CityResolver._resolve_via_selenium(city_name)
    
    @staticmethod
    def _resolve_via_selenium(city_name: str) -> Optional[str]:
        """Поиск slug города через Selenium."""
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1920,1080")
        options.add_argument(f"user-agent={settings.USER_AGENT}")
        
        driver = None
        try:
            # Попытка использовать remote WebDriver если указан
            if settings.SELENIUM_URL and settings.SELENIUM_URL != "http://localhost:4444/wd/hub":
                driver = webdriver.Remote(
                    command_executor=settings.SELENIUM_URL, 
                    options=options
                )
            else:
                driver = webdriver.Chrome(options=options)
            
            driver.get("https://2gis.ru")
            
            # Сохраняем начальный URL
            start_url = driver.current_url
            
            # Ждем и находим поле поиска
            wait = WebDriverWait(driver, 15)
            search_input = wait.until(
                EC.element_to_be_clickable(
                    (By.CSS_SELECTOR, "input[placeholder='Поиск в 2ГИС']")
                )
            )
            
            # Вводим город
            search_input.send_keys(city_name)
            time.sleep(0.5)
            search_input.send_keys(Keys.ENTER)
            
            # Ожидаем смену URL на страницу города
            def url_changed_to_city(d):
                current = d.current_url
                return current != start_url and "/search/" not in current
            
            try:
                wait.until(url_changed_to_city)
                time.sleep(1.5)  # Даем URL "устояться"
            except Exception:
                pass
            
            final_url = driver.current_url
            
            # Извлекаем slug из URL
            match = re.search(r'2gis\.ru/([^/\?]+)', final_url)
            
            if match:
                city_slug = match.group(1).split('?')[0]
                # Проверяем что это похоже на slug города, а не служебный путь
                if city_slug and city_slug not in ['search', 'firm', 'geo', 'categories']:
                    return city_slug
            
            return None
            
        except Exception as e:
            if settings.DEBUG:
                print(f"Ошибка при резолве города '{city_name}': {e}")
            return None
            
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass
    
    @staticmethod
    def get_city_name(slug: str) -> str:
        """
        Получает название города по slug.
        
        Args:
            slug: Slug города
            
        Returns:
            Название города или сам slug если не найден
        """
        return CITIES_DATABASE.get(slug, slug.title())
    
    @staticmethod
    def is_known_city(city_name: str) -> bool:
        """
        Проверяет, известен ли город в локальной базе.
        
        Args:
            city_name: Название города
            
        Returns:
            True если город есть в базе
        """
        city_name_lower = city_name.lower().strip()
        return (
            city_name_lower in CITIES_BY_NAME or 
            city_name_lower in CITIES_DATABASE
        )
# Singleton instance
city_resolver = CityResolver()