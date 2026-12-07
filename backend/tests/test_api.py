import os
import sys
import tempfile
import unittest
from pathlib import Path

TEST_DB_FILE = Path(tempfile.gettempdir()) / "test_smart_restaurant.db"
if TEST_DB_FILE.exists():
    TEST_DB_FILE.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE.as_posix()}"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app


class SmartRestaurantAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_cm = TestClient(app)
        cls.client = cls.client_cm.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client_cm.__exit__(None, None, None)
        if TEST_DB_FILE.exists():
            try:
                TEST_DB_FILE.unlink()
            except OSError:
                pass

    def _login(self, role: str, identifier: str, password: str) -> str:
        resp = self.client.post(
            f"/api/auth/{role}/login",
            json={"identifier": identifier, "password": password},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()["access_token"]

    def test_01_health_and_restaurant_metadata(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        info = self.client.get("/api/restaurant/info").json()
        self.assertEqual(info["name"], "Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து)")
        self.assertEqual(info["location"], "Gobichettipalayam")
        self.assertGreaterEqual(info["rating"], 4.5)
        self.assertTrue(len(info["tamil_quote"]) > 5)
        self.assertTrue(len(info["hotel_specialties"]) >= 4)

        menu_resp = self.client.get("/api/restaurant/menu").json()
        self.assertGreaterEqual(len(menu_resp["items"]), 200)
        self.assertTrue(all(it["image_url"] for it in menu_resp["items"]))

        tables = self.client.get("/api/restaurant/tables?time_slot=19:00").json()["tables"]
        self.assertEqual(len(tables), 7)
        round_tables = [t for t in tables if t["shape"] == "round"]
        large_tables = [t for t in tables if t["shape"] == "large"]
        self.assertEqual(len(round_tables), 6)
        self.assertEqual(len(large_tables), 1)
        self.assertEqual(large_tables[0]["capacity"], 10)
        t2 = next(t for t in tables if t["table_code"] == "T2")
        self.assertEqual(t2["status"], "BOOKED")

    def test_02_admin_max_two_enforcement(self):
        slots = self.client.get("/api/auth/admin/slots").json()
        self.assertEqual(slots["current_admins"], 1)
        self.assertEqual(slots["slots_remaining"], 1)

        r2 = self.client.post(
            "/api/auth/admin/signup",
            json={
                "full_name": "Second Admin",
                "email": "admin2@thamizhanooru.in",
                "password": "password123",
            },
        )
        self.assertEqual(r2.status_code, 201, r2.text)

        r3 = self.client.post(
            "/api/auth/admin/signup",
            json={
                "full_name": "Third Admin",
                "email": "admin3@thamizhanooru.in",
                "password": "password123",
            },
        )
        self.assertEqual(r3.status_code, 403)

    def test_03_waiter_order_and_chef_segregated_flow(self):
        waiter_token = self._login("waiter", "senthil@thamizhanooru.in", "waiter123")
        chef_token = self._login("chef", "arumugam@thamizhanooru.in", "chef123")

        menu = self.client.get("/api/restaurant/menu").json()["items"]
        pallipalayam = next(m for m in menu if m["name"] == "Pallipalayam Chicken")

        order_resp = self.client.post(
            "/api/waiter/orders",
            headers={"Authorization": f"Bearer {waiter_token}"},
            json={
                "customer_name": "Liam Parker",
                "customer_phone": "9998887771",
                "table_id": 1,
                "items": [{"menu_item_id": pallipalayam["id"], "quantity": 2}],
                "notes": "Extra curry leaves",
            },
        )
        self.assertEqual(order_resp.status_code, 201, order_resp.text)
        data = order_resp.json()
        order_id = data["order"]["id"]
        self.assertEqual(data["waiter_orders_booked_count"], 3)
        self.assertGreaterEqual(data["order"]["estimated_prep_minutes"], pallipalayam["base_prep_minutes"])

        queues = self.client.get(
            "/api/chef/queues", headers={"Authorization": f"Bearer {chef_token}"}
        ).json()
        dine_ids = [o["id"] for o in queues["waiter_dine_in_queue"]]
        pre_ids = [o["id"] for o in queues["scheduled_preorders_queue"]]
        self.assertIn(order_id, dine_ids)
        self.assertNotIn(order_id, pre_ids)

        acc = self.client.post(
            f"/api/chef/orders/{order_id}/accept",
            headers={"Authorization": f"Bearer {chef_token}"},
            json={"accepted_prep_minutes": 20},
        )
        self.assertEqual(acc.status_code, 200)
        self.assertEqual(acc.json()["order"]["status"], "ACCEPTED")

        comp = self.client.patch(
            f"/api/chef/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {chef_token}"},
            json={"status": "COMPLETED"},
        )
        self.assertEqual(comp.status_code, 200)
        self.assertEqual(comp.json()["order"]["status"], "COMPLETED")
        self.assertIsNotNone(comp.json()["order"]["completed_chef_name"])

        self.assertTrue(len(queues["scheduled_preorders_queue"]) >= 1)
        pre_id = queues["scheduled_preorders_queue"][0]["id"]
        ver = self.client.post(
            f"/api/chef/orders/{pre_id}/verify-preorder",
            headers={"Authorization": f"Bearer {chef_token}"},
        )
        self.assertEqual(ver.status_code, 200)
        self.assertTrue(ver.json()["order"]["pre_order_verified"])

    def test_04_customer_loyalty_and_slot_conflict(self):
        cust_token = self._login("customer", "9876543210", "customer123")
        hist = self.client.get(
            "/api/customer/history", headers={"Authorization": f"Bearer {cust_token}"}
        ).json()
        self.assertEqual(hist["customer"]["visit_count"], 4)
        self.assertEqual(hist["loyalty"]["discount_percent"], 10)
        self.assertTrue(len(hist["recommendations"]) >= 1)

        menu = self.client.get("/api/restaurant/menu").json()["items"]
        roast = next(m for m in menu if m["name"] == "Ghee Roast")

        res = self.client.post(
            "/api/customer/reservations",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={
                "table_id": 3,
                "booking_date": "2026-12-20",
                "time_slot": "20:00",
                "party_size": 3,
                "booking_type": "TABLE_PLUS_PREORDER",
                "items": [{"menu_item_id": roast["id"], "quantity": 1}],
            },
        )
        self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(res.json()["order"]["discount_amount"], round(roast["price"] * 0.10, 2))

        dup = self.client.post(
            "/api/customer/reservations",
            headers={"Authorization": f"Bearer {cust_token}"},
            json={
                "table_id": 3,
                "booking_date": "2026-12-20",
                "time_slot": "20:00",
                "party_size": 2,
                "booking_type": "TABLE_ONLY",
                "items": [],
            },
        )
        self.assertEqual(dup.status_code, 409)

    def test_05_inventory_sync_and_qr_self_ordering(self):
        admin_token = self._login("admin", "admin@thamizhanooru.in", "admin123")
        inv = self.client.get(
            "/api/admin/inventory", headers={"Authorization": f"Bearer {admin_token}"}
        ).json()
        seafood_ing = next(i for i in inv["ingredients"] if "Seafood" in i["name"])

        upd = self.client.patch(
            f"/api/admin/inventory/{seafood_ing['id']}",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"stock_quantity": 0, "is_in_stock": False},
        )
        self.assertEqual(upd.status_code, 200)

        menu = self.client.get("/api/restaurant/menu").json()["items"]
        fish_dish = next(m for m in menu if m["name"] == "Meen Varuval")
        self.assertFalse(fish_dish["is_available"])

        qr_fail = self.client.post(
            "/api/qr/qr-table-t1-garden/order",
            json={
                "customer_name": "QR Guest",
                "items": [{"menu_item_id": fish_dish["id"], "quantity": 1}],
            },
        )
        self.assertEqual(qr_fail.status_code, 409)

        self.client.patch(
            f"/api/admin/inventory/{seafood_ing['id']}",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"stock_quantity": 20, "is_in_stock": True},
        )
        coffee = next(m for m in menu if m["name"] == "Filter Coffee")
        qr_ok = self.client.post(
            "/api/qr/qr-table-t1-garden/order",
            json={
                "customer_name": "QR Guest",
                "items": [{"menu_item_id": coffee["id"], "quantity": 2}],
            },
        )
        self.assertEqual(qr_ok.status_code, 201, qr_ok.text)
        self.assertEqual(qr_ok.json()["order"]["order_type"], "QR_ADDON")

    def test_06_ai_booking_chatbot_end_to_end(self):
        sid = "test-chat-session-01"
        r1 = self.client.post("/api/chatbot/message", json={"session_id": sid, "message": "Hi"})
        self.assertEqual(r1.status_code, 200)
        r2 = self.client.post(
            "/api/chatbot/message",
            json={
                "session_id": sid,
                "message": "My name is Maya Lin, phone 9001122334, book Table T4 at 8:00 PM",
            },
        )
        self.assertEqual(r2.status_code, 200)
        self.assertIn("T4", r2.json()["reply"])

        r3 = self.client.post(
            "/api/chatbot/message",
            json={"session_id": sid, "message": "Pre-Order Food"},
        )
        self.assertEqual(r3.status_code, 200)

        r4 = self.client.post(
            "/api/chatbot/message",
            json={"session_id": sid, "message": "Filter Coffee"},
        )
        self.assertEqual(r4.status_code, 200)

        r5 = self.client.post(
            "/api/chatbot/message",
            json={"session_id": sid, "message": "Confirm Booking"},
        )
        self.assertEqual(r5.status_code, 200, r5.text)
        self.assertIsNotNone(r5.json()["booking_created"])
        self.assertEqual(r5.json()["booking_created"]["reservation"]["table_code"], "T4")


if __name__ == "__main__":
    unittest.main(verbosity=2)
