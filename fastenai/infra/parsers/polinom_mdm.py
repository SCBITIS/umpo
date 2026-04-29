"""
Парсер для Polinom:MDM шаблонов (заглушка)
Будет реализовано позже
"""

from __future__ import annotations

from typing import List
from ...core.domain.models import Category


class PolinomMDMParser:
    """Парсер шаблонов из Polinom:MDM (заглушка)"""
    
    def parse_json(self, json_path: str) -> List[Category]:
        """
        Парсинг JSON файла с шаблонами
        TODO: Реализовать парсинг JSON формата Polinom:MDM
        """
        # Заглушка
        return []
    
    def parse_xml(self, xml_path: str) -> List[Category]:
        """
        Парсинг XML файла с шаблонами
        TODO: Реализовать парсинг XML формата Polinom:MDM
        """
        # Заглушка
        return []
    
    def fetch_from_api(self, api_url: str, api_key: str) -> List[Category]:
        """
        Получение шаблонов через API
        TODO: Реализовать HTTP запрос к API Polinom:MDM
        """
        # Заглушка
        return []
