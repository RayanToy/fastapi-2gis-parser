# -*- coding: utf-8 -*-
"""Утилиты для парсера 2GIS."""

import re
import base64
from urllib.parse import unquote, urlparse
from typing import Optional, List

from app.models.domain import SocialNetwork


class TextCleaner:
    """Очистка и нормализация текста."""
    
    @staticmethod
    def clean(text: Optional[str]) -> str:
        """Очистка текста от лишних символов."""
        if not text:
            return ""
        text = text.replace('\u00A0', ' ').replace('\u200B', '')
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()
    
    @staticmethod
    def is_parking_line(text: str) -> bool:
        """Проверка на строку о парковках."""
        return bool(re.search(r'парковк', text, flags=re.I))


class UrlExtractor:
    """Извлечение и обработка URL."""
    
    # Домены 2GIS
    _2GIS_DOMAINS = ('2gis.ru', '2gis.com')
    
    # Маппинг социальных сетей
    _SOCIAL_PATTERNS = {
        SocialNetwork.VK: ['vk.com'],
        SocialNetwork.YOUTUBE: ['youtube.com', 'youtu.be'],
        SocialNetwork.OK: ['ok.ru', 'odnoklassniki.ru'],
        SocialNetwork.TELEGRAM: ['t.me', 'telegram.org', 'telegram.me'],
        SocialNetwork.WHATSAPP: ['wa.me', 'whatsapp.com'],
    }
    
    @classmethod
    def is_2gis_url(cls, url: str) -> bool:
        """Проверка на внутреннюю ссылку 2GIS."""
        try:
            host = urlparse(url).netloc.lower()
        except Exception:
            return False
        
        for domain in cls._2GIS_DOMAINS:
            if host == domain or host.endswith(f'.{domain}'):
                return True
        return False
    
    @classmethod
    def categorize_social(cls, url: str) -> SocialNetwork:
        """Определение типа социальной сети по URL."""
        try:
            host = urlparse(url).netloc.lower()
        except Exception:
            return SocialNetwork.OTHER
        
        for network, domains in cls._SOCIAL_PATTERNS.items():
            for domain in domains:
                if domain in host:
                    return network
        
        return SocialNetwork.OTHER
    
    @classmethod
    def extract_base64_urls(cls, text: str) -> List[str]:
        """Извлечение URL из base64 закодированных строк."""
        urls = []
        for match in re.findall(r'(?:^|/)(aHR0[0-9A-Za-z+/=]+)', text):
            padding = '=' * (-len(match) % 4)
            try:
                decoded = base64.b64decode(match + padding).decode('utf-8', 'ignore')
                found = re.findall(r'https?://[^\s"\'<>]+', decoded, flags=re.I)
                urls.extend(found)
            except Exception:
                continue
        return urls
    
    @classmethod
    def extract_real_url(cls, href: str, label: str = "") -> str:
        """Извлечение реального URL из link.2gis.ru."""
        if not href:
            return ""
        
        # Если это не link.2gis.ru, проверяем на внутреннюю ссылку
        if not href.startswith('https://link.2gis.ru'):
            return "" if cls.is_2gis_url(href) else href
        
        decoded = unquote(href)
        
        # 1. Ищем в payload.contact.value
        match = re.search(
            r'"contact"\s*:\s*\{\s*"value"\s*:\s*"(https?://[^"]+)"',
            decoded
        )
        if match:
            real_url = match.group(1).strip()
            if not cls.is_2gis_url(real_url):
                return real_url
        
        # 2. Собираем кандидаты из base64 и прямых ссылок
        candidates = []
        
        # Base64 кандидаты
        for url in cls.extract_base64_urls(decoded) + cls.extract_base64_urls(href):
            if not cls.is_2gis_url(url):
                candidates.append(url)
        
        # Прямые ссылки
        for url in re.findall(r'https?://[^\s"\'<>]+', decoded, flags=re.I):
            if not cls.is_2gis_url(url):
                candidates.append(url)
        
        # Убираем дубликаты, сохраняя порядок
        seen = set()
        candidates = [u for u in candidates if not (u in seen or seen.add(u))]
        
        # Приоритизация по label
        if label and candidates:
            label_lower = label.lower()
            priority_map = {
                'vk': ['vk.com'],
                'вконтакт': ['vk.com'],
                'youtube': ['youtube.com', 'youtu.be'],
                'ok': ['ok.ru'],
                'однокласс': ['ok.ru'],
                'tele': ['t.me', 'telegram.'],
                'whatsapp': ['wa.me', 'whatsapp.com'],
            }
            
            for keyword, domains in priority_map.items():
                if keyword in label_lower:
                    for domain in domains:
                        for url in candidates:
                            if domain in url.lower():
                                return url
        
        return candidates[0] if candidates else ""
    
    @classmethod
    def canonicalize_firm_url(cls, url: str) -> Optional[str]:
        """Канонизация URL фирмы."""
        match = re.search(r'https?://2gis\.ru/([^/]+)/firm/(\d+)', url)
        if match:
            city, firm_id = match.group(1), match.group(2)
            return f'https://2gis.ru/{city}/firm/{firm_id}'
        return None
    
    @classmethod
    def extract_firm_key(cls, url: str) -> Optional[str]:
        """Извлечение уникального ключа фирмы (city:id)."""
        match = re.search(r'https?://2gis\.ru/([^/]+)/firm/(\d+)', url)
        if match:
            return f"{match.group(1)}:{match.group(2)}"
        return None

