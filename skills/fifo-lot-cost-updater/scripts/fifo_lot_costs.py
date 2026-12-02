#!/usr/bin/env python3
"""FIFO lot cost calculator for the DataDoe skill `fifo-lot-cost-updater`.

Reads one JSON document (file path as the first argument, or stdin) and prints one JSON
document. It only calculates: it never calls DataDoe and never writes anything.

Input:
{
  "data_day": "YYYY-MM-DD",            # last day with complete data
  "skus": [{
    "sku": "ABC-1",
    "anchor_date": "YYYY-MM-DD",       # first day counted (start_date in SKILL.md)
    "lots": [                          # in the order they are sold; the first lot is the one
      {"lot": "L7", "units": 180,      #   in use on anchor_date and "units" is what was left
       "unit_cost": 5.10,              #   of it at the start of that day
       "unit_shipping": 3.40},
      {"lot": "L8", "units": 500, "unit_cost": 5.45, "unit_shipping": 3.80}
    ],
    "sold": {"YYYY-MM-DD": 5},         # units ordered per order date (cancelled lines left out)
    "other_out": {"YYYY-MM-DD": 2},    # net units that left sellable stock for another reason
                                       #   (+ removed / lost / damaged, - returned or found)
    "stored": [                        # cost rows already in DataDoe for this SKU and ASIN
      {"from": "YYYY-MM-DD", "unit_cost": 5.10, "unit_shipping": 3.40, "supplier": "Acme"}
    ],
    "confirmed": [],                   # question codes the user has answered with "yes"
    "check": {                         # is the lot used by this marketplace only?
      "from": "YYYY-MM-DD",            #   first day of the check period, on or before anchor_date
      "orders_amazon": {"YYYY-MM-DD": 4},     # Amazon-fulfilled units of this marketplace by order
                                              #   date, cancelled lines left out, starting 2 days
                                              #   before "from"
      "ledger_shipments": {"YYYY-MM-DD": 4},  # units shipped per day (positive), all countries
      "other_marketplaces": {"DE": 0},        # units ordered on other marketplaces of the account
      "one_marketplace_confirmed": true       # the seller said the SKU is sold here only
    }
  }]
}

Rules (the same ones SKILL.md describes):
- Days run from anchor_date to data_day. Within a day the non-sale movement is applied
  first, then the sales.
- Units leave the oldest lot that still has units. Units that come back go to the lot in use.
- The cost of a day with sales is the average cost of the units sold that day (so a day that
  uses two lots gets a blended cost, written with 4 decimals). A day without sales takes the
  cost of the lot the next unit would come from.
- When the last lot is used up, the days after it are not judged: no row is proposed there
  and the stored rows there are left alone, until the next lot is added.
- A dated row must exist on every day on which the lots change the cost (the changeover day
  and the day after a blended day), whatever the difference in cost.
- A stored row is compared with the cost the lots give for its date to the cent, because
  DataDoe exports show two decimals. A stored row with a different cost is overwritten and
  keeps its own supplier name. Nothing is ever deleted.
- Stored rows dated later than data_day + 1 are reported and left alone.
- "ready_to_write" is true only when there are rows, no open question and no blocker.
  Questions can be confirmed by the user. Blockers cannot.
"""
import datetime as dt
import json
import math
import sys

CENT = 0.0051          # a stored cost within half a cent of the lots' cost is the same cost
EXACT = 1e-9
PACE_DAYS = 14
MANY_OVERWRITES = 3
SHIP_LAG_DAYS = 2      # an order can ship up to this many days after it was placed
MIN_CHECK_DAYS = 14
LEDGER_FLOOR = 0.8     # ledger shipments below this share of the orders: ledger days are missing


def _d(text):
    return dt.date.fromisoformat(str(text).strip()[:10])


def _same(a, b, tolerance=CENT):
    return (a is not None and b is not None
            and abs(a[0] - b[0]) < tolerance and abs(a[1] - b[1]) < tolerance)


def _num(value, name, sku, minimum=None):
    if isinstance(value, bool):
        raise ValueError(f"{sku}: {name} is not a number: {value!r}")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{sku}: {name} is not a number: {value!r}")
    if not math.isfinite(number):
        raise ValueError(f"{sku}: {name} is not a finite number")
    if minimum is not None and number < minimum:
        raise ValueError(f"{sku}: {name} must be at least {minimum}, got {value!r}")
    return number


def _whole(value, name, sku, minimum=None):
    number = _num(value, name, sku, minimum)
    if abs(number - round(number)) > 1e-9:
        raise ValueError(f"{sku}: {name} must be a whole number of units, got {value!r}")
    return int(round(number))


def _by_day(mapping, name, sku, minimum=None):
    out = {}
    if mapping is not None and not isinstance(mapping, dict):
        raise ValueError(f"{sku}: {name} must be an object of dates and units")
    for key, value in (mapping or {}).items():
        try:
            day = _d(key)
        except ValueError:
            raise ValueError(f"{sku}: {name} has a date that cannot be read: {key!r}")
        if day in out:
            raise ValueError(f"{sku}: {name} has the date {day} twice; add the units up first")
        out[day] = _whole(value, f"{name} on {key}", sku, minimum)
    return out


def _check_lot_is_not_shared(check, sku, anchor, data_day):
    """Blockers that keep a SKU out of the write. None of them can be confirmed away."""
    if not isinstance(check, dict):
        return [{"code": "CHECK_NOT_RUN",
                 "note": "No check data was passed in. Without it the lot may be shared with another marketplace."}], None
    blockers = []
    try:
        start = _d(check["from"])
    except (KeyError, ValueError, TypeError):
        raise ValueError(f"{sku}: check.from is missing or cannot be read")
    orders = _by_day(check.get("orders_amazon"), "check.orders_amazon", sku, 0)
    shipped = _by_day(check.get("ledger_shipments"), "check.ledger_shipments", sku, 0)
    elsewhere = check.get("other_marketplaces") or {}
    if not isinstance(elsewhere, dict):
        raise ValueError(f"{sku}: check.other_marketplaces must be an object of marketplace and units")
    elsewhere = {str(name): _whole(units, f"check.other_marketplaces {name}", sku, 0) for name, units in elsewhere.items()}

    if start > anchor:
        blockers.append({"code": "CHECK_STARTS_AFTER_ANCHOR", "check_from": start.isoformat(),
                         "note": "The check must cover every counted day: start it on or before the anchor date."})
    if (data_day - start).days + 1 < MIN_CHECK_DAYS:
        blockers.append({"code": "CHECK_PERIOD_TOO_SHORT", "days": (data_day - start).days + 1,
                         "note": f"Fewer than {MIN_CHECK_DAYS} days of orders and ledger to compare."})
    if check.get("one_marketplace_confirmed") is not True:
        blockers.append({"code": "NOT_CONFIRMED_ONE_MARKETPLACE",
                         "note": "The seller has not said that this SKU is sold on this marketplace only."})
    sold_elsewhere = {name: units for name, units in elsewhere.items() if units > 0}
    if sold_elsewhere:
        blockers.append({"code": "SOLD_ON_OTHER_MARKETPLACE", "units": sold_elsewhere,
                         "note": "Orders of this SKU exist on another marketplace of the same Amazon account. The lot is shared."})

    cum_orders = sum(orders.get(start - dt.timedelta(n), 0) for n in range(1, SHIP_LAG_DAYS + 1))
    cum_shipped = 0
    first_ahead, largest_excess = None, 0
    day = start
    while day <= data_day:
        cum_orders += orders.get(day, 0)
        cum_shipped += shipped.get(day, 0)
        if cum_shipped > cum_orders:
            first_ahead = first_ahead or day
            largest_excess = max(largest_excess, cum_shipped - cum_orders)
        day += dt.timedelta(1)
    summary = {"from": start.isoformat(), "to": data_day.isoformat(),
               "ledger_shipments": cum_shipped, "orders_amazon": cum_orders}
    if first_ahead:
        blockers.append({"code": "SHIPMENTS_NOT_EXPLAINED", "first_day": first_ahead.isoformat(),
                         "largest_excess": largest_excess, **summary,
                         "note": "More units left FBA than this marketplace's orders explain: the lot is shared "
                                 "with another marketplace or channel, or the orders are incomplete."})
    settled = data_day - dt.timedelta(3)
    orders_settled = sum(units for when, units in orders.items() if start <= when <= settled)
    shipped_settled = sum(units for when, units in shipped.items() if start <= when <= settled)
    if orders_settled - shipped_settled > 3 and shipped_settled < LEDGER_FLOOR * orders_settled:
        blockers.append({"code": "LEDGER_INCOMPLETE", "ledger_shipments": shipped_settled,
                         "orders_amazon": orders_settled,
                         "note": "The ledger shows far fewer shipments than orders: ledger days are missing."})
    return blockers, summary


def calculate_sku(item, data_day):
    sku = str(item.get("sku", "")).strip()
    if not sku:
        raise ValueError("a SKU entry has no sku")
    try:
        anchor = _d(item["anchor_date"])
    except (KeyError, ValueError):
        raise ValueError(f"{sku}: anchor_date is missing or cannot be read")
    if anchor > data_day:
        raise ValueError(f"{sku}: anchor_date {anchor} is after data_day {data_day}")
    raw_lots = item.get("lots") or []
    if not raw_lots:
        raise ValueError(f"{sku}: no lots")
    lots = []
    for position, raw in enumerate(raw_lots):
        name = str(raw.get("lot") or f"lot {position + 1}")
        units = _whole(raw.get("units"), f"units of {name}", sku, 0)
        lots.append({
            "lot": name,
            "units_at_start": units,
            "left": units,
            "cost": (_num(raw.get("unit_cost"), f"unit_cost of {name}", sku, 0),
                     _num(raw.get("unit_shipping", 0) or 0, f"unit_shipping of {name}", sku, 0)),
            "first_day_used": None,
            "ran_out_on": None,
        })
    if lots[0]["units_at_start"] == 0:
        raise ValueError(f"{sku}: the first lot has no units left on {anchor}; start with the lot that is in use")
    sold = _by_day(item.get("sold"), "sold", sku, 0)
    other = _by_day(item.get("other_out"), "other_out", sku)
    stored, suppliers = {}, {}
    for row in item.get("stored") or []:
        day = _d(row["from"])
        if day in stored:
            raise ValueError(f"{sku}: two stored rows share the date {day}; pass the rows of one ASIN and currency")
        stored[day] = (_num(row.get("unit_cost"), f"stored unit_cost on {day}", sku),
                       _num(row.get("unit_shipping", 0) or 0, f"stored unit_shipping on {day}", sku))
        supplier = row.get("supplier")
        suppliers[day] = str(supplier).strip() if supplier not in (None, "") and str(supplier).strip() else None
    confirmed = {str(code) for code in (item.get("confirmed") or [])}

    flags = []
    questions = []
    blockers, check_summary = _check_lot_is_not_shared(item.get("check"), sku, anchor, data_day)

    outside = sum(abs(units) for day, units in list(sold.items()) + list(other.items())
                  if day < anchor or day > data_day)
    if outside:
        flags.append({"code": "UNITS_OUTSIDE_COUNTED_DAYS", "units": outside,
                      "note": f"Movements dated before {anchor} or after {data_day} were ignored."})

    def in_use():
        for index, lot in enumerate(lots):
            if lot["left"] > 0:
                return index
        return None

    def take(units, day):
        """Remove units from the oldest lots. Returns [(lot_index, units)] and the units not covered."""
        parts = []
        while units > 0:
            index = in_use()
            if index is None:
                break
            lot = lots[index]
            used = min(units, lot["left"])
            lot["left"] -= used
            units -= used
            if lot["first_day_used"] is None:
                lot["first_day_used"] = day
            if lot["left"] == 0:
                lot["ran_out_on"] = day
            parts.append((index, used))
        return parts, units

    def give_back(units):
        index = in_use()
        lots[index]["left"] += units

    days = [anchor + dt.timedelta(n) for n in range((data_day - anchor).days + 1)]
    after = data_day + dt.timedelta(1)
    target = {}
    day_notes = {}
    ended_on = None        # first day the lots no longer cover
    uncovered_units = 0
    for day in days:
        if ended_on is None and in_use() is None:
            ended_on = day     # the last lot was used up before this day began
        if ended_on:
            uncovered_units += max(other.get(day, 0), 0) + sold.get(day, 0)
            continue
        movement = other.get(day, 0)
        if movement > 0:
            _, missing = take(movement, day)
            if missing:
                ended_on, uncovered_units = day, missing + sold.get(day, 0)
                continue
        elif movement < 0:
            give_back(-movement)
        units = sold.get(day, 0)
        if units > 0:
            parts, missing = take(units, day)
            if missing:
                ended_on, uncovered_units = day, missing
                continue
            item_cost = sum(lots[i]["cost"][0] * n for i, n in parts) / units
            ship_cost = sum(lots[i]["cost"][1] * n for i, n in parts) / units
            target[day] = (round(item_cost, 4), round(ship_cost, 4))
            if len({i for i, _ in parts}) > 1:
                day_notes[day] = "blended: " + ", ".join(f"{n} from {lots[i]['lot']}" for i, n in parts)
        else:
            index = in_use()
            if index is None:
                ended_on = day     # a removal used up the last lot and nothing was sold today
                continue
            target[day] = lots[index]["cost"]
    if ended_on is None and in_use() is None:
        ended_on = after           # the last lot ran out on the last counted day
    if ended_on is None:
        target[after] = lots[in_use()]["cost"]
        judged = days + [after]
    else:
        judged = [day for day in days if day < ended_on]
        flags.append({"code": "LOTS_EXHAUSTED", "from": ended_on.isoformat(), "units": uncovered_units,
                      "note": "The lots are used up. Days from this date on are not judged and no cost row is "
                              "proposed there. Add the next lot."})

    # cost DataDoe applies just before the anchor date
    before_anchor = None
    earlier = [day for day in stored if day < anchor]
    if earlier:
        before_anchor = stored[max(earlier)]
    at_anchor = stored.get(anchor, before_anchor)
    if at_anchor is None:
        flags.append({"code": "NO_STORED_COST_BEFORE_ANCHOR",
                      "note": "No cost row applies on the anchor date. A row for the first lot is added there."})
    elif not _same(at_anchor, lots[0]["cost"]):
        questions.append({"code": "START_COST_DIFFERS",
                          "stored": {"unit_cost": at_anchor[0], "unit_shipping": at_anchor[1]},
                          "first_lot": {"unit_cost": lots[0]["cost"][0], "unit_shipping": lots[0]["cost"][1]},
                          "note": "The cost stored for the anchor date is not the first lot's cost. Which one is right?"})
    for lot in lots:
        if lot["cost"][0] + lot["cost"][1] == 0:
            questions.append({"code": "ZERO_COST_LOT", "lot": lot["lot"],
                              "note": "This lot has a cost of 0. Is that intended?"})

    writes = []
    cogs_change = 0.0
    stored_only = before_anchor   # the cost DataDoe applies today, before any row from this run
    previous = None               # the lots' cost on the day before
    for day in judged:
        row = stored.get(day)
        if row is not None:
            stored_only = row
        if previous is None:
            # first counted day: compare with whatever DataDoe applies on it
            needed = not _same(stored_only, target[day])
        elif not _same(target[day], previous, EXACT):
            # the lots change the cost today: this day needs a dated row of its own
            needed = row is None or not _same(row, target[day])
        else:
            # same cost as the day before: only a stored row that says otherwise is wrong
            needed = row is not None and not _same(row, target[day])
        if needed:
            writes.append({
                "from": day.isoformat(),
                "unit_cost": target[day][0],
                "unit_shipping": target[day][1],
                "action": "overwrite" if row is not None else "add",
                "replaces": ({"unit_cost": row[0], "unit_shipping": row[1]} if row is not None else None),
                "supplier": suppliers.get(day) if row is not None else None,
                "cost_applied_now": ({"unit_cost": stored_only[0], "unit_shipping": stored_only[1]} if stored_only else None),
                "note": day_notes.get(day, ""),
            })
        units = sold.get(day, 0) if day <= data_day else 0
        if units:
            old_total = (stored_only[0] + stored_only[1]) if stored_only else 0.0
            cogs_change += units * ((target[day][0] + target[day][1]) - old_total)
        previous = target[day]

    if sum(1 for write in writes if write["action"] == "overwrite") >= MANY_OVERWRITES:
        questions.append({"code": "MANY_OVERWRITES",
                          "note": "Several stored rows would be overwritten. Were the lots corrected since the last "
                                  "run, or does something else write costs for this SKU?"})

    last_judged = judged[-1] if judged else None
    left_alone = []
    for day in sorted(stored):
        if day >= anchor and (last_judged is None or day > last_judged):
            reason = "after the lots ran out" if ended_on and day <= after else "after the counted days"
            left_alone.append({"from": day.isoformat(), "unit_cost": stored[day][0],
                               "unit_shipping": stored[day][1], "reason": reason})

    index = in_use()
    window = [data_day - dt.timedelta(n) for n in range(PACE_DAYS) if data_day - dt.timedelta(n) >= anchor]
    net_out = sum(sold.get(day, 0) + other.get(day, 0) for day in window)
    pace = net_out / len(window) if window else 0.0
    projection = None
    if ended_on is None and pace > 0:
        projection = {"lot": lots[index]["lot"], "units_left": lots[index]["left"],
                      "units_per_day": round(pace, 2), "pace_days": len(window),
                      "runs_out_about": (data_day + dt.timedelta(math.ceil(lots[index]["left"] / pace))).isoformat()}

    open_questions = [question for question in questions if question["code"] not in confirmed]
    return {
        "sku": sku,
        "anchor_date": anchor.isoformat(),
        "data_day": data_day.isoformat(),
        "units_sold": sum(sold.get(day, 0) for day in days),
        "other_units_out": sum(other.get(day, 0) for day in days),
        "lots": [{"lot": lot["lot"], "units_at_start": lot["units_at_start"], "units_left": lot["left"],
                  "unit_cost": lot["cost"][0], "unit_shipping": lot["cost"][1],
                  "first_day_used": lot["first_day_used"].isoformat() if lot["first_day_used"] else None,
                  "ran_out_on": lot["ran_out_on"].isoformat() if lot["ran_out_on"] else None} for lot in lots],
        "lot_in_use": lots[index]["lot"] if index is not None else None,
        "rows_to_write": writes,
        "ready_to_write": bool(writes) and not open_questions and not blockers,
        "questions": open_questions,
        "blockers": blockers,
        "check": check_summary,
        "cogs_change_for_counted_days": round(cogs_change, 2),
        "stored_rows_left_alone": left_alone,
        "projection": projection,
        "flags": flags,
    }


def calculate(document):
    try:
        data_day = _d(document["data_day"])
    except (KeyError, ValueError, TypeError):
        return {"error": "data_day is missing or cannot be read (use YYYY-MM-DD)", "results": [], "errors": []}
    results, errors = [], []
    seen = set()
    for item in document.get("skus") or []:
        try:
            if item.get("sku") in seen:
                raise ValueError(f"{item.get('sku')}: listed twice")
            seen.add(item.get("sku"))
            results.append(calculate_sku(item, data_day))
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            errors.append({"sku": item.get("sku") if isinstance(item, dict) else None, "error": str(error)})
    return {"data_day": data_day.isoformat(), "results": results, "errors": errors}


def _no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"the key {key!r} appears twice in one JSON object")
        out[key] = value
    return out


def _apply(stored, writes, decimals=None):
    rows = {row["from"]: dict(row) for row in stored}
    for write in writes:
        cost, shipping = write["unit_cost"], write["unit_shipping"]
        if decimals is not None:
            cost, shipping = round(cost, decimals), round(shipping, decimals)
        rows[write["from"]] = {"from": write["from"], "unit_cost": cost, "unit_shipping": shipping}
    return [rows[key] for key in sorted(rows)]


def selftest():
    def good_check(start="2026-10-01", end="2026-11-10", units=4):
        first, last = _d(start) - dt.timedelta(SHIP_LAG_DAYS), _d(end)
        span = [(first + dt.timedelta(n)).isoformat() for n in range((last - first).days + 1)]
        return {"from": start, "orders_amazon": {day: units for day in span},
                "ledger_shipments": {day: units for day in span if day >= start},
                "other_marketplaces": {}, "one_marketplace_confirmed": True}

    def run(item, data_day="2026-11-10"):
        out = calculate({"data_day": data_day, "skus": [{"check": good_check(end=data_day), **item}]})
        assert not out["errors"], out["errors"]
        return out["results"][0]

    def rows(result, *fields):
        return [tuple(write[field] for field in fields) for write in result["rows_to_write"]]

    lots = [{"lot": "A", "units": 10, "unit_cost": 5, "unit_shipping": 1},
            {"lot": "B", "units": 100, "unit_cost": 6, "unit_shipping": 2}]
    base = {"sku": "S", "anchor_date": "2026-11-01", "stored": [{"from": "2020-01-01", "unit_cost": 5, "unit_shipping": 1}]}
    four_days = {"2026-11-01": 4, "2026-11-02": 4, "2026-11-03": 4, "2026-11-04": 4}

    # 1. lot A ends in the middle of 3 Nov: blended row that day, lot B from 4 Nov
    r = run({**base, "lots": lots, "sold": four_days})
    assert rows(r, "from", "unit_cost", "unit_shipping", "action") == [
        ("2026-11-03", 5.5, 1.5, "add"), ("2026-11-04", 6.0, 2.0, "add")], r["rows_to_write"]
    assert r["lots"][0]["ran_out_on"] == "2026-11-03" and r["lots"][1]["units_left"] == 94
    assert r["cogs_change_for_counted_days"] == 12.0 and r["ready_to_write"] is True and r["blockers"] == []

    # 2. lot A ends exactly at the end of 2 Nov: no blended row, lot B from 3 Nov even without sales
    r = run({**base, "lots": [{**lots[0], "units": 8}, lots[1]], "sold": {"2026-11-01": 4, "2026-11-02": 4, "2026-11-05": 1}})
    assert rows(r, "from", "unit_cost") == [("2026-11-03", 6.0)], r["rows_to_write"]

    # 3. a removal empties lot A on the anchor day: lot B's cost from that day
    r = run({**base, "lots": [{**lots[0], "units": 3}, lots[1]], "other_out": {"2026-11-01": 3}, "sold": {"2026-11-01": 2}})
    assert rows(r, "from", "unit_cost") == [("2026-11-01", 6.0)], r["rows_to_write"]

    # 4. a stored row that switched too early is overwritten with its own supplier name, never deleted
    stale = base["stored"] + [{"from": "2026-11-02", "unit_cost": 6, "unit_shipping": 2, "supplier": "Acme"}]
    r = run({**base, "stored": stale, "lots": lots, "sold": four_days})
    assert rows(r, "from", "unit_cost", "action", "supplier") == [
        ("2026-11-02", 5.0, "overwrite", "Acme"), ("2026-11-03", 5.5, "add", None), ("2026-11-04", 6.0, "add", None)], r["rows_to_write"]
    assert r["cogs_change_for_counted_days"] == -12.0

    # 5. a sellable return goes back to the lot in use
    r = run({**base, "lots": [{**lots[0], "units": 2}, lots[1]], "other_out": {"2026-11-01": -1},
             "sold": {"2026-11-01": 3, "2026-11-02": 1}})
    assert rows(r, "from", "unit_cost") == [("2026-11-02", 6.0)], r["rows_to_write"]

    # 6. more units sold than the lots hold: nothing is proposed from that day on, and a
    #    correct stored row there is not overwritten with the old cost
    planned = base["stored"] + [{"from": "2026-11-03", "unit_cost": 6, "unit_shipping": 2}]
    r = run({**base, "stored": planned, "lots": [lots[0]],
             "sold": {"2026-11-01": 6, "2026-11-02": 6, "2026-11-03": 6, "2026-11-04": 6}}, data_day="2026-11-05")
    assert r["rows_to_write"] == [] and r["ready_to_write"] is False, r["rows_to_write"]
    assert r["flags"][0]["code"] == "LOTS_EXHAUSTED" and r["flags"][0]["from"] == "2026-11-02" and r["flags"][0]["units"] == 14
    assert r["stored_rows_left_alone"][0]["reason"] == "after the lots ran out" and r["projection"] is None

    # 6b. a changeover before the lots ran out is still proposed
    r = run({**base, "lots": [{**lots[0], "units": 4}, {**lots[1], "units": 5}], "sold": four_days})
    assert rows(r, "from", "unit_cost") == [("2026-11-02", 6.0)] and r["flags"][0]["from"] == "2026-11-03", r

    # 6c. the last lot ends exactly on a sale: the next day's stored row is not touched,
    #     because no lot says what the next unit costs
    r = run({**base, "stored": [{"from": "2020-01-01", "unit_cost": 5, "unit_shipping": 0},
                                {"from": "2026-11-02", "unit_cost": 9, "unit_shipping": 0}],
             "lots": [{"lot": "A", "units": 2, "unit_cost": 5, "unit_shipping": 0}], "sold": {"2026-11-01": 2}},
            data_day="2026-11-03")
    assert r["rows_to_write"] == [] and r["ready_to_write"] is False, r["rows_to_write"]
    assert r["flags"][0] == {**r["flags"][0], "code": "LOTS_EXHAUSTED", "from": "2026-11-02", "units": 0}
    assert r["stored_rows_left_alone"][0]["from"] == "2026-11-02"
    #     ... also when it ends on the last counted day: no row for the day after
    r = run({**base, "lots": [{**lots[0], "units": 4}], "sold": {"2026-11-10": 4}})
    assert r["rows_to_write"] == [] and r["flags"][0]["from"] == "2026-11-11", r

    # 7. running again after the rows were written proposes nothing - also when the stored
    #    rows are read back rounded to two decimals, as DataDoe exports show them
    item = {**base, "lots": [{**lots[0], "units": 11, "unit_cost": 6.2, "unit_shipping": 0.8},
                             {**lots[1], "unit_cost": 6.9, "unit_shipping": 0.8}],
            "stored": [{"from": "2020-01-01", "unit_cost": 6.2, "unit_shipping": 0.8}], "sold": {"2026-11-01": 15, "2026-11-02": 15}}
    first = run(item)
    assert rows(first, "from", "unit_cost") == [("2026-11-01", 6.3867), ("2026-11-02", 6.9)], first["rows_to_write"]
    for decimals in (None, 2):
        again = run({**item, "stored": _apply(item["stored"], first["rows_to_write"], decimals)})
        assert again["rows_to_write"] == [], (decimals, again["rows_to_write"])

    # 7b. a blended day always gets a row of its own on the next day, even when the next lot
    #     is less than half a cent away - otherwise the blend stays on every later sale
    near = {**base, "stored": [{"from": "2020-01-01", "unit_cost": 9, "unit_shipping": 0}],
            "lots": [{"lot": "A", "units": 1, "unit_cost": 9, "unit_shipping": 0},
                     {"lot": "B", "units": 20000, "unit_cost": 10, "unit_shipping": 0}],
            "sold": {"2026-11-01": 1000, "2026-11-02": 5000}}
    r = run(near)
    assert rows(r, "from", "unit_cost") == [("2026-11-01", 9.999), ("2026-11-02", 10.0)], r["rows_to_write"]
    #     ... and when only the blended row was stored, the missing next-day row is found on a re-run
    half = _apply(near["stored"], r["rows_to_write"][:1], 2)
    assert rows(run({**near, "stored": half}), "from", "unit_cost", "action") == [("2026-11-02", 10.0, "add")]
    assert run({**near, "stored": _apply(near["stored"], r["rows_to_write"], 2)})["rows_to_write"] == []

    # 8. a planned row after data_day + 1 is left alone while the lot still has units
    planned = base["stored"] + [{"from": "2026-11-20", "unit_cost": 6, "unit_shipping": 2}]
    r = run({**base, "stored": planned, "lots": lots, "sold": {"2026-11-01": 2}})
    assert r["rows_to_write"] == [] and r["stored_rows_left_alone"] == [
        {"from": "2026-11-20", "unit_cost": 6.0, "unit_shipping": 2.0, "reason": "after the counted days"}]

    # 9. the last counted day is a blended day: the new lot's cost starts the day after
    r = run({**base, "lots": lots, "sold": {"2026-11-09": 8, "2026-11-10": 4}})
    assert rows(r, "from", "unit_cost") == [("2026-11-10", 5.5), ("2026-11-11", 6.0)], r["rows_to_write"]

    # 10. the stored cost on the anchor date differs from the first lot: a question, not a silent write
    item = {**base, "stored": [{"from": "2020-01-01", "unit_cost": 4, "unit_shipping": 1}], "lots": lots, "sold": {"2026-11-01": 1}}
    r = run(item)
    assert rows(r, "from", "unit_cost", "action") == [("2026-11-01", 5.0, "add")]
    assert r["ready_to_write"] is False and r["questions"][0]["code"] == "START_COST_DIFFERS"
    assert run({**item, "confirmed": ["START_COST_DIFFERS"]})["ready_to_write"] is True

    # 11. two lots used up in one day: one blended cost over three lots
    three = [{"lot": "A", "units": 1, "unit_cost": 5, "unit_shipping": 0},
             {"lot": "B", "units": 2, "unit_cost": 6, "unit_shipping": 0},
             {"lot": "C", "units": 50, "unit_cost": 8, "unit_shipping": 0}]
    r = run({**base, "stored": [{"from": "2020-01-01", "unit_cost": 5, "unit_shipping": 0}], "lots": three, "sold": {"2026-11-01": 4}})
    assert rows(r, "from", "unit_cost") == [("2026-11-01", 6.25), ("2026-11-02", 8.0)], r["rows_to_write"]

    # 12. total cost of the units sold equals FIFO
    item = {**base, "lots": lots, "sold": {"2026-11-01": 3, "2026-11-02": 6, "2026-11-03": 7, "2026-11-06": 2}}
    r = run(item)
    written = _apply(item["stored"], r["rows_to_write"])
    def cost_on(day):
        applicable = [row for row in written if row["from"] <= day]
        return applicable[-1]["unit_cost"] + applicable[-1]["unit_shipping"]
    dated = sum(units * cost_on(day) for day, units in item["sold"].items())
    assert abs(dated - (10 * 6 + 8 * 8)) < 0.01, dated  # 10 units of lot A at 5+1, 8 of lot B at 6+2

    # 13. bad input is reported per SKU, never swallowed
    def error_of(item):
        out = calculate({"data_day": "2026-11-10", "skus": [item]})
        assert out["results"] == [], out
        return out["errors"][0]["error"]
    assert "at least 0" in error_of({**base, "lots": [{"lot": "A", "units": -1, "unit_cost": 5}]})
    assert "no units left" in error_of({**base, "lots": [{**lots[0], "units": 0}, lots[1]]})
    assert "twice" in error_of({**base, "lots": lots, "sold": {"2026-11-02": 7, "2026-11-02T00:00:00": 8}})
    assert "whole number" in error_of({**base, "lots": lots, "sold": {"2026-11-02": 1.5}})
    assert "check.from" in error_of({**base, "lots": lots, "check": {"orders_amazon": {}}})
    assert "error" in calculate({"data_day": "soon", "skus": []})

    # 14. movements outside the counted days are flagged, not silently dropped
    r = run({**base, "lots": lots, "sold": {"2026-10-30": 9, "2026-11-01": 1}})
    assert r["units_sold"] == 1 and r["flags"][0] == {
        "code": "UNITS_OUTSIDE_COUNTED_DAYS", "units": 9,
        "note": "Movements dated before 2026-11-01 or after 2026-11-10 were ignored."}

    # 15. three overwrites raise a question; a zero-cost lot raises a question
    noisy = base["stored"] + [{"from": f"2026-11-0{n}", "unit_cost": 7, "unit_shipping": 1} for n in (2, 4, 6)]
    r = run({**base, "stored": noisy, "lots": lots, "sold": {"2026-11-01": 1}})
    assert r["questions"][0]["code"] == "MANY_OVERWRITES" and r["ready_to_write"] is False
    r = run({**base, "lots": [lots[0], {**lots[1], "unit_cost": 0, "unit_shipping": 0}], "sold": {"2026-11-01": 1}})
    assert [q["code"] for q in r["questions"]] == ["ZERO_COST_LOT"]

    # 16. the projection lands on the day the last unit is sold
    r = run({**base, "anchor_date": "2026-11-09", "lots": [{**lots[0], "units": 60}],
             "sold": {"2026-11-09": 15, "2026-11-10": 15}}, data_day="2026-11-10")
    assert r["projection"]["units_left"] == 30 and r["projection"]["runs_out_about"] == "2026-11-12", r["projection"]

    # 17. a duplicated key in the JSON text is refused
    try:
        json.loads('{"data_day": "2026-11-10", "data_day": "2026-11-11"}', object_pairs_hook=_no_duplicate_keys)
        raise AssertionError("duplicate key accepted")
    except ValueError:
        pass

    # 18. the lot must belong to this marketplace alone; none of these can be confirmed away
    ready = {**base, "lots": lots, "sold": four_days, "confirmed": ["SHIPMENTS_NOT_EXPLAINED", "CHECK_NOT_RUN"]}
    def blocked(check):
        result = calculate({"data_day": "2026-11-10", "skus": [{**ready, "check": check}]})["results"][0]
        assert result["ready_to_write"] is False and result["rows_to_write"], result
        return [blocker["code"] for blocker in result["blockers"]]
    assert blocked(None) == ["CHECK_NOT_RUN"]
    assert blocked({**good_check(), "one_marketplace_confirmed": False}) == ["NOT_CONFIRMED_ONE_MARKETPLACE"]
    assert blocked({**good_check(), "other_marketplaces": {"DE": 2, "FR": 0}}) == ["SOLD_ON_OTHER_MARKETPLACE"]
    assert blocked(good_check(start="2026-11-02")) == ["CHECK_STARTS_AFTER_ANCHOR", "CHECK_PERIOD_TOO_SHORT"]
    #     shipments that pass everything ordered so far by two units: the ledger is ahead from that day
    leak = good_check()
    leak["ledger_shipments"]["2026-10-20"] += SHIP_LAG_DAYS * 4 + 2
    result = calculate({"data_day": "2026-11-10", "skus": [{**ready, "check": leak}]})["results"][0]
    assert [b["code"] for b in result["blockers"]] == ["SHIPMENTS_NOT_EXPLAINED"]
    assert result["blockers"][0]["first_day"] == "2026-10-20" and result["blockers"][0]["largest_excess"] == 2
    #     a gap smaller than the orders still in flight cannot be seen in the ledger alone;
    #     that case is covered by the other marketplaces' orders and by the seller's answer
    hidden = good_check()
    hidden["ledger_shipments"]["2026-10-20"] += 2
    assert calculate({"data_day": "2026-11-10", "skus": [{**ready, "check": hidden}]})["results"][0]["blockers"] == []
    #     shipments one day behind the orders are normal and pass
    lagging = good_check()
    lagging["ledger_shipments"] = {(_d(day) + dt.timedelta(1)).isoformat(): units
                                   for day, units in lagging["ledger_shipments"].items() if day < "2026-11-10"}
    assert calculate({"data_day": "2026-11-10", "skus": [{**ready, "check": lagging}]})["results"][0]["ready_to_write"] is True
    #     a ledger with half of the shipments missing
    holes = good_check()
    holes["ledger_shipments"] = {day: units for day, units in holes["ledger_shipments"].items() if day[-1] in "02468"}
    assert blocked(holes) == ["LEDGER_INCOMPLETE"]
    print("selftest: 18 cases passed")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        selftest()
    else:
        try:
            with (open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin) as source:
                document = json.load(source, object_pairs_hook=_no_duplicate_keys)
            result = calculate(document)
        except (OSError, ValueError) as error:
            result = {"error": f"input could not be read: {error}", "results": [], "errors": []}
        print(json.dumps(result, indent=2))
        if result.get("error"):
            sys.exit(2)
