# -*- coding: utf-8 -*-
"""Сервис парсинга 2GIS."""

import re
import math
import time
import random
import uuid
from typing import Optional, Callable, List, Set
from urllib.parse import quote, urljoin

from selenium import webdriver
import undetected_chromedriver as uc
from selenium_stealth import stealth
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from app.config import settings, CITIES_DATABASE, SEARCH_URL_TEMPLATE
from app.models.domain import (
    FirmData, SocialLinks, ParseProgress, ParseRequest,
    ParseResult, TaskStatus, SocialNetwork
)
from app.utils.helpers import TextCleaner, UrlExtractor


# Тип callback-функции для отчёта о прогрессе
ProgressCallback = Callable[[ParseProgress], None]

# Максимальное количество страниц подряд с дубликатами перед остановкой
MAX_CONSECUTIVE_DUPLICATE_PAGES = 10


class WebDriverFactory:
    """Фабрика для создания WebDriver."""

    @staticmethod
    def create():
        """Создание WebDriver (локальный или удалённый)."""
        import logging
        logger = logging.getLogger(__name__)
        
        # Если указан SELENIUM_URL - используем удалённый Selenium
        if settings.SELENIUM_URL and settings.SELENIUM_URL != "http://localhost:4444/wd/hub":
            logger.info(f"Подключение к удалённому Selenium: {settings.SELENIUM_URL}")
            
            options = webdriver.ChromeOptions()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_argument('--disable-infobars')
            options.add_argument('--disable-extensions')
            options.add_argument('--window-size=1920,1080')
            options.add_argument(f'user-agent={settings.USER_AGENT}')
            
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            if settings.HEADLESS:
                options.add_argument('--headless=new')
            
            try:
                driver = webdriver.Remote(
                    command_executor=settings.SELENIUM_URL,
                    options=options
                )
                logger.info("WebDriver создан успешно")
                
                # Маскировка через CDP
                try:
                    driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                        'source': '''
                            Object.defineProperty(navigator, 'webdriver', {
                                get: () => undefined
                            });
                        '''
                    })
                    logger.info("CDP маскировка применена")
                except Exception as e:
                    logger.warning(f"CDP не поддерживается: {e}")
                    
            except Exception as e:
                logger.error(f"Ошибка создания WebDriver: {e}")
                raise
            
        else:
            # Локальный запуск с undetected-chromedriver
            logger.info("Локальный запуск с undetected-chromedriver")
            
            options = uc.ChromeOptions()
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-gpu')
            options.add_argument('--disable-popup-blocking')
            options.add_argument('--start-maximized')
            
            driver = uc.Chrome(
                options=options,
                use_subprocess=False,
                headless=False,
                version_main=None
            )
            
            import time
            time.sleep(2)

        try:
            driver.maximize_window()
        except Exception:
            pass

        return driver        

class CitySlugResolver:
    """Класс для получения slug города через 2GIS."""
    
    @staticmethod
    def get_city_slug(city_name: str) -> Optional[str]:
        """
        Получение slug города.
        Сначала проверяет CITIES_DATABASE, если не найдено - ищет через Selenium.
        """
        # Проверяем, есть ли город в базе (ищем по названию)
        for slug, name in CITIES_DATABASE.items():
            if name.lower() == city_name.lower():
                return slug
        
        # Если не нашли - ищем через Selenium
        return CitySlugResolver._search_city_slug(city_name)
    
    @staticmethod
    def _search_city_slug(city_name: str) -> Optional[str]:
        """Поиск slug города через 2GIS с помощью Selenium."""
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--window-size=1920,1080")
        options.add_argument(f"user-agent={settings.USER_AGENT}")
        
        driver = webdriver.Chrome(options=options)
        
        try:
            driver.get("https://2gis.ru")
            start_url = driver.current_url
            
            # Ждем и находим поле поиска
            wait = WebDriverWait(driver, 15)
            search_input = wait.until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, "input[placeholder='Поиск в 2ГИС']"))
            )
            
            # Вводим город
            search_input.send_keys(city_name)
            time.sleep(0.5)
            search_input.send_keys(Keys.ENTER)
            
            # Ожидание смены URL
            def url_changed_to_city(d):
                current = d.current_url
                return current != start_url and "/search/" not in current
            
            try:
                wait.until(url_changed_to_city)
                time.sleep(1.5)
            except TimeoutException:
                pass
            
            final_url = driver.current_url
            
            # Извлекаем slug города из URL
            match = re.search(r'2gis\.ru/([^/]+)', final_url)
            
            if match:
                city_slug = match.group(1).split('?')[0]
                return city_slug
            
            return None
            
        except Exception as e:
            if settings.DEBUG:
                print(f"Ошибка поиска slug для города {city_name}: {e}")
            return None
        finally:
            driver.quit()


class FirmScraper:
    """Скрапер данных фирмы."""
    
    def __init__(self, driver: webdriver.Chrome):
        self.driver = driver
        self.cleaner = TextCleaner()
    
    def scrape(self, firm_url: str, city_name: str) -> FirmData:
        """Сбор данных о фирме."""
        firm = FirmData(city=city_name, source_url=firm_url)
        
        try:
            self.driver.get(firm_url)
            
            self._click_show_phones()
            firm.address = self._get_address()
            firm.schedule = self._get_schedule()
            firm.phones = self._get_phones()
            firm.email = self._get_email()
            firm.website = self._get_website()
            firm.social = self._get_social_links()
            firm.info = self._get_info()
            
        except Exception as e:
            if settings.DEBUG:
                print(f"Ошибка при сборе фирмы {firm_url}: {e}")
        
        return firm
    
    def _click_show_phones(self) -> None:
        """Клик по кнопке показа телефонов."""
        try:
            button = WebDriverWait(self.driver, 6).until(
                EC.presence_of_element_located((By.CLASS_NAME, '_1tkj2hw'))
            )
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", button
            )
            self.driver.execute_script("arguments[0].click();", button)
        except TimeoutException:
            pass
    
    def _get_address(self) -> str:
        """Получение адреса."""
        try:
            element = WebDriverWait(self.driver, settings.ELEMENT_TIMEOUT).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, 'span._wrdavn a._2lcm958')
                )
            )
            return self.cleaner.clean(element.text)
        except TimeoutException:
            return ""
    
    def _get_schedule(self) -> str:
        """Получение расписания."""
        try:
            element = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CLASS_NAME, '_ksc2xc'))
            )
            return self.cleaner.clean(
                self.driver.execute_script("return arguments[0].innerText;", element)
            )
        except TimeoutException:
            return ""
    
    def _get_phones(self) -> List[str]:
        """Получение телефонов."""
        phones = []
        try:
            for anchor in self.driver.find_elements(
                By.CSS_SELECTOR, 'a._2lcm958[href^="tel:"]'
            ):
                phone = self.cleaner.clean(anchor.text)
                if phone and phone not in phones:
                    phones.append(phone)
        except Exception:
            pass
        return phones
    
    def _get_email(self) -> str:
        """Получение email."""
        try:
            # Сначала ищем в mailto ссылках
            for anchor in self.driver.find_elements(
                By.CSS_SELECTOR, 'a[href^="mailto:"]'
            ):
                href = anchor.get_attribute('href') or ''
                match = re.search(r'mailto:([^?]+)', href, flags=re.I)
                if match:
                    return match.group(1).strip()
            
            # Если не нашли, ищем в тексте страницы
            body_text = self.driver.execute_script("return document.body.innerText;")
            emails = re.findall(
                r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
                body_text
            )
            return emails[0] if emails else ""
        except Exception:
            return ""
    
    def _get_website(self) -> str:
        """Получение сайта."""
        try:
            contact_rows = WebDriverWait(self.driver, 8).until(
                EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, 'div._172gbf8[data-divider="true"]')
                )
            )
            
            for row in contact_rows:
                anchors = row.find_elements(
                    By.CSS_SELECTOR,
                    'a[target="_blank"][href], a._1rehek[href]'
                )
                for anchor in anchors:
                    href = anchor.get_attribute('href') or ''
                    if href.startswith(('tel:', 'mailto:')):
                        continue
                    
                    label = self.cleaner.clean(
                        anchor.text or anchor.get_attribute('aria-label') or ''
                    )
                    real_url = UrlExtractor.extract_real_url(href, label)
                    
                    if real_url and not UrlExtractor.is_2gis_url(real_url):
                        # Проверяем, что это не соцсеть
                        if UrlExtractor.categorize_social(real_url) == SocialNetwork.OTHER:
                            return real_url
        except TimeoutException:
            pass
        return ""
    
    def _get_social_links(self) -> SocialLinks:
        """Получение ссылок на социальные сети."""
        social = SocialLinks()
        found_links: List[str] = []
        
        try:
            blocks = WebDriverWait(self.driver, 8).until(
                EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, 'div._2fgdxvm')
                )
            )
            
            for block in blocks:
                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block:'center'});", block
                )
                anchors = block.find_elements(
                    By.CSS_SELECTOR, 'a[href^="http"], a._1rehek[href]'
                )
                
                for anchor in anchors:
                    href = anchor.get_attribute('href') or ''
                    if href.startswith(('tel:', 'mailto:')):
                        continue
                    
                    label = self.cleaner.clean(
                        anchor.text or anchor.get_attribute('aria-label') or ''
                    )
                    real_url = UrlExtractor.extract_real_url(href, label)
                    
                    if real_url and not UrlExtractor.is_2gis_url(real_url):
                        if real_url not in found_links:
                            found_links.append(real_url)
        except TimeoutException:
            pass
        
        # Распределяем ссылки по типам
        for url in found_links:
            network = UrlExtractor.categorize_social(url)
            if network == SocialNetwork.VK and not social.vk:
                social.vk = url
            elif network == SocialNetwork.YOUTUBE and not social.youtube:
                social.youtube = url
            elif network == SocialNetwork.OK and not social.ok:
                social.ok = url
            elif network == SocialNetwork.TELEGRAM and not social.telegram:
                social.telegram = url
            elif network == SocialNetwork.WHATSAPP and not social.whatsapp:
                social.whatsapp = url
        
        return social
    
    def _get_info(self) -> List[str]:
        """Получение информации с вкладки 'Инфо'."""
        info_lines = []
        
        try:
            # Поиск ссылки на вкладку Инфо
            nav_links = WebDriverWait(self.driver, 8).until(
                EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, 'a._2lcm958')
                )
            )
            
            info_link = None
            for link in nav_links:
                href = link.get_attribute('href') or ''
                text = (link.text or '').strip()
                if text == 'Инфо' or '/tab/info' in href:
                    info_link = link
                    break
            
            if not info_link:
                return info_lines
            
            # Переход на вкладку
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", info_link
            )
            try:
                self.driver.execute_script("arguments[0].click();", info_link)
            except Exception:
                href = info_link.get_attribute('href')
                if href:
                    if href.startswith('/'):
                        href = urljoin(self.driver.current_url, href)
                    self.driver.get(href)
            
            try:
                WebDriverWait(self.driver, 5).until(EC.url_contains('/tab/info'))
            except TimeoutException:
                pass
            
            # Парсинг информации
            info_root = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div._8sgdp4'))
            )
            rows = info_root.find_elements(By.CSS_SELECTOR, 'div._172gbf8')
            
            for row in rows:
                # Пропускаем заголовки секций
                if row.find_elements(By.CSS_SELECTOR, 'span._elk1c2r'):
                    continue
                
                line = self._extract_row_text(row)
                if line and not self.cleaner.is_parking_line(line):
                    if line not in info_lines:
                        info_lines.append(line)
        
        except TimeoutException:
            pass
        
        return info_lines
    
    def _extract_row_text(self, row) -> str:
        """Извлечение текста из строки информации."""
        try:
            wrap = row.find_elements(By.CSS_SELECTOR, 'span._14quei')
            if wrap:
                parts = []
                for w in row.find_elements(By.CSS_SELECTOR, 'span._14quei span._wrdavn'):
                    btn = w.find_elements(
                        By.CSS_SELECTOR, 'button._1rehek, a._1rehek'
                    )
                    if btn:
                        val = self.cleaner.clean(btn[0].get_attribute('innerText'))
                    else:
                        val = self.cleaner.clean(w.get_attribute('innerText'))
                    if val:
                        parts.append(val)
                return ' '.join(parts).strip()
            
            btn = row.find_elements(By.CSS_SELECTOR, 'button._1rehek, a._1rehek')
            if btn:
                return self.cleaner.clean(btn[0].get_attribute('innerText'))
            
            return self.cleaner.clean(
                row.get_attribute('innerText') or row.text
            )
        except Exception:
            return self.cleaner.clean(row.text)


class Parser2GIS:
    """Основной класс парсера 2GIS."""
    
    def __init__(self, progress_callback: ProgressCallback = None):
        self.progress_callback = progress_callback
        self.driver: Optional[webdriver.Chrome] = None
        self.scraper: Optional[FirmScraper] = None
        self._cancelled = False
        self._seen_firms: Set[str] = set()
    
    def parse(self, request: ParseRequest) -> ParseResult:
        """Основной метод парсинга."""
        # Валидация
        errors = request.validate()
        if errors:
            result = ParseResult(task_id="", request=request)
            result.progress.status = TaskStatus.FAILED
            result.progress.errors = errors
            return result
        
        result = ParseResult(
            task_id=self._generate_task_id(),
            request=request
        )
        result.progress.status = TaskStatus.RUNNING
        result.progress.total_cities = len(request.cities)
        
        try:
            self._init_driver()
            query_encoded = quote(request.query)
            
            for city_idx, city_item in enumerate(request.cities):
                if self._cancelled:
                    result.progress.status = TaskStatus.CANCELLED
                    break
                
                # city_item может быть slug (из базы) или названием города
                # Получаем slug и название
                city_slug, city_name = self._resolve_city(city_item)
                
                if not city_slug:
                    result.progress.errors.append(f"Не удалось найти город: {city_item}")
                    continue
                
                result.progress.current_city = city_name
                result.progress.current_city_index = city_idx + 1
                self._report_progress(result.progress)
                
                firms = self._parse_city(city_slug, city_name, query_encoded, result)
                result.firms.extend(firms)
            
            if result.progress.status != TaskStatus.CANCELLED:
                result.progress.status = TaskStatus.COMPLETED
            
        except Exception as e:
            result.progress.status = TaskStatus.FAILED
            result.progress.errors.append(str(e))
        
        finally:
            self._cleanup()
        
        self._report_progress(result.progress)
        return result
    
    def _resolve_city(self, city_item: str) -> tuple:
        """
        Определение slug и названия города.
        Возвращает (slug, name) или (None, None) если не найдено.
        """
        # Проверяем, это slug или название
        if city_item in CITIES_DATABASE:
            # Это slug из базы
            return city_item, CITIES_DATABASE[city_item]
        
        # Проверяем, это название из базы
        for slug, name in CITIES_DATABASE.items():
            if name.lower() == city_item.lower():
                return slug, name
        
        # Ищем через Selenium
        slug = CitySlugResolver.get_city_slug(city_item)
        if slug:
            return slug, city_item
        
        return None, None
    
    def cancel(self) -> None:
        """Отмена парсинга."""
        self._cancelled = True
    
    def _parse_city(
        self,
        city_slug: str,
        city_name: str,
        query_encoded: str,
        result: ParseResult
    ) -> List[FirmData]:
        """Парсинг одного города."""
        firms = []
        
        # Получаем общее количество результатов
        first_url = SEARCH_URL_TEMPLATE.format(
            city=city_slug, query=query_encoded, page=1
        )
        self.driver.get(first_url)
        
        total = self._get_total_count()
        if not total:
            result.progress.message = f"Нет результатов в {city_name}"
            self._report_progress(result.progress)
            return firms
        
        total_pages = math.ceil(total / settings.PAGE_SIZE)
        result.progress.total_pages = total_pages
        result.progress.firms_total += total
        
        if settings.DEBUG:
            print(f"Город {city_name}: {total} результатов, {total_pages} страниц")
        
        # Счётчик страниц подряд с дубликатами
        consecutive_duplicate_pages = 0
        
        for page in range(1, total_pages + 1):
            if self._cancelled:
                break
            
            # Проверка на превышение лимита дублирующих страниц
            if consecutive_duplicate_pages >= MAX_CONSECUTIVE_DUPLICATE_PAGES:
                result.progress.message = f"Остановка в {city_name}: {MAX_CONSECUTIVE_DUPLICATE_PAGES} страниц подряд с уже собранными компаниями"
                self._report_progress(result.progress)
                if settings.DEBUG:
                    print(f"Город {city_name}: остановка после {MAX_CONSECUTIVE_DUPLICATE_PAGES} страниц с дубликатами")
                break
            
            result.progress.current_page = page
            self._report_progress(result.progress)
            
            page_url = SEARCH_URL_TEMPLATE.format(
                city=city_slug, query=query_encoded, page=page
            )
            self.driver.get(page_url)
            
            # Собираем URL фирм и проверяем, есть ли новые
            firm_urls = self._collect_firm_urls(city_slug)
            
            # Если на странице не нашли новых фирм - увеличиваем счётчик
            if len(firm_urls) == 0:
                consecutive_duplicate_pages += 1
                if settings.DEBUG:
                    print(f"Страница {page}: все фирмы уже собраны (подряд: {consecutive_duplicate_pages})")
            else:
                # Сбрасываем счётчик, если нашли новые фирмы
                consecutive_duplicate_pages = 0
            
            for url in firm_urls:
                if self._cancelled:
                    break
                
                firm = self.scraper.scrape(url, city_name)
                firms.append(firm)
                result.progress.firms_processed += 1
                self._report_progress(result.progress)
                
                # Задержка между запросами
                delay = random.uniform(
                    settings.REQUEST_DELAY_MIN,
                    settings.REQUEST_DELAY_MAX
                )
                time.sleep(delay)
        
        return firms
    
    def _collect_firm_urls(self, city_slug: str) -> List[str]:
        """Сбор URL фирм со страницы поиска."""
        urls = []
        
        try:
            WebDriverWait(self.driver, settings.PAGE_TIMEOUT).until(
                EC.presence_of_all_elements_located(
                    (By.CSS_SELECTOR, f'a[href*="/{city_slug}/firm/"]')
                )
            )
        except TimeoutException:
            return urls
        
        anchors = self.driver.find_elements(
            By.CSS_SELECTOR, f'a[href*="/{city_slug}/firm/"]'
        )
        
        for anchor in anchors:
            href = anchor.get_attribute('href')
            if not href:
                continue
            
            key = UrlExtractor.extract_firm_key(href)
            if not key or key in self._seen_firms:
                continue
            
            self._seen_firms.add(key)
            canonical = UrlExtractor.canonicalize_firm_url(href)
            if canonical:
                urls.append(canonical)
        
        return urls
    
    def _get_total_count(self) -> Optional[int]:
        """Получение общего количества результатов."""
        try:
            element = WebDriverWait(self.driver, 15).until(
                EC.visibility_of_element_located(
                    (By.CSS_SELECTOR, 'span._1xhlznaa')
                )
            )
            text = element.text.replace('\xa0', ' ')
            return int(re.sub(r'\D+', '', text))
        except Exception:
            return None
    
    def _init_driver(self) -> None:
        """Инициализация WebDriver."""
        self.driver = WebDriverFactory.create()
        self.scraper = FirmScraper(self.driver)
    
    def _cleanup(self) -> None:
        """Очистка ресурсов."""
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
            self.scraper = None
    
    def _report_progress(self, progress: ParseProgress) -> None:
        """Отправка прогресса через callback."""
        if self.progress_callback:
            self.progress_callback(progress)
    
    @staticmethod
    def _generate_task_id() -> str:
        """Генерация ID задачи."""
        return str(uuid.uuid4())[:8]