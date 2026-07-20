from locust import HttpUser, task, between
import random
from datetime import date, timedelta

class TasteLocalUser(HttpUser):
    wait_time = between(1, 2)

    @task(3)
    def discover(self):           # Objective 1
        self.client.get("/discover/")

    @task(4)
    def ai_itinerary(self):
        # Get CSRF token first
        resp = self.client.get("/itinerary/")
        csrftoken = resp.cookies.get("csrftoken")

        start = (date.today() + timedelta(days=1)).isoformat()
        end = (date.today() + timedelta(days=3)).isoformat()

        self.client.post("/itinerary/ai/", {
            "pax": 2,
            "start_date": start,
            "end_date": end,
            "cuisine": "",
            "dietary": [],
            "csrfmiddlewaretoken": csrftoken,
        }, headers={"X-CSRFToken": csrftoken})


    @task(1)
    def vendor_dashboard(self):   # Objective 4 (login first in on_start if needed)
        self.client.get("/vendor-portal/dashboard/")