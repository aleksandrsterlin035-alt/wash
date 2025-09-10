#!/usr/bin/env python3
"""
Сервис для работы с заявками.
Централизованная бизнес-логика создания и управления заявками.
"""

import logging
import re
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

from scud import EUHandler
from services.database import db_service
from services.session import session_service
from constants import *

logger = logging.getLogger(__name__)


class RequestService:
    """Сервис для работы с заявками."""
    
    def __init__(self):
        self.eu_handler = EUHandler()
    
    def create_single_request(self, user_id: int, visit_date: str, corps: List[str], 
                            visitors: List[str] = None) -> Dict[str, Any]:
        """Создает одиночную заявку."""
        try:
            admit_start = datetime.strptime(visit_date, "%Y-%m-%d").date()
            days_left = (admit_start - date.today()).days
            
            if days_left <= 7:
                return self._create_immediate_request(user_id, admit_start, corps, visitors or [])
            else:
                return self._create_delayed_request(user_id, visit_date, corps, visitors or [])
                
        except Exception as e:
            logger.error(f"Error creating single request: {e}")
            return {"success": False, "error": str(e)}
    
    def create_regular_requests(self, user_id: int, visit_dates: List[str], 
                              corps: List[str], visitors: List[str] = None) -> Dict[str, Any]:
        """Создает регулярные заявки для нескольких дат."""
        try:
            results = []
            today = date.today()
            
            # Разделяем даты на отложенные и неотложные
            immediate_dates = []
            delayed_dates = []
            
            for date_str in visit_dates:
                visit_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                if (visit_date - today).days <= 7:
                    immediate_dates.append(date_str)
                else:
                    delayed_dates.append(date_str)
            
            # Создаем неотложные заявки
            for date_str in immediate_dates:
                result = self._create_immediate_request(user_id, datetime.strptime(date_str, "%Y-%m-%d").date(), corps, visitors or [])
                results.append({"date": date_str, "result": result})
            
            # Создаем отложенные заявки
            for date_str in delayed_dates:
                result = self._create_delayed_request(user_id, date_str, corps, visitors or [])
                results.append({"date": date_str, "result": result})
            
            return {
                "success": True,
                "results": results,
                "immediate_count": len(immediate_dates),
                "delayed_count": len(delayed_dates)
            }
            
        except Exception as e:
            logger.error(f"Error creating regular requests: {e}")
            return {"success": False, "error": str(e)}
    
    def _create_immediate_request(self, user_id: int, admit_start: date, 
                                corps: List[str], visitors: List[str]) -> Dict[str, Any]:
        """Создает немедленную заявку через API."""
        try:
            # Получаем UUID корпусов
            from bot import corp_full_to_uuid
            selected_uuids = [corp_full_to_uuid.get(corp) for corp in corps if corp_full_to_uuid.get(corp)]
            
            if not selected_uuids:
                return {"success": False, "error": "No valid corps selected"}
            
            # Создаем заявку через API
            success, html_answer = self.eu_handler.create_real_pass_request(admit_start, selected_uuids)
            if not success or not html_answer:
                return {"success": False, "error": "Failed to create request via API"}
            
            # Извлекаем UUID заявки
            request_uuid = self._extract_request_uuid(html_answer)
            if not request_uuid:
                return {"success": False, "error": "Failed to extract request UUID"}
            
            # Получаем детали заявки
            self.eu_handler.open_request_page(request_uuid)
            details = self.eu_handler.parse_request_details(html_answer)
            
            if not details.get(NUMBER) or not details.get(STATUS) or not details.get(VISITE_DATE):
                return {"success": False, "error": "Failed to extract request details"}
            
            # Сохраняем в БД
            try:
                visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else ""
                db_id = db_service.create_pass_request(
                    details[NUMBER],
                    details[VISITE_DATE],
                    ", ".join(corps),
                    visitors_text,
                    details[STATUS],
                    "участие в совещании",
                    user_id
                )
                
                # Добавляем посетителей
                if visitors:
                    self._add_visitors_to_request(request_uuid, visitors, user_id, db_id)
                
                return {
                    "success": True,
                    "request_uuid": request_uuid,
                    "db_id": db_id,
                    "number": details[NUMBER],
                    "status": details[STATUS],
                    "visit_date": details[VISITE_DATE]
                }
                
            except Exception as e:
                logger.error(f"Error saving request to database: {e}")
                return {"success": False, "error": f"Database error: {e}"}
                
        except Exception as e:
            logger.error(f"Error creating immediate request: {e}")
            return {"success": False, "error": str(e)}
    
    def _create_delayed_request(self, user_id: int, visit_date: str, 
                              corps: List[str], visitors: List[str]) -> Dict[str, Any]:
        """Создает отложенную заявку."""
        try:
            # Получаем UUID корпусов
            from bot import corp_full_to_uuid
            selected_uuids = [corp_full_to_uuid.get(corp) for corp in corps if corp_full_to_uuid.get(corp)]
            
            if not selected_uuids:
                return {"success": False, "error": "No valid corps selected"}
            
            # Сохраняем как отложенную заявку
            request_payload = {
                VISITE_DATE: visit_date,
                CORPS: selected_uuids,
                VISITORS: visitors,
                "other_data": {}
            }
            
            delayed_request_id = db_service.save_delayed_request(user_id, request_payload)
            
            return {
                "success": True,
                "delayed_request_id": delayed_request_id,
                "visit_date": visit_date,
                "message": "Request saved as delayed"
            }
            
        except Exception as e:
            logger.error(f"Error creating delayed request: {e}")
            return {"success": False, "error": str(e)}
    
    def _extract_request_uuid(self, html_answer: str) -> Optional[str]:
        """Извлекает UUID заявки из HTML ответа."""
        # Первая попытка - стандартный паттерн
        match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer)
        if match:
            return match.group(1)
        
        # Вторая попытка - UUID в любом месте
        match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
        if match:
            return match.group(1)
        
        return None
    
    def _add_visitors_to_request(self, request_uuid: str, visitors: List[str], 
                               user_id: int, db_id: int) -> None:
        """Добавляет посетителей к заявке."""
        visitor_mapping = {}
        
        for visitor_name in visitors:
            # Ищем посетителя в системе
            suggestions = self.eu_handler.search_visitors_by_api(visitor_name)
            if suggestions:
                visitor_data = suggestions[0]
                visitor_id = visitor_data.get(PERSON_ID)
                visitor_label = visitor_data.get("label", visitor_name).split(",")[0]
                
                # Добавляем в заявку
                if self.eu_handler.add_visitor_by_id(request_uuid, visitor_id):
                    visitor_mapping[visitor_label] = visitor_id
                    logger.info(f"Added visitor {visitor_label} to request {request_uuid}")
        
        # Обновляем данные пользователя
        session_service.set_user_data(user_id, VISITOR_MAPPING, visitor_mapping)
        session_service.set_user_data(user_id, VISITORS, list(visitor_mapping.keys()))
        
        # Обновляем БД
        if visitor_mapping:
            visitors_text = "\n".join("👤 " + v for v in visitor_mapping.keys())
            db_service.update_pass_request_visitors(db_id, visitors_text)
    
    def get_user_requests(self, user_id: int) -> List[Dict[str, Any]]:
        """Получает заявки пользователя."""
        try:
            return db_service.get_user_requests(user_id)
        except Exception as e:
            logger.error(f"Error getting user requests: {e}")
            return []
    
    def get_delayed_requests(self) -> List[Dict[str, Any]]:
        """Получает отложенные заявки."""
        try:
            return db_service.get_delayed_requests()
        except Exception as e:
            logger.error(f"Error getting delayed requests: {e}")
            return []
    
    def delete_request(self, user_id: int, request_uuid: str = None, 
                      delayed_request_id: int = None) -> bool:
        """Удаляет заявку."""
        try:
            if request_uuid:
                # Удаляем обычную заявку
                success = self.eu_handler.delete_request(request_uuid)
                if success:
                    # Получаем номер заявки для удаления из БД
                    number = session_service.get_user_value(user_id, NUMBER)
                    if number:
                        db_service.delete_pass_request_by_number(number, user_id)
                return success
            elif delayed_request_id:
                # Удаляем отложенную заявку
                db_service.delete_delayed_request(delayed_request_id)
                return True
            else:
                return False
                
        except Exception as e:
            logger.error(f"Error deleting request: {e}")
            return False
    
    def process_delayed_requests(self) -> Dict[str, Any]:
        """Обрабатывает отложенные заявки, которые пора создавать."""
        try:
            delayed_requests = db_service.get_delayed_requests()
            today = date.today()
            processed = 0
            errors = 0
            
            for request in delayed_requests:
                try:
                    visit_date_str = request[VISITE_DATE]
                    visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date() if "-" in visit_date_str else datetime.strptime(visit_date_str, "%d.%m.%Y").date()
                    
                    if (visit_date - today).days <= 7:
                        # Создаем заявку
                        request_data = request["request_data"]
                        corps = request_data.get(CORPS, [])
                        visitors = request_data.get(VISITORS, [])
                        user_id = request["telegram_id"]
                        
                        result = self._create_immediate_request(user_id, visit_date, corps, visitors)
                        if result.get("success"):
                            # Удаляем отложенную заявку
                            db_service.delete_delayed_request(request["id"])
                            processed += 1
                        else:
                            errors += 1
                            
                except Exception as e:
                    logger.error(f"Error processing delayed request {request.get('id')}: {e}")
                    errors += 1
            
            return {
                "processed": processed,
                "errors": errors,
                "total": len(delayed_requests)
            }
            
        except Exception as e:
            logger.error(f"Error processing delayed requests: {e}")
            return {"processed": 0, "errors": 1, "total": 0}


# Глобальный экземпляр сервиса
request_service = RequestService()
