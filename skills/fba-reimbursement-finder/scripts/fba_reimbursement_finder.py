#!/usr/bin/env python3
"""FBA Reimbursement Finder - calculator.

Reads the DataDoe exports named in a run file and lists the FBA units Amazon may still owe
the seller, in four separate checks:

  inbound           units shipped to Amazon and not received on a closed shipment
  warehouse         units lost or damaged in a fulfillment center and not reconciled
  customer_returns  FBA refunds with no return and no reimbursement
  removals          removal parcels sent back to the seller, inside the claim window

It only reads files. It never calls Amazon or DataDoe.

Usage:
  fba_reimbursement_finder.py plan run.json            dates for every export, id lists
  fba_reimbursement_finder.py evaluate run.json [--out result.json] [--top 15]
  fba_reimbursement_finder.py --selftest

`today` in the run file must be the current date; `--replay` lifts that for an old run.
Python 3.8+, standard library only.
"""

import argparse
import calendar
import collections
import csv
import datetime as dt
import json
import os
import re
import sys
import tempfile

# ---------------------------------------------------------------------------------------
# Amazon claim windows, read from the public policy pages of each store on POLICY_READ_ON.
# inbound_months: claim no later than N months after the verified delivery date.
# warehouse_days: claim no later than N days after the day the loss was reported.
# returns_open_days / returns_close_days: claim from day A to day B after the refund.
# removal_open_days: not before N days after the last confirmed movement.
# removal_close_days: no later than N days after the removal shipment was created.
# ---------------------------------------------------------------------------------------
POLICY_READ_ON = "2026-12-03"
POLICY = {
    "US": {"inbound_months": 9, "warehouse_days": 60, "returns_open_days": 60,
           "returns_close_days": 120, "removal_open_days": 15, "removal_close_days": 75},
    # The Canadian page gives day 45 in its text and day 60 in its table: the later day is used.
    "CA": {"inbound_months": 9, "warehouse_days": 60, "returns_open_days": 60,
           "returns_close_days": 105, "removal_open_days": 15, "removal_close_days": 75},
    # The UK and German pages give 74 days in the text and 75 in the table: 74 is used.
    "UK": {"inbound_months": 6, "warehouse_days": 60, "returns_open_days": 45,
           "returns_close_days": 105, "removal_open_days": 15, "removal_close_days": 74},
    "DE": {"inbound_months": 6, "warehouse_days": 60, "returns_open_days": 45,
           "returns_close_days": 105, "removal_open_days": 15, "removal_close_days": 74},
}
# For a store that was not read: the most cautious value of the four above for every field.
CAUTIOUS = {"inbound_months": 6, "warehouse_days": 60, "returns_open_days": 60,
            "returns_close_days": 105, "removal_open_days": 15, "removal_close_days": 74}
POLICY_FIELDS = tuple(CAUTIOUS)
STORE_ALIASES = {"GB": "UK"}
# One Amazon seller account covers the marketplaces of one region: reimbursements and returns
# of another region are another report.
REGIONS = {"NA": ("US", "CA", "MX", "BR"),
           "EU": ("UK", "DE", "FR", "IT", "ES", "NL", "SE", "PL", "BE", "IE", "TR", "AE", "SA",
                  "EG", "IN", "ZA"),
           "FE": ("JP", "AU", "SG")}
REGION_OF = {code: region for region, codes in REGIONS.items() for code in codes}

EXPORT_LIMIT = 5000           # every export uses this limit: a file with this many rows is cut off
CHUNK_ROWS = 4500             # rows per shipment-lines export when planning
CHUNK_IDS = 100               # ids or SKUs per `in` filter value
CHUNK_CHARS = 3000            # characters per `in` filter value
URGENT_DAYS = 30              # a deadline this close is flagged
URGENT_DAYS_LEDGER = 45       # ... for a deadline counted from the first receive date
URGENT_DAYS_SHORT = 15        # ... for the checks with a window of weeks
RECEIVING_QUIET_DAYS = 14     # a shipment that received units more recently is still arriving
WAREHOUSE_WAIT_DAYS = 30      # the skill's own rule: give Amazon this long to reconcile
WAREHOUSE_LOOKBACK_DAYS = 30  # losses this much older than the window are read to place payments
URGENT_DAYS_REMOVAL = 30      # removals: counted to the earliest day the window can close
LEDGER_BEHIND_DAYS = 4        # a ledger older than this is reported as behind
STATUS_STALE_DAYS = 60        # an open shipment that last received units longer ago: status is old
RETURN_LOOKBACK_DAYS = 35     # a return can be booked this long before its refund is posted
RECEIPT_GAP_SHARE = 0.02      # ledger receipts may fall this far short of the units received
PLAN_TO_DELIVERY_DAYS = 90    # a shipment plan is delivered within this many days, or never
VALUE_HISTORY_REASONS = ("Lost_Inbound", "Lost_Warehouse", "Damaged_Warehouse")
LOST_CODES = ("M", "5")
DAMAGED_CODES = ("E", "6", "7", "H", "K", "U")
EMPTY = ("", "__EMPTY__", None)

REIMBURSEMENT_COLUMNS = ("date", "reimbursement_id", "case_id", "amazon_order_id", "reason",
                         "sku", "fnsku", "child_asin", "quantity_reimbursed_cash",
                         "quantity_reimbursed_inventory", "quantity_reimbursed_total",
                         "amount_per_unit", "amount_total", "currency_unit",
                         "original_reimbursement_id")
REQUIRED = {
    "receipts": ("reference_id", "first_receipt", "last_receipt", "units"),
    "planned_shipments": ("shipment_confirmation_id", "plan_created"),
    "shipments": ("shipment_confirmation_id", "fba_inbound_shipment_status",
                  "units_shipped", "units_received", "skus", "plan_created", "last_seen"),
    "shipment_lines": ("shipment_confirmation_id", "seller_sku", "fnsku", "quantity_shipped",
                       "quantity_received", "fba_inbound_shipment_status"),
    "reimbursements_losses": REIMBURSEMENT_COLUMNS,
    "reimbursements_customer_returns": REIMBURSEMENT_COLUMNS,
    "warehouse_events": ("date", "fnsku", "msku", "reference_id", "quantity",
                         "fulfillment_center", "disposition", "reason", "country",
                         "reconciled_quantity", "unreconciled_quantity"),
    "found": ("date", "fnsku", "units"),
    "refunds": ("amazon_order_id", "sku", "child_asin", "currency", "marketplace_country_code",
                "transaction_posted_date", "date", "refunded"),
    "returns": ("amazon_order_id", "sku", "child_asin", "marketplace_country_code", "units",
                "first_return"),
    "removal_shipments": ("fba_removal_order_id", "sku", "fnsku", "disposition", "request_date",
                          "shipment_date", "removal_shipment_no", "shipped_quantity", "carrier",
                          "fba_removal_shipment_tracking_number", "removal_order_type"),
    "costs": ("sku", "from", "cost_item_value", "cost_currency"),
}
# a value in these columns must be a date, or empty where the column may be empty
DATE_COLUMNS = {
    "receipts": ("first_receipt", "last_receipt"),
    "planned_shipments": ("plan_created",),
    "shipments": ("plan_created", "last_seen"),
    "reimbursements_losses": ("date",),
    "reimbursements_customer_returns": ("date",),
    "warehouse_events": ("date",),
    "found": ("date",),
    "refunds": ("transaction_posted_date", "date"),
    "returns": ("first_return",),
    "removal_shipments": ("request_date", "shipment_date"),
    "costs": ("from",),
}
CHECK_FILES = {
    "inbound": ("receipts", "planned_shipments", "shipments", "shipment_lines",
                "reimbursements_losses"),
    "warehouse": ("warehouse_events", "found", "reimbursements_losses"),
    "customer_returns": ("refunds", "returns", "reimbursements_customer_returns"),
    "removals": ("removal_shipments",),
}
CHECKS = ("inbound", "warehouse", "customer_returns", "removals")


# ------------------------------------------------------------------------------ helpers

class RunError(Exception):
    pass


def parse_day(value, what):
    try:
        return dt.date.fromisoformat(str(value or "")[:10])
    except ValueError:
        raise RunError("%s is not a date (YYYY-MM-DD): %r" % (what, value))


def day_or_none(value):
    try:
        return dt.date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def add_months(day, months):
    """Calendar months. 31 August + 6 months = 28 (or 29) February."""
    index = day.year * 12 + (day.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    return dt.date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def num(value):
    if value in EMPTY:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def units(value):
    number = num(value)
    return 0.0 if number is None else number


def whole(number):
    if number is None:
        return None
    return int(round(number)) if abs(number - round(number)) < 1e-9 else round(number, 2)


def money(number):
    return None if number is None else round(number + 0.0, 2)


def clean(value):
    return "" if value in EMPTY else str(value).strip()


def store_key(code):
    code = clean(code).upper()
    return STORE_ALIASES.get(code, code)


def policy_for(store, overrides):
    """Returns (policy, confirmed). A store that was not read gets the cautious values."""
    key = store_key(store)
    extra = (overrides or {}).get(key)
    if extra is not None:
        if not isinstance(extra, dict):
            raise RunError("policy.%s must be an object" % key)
        base = dict(POLICY[key]) if key in POLICY else {}
        for field in POLICY_FIELDS:
            if field in extra:
                value = extra[field]
                if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
                    raise RunError("policy.%s.%s must be a positive whole number" % (key, field))
                base[field] = value
        missing = [f for f in POLICY_FIELDS if f not in base]
        if missing:
            raise RunError("policy.%s misses: %s" % (key, ", ".join(missing)))
        if base["returns_open_days"] >= base["returns_close_days"] \
                or base["removal_open_days"] >= base["removal_close_days"]:
            raise RunError("policy.%s: a window must open before it closes" % key)
        return base, True
    if key in POLICY:
        return dict(POLICY[key]), True
    return dict(CAUTIOUS), False


def not_confirmed_note(store):
    return {"code": "POLICY_NOT_CONFIRMED",
            "message": "No claim window was read for store %s. The most cautious known windows "
                       "are used, so a row another store would still accept may be missing. "
                       "Read the store's policy pages and pass the numbers in `policy`." % store}


def add_money(totals, currency, amount):
    if amount is not None:
        key = clean(currency) or "?"
        totals[key] = round(totals.get(key, 0.0) + amount, 2)


class Files:
    """Reads the files of a run and reports what is wrong with them."""

    def __init__(self, run, base_dir):
        self.base_dir = base_dir
        self.groups = run.get("files") or {}
        if not isinstance(self.groups, dict):
            raise RunError("files must be an object")
        unknown = sorted(set(self.groups) - set(REQUIRED))
        if unknown:
            raise RunError("Unknown file group(s): %s" % ", ".join(unknown))
        self.cache = {}

    def has(self, group):
        return group in self.groups

    def read(self, group):
        """Returns (rows, problems). rows is None when there is any problem."""
        if group not in self.cache:
            self.cache[group] = self._read(group)
        return self.cache[group]

    def _read(self, group):
        def problem(code, message):
            return {"code": code, "files": group, "message": message}

        if group not in self.groups:
            return None, [problem("NOT_READ", "No %s file was given." % group)]
        entries = self.groups[group]
        if not isinstance(entries, list) or not entries:
            return None, [problem("NOT_READ", "files.%s lists no file. An export with no rows "
                                              "still gives a file: list it with rows 0." % group)]
        rows, problems = [], []
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("file"), str):
                problems.append(problem("FILE_ENTRY_INVALID", "Each entry of files.%s must be "
                                        '{"file": name, "rows": rowCount of the export}.' % group))
                continue
            path, declared = entry["file"], entry.get("rows")
            if not isinstance(declared, int) or isinstance(declared, bool) or declared < 0:
                problems.append(problem("ROW_COUNT_MISSING", "%s: give the export's rowCount "
                                                             "as rows." % path))
                continue
            if declared >= EXPORT_LIMIT:
                problems.append(problem("EXPORT_CUT_OFF", "%s: the export returned %d rows, the "
                                        "limit. It is cut off: read it again in smaller parts."
                                        % (path, declared)))
                continue
            full = path if os.path.isabs(path) else os.path.join(self.base_dir, path)
            if not os.path.isfile(full):
                problems.append(problem("FILE_MISSING", "File not found: %s" % path))
                continue
            with open(full, newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                header = reader.fieldnames or []
                part = list(reader)
            if len(part) != declared:
                problems.append(problem("ROW_COUNT_DIFFERS", "%s holds %d rows, the export "
                                        "returned %d. Download it again." % (path, len(part), declared)))
                continue
            broken = [n for n, row in enumerate(part, 2) if None in row or None in row.values()]
            if broken:
                problems.append(problem("RECORD_INCOMPLETE", "%s: %d record(s) do not have the "
                                        "fields of the header, the first on line %d. The file is "
                                        "cut off or damaged: download it again."
                                        % (path, len(broken), broken[0])))
                continue
            missing = [c for c in REQUIRED[group] if c not in header]
            if missing and (header or part):
                problems.append(problem("COLUMNS_MISSING", "%s misses the columns: %s"
                                        % (path, ", ".join(missing))))
                continue
            bad = [(c, row[c]) for row in part for c in DATE_COLUMNS.get(group, ())
                   if clean(row.get(c)) and day_or_none(row.get(c)) is None]
            if bad:
                problems.append(problem("DATE_NOT_READABLE", "%s: %d value(s) are not dates, for "
                                        "example %s = %r." % (path, len(bad), bad[0][0], bad[0][1])))
                continue
            for row in part:
                row["_file"] = path
            rows.extend(part)
        return (rows if not problems else None), problems


def load_run(path):
    with open(path, encoding="utf-8") as handle:
        try:
            run = json.load(handle)
        except ValueError as error:
            raise RunError("The run file is not valid JSON: %s" % error)
    if not isinstance(run, dict):
        raise RunError("The run file must be a JSON object")
    return run


def run_basics(run):
    today = parse_day(run.get("today"), "today")
    store = store_key(run.get("store"))
    if not re.match(r"^[A-Z]{2}$", store):
        raise RunError("store must be a two-letter marketplace code (US, CA, UK, DE, FR ...)")
    overrides = run.get("policy")
    if overrides is not None and not isinstance(overrides, dict):
        raise RunError("policy must be an object keyed by store")
    overrides = {store_key(k): v for k, v in (overrides or {}).items()}
    for key in overrides:
        policy_for(key, overrides)
    policy, confirmed = policy_for(store, overrides)
    return today, store, policy, confirmed, overrides


def day_range(run, key, fields):
    """Days from the run file, or a list of problems."""
    block = run.get(key)
    code = key.upper() + "_MISSING"
    if not isinstance(block, dict):
        return None, [{"code": code, "files": key,
                       "message": "%s is needed: %s." % (key, " and ".join(fields))}]
    days = {field: day_or_none(block.get(field)) for field in fields}
    if any(day is None for day in days.values()):
        return None, [{"code": code, "files": key,
                       "message": "%s needs a date for: %s." % (key, ", ".join(fields))}]
    if len(fields) == 2 and days[fields[0]] > days[fields[1]]:
        return None, [{"code": code, "files": key,
                       "message": "%s: %s is later than %s." % (key, fields[0], fields[1])}]
    return days, []


# ------------------------------------------------------------------- reimbursements

def paid_units(row):
    """Units a reimbursement row really made good: units given back as inventory, plus
    units paid in cash when money was paid. A cash row of 0.00 pays nothing."""
    cash = num(row.get("quantity_reimbursed_cash"))
    inventory = num(row.get("quantity_reimbursed_inventory"))
    paid = max(inventory or 0.0, 0.0)
    if (cash or 0.0) > 0 and (num(row.get("amount_total")) or 0.0) > 0:
        paid += cash
    return paid


class Reimbursements:
    """Payments already made, net of the reversals that point at them."""

    def __init__(self, rows):
        seen, self.rows = set(), []
        for row in rows or []:
            key = tuple(clean(row.get(c)) for c in ("reimbursement_id", "reason", "sku", "fnsku",
                                                    "quantity_reimbursed_total", "amount_total"))
            if key not in seen:
                seen.add(key)
                self.rows.append(row)
        # Units taken back, per original reimbursement id and FNSKU. A reversal that takes
        # the cash back and returns the unit to inventory has a total of 0: the unit is made
        # good, nothing is taken back.
        self.reversed = collections.defaultdict(float)
        for row in self.rows:
            original = clean(row.get("original_reimbursement_id"))
            quantity = units(row.get("quantity_reimbursed_total"))
            if original and quantity < 0:
                self.reversed[(original, clean(row.get("fnsku")))] += -quantity
        self.fnsku_by_sku = {}
        for row in self.rows:
            if clean(row.get("sku")) and clean(row.get("fnsku")):
                self.fnsku_by_sku.setdefault(clean(row["sku"]), clean(row["fnsku"]))

    def payments(self, reason):
        """One entry per reimbursement id: date, case, order, and what it made good, net of
        reversals: "items" by FNSKU and "rows" by SKU, FNSKU and ASIN."""
        grouped = collections.OrderedDict()
        for row in self.rows:
            if clean(row.get("reason")) != reason:
                continue
            rid, quantity = clean(row.get("reimbursement_id")), paid_units(row)
            day = day_or_none(row.get("date"))
            if not rid or quantity <= 0 or day is None:
                continue
            entry = grouped.setdefault(rid, {"reimbursement_id": rid, "date": day,
                                             "case_id": clean(row.get("case_id")),
                                             "order_id": clean(row.get("amazon_order_id")),
                                             "lines": collections.OrderedDict()})
            entry["date"] = min(entry["date"], day)
            sku = clean(row.get("sku"))
            key = (sku, clean(row.get("fnsku")) or self.fnsku_by_sku.get(sku, ""),
                   clean(row.get("child_asin")))
            entry["lines"][key] = entry["lines"].get(key, 0.0) + quantity
        result = []
        for rid, entry in grouped.items():
            items, rows = collections.defaultdict(float), []
            taken = {fnsku: qty for (orig, fnsku), qty in self.reversed.items() if orig == rid}
            for (sku, fnsku, asin), quantity in entry.pop("lines").items():
                back = min(quantity, taken.get(fnsku, 0.0))
                taken[fnsku] = taken.get(fnsku, 0.0) - back
                if quantity - back > 1e-9:
                    items[fnsku] += quantity - back
                    rows.append({"sku": sku, "fnsku": fnsku, "asin": asin, "units": quantity - back})
            if items:
                entry["items"], entry["rows"] = dict(items), rows
                result.append(entry)
        result.sort(key=lambda e: (e["date"], e["reimbursement_id"]))
        return result

    def unit_values(self):
        """Latest amount Amazon paid per unit, per FNSKU and per SKU."""
        by_fnsku, by_sku = {}, {}
        for row in self.rows:
            amount, day = num(row.get("amount_per_unit")), day_or_none(row.get("date"))
            if clean(row.get("reason")) not in VALUE_HISTORY_REASONS or not amount or amount <= 0 \
                    or day is None:
                continue
            value = {"unit_value": round(amount, 2), "currency": clean(row.get("currency_unit")),
                     "source": "Amazon paid this per unit on %s" % day.isoformat(), "day": day}
            for table, key in ((by_fnsku, clean(row.get("fnsku"))), (by_sku, clean(row.get("sku")))):
                if key and (key not in table or table[key]["day"] < day):
                    table[key] = value
        return by_fnsku, by_sku


class Values:
    """What a unit is worth: Amazon's last payment for it, else the seller's unit cost."""

    def __init__(self, reimbursements, cost_rows, today):
        self.by_fnsku, self.by_sku = reimbursements.unit_values() if reimbursements else ({}, {})
        self.cost, self.missing = {}, set()
        for row in cost_rows or []:
            sku, start = clean(row.get("sku")), day_or_none(row.get("from"))
            amount = num(row.get("cost_item_value"))
            if not sku or start is None or amount is None or amount <= 0 or start > today:
                continue
            if sku not in self.cost or self.cost[sku]["day"] < start:
                self.cost[sku] = {"unit_value": round(amount, 2),
                                  "currency": clean(row.get("cost_currency")),
                                  "source": "your unit cost in DataDoe from %s" % start.isoformat(),
                                  "day": start}

    def of(self, fnsku, sku):
        found = self.by_fnsku.get(clean(fnsku)) or self.by_sku.get(clean(sku)) \
            or self.cost.get(clean(sku))
        if found is None and clean(sku):
            self.missing.add(clean(sku))
        return found


def chunked(values, rows_of=None):
    """`in` filter values: at most CHUNK_IDS values and CHUNK_CHARS characters each (and
    CHUNK_ROWS rows when rows_of is given). A value with a comma cannot go in a list."""
    chunks, current, size, rows, alone = [], [], 0, 0, []
    for value in values:
        if "," in value:
            alone.append(value)
            continue
        extra = rows_of(value) if rows_of else 0
        if current and (len(current) >= CHUNK_IDS or size + len(value) + 1 > CHUNK_CHARS
                        or (rows_of and rows + extra > CHUNK_ROWS)):
            chunks.append({"values": len(current), "rows": rows, "filter_value": ",".join(current)})
            current, size, rows = [], 0, 0
        current.append(value)
        size += len(value) + 1
        rows += extra
    if current:
        chunks.append({"values": len(current), "rows": rows, "filter_value": ",".join(current)})
    return chunks, alone


def blocked(problems, extra=None):
    result = {"status": "blocked", "blockers": problems}
    result.update(extra or {})
    return result


def not_run(check, files):
    missing = [g for g in CHECK_FILES[check] if not files.has(g)]
    return {"status": "not_run", "message": "Not run: no file for %s." % ", ".join(missing)}


def gather(files, groups):
    data, problems = {}, []
    for group in groups:
        rows, found = files.read(group)
        data[group] = rows
        problems.extend(found)
    return data, problems


def optional(files, group):
    return files.read(group) if files.has(group) else ([], [])


# ------------------------------------------------------------------------- inbound

def receipts_by_reference(rows):
    """Receipts per reference id. The same row from two files counts once."""
    seen, receipts = set(), {}
    for row in rows:
        ref, first = clean(row.get("reference_id")), day_or_none(row.get("first_receipt"))
        last = day_or_none(row.get("last_receipt"))
        key = (ref, first, last, clean(row.get("units")))
        if not ref or first is None or key in seen:
            continue
        seen.add(key)
        entry = receipts.setdefault(ref, {"first": first, "last": last or first, "units": 0.0})
        entry["first"] = min(entry["first"], first)
        entry["last"] = max(entry["last"], last or first)
        entry["units"] += units(row.get("units"))
    return receipts


def shipments_by_id(rows):
    """Shipment totals. When two files hold a shipment, the later file is a new read and
    replaces the earlier one."""
    shipments, source = {}, {}
    for row in rows:
        sid = clean(row.get("shipment_confirmation_id"))
        status = clean(row.get("fba_inbound_shipment_status")).upper()
        if not sid:
            continue
        if source.setdefault(sid, row.get("_file")) != row.get("_file"):
            source[sid] = row.get("_file")
            shipments.pop(sid, None)
        entry = shipments.setdefault(sid, {"statuses": set(), "shipped": None, "received": None,
                                           "skus": 0, "plan": None, "seen": None})
        if status in entry["statuses"]:
            continue
        entry["statuses"].add(status)
        for field, column in (("shipped", "units_shipped"), ("received", "units_received")):
            value = num(row.get(column))
            if value is not None:
                entry[field] = (entry[field] or 0.0) + value
        entry["skus"] += int(units(row.get("skus")))
        plan_day, seen_day = day_or_none(row.get("plan_created")), day_or_none(row.get("last_seen"))
        if plan_day is not None:
            entry["plan"] = plan_day if entry["plan"] is None else min(entry["plan"], plan_day)
        if seen_day is not None:
            entry["seen"] = seen_day if entry["seen"] is None else min(entry["seen"], seen_day)
    return shipments


def receiving_is_in_the_ledger(received, ledger_units):
    """True when the receipts in the ledger add up to (nearly) all units received."""
    if received <= 0 or ledger_units <= 0:
        return False
    return ledger_units >= received - RECEIPT_GAP_SHARE * received


def date_shipment(today, months, received, receipt, plan_day, seen_day, ledger_first):
    """How a closed shipment is dated. Returns a dict with "verdict":
    judge       inside the claim window: file_by, basis, surplus, file_by_earliest
    past        the claim window has closed
    stale       units arrived after the shipment was last read and the ledger cannot fill in
    not_dated   the dates here do not say whether it is inside the window
    no_date     there is no date for it at all
    """
    in_ledger = receipt is not None
    if in_ledger and receiving_is_in_the_ledger(received, receipt["units"]):
        # the ledger holds the whole receiving: its first day is the latest possible delivery
        file_by = add_months(receipt["first"], months)
        if file_by < today:
            return {"verdict": "past"}
        earliest = None
        if plan_day is not None and plan_day <= receipt["first"]:
            earliest = add_months(plan_day, months)
        return {"verdict": "judge", "file_by": file_by, "basis": "first receive date",
                "surplus": max(0.0, receipt["units"] - received), "file_by_earliest": earliest}
    if plan_day is not None:
        # the ledger holds only part of the receiving, or none: the plan date is the earliest
        # possible delivery
        file_by = add_months(plan_day, months)
        if file_by >= today:
            if in_ledger and (seen_day is None or receipt["last"] >= seen_day):
                return {"verdict": "stale"}
            return {"verdict": "judge", "file_by": file_by, "basis": "shipment plan date",
                    "surplus": 0.0, "file_by_earliest": None}
        if file_by + dt.timedelta(days=PLAN_TO_DELIVERY_DAYS) < today:
            return {"verdict": "past"}
        return {"verdict": "not_dated"}
    if in_ledger:
        return {"verdict": "not_dated"}
    if received > 0 and add_months(ledger_first, months) < today:
        # no plan date, and everything was received before the ledger starts: too long ago
        return {"verdict": "past"}
    return {"verdict": "no_date"}


def lines_of(rows):
    """SKU lines per shipment. When two files hold a shipment, the later file is a new read
    and replaces the earlier one."""
    source, lines = {}, collections.defaultdict(collections.OrderedDict)
    for row in rows:
        sid = clean(row.get("shipment_confirmation_id"))
        if not sid:
            continue
        if source.setdefault(sid, row["_file"]) != row["_file"]:
            source[sid] = row["_file"]
            lines[sid] = collections.OrderedDict()
        key = (clean(row.get("seller_sku")), clean(row.get("fnsku")))
        entry = lines[sid].setdefault(key, {"shipped": 0.0, "received": 0.0, "blank": False,
                                            "asin": clean(row.get("child_asin"))})
        shipped, received = num(row.get("quantity_shipped")), num(row.get("quantity_received"))
        if shipped is None or received is None:
            entry["blank"] = True
        entry["shipped"] += shipped or 0.0
        entry["received"] += received or 0.0
    return lines


def classify_shipments(shipments, receipts, today, months, ledger_first):
    """Dates every closed shipment. Returns counts, the ids that are judged, and the ids
    that cannot be judged, by reason."""
    counts = collections.Counter()
    judged = []
    apart = {"not_dated": [], "stale": [], "without_quantities": [], "not_closed": []}
    for sid, entry in sorted(shipments.items()):
        receipt = receipts.get(sid)
        entry["first"] = receipt["first"] if receipt else None
        entry["last"] = receipt["last"] if receipt else None
        entry["ledger_units"] = receipt["units"] if receipt else None
        known = entry["shipped"] is not None and entry["received"] is not None
        if entry["statuses"] != {"CLOSED"}:
            counts["status_" + "/".join(sorted(entry["statuses"])).lower()] += 1
            if entry["statuses"] & {"DELETED", "CANCELLED"}:
                continue
            counts["not_closed"] += 1
            apart["not_closed"].append(sid)
            if not known:
                counts["not_closed_without_quantities"] += 1
            elif entry["received"] < entry["shipped"]:
                counts["short_but_not_closed"] += 1
            if entry["last"] is not None and (today - entry["last"]).days > STATUS_STALE_DAYS:
                counts["not_closed_but_quiet_for_%d_days" % STATUS_STALE_DAYS] += 1
            continue
        counts["closed"] += 1
        if not known:
            counts["closed_without_quantities"] += 1
            apart["without_quantities"].append(sid)
            continue
        dated = date_shipment(today, months, entry["received"], receipt, entry["plan"],
                              entry["seen"], ledger_first)
        if dated["verdict"] == "past":
            counts["closed_past_the_window"] += 1
        elif dated["verdict"] == "no_date":
            counts["closed_without_any_date"] += 1
        elif dated["verdict"] in ("stale", "not_dated"):
            counts["closed_" + dated["verdict"]] += 1
            if entry["received"] < entry["shipped"]:
                apart[dated["verdict"]].append(sid)
        else:
            counts["closed_in_window"] += 1
            entry.update(file_by=dated["file_by"], basis=dated["basis"],
                         file_by_earliest=dated["file_by_earliest"])
            # Units the ledger holds beyond the shipment table arrived. They came after the
            # table was read (late), or they are units of SKUs that are not on the plan.
            late = receipt is not None and (entry["seen"] is None or receipt["last"] >= entry["seen"])
            entry["late"] = dated["surplus"] if late else 0.0
            entry["unplanned"] = 0.0 if late else dated["surplus"]
            entry["short"] = entry["received"] + dated["surplus"] < entry["shipped"]
            judged.append(sid)
    return counts, judged, apart


def check_inbound(run, files, today, policy, confirmed, store):
    if not all(files.has(g) for g in CHECK_FILES["inbound"]):
        return not_run("inbound", files)
    data, problems = gather(files, CHECK_FILES["inbound"])
    ledger, ledger_problems = day_range(run, "ledger", ("first_day", "last_day"))
    costs, cost_problems = optional(files, "costs")
    problems = problems + ledger_problems + cost_problems
    if problems:
        return blocked(problems)
    first_day, last_day = ledger["first_day"], ledger["last_day"]
    months = policy["inbound_months"]
    notes = [] if confirmed else [not_confirmed_note(store)]
    if first_day > add_months(today, -months):
        notes.append({"code": "LEDGER_SHORTER_THAN_WINDOW",
                      "message": "The ledger starts on %s, later than the start of the claim "
                                 "window. A shipment received before the ledger starts is "
                                 "dated by its plan date, or not at all." % first_day.isoformat()})
    if (today - last_day).days > LEDGER_BEHIND_DAYS:
        notes.append({"code": "LEDGER_BEHIND",
                      "message": "The ledger ends on %s. Receipts after that day are not in it."
                                 % last_day.isoformat()})

    receipts = receipts_by_reference(data["receipts"])
    shipments = shipments_by_id(data["shipments"])
    # The list by plan date only finds shipments; its filter drops the rows of a shipment
    # that carry no plan date, so the totals are always read by shipment id.
    planned = sorted({clean(r.get("shipment_confirmation_id")) for r in data["planned_shipments"]} - {""})
    unread = [sid for sid in planned if sid not in shipments]
    if unread:
        return blocked([{"code": "SHIPMENTS_NOT_READ", "files": "shipments",
                         "message": "%d shipment(s) from the list by plan date have no row in the "
                                    "shipment files: %s. Run plan and read its shipment_id_chunks."
                                    % (len(unread), ", ".join(unread[:20]))}],
                       {"shipments_not_read": unread})
    counts, judged, apart = classify_shipments(shipments, receipts, today, months, first_day)
    lines = lines_of(data["shipment_lines"])

    short_ids = [sid for sid in judged if shipments[sid]["short"]]
    unread = [sid for sid in short_ids if sid not in lines]
    if unread:
        return blocked([{"code": "SHIPMENT_LINES_MISSING", "files": "shipment_lines",
                         "message": "No SKU rows for %d short shipment(s): %s. Read them and "
                                    "run again." % (len(unread), ", ".join(unread[:20]))}],
                       {"shipments_not_read": unread})
    # the lines must be the shipment: same units, same number of SKUs
    wrong, blank_lines = [], []
    for sid in short_ids:
        entry, rows = shipments[sid], lines[sid]
        if any(line["blank"] for line in rows.values()):
            blank_lines.append(sid)
        elif abs(sum(l["shipped"] for l in rows.values()) - entry["shipped"]) > 0.5 \
                or abs(sum(l["received"] for l in rows.values()) - entry["received"]) > 0.5 \
                or len({sku for sku, _ in rows}) != entry["skus"]:
            wrong.append(sid)
    if wrong:
        return blocked([{"code": "SHIPMENT_LINES_DO_NOT_ADD_UP", "files": "shipment_lines",
                         "message": "The SKU rows of %d shipment(s) do not add up to the "
                                    "shipment's units or SKU count: %s. Read the shipments and "
                                    "their lines again." % (len(wrong), ", ".join(wrong[:20]))}],
                       {"shipments_not_read": wrong})
    counts["closed_in_window_not_short"] = len(judged) - len(short_ids)
    counts["closed_with_blank_lines"] = len(blank_lines)

    reimb = Reimbursements(data["reimbursements_losses"])
    values = Values(reimb, costs, today)
    for sid in short_ids:
        for sku, fnsku in lines[sid]:
            if sku and fnsku:
                reimb.fnsku_by_sku.setdefault(sku, fnsku)
    state = {}
    for sid in short_ids:
        if sid in blank_lines:
            continue
        short, extra = [], []
        for (sku, fnsku), row in lines[sid].items():
            line = {"sku": sku, "fnsku": fnsku or reimb.fnsku_by_sku.get(sku, ""),
                    "asin": row["asin"], "shipped": row["shipped"], "received": row["received"]}
            if row["received"] < row["shipped"]:
                line.update(short=row["shipped"] - row["received"], could_be_paid=0.0,
                            possibly_paid=0.0)
                short.append(line)
            elif row["received"] > row["shipped"]:
                line["extra"] = row["received"] - row["shipped"]
                extra.append(line)
        if short:
            state[sid] = {"short": short, "extra": extra, "payments": []}
        else:
            counts["closed_in_window_not_short"] += 1

    def open_units(line):
        return line["short"] - line["possibly_paid"]

    # the earliest day a payment for the shipment can carry
    arrival = {sid: (shipments[sid]["first"] if shipments[sid]["basis"] == "first receive date"
                     else shipments[sid]["plan"]) for sid in state}
    order = sorted(state, key=lambda s: (arrival[s], s))
    shortage = {}                                   # shipment -> FNSKU -> units short
    for sid in order:
        shortage[sid] = collections.defaultdict(float)
        for line in state[sid]["short"]:
            if line["fnsku"]:
                shortage[sid][line["fnsku"]] += line["short"]

    # A reimbursement does not name its shipment, and nothing else in the data ties one to a
    # shipment: the shipment it paid may not even be among the ones judged here. So no
    # payment is counted as paid. Each one is shown, as possibly paid, on every shipment it
    # could be for: line by line, the shipments that had arrived and are short at least the
    # units paid for that FNSKU. A line that no shipment here is short enough for paid for a
    # shipment that is not judged here, and is shown on none.
    # A payment is shown in full wherever it could belong, whatever else is shown there: two
    # payments that could each be for the same shortage are both listed. Only the quantity
    # worked out from them is capped, at the shortage.
    marked = collections.Counter()                  # FNSKU -> units marked on shipments
    paying = collections.Counter()                  # FNSKU -> units of the payments shown
    for payment in reimb.payments("Lost_Inbound"):
        counts["lost_inbound_payments"] += 1
        arrived = [sid for sid in order if arrival[sid] <= payment["date"]]
        marks = collections.OrderedDict()
        for fnsku, quantity in payment["items"].items():
            for sid in arrived:
                if shortage[sid].get(fnsku, 0.0) < quantity - 1e-9:
                    continue
                left = quantity
                for line in state[sid]["short"]:
                    part = min(line["short"], left) if line["fnsku"] == fnsku else 0.0
                    if part > 1e-9:
                        line["could_be_paid"] += part
                        left -= part
                        per_sku = marks.setdefault(sid, collections.OrderedDict())
                        per_sku[(line["sku"], fnsku)] = per_sku.get((line["sku"], fnsku), 0.0) + part
            if any((sku_fnsku[1] == fnsku) for per_sku in marks.values() for sku_fnsku in per_sku):
                paying[fnsku] += quantity
        if not marks:
            counts["lost_inbound_payments_not_shown"] += 1
            continue
        counts["lost_inbound_payments_shown"] += 1
        for sid, per_sku in marks.items():
            state[sid]["payments"].append({
                "case_id": payment["case_id"], "reimbursement_id": payment["reimbursement_id"],
                "approved": payment["date"].isoformat(),
                "units": whole(sum(per_sku.values())),
                "units_of_the_payment": whole(sum(payment["items"].values())),
                "shown_on_other_shipments": len(marks) - 1,
                "lines": [{"sku": sku, "fnsku": fnsku, "units": whole(quantity)}
                          for (sku, fnsku), quantity in per_sku.items()]})
    for sid in order:
        for line in state[sid]["short"]:
            line["possibly_paid"] = min(line["short"], line["could_be_paid"])
            if line["fnsku"]:
                marked[line["fnsku"]] += line["possibly_paid"]
    # one payment pays its units once, however many shipments it is shown on
    shown = {"units_marked": sum(marked.values()),
             "paid_at_most": sum(min(units_marked, paying[fnsku]) for fnsku, units_marked in marked.items())}

    names = ("to_claim", "nothing_received", "still_receiving", "possibly_paid")
    lists = {name: [] for name in names}
    totals = {name: {"value": {}, "value_at_most": {}} for name in names}
    unit_totals = collections.Counter()
    for sid in order:
        entry, ship = state[sid], shipments[sid]
        short_total = sum(l["short"] for l in entry["short"])
        claimable = sum(open_units(l) for l in entry["short"])
        line_extra = sum(l["extra"] for l in entry["extra"])
        offsets = line_extra + ship["unplanned"] + ship["late"]
        # two answers, because the payments may or may not be for this shipment:
        # what is missing if they all are (least) and if none is (most)
        least, most = max(0.0, claimable - offsets), max(0.0, short_total - offsets)
        if most <= 1e-9:
            # the SKU rows add up to the shipment, so this only happens within their rounding
            counts["closed_in_window_not_short"] += 1
            continue
        share_least = least / claimable if claimable > 1e-9 else 0.0
        share_most = most / short_total if short_total > 1e-9 else 0.0
        value_least, value_most, no_value_least, no_value_most, rows = {}, {}, 0.0, 0.0, []
        for line in sorted(entry["short"], key=lambda l: (-open_units(l), -l["short"], l["sku"])):
            value = values.of(line["fnsku"], line["sku"])
            if value is None:
                no_value_least += open_units(line) * share_least
                no_value_most += line["short"] * share_most
            else:
                add_money(value_least, value["currency"],
                          value["unit_value"] * open_units(line) * share_least)
                add_money(value_most, value["currency"],
                          value["unit_value"] * line["short"] * share_most)
            rows.append({"sku": line["sku"], "fnsku": line["fnsku"], "asin": line["asin"],
                         "shipped": whole(line["shipped"]), "received": whole(line["received"]),
                         "short": whole(line["short"]),
                         "units_of_the_payments_shown": whole(line["could_be_paid"]),
                         "possibly_paid": whole(line["possibly_paid"]),
                         "open": whole(open_units(line)),
                         "unit_value": value["unit_value"] if value else None,
                         "currency": value["currency"] if value else None,
                         "value_source": value["source"] if value else None})
        days_left = (ship["file_by"] - today).days
        from_ledger = ship["basis"] == "first receive date"

        def amounts(by_currency):
            return {c: money(v) for c, v in sorted(by_currency.items()) if v > 0.004}

        item = {"shipment_id": sid,
                "plan_created": ship["plan"].isoformat() if ship["plan"] else None,
                "first_received": ship["first"].isoformat() if ship["first"] else None,
                "last_received": ship["last"].isoformat() if ship["last"] else None,
                "shipment_last_read": ship["seen"].isoformat() if ship["seen"] else None,
                "file_by": ship["file_by"].isoformat(), "deadline_counted_from": ship["basis"],
                "file_by_if_delivered_on_the_plan_date": ship["file_by_earliest"].isoformat()
                if ship["file_by_earliest"] else None,
                "days_left": days_left,
                "urgent": days_left <= (URGENT_DAYS_LEDGER if from_ledger else URGENT_DAYS),
                "units_shipped": whole(ship["shipped"]), "units_received": whole(ship["received"]),
                "short_units": whole(short_total),
                "possibly_paid_units": whole(short_total - claimable),
                "units_of_the_payments_shown": whole(sum(l["could_be_paid"] for l in entry["short"])),
                "open_units": whole(claimable),
                "extra_units_other_skus": whole(line_extra),
                "extra_units_not_on_the_plan": whole(ship["unplanned"]),
                "units_received_after_last_read": whole(ship["late"]),
                "net_missing_units": whole(least),
                "net_missing_units_at_most": whole(most),
                "estimated_value": amounts(value_least),
                "estimated_value_at_most": amounts(value_most),
                "units_without_value": whole(no_value_least),
                "units_without_value_at_most": whole(no_value_most),
                "cases_to_check": sorted({p["case_id"] for p in entry["payments"] if p["case_id"]}),
                "payments_that_may_be_for_this_shipment": entry["payments"],
                "short_lines": rows,
                "extra_lines": [{"sku": l["sku"], "fnsku": l["fnsku"],
                                 "shipped": whole(l["shipped"]), "received": whole(l["received"]),
                                 "extra": whole(l["extra"])}
                                for l in sorted(entry["extra"], key=lambda l: (-l["extra"], l["sku"]))]}
        if least <= 1e-9:
            name = "possibly_paid"       # open only if the payments are for other shipments
        elif ship["received"] <= 0 and ship["first"] is None:
            name = "nothing_received"    # lost on the way, or never sent: only the seller knows
        elif ship["last"] is not None and not item["urgent"] \
                and (last_day - ship["last"]).days < RECEIVING_QUIET_DAYS:
            item["receiving_quiet_from"] = (ship["last"]
                                            + dt.timedelta(days=RECEIVING_QUIET_DAYS)).isoformat()
            name = "still_receiving"
        else:
            name = "to_claim"
        lists[name].append(item)
        for target, source in (("value", value_least), ("value_at_most", value_most)):
            for currency, amount in source.items():
                add_money(totals[name][target], currency, amount)
        unit_totals[name] += least
        unit_totals[name + "_at_most"] += most
        unit_totals[name + "_without_value"] += no_value_least
        unit_totals[name + "_without_value_at_most"] += no_value_most

    for name in lists:
        # what closes first leads, then the most units. Amounts in different currencies
        # cannot be compared, so no amount takes part in the order.
        lists[name].sort(key=lambda i: (0 if i["urgent"] else 1, i["days_left"] if i["urgent"] else 0,
                                        -i["net_missing_units"], -i["net_missing_units_at_most"],
                                        i["days_left"], i["shipment_id"]))

    def brief(sid):
        ship = shipments[sid]
        short = None
        if ship["shipped"] is not None and ship["received"] is not None:
            short = whole(ship["shipped"] - ship["received"])
        return {"shipment_id": sid, "status": "/".join(sorted(ship["statuses"])),
                "units_shipped": whole(ship["shipped"]), "units_received": whole(ship["received"]),
                "short_units": short,
                "units_received_in_the_ledger": whole(ship.get("ledger_units")),
                "plan_created": ship["plan"].isoformat() if ship["plan"] else None,
                "last_received": ship["last"].isoformat() if ship.get("last") else None,
                "shipment_last_read": ship["seen"].isoformat() if ship["seen"] else None}

    not_judged = collections.OrderedDict()
    for key, ids in (("not_dated", apart["not_dated"]), ("read_before_last_receipt", apart["stale"]),
                     ("without_quantities", apart["without_quantities"]), ("blank_lines", blank_lines),
                     ("not_closed", apart["not_closed"])):
        not_judged[key] = sorted((brief(s) for s in ids),
                                 key=lambda i: (-(i["short_units"] or 0), i["shipment_id"]))
    # A shipment the dates cannot place has two bounds when it has a plan date: the window
    # has closed if it was delivered on the plan date, and is open at the latest until the
    # same window counted from the last day a plan is delivered. One with no unit received
    # and no receipt in the ledger was lost on the way or never sent: it is named in the
    # answer, because it can hold more units than every list.
    for item in not_judged["not_dated"]:
        ship = shipments[item["shipment_id"]]
        item["nothing_received"] = bool(ship["received"] is not None and ship["received"] <= 0
                                        and (ship.get("ledger_units") or 0) <= 0)
        item["file_by_if_delivered_on_the_plan_date"] = item["file_by_at_the_latest"] = None
        if ship["plan"]:
            closed_on = add_months(ship["plan"], months)
            item["file_by_if_delivered_on_the_plan_date"] = closed_on.isoformat()
            item["file_by_at_the_latest"] = (closed_on + dt.timedelta(days=PLAN_TO_DELIVERY_DAYS)).isoformat()
    counts["closed_not_dated_nothing_received"] = sum(1 for i in not_judged["not_dated"]
                                                      if i["nothing_received"])
    not_judged["not_in_the_shipment_table"] = sorted(
        ref for ref in receipts if ref.upper().startswith("FBA") and ref not in shipments)
    counts["ledger_shipments_not_in_the_shipment_table"] = len(not_judged["not_in_the_shipment_table"])
    messages = (
        ("not_dated", "SHIPMENTS_NOT_DATED", "%d short shipment(s) cannot be dated: the ledger "
         "holds only part of their receiving and their plan date does not settle it."),
        ("read_before_last_receipt", "SHIPMENTS_READ_BEFORE_LAST_RECEIPT", "%d short shipment(s) "
         "received units after DataDoe last read them and the ledger cannot say how many. Their "
         "shortage may be smaller by now."),
        ("without_quantities", "SHIPMENTS_WITHOUT_QUANTITIES", "%d closed shipment(s) have no "
         "shipped or received units in the shipment table yet."),
        ("blank_lines", "SHIPMENT_LINES_WITHOUT_QUANTITIES", "%d short shipment(s) have a SKU row "
         "without a shipped or received quantity."),
        ("not_closed", "SHIPMENTS_NOT_CLOSED", "%d shipment(s) are not closed as of their last "
         "read (" + "%d short so far, %d without quantities; %d last received units more than %d "
         "days ago, so their status is probably out of date)."
         % (counts["short_but_not_closed"], counts["not_closed_without_quantities"],
            counts["not_closed_but_quiet_for_%d_days" % STATUS_STALE_DAYS], STATUS_STALE_DAYS)),
        ("not_in_the_shipment_table", "LEDGER_SHIPMENTS_NOT_IN_THE_SHIPMENT_TABLE", "%d shipment(s) "
         "with receipts in the ledger have no row in the shipment files."))
    for key, code, text in messages:
        if not_judged[key]:
            notes.append({"code": code, "message": (text % len(not_judged[key])) + " Not judged."})
    result = {"status": "ok",
              "window": {"months_after_delivery": months, "policy_confirmed": confirmed},
              "ledger": {"first_day": first_day.isoformat(), "last_day": last_day.isoformat()},
              "notes": notes, "counts": {k: v for k, v in sorted(counts.items()) if v},
              "not_judged": not_judged, "totals": {},
              "skus_without_value": sorted(values.missing)}
    result.update(lists)
    for name in names:
        result["totals"][name] = {
            "shipments": len(lists[name]), "units": whole(unit_totals[name]),
            "value": {c: v for c, v in totals[name]["value"].items() if v > 0.004},
            "units_without_value": whole(unit_totals[name + "_without_value"]),
            "units_at_most": whole(unit_totals[name + "_at_most"]),
            "value_at_most": {c: v for c, v in totals[name]["value_at_most"].items() if v > 0.004},
            "units_without_value_at_most": whole(unit_totals[name + "_without_value_at_most"]),
            "urgent": sum(1 for i in lists[name] if i["urgent"]),
            "with_a_case_to_check": sum(1 for i in lists[name] if i["cases_to_check"])}
    # the same payment is shown on every shipment it could be for, so the units marked as
    # possibly paid add up to more than the payments hold
    result["totals"]["payments_shown"] = {"payments": counts["lost_inbound_payments_shown"],
                                          "units_marked_on_shipments": whole(shown["units_marked"]),
                                          "of_those_paid_at_most": whole(shown["paid_at_most"])}
    return result


# ----------------------------------------------------------------------- warehouse

def check_warehouse(run, files, today, policy, confirmed, store):
    if not all(files.has(g) for g in CHECK_FILES["warehouse"]):
        return not_run("warehouse", files)
    data, problems = gather(files, CHECK_FILES["warehouse"])
    ledger, ledger_problems = day_range(run, "ledger", ("first_day", "last_day"))
    costs, cost_problems = optional(files, "costs")
    problems = problems + ledger_problems + cost_problems
    if problems:
        return blocked(problems)
    window = policy["warehouse_days"]
    wait = run.get("warehouse_wait_days", WAREHOUSE_WAIT_DAYS)
    if not isinstance(wait, int) or isinstance(wait, bool) or wait < 0 or wait >= window:
        raise RunError("warehouse_wait_days must be a whole number from 0 to %d" % (window - 1))
    notes = [] if confirmed else [not_confirmed_note(store)]
    if (today - ledger["last_day"]).days > LEDGER_BEHIND_DAYS:
        notes.append({"code": "LEDGER_BEHIND", "message": "The ledger ends on %s: later losses "
                                                          "are not in it." % ledger["last_day"].isoformat()})
    if ledger["first_day"] > today - dt.timedelta(days=window):
        notes.append({"code": "LEDGER_SHORTER_THAN_WINDOW",
                      "message": "The ledger starts on %s, later than the start of the %d-day "
                                 "window." % (ledger["first_day"].isoformat(), window)})

    reimb = Reimbursements(data["reimbursements_losses"])
    values = Values(reimb, costs, today)
    # units that can make a loss good, per kind and FNSKU, oldest first: [day, units left, label]
    cover = {"lost": collections.defaultdict(list), "damaged": collections.defaultdict(list)}
    for kind, reason in (("lost", "Lost_Warehouse"), ("damaged", "Damaged_Warehouse")):
        for payment in reimb.payments(reason):
            for fnsku, quantity in payment["items"].items():
                cover[kind][fnsku].append([payment["date"], quantity,
                                           "%s reimbursement %s approved on %s"
                                           % (reason, payment["reimbursement_id"],
                                              payment["date"].isoformat())])
    for row in data["found"]:
        day, quantity = day_or_none(row.get("date")), units(row.get("units"))
        if day is not None and quantity > 0 and clean(row.get("fnsku")):
            cover["lost"][clean(row["fnsku"])].append([day, quantity, "found on %s" % day.isoformat()])
    for kind in cover:
        for entries in cover[kind].values():
            entries.sort(key=lambda e: e[0])

    counts, seen, events = collections.Counter(), set(), []
    for row in data["warehouse_events"]:
        reason, day = clean(row.get("reason")).upper(), day_or_none(row.get("date"))
        moved = num(row.get("quantity"))
        if reason not in LOST_CODES + DAMAGED_CODES:
            counts["other_reason_codes"] += 1
        elif day is None:
            counts["undated"] += 1
        elif moved is None or moved >= 0:
            counts["not_a_loss"] += 1
        elif clean(row.get("unreconciled_quantity")) == "":
            counts["without_reconciliation_quantities"] += 1
        else:
            key = tuple(clean(row.get(c)) for c in ("reference_id", "fnsku", "date", "reason",
                                                    "fulfillment_center", "disposition", "quantity",
                                                    "reconciled_quantity", "unreconciled_quantity"))
            if key not in seen:
                seen.add(key)
                # every unit of a loss is either still open or reconciled
                # (the sign of the two quantities does not matter: only their size is used)
                still_open = min(abs(units(row.get("unreconciled_quantity"))), -moved)
                stated = num(row.get("reconciled_quantity"))
                if stated is not None and abs(abs(stated) - (-moved - still_open)) > 1e-9:
                    counts["reconciled_quantity_differs"] += 1
                events.append({"day": day, "reason": reason, "row": row,
                               "kind": "lost" if reason in LOST_CODES else "damaged",
                               # Amazon pays for a lost unit, and for one it damaged itself
                               "payable": reason in LOST_CODES or reason == "E",
                               "fnsku": clean(row.get("fnsku")),
                               "reconciled": -moved - still_open, "open": still_open})
    events.sort(key=lambda e: (e["day"], clean(e["row"].get("reference_id"))))

    def take(event, wanted):
        """Uses up to `wanted` units that were paid or found on or after the loss."""
        got, labels = 0.0, []
        for entry in cover[event["kind"]].get(event["fnsku"], []):
            if got >= wanted - 1e-9:
                break
            if entry[0] >= event["day"] and entry[1] > 1e-9:
                part = min(entry[1], wanted - got)
                entry[1] -= part
                got += part
                labels.append("%s unit(s): %s" % (whole(part), entry[2]))
        return got, labels

    # 1. What Amazon already reconciled used up payments and found units. Take those out
    #    first, loss by loss, so that no payment is counted against two losses.
    for event in events:
        if event["reconciled"] > 0 and event["payable"]:
            take(event, event["reconciled"])
    # 2. Whatever is left may cover the units that are still open: shown, not subtracted.
    lists = {"check_now": [], "wait": [], "weak": []}
    totals = {"check_now": {}, "wait": {}}
    unit_totals = collections.Counter()
    for event in events:
        day, row, kind, open_qty = event["day"], event["row"], event["kind"], event["open"]
        if open_qty <= 0:
            counts["reconciled"] += 1
            continue
        # the oldest open loss takes a payment first, also when its own window has closed
        covered, labels = take(event, open_qty) if event["payable"] else (0.0, [])
        deadline = day + dt.timedelta(days=window)
        if deadline < today:
            counts["past_the_window"] += 1
            unit_totals["past_the_window"] += open_qty
            continue
        fnsku, sku = event["fnsku"], clean(row.get("msku"))
        disposition = clean(row.get("disposition")).upper()
        value = values.of(fnsku, sku)
        strong = (kind == "lost" and disposition in ("SELLABLE", "WAREHOUSE_DAMAGED")) \
            or event["reason"] == "E"

        def item(quantity):
            return {"date": day.isoformat(), "age_days": (today - day).days, "kind": kind,
                    "reason_code": event["reason"], "sku": sku, "fnsku": fnsku,
                    "asin": clean(row.get("child_asin")),
                    "fulfillment_center": clean(row.get("fulfillment_center")),
                    "country": clean(row.get("country")), "disposition": disposition,
                    "reference_id": clean(row.get("reference_id")), "units": whole(quantity),
                    "units_amazon_already_reconciled": whole(event["reconciled"]),
                    "file_by": deadline.isoformat(), "days_left": (deadline - today).days,
                    "urgent": (deadline - today).days <= URGENT_DAYS_SHORT,
                    "unit_value": value["unit_value"] if value else None,
                    "currency": value["currency"] if value else None,
                    "value_source": value["source"] if value else None,
                    "estimated_value": money(value["unit_value"] * quantity) if value else None}

        if covered > 1e-9:
            row_item = item(covered)
            row_item["why_weak"] = ["May already be made good: " + "; ".join(labels) + "."]
            lists["weak"].append(row_item)
            unit_totals["weak"] += covered
        rest = open_qty - covered
        if rest <= 1e-9:
            continue
        row_item = item(rest)
        if not strong:
            row_item["why_weak"] = ["The unit was not sellable stock when it was %s (%s): Amazon "
                                    "pays a reduced value or declines."
                                    % (kind, disposition or "no disposition")]
            name = "weak"
        elif (today - day).days < wait:
            row_item["check_from"] = (day + dt.timedelta(days=wait)).isoformat()
            name = "wait"
        else:
            name = "check_now"
        lists[name].append(row_item)
        unit_totals[name] += rest
        if name in totals:
            if value:
                add_money(totals[name], value["currency"], value["unit_value"] * rest)
            else:
                unit_totals[name + "_without_value"] += rest

    if counts["without_reconciliation_quantities"]:
        notes.append({"code": "LOSSES_WITHOUT_RECONCILIATION_QUANTITIES",
                           "message": "%d loss row(s) do not say how many units are reconciled. "
                                      "Not judged." % counts["without_reconciliation_quantities"]})
    if counts["reconciled_quantity_differs"]:
        notes.append({"code": "RECONCILED_QUANTITY_DIFFERS",
                           "message": "For %d loss row(s) the reconciled and the open units do not "
                                      "add up to the units lost. The units that are not open are "
                                      "treated as reconciled." % counts["reconciled_quantity_differs"]})
    lists["check_now"].sort(key=lambda i: (i["days_left"], -i["units"], i["sku"]))
    lists["wait"].sort(key=lambda i: (i["check_from"], i["sku"]))
    lists["weak"].sort(key=lambda i: (i["days_left"], i["sku"]))
    result = {"status": "ok",
              "window": {"days_after_the_loss": window, "wait_days_before_checking": wait,
                         "policy_confirmed": confirmed},
              "ledger": {k: v.isoformat() for k, v in ledger.items()},
              "notes": notes, "counts": dict(sorted(counts.items())),
              "totals": {"check_now": {"units": whole(unit_totals["check_now"]),
                                       "value": totals["check_now"],
                                       "units_without_value": whole(unit_totals["check_now_without_value"])},
                         "wait": {"units": whole(unit_totals["wait"]), "value": totals["wait"],
                                  "units_without_value": whole(unit_totals["wait_without_value"])},
                         "weak_units": whole(unit_totals["weak"]),
                         "past_the_window_units": whole(unit_totals["past_the_window"])},
              "skus_without_value": sorted(values.missing)}
    result.update(lists)
    return result


# ---------------------------------------------------------------- customer returns

def take_all(pool, sku):
    """Takes every unit of the SKU from a pool of {sku, asin, units}; returns how many."""
    taken = 0.0
    for entry in pool:
        if entry["sku"] == sku:
            taken += entry["units"]
            entry["units"] = 0.0
    return int(taken + 1e-9)


def check_customer_returns(run, files, today, store, overrides):
    if not all(files.has(g) for g in CHECK_FILES["customer_returns"]):
        return not_run("customer_returns", files)
    data, problems = gather(files, CHECK_FILES["customer_returns"])
    history, history_problems = day_range(run, "returns_history", ("first_day",))
    problems = problems + history_problems
    # which marketplaces are this Amazon account, and which could not be verified
    block = run.get("marketplaces")
    same, not_verified = set(), []
    if not isinstance(block, dict) or not isinstance(block.get("same_account"), list) \
            or not isinstance(block.get("not_verified"), list) or not block["same_account"]:
        problems.append({"code": "MARKETPLACES_MISSING", "files": "marketplaces",
                         "message": 'marketplaces is needed: {"same_account": [codes of the '
                                    'marketplaces whose refunds were read], "not_verified": [codes '
                                    "of the sellers that could not be tied to this account]}."})
    else:
        same = {store_key(code) for code in block["same_account"]}
        not_verified = sorted({store_key(code) for code in block["not_verified"]})
        if store not in same:
            problems.append({"code": "MARKETPLACES_MISSING", "files": "marketplaces",
                             "message": "marketplaces.same_account must hold the store itself (%s)." % store})
        regions = sorted({REGION_OF[code] for code in same if code in REGION_OF})
        if len(regions) > 1:
            problems.append({"code": "MARKETPLACES_IN_ANOTHER_REGION", "files": "marketplaces",
                             "message": "marketplaces.same_account holds marketplaces of %s. The "
                                        "returns and reimbursements read here are those of one "
                                        "region: run each region on its own." % " and ".join(regions)})
    if problems:
        return blocked(problems)
    history_first = history["first_day"]
    foreign = sorted({store_key(row.get("marketplace_country_code")) for row in data["refunds"]
                      if clean(row.get("marketplace_country_code"))} - same)
    if foreign:
        return blocked([{"code": "REFUNDS_FROM_ANOTHER_ACCOUNT", "files": "refunds",
                         "message": "The refunds hold rows of %s, which marketplaces.same_account "
                                    "does not list. Read the refunds for the marketplaces of this "
                                    "account only." % ", ".join(foreign)}])

    returned = collections.defaultdict(list)        # order -> [{sku, asin, units}]
    # A return is tied to the marketplace of its order, and comes only with the seller id of
    # that marketplace. A row that could not be tied to a marketplace carries none: it
    # belongs to the whole account and comes with every seller id. So the marketplaces seen
    # here say whose returns were read.
    returns_of, seen_returns = set(), set()
    tied = set()                        # orders with a return row that carries a marketplace
    for row in data["returns"]:
        key = tuple(clean(row.get(c)) for c in REQUIRED["returns"])
        if key in seen_returns:
            continue                    # the same row from two files: the reads overlap
        seen_returns.add(key)
        if clean(row.get("marketplace_country_code")):
            returns_of.add(store_key(row.get("marketplace_country_code")))
        order = clean(row.get("amazon_order_id"))
        if order and units(row.get("units")) > 0:
            returned[order].append({"sku": clean(row.get("sku")), "asin": clean(row.get("child_asin")),
                                    "units": units(row.get("units"))})
            if clean(row.get("marketplace_country_code")):
                tied.add(order)
    reimb = Reimbursements(data["reimbursements_customer_returns"])
    paid = collections.defaultdict(list)
    for payment in reimb.payments("CustomerReturn"):
        for line in payment["rows"]:
            paid[payment["order_id"]].append({"sku": line["sku"], "asin": line["asin"],
                                              "units": line["units"]})
    ruled = collections.defaultdict(list)           # reimbursements of 0.00
    for row in reimb.rows:
        if clean(row.get("reason")) == "CustomerReturn" \
                and units(row.get("quantity_reimbursed_total")) > 0 and paid_units(row) <= 0:
            ruled[clean(row.get("amazon_order_id"))].append(
                {"sku": clean(row.get("sku")), "asin": clean(row.get("child_asin")), "units": 1.0})

    counts = collections.Counter()
    # One refund line per order and SKU, holding its refunds by the day they were posted:
    # every posting day has its own claim window.
    refunds, seen = collections.OrderedDict(), set()
    for row in data["refunds"]:
        key = tuple(clean(row.get(c)) for c in REQUIRED["refunds"])
        amount, posted = num(row.get("refunded")), day_or_none(row.get("transaction_posted_date"))
        if key in seen:
            continue                    # the same row from two files: the parts overlap
        seen.add(key)
        if not key[0] or amount is None or posted is None:
            counts["refund_rows_without_order_amount_or_date"] += 1
            continue
        entry = refunds.setdefault((key[0], key[1]),
                                   {"asin": clean(row.get("child_asin")),
                                    "currency": clean(row.get("currency")),
                                    "country": clean(row.get("marketplace_country_code")),
                                    "posted": collections.defaultdict(float)})
        entry["posted"][posted] += -amount          # positive: refunded to the customer

    names = ("to_check", "to_verify", "reimbursed_with_nothing_paid")
    lists = {name: [] for name in names}
    totals = {name: {} for name in names}
    windows, unconfirmed = {}, set()
    by_order = collections.defaultdict(list)
    for (order, sku), entry in refunds.items():
        key = store_key(entry["country"] or store)
        policy, confirmed = policy_for(key, overrides)
        # money taken back from the customer comes off the refund posted last before it
        kept = []
        carried = 0.0
        for day, amount in sorted(entry["posted"].items()):
            amount -= carried
            carried = 0.0
            while amount < 0 and kept:
                cut = min(kept[-1][1], -amount)
                kept[-1][1] -= cut
                amount += cut
                if kept[-1][1] < 0.005:
                    kept.pop()
            if amount < 0:
                carried = -amount
            elif amount >= 0.005:
                kept.append([day, amount])
        events = []
        for day, amount in kept:
            opens = day + dt.timedelta(days=policy["returns_open_days"])
            deadline = day + dt.timedelta(days=policy["returns_close_days"])
            events.append({"refunded": money(amount), "refund_date": day.isoformat(),
                           "claim_from": opens.isoformat(), "file_by": deadline.isoformat(),
                           "days_left": (deadline - today).days,
                           "urgent": (deadline - today).days <= URGENT_DAYS_SHORT,
                           "outside": "past_the_window" if deadline < today
                           else "too_early_to_claim" if opens > today else None})
        if events:
            windows[key] = {"open_day": policy["returns_open_days"],
                            "last_day": policy["returns_close_days"], "policy_confirmed": confirmed}
            if not confirmed:
                unconfirmed.add(key)
        # every refund line of the order takes part in the matching, also one with nothing
        # to list: its return or payment is its own, not another line's
        by_order[order].append({"order_id": order, "sku": sku, "asin": entry["asin"],
                                "marketplace": key, "currency": entry["currency"],
                                "first": min(entry["posted"]), "events": events})
    # With several marketplaces of the account in the run, one whose returns are not in
    # the files cannot be judged: every refund there would look like a refund without a
    # return. Its returns are in the files when a row carries the marketplace, or when one
    # of its refunded orders has a return row. With one marketplace the seller that was
    # read is its own, and no return at all is a result.
    named = set(returns_of)             # the marketplaces a return row carries
    by_tied, by_untied = set(), set()
    for order, lines in by_order.items():
        if order in returned:
            (by_tied if order in tied else by_untied).update(line["marketplace"] for line in lines)
    returns_of |= by_tied | by_untied
    # A return without a marketplace comes with every seller id of the account, so it does
    # not prove that the marketplace of its order was read. Such a marketplace is still
    # judged, because a correct read can hold only rows like that. It gets a note.
    only_untied = sorted(by_untied - by_tied - named) if len(same) > 1 else []
    without_returns = collections.Counter()
    alias_text = {"returned": "a return of SKU %s, another SKU of the same ASIN",
                  "reimbursed": "a reimbursement for SKU %s, another SKU of the same ASIN",
                  "reimbursed_with_nothing_paid": "a reimbursement of 0.00 for SKU %s, another SKU "
                                                  "of the same ASIN"}
    for order, lines in by_order.items():
        pools = (("returned", returned.get(order, [])), ("reimbursed", paid.get(order, [])),
                 ("reimbursed_with_nothing_paid", ruled.get(order, [])))
        skus = {line["sku"] for line in lines}
        asins = {line["asin"] for line in lines if line["asin"]}
        # 1. The returns and payments of a SKU belong to the refund line of that SKU, all of
        #    them: they settle no other line. One unit settles one refund (one posting day).
        #    With fewer units than refunds the data does not say which refund a unit was
        #    for, so the line is shown to verify.
        for line in lines:
            line["needs"] = max(len(line["events"]), 1)
            own = {state: take_all(pool, line["sku"]) for state, pool in pools}
            good = own["returned"] + own["reimbursed"]
            line["own"] = good + own["reimbursed_with_nothing_paid"]
            if good >= line["needs"]:
                line["state"] = "returned" if own["returned"] else "reimbursed"
            elif not good and own["reimbursed_with_nothing_paid"] >= line["needs"]:
                line["state"] = "reimbursed_with_nothing_paid"
            elif line["own"]:
                found = ["%d returned unit(s)" % own["returned"] if own["returned"] else "",
                         "%d reimbursed unit(s)" % own["reimbursed"] if own["reimbursed"] else "",
                         "%d reimbursement(s) of 0.00" % own["reimbursed_with_nothing_paid"]
                         if own["reimbursed_with_nothing_paid"] else ""]
                line["maybe"] = ["%d refunds of this line; for its SKU the order has %s"
                                 % (line["needs"], ", ".join(text for text in found if text))]
        # 2. A return or payment under a SKU that has no refund line on the order, with the
        #    ASIN of an open line: the same product under another SKU. It settles the open
        #    lines of that ASIN when there is a unit for each of them. With fewer units it is
        #    not known which line it belongs to: they are shown to verify.
        for state, pool in pools:
            aliases = collections.OrderedDict()
            for e in pool:
                if e["units"] >= 1 - 1e-9 and e["sku"] not in skus and e["asin"] in asins:
                    aliases.setdefault(e["asin"], []).append(e)
            for asin, found in aliases.items():
                still_open = [line for line in lines
                              if "state" not in line and not line["own"] and line["asin"] == asin]
                if not still_open:
                    continue
                if int(sum(e["units"] for e in found) + 1e-9) >= sum(line["needs"] for line in still_open):
                    for line in still_open:
                        line["state"] = "returned_under_another_sku_of_the_asin" \
                            if state == "returned" else state
                else:
                    for line in still_open:
                        line.setdefault("maybe", []).extend(alias_text[state] % e["sku"] for e in found)
                for e in found:
                    e["units"] = 0.0
        # 3. What is left on the order and belongs to none of its refund lines, by SKU or by
        #    ASIN, may be for a line that is still open: those lines are shown to verify.
        left = [text % e["sku"]
                for text, pool in (("a return of SKU %s", pools[0][1]),
                                   ("a reimbursement for SKU %s", pools[1][1]),
                                   ("a reimbursement of 0.00 for SKU %s", pools[2][1]))
                for e in pool
                if e["units"] >= 1 - 1e-9 and e["sku"] not in skus and e["asin"] not in asins]
        for line in lines:
            first, state, events = line.pop("first"), line.pop("state", None), line.pop("events")
            del line["needs"], line["own"]
            maybe = line.pop("maybe", []) + left
            if not events:
                counts["no_item_amount_refunded"] += 1
                continue
            if state in ("returned", "returned_under_another_sku_of_the_asin", "reimbursed"):
                counts[state] += 1
                continue
            # each refund has the window of the day it was posted
            inside = []
            for event in events:
                outside = event.pop("outside")
                if outside:
                    counts[outside] += 1
                else:
                    inside.append(event)
            if not inside:
                continue
            if history_first > first - dt.timedelta(days=RETURN_LOOKBACK_DAYS):
                counts["returns_history_too_short"] += 1
                continue
            if len(same) > 1 and line["marketplace"] not in returns_of:
                counts["returns_of_the_marketplace_not_read"] += len(inside)
                without_returns[line["marketplace"]] += len(inside)
                continue
            if state is None and maybe:
                state = "to_verify"
            name = state or "to_check"
            for event in inside:
                item = dict(line, **event)
                if name == "to_verify":
                    item["also_on_this_order"] = maybe
                counts[name] += 1
                lists[name].append(item)
                add_money(totals[name], item["currency"], item["refunded"])
    notes = [not_confirmed_note(key) for key in sorted(unconfirmed)]
    if not_verified:
        notes.append({"code": "MARKETPLACES_NOT_VERIFIED",
                      "message": "Not covered: %s. These sellers could not be tied to the Amazon "
                                 "account of %s, so their refunds were not read."
                                 % (", ".join(not_verified), store)})
    if counts["refund_rows_without_order_amount_or_date"]:
        notes.append({"code": "REFUND_ROWS_NOT_READABLE",
                      "message": "%d refund row(s) have no order id, amount or posting date. Not "
                                 "judged: read the refunds again if this is more than a few."
                                 % counts["refund_rows_without_order_amount_or_date"]})
    for key in sorted(without_returns):
        notes.append({"code": "RETURNS_NOT_READ_FOR_MARKETPLACE",
                      "message": "Not judged: %s. The returns files hold no return of that "
                                 "marketplace, so its %d refund(s) inside the window cannot be "
                                 "told from refunds without a return. A return comes only with "
                                 "the seller id of its marketplace: read `returns`, the returns "
                                 "range and `reimbursements_customer_returns` with exactly the "
                                 "seller ids of marketplaces.same_account and run again. If "
                                 "they were read that way, the Returns table holds no FBA "
                                 "return there in this period."
                                 % (key, without_returns[key])})
    for key in only_untied:
        notes.append({"code": "RETURNS_OF_MARKETPLACE_NOT_CONFIRMED",
                      "message": "Judged, to confirm: %s. No return row in the files carries "
                                 "that marketplace; only return(s) without a marketplace matched "
                                 "its orders. Such a row comes with every seller id of the "
                                 "account, so it does not show that the returns of %s were "
                                 "read. Confirm that `returns`, the returns range and "
                                 "`reimbursements_customer_returns` were read with exactly the "
                                 "seller ids of marketplaces.same_account. If they were not, "
                                 "its refunds to check are overstated: read them that way and "
                                 "run again." % (key, key)})
    if counts["returns_history_too_short"]:
        notes.append({"code": "RETURNS_HISTORY_TOO_SHORT",
                      "message": "The Returns table starts on %s. %d refund(s) are too old for "
                                 "it and are not judged."
                                 % (history_first.isoformat(), counts["returns_history_too_short"])})
    result = {"status": "ok", "windows": windows, "marketplaces_read": sorted(same),
              "marketplaces_not_verified": not_verified,
              "marketplaces_without_returns": sorted(without_returns),
              "marketplaces_to_confirm": only_untied,
              "returns_history_first_day": history_first.isoformat(),
              "notes": notes, "counts": dict(sorted(counts.items())), "totals": {}}
    for name, rows in lists.items():
        rows.sort(key=lambda i: (i["currency"], -i["refunded"], i["days_left"], i["order_id"], i["sku"]))
        result[name] = rows
        result["totals"][name] = {"orders": len({i["order_id"] for i in rows}),
                                  "order_lines": len({(i["order_id"], i["sku"]) for i in rows}),
                                  "refunds": len(rows), "refunded": totals[name],
                                  "urgent": sum(1 for i in rows if i["urgent"])}
    return result


# ------------------------------------------------------------------------ removals

def check_removals(run, files, today, policy, confirmed, store):
    if not all(files.has(g) for g in CHECK_FILES["removals"]):
        return not_run("removals", files)
    data, problems = gather(files, CHECK_FILES["removals"])
    reimb_rows, reimb_problems = optional(files, "reimbursements_losses")
    costs, cost_problems = optional(files, "costs")
    problems = problems + reimb_problems + cost_problems
    if problems:
        return blocked(problems)
    values = Values(Reimbursements(reimb_rows), costs, today)
    parcels, counts, seen = collections.OrderedDict(), collections.Counter(), set()
    for row in data["removal_shipments"]:
        if clean(row.get("removal_order_type")).lower() != "return":
            counts["not_sent_to_the_seller"] += 1
            continue
        day, quantity = day_or_none(row.get("shipment_date")), units(row.get("shipped_quantity"))
        order = clean(row.get("fba_removal_order_id"))
        if day is None or quantity <= 0 or not order:
            counts["rows_without_date_or_units"] += 1
            continue
        key = tuple(clean(row.get(c)) for c in ("fba_removal_order_id", "sku", "fnsku",
                                                "fba_removal_shipment_tracking_number",
                                                "shipment_date", "disposition",
                                                "removal_shipment_no", "shipped_quantity"))
        if key in seen:
            continue
        seen.add(key)
        tracking = clean(row.get("fba_removal_shipment_tracking_number"))
        # without a tracking number, the parcels of one order are told apart by their day
        parcel = parcels.setdefault((order, tracking or "no tracking number, " + day.isoformat()),
                                    {"day": day, "requested": None, "tracking": tracking,
                                     "carrier": clean(row.get("carrier")),
                                     "skus": collections.OrderedDict()})
        parcel["day"] = min(parcel["day"], day)
        requested = day_or_none(row.get("request_date"))
        if requested is not None and requested <= day:
            parcel["requested"] = requested if parcel["requested"] is None \
                else min(parcel["requested"], requested)
        entry = parcel["skus"].setdefault(clean(row.get("sku")),
                                          {"fnsku": clean(row.get("fnsku")), "units": 0.0})
        entry["units"] += quantity
    to_confirm, totals, unit_total = [], {}, 0.0
    for (order, _), parcel in parcels.items():
        # Amazon counts from two dates that are not in the data: the window opens 15 days after
        # the last confirmed movement (on or after the shipping day) and closes a number of
        # days after the shipment was created (on or before the shipping day, and not before
        # the removal order was requested). So only the bounds are known.
        not_before = parcel["day"] + dt.timedelta(days=policy["removal_open_days"])
        latest = parcel["day"] + dt.timedelta(days=policy["removal_close_days"])
        earliest = None if parcel["requested"] is None \
            else parcel["requested"] + dt.timedelta(days=policy["removal_close_days"])
        if earliest is not None and earliest < not_before:
            # the window cannot close before it opens: the shipment was created long after
            # the order was requested, and the request day says nothing about it
            earliest = None
            counts["request_day_says_nothing"] += 1
        if latest < today:
            counts["past_the_window"] += 1
            continue
        if not_before > today:
            counts["too_early_to_claim"] += 1
            continue
        value_by_currency, lines, parcel_units = {}, [], 0.0
        for sku, entry in parcel["skus"].items():
            value = values.of(entry["fnsku"], sku)
            if value:
                add_money(value_by_currency, value["currency"], value["unit_value"] * entry["units"])
            lines.append({"sku": sku, "fnsku": entry["fnsku"], "units": whole(entry["units"]),
                          "unit_value": value["unit_value"] if value else None,
                          "currency": value["currency"] if value else None})
            parcel_units += entry["units"]
        to_confirm.append({"removal_order_id": order, "tracking_number": parcel["tracking"],
                           "carrier": parcel["carrier"], "shipped_on": parcel["day"].isoformat(),
                           "order_requested_on": parcel["requested"].isoformat()
                           if parcel["requested"] else None,
                           "units": whole(parcel_units),
                           "window_is_estimated": True,
                           "claim_not_before": not_before.isoformat(),
                           "file_by_at_the_latest": latest.isoformat(),
                           "file_by_at_the_earliest": earliest.isoformat() if earliest else None,
                           "may_already_be_closed": earliest is not None and earliest < today,
                           "days_left_at_least": (earliest - today).days if earliest else None,
                           "days_left_at_most": (latest - today).days,
                           "urgent": ((earliest or latest) - today).days <= URGENT_DAYS_REMOVAL,
                           "estimated_value": {c: money(v) for c, v in sorted(value_by_currency.items())},
                           "lines": lines})
        unit_total += parcel_units
        for currency, amount in value_by_currency.items():
            add_money(totals, currency, amount)
    to_confirm.sort(key=lambda i: (i["days_left_at_most"] if i["days_left_at_least"] is None
                                   else i["days_left_at_least"],
                                   i["removal_order_id"], i["tracking_number"]))
    notes = [] if confirmed else [not_confirmed_note(store)]
    notes.append({"code": "REMOVAL_WINDOW_ESTIMATED",
                  "message": "Amazon counts the window from the last confirmed movement and from "
                             "the day the removal shipment was created. Neither date is in the "
                             "data: the dates shown are the bounds worked out from the shipping "
                             "day, not the window itself."})
    notes.append({"code": "REMOVAL_REIMBURSEMENTS_NOT_CHECKED",
                  "message": "The reimbursement report does not tie a payment to a removal "
                             "parcel, so a parcel on this list may already be paid. Check the "
                             "Reimbursements report in Seller Central before filing."})
    return {"status": "ok",
            "window": {"open_days_after_the_last_movement": policy["removal_open_days"],
                       "last_day_after_shipment_creation": policy["removal_close_days"],
                       "policy_confirmed": confirmed},
            "notes": notes, "counts": dict(sorted(counts.items())), "to_confirm": to_confirm,
            "totals": {"parcels": len(to_confirm), "units": whole(unit_total),
                       "estimated_value": totals},
            "skus_without_value": sorted(values.missing)}


# ------------------------------------------------------------------------ commands

def evaluate(run, base_dir):
    today, store, policy, confirmed, overrides = run_basics(run)
    files = Files(run, base_dir)
    read_on = POLICY_READ_ON if store in POLICY and store not in overrides else None
    result = {"today": today.isoformat(), "store": store,
              "policy": dict(policy, confirmed=confirmed, read_on=read_on),
              "inbound": check_inbound(run, files, today, policy, confirmed, store),
              "warehouse": check_warehouse(run, files, today, policy, confirmed, store),
              "customer_returns": check_customer_returns(run, files, today, store, overrides),
              "removals": check_removals(run, files, today, policy, confirmed, store)}
    missing = set()
    for check in ("inbound", "warehouse", "removals"):
        missing.update(result[check].get("skus_without_value") or [])
    chunks, alone = chunked(sorted(missing))
    result.update(skus_without_value=sorted(missing), costs_were_read=files.has("costs"),
                  cost_export_filter_values=[] if files.has("costs") else [c["filter_value"] for c in chunks],
                  skus_with_a_comma_without_value=alone)
    # where the account sells, as far as the files show: a currency or a fulfillment-center
    # country of a marketplace that is not connected means refunds there were not read
    seen = {"reimbursement_currencies": collections.Counter(), "fulfillment_center_countries": collections.Counter()}
    for group, column, key in (("reimbursements_losses", "currency_unit", "reimbursement_currencies"),
                               ("reimbursements_customer_returns", "currency_unit", "reimbursement_currencies"),
                               ("warehouse_events", "country", "fulfillment_center_countries")):
        rows, problems = optional(files, group)
        for row in ([] if problems else rows):
            if clean(row.get(column)):
                seen[key][clean(row.get(column))] += 1
    result["seen_in_the_files"] = {key: dict(counter.most_common()) for key, counter in seen.items()}
    return result


def plan(run, base_dir):
    today, store, policy, confirmed, overrides = run_basics(run)
    day = dt.timedelta(days=1)
    iso = lambda d: d.isoformat()
    # refunds are read for every marketplace of the account: take the widest known window
    known = list(POLICY.values()) + [policy_for(k, overrides)[0] for k in overrides] + [policy]
    close = max(p["returns_close_days"] for p in known)
    months = policy["inbound_months"]
    result = {"today": iso(today), "store": store, "policy": dict(policy, confirmed=confirmed),
              "exports": {
                  "ledger_range": {"from": iso(today - 400 * day), "to": iso(today)},
                  "receipts": {"from": iso(add_months(today, -months) - 14 * day), "to": iso(today)},
                  "shipments_by_plan_date": {
                      "plan_created_at_from": iso(add_months(today, -months)
                                                  - PLAN_TO_DELIVERY_DAYS * day)},
                  "reimbursements_losses": {"from": iso(today - 365 * day), "to": iso(today)},
                  "reimbursements_customer_returns": {
                      "from": iso(today - (close + RETURN_LOOKBACK_DAYS) * day), "to": iso(today)},
                  "warehouse_events": {"from": iso(today - (policy["warehouse_days"]
                                                            + WAREHOUSE_LOOKBACK_DAYS) * day),
                                       "to": iso(today)},
                  "found": {"from": iso(today - (policy["warehouse_days"]
                                                 + WAREHOUSE_LOOKBACK_DAYS) * day), "to": iso(today)},
                  # the range filters the release date, which is on or after the day the refund
                  # was posted: it runs to today, and the calculator applies the window itself
                  "refunds": {"from": iso(today - (close + 3) * day), "to": iso(today)},
                  "account_lookup": {"from": iso(today - 365 * day), "to": iso(today)},
                  "returns": {"from": iso(today - (close + RETURN_LOOKBACK_DAYS) * day),
                              "to": iso(today)},
                  "returns_history": {"from": iso(today - 400 * day), "to": iso(today)},
                  "removal_shipments": {"from": iso(today - policy["removal_close_days"] * day),
                                        "to": iso(today - policy["removal_open_days"] * day)}}}
    files = Files(run, base_dir)
    waiting = [g for g in ("receipts", "planned_shipments") if not files.has(g)]
    if waiting:
        result["shipment_id_chunks_need"] = waiting
        return result
    problems, rows = [], {}
    for group in ("receipts", "planned_shipments") + (("shipments",) if files.has("shipments") else ()):
        rows[group], found = files.read(group)
        problems += found
    if problems:
        result["problems"] = problems
        return result
    receipts, shipments = receipts_by_reference(rows["receipts"]), shipments_by_id(rows.get("shipments", []))
    wanted = set(receipts) | {clean(r.get("shipment_confirmation_id")) for r in rows["planned_shipments"]}
    ids, _ = chunked(sorted(wanted - set(shipments) - {""}))
    result["shipment_id_chunks"] = [c["filter_value"] for c in ids]
    if files.has("shipments"):
        ledger, ledger_problems = day_range(run, "ledger", ("first_day", "last_day"))
        if ledger_problems:
            result["problems"] = ledger_problems
            return result
        _, judged, _ = classify_shipments(shipments, receipts, today, months, ledger["first_day"])
        need = [sid for sid in judged if shipments[sid]["short"]]
        chunks, _ = chunked(need, rows_of=lambda sid: max(shipments[sid]["skus"], 1))
        result["shipment_line_chunks"] = [{"shipments": c["values"], "rows": c["rows"],
                                           "filter_value": c["filter_value"]} for c in chunks]
    return result


def summary(result, top):
    """A short text version of the result for the chat answer."""
    out = []
    say = out.append

    def money_text(values):
        return ", ".join("%.2f %s" % (v, c) for c, v in sorted(values.items())) or "no estimate"

    policy = result["policy"]
    if policy["read_on"]:
        windows = "read from Amazon's policy pages on %s" % policy["read_on"]
    elif policy["confirmed"]:
        windows = "passed in the run file"
    else:
        windows = "NOT CONFIRMED for this store, the most cautious known ones are used"
    say("FBA Reimbursement Finder - %s, store %s" % (result["today"], result["store"]))
    say("Claim windows: %s" % windows)
    for name in CHECKS:
        part = result[name]
        say("")
        say("[%s] %s" % (name, part["status"]))
        if part["status"] == "not_run":
            say("  " + part["message"])
            continue
        if part["status"] == "blocked":
            for blocker in part["blockers"]:
                say("  BLOCKED %s: %s" % (blocker["code"], blocker["message"]))
            continue
        for note in part.get("notes", []):
            say("  note %s: %s" % (note["code"], note["message"]))
        t = part["totals"]
        if name == "inbound":
            for key, label in (("to_claim", "to claim"),
                               ("possibly_paid", "possibly paid already, verify before filing"),
                               ("nothing_received", "nothing received, was it sent?"),
                               ("still_receiving", "still receiving, look again later")):
                if key == "possibly_paid":
                    say("  %s: %d shipment(s), up to %s unit(s), up to %s (%s unit(s) without a "
                        "value), %d urgent"
                        % (label, t[key]["shipments"], t[key]["units_at_most"],
                           money_text(t[key]["value_at_most"]),
                           t[key]["units_without_value_at_most"], t[key]["urgent"]))
                else:
                    more = ""
                    if t[key]["units_at_most"] != t[key]["units"]:
                        more = "; up to %s unit(s) if the payments shown are for other shipments" \
                            % t[key]["units_at_most"]
                    say("  %s: %d shipment(s), %s unit(s), %s (%s unit(s) without a value)%s, "
                        "%d urgent, %d with a case to check first"
                        % (label, t[key]["shipments"], t[key]["units"], money_text(t[key]["value"]),
                           t[key]["units_without_value"], more, t[key]["urgent"],
                           t[key]["with_a_case_to_check"]))
                shown = top if key == "to_claim" else min(top, 3)
                if len(part[key]) > shown:
                    say("    (first %d of %d, the rest is in the result file)" % (shown, len(part[key])))
                for item in part[key][:shown]:
                    received = "no receipt in the ledger"
                    if item["first_received"]:
                        received = "received %s..%s" % (item["first_received"], item["last_received"])
                    extra = [("extra on other SKUs", item["extra_units_other_skus"]),
                             ("not on the plan", item["extra_units_not_on_the_plan"]),
                             ("arrived after the last read", item["units_received_after_last_read"]),
                             ("possibly paid", item["possibly_paid_units"])]
                    most = ""
                    if item["net_missing_units_at_most"] != item["net_missing_units"]:
                        most = ", up to %s" % item["net_missing_units_at_most"]
                    value = item["estimated_value"] if key != "possibly_paid" \
                        else item["estimated_value_at_most"]
                    say("    %s %s | missing %s%s (short %s%s) | %s%s | file by %s (%d days, from the %s)%s"
                        % (item["shipment_id"], received, item["net_missing_units"], most,
                           item["short_units"],
                           "".join(", %s %s" % (text, number) for text, number in extra if number),
                           "up to " if key == "possibly_paid" else "", money_text(value),
                           item["file_by"], item["days_left"], item["deadline_counted_from"],
                           " URGENT" if item["urgent"] else ""))
            pay = t["payments_shown"]
            if pay["payments"]:
                say("  payments shown on shipments: %d. Units marked as possibly paid: %s; at most "
                    "%s of them are really paid, because a payment is shown on every shipment "
                    "it could be for"
                    % (pay["payments"], pay["units_marked_on_shipments"], pay["of_those_paid_at_most"]))
            say("  not judged: " + ", ".join("%d %s" % (len(v), k.replace("_", " "))
                                             for k, v in part["not_judged"].items()))
            unreceived = [i for i in part["not_judged"]["not_dated"] if i.get("nothing_received")]
            if unreceived:
                say("  not dated and no unit received, was it sent?: %d shipment(s), %s unit(s) shipped"
                    % (len(unreceived), whole(sum(i["units_shipped"] or 0 for i in unreceived))))
                for item in unreceived[:top]:
                    bounds = "no plan date"
                    if item["file_by_at_the_latest"]:
                        bounds = ("window closed on %s if delivered on the plan date, open until %s "
                                  "at the latest" % (item["file_by_if_delivered_on_the_plan_date"],
                                                     item["file_by_at_the_latest"]))
                    say("    %s | shipped %s, received 0 | plan %s | %s"
                        % (item["shipment_id"], item["units_shipped"], item["plan_created"], bounds))
        elif name == "warehouse":
            say("  check now: %s unit(s), %s | wait: %s unit(s) | weak: %s unit(s)"
                % (t["check_now"]["units"], money_text(t["check_now"]["value"]),
                   t["wait"]["units"], t["weak_units"]))
            if len(part["check_now"]) > top:
                say("    (first %d of %d rows to check now; wait and weak rows are in the result "
                    "file)" % (top, len(part["check_now"])))
            for item in part["check_now"][:top]:
                value = "no estimate"
                if item["estimated_value"] is not None:
                    value = "%.2f %s" % (item["estimated_value"], item["currency"])
                say("    %s %s %s x%s at %s | %s | file by %s (%d days)%s"
                    % (item["date"], item["kind"], item["sku"], item["units"],
                       item["fulfillment_center"], value, item["file_by"], item["days_left"],
                       " URGENT" if item["urgent"] else ""))
        elif name == "customer_returns":
            for key, label in (("to_check", "to check"),
                               ("to_verify", "to verify, a return or payment on the order may be for this line"),
                               ("reimbursed_with_nothing_paid", "Amazon recorded a reimbursement of 0.00")):
                say("  %s: %d order(s), %d line(s), refunded %s, %d with %d days or less left"
                    % (label, t[key]["orders"], t[key]["order_lines"], money_text(t[key]["refunded"]),
                       t[key]["urgent"], URGENT_DAYS_SHORT))
            if len(part["to_check"]) > top:
                say("    (first %d of %d lines to check; the other lists are in the result file)"
                    % (top, len(part["to_check"])))
            for item in part["to_check"][:top]:
                say("    %s %s | refunded %.2f %s on %s | file by %s (%d days)"
                    % (item["order_id"], item["sku"], item["refunded"], item["currency"],
                       item["refund_date"], item["file_by"], item["days_left"]))
            if part["marketplaces_not_verified"]:
                say("  NOT COVERED, could not be tied to this account: %s"
                    % ", ".join(part["marketplaces_not_verified"]))
            if part["marketplaces_without_returns"]:
                say("  NOT JUDGED, no return of the marketplace in the returns files: %s"
                    % ", ".join(part["marketplaces_without_returns"]))
        else:
            say("  to confirm: %d parcel(s), %s unit(s), %s (window dates are estimates; "
                "reimbursements are not checked)"
                % (t["parcels"], t["units"], money_text(t["estimated_value"])))
            for item in part["to_confirm"][:top]:
                safe = "the earliest closing day is not known"
                if item["may_already_be_closed"]:
                    safe = "MAY ALREADY BE CLOSED: the window can have closed on %s" % item["file_by_at_the_earliest"]
                elif item["file_by_at_the_earliest"]:
                    safe = "file by %s to be safe (%d days)" % (item["file_by_at_the_earliest"],
                                                               item["days_left_at_least"])
                say("    order %s tracking %s (%s) shipped %s | %s unit(s) | claim not before %s | "
                    "%s, %s at the latest%s"
                    % (item["removal_order_id"], item["tracking_number"] or "none", item["carrier"],
                       item["shipped_on"], item["units"], item["claim_not_before"], safe,
                       item["file_by_at_the_latest"], " URGENT" if item["urgent"] else ""))
        say("  counts: %s" % json.dumps(part.get("counts", {}), sort_keys=True))
    seen = result.get("seen_in_the_files") or {}
    if seen.get("reimbursement_currencies") or seen.get("fulfillment_center_countries"):
        say("")
        say("Seen in the files: reimbursement currencies %s | fulfillment-center countries %s"
            % (json.dumps(seen.get("reimbursement_currencies", {})),
               json.dumps(seen.get("fulfillment_center_countries", {}))))
    if result.get("skus_without_value"):
        say("")
        if result.get("costs_were_read"):
            say("SKUs without a value: %d. With every cost export read, they have no unit cost "
                "in DataDoe: their units are reported without a value."
                % len(result["skus_without_value"]))
        else:
            say("SKUs without a value: %d. Export their unit costs once (%d export(s), filter "
                "values in cost_export_filter_values) and run again."
                % (len(result["skus_without_value"]), len(result["cost_export_filter_values"])))
    return "\n".join(out)


# ------------------------------------------------------------------------ self-test

def _write(folder, name, header, rows):
    with open(os.path.join(folder, name), "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return {"file": name, "rows": len(rows)}


REIMB_HEADER = ["date", "reimbursement_id", "case_id", "amazon_order_id", "reason", "sku", "fnsku",
                "quantity_reimbursed_total", "amount_per_unit", "amount_total", "currency_unit",
                "original_reimbursement_id", "quantity_reimbursed_cash",
                "quantity_reimbursed_inventory", "child_asin"]


def _reimb(rows):
    """Test rows give total, amount per unit and amount: paid in cash, and an ASIN made from
    the SKU, unless the row says otherwise."""
    full = []
    for row in rows:
        row = list(row)
        if len(row) == 12:
            row += [row[7], 0]
        if len(row) == 14:
            row.append("B-" + str(row[5]))
        full.append(row)
    return full


def _inbound_run(folder, shipments, lines, receipts, reimbursements, **extra):
    # a shipment row given without dates: no plan date, last read on 1 December 2026
    shipments = [list(row) + ["", "2026-12-01"][len(row) - 5:] if len(row) < 7 else list(row)
                 for row in shipments]
    files = {
        "planned_shipments": [_write(folder, "planned.csv", list(REQUIRED["planned_shipments"]),
                                     [[row[0], row[5]] for row in shipments if row[5]])],
        "shipments": [_write(folder, "shipments.csv", list(REQUIRED["shipments"]), shipments)],
        "shipment_lines": [_write(folder, "lines.csv",
                                  list(REQUIRED["shipment_lines"]) + ["child_asin"], lines)],
        "receipts": [_write(folder, "receipts.csv", list(REQUIRED["receipts"]), receipts)],
        "reimbursements_losses": [_write(folder, "reimb.csv", REIMB_HEADER, _reimb(reimbursements))],
    }
    run = {"today": "2026-12-03", "store": "US",
           "ledger": {"first_day": "2026-01-01", "last_day": "2026-12-02"}, "files": files}
    run.update(extra)
    return run


def selftest():
    cases = []

    def case(name, condition, detail=""):
        cases.append(name)
        if not condition:
            raise AssertionError("selftest failed: %s %s" % (name, detail))

    def raises(name, call):
        try:
            call()
        except RunError:
            case(name, True)
        else:
            case(name, False)

    case("add_months end of month", add_months(dt.date(2026, 8, 31), 6) == dt.date(2027, 2, 28))
    case("add_months backwards", add_months(dt.date(2026, 12, 3), -9) == dt.date(2026, 3, 3))
    case("policy alias", policy_for("GB", {})[0]["inbound_months"] == 6)
    case("policy unknown store is cautious", policy_for("FR", {}) == (CAUTIOUS, False))
    case("policy override",
         policy_for("FR", {"FR": dict(CAUTIOUS, returns_open_days=45)})[0]["returns_open_days"] == 45)
    raises("policy override must open before it closes",
           lambda: policy_for("FR", {"FR": dict(CAUTIOUS, returns_open_days=200)}))
    chunks, alone = chunked(["A", "A,1", "B"])
    case("chunks", [c["filter_value"] for c in chunks] == ["A,B"] and alone == ["A,1"])
    case("chunks keep a filter value short", max(len(c["filter_value"]) for c in chunked(
        ["FBA%09d" % i for i in range(700)], rows_of=lambda _: 1)[0]) <= CHUNK_CHARS)

    with tempfile.TemporaryDirectory() as folder:
        def inbound(*args, **extra):
            return evaluate(_inbound_run(folder, *args, **extra), folder)["inbound"]

        A, B, Z = ("A", "XA"), ("B", "XB"), ("Z", "XZ")
        closed = ["FBA1", "CLOSED", 100, 90, 2]
        lines = [["FBA1", "A", "XA", 60, 50, "CLOSED", "B0A"], ["FBA1", "B", "XB", 40, 40, "CLOSED", "B0B"]]
        receipts = [["FBA1", "2026-09-01", "2026-09-04", 90]]
        # the same shipment, short on two SKUs
        closed2 = ["FBA1", "CLOSED", 100, 85, 2]
        lines2 = [["FBA1", "A", "XA", 60, 50, "CLOSED", "B0A"], ["FBA1", "B", "XB", 40, 35, "CLOSED", "B0B"]]
        receipts2 = [["FBA1", "2026-09-01", "2026-09-04", 85]]
        worth = [["2026-05-01", "R0", "C0", "", "Lost_Warehouse", "A", "XA", 1, 7.5, 7.5, "USD", ""],
                 ["2026-05-01", "R00", "C0", "", "Lost_Warehouse", "B", "XB", 1, 2, 2, "USD", ""]]

        def lost(day, rid, case_id, sku_fnsku, quantity, amount=7.5):
            sku, fnsku = sku_fnsku
            return [day, rid, case_id, "", "Lost_Inbound", sku, fnsku, quantity, amount,
                    amount * quantity, "USD", ""]

        def back(day, rid, original, sku_fnsku, total, cash, inventory):
            sku, fnsku = sku_fnsku
            return [day, rid, "", "", "Reimbursement_Reversal", sku, fnsku, total, 7.5, -7.5 * abs(cash),
                    "USD", original, cash, inventory]

        # 1. plain shortage, valued at Amazon's last payment
        r = inbound([closed], lines, receipts, worth)
        item = r["to_claim"][0]
        case("inbound plain shortage", r["status"] == "ok" and item["net_missing_units"] == 10
             and item["net_missing_units_at_most"] == 10
             and item["estimated_value"] == {"USD": 75.0} and item["file_by"] == "2027-06-01"
             and r["totals"]["to_claim"] == {"shipments": 1, "units": 10, "value": {"USD": 75.0},
                                             "units_without_value": 0, "units_at_most": 10,
                                             "value_at_most": {"USD": 75.0},
                                             "units_without_value_at_most": 0, "urgent": 0,
                                             "with_a_case_to_check": 0}, str(r))
        case("inbound not urgent", item["urgent"] is False and item["days_left"] == 180)

        # 2. No payment names its shipment, so none is counted as paid. Each is shown as
        #    possibly paid, with its id, on every shipment it could be for.
        both = [lost("2026-10-01", "R1", "C1", A, 10), lost("2026-10-01", "R1", "C1", B, 5, amount=2)]
        r = inbound([closed2], lines2, receipts2, worth + both)
        item = (r["possibly_paid"] or [{}])[0]
        case("inbound a payment that covers the whole shortage: possibly paid, to verify",
             not r["to_claim"] and item["net_missing_units"] == 0
             and item["net_missing_units_at_most"] == 15 and item["possibly_paid_units"] == 15
             and item["estimated_value"] == {} and item["estimated_value_at_most"] == {"USD": 85.0}
             and item["cases_to_check"] == ["C1"]
             and item["payments_that_may_be_for_this_shipment"] == [
                 {"case_id": "C1", "reimbursement_id": "R1", "approved": "2026-10-01", "units": 15,
                  "units_of_the_payment": 15, "shown_on_other_shipments": 0,
                  "lines": [{"sku": "A", "fnsku": "XA", "units": 10},
                            {"sku": "B", "fnsku": "XB", "units": 5}]}]
             and r["totals"]["possibly_paid"]["units"] == 0
             and r["totals"]["possibly_paid"]["units_at_most"] == 15
             and r["totals"]["possibly_paid"]["value_at_most"] == {"USD": 85.0}
             and r["totals"]["payments_shown"] == {"payments": 1, "units_marked_on_shipments": 15,
                                                   "of_those_paid_at_most": 15}, str(r))
        # the shipment a payment was for may not be among the shipments judged here
        r = inbound([["S0", "RECEIVING", 100, 85, 2], ["S1", "CLOSED", 100, 85, 2]],
                    [["S1", "A", "XA", 60, 50, "CLOSED", "B0A"], ["S1", "B", "XB", 40, 35, "CLOSED", "B0B"]],
                    [["S0", "2026-09-01", "2026-09-02", 85], ["S1", "2026-09-01", "2026-09-02", 85]],
                    worth + [lost("2026-11-01", "R1", "C1", A, 10), lost("2026-11-01", "R1", "C1", B, 5, amount=2)])
        case("inbound a payment that fits the only judged shipment is still not counted as paid",
             not r["to_claim"] and [i["shipment_id"] for i in r["possibly_paid"]] == ["S1"]
             and r["possibly_paid"][0]["payments_that_may_be_for_this_shipment"][0]["reimbursement_id"] == "R1",
             str(r))

        # 3. part of the shortage possibly paid: the rest is a claim, the case is named
        part_pay = [lost("2026-10-01", "R1", "C1", A, 6), lost("2026-10-01", "R1", "C1", B, 3, amount=2)]
        r = inbound([closed2], lines2, receipts2, worth + part_pay)
        item = (r["to_claim"] or [{}])[0]
        case("inbound part possibly paid stays a claim for the rest", item["net_missing_units"] == 6
             and item["net_missing_units_at_most"] == 15 and item["possibly_paid_units"] == 9
             and item["estimated_value"] == {"USD": 34.0}
             and item["estimated_value_at_most"] == {"USD": 85.0} and item["cases_to_check"] == ["C1"]
             and r["totals"]["to_claim"]["with_a_case_to_check"] == 1
             and r["totals"]["to_claim"]["units_at_most"] == 15, str(r))
        nocase = [lost("2026-10-01", "R1", "", A, 6), lost("2026-10-01", "R1", "", B, 3, amount=2)]
        r = inbound([closed2], lines2, receipts2, worth + nocase)
        case("inbound a payment without a case leaves no case to check",
             r["to_claim"][0]["cases_to_check"] == [] and r["to_claim"][0]["possibly_paid_units"] == 9
             and r["totals"]["to_claim"]["with_a_case_to_check"] == 0, str(r))

        # 4. reversals and payments of zero
        undo = [back("2026-10-20", "R2", "R1", A, -6, -6, 0), back("2026-10-20", "R2", "R1", B, -3, -3, 0)]
        r = inbound([closed2], lines2, receipts2, worth + part_pay + undo)
        case("inbound reversal", r["to_claim"][0]["net_missing_units"] == 15
             and r["to_claim"][0]["possibly_paid_units"] == 0, str(r))
        found = [back("2026-10-20", "R2", "R1", A, 0, -6, 6), back("2026-10-20", "R2", "R1", B, 0, -3, 3)]
        r = inbound([closed2], lines2, receipts2, worth + part_pay + found)
        case("inbound cash back and unit returned to inventory stays made good",
             r["to_claim"][0]["possibly_paid_units"] == 9, str(r))
        nothing = [lost("2026-10-01", "R1", "C1", A, 10, amount=0), lost("2026-10-01", "R1", "C1", B, 5, amount=0)]
        r = inbound([closed2], lines2, receipts2, worth + nothing)
        case("inbound a reimbursement of zero pays nothing", r["to_claim"][0]["net_missing_units"] == 15, str(r))

        # 5. a payment approved before the shipment arrived is not for it
        r = inbound([closed], lines, receipts, worth + [lost("2026-08-01", "R1", "C1", A, 10)])
        case("inbound earlier payment ignored", r["to_claim"][0]["net_missing_units"] == 10
             and r["to_claim"][0]["possibly_paid_units"] == 0
             and r["counts"]["lost_inbound_payments_not_shown"] == 1, str(r))
        r = inbound([closed], lines, receipts,
                    worth + [["2026-10-01", "R1", "C1", "", "Lost_Inbound", "A", "", 4, 7.5, 30, "USD", ""]])
        case("inbound a payment row without an FNSKU is placed by its SKU",
             r["to_claim"][0]["possibly_paid_units"] == 4, str(r))

        # 6. a payment that could be for several shipments is shown on each of them
        five = [["S1", "CLOSED", 50, 45, 1], ["S2", "CLOSED", 50, 45, 1]]
        five_lines = [["S1", "A", "XA", 50, 45, "CLOSED", "B0A"], ["S2", "A", "XA", 50, 45, "CLOSED", "B0A"]]
        five_receipts = [["S1", "2026-09-01", "2026-09-02", 45], ["S2", "2026-10-01", "2026-10-02", 45]]
        r = inbound(five, five_lines, five_receipts, worth + [lost("2026-11-01", "R1", "C1", A, 5)])
        case("inbound one payment, two shipments it could be for: both shown, neither paid",
             not r["to_claim"] and [i["shipment_id"] for i in r["possibly_paid"]] == ["S1", "S2"]
             and all(i["payments_that_may_be_for_this_shipment"][0]["shown_on_other_shipments"] == 1
                     and i["payments_that_may_be_for_this_shipment"][0]["reimbursement_id"] == "R1"
                     and i["net_missing_units_at_most"] == 5 for i in r["possibly_paid"])
             and r["totals"]["payments_shown"] == {"payments": 1, "units_marked_on_shipments": 10,
                                                   "of_those_paid_at_most": 5}, str(r))
        r = inbound(five, five_lines, five_receipts,
                    worth + [lost("2026-11-01", "R1", "C1", A, 5), lost("2026-11-05", "R2", "C2", A, 5)])
        case("inbound two payments that could each be for two shipments are all shown on both",
             [i["shipment_id"] for i in r["possibly_paid"]] == ["S1", "S2"]
             and all([p["reimbursement_id"] for p in i["payments_that_may_be_for_this_shipment"]] == ["R1", "R2"]
                     and i["cases_to_check"] == ["C1", "C2"] and i["possibly_paid_units"] == 5
                     and i["units_of_the_payments_shown"] == 10 and i["net_missing_units_at_most"] == 5
                     for i in r["possibly_paid"])
             and r["totals"]["payments_shown"] == {"payments": 2, "units_marked_on_shipments": 10,
                                                   "of_those_paid_at_most": 10}, str(r))
        r = inbound([closed], lines, receipts,
                    worth + [lost("2026-10-01", "R1", "C1", A, 10), lost("2026-10-05", "R2", "C2", A, 4)])
        case("inbound a payment is shown also when another already covers the shortage",
             [p["reimbursement_id"] for p in r["possibly_paid"][0]["payments_that_may_be_for_this_shipment"]]
             == ["R1", "R2"] and r["possibly_paid"][0]["possibly_paid_units"] == 10
             and r["possibly_paid"][0]["units_of_the_payments_shown"] == 14
             and r["counts"]["lost_inbound_payments_shown"] == 2, str(r))
        twins = [["S1", "CLOSED", 100, 85, 2], ["S2", "CLOSED", 100, 85, 2]]
        twin_lines = [[sid, sku, fnsku, shipped, received, "CLOSED", "B0" + sku]
                      for sid in ("S1", "S2") for sku, fnsku, shipped, received in (("A", "XA", 60, 50), ("B", "XB", 40, 35))]
        twin_receipts = [["S1", "2026-09-01", "2026-09-02", 85], ["S2", "2026-10-01", "2026-10-02", 85]]
        two_lines_paid = [lost("2026-11-01", "R1", "C1", A, 10), lost("2026-11-01", "R1", "C1", B, 5, amount=2)]
        r = inbound(twins, twin_lines, twin_receipts, worth + two_lines_paid)
        case("inbound a payment of two SKUs that fits two shipments is shown on both",
             len(r["possibly_paid"]) == 2 and not r["to_claim"], str(r))
        uneven = [["S1", "CLOSED", 100, 85, 2], ["S2", "CLOSED", 100, 92, 2]]
        uneven_lines = twin_lines[:2] + [["S2", "A", "XA", 60, 57, "CLOSED", "B0A"], ["S2", "B", "XB", 40, 35, "CLOSED", "B0B"]]
        r = inbound(uneven, uneven_lines, [twin_receipts[0], ["S2", "2026-10-01", "2026-10-02", 92]],
                    worth + two_lines_paid)
        case("inbound a payment line is shown only where the shortage is at least its units",
             [i["shipment_id"] for i in r["possibly_paid"]] == ["S1"]
             and [(i["shipment_id"], i["net_missing_units"], i["net_missing_units_at_most"])
                  for i in r["to_claim"]] == [("S2", 3, 8)], str(r))
        two = [closed, ["FBA2", "CLOSED", 50, 45, 1]]
        two_lines = lines + [["FBA2", "A", "XA", 50, 45, "CLOSED", "B0A"]]
        two_receipts = receipts + [["FBA2", "2026-10-01", "2026-10-01", 45]]
        pool = worth + [lost("2026-11-01", "R1", "C1", A, 3), lost("2026-11-01", "R1", "C1", Z, 9, amount=1)]
        by_id = {i["shipment_id"]: i for i in inbound(two, two_lines, two_receipts, pool)["to_claim"]}
        case("inbound a payment is shown on every shipment that is short enough for it",
             by_id["FBA1"]["possibly_paid_units"] == 3 and by_id["FBA1"]["net_missing_units"] == 7
             and by_id["FBA2"]["possibly_paid_units"] == 3 and by_id["FBA2"]["net_missing_units"] == 2
             and by_id["FBA2"]["net_missing_units_at_most"] == 5, str(by_id))
        wide = [["S1", "CLOSED", 50, 0, 1, "2026-08-20", "2026-12-01"], ["S2", "CLOSED", 50, 47, 1]]
        wide_lines = [["S1", "A", "XA", 50, 0, "CLOSED", "B0A"], ["S2", "A", "XA", 50, 47, "CLOSED", "B0A"]]
        wide_receipts = [["S2", "2026-10-01", "2026-10-02", 47]]
        r = inbound(wide, wide_lines, wide_receipts, worth + [lost("2026-11-01", "R1", "C1", A, 40)])
        case("inbound a payment is not shown on a shipment that is short fewer units than it paid",
             [i["shipment_id"] for i in r["to_claim"]] == ["S2"] and r["to_claim"][0]["possibly_paid_units"] == 0
             and r["nothing_received"][0]["possibly_paid_units"] == 40
             and r["nothing_received"][0]["net_missing_units"] == 10
             and r["nothing_received"][0]["net_missing_units_at_most"] == 50
             and r["nothing_received"][0]["payments_that_may_be_for_this_shipment"][0]
             == {"case_id": "C1", "reimbursement_id": "R1", "approved": "2026-11-01", "units": 40,
                 "units_of_the_payment": 40, "shown_on_other_shipments": 0,
                 "lines": [{"sku": "A", "fnsku": "XA", "units": 40}]}, str(r))
        r = inbound(wide, wide_lines, wide_receipts, worth + [lost("2026-11-01", "R1", "C1", A, 60)])
        case("inbound a payment larger than every shortage is for a shipment that is not judged here",
             not r["possibly_paid"] and r["to_claim"][0]["net_missing_units"] == 3
             and r["nothing_received"][0]["net_missing_units"] == 50
             and r["counts"]["lost_inbound_payments_not_shown"] == 1, str(r))
        many_small = [["S%d" % n, "CLOSED", 10, 8, 1] for n in range(1, 7)]
        r = inbound(many_small, [["S%d" % n, "A", "XA", 10, 8, "CLOSED", "B0A"] for n in range(1, 7)],
                    [["S%d" % n, "2026-09-01", "2026-09-02", 8] for n in range(1, 7)],
                    worth + [lost("2026-11-01", "R1", "C1", A, 1), lost("2026-11-02", "R2", "C2", A, 1)])
        case("inbound the totals say how many units the payments hold",
             r["totals"]["possibly_paid"]["shipments"] == 6 and r["totals"]["possibly_paid"]["units_at_most"] == 12
             and r["totals"]["payments_shown"] == {"payments": 2, "units_marked_on_shipments": 12,
                                                   "of_those_paid_at_most": 2}
             and "at most 2 of them are really paid" in summary({"today": "2026-12-03", "store": "US",
                                                 "policy": {"read_on": "x", "confirmed": True},
                                                 "inbound": r, "warehouse": {"status": "not_run", "message": ""},
                                                 "customer_returns": {"status": "not_run", "message": ""},
                                                 "removals": {"status": "not_run", "message": ""}}, 3), str(r))

        # 7. mix-ups
        mix = [["FBA1", "A", "XA", 60, 50, "CLOSED", "B0A"], ["FBA1", "B", "XB", 40, 46, "CLOSED", "B0B"]]
        r = inbound([["FBA1", "CLOSED", 100, 96, 2]], mix, [["FBA1", "2026-09-01", "2026-09-04", 96]], worth)
        item = r["to_claim"][0]
        case("inbound mix-up netted", item["net_missing_units"] == 4 and item["extra_units_other_skus"] == 6
             and item["estimated_value"] == {"USD": 30.0}, str(r))
        mix2 = [["FBA1", "A", "XA", 60, 50, "CLOSED", "B0A"], ["FBA1", "B", "XB", 40, 48, "CLOSED", "B0B"]]
        r = inbound([["FBA1", "CLOSED", 100, 98, 2]], mix2, [["FBA1", "2026-09-01", "2026-09-04", 98]],
                    worth + [lost("2026-10-01", "R1", "C1", A, 3)])
        case("inbound extras and a payment that may be for another shipment: to verify, not a mix-up",
             not r["to_claim"] and r["possibly_paid"][0]["net_missing_units"] == 0
             and r["possibly_paid"][0]["net_missing_units_at_most"] == 2
             and r["possibly_paid"][0]["extra_units_other_skus"] == 8, str(r))
        r = inbound([["FBA1", "CLOSED", 100, 98, 2]], mix2, [["FBA1", "2026-09-01", "2026-09-04", 100]], worth)
        case("inbound a shipment whose extra units make up for the short ones is not listed",
             not r["to_claim"] and not r["possibly_paid"]
             and r["counts"]["closed_in_window_not_short"] == 1, str(r))
        r = inbound([["FBA1", "CLOSED", 100, 90, 2, "", "2026-09-02"]], lines,
                    [["FBA1", "2026-09-01", "2026-09-04", 96]], worth + [lost("2026-11-01", "R1", "C1", A, 5)])
        case("inbound possibly paid counts late units too", not r["to_claim"]
             and r["possibly_paid"][0]["net_missing_units_at_most"] == 4
             and r["totals"]["possibly_paid"]["units_at_most"] == 4, str(r))

        # 7b. dating
        r = inbound([closed], lines, [["FBA1", "2026-09-01", "2026-09-04", 10]], worth)
        case("inbound received before the ledger starts", not r["to_claim"]
             and r["not_judged"]["not_dated"][0]["short_units"] == 10
             and r["counts"]["closed_not_dated"] == 1
             and r["notes"][-1]["code"] == "SHIPMENTS_NOT_DATED", str(r))
        r = inbound([["FBA1", "CLOSED", 10, 2, 1]], [["FBA1", "A", "XA", 10, 2, "CLOSED", "B0A"]],
                    [["FBA1", "2026-09-01", "2026-09-01", 1]], worth)
        case("inbound one of two received units in the ledger does not date the shipment",
             not r["to_claim"] and r["counts"]["closed_not_dated"] == 1, str(r))
        part = [["FBA1", "2026-09-20", "2026-10-05", 10]]
        planned = ["FBA1", "CLOSED", 100, 90, 2, "2026-09-01", "2026-10-06"]
        item = inbound([planned], lines, part, worth)["to_claim"][0]
        case("inbound dated by the plan", item["file_by"] == "2027-06-01"
             and item["deadline_counted_from"] == "shipment plan date" and item["net_missing_units"] == 10)
        r = inbound([planned[:6] + ["2026-10-05"]], lines, part, worth)
        case("inbound read on the day of its last receipt is not fresh", not r["to_claim"]
             and r["not_judged"]["read_before_last_receipt"][0]["shipment_last_read"] == "2026-10-05"
             and r["counts"]["closed_stale"] == 1, str(r))
        r = inbound([["FBA1", "CLOSED", 100, 90, 2, "2025-06-01", "2026-12-01"]], lines, part, worth)
        case("inbound old plan is past the window", not r["to_claim"]
             and not r["not_judged"]["not_dated"] and r["counts"]["closed_past_the_window"] == 1, str(r))
        r = inbound([["FBA1", "CLOSED", 100, 90, 2, "2026-01-20", "2026-12-01"]], lines, part, worth)
        case("inbound plan just outside is not dated", not r["to_claim"]
             and r["not_judged"]["not_dated"][0]["plan_created"] == "2026-01-20"
             and r["not_judged"]["not_dated"][0]["nothing_received"] is False
             and r["not_judged"]["not_dated"][0]["file_by_if_delivered_on_the_plan_date"] == "2026-10-20"
             and r["not_judged"]["not_dated"][0]["file_by_at_the_latest"] == "2027-01-18"
             and "closed_not_dated_nothing_received" not in r["counts"], str(r))
        r = inbound([["FBA1", "CLOSED", 100, 0, 2, "2026-01-20", "2026-12-01"]], lines, [], worth)
        case("inbound nothing received and not dated is named with both bounds",
             not r["to_claim"] and not r["nothing_received"]
             and r["not_judged"]["not_dated"][0]["nothing_received"] is True
             and r["not_judged"]["not_dated"][0]["units_shipped"] == 100
             and r["not_judged"]["not_dated"][0]["file_by_at_the_latest"] == "2027-01-18"
             and r["counts"]["closed_not_dated_nothing_received"] == 1, str(r))
        r = inbound([["FBA9", "CLOSED", 100, 90, 2, "2026-10-28", "2026-12-02"]],
                    [["FBA9", "A", "XA", 60, 50, "CLOSED", "B0A"], ["FBA9", "B", "XB", 40, 40, "CLOSED", "B0B"]],
                    [], worth, ledger={"first_day": "2025-11-01", "last_day": "2026-11-10"})
        case("inbound no receipt yet but a recent plan is judged by the plan",
             r["to_claim"][0]["file_by"] == "2027-07-28" and r["notes"][0]["code"] == "LEDGER_BEHIND", str(r))
        r = inbound([planned], lines, part, worth + [lost("2026-08-15", "R1", "C1", A, 10)])
        case("inbound plan-dated shipment ignores earlier payments", r["to_claim"][0]["open_units"] == 10)
        r = inbound([["FBA1", "CLOSED", 10, 2, 1, "2026-01-05", "2026-12-01"]],
                    [["FBA1", "A", "XA", 10, 2, "CLOSED", "B0A"]],
                    [["FBA1", "2026-09-20", "2026-09-20", 0]], worth)
        case("inbound a receipt of zero units does not date a small shipment", not r["to_claim"]
             and r["counts"]["closed_not_dated"] == 1, str(r))

        # 7c. the ledger and the shipment table
        r = inbound([closed], lines, [["FBA1", "2026-09-01", "2026-09-04", 95]], worth)
        case("inbound units not on the plan", r["to_claim"][0]["net_missing_units"] == 5
             and r["to_claim"][0]["extra_units_not_on_the_plan"] == 5
             and r["to_claim"][0]["units_received_after_last_read"] == 0
             and r["to_claim"][0]["estimated_value"] == {"USD": 37.5}, str(r))
        r = inbound([["FBA1", "CLOSED", 100, 90, 2, "", "2026-09-02"]], lines,
                    [["FBA1", "2026-09-01", "2026-09-04", 95]], worth)
        case("inbound units that arrived after the last read", r["to_claim"][0]["net_missing_units"] == 5
             and r["to_claim"][0]["units_received_after_last_read"] == 5, str(r))
        r = inbound([closed], [], [["FBA1", "2026-09-01", "2026-09-04", 100]], worth)
        case("inbound ledger shows everything arrived", r["status"] == "ok" and not r["to_claim"]
             and r["counts"]["closed_in_window_not_short"] == 1, str(r))
        r = inbound([closed], lines, [["FBA1", "2026-09-01", "2026-09-04", 91],
                                      ["FBA1", "2026-09-09", "2026-09-09", -1]], worth)
        case("inbound receipt corrections are summed", r["to_claim"][0]["net_missing_units"] == 10
             and r["to_claim"][0]["last_received"] == "2026-09-09", str(r))
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        run["files"]["receipts"].append(_write(folder, "receipts_again.csv", list(REQUIRED["receipts"]), receipts))
        case("inbound the same receipts from two files count once",
             evaluate(run, folder)["inbound"]["to_claim"][0]["net_missing_units"] == 10)
        r = inbound([closed], lines, [["FBA1", "2026-09-01", "2026-11-25", 90]], worth)
        case("inbound still receiving is held back", not r["to_claim"]
             and r["still_receiving"][0]["receiving_quiet_from"] == "2026-12-09"
             and r["totals"]["to_claim"]["units"] == 0
             and r["totals"]["still_receiving"]["units"] == 10, str(r))
        r = inbound([closed], lines, [["FBA1", "2026-09-01", "2026-11-12", 90]], worth,
                    ledger={"first_day": "2026-01-01", "last_day": "2026-11-13"})
        case("inbound quiet days are counted to the end of the ledger", not r["to_claim"]
             and len(r["still_receiving"]) == 1, str(r))
        r = inbound([closed], lines, [["FBA1", "2026-03-10", "2026-11-25", 90]], worth)
        case("inbound still receiving but the deadline is close", r["to_claim"][0]["urgent"]
             and r["to_claim"][0]["file_by"] == "2026-12-10" and not r["still_receiving"], str(r))
        r = inbound([["N1", "CLOSED", 40, 0, 1, "2026-08-01", "2026-11-30"]],
                    [["N1", "A", "XA", 40, 0, "CLOSED", "B0A"]], [], worth)
        case("inbound nothing received is listed apart", not r["to_claim"]
             and r["nothing_received"][0]["net_missing_units"] == 40
             and r["nothing_received"][0]["file_by"] == "2027-05-01"
             and r["totals"]["nothing_received"]["units"] == 40, str(r))

        # 8. statuses and coverage
        many = [["D1", "DELETED", 10, 0, 1], ["R1", "RECEIVING", 10, 4, 1], ["U1", "CLOSED", 10, 5, 1],
                ["O1", "CLOSED", 10, 5, 1], ["Q1", "CLOSED", "", "", 1], closed]
        rec = receipts + [["O1", "2026-02-01", "2026-02-02", 5], ["Q1", "2026-10-01", "2026-10-01", 5],
                          ["FBAX", "2026-10-01", "2026-10-01", 5]]
        lines8 = lines + [["O1", "A", "XA", 10, 5, "CLOSED", "B0A"]]
        r = inbound(many, lines8, rec, worth)
        case("inbound statuses", len(r["to_claim"]) == 1 and r["counts"]["short_but_not_closed"] == 1
             and r["counts"]["closed_past_the_window"] == 2
             and [i["shipment_id"] for i in r["not_judged"]["not_closed"]] == ["R1"]
             and [i["shipment_id"] for i in r["not_judged"]["without_quantities"]] == ["Q1"]
             and r["not_judged"]["not_in_the_shipment_table"] == ["FBAX"], str(r))
        stale = [["S1", "RECEIVING", "", "", 3], ["S2", "CLOSED", "", "", 1], ["S3", "IN_TRANSIT", 5, 0, 1], closed]
        r = inbound(stale, lines, receipts + [["S1", "2026-08-01", "2026-08-03", 40]], worth)
        case("inbound open shipments and shipments without quantities are all listed",
             [i["shipment_id"] for i in r["not_judged"]["not_closed"]] == ["S3", "S1"]
             and [i["shipment_id"] for i in r["not_judged"]["without_quantities"]] == ["S2"]
             and r["counts"]["not_closed"] == 2 and r["counts"]["not_closed_without_quantities"] == 1
             and r["counts"]["not_closed_but_quiet_for_60_days"] == 1
             and "out of date" in [n for n in r["notes"] if n["code"] == "SHIPMENTS_NOT_CLOSED"][0]["message"], str(r))
        r = inbound(many, lines8, rec, worth, ledger={"first_day": "2026-06-01", "last_day": "2026-12-02"})
        case("inbound no date at all is counted, not listed", r["counts"]["closed_without_any_date"] == 1
             and not r["not_judged"]["not_dated"]
             and r["notes"][0]["code"] == "LEDGER_SHORTER_THAN_WINDOW", str(r))
        run = _inbound_run(folder, [closed], [["FBA1", "A", "XA", 60, 60, "CLOSED", "B0A"], lines[1]], receipts, worth)
        run["files"]["shipment_lines"].append(_write(folder, "lines_again.csv",
                                                     list(REQUIRED["shipment_lines"]) + ["child_asin"], lines))
        case("inbound lines read again replace the earlier read",
             evaluate(run, folder)["inbound"]["to_claim"][0]["net_missing_units"] == 10)
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        run["files"]["shipments"].append(dict(run["files"]["shipments"][0]))
        case("inbound the same shipment row from two files counts once",
             evaluate(run, folder)["inbound"]["to_claim"][0]["units_shipped"] == 100)
        run = _inbound_run(folder, [["FBA1", "CLOSED", 100, 80, 2]], lines, receipts, worth)
        run["files"]["shipments"].append(_write(folder, "shipments_again.csv", list(REQUIRED["shipments"]),
                                                [closed + ["", "2026-12-02"]]))
        r = evaluate(run, folder)["inbound"]
        case("inbound a shipment read again replaces the earlier read", r["status"] == "ok"
             and r["to_claim"][0]["units_received"] == 90, str(r))

        # 9. stores
        r = inbound([closed], lines, [["FBA1", "2026-06-10", "2026-06-12", 90]], worth, store="UK")
        case("inbound UK window", r["to_claim"][0]["file_by"] == "2026-12-10" and r["to_claim"][0]["urgent"], str(r))
        r = inbound([closed], lines, [["FBA1", "2026-06-10", "2026-06-12", 90]], worth, store="UK",
                    today="2026-12-11")
        case("inbound UK expired", not r["to_claim"] and r["counts"]["closed_past_the_window"] == 1)
        r = inbound([closed], lines, receipts, worth, store="MX")
        case("inbound unknown store is flagged", r["notes"][0]["code"] == "POLICY_NOT_CONFIRMED"
             and r["to_claim"][0]["file_by"] == "2027-03-01", str(r))
        raises("store must be a marketplace code",
               lambda: evaluate(_inbound_run(folder, [closed], lines, receipts, worth, store="USA"), folder))

        # 10. reads that are missing, cut off or broken block: they are never "nothing found"
        r = inbound([closed], [], receipts, worth)
        case("inbound lines missing", r["status"] == "blocked"
             and r["blockers"][0]["code"] == "SHIPMENT_LINES_MISSING")
        r = inbound([closed], lines[1:], receipts, worth)
        case("inbound lines that do not add up", r["status"] == "blocked"
             and r["blockers"][0]["code"] == "SHIPMENT_LINES_DO_NOT_ADD_UP", str(r))
        r = inbound([["FBA1", "CLOSED", 100, 40, 2]], [["FBA1", "A", "XA", 60, "", "CLOSED", "B0A"], lines[1]],
                    [["FBA1", "2026-09-01", "2026-09-04", 40]], worth)
        case("inbound a blank quantity is not a zero", r["status"] == "ok" and not r["to_claim"]
             and [i["shipment_id"] for i in r["not_judged"]["blank_lines"]] == ["FBA1"], str(r))
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        del run["ledger"]
        case("inbound ledger range missing", evaluate(run, folder)["inbound"]["blockers"][0]["code"] == "LEDGER_MISSING")
        run["ledger"] = "2026-01-01"
        case("inbound ledger range of the wrong type", evaluate(run, folder)["inbound"]["status"] == "blocked")
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        del run["files"]["receipts"]
        case("inbound not run", evaluate(run, folder)["inbound"]["status"] == "not_run")
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        run["files"]["planned_shipments"] = [_write(folder, "planned3.csv", list(REQUIRED["planned_shipments"]),
                                                    [["FBA7", "2026-10-01"]])]
        r = evaluate(run, folder)["inbound"]
        case("inbound a planned shipment that was not read blocks", r["status"] == "blocked"
             and r["blockers"][0]["code"] == "SHIPMENTS_NOT_READ" and r["shipments_not_read"] == ["FBA7"], str(r))
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        run["files"]["reimbursements_losses"][0]["rows"] = EXPORT_LIMIT
        case("inbound export cut off", evaluate(run, folder)["inbound"]["blockers"][0]["code"] == "EXPORT_CUT_OFF")
        run["files"]["reimbursements_losses"][0]["rows"] = 7
        case("inbound row count differs", evaluate(run, folder)["inbound"]["blockers"][0]["code"] == "ROW_COUNT_DIFFERS")
        run["files"]["reimbursements_losses"] = ["reimb.csv"]
        case("inbound file entry without rows", evaluate(run, folder)["inbound"]["blockers"][0]["code"] == "FILE_ENTRY_INVALID")
        with open(os.path.join(folder, "cut.csv"), "w") as handle:
            handle.write(",".join(REIMB_HEADER) + "\n2026-10-01,R1,C1,,Lost_Inbound,A,XA\n")
        run["files"]["reimbursements_losses"] = [{"file": "cut.csv", "rows": 1}]
        r = evaluate(run, folder)["inbound"]
        case("inbound a record cut off in the middle blocks", r["status"] == "blocked"
             and r["blockers"][0]["code"] == "RECORD_INCOMPLETE", str(r))
        open(os.path.join(folder, "empty.csv"), "w").close()
        run["files"]["reimbursements_losses"] = [{"file": "empty.csv", "rows": 0}]
        r = evaluate(run, folder)
        case("inbound an empty export is a completed read", r["inbound"]["status"] == "ok"
             and r["skus_without_value"] == ["A"], str(r["inbound"]))
        r = inbound([closed], lines, receipts, worth + [lost("10/01/2026", "R1", "C1", A, 10)])
        case("inbound a date that cannot be read blocks", r["blockers"][0]["code"] == "DATE_NOT_READABLE", str(r))

        # 11. values and order
        run = _inbound_run(folder, [closed], lines, receipts, [])
        r = evaluate(run, folder)
        case("inbound no value", r["inbound"]["to_claim"][0]["estimated_value"] == {}
             and r["skus_without_value"] == ["A"] and r["cost_export_filter_values"] == ["A"], str(r["inbound"]))
        run["files"]["costs"] = [_write(folder, "costs.csv", list(REQUIRED["costs"]),
                                        [["A", "2026-01-01", 4, "USD"], ["A", "2026-11-01", 5, "USD"],
                                         ["A", "2027-01-01", 9, "USD"]])]
        r = evaluate(run, folder)
        case("inbound value from cost", r["inbound"]["to_claim"][0]["estimated_value"] == {"USD": 50.0}
             and not r["skus_without_value"], str(r["inbound"]))
        run["files"]["costs"] = [{"file": "empty.csv", "rows": 0}]
        r = evaluate(run, folder)
        case("a SKU without a cost is not asked for twice", r["skus_without_value"] == ["A"]
             and r["cost_export_filter_values"] == [] and "no unit cost in DataDoe" in summary(r, 3), str(r))
        dup = worth + [lost("2026-10-01", "R1", "C1", A, 5),
                       ["2026-10-01", "R1", "__EMPTY__", "__EMPTY__", "Lost_Inbound", "A", "XA", 5, 7.5, 37.5,
                        "USD", "__EMPTY__"]]
        case("inbound duplicate payment rows",
             inbound([closed], lines, receipts, dup)["to_claim"][0]["possibly_paid_units"] == 5)
        yen = [["2026-05-01", "R0", "", "", "Lost_Warehouse", "A", "XA", 1, 1000, 1000, "JPY", ""],
               ["2026-05-01", "R00", "", "", "Lost_Warehouse", "B", "XB", 1, 2, 2, "USD", ""]]
        r = inbound([["S1", "CLOSED", 10, 8, 1], ["S2", "CLOSED", 100, 50, 1]],
                    [["S1", "A", "XA", 10, 8, "CLOSED", "B0A"], ["S2", "B", "XB", 100, 50, "CLOSED", "B0B"]],
                    [["S1", "2026-09-01", "2026-09-01", 8], ["S2", "2026-09-01", "2026-09-01", 50]], yen)
        case("inbound the order never adds one currency to another",
             [(i["shipment_id"], i["estimated_value"]) for i in r["to_claim"]]
             == [("S2", {"USD": 100.0}), ("S1", {"JPY": 2000.0})], str(r))
        r = inbound([["S1", "CLOSED", 10, 9, 1], ["S2", "CLOSED", 100, 50, 1]],
                    [["S1", "A", "XA", 10, 9, "CLOSED", "B0A"], ["S2", "B", "XB", 100, 50, "CLOSED", "B0B"]],
                    [["S1", "2026-03-20", "2026-03-20", 9], ["S2", "2026-09-01", "2026-09-01", 50]], yen)
        case("inbound what closes first leads the list",
             [(i["shipment_id"], i["urgent"]) for i in r["to_claim"]] == [("S1", True), ("S2", False)]
             and r["totals"]["to_claim"]["urgent"] == 1, str(r))

        # 12. the worked example of SKILL.md
        ex_lines = [["FBA18AB12CD", "CABLE-10", "X1", 200, 170, "CLOSED", "B01"],
                    ["FBA18AB12CD", "CABLE-20", "X2", 120, 124, "CLOSED", "B02"],
                    ["FBA18AB12CD", "TAPE-R", "X3", 80, 80, "CLOSED", "B03"]]
        ex_pay = [["2026-07-01", "P0", "", "", "Lost_Warehouse", "CABLE-10", "X1", 1, 3.1, 3.1, "USD", ""],
                  ["2026-10-20", "P1", "C9", "", "Lost_Inbound", "CABLE-10", "X1", 4, 3.1, 12.4, "USD", ""]]
        item = inbound([["FBA18AB12CD", "CLOSED", 400, 374, 3, "2026-09-02", "2026-11-30"]], ex_lines,
                       [["FBA18AB12CD", "2026-09-14", "2026-09-19", 374]], ex_pay)["to_claim"][0]
        case("worked example", item["short_units"] == 30 and item["possibly_paid_units"] == 4
             and item["open_units"] == 26 and item["net_missing_units"] == 22
             and item["net_missing_units_at_most"] == 26 and item["cases_to_check"] == ["C9"]
             and item["estimated_value"] == {"USD": 68.2} and item["file_by"] == "2027-06-14"
             and item["file_by_if_delivered_on_the_plan_date"] == "2027-06-02"
             and item["deadline_counted_from"] == "first receive date", str(item))

        # 13. plan
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        p = plan(run, folder)
        case("plan", p["exports"]["refunds"] == {"from": "2026-08-02", "to": "2026-12-03"}
             and p["exports"]["returns"]["from"] == "2026-07-01"
             and p["exports"]["warehouse_events"]["from"] == "2026-09-04"
             and p["exports"]["account_lookup"]["from"] == "2025-12-03"
             and p["exports"]["shipments_by_plan_date"] == {"plan_created_at_from": "2025-12-03"}
             and p["shipment_id_chunks"] == []
             and p["shipment_line_chunks"] == [{"shipments": 1, "rows": 2, "filter_value": "FBA1"}], str(p))
        del run["files"]["shipments"]
        run["files"]["planned_shipments"] = [_write(folder, "planned2.csv", list(REQUIRED["planned_shipments"]),
                                                    [["FBA7", "2026-10-01"]])]
        p = plan(run, folder)
        case("plan asks for the shipments it has no row for", p["shipment_id_chunks"] == ["FBA1,FBA7"]
             and "shipment_line_chunks" not in p, str(p))
        del run["files"]["planned_shipments"]
        case("plan says what it needs before it lists ids",
             plan(run, folder)["shipment_id_chunks_need"] == ["planned_shipments"])
        p = plan(_inbound_run(folder, [closed, ["OLD", "CLOSED", 50, 40, 9], ["FULL", "CLOSED", 50, 45, 9],
                                       ["OPEN", "RECEIVING", 50, 10, 9]], lines,
                              receipts + [["OLD", "2026-09-01", "2026-09-01", 1],
                                          ["FULL", "2026-09-01", "2026-09-01", 50],
                                          ["OPEN", "2026-11-30", "2026-11-30", 10]], worth), folder)
        case("plan skips shipments that will not be judged",
             [c["filter_value"] for c in p["shipment_line_chunks"]] == ["FBA1"], str(p))
        p = plan({"today": "2026-12-03", "store": "CA", "files": {}}, folder)
        case("plan reads refunds for the widest window of the account",
             p["exports"]["refunds"]["from"] == "2026-08-02")

        # ---- warehouse
        wh_header = list(REQUIRED["warehouse_events"]) + ["child_asin"]

        def warehouse(events, found_rows, reimb, **extra):
            run = {"today": "2026-12-03", "store": "US",
                   "ledger": {"first_day": "2026-06-01", "last_day": "2026-12-02"},
                   "files": {"warehouse_events": [_write(folder, "wh.csv", wh_header, events)],
                             "found": [_write(folder, "found.csv", list(REQUIRED["found"]), found_rows)],
                             "reimbursements_losses": [_write(folder, "reimb_wh.csv", REIMB_HEADER,
                                                              _reimb(reimb))]}}
            run.update(extra)
            return evaluate(run, folder)["warehouse"]

        def loss(day, ref, quantity, reconciled=0, reason="M", disposition="SELLABLE", fnsku="XA", sku="A"):
            return [day, fnsku, sku, ref, -quantity, "FC1", disposition, reason, "US", reconciled,
                    quantity - reconciled, "B0" + sku]

        def paid_wh(day, rid, quantity):
            return [day, rid, "", "", "Lost_Warehouse", "A", "XA", quantity, 7.5, 7.5 * quantity, "USD", ""]

        old = loss("2026-10-20", "T1", 2)
        r = warehouse([old, loss("2026-11-25", "T2", 1, reason="E"), loss("2026-09-30", "T3", 1),
                       loss("2026-10-20", "T4", 1, disposition="CUSTOMER_DAMAGED", fnsku="XB", sku="B")], [], worth)
        case("warehouse tiers", [i["reference_id"] for i in r["check_now"]] == ["T1"]
             and r["check_now"][0]["file_by"] == "2026-12-19" and r["check_now"][0]["estimated_value"] == 15.0
             and [i["reference_id"] for i in r["wait"]] == ["T2"] and r["wait"][0]["check_from"] == "2026-12-25"
             and [i["reference_id"] for i in r["weak"]] == ["T4"]
             and r["counts"]["past_the_window"] == 1, str(r))
        r = warehouse([loss("2026-10-20", "T1", 2, reconciled=1)], [], worth + [paid_wh("2026-10-23", "R5", 1)])
        case("warehouse a payment Amazon already counted is not counted again", not r["weak"]
             and r["check_now"][0]["units"] == 1
             and r["check_now"][0]["units_amazon_already_reconciled"] == 1, str(r))
        r = warehouse([loss("2026-10-10", "T0", 1, reconciled=1), loss("2026-10-20", "T1", 1)], [],
                      worth + [paid_wh("2026-10-25", "R5", 1)])
        case("warehouse the payment of a reconciled loss does not cover another loss",
             [i["reference_id"] for i in r["check_now"]] == ["T1"] and not r["weak"]
             and r["counts"]["reconciled"] == 1, str(r))
        r = warehouse([old], [], worth + [paid_wh("2026-11-01", "R5", 2)])
        case("warehouse a later payment nothing accounts for is shown, not subtracted", not r["check_now"]
             and r["weak"][0]["units"] == 2 and "R5" in r["weak"][0]["why_weak"][0], str(r))
        r = warehouse([loss("2026-09-20", "T0", 1), loss("2026-10-20", "T1", 1)], [],
                      worth + [paid_wh("2026-10-25", "R5", 1)])
        case("warehouse the oldest open loss takes the payment, also past its window",
             [i["reference_id"] for i in r["check_now"]] == ["T1"] and not r["weak"]
             and r["counts"]["past_the_window"] == 1, str(r))
        blank = ["2026-10-20", "XA", "A", "T1", -2, "FC1", "SELLABLE", "M", "US", "", 1, "B0A"]
        r = warehouse([blank], [], worth + [paid_wh("2026-10-23", "R5", 1)])
        case("warehouse reconciled units are worked out when the column is empty",
             r["check_now"][0]["units"] == 1 and not r["weak"]
             and r["check_now"][0]["units_amazon_already_reconciled"] == 1, str(r))
        r = warehouse([["2026-10-20", "XA", "A", "T1", -3, "FC1", "SELLABLE", "M", "US", 1, 1, "B0A"]], [], worth)
        case("warehouse quantities that do not add up are reported", r["check_now"][0]["units"] == 1
             and r["check_now"][0]["units_amazon_already_reconciled"] == 2
             and r["counts"]["reconciled_quantity_differs"] == 1
             and r["notes"][-1]["code"] == "RECONCILED_QUANTITY_DIFFERS", str(r))
        r = warehouse([["2026-10-20", "XA", "A", "T1", -2, "FC1", "SELLABLE", "M", "US", -1, -1, "B0A"]], [], worth)
        case("warehouse quantities written as negative numbers are read by their size",
             r["check_now"][0]["units"] == 1 and "reconciled_quantity_differs" not in r["counts"], str(r))
        r = warehouse([["2026-10-20", "XA", "A", "T1", -2, "FC1", "SELLABLE", "M", "US", "", "", "B0A"]], [], worth)
        case("warehouse a loss without its reconciliation quantities is not judged", not r["check_now"]
             and r["counts"]["without_reconciliation_quantities"] == 1
             and r["notes"][-1]["code"] == "LOSSES_WITHOUT_RECONCILIATION_QUANTITIES", str(r))
        damaged_paid = ["2026-10-25", "R6", "", "", "Damaged_Warehouse", "A", "XA", 1, 7.5, 7.5, "USD", ""]
        r = warehouse([loss("2026-10-10", "T0", 1, reconciled=1, reason="6"), loss("2026-10-20", "T1", 1, reason="E")],
                      [], worth + [damaged_paid])
        case("warehouse a loss Amazon does not pay for leaves the payment to the one it does",
             not r["check_now"] and [i["reference_id"] for i in r["weak"]] == ["T1"]
             and "R6" in r["weak"][0]["why_weak"][0], str(r))
        r = warehouse([loss("2026-10-20", "T8", 50)], [], worth + [paid_wh("2026-10-21", "R5", 1)])
        case("warehouse one unit paid covers one unit", r["check_now"][0]["units"] == 49
             and r["weak"][0]["units"] == 1 and r["totals"]["weak_units"] == 1, str(r))
        r = warehouse([old], [["2026-11-05", "XA", 1]], worth)
        case("warehouse a found unit covers one unit", r["check_now"][0]["units"] == 1
             and "found" in r["weak"][0]["why_weak"][0], str(r))
        r = warehouse([old], [["2026-10-01", "XA", 1]], worth)
        case("warehouse found earlier does not count", r["check_now"][0]["units"] == 2)
        r = warehouse([loss("2026-10-20", "T7", 1, reason="5", disposition="WAREHOUSE_DAMAGED")], [], worth)
        case("warehouse stock Amazon damaged and then lost is strong",
             len(r["check_now"]) == 1 and not r["weak"], str(r))
        r = warehouse([loss("2026-10-04", "T6", 1)], [], worth)
        case("warehouse last day of the window", r["check_now"][0]["days_left"] == 0 and r["check_now"][0]["urgent"])
        positive = ["2026-10-20", "XA", "A", "", 1, "FC1", "WAREHOUSE_DAMAGED", "E", "US", 0, 1, "B0A"]
        r = warehouse([loss("2026-10-20", "", 2), loss("2026-10-20", "", 3), positive], [], worth)
        case("warehouse two losses on one reference are two losses",
             r["totals"]["check_now"]["units"] == 5 and r["counts"]["not_a_loss"] == 1, str(r))

        # ---- customer returns
        def returns(refund_rows, returned_rows, reimb, other_returns=True, **extra):
            # every marketplace with a refund also has a return of some other order, as an
            # account that was read in full does; other_returns=False leaves them out
            if other_returns:
                returned_rows = returned_rows + [["RET-" + country, "Z", "B-Z", country, 1, "2026-09-10"]
                                                 for country in sorted({row[4] for row in refund_rows})]
            run = {"today": "2026-12-03", "store": "US", "returns_history": {"first_day": "2025-01-01"},
                   "marketplaces": {"same_account": ["US", "CA"], "not_verified": []},
                   "files": {"refunds": [_write(folder, "refunds.csv", list(REQUIRED["refunds"]), refund_rows)],
                             "returns": [_write(folder, "returns.csv", list(REQUIRED["returns"]), returned_rows)],
                             "reimbursements_customer_returns": [_write(folder, "reimb_cr.csv", REIMB_HEADER,
                                                                        _reimb(reimb))]}}
            run.update(extra)
            return evaluate(run, folder)["customer_returns"]

        def refund(order, day, amount=-20, sku="A", currency="USD", country="US", asin=None,
                   released=None):
            return [order, sku, asin or "B-" + sku, currency, country, day, released or day, amount]

        def came_back(order, sku="A", asin=None, day="2026-09-10", country="US"):
            return [order, sku, asin or "B-" + sku, country, 1, day]

        def paid_cr(day, rid, order, sku="A", quantity=1, amount=15, asin=None):
            row = [day, rid, "", order, "CustomerReturn", sku, "X" + sku, quantity, amount,
                   amount * quantity, "USD", "", quantity, 0]
            return row + [asin or "B-" + sku]

        refunds = [refund("O1", "2026-09-01"),                                   # open
                   refund("O2", "2026-09-01"),                                   # returned
                   refund("O3", "2026-09-01"),                                   # reimbursed
                   refund("O4", "2026-10-20"),                                   # too early
                   refund("O5", "2026-07-01"),                                   # past the window
                   refund("O6", "2026-09-01", amount=0),                         # no item amount
                   refund("O7", "2026-08-10", amount=-30, currency="CAD", country="CA"),  # Canada: day 105 passed
                   refund("O8", "2026-09-01")]                                   # reimbursed, then taken back
        returned = [came_back("O2")]
        reimb = [paid_cr("2026-10-10", "P3", "O3"), paid_cr("2026-10-10", "P8", "O8"),
                 ["2026-10-25", "P9", "", "", "Reimbursement_Reversal", "A", "XA", -1, 15, -15, "USD", "P8", -1, 0]]
        r = returns(refunds, returned, reimb)
        case("returns classification", [i["order_id"] for i in r["to_check"]] == ["O1", "O8"]
             and r["to_check"][0]["file_by"] == "2026-12-30" and r["to_check"][0]["claim_from"] == "2026-10-31"
             and r["counts"]["returned"] == 1 and r["counts"]["reimbursed"] == 1
             and r["counts"]["too_early_to_claim"] == 1 and r["counts"]["past_the_window"] == 2
             and r["counts"]["no_item_amount_refunded"] == 1
             and r["totals"]["to_check"] == {"orders": 2, "order_lines": 2, "refunds": 2,
                                             "refunded": {"USD": 40.0}, "urgent": 0}, str(r))
        # one return or payment settles the line it belongs to, not the whole order
        ab = [refund("O1", "2026-09-01"), refund("O1", "2026-09-01", amount=-500, sku="B")]
        r = returns(ab, [came_back("O1")], [])
        case("returns a return of one SKU does not hide the refund of another",
             [i["sku"] for i in r["to_check"]] == ["B"] and r["counts"]["returned"] == 1 and not r["to_verify"], str(r))
        r = returns(ab, [], [paid_cr("2026-10-10", "P1", "O1")])
        case("returns a payment for one SKU does not hide another", [i["sku"] for i in r["to_check"]] == ["B"]
             and r["totals"]["to_check"]["orders"] == 1, str(r))
        r = returns(ab, [], [paid_cr("2026-10-10", "P1", "O1", amount=0)])
        case("returns a reimbursement of zero is for its own SKU only",
             [i["sku"] for i in r["reimbursed_with_nothing_paid"]] == ["A"]
             and [i["sku"] for i in r["to_check"]] == ["B"]
             and r["totals"]["reimbursed_with_nothing_paid"]["refunded"] == {"USD": 20.0}, str(r))
        r = returns(ab, [["O1", "A", "B-A", "US", 2, "2026-09-10"]], [])
        case("returns more returned units of one SKU say nothing about another SKU",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"], str(r))
        r = returns(ab, [], [paid_cr("2026-10-10", "P1", "O1", quantity=2)])
        case("returns more paid units of one SKU say nothing about another SKU",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"], str(r))
        r = returns(ab, [came_back("O1")], [paid_cr("2026-10-10", "P1", "O1")])
        case("returns a SKU that was returned and also paid leaves the other SKU to check",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"], str(r))
        r = returns([refund("O1", "2026-07-01"), refund("O1", "2026-09-01", amount=-500, sku="B")],
                    [came_back("O1")], [])
        case("returns the return of a line past its window is not another line's",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"]
             and r["counts"]["returned"] == 1, str(r))
        r = returns([refund("O1", "2026-09-01", amount=0), refund("O1", "2026-09-01", amount=-500, sku="B")],
                    [came_back("O1")], [])
        case("returns the return of a line with no item amount is not another line's",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"], str(r))
        r = returns([refund("O1", "2026-09-01"), ["O2", "A", "B-A", "USD", "US", "", "2026-09-03", -20],
                     ["O3", "A", "B-A", "USD", "US", "__EMPTY__", "2026-09-03", -20]], [], [])
        case("returns a refund row without a posting date is counted, not dropped",
             [i["order_id"] for i in r["to_check"]] == ["O1"]
             and r["counts"]["refund_rows_without_order_amount_or_date"] == 2
             and [n["code"] for n in r["notes"]] == ["REFUND_ROWS_NOT_READABLE"], str(r))
        # every refund has the window of the day it was posted
        r = returns([refund("O1", "2026-09-01"), refund("O1", "2026-11-25", amount=-80)], [], [])
        case("returns a later refund of the same line waits for its own window",
             [(i["refunded"], i["refund_date"], i["claim_from"], i["file_by"]) for i in r["to_check"]]
             == [(20.0, "2026-09-01", "2026-10-31", "2026-12-30")]
             and r["counts"]["too_early_to_claim"] == 1
             and r["totals"]["to_check"] == {"orders": 1, "order_lines": 1, "refunds": 1,
                                             "refunded": {"USD": 20.0}, "urgent": 0}, str(r))
        r = returns([refund("O1", "2026-07-01"), refund("O1", "2026-09-01", amount=-80),
                     refund("O1", "2026-09-20", amount=-5)], [], [])
        case("returns each refund of a line is listed with its own dates",
             [(i["refunded"], i["file_by"]) for i in r["to_check"]]
             == [(80.0, "2026-12-30"), (5.0, "2027-01-18")]
             and r["counts"]["past_the_window"] == 1 and r["totals"]["to_check"]["order_lines"] == 1
             and r["totals"]["to_check"]["refunds"] == 2, str(r))
        r = returns([refund("O1", "2026-09-01", amount=-50), refund("O1", "2026-09-05", amount=10)], [], [])
        case("returns money taken back from the customer comes off the refund before it",
             [(i["refunded"], i["refund_date"]) for i in r["to_check"]] == [(40.0, "2026-09-01")], str(r))
        r = returns([refund("O1", "2026-09-01", released="2026-09-08")], [], [])
        case("returns the window runs from the posting day, not the release day",
             r["to_check"][0]["claim_from"] == "2026-10-31" and r["to_check"][0]["file_by"] == "2026-12-30", str(r))
        r = returns([refund("O1", "2026-09-01", released="2026-09-02"),
                     refund("O1", "2026-09-01", released="2026-09-09")], [], [])
        case("returns two refunds posted on one day and released on two are both counted",
             r["to_check"][0]["refunded"] == 40.0 and len(r["to_check"]) == 1, str(r))
        r = returns([refund("O1", "2026-09-01"), refund("O1", "2026-09-01")], [], [])
        case("returns the same refund row read twice counts once", r["to_check"][0]["refunded"] == 20.0, str(r))
        two_days = [refund("O1", "2026-09-01"), refund("O1", "2026-09-20", amount=-80)]
        r = returns(two_days, [came_back("O1")], [])
        case("returns one returned unit does not settle two refunds of a line: both to verify",
             not r["to_check"] and [i["refunded"] for i in r["to_verify"]] == [80.0, 20.0]
             and r["to_verify"][0]["also_on_this_order"]
             == ["2 refunds of this line; for its SKU the order has 1 returned unit(s)"]
             and "returned" not in r["counts"], str(r))
        r = returns(two_days, [["O1", "A", "B-A", "US", 2, "2026-09-10"]], [])
        case("returns two returned units settle two refunds of a line", not r["to_check"]
             and not r["to_verify"] and r["counts"] == {"returned": 1}, str(r))
        r = returns(two_days, [came_back("O1")], [paid_cr("2026-10-10", "P1", "O1")])
        case("returns a returned unit and a paid unit settle two refunds of a line",
             not r["to_check"] and not r["to_verify"] and r["counts"] == {"returned": 1}, str(r))
        r = returns(two_days, [], [paid_cr("2026-10-10", "P1", "O1", amount=0)])
        case("returns one ruling of 0.00 and two refunds of a line: to verify",
             [i["refunded"] for i in r["to_verify"]] == [80.0, 20.0]
             and not r["reimbursed_with_nothing_paid"], str(r))
        r = returns([refund("O1", "2026-07-01"), refund("O1", "2026-09-01", amount=-80)], [came_back("O1")], [])
        case("returns a return that may be for a refund past its window: the open one is to verify",
             [i["refunded"] for i in r["to_verify"]] == [80.0] and r["counts"]["past_the_window"] == 1, str(r))
        # two refund lines of one ASIN: what SKU A has beyond its own line is not SKU B's
        twin = [refund("O1", "2026-09-01", asin="B0P"), refund("O1", "2026-09-01", amount=-500, sku="B", asin="B0P")]
        r = returns(twin, [["O1", "A", "B0P", "US", 2, "2026-09-10"]], [])
        case("returns a second returned unit of SKU A does not settle SKU B of the same ASIN",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"]
             and r["counts"]["returned"] == 1, str(r))
        r = returns(twin, [], [paid_cr("2026-10-10", "P1", "O1", quantity=2, asin="B0P")])
        case("returns a second paid unit of SKU A does not settle SKU B of the same ASIN",
             [i["sku"] for i in r["to_check"]] == ["B"] and not r["to_verify"], str(r))
        r = returns(twin, [came_back("O1", sku="X", asin="B0P")], [])
        case("returns one return under a third SKU of the ASIN, two open lines: both to verify",
             not r["to_check"] and [i["sku"] for i in r["to_verify"]] == ["B", "A"]
             and r["to_verify"][0]["also_on_this_order"]
             == ["a return of SKU X, another SKU of the same ASIN"], str(r))
        r = returns(twin, [["O1", "X", "B0P", "US", 2, "2026-09-10"]], [])
        case("returns two units under a third SKU of the ASIN settle both lines",
             not r["to_check"] and not r["to_verify"]
             and r["counts"]["returned_under_another_sku_of_the_asin"] == 2, str(r))
        # the same product under another SKU: the ASIN ties them
        r = returns([refund("O1", "2026-09-01", sku="Tape_Red", asin="B0TAPE")], [],
                    [paid_cr("2026-10-10", "P1", "O1", sku="Tape Red", asin="B0TAPE")])
        case("returns a payment under another SKU of the same ASIN counts", not r["to_check"]
             and not r["to_verify"] and r["counts"]["reimbursed"] == 1, str(r))
        r = returns([refund("O1", "2026-09-01", sku="Tape_Red", asin="B0TAPE")],
                    [came_back("O1", sku="Tape Red", asin="B0TAPE")], [])
        case("returns a return under another SKU of the same ASIN counts", not r["to_check"]
             and r["counts"]["returned_under_another_sku_of_the_asin"] == 1, str(r))
        # anything else on the order is shown next to the line, not matched to it
        r = returns([refund("O1", "2026-09-01")], [came_back("O1", sku="X", asin="B0X")], [])
        case("returns an unrelated return on the order is flagged, not matched", not r["to_check"]
             and r["to_verify"][0]["also_on_this_order"] == ["a return of SKU X"], str(r))
        r = returns([refund("O1", "2026-09-01", amount=-500, sku="B"), refund("O1", "2026-09-01", sku="C")], [],
                    [paid_cr("2026-10-10", "P1", "O1", sku="X", asin="B0X")])
        case("returns an unrelated payment leaves every line visible",
             [i["sku"] for i in r["to_verify"]] == ["B", "C"] and not r["to_check"]
             and r["totals"]["to_verify"]["refunded"] == {"USD": 520.0}, str(r))
        inventory = reimb + [["2026-10-10", "P1", "", "O1", "CustomerReturn", "A", "XA", 1, 0, 0, "USD", "", 0, 1]]
        r = returns(refunds, returned, inventory)
        case("returns a unit given back as inventory is a payment",
             [i["order_id"] for i in r["to_check"]] == ["O8"] and r["counts"]["reimbursed"] == 2, str(r))
        again = reimb + [paid_cr("2026-10-10", "P1", "O1"),
                         ["2026-11-01", "P2", "", "", "Reimbursement_Reversal", "A", "XA", 0, 15, -15, "USD", "P1", -1, 1]]
        r = returns(refunds, returned, again)
        case("returns cash back and the unit returned to inventory is made good",
             [i["order_id"] for i in r["to_check"]] == ["O8"] and r["counts"]["reimbursed"] == 2, str(r))
        r = returns(refunds, returned, reimb, returns_history={"first_day": "2026-09-15"})
        case("returns history too short", not r["to_check"] and r["counts"]["returns_history_too_short"] == 2, str(r))
        r = returns(refunds, returned, reimb, returns_history=None)
        case("returns history missing blocks", r["status"] == "blocked")
        # the marketplaces of the account
        r = returns(refunds, returned, reimb, marketplaces=None)
        case("returns need the marketplaces of the account", r["status"] == "blocked"
             and r["blockers"][0]["code"] == "MARKETPLACES_MISSING", str(r))
        r = returns(refunds, returned, reimb, marketplaces={"same_account": ["US"], "not_verified": []})
        case("returns refunds of a marketplace that is not the account block",
             r["blockers"][0]["code"] == "REFUNDS_FROM_ANOTHER_ACCOUNT", str(r))
        r = returns(refunds, returned, reimb, marketplaces={"same_account": ["US", "CA"], "not_verified": ["MX"]})
        case("returns marketplaces of two regions block",
             returns(refunds, returned, reimb, marketplaces={"same_account": ["US", "CA", "GB"],
                                                             "not_verified": []})
             ["blockers"][0]["code"] == "MARKETPLACES_IN_ANOTHER_REGION")
        case("returns a marketplace that could not be verified is reported",
             r["marketplaces_not_verified"] == ["MX"]
             and [n["code"] for n in r["notes"]] == ["MARKETPLACES_NOT_VERIFIED"], str(r))
        uk = {"same_account": ["GB"], "not_verified": []}
        r = returns([refund("O1", "2026-10-01", currency="GBP", country="GB")], [], [], store="UK", marketplaces=uk)
        case("returns UK window", r["to_check"][0]["claim_from"] == "2026-11-15"
             and r["to_check"][0]["file_by"] == "2027-01-14", str(r))
        r = returns([refund("O1", "2026-08-10")], [], [], store="CA")
        case("returns use the window of the refund's marketplace", r["to_check"][0]["file_by"] == "2026-12-08"
             and r["to_check"][0]["urgent"], str(r))
        r = returns([refund("O1", "2026-09-20", currency="EUR", country="FR")], [], [], store="DE",
                    marketplaces={"same_account": ["DE", "FR"], "not_verified": []})
        case("returns unknown store is cautious", r["to_check"][0]["claim_from"] == "2026-11-19"
             and r["notes"][0]["code"] == "POLICY_NOT_CONFIRMED", str(r))
        run = {"today": "2026-12-03", "store": "US", "returns_history": {"first_day": "2025-01-01"},
               "marketplaces": {"same_account": ["US"], "not_verified": []},
               "files": {"refunds": [_write(folder, "refunds.csv", list(REQUIRED["refunds"]),
                                            [refund("O1", "2026-09-01")])] * 2,
                         "returns": [_write(folder, "returns.csv", list(REQUIRED["returns"]), [])],
                         "reimbursements_customer_returns": [_write(folder, "reimb_cr.csv", REIMB_HEADER, [])]}}
        case("returns a refund file listed twice counts once",
             evaluate(run, folder)["customer_returns"]["to_check"][0]["refunded"] == 20.0)
        r = returns([refund("O1", "09/01/2026")], [], [])
        case("returns a refund date that cannot be read blocks",
             r["blockers"][0]["code"] == "DATE_NOT_READABLE", str(r))

        # several marketplaces of one account: a return comes only with the seller id of
        # its marketplace, so a marketplace with no return in the files was not read
        ca_open = refund("O9", "2026-09-10", amount=-30, currency="CAD", country="CA")
        both = [refund("O1", "2026-09-01"), ca_open]
        r = returns(both, [came_back("O2")], [], other_returns=False)
        case("returns a marketplace with no return in the files is not judged",
             [i["order_id"] for i in r["to_check"]] == ["O1"]
             and r["counts"]["returns_of_the_marketplace_not_read"] == 1
             and r["marketplaces_without_returns"] == ["CA"]
             and [n["code"] for n in r["notes"]] == ["RETURNS_NOT_READ_FOR_MARKETPLACE"]
             and r["totals"]["to_check"]["refunded"] == {"USD": 20.0}, str(r))
        r = returns(both, [came_back("O2"), came_back("X1", country="CA")], [], other_returns=False)
        case("returns a marketplace with a return of another order is judged",
             sorted(i["order_id"] for i in r["to_check"]) == ["O1", "O9"]
             and r["marketplaces_without_returns"] == [] and not r["notes"], str(r))
        ca_second = refund("O10", "2026-09-10", amount=-30, currency="CAD", country="CA")
        r = returns(both + [ca_second], [came_back("O2"), came_back("O9", country="")], [],
                    other_returns=False)
        case("returns a return without a marketplace settles its order and its marketplace is judged",
             sorted(i["order_id"] for i in r["to_check"]) == ["O1", "O10"]
             and r["counts"]["returned"] == 1 and r["marketplaces_without_returns"] == [], str(r))
        case("returns a marketplace seen only through a return without a marketplace gets a note",
             r["marketplaces_to_confirm"] == ["CA"]
             and [n["code"] for n in r["notes"]] == ["RETURNS_OF_MARKETPLACE_NOT_CONFIRMED"], str(r))
        r = returns(both + [ca_second], [came_back("O2"), came_back("O9", country=""),
                                         came_back("X1", country="CA")], [], other_returns=False)
        case("returns no note when a return row carries the marketplace",
             r["marketplaces_to_confirm"] == [] and not r["notes"]
             and sorted(i["order_id"] for i in r["to_check"]) == ["O1", "O10"], str(r))
        r = returns([refund("O1", "2026-09-01"), refund("O2", "2026-09-02")],
                    [came_back("O2", country="")], [], other_returns=False,
                    marketplaces={"same_account": ["US"], "not_verified": []})
        case("returns no note with one marketplace in the run",
             r["marketplaces_to_confirm"] == [] and not r["notes"]
             and [i["order_id"] for i in r["to_check"]] == ["O1"], str(r))
        r = returns(both, [came_back("X1", country="CA")], [], other_returns=False)
        case("returns the store itself is not judged without its returns",
             [i["order_id"] for i in r["to_check"]] == ["O9"]
             and r["marketplaces_without_returns"] == ["US"], str(r))
        r = returns([refund("O1", "2026-09-01")], [], [], other_returns=False,
                    marketplaces={"same_account": ["US"], "not_verified": []})
        case("returns one marketplace with no return at all is judged",
             [i["order_id"] for i in r["to_check"]] == ["O1"]
             and r["marketplaces_without_returns"] == [] and not r["notes"], str(r))
        r = returns([refund("O1", "2026-10-01", currency="GBP", country="GB"),
                     refund("O2", "2026-10-01", currency="EUR", country="DE")],
                    [came_back("X1", country="GB")], [], other_returns=False, store="UK",
                    marketplaces={"same_account": ["UK", "DE"], "not_verified": []})
        case("returns rows of GB are the returns of the UK store",
             [i["order_id"] for i in r["to_check"]] == ["O1"]
             and r["marketplaces_without_returns"] == ["DE"], str(r))
        one_unit = _write(folder, "returns.csv", list(REQUIRED["returns"]), [came_back("O1")])
        run = {"today": "2026-12-03", "store": "US", "returns_history": {"first_day": "2025-01-01"},
               "marketplaces": {"same_account": ["US"], "not_verified": []},
               "files": {"refunds": [_write(folder, "refunds.csv", list(REQUIRED["refunds"]),
                                            [refund("O1", "2026-09-01"), refund("O1", "2026-09-05")])],
                         "returns": [one_unit, one_unit],
                         "reimbursements_customer_returns": [_write(folder, "reimb_cr.csv", REIMB_HEADER, [])]}}
        r = evaluate(run, folder)["customer_returns"]
        case("returns a return row read twice is one returned unit",
             not r["to_check"] and len(r["to_verify"]) == 2 and "returned" not in r["counts"], str(r))

        # ---- removals
        def removals(rows, **extra):
            run = {"today": "2026-12-03", "store": "US",
                   "files": {"removal_shipments": [_write(folder, "removals.csv",
                                                          list(REQUIRED["removal_shipments"]), rows)]}}
            run.update(extra)
            return evaluate(run, folder)["removals"]

        def parcel(order, requested, shipped, quantity, tracking, kind="Return", number=0):
            return [order, "A", "XA", "Sellable", requested, shipped, number, quantity, "UPS", tracking, kind]

        rows = [parcel("RO1", "2026-10-05", "2026-10-10", 2, "1Z1"),
                parcel("RO1", "2026-10-05", "2026-10-10", 3, "1Z1", number=1),
                parcel("RO1", "2026-10-05", "2026-10-10", 3, "1Z1", number=1),        # identical row
                parcel("RO2", "2026-11-20", "2026-11-25", 1, "1Z2"),                  # too early
                parcel("RO3", "2026-08-25", "2026-09-01", 1, "1Z3"),                  # past
                parcel("RO4", "2026-10-05", "2026-10-10", 9, "X", kind="Liquidations")]
        r = removals(rows)
        item = r["to_confirm"][0]
        case("removals", len(r["to_confirm"]) == 1 and item["units"] == 5
             and item["claim_not_before"] == "2026-10-25" and item["file_by_at_the_latest"] == "2026-12-24"
             and item["file_by_at_the_earliest"] == "2026-12-19" and item["window_is_estimated"] is True
             and item["may_already_be_closed"] is False and item["urgent"] is True
             and item["days_left_at_least"] == 16 and item["days_left_at_most"] == 21
             and r["counts"]["too_early_to_claim"] == 1 and r["counts"]["past_the_window"] == 1
             and r["counts"]["not_sent_to_the_seller"] == 1, str(r))
        case("removals say what they cannot know", [n["code"] for n in r["notes"]]
             == ["REMOVAL_WINDOW_ESTIMATED", "REMOVAL_REIMBURSEMENTS_NOT_CHECKED"])
        item = removals([parcel("RO5", "2026-11-10", "2026-11-15", 1, "1Z5")])["to_confirm"][0]
        case("removals bounds for a parcel requested on 10 and shipped on 15 November",
             item["claim_not_before"] == "2026-11-30" and item["file_by_at_the_latest"] == "2027-01-29"
             and item["file_by_at_the_earliest"] == "2027-01-24" and item["urgent"] is False
             and item["days_left_at_least"] == 52, str(item))
        item = removals([parcel("RO6", "2026-09-10", "2026-10-10", 1, "1Z6")])["to_confirm"][0]
        case("removals a parcel whose window may have closed says so",
             item["file_by_at_the_earliest"] == "2026-11-24" and item["may_already_be_closed"] is True
             and item["urgent"] is True and item["file_by_at_the_latest"] == "2026-12-24", str(item))
        r = removals([parcel("RO8", "2026-09-01", "2026-11-10", 1, "1Z8")])
        item = r["to_confirm"][0]
        case("removals a request day long before shipping says nothing about the window",
             item["claim_not_before"] == "2026-11-25" and item["file_by_at_the_earliest"] is None
             and item["may_already_be_closed"] is False and item["urgent"] is False
             and item["file_by_at_the_latest"] == "2027-01-24"
             and r["counts"]["request_day_says_nothing"] == 1, str(item))
        row = parcel("RO7", "", "2026-10-25", 1, "1Z7")
        item = removals([row])["to_confirm"][0]
        case("removals without a request date only the latest day is known",
             item["file_by_at_the_earliest"] is None and item["days_left_at_least"] is None
             and item["file_by_at_the_latest"] == "2027-01-08" and item["urgent"] is False, str(item))
        r = removals([parcel("RO5", "2026-11-10", "2026-11-15", 1, "1Z5"), row,
                      parcel("RO6", "2026-09-10", "2026-10-10", 1, "1Z6")])
        case("removals are ordered by the earliest day the window can close",
             [i["removal_order_id"] for i in r["to_confirm"]] == ["RO6", "RO7", "RO5"], str(r))
        case("removals UK 74 days", removals(rows, store="UK")["to_confirm"][0]["file_by_at_the_latest"] == "2026-12-23")
        r = removals([parcel("RO1", "2026-09-20", "2026-09-25", 5, ""), parcel("RO1", "2026-09-20", "2026-11-10", 7, "")])
        case("removals parcels without a tracking number are told apart by day",
             [(i["shipped_on"], i["units"]) for i in r["to_confirm"]] == [("2026-09-25", 5), ("2026-11-10", 7)], str(r))

        # ---- the whole run, the summary, the run file
        run = _inbound_run(folder, [closed], lines, receipts, worth)
        result = evaluate(run, folder)
        case("other checks not run", all(result[c]["status"] == "not_run" for c in CHECKS[1:]))
        text = summary(result, 5)
        case("summary", "FBA1" in text and "not_run" in text and "read from Amazon's policy pages" in text)
        case("the currencies in the files are reported",
             result["seen_in_the_files"]["reimbursement_currencies"] == {"USD": 2} and "Seen in the files" in text)
        case("summary says when the windows are not confirmed",
             "NOT CONFIRMED" in summary(evaluate(dict(run, store="MX"), folder), 5))
        full = dict(run, returns_history={"first_day": "2025-01-01"},
                    marketplaces={"same_account": ["US"], "not_verified": []})
        full["files"] = dict(run["files"],
                             refunds=[_write(folder, "refunds.csv", list(REQUIRED["refunds"]), [refund("O1", "2026-09-01")])],
                             returns=[_write(folder, "returns.csv", list(REQUIRED["returns"]), [])],
                             reimbursements_customer_returns=[_write(folder, "reimb_cr.csv", REIMB_HEADER, [])],
                             warehouse_events=[_write(folder, "wh.csv", wh_header, [old])],
                             found=[_write(folder, "found.csv", list(REQUIRED["found"]), [])],
                             removal_shipments=[_write(folder, "removals.csv", list(REQUIRED["removal_shipments"]), rows)])
        text = summary(evaluate(full, folder), 5)
        case("summary of all four checks", all(word in text for word in ("to claim: 1", "check now: 2", "to check: 1",
                                                                         "to confirm: 1", "at the latest")), text)
        raises("unknown file group",
               lambda: evaluate({"today": "2026-12-03", "store": "US", "files": {"nonsense": []}}, folder))
        raises("bad today", lambda: evaluate({"today": "3 Dec", "store": "US", "files": {}}, folder))
        path = os.path.join(folder, "run.json")
        with open(path, "w") as handle:
            json.dump(dict(run, today="2026-01-05"), handle)
        out = os.path.join(folder, "r.json")
        case("a run file from another day is refused",
             main(["evaluate", path], clock=dt.date(2026, 12, 3), quiet=True) == 2
             and main(["evaluate", path, "--replay", "--out", out], clock=dt.date(2026, 12, 3), quiet=True) == 0)
    print("selftest: %d cases passed" % len(cases))


def main(argv=None, clock=None, quiet=False):
    parser = argparse.ArgumentParser(description="FBA Reimbursement Finder calculator")
    parser.add_argument("command", nargs="?", choices=("plan", "evaluate"))
    parser.add_argument("run_file", nargs="?")
    parser.add_argument("--out", help="write the full result as JSON to this file")
    parser.add_argument("--top", type=int, default=15, help="rows per list in the summary")
    parser.add_argument("--replay", action="store_true",
                        help="accept a run file whose today is not the current date")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    say = (lambda *a, **k: None) if quiet else print
    if args.selftest:
        selftest()
        return 0
    if not args.command or not args.run_file:
        parser.error("give a command (plan or evaluate) and a run file, or --selftest")
    try:
        run = load_run(args.run_file)
        base_dir = os.path.dirname(os.path.abspath(args.run_file))
        today = parse_day(run.get("today"), "today")
        if not args.replay and abs((today - (clock or dt.date.today())).days) > 1:
            raise RunError("today in the run file is %s, not the current date. Deadlines are "
                           "counted from it: set it to the current date and read the data "
                           "again, or pass --replay to look at an old run." % today.isoformat())
        if args.command == "plan":
            say(json.dumps(plan(run, base_dir), indent=2))
            return 0
        result = evaluate(run, base_dir)
    except RunError as error:
        say("error: %s" % error, file=sys.stderr)
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
        say(summary(result, max(args.top, 0)))
    else:
        say(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
