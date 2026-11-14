"""Regression cases for the prototype's observed planning failures."""

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest

import pandas as pd

from datamate_v2 import AgentV2


class PlanningContractTests(unittest.TestCase):
    def setUp(self):
        # Synthetic lines; line amounts include a discount and one canceled sale.
        self.frame = pd.DataFrame([
            ["23 thg 9 2025", "Xong", "A1", "57,000", "Sản phẩm A 250g"],
            ["23 thg 9 2025", "Xong", "A1", "5,000", "Sản phẩm B"],
            ["23 thg 9 2025", "Đã hủy", "A2", "90,000", "Sản phẩm A 250g"],
            ["24 thg 9 2025", "Đang giao", "A3", "30,000", "San pham A 250g"],
        ], columns=["Ngày tháng", "Kết quả", "Mã hóa đơn", "Thanh tien", "Nội dung"])

    def answer(self, question, plan):
        agent = AgentV2(self.frame, lambda prompt, payload: json.dumps(plan))
        with redirect_stdout(StringIO()):
            return agent.answer(question, "2025-09-24")

    def test_count_orders_counts_invoices_not_lines(self):
        result = self.answer("Hôm qua có bao nhiêu đơn?", {"operation": "count_orders", "day_offset": -1})
        self.assertEqual(result["answer"], 1)

    def test_month_product_uses_line_amount_and_name_variants(self):
        result = self.answer("Tháng 9/2025 bán Sản phẩm A 250g được bao nhiêu tiền?", {
            "operation": "sum_revenue", "year": 2025, "month": 9,
            "product": "Sản phẩm A 250g",
        })
        self.assertEqual(result["answer"], 87000)

    def test_previous_week_is_not_a_single_offset_day(self):
        result = self.answer("Tuần trước có bao nhiêu đơn?", {"operation": "count_orders", "day_offset": -7})
        self.assertEqual(result["type"], "abstain")

    def test_missing_product_filter_is_rejected(self):
        result = self.answer("Tháng 9/2025 bán Sản phẩm A 250g được bao nhiêu tiền?", {
            "operation": "sum_revenue", "year": 2025, "month": 9, "product": None,
        })
        self.assertEqual(result["type"], "abstain")

    def test_wrong_month_is_rejected(self):
        result = self.answer("Tổng doanh thu tháng 9/2025?", {
            "operation": "sum_revenue", "year": 2025, "month": 8, "product": None,
        })
        self.assertEqual(result["type"], "abstain")

    def test_unsupported_quantity_does_not_call_model(self):
        def should_not_generate(prompt, payload):
            self.fail("Quantity is outside the monthly branch's scope.")
        agent = AgentV2(self.frame, should_not_generate)
        result = agent.answer("Tháng 9/2025 bán bao nhiêu kg gạo?", "2025-09-24")
        self.assertEqual(result["type"], "abstain")


if __name__ == "__main__":
    unittest.main()
