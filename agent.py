"""Plan -> validate -> execute, without access to evaluation references.

The last V2 routing and validation rules are preserved. Narrow scope checks do
not establish that every unsupported Vietnamese question will be rejected.
"""
import json
import re

import pandas as pd

from .prompts import DAILY_PROMPT, MONTHLY_PROMPT
from .tools import (
    chuan_hoa_cau_hoi, khoa_ten, dem_don_theo_ngay,
    doanh_thu_theo_ngay, doanh_thu_theo_thang,
)


def parse_json_plan(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if (
            len(lines) < 3
            or lines[0].strip().lower() not in {"```", "```json"}
            or lines[-1].strip() != "```"
        ):
            raise ValueError("Lớp Markdown không hợp lệ.")
        text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def parse_daily_plan(text):
    plan = parse_json_plan(text)

    if not isinstance(plan, dict):
        raise ValueError("Kế hoạch phải là một đối tượng JSON.")

    if plan == {"operation": "abstain"}:
        return plan

    if set(plan) != {"operation", "day_offset"}:
        raise ValueError("Các trường của kế hoạch chưa hợp lệ.")

    if plan["operation"] not in ("count_orders", "sum_revenue"):
        raise ValueError(
            f"Phép tính chưa được hỗ trợ: {plan['operation']!r}"
        )

    if (
        type(plan["day_offset"]) is not int
        or plan["day_offset"] not in {-1, 0}
    ):
        raise ValueError("day_offset phải là số nguyên -1 hoặc 0.")

    return plan


class AgentV2:
    """The generator accepts (system_prompt, payload) and returns model text.

    No question IDs, business IDs or reference answers enter this class.
    The caller supplies the frame; support is determined by its columns.
    """
    def __init__(self, frame, generate):
        required = {"Ngày tháng", "Kết quả", "Mã hóa đơn", "Thanh tien", "Nội dung"}
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError("Schema CSV chưa hỗ trợ; thiếu cột: " + ", ".join(sorted(missing)))
        self.frame = frame.copy()
        self.generate = generate

    def _plan_month(self, payload):
        text = self.generate(MONTHLY_PROMPT, payload)
        print("MODEL V2 TRẢ VỀ:", text)
        return parse_json_plan(text)

    def _answer_daily(self, cau_hoi, as_of_date):
        payload = {
            "question": chuan_hoa_cau_hoi(cau_hoi),
            "as_of_date": as_of_date,
        }
        print("CÂU GỬI MODEL:", payload)
        text = self.generate(DAILY_PROMPT, payload)
        print("MODEL TRẢ VỀ:", text)
        try:
            plan = parse_daily_plan(text)
        except ValueError as exc:
            print("KẾ HOẠCH BỊ TỪ CHỐI:", exc)
            plan = {"operation": "abstain"}
        if plan["operation"] == "abstain":
            return {"plan": plan, "type": "abstain"}
        ngay = pd.Timestamp(as_of_date) + pd.Timedelta(days=plan["day_offset"])
        tool = {"count_orders": dem_don_theo_ngay, "sum_revenue": doanh_thu_theo_ngay}[plan["operation"]]
        value = tool(self.frame, ngay, ["Xong", "Đang giao"])
        return {
            "plan": plan, "date": ngay.date().isoformat(),
            "type": "number", "answer": value,
        }

    def answer(self, cau_hoi, as_of_date):
        q = chuan_hoa_cau_hoi(cau_hoi)
        q_key = khoa_ten(q)

        # Nhận diện tháng/năm ghi trong câu để kiểm tra kế hoạch.
        matches = re.findall(
            r"\bthangs?\s*(\d{1,2})\s*(?:nam\s*)?(\d{4})\b",
            q_key,
        )

        if not matches:
            if re.search(r"\bthangs?", q_key):
                return {
                    "type": "abstain",
                    "reason": "Chưa xác định được tháng/năm.",
                }
            return self._answer_daily(cau_hoi, as_of_date)

        # Nhánh này chỉ hỗ trợ doanh thu tháng.
        if (
            len(matches) != 1
            or not re.search(r"\b(doanh thu|dthu|revenue|tien)\b", q_key)
            or re.search(
                r"\b(kg|gia|nhat|top)\b|\bngay nao\b|\bhang nao\b",
                q_key,
            )
        ):
            return {
                "type": "abstain",
                "reason": "Ngoài phạm vi doanh thu tháng.",
            }

        thang, nam = map(int, matches[0])

        # Danh mục lấy từ dữ liệu, không chứa đáp án.
        catalog = {}
        for ten in self.frame["Nội dung"].unique():
            catalog.setdefault(khoa_ten(ten), str(ten))

        mentioned = [
            key for key in catalog
            if f" {key} " in f" {q_key} "
        ]

        if len(mentioned) > 1:
            return {
                "type": "abstain",
                "reason": "Chưa hỗ trợ nhiều sản phẩm.",
            }

        payload = {
            "question": q,
            "as_of_date": as_of_date,
            "detected_time": {
                "year": nam,
                "month": thang,
            },
            "products": [catalog[key] for key in mentioned],
        }

        print("NGỮ CẢNH:", payload)

        try:
            plan = self._plan_month(payload)

            if plan == {"operation": "abstain"}:
                return {"plan": plan, "type": "abstain"}

            if (
                not isinstance(plan, dict)
                or set(plan) != {"operation", "year", "month", "product"}
            ):
                raise ValueError("Kế hoạch thiếu hoặc thừa trường.")

            if plan["operation"] != "sum_revenue":
                raise ValueError("Nhánh tháng chỉ hỗ trợ doanh thu.")

            if (
                type(plan["year"]) is not int
                or type(plan["month"]) is not int
                or (plan["year"], plan["month"]) != (nam, thang)
            ):
                raise ValueError("Năm/tháng không khớp câu hỏi.")

            product = plan["product"]

            if product is not None and (
                not isinstance(product, str) or not product.strip()
            ):
                raise ValueError("Sản phẩm phải là tên hoặc null.")

            expected_product = mentioned[0] if mentioned else None
            product_key = khoa_ten(product) if product is not None else None

            if product_key != expected_product:
                raise ValueError("Bộ lọc sản phẩm không khớp câu hỏi.")

            value = doanh_thu_theo_thang(
                self.frame, nam, thang, ["Xong", "Đang giao"], product
            )

            start = pd.Timestamp(year=nam, month=thang, day=1)
            end = start + pd.offsets.MonthEnd(0)

            return {
                "plan": plan,
                "start_date": start.date().isoformat(),
                "end_date": end.date().isoformat(),
                "type": "number",
                "answer": value,
            }

        except ValueError as exc:
            print("KẾ HOẠCH V2 BỊ TỪ CHỐI:", exc)
            return {"type": "abstain", "reason": str(exc)}
