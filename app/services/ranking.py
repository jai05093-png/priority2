"""기존 React의 재고·소진·순위·배정 규칙을 재현한다."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_FLOOR


def units(value):
    # React의 Math.round와 같은 방향으로 0.01kg 단위 정수로 변환한다.
    return int((Decimal(str(value or 0)) * 100 + Decimal("0.5")).to_integral_value(rounding=ROUND_FLOOR))


def day(value):
    return date.fromisoformat(value[:10]).toordinal()


def as_date(value):
    return date.fromordinal(value).isoformat() if value is not None else None


def calculate(data, baseline):
    today = baseline.toordinal()
    balances = defaultdict(int)
    for movement in data["movements"]:
        balances[movement["lot_id"]] += units(movement["quantity_delta_kg"])

    orders = {row["order_id"]: row for row in data["orders"] if row["order_status"] == "CONFIRMED"}
    shipments = {
        row["shipment_id"]: row for row in data["shipments"] if row["shipment_status"] == "CONFIRMED"
    }
    shipped = defaultdict(int)
    last_shipment = defaultdict(str)
    for item in data["shipmentItems"]:
        shipment = shipments.get(item["shipment_id"])
        if shipment is None:
            continue
        item_id = item["order_item_id"]
        shipped[item_id] += units(item["shipped_qty_kg"])
        last_shipment[item_id] = max(last_shipment[item_id], shipment.get("shipped_at") or "")

    farm_shipment = defaultdict(str)
    pending = defaultdict(list)
    for item in data["orderItems"]:
        order = orders.get(item["order_id"])
        if order is None:
            continue
        product_id = item["product_id"]
        item_id = item["order_item_id"]
        key = (order["farm_id"], product_id)
        farm_shipment[key] = max(farm_shipment[key], last_shipment[item_id])
        remaining = units(item["ordered_qty_kg"]) - shipped[item_id]
        if remaining > 0:
            pending[product_id].append((item, order, remaining))

    farms = {row["farm_id"]: row for row in data["farms"]}
    profiles = {}
    for row in data["profiles"]:
        profiles.setdefault((row["farm_id"], row["product_id"]), row)
    consumption = defaultdict(list)
    for row in data["consumption"]:
        if today - 7 <= day(row["usage_date"]) < today:
            consumption[row["farm_id"], row["product_id"]].append(units(row["consumed_kg"]))

    results = []
    for product in data["products"]:
        product_id = product["product_id"]
        active = product["is_active"] == "Y"
        supply = product["supply_status"]
        lots = [lot for lot in data["lots"] if lot["product_id"] == product_id]
        total = sum(balances[lot["lot_id"]] for lot in lots)
        available = sum(
            max(balances[lot["lot_id"]], 0) for lot in lots
            if active and supply == "AVAILABLE" and lot["quality_status"] == "AVAILABLE"
            and lot.get("expires_on") and day(lot["expires_on"]) >= today
        )
        ranked = []
        for item, order, remaining in pending[product_id]:
            farm_id = order["farm_id"]
            key = (farm_id, product_id)
            farm = farms.get(farm_id, {})
            profile = profiles.get(key)
            recent = consumption[key]
            usage = sum(recent)
            depletion = None
            if profile and len(recent) >= 3 and usage > 0:
                report_day = day(profile["reported_at"])
                if 0 <= today - report_day <= 3:
                    numerator = units(profile["reported_stock_kg"]) * len(recent)
                    days_left = -(-numerator // usage)
                    depletion = max(today, report_day + days_left)
            delivery = day(order["expected_delivery_date"])
            urgent = delivery < today or (depletion is not None and depletion < delivery)
            lead_days = farm.get("delivery_lead_days") or 0
            deadline = min(delivery, depletion if depletion is not None else delivery) - lead_days
            if delivery < today:
                reason = "납품 예정일 경과"
            elif urgent:
                reason = "예정 납품 전 사료 소진 예상"
            elif depletion is None:
                reason = "납품 예정일 기준 · 소진일 미산출"
            else:
                reason = "납품 예정일과 예상 소진일 기준"
            row = {
                "order_item_id": item["order_item_id"],
                "farm_id": farm_id,
                "farm_name": farm.get("farm_name") or f"농가 {farm_id}",
                "delivery_date": as_date(delivery),
                "depletion_date": as_date(depletion),
                "deadline": as_date(deadline),
                "remaining_kg": remaining / 100,
                "urgent": urgent,
                "reason": reason,
                "recent_consumption_records": len(recent),
                "shipped_after_report": bool(profile and farm_shipment[key] > profile["reported_at"]),
            }
            ranked.append(((not urgent, deadline, order.get("ordered_at") or "", item["order_item_id"]), remaining, row))

        left = available
        rows = []
        for rank, (_, remaining, row) in enumerate(sorted(ranked, key=lambda entry: entry[0]), 1):
            allocation = min(left, remaining)
            left -= allocation
            if supply == "BLOCKED" or not active:
                status = "공급 제한"
            elif allocation == 0:
                status = "재고 부족"
            elif allocation < remaining:
                status = "부분 가능"
            else:
                status = "전량 가능"
            row.update(rank=rank, allocation_kg=allocation / 100, status=status)
            rows.append(row)
        results.append({
            "product_id": product_id,
            "product_name": product["product_name"],
            "total_stock_kg": total / 100,
            "available_stock_kg": available / 100,
            "rows": rows,
        })
    return results
