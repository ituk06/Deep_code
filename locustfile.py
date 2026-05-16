from locust import HttpUser, task, between
import random

class APIUser(HttpUser):
    wait_time = between(1, 2)

    @task(3)
    def post_data(self):
        device_id = f"device{random.randint(1, 5)}"
        self.client.post(
            f"/device/{device_id}/data",
            json={"x": random.uniform(0, 100), "y": random.uniform(0, 100), "z": random.uniform(0, 100)}
        )

    @task(1)
    def get_stats(self):
        device_id = f"device{random.randint(1, 5)}"
        self.client.get(f"/device/{device_id}/stats")