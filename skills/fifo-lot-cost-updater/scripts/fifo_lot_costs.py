#!/usr/bin/env python3
"""FIFO lot cost calculator for the DataDoe skill `fifo-lot-cost-updater`.

Reads one JSON document (file path as the first argument, or stdin) and prints one JSON
document. It only calculates: it never calls DataDoe and never writes anything.

Input:
{
  "data_day": "YYYY-MM-DD",            # last day with complete data
  "evidence_read_at": "2026-12-02T10:15:00Z",  # when the oldest of the order, ledger and
                                       #   other-marketplace exports was created (UTC)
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
- Nothing is assumed from a missing key. "sold", "other_out", "stored" and the three maps of
  "check" must all be there; an empty map means a completed read that found nothing.
  "sold" must also hold at least the Amazon-fulfilled units of "check.orders_amazon".
- Order, ledger and marketplace data older than 15 minutes is expired: read it again.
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
EVIDENCE_MAX_AGE = dt.timedelta(minutes=15)
EVIDENCE_CLOCK_SLACK = dt.timedelta(minutes=5)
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
    if not isinstance(mapping, dict):
        raise ValueError(f"{sku}: {name} is missing; pass an object of dates and units, "
                         "empty when the read found nothing")
    for key, value in mapping.items():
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
    missing = [key for key in ("orders_amazon", "ledger_shipments", "other_marketplaces")
               if not isinstance(check.get(key), dict)]
    if missing:
        # a read that was not done is not a read that found nothing
        blockers.append({"code": "CHECK_DATA_MISSING", "missing": missing,
                         "note": "These reads were not passed in. Pass every map, empty when a completed read "
                                 "found no activity."})
    orders = _by_day(check.get("orders_amazon") if "orders_amazon" not in missing else {}, "check.orders_amazon", sku, 0)
    shipped = _by_day(check.get("ledger_shipments") if "ledger_shipments" not in missing else {}, "check.ledger_shipments", sku, 0)
    elsewhere = check.get("other_marketplaces") if "other_marketplaces" not in missing else {}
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
    if missing:
        return blockers, None      # the comparison below would be made on data that is not there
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


def _evidence_blockers(read_at, now):
    """Order, ledger and marketplace data is only good for a short while (pending orders cancel)."""
    if read_at in (None, ""):
        return [{"code": "EVIDENCE_TIME_MISSING",
                 "note": "evidence_read_at was not passed in: the creation time (UTC) of the oldest order, "
                         "ledger or other-marketplace export."}]
    try:
        moment = dt.datetime.fromisoformat(str(read_at).strip().replace("Z", "+00:00"))
    except ValueError:
        return [{"code": "EVIDENCE_TIME_MISSING", "note": f"evidence_read_at cannot be read: {read_at!r}"}]
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    age = now - moment
    if age > EVIDENCE_MAX_AGE or age < -EVIDENCE_CLOCK_SLACK:
        return [{"code": "EVIDENCE_EXPIRED", "read_at": moment.isoformat(), "minutes_old": round(age.total_seconds() / 60),
                 "note": "The orders, the ledger and the other marketplaces were read more than 15 minutes ago. "
                         "Read them again before writing."}]
    return []


def calculate_sku(item, data_day, evidence=()):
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
    if not isinstance(item.get("stored"), list):
        raise ValueError(f"{sku}: stored is missing; pass the cost rows read from DataDoe, "
                         "an empty list when the read found none")
    stored, suppliers = {}, {}
    for row in item["stored"]:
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
    blockers = list(evidence) + blockers
    check = item.get("check")
    if isinstance(check, dict) and isinstance(check.get("orders_amazon"), dict):
        # "sold" holds every unit ordered, "orders_amazon" the Amazon-fulfilled part of it:
        # a day with more Amazon orders than units sold means "sold" is incomplete
        amazon = _by_day(check["orders_amazon"], "check.orders_amazon", sku, 0)
        short = [day for day in sorted(amazon) if anchor <= day <= data_day and amazon[day] > sold.get(day, 0)]
        if short:
            blockers.append({"code": "SOLD_UNITS_INCOMPLETE", "first_day": short[0].isoformat(), "days": len(short),
                             "note": "On these days the check holds more Amazon-fulfilled units than \"sold\" does. "
                                     "\"sold\" must hold every unit ordered; the lots would look fuller than they are."})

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
            if len({i for i, _ in parts}) == 1:
                # one lot: its cost exactly as given, the same value an idle day gets
                target[day] = lots[parts[0][0]]["cost"]
            else:
                item_cost = sum(lots[i]["cost"][0] * n for i, n in parts) / units
                ship_cost = sum(lots[i]["cost"][1] * n for i, n in parts) / units
                target[day] = (round(item_cost, 4), round(ship_cost, 4))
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


def calculate(document, now=None):
    try:
        data_day = _d(document["data_day"])
    except (KeyError, ValueError, TypeError):
        return {"error": "data_day is missing or cannot be read (use YYYY-MM-DD)", "results": [], "errors": []}
    evidence = _evidence_blockers(document.get("evidence_read_at"), now or dt.datetime.now(dt.timezone.utc))
    results, errors = [], []
    seen = set()
    for item in document.get("skus") or []:
        try:
            if item.get("sku") in seen:
                raise ValueError(f"{item.get('sku')}: listed twice")
            seen.add(item.get("sku"))
            results.append(calculate_sku(item, data_day, evidence))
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
    now = dt.datetime(2026, 11, 11, 9, 0, tzinfo=dt.timezone.utc)
    read_at = "2026-11-11T08:55:00Z"

    def calc(document, **overrides):
        return calculate({"evidence_read_at": read_at, **document, **overrides}, now=now)

    def good_check(sold=None, anchor="2026-11-01", start="2026-10-01", end="2026-11-10", units=4):
        """A check that passes: steady orders before the anchor, the SKU's own sales after it,
        and a ledger that ships every order on the day it was placed."""
        first, last = _d(start) - dt.timedelta(SHIP_LAG_DAYS), _d(end)
        span = [(first + dt.timedelta(n)).isoformat() for n in range((last - first).days + 1)]
        orders = {day: (units if day < anchor else (sold or {}).get(day, 0)) for day in span}
        orders = {day: count for day, count in orders.items() if count}
        return {"from": start, "orders_amazon": orders,
                "ledger_shipments": {day: count for day, count in orders.items() if day >= start},
                "other_marketplaces": {}, "one_marketplace_confirmed": True}

    def run(item, data_day="2026-11-10"):
        check = good_check(item.get("sold"), item.get("anchor_date", "2026-11-01"), end=data_day)
        out = calc({"data_day": data_day, "skus": [{"sold": {}, "other_out": {}, "check": check, **item}]})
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

    # 7c. one lot with a cost of five decimals: days with and without sales carry the same
    #     cost, so no row is proposed because of the activity alone
    fine = {"lot": "A", "units": 100, "unit_cost": 1.23456, "unit_shipping": 0.10001}
    quiet = {**base, "stored": [{"from": "2020-01-01", "unit_cost": 1.23456, "unit_shipping": 0.10001}],
             "lots": [fine], "sold": {"2026-11-01": 2, "2026-11-03": 2}}
    assert run(quiet, data_day="2026-11-05")["rows_to_write"] == []
    assert run({**quiet, "stored": [{"from": "2020-01-01", "unit_cost": 1.23, "unit_shipping": 0.1}]},
               data_day="2026-11-05")["rows_to_write"] == []
    #     ... while a real change of lot still gets its rows
    r = run({**quiet, "lots": [{**fine, "units": 3}, {"lot": "B", "units": 50, "unit_cost": 1.5, "unit_shipping": 0.10001}]},
            data_day="2026-11-05")
    assert rows(r, "from", "unit_cost") == [("2026-11-03", 1.3673), ("2026-11-04", 1.5)], r["rows_to_write"]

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

    # 13. bad or missing input is reported per SKU, never swallowed and never read as "nothing happened"
    complete = {**base, "lots": lots, "sold": {}, "other_out": {}, "check": good_check()}
    def error_of(item):
        out = calc({"data_day": "2026-11-10", "skus": [item]})
        assert out["results"] == [], out
        return out["errors"][0]["error"]
    assert "at least 0" in error_of({**complete, "lots": [{"lot": "A", "units": -1, "unit_cost": 5}]})
    assert "no units left" in error_of({**complete, "lots": [{**lots[0], "units": 0}, lots[1]]})
    assert "twice" in error_of({**complete, "sold": {"2026-11-02": 7, "2026-11-02T00:00:00": 8}})
    assert "whole number" in error_of({**complete, "sold": {"2026-11-02": 1.5}})
    assert "check.from" in error_of({**complete, "check": {"orders_amazon": {}}})
    for key in ("sold", "other_out", "stored"):
        assert f"{key} is missing" in error_of({name: value for name, value in complete.items() if name != key}), key
    assert "error" in calc({"data_day": "soon", "skus": []})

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
    ready = {**base, "lots": lots, "sold": four_days, "other_out": {},
             "confirmed": ["SHIPMENTS_NOT_EXPLAINED", "CHECK_NOT_RUN", "CHECK_DATA_MISSING", "EVIDENCE_EXPIRED"]}
    def result_of(check, **document):
        out = calc({"data_day": "2026-11-10", "skus": [{**ready, "check": check}]}, **document)
        assert not out["errors"], out["errors"]
        return out["results"][0]
    def blocked(check, **document):
        result = result_of(check, **document)
        assert result["ready_to_write"] is False and result["rows_to_write"], result
        return [blocker["code"] for blocker in result["blockers"]]
    assert result_of(good_check(four_days))["ready_to_write"] is True
    assert blocked(None) == ["CHECK_NOT_RUN"]
    assert blocked({**good_check(four_days), "one_marketplace_confirmed": False}) == ["NOT_CONFIRMED_ONE_MARKETPLACE"]
    assert blocked({**good_check(four_days), "one_marketplace_confirmed": "yes"}) == ["NOT_CONFIRMED_ONE_MARKETPLACE"]
    assert blocked({**good_check(four_days), "other_marketplaces": {"DE": 2, "FR": 0}}) == ["SOLD_ON_OTHER_MARKETPLACE"]
    assert blocked(good_check(four_days, start="2026-11-02")) == ["CHECK_STARTS_AFTER_ANCHOR", "CHECK_PERIOD_TOO_SHORT"]
    #     shipments that pass everything ordered so far by two units: the ledger is ahead from that day
    leak = good_check(four_days)
    leak["ledger_shipments"]["2026-10-20"] += SHIP_LAG_DAYS * 4 + 2
    result = result_of(leak)
    assert [b["code"] for b in result["blockers"]] == ["SHIPMENTS_NOT_EXPLAINED"]
    assert result["blockers"][0]["first_day"] == "2026-10-20" and result["blockers"][0]["largest_excess"] == 2
    #     a gap smaller than the orders still in flight cannot be seen in the ledger alone;
    #     that case is covered by the other marketplaces' orders and by the seller's answer
    hidden = good_check(four_days)
    hidden["ledger_shipments"]["2026-10-20"] += 2
    assert result_of(hidden)["blockers"] == []
    #     shipments one day behind the orders are normal and pass
    lagging = good_check(four_days)
    lagging["ledger_shipments"] = {(_d(day) + dt.timedelta(1)).isoformat(): units
                                   for day, units in lagging["ledger_shipments"].items() if day < "2026-11-10"}
    assert result_of(lagging)["ready_to_write"] is True
    #     a ledger with half of the shipments missing
    holes = good_check(four_days)
    holes["ledger_shipments"] = {day: units for day, units in holes["ledger_shipments"].items() if day[-1] in "02468"}
    assert blocked(holes) == ["LEDGER_INCOMPLETE"]

    # 19. a read that was not done is not a read that found nothing: every map of the check
    #     must be passed, and only an explicit empty map means "no activity"
    result = result_of({"from": "2026-10-01", "one_marketplace_confirmed": True})
    assert result["ready_to_write"] is False and result["check"] is None
    assert result["blockers"] == [{**result["blockers"][0], "code": "CHECK_DATA_MISSING",
                                   "missing": ["orders_amazon", "ledger_shipments", "other_marketplaces"]}]
    without = {key: value for key, value in good_check(four_days).items() if key != "other_marketplaces"}
    result = result_of(without)
    assert result["ready_to_write"] is False and result["blockers"][0]["missing"] == ["other_marketplaces"]
    assert blocked({**good_check(four_days), "ledger_shipments": None}) == ["CHECK_DATA_MISSING"]
    assert result_of({"from": "2026-10-01", "orders_amazon": good_check(four_days)["orders_amazon"],
                      "ledger_shipments": {}, "other_marketplaces": {}, "one_marketplace_confirmed": True})["blockers"][0]["code"] == "LEDGER_INCOMPLETE"

    #     "sold" left empty or cut short while the check has the orders: lot A would never
    #     run out and last week's correct rows would be put back to the old cost
    written_last_week = base["stored"] + [{"from": "2026-11-03", "unit_cost": 5.5, "unit_shipping": 1.5},
                                          {"from": "2026-11-04", "unit_cost": 6, "unit_shipping": 2}]
    forgot = calc({"data_day": "2026-11-10", "skus": [{**ready, "stored": written_last_week, "sold": {}, "check": good_check(four_days)}]})["results"][0]
    assert forgot["rows_to_write"] and forgot["ready_to_write"] is False
    assert forgot["blockers"] == [{**forgot["blockers"][0], "code": "SOLD_UNITS_INCOMPLETE", "first_day": "2026-11-01", "days": 4}]

    # 20. order, ledger and marketplace data expires after 15 minutes
    assert blocked(good_check(four_days), evidence_read_at="2026-11-11T08:44:00Z") == ["EVIDENCE_EXPIRED"]
    assert blocked(good_check(four_days), evidence_read_at="2026-11-10T09:00:00+00:00") == ["EVIDENCE_EXPIRED"]
    assert blocked(good_check(four_days), evidence_read_at="2026-11-11T09:30:00Z") == ["EVIDENCE_EXPIRED"]
    assert blocked(good_check(four_days), evidence_read_at=None) == ["EVIDENCE_TIME_MISSING"]
    assert blocked(good_check(four_days), evidence_read_at="this morning") == ["EVIDENCE_TIME_MISSING"]
    assert result_of(good_check(four_days), evidence_read_at="2026-11-11T08:46:00Z")["ready_to_write"] is True
    #     why it matters: one unit left at 5, the next lot at 8, two pending orders give a 6.50
    #     blend; when one of them is cancelled the day's cost is 5 and the blend would be wrong
    last_unit = {**base, "stored": [{"from": "2020-01-01", "unit_cost": 5, "unit_shipping": 0}],
                 "lots": [{"lot": "A", "units": 1, "unit_cost": 5, "unit_shipping": 0},
                          {"lot": "B", "units": 50, "unit_cost": 8, "unit_shipping": 0}]}
    assert rows(run({**last_unit, "sold": {"2026-11-10": 2}}), "from", "unit_cost") == [("2026-11-10", 6.5), ("2026-11-11", 8.0)]
    assert rows(run({**last_unit, "sold": {"2026-11-10": 1}}), "from", "unit_cost") == [("2026-11-11", 8.0)]
    print("selftest: 20 cases passed")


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
