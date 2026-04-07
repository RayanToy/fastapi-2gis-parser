# -*- coding: utf-8 -*-
"""Конфигурация приложения."""

from pydantic_settings import BaseSettings
from typing import Dict


class Settings(BaseSettings):
    """Настройки приложения."""
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Database
    DATABASE_URL: str = "postgresql://parser:parser123@localhost:5432/parser_db"
    
    # Debug
    DEBUG: bool = False
    
    # Selenium
    HEADLESS: bool = True
    SELENIUM_URL: str = "http://localhost:4444/wd/hub"  # Для remote WebDriver
    
    # Парсер
    PAGE_SIZE: int = 12
    REQUEST_DELAY_MIN: float = 0.5
    REQUEST_DELAY_MAX: float = 1.5
    PAGE_TIMEOUT: int = 20
    ELEMENT_TIMEOUT: int = 12
    
    # Задачи
    MAX_CONCURRENT_TASKS: int = 3
    TASK_TTL_HOURS: int = 1
    
    # User Agent
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    
    # Excel
    EXCEL_DIR: str = "exports"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Словарь известных городов: slug -> название
# Для этих городов не требуется поиск через Selenium
CITIES_DATABASE: Dict[str, str] = {
    # Москва и Санкт-Петербург
    'moscow': 'Москва',
    'spb': 'Санкт-Петербург',
    
    # Татарстан
    'aznakaevo': 'Азнакаево',
    'kazan': 'Казань',
    'almetevsk': 'Альметьевск',
    'bavly': 'Бавлы',
    'bugulma': 'Бугульма',
    'buinsk': 'Буинск',
    'elabuga': 'Елабуга',
    'zainsk': 'Заинск',
    'zelenodolsk': 'Зеленодольск',
    'leninogorsk': 'Лениногорск',
    'nabchelny': 'Набережные Челны',
    'nizhnekamsk': 'Нижнекамск',
    'nurlat': 'Нурлат',
    'chistopol': 'Чистополь',
    
    # Крупные города России
    'novosibirsk': 'Новосибирск',
    'ekaterinburg': 'Екатеринбург',
    'krasnoyarsk': 'Красноярск',
    'ufa': 'Уфа',
    'samara': 'Самара',
    'omsk': 'Омск',
    'chelyabinsk': 'Челябинск',
    'rostov': 'Ростов-на-Дону',
    'voronezh': 'Воронеж',
    'perm': 'Пермь',
    'volgograd': 'Волгоград',
    'tyumen': 'Тюмень',
    'tolyatti': 'Тольятти',
    'izhevsk': 'Ижевск',
    'barnaul': 'Барнаул',
    'irkutsk': 'Иркутск',
    'ulyanovsk': 'Ульяновск',
    'khabarovsk': 'Хабаровск',
    'vladivostok': 'Владивосток',
    'yaroslavl': 'Ярославль',
    'tomsk': 'Томск',
    'orenburg': 'Оренбург',
    'kemerovo': 'Кемерово',
    'ryazan': 'Рязань',
    'astrakhan': 'Астрахань',
    'saratov': 'Саратов',
    'kirov': 'Киров',
    'sochi': 'Сочи',
    'kursk': 'Курск',
    'stavropol': 'Ставрополь',
    'tula': 'Тула',
    'tver': 'Тверь',
    'magnitogorsk': 'Магнитогорск',
    'surgut': 'Сургут',
    'nizhnevartovsk': 'Нижневартовск',
    'ntagil': 'Нижний Тагил',
    'nnovgorod': 'Нижний Новгород',
    'kaliningrad': 'Калининград',
    'krasnodar': 'Краснодар',
    'lipetsk': 'Липецк',
    'belgorod': 'Белгород',
    'bryansk': 'Брянск',
    'murmansk': 'Мурманск',
    'arkhangelsk': 'Архангельск',
    'kaluga': 'Калуга',
    'vladimir': 'Владимир',
    'cheboksary': 'Чебоксары',
    'penza': 'Пенза',
    'novokuznetsk': 'Новокузнецк',
    'yakutsk': 'Якутск',
    'saransk': 'Саранск',
    'tambov': 'Тамбов',
    'syktyvkar': 'Сыктывкар',
    'yoshkarola': 'Йошкар-Ола',
    'grozniy': 'Грозный',
    'makhachkala': 'Махачкала',
    'vladikavkaz': 'Владикавказ',
    'petrozavodsk': 'Петрозаводск',
    'smolensk': 'Смоленск',
    'chita': 'Чита',
    'ulan_ude': 'Улан-Удэ',
    'blagoveshensk': 'Благовещенск',
    'yuzhno_sahalinsk': 'Южно-Сахалинск',
    'komsomolsk': 'Комсомольск-на-Амуре',
    'pskov': 'Псков',
    'kostroma': 'Кострома',
    'vologda': 'Вологда',
    'kurgan': 'Курган',
    'orel': 'Орёл',
    'ivanovo': 'Иваново',
    'novgorod': 'Великий Новгород',
}

# URL шаблон для поиска
SEARCH_URL_TEMPLATE = 'https://2gis.ru/{city}/search/{query}/page/{page}'


settings = Settings()