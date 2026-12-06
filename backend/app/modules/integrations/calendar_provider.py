from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings

CALENDAR_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


class GoogleCalendarProvider:
    EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"

    @property
    def is_configured(self) -> bool:
        return settings.google_configured

    def create_event(
        self,
        access_token: str,
        title: str,
        description: str,
        start_time: datetime,
        duration_minutes: int,
        timezone_name: str = "UTC",
        attendee_email: Optional[str] = None,
    ) -> Dict[str, Any]:
        end_time = start_time + timedelta(minutes=duration_minutes)
        payload: Dict[str, Any] = {
            "summary": title,
            "description": description,
            "start": {"dateTime": start_time.isoformat(), "timeZone": timezone_name},
            "end": {"dateTime": end_time.isoformat(), "timeZone": timezone_name},
        }
        if attendee_email:
            payload["attendees"] = [{"email": attendee_email}]

        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                self.EVENTS_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                json=payload,
            )
            resp.raise_for_status()
            return resp.json()

    def list_upcoming_events(self, access_token: str, time_min: datetime) -> List[Dict[str, Any]]:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get(
                self.EVENTS_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                params={
                    "timeMin": time_min.isoformat(),
                    "singleEvents": "true",
                    "orderBy": "startTime",
                    "maxResults": 25,
                },
            )
            resp.raise_for_status()
            return resp.json().get("items", [])


google_calendar_provider = GoogleCalendarProvider()
