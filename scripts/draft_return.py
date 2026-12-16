"""Draft a Sri Lanka individual income tax return, cage by cage, from a calculator facts file.

Runs scripts/calc_iit.py on the facts, places each figure in the cages of the official return and
its schedules (data/forms/<YYYY-YYYY>/field_map.json), fills the totals the form prints, and checks
that every cage the calculator reports matches and every printed formula holds. Writes draft.json
and draft.md to private/<YYYY-YYYY>/ by default and refuses any path git would track.

Exit 0: draft written. Exit 1: invalid input, no field map, or a refused output path.
Exit 2: the calculator needs an unconfirmed rule. Exit 3: the draft does not reconcile.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import calc_iit
import check_rules
import form_map

REPO_ROOT = Path(__file__).resolve().parents[1]
PRIVATE_DIR = REPO_ROOT / "private"
CENT = Decimal("0.01")
ZERO = Decimal(0)
INCOME_ROW_TYPE = {"interest": "Interest", "rent": "Rent", "investment_asset_gains": "Gain on realization of investment asset"}
SOURCE_LETTER = {"business": "B", "interest": "I", "rent": "I", "other": "O"}
FOREIGN_COLUMN = {"employment": "a", "business": "b", "interest": "c", "rent": "c", "other": "d"}
FINAL_TYPE = {"dividends": "Dividend", "lottery_winnings": "Lottery winnings", "interest": "Interest"}


class DraftError(Exception):
    exit_code = 1
    kind = "invalid_input"

    def as_dict(self) -> dict:
        return {"kind": self.kind, "message": str(self)}


class ReconciliationError(DraftError):
    exit_code = 3
    kind = "reconciliation_failed"

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("the draft does not reconcile: " + "; ".join(problems))

    def as_dict(self) -> dict:
        return {**super().as_dict(), "problems": self.problems}


class UnsafeOutput(DraftError):
    kind = "unsafe_output_path"


def D(text: str) -> Decimal:
    return Decimal(text)


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class Draft:
    def __init__(self, fields: dict[str, dict]):
        self.fields = fields
        self.values: dict[str, Decimal] = {}
        self.text: dict[str, str] = {}
        self.origin: dict[str, str] = {}
        self.unfilled: dict[str, str] = {}
        self.assumptions: list[str] = []

    def put(self, key: str, value: Decimal, origin: str) -> None:
        if form_map.field_for(key, self.fields) is None:
            raise DraftError(f"cage {key} is not in the field map")
        self.values[key] = cents(value)
        self.origin[key] = origin

    def put_text(self, key: str, value: str, origin: str) -> None:
        if form_map.field_for(key, self.fields) is None:
            raise DraftError(f"cage {key} is not in the field map")
        self.text[key] = value
        self.origin[key] = origin

    def leave(self, key: str, reason: str) -> None:
        self.unfilled.setdefault(key, reason)


def income_entries(raw: dict, result: dict) -> list[tuple[str, int, dict, dict]]:
    """(kind, index, facts item, calculator item) in the calculator's order."""
    entries = []
    for kind, items in raw.get("income", {}).items():
        for i, item in enumerate(items):
            entries.append((kind, i, item))
    return [(kind, i, item, calc) for (kind, i, item), calc in zip(entries, result["income"], strict=True)]


def fill(draft: Draft, raw: dict, result: dict) -> None:
    put, put_text, leave = draft.put, draft.put_text, draft.leave
    put_text("header.resident" if result["residency"] == "resident" else "header.non_resident", "✓", "facts residency")
    put_text("header.senior_citizen", "Yes" if result["senior_citizen"] else "No", "facts senior_citizen")
    leave("header.tin", "taxpayer detail: enter your TIN on the portal; the draft never holds it")

    entries = [e for e in income_entries(raw, result) if e[3]["in_scope"]]
    for kind, i, item, calc in income_entries(raw, result):
        if not calc["in_scope"]:
            draft.assumptions.append(f"income.{kind}[{i}] is outside the scope of tax for a non-resident and is left off the return.")

    # Schedule 1: employment and terminal benefits
    employment = [e for e in entries if e[0] == "employment"]
    typed = all("employment_type" in e[2] for e in employment)
    if len(employment) > 1 and not typed:
        draft.assumptions.append("Employment: the first employment listed is taken as the primary employment and the "
                                 "others as secondary; set employment_type on each item to change this.")

    def emp_type(pos: int, item: dict) -> str:
        return item.get("employment_type", "primary" if pos == 0 else "secondary")

    primary = [(e, n) for n, e in enumerate(employment) if emp_type(n, e[2]) == "primary"]
    secondary = [(e, n) for n, e in enumerate(employment) if emp_type(n, e[2]) == "secondary"]
    row = 1
    apit_primary, apit_secondary = [], []
    for group, letter, apit in ((primary, "A", apit_primary), (secondary, "B", apit_secondary)):
        if letter == "B":
            row = max(row, 4)
        for (kind, i, item, calc), _ in group:
            key = f".{row}"
            put_text(f"101{key}", letter, f"facts income.employment[{i}].employment_type")
            put_text(f"102{key}", item.get("label", f"employment {i + 1}"), f"facts income.employment[{i}].label")
            put(f"104{key}", D(calc["assessable"]), f"facts income.employment[{i}].amount")
            leave(f"103{key}", "taxpayer detail: employer's TIN from the T.10 certificate")
            if D(str(item.get("tax_withheld", 0))) > 0:
                apit.append((i, D(str(item["tax_withheld"]))))
            row += 1
    for cages, apit, what in ((("903A", "903B", "903C"), apit_primary, "primary"),
                              (("904A", "904B", "904C"), apit_secondary, "secondary")):
        for n, (i, amount) in enumerate(apit):
            cage = cages[min(n, 2)]
            if n >= 3:
                draft.assumptions.append(f"More than three {what} employers: APIT from income.employment[{i}] is added to Cage {cage}.")
            put(cage, draft.values.get(cage, ZERO) + amount, f"facts income.employment[{i}].tax_withheld")
    if apit_primary or apit_secondary:
        draft.assumptions.append("APIT: one cage per employer's T.10 certificate (903A-C primary, 904A-C secondary).")

    terminal = [e for e in entries if e[0] == "terminal_benefits"]
    for row, (kind, i, item, calc) in enumerate(terminal, start=1):
        put_text(f"106.{row}", "B" if item.get("employment_type") == "secondary" else "A", f"facts income.terminal_benefits[{i}]")
        put_text(f"107.{row}", item.get("label", f"terminal benefit {i + 1}"), f"facts income.terminal_benefits[{i}].label")
        put(f"109.{row}", D(calc["assessable"]), f"facts income.terminal_benefits[{i}].amount")
    if terminal:
        rate_cage = {Decimal("0"): "803a", Decimal("0.06"): "803b", Decimal("0.12"): "803c"}
        for band in result["tax"]["terminal_benefits"]["bands"]:
            base = rate_cage.get(D(band["rate"]))
            if base is None:
                raise DraftError(f"terminal benefit band at rate {band['rate']} has no cage in Schedule 8")
            put(f"{base}.1", draft.values.get(f"{base}.1", ZERO) + D(band["amount"]), "calculator tax.terminal_benefits.bands")
            put(f"{base}.3", draft.values.get(f"{base}.3", ZERO) + D(band["tax"]), "calculator tax.terminal_benefits.bands")
        leave("804.1", "the calculator taxes every terminal benefit at the concessionary rates; benefits outside Annexure 5 go in employment income")
        paid = D(result["credits"]["terminal_benefits_tax_deducted"])
        if paid > 0:
            put("905", paid, "calculator credits.terminal_benefits_tax_deducted")

    # Schedule 2: business income (sole proprietorship)
    business = [e for e in entries if e[0] == "business"]
    for row, (kind, i, item, calc) in enumerate(business, start=1):
        put_text(f"202.{row}", item.get("label", f"business {i + 1}"), f"facts income.business[{i}].label")
        put(f"203.{row}", D(calc["assessable"]), f"facts income.business[{i}].amount")
        leave(f"201.{row}", "taxpayer detail: activity code of the business")
    if business:
        draft.assumptions.append("Business income is declared as a sole proprietorship (Schedule 2 Part I A); a partner's "
                                 "or trust beneficiary's share goes in Parts B and C, which the facts do not carry.")
        leave("204A", "not in the facts: total business turnover")

    # Schedule 3: interest, rent, investment-asset gains
    investment = [e for e in entries if e[0] in ("interest", "rent", "investment_asset_gains")]
    for row, (kind, i, item, calc) in enumerate(investment, start=1):
        put_text(f"302.{row}", f"{INCOME_ROW_TYPE[kind]} – {item.get('label', f'{kind} {i + 1}')}", f"facts income.{kind}[{i}].label")
        put(f"303.{row}", D(calc["assessable"]), f"facts income.{kind}[{i}].amount")
        leave(f"301.{row}", "taxpayer detail: activity code")
    rent_relief = D(result["reliefs"]["deducted"]["rent_relief"])
    if rent_relief > 0:
        put("316", rent_relief, "calculator reliefs.deducted.rent_relief")
    gains = D(result["taxable_income"]["investment_asset_gains"])
    if gains > 0:
        put("806.1", gains, "calculator taxable_income.investment_asset_gains")
        put("806.3", D(result["tax"]["investment_asset_gains"]["tax"]), "calculator tax.investment_asset_gains.tax")
        paid = D(result["credits"]["investment_asset_gains_tax_paid"])
        if paid > 0:
            put("909", paid, "calculator credits.investment_asset_gains_tax_paid")

    # Schedule 8: tax on balance taxable income
    balance = result["tax"]["balance_taxable_income"]
    local, foreign_taxable = D(result["taxable_income"]["local"]), D(result["taxable_income"]["foreign_remitted"])
    if local > 0 or D(balance["local"]["tax"]) > 0:
        put("809A.1", local, "calculator taxable_income.local")
        put("809A.3", D(balance["local"]["tax"]), "calculator tax.balance_taxable_income.local.tax")
    if foreign_taxable > 0:
        put("809B.1", foreign_taxable, "calculator taxable_income.foreign_remitted")
        put("809B.3", D(balance["foreign_remitted"]["tax"]), "calculator tax.balance_taxable_income.foreign_remitted.tax")

    # Schedule 4: other income and foreign remittances
    other = [e for e in entries if e[0] == "other"]
    for row, (kind, i, item, calc) in enumerate(other, start=1):
        put_text(f"401.{row}", item.get("label", f"other income {i + 1}"), f"facts income.other[{i}].label")
        put(f"402.{row}", D(calc["assessable"]), f"facts income.other[{i}].amount")
    if other:
        leave("403A", "not in the facts: total other income turnover")
    foreign = [e for e in entries if e[2].get("source") == "foreign_remitted"]
    if foreign:
        for kind, i, item, calc in foreign:
            col = FOREIGN_COLUMN[kind]
            key = f"405.{col}"
            put(key, draft.values.get(key, ZERO) + D(calc["assessable"]), f"facts income.{kind}[{i}].amount")
        for col in "abcd":
            leave(f"404.{col}", "not in the facts: turnover or gross income before expenses")
        if all("remitted_amount" in e[2] for e in foreign):
            for kind, i, item, calc in foreign:
                key = f"406.{FOREIGN_COLUMN[kind]}"
                put(key, draft.values.get(key, ZERO) + calc_iit.money(item["remitted_amount"], "remitted_amount"),
                    f"facts income.{kind}[{i}].remitted_amount")
        else:
            for col in "abcde":
                leave(f"406.{col}", "not in the facts: amount remitted through a licensed bank (add remitted_amount to each foreign_remitted item)")
            leave("210A", "needs Cage 406.e (remitted amounts)")
        ftc = D(result["credits"]["foreign_tax_credit"]["total"])
        if ftc > 0:
            put("901", ftc, "calculator credits.foreign_tax_credit.total")

    # Exempt amounts
    exempt = [e for e in income_entries(raw, result) if e[0] == "exempt"]
    if exempt:
        if all("category" in e[2] for e in exempt):
            cage = {"business": "216", "investment": "317", "other": "407"}
            row = 1
            for kind, i, item, calc in exempt:
                amount = calc_iit.money(item["amount"], "exempt amount")
                if item["category"] == "employment":
                    put_text(f"112.{row}", item.get("label", "exempt"), f"facts income.exempt[{i}].label")
                    put(f"114.{row}", amount, f"facts income.exempt[{i}].amount")
                    row += 1
                else:
                    c = cage[item["category"]]
                    put(c, draft.values.get(c, ZERO) + amount, f"facts income.exempt[{i}].amount")
        else:
            put("210", D(result["return_cages"]["210"]), "calculator return_cages.210")
            for c in ("115", "216", "317", "407"):
                leave(c, "not in the facts: which schedule each exempt amount belongs to (add category to each exempt item)")

    # Reliefs and qualifying payments
    put("80", D(result["reliefs"]["deducted"]["personal_relief"]), "calculator reliefs.deducted.personal_relief")
    solar = D(result["reliefs"]["deducted"]["solar_panel_relief"])
    if solar > 0:
        put("512", solar, "calculator reliefs.deducted.solar_panel_relief")
        leave("511", "not in the facts: total expenditure on the solar panels (the facts give the unrelieved balance)")
        leave("513", "carried-forward balance: confirm from your solar-panel records; the calculator does not compute it")
    qp = raw.get("qualifying_payments", {})
    deducted = result["qualifying_payments"]["deducted"]
    if D(str(qp.get("approved_charity", 0))) > 0:
        put("502.1", calc_iit.money(qp["approved_charity"], "approved_charity"), "facts qualifying_payments.approved_charity")
        put("503.1", D(deducted["approved_charity"]), "calculator qualifying_payments.deducted.approved_charity")
    if D(str(qp.get("samurdhi_shop", 0))) > 0:
        put("502.4", calc_iit.money(qp["samurdhi_shop"], "samurdhi_shop"), "facts qualifying_payments.samurdhi_shop")
        put("503.4", D(deducted["samurdhi_shop"]), "calculator qualifying_payments.deducted.samurdhi_shop")
    if D(str(qp.get("government_donation", 0))) > 0:
        put("5E.gov.made", calc_iit.money(qp["government_donation"], "government_donation"), "facts qualifying_payments.government_donation")
        put("5E.A", D(deducted["government_donation"]), "calculator qualifying_payments.deducted.government_donation")
        carried = D(result["qualifying_payments"]["government_donation_carried_forward"])
        if carried > 0:
            put("5E.gov.cf_entitled", carried, "calculator qualifying_payments.government_donation_carried_forward")
        draft.assumptions.append("Government donation entered in Schedule 5E column A (to the Government); move it to "
                                 "column B if it went to a Government fund.")

    # Schedule 6: final withholding payments
    final = result["tax"]["final_wht_not_deducted"]["items"]
    row_a = row_b = 1
    for item in final:
        label = f"{FINAL_TYPE.get(item['type'], item['type'])} – {item['label']}"
        if D(item["tax_withheld"]) > 0:
            put_text(f"601.{row_a}", label, "calculator tax.final_wht_not_deducted.items")
            put(f"604.{row_a}", D(item["amount"]), "calculator tax.final_wht_not_deducted.items.amount")
            put(f"605.{row_a}", D(item["tax_withheld"]), "calculator tax.final_wht_not_deducted.items.tax_withheld")
            for col in ("602", "603", "606"):
                leave(f"{col}.{row_a}", "taxpayer detail from the final WHT certificate")
            row_a += 1
        if D(item["unpaid"]) > 0:
            put_text(f"609.{row_b}", label, "calculator tax.final_wht_not_deducted.items")
            put(f"611.{row_b}", D(item["amount"]), "calculator tax.final_wht_not_deducted.items.amount")
            put(f"612.{row_b}", D(item["unpaid"]), "calculator tax.final_wht_not_deducted.items.unpaid")
            row_b += 1
    if row_b > 1:
        draft.leave("933", "only WHT you have already paid yourself belongs here; the calculator treats Cage 614 as unpaid tax in Cage 160")

    # Schedule 7A: AIT/WHT deducted at source
    row = 1
    for kind, i, item, calc in entries:
        if kind not in SOURCE_LETTER or D(str(item.get("tax_withheld", 0))) <= 0:
            continue
        amount = calc_iit.money(item["amount"], "amount")
        withheld = calc_iit.money(item["tax_withheld"], "tax_withheld")
        share = D(calc["assessable"]) / amount if amount else Decimal(1)
        put_text(f"701.{row}", f"{SOURCE_LETTER[kind]}-{kind.capitalize()}", f"facts income.{kind}[{i}]")
        put(f"704.{row}", D(calc["assessable"]), f"facts income.{kind}[{i}].amount")
        put(f"706.{row}", withheld * share, f"facts income.{kind}[{i}].tax_withheld")
        for col in ("702", "703", "705"):
            leave(f"{col}.{row}", "taxpayer detail from the AIT/WHT certificate")
        row += 1
    if row > 1:
        put("710", sum((v for k, v in draft.values.items() if k.startswith("706.")), ZERO), "form: claim the whole of Cage 709")
        draft.assumptions.append("AIT/WHT: the whole amount is claimed this year (Cage 710 = Cage 709); nothing is carried "
                                 "forward on advance receipts.")

    # Schedule 9B: instalments
    paid = raw.get("instalments_paid", [])
    if isinstance(paid, list) and 0 < len(paid) <= 5:
        for cage, amount in zip(("927", "928", "929", "930", "931"), paid):
            if calc_iit.money(amount, "instalments_paid") > 0:
                put(cage, calc_iit.money(amount, "instalments_paid"), "facts instalments_paid")
    elif D(result["credits"]["instalments"]) > 0:
        put("932", D(result["credits"]["instalments"]), "calculator credits.instalments")
        for cage in ("927", "928", "929", "930", "931"):
            leave(cage, "give instalments_paid as a list (1st-4th instalment, then final payment) to fill each row")


def compute_totals(draft: Draft) -> None:
    for fid in form_map.formula_order(draft.fields):
        field = draft.fields[fid]
        if fid in draft.values or field.get("compute") is False:
            continue
        value, present = form_map.evaluate(form_map.parse(field["formula"]), draft.values, draft.fields)
        if present:
            draft.values[fid] = cents(value)
            draft.origin[fid] = f"form formula {field['formula']}"


def reconcile(draft: Draft, result: dict) -> dict:
    problems = []
    formulas = 0
    for fid, field in draft.fields.items():
        if "formula" not in field or fid not in draft.values:
            continue
        value, present = form_map.evaluate(form_map.parse(field["formula"]), draft.values, draft.fields)
        if not present:
            continue
        formulas += 1
        if cents(value) != draft.values[fid]:
            problems.append(f"Cage {fid} is {draft.values[fid]} but the form's formula {field['formula']} gives {cents(value)}")
    matched = 0
    for cage, expected in result["return_cages"].items():
        if cage not in draft.fields:
            problems.append(f"calculator cage {cage} is not in the field map")
            continue
        got = draft.values.get(cage, ZERO)
        if got != D(expected):
            problems.append(f"Cage {cage}: draft {got:.2f}, calculator {expected}")
        matched += 1
    if problems:
        raise ReconciliationError(problems)
    return {"calculator_cages_matched": matched, "printed_formulas_checked": formulas}


def schedule_number(field: dict) -> str | None:
    if field["form"] != "Asmt_IIT_002" or not field["schedule"]:
        return None
    return "".join(ch for ch in field["schedule"] if ch.isdigit())


def build(raw: dict, rules_dir: Path = check_rules.RULES_DIR, forms_dir: Path = form_map.FORMS_DIR,
          validate_rules: bool = True) -> dict:
    result = calc_iit.compute(raw, rules_dir, validate_rules)
    path = form_map.field_map_path(result["assessment_year"], forms_dir)
    if not path.exists():
        raise DraftError(f"no form field map for {result['assessment_year']} ({path}); the official return pack "
                         f"for that year has not been mapped. For an estimate, run scripts/calc_iit.py")
    field_map = form_map.load(path)
    draft = Draft(form_map.by_id(field_map))
    fill(draft, raw, result)
    compute_totals(draft)
    used = {schedule_number(draft.fields[k] if k in draft.fields else form_map.field_for(k, draft.fields))
            for k in [*draft.values, *draft.text]} - {None}
    for n in sorted(used, key=int):
        draft.put_text(f"part_e.sch{n}", "✓", "schedules filled in this draft")
    reconciliation = reconcile(draft, result)

    def entry(key: str) -> dict:
        field = form_map.field_for(key, draft.fields)
        cage = field["cage"] + key[len(field["id"]):] if key[:3] in ("S1-", "S2-") else key
        value = f"{draft.values[key]:.2f}" if key in draft.values else draft.text[key]
        return {"id": key, "cage": cage, "form": field["form"], "schedule": field["schedule"], "part": field["part"],
                "label": field["label"], "value": value, "from": draft.origin[key], "citation": field["citations"][0]}

    order = {fid: n for n, fid in enumerate(draft.fields)}

    def sort_key(key: str):
        field = form_map.field_for(key, draft.fields)
        return order[field["id"]], key

    keys = sorted({*draft.values, *draft.text}, key=sort_key)
    filled_schedules = {schedule_number(form_map.field_for(k, draft.fields)) for k in keys} - {None}
    unfilled = []
    for key, reason in draft.unfilled.items():
        if key in draft.values or key in draft.text:
            continue
        field = form_map.field_for(key, draft.fields)
        unfilled.append({"id": key, "form": field["form"], "schedule": field["schedule"], "label": field["label"],
                         "reason": reason})
    unfilled.append({"id": "Asmt_IIT_003", "form": "Asmt_IIT_003", "schedule": "A&L",
                     "label": "Statement of Assets and Liabilities", "reason": "complete every section from your records; the facts do not carry assets or liabilities"})
    unfilled.append({"id": "declaration", "form": "Asmt_IIT_001", "schedule": None, "label": "Section 02 – Declaration",
                     "reason": "the taxpayer completes and signs it on the portal"})
    if "10" in filled_schedules or any(e[0] == "business" for e in income_entries(raw, result)):
        unfilled.append({"id": "Schedule 10", "form": "Asmt_IIT_002", "schedule": "10", "label": "Schedule 10 - Loss Adjustment",
                         "reason": "losses are not in the facts; complete it if you have current or brought-forward losses"})

    documents: dict[str, dict] = {}
    for key in keys:
        field = form_map.field_for(key, draft.fields)
        for kind in field.get("documents", []):
            doc = documents.setdefault(kind, {"kind": kind, **field_map["documents"][kind], "for_cages": []})
            if entry(key)["cage"] not in doc["for_cages"]:
                doc["for_cages"].append(entry(key)["cage"])
    for kind in ("asset_records",):
        documents.setdefault(kind, {"kind": kind, **field_map["documents"][kind], "for_cages": ["Asmt_IIT_003"]})
    for doc in documents.values():
        doc["citation"] = doc.pop("citations")[0]

    return {
        "assessment_year": result["assessment_year"],
        "status": "draft for the taxpayer to review; not a filed return",
        "field_map": path.relative_to(REPO_ROOT).as_posix() if path.is_relative_to(REPO_ROOT) else str(path),
        "forms": field_map["forms"],
        "summary": {k: result["return_cages"][k] for k in ("50", "120", "170", "180", "190", "200")},
        "schedules": sorted(f"Schedule {n}" for n in filled_schedules),
        "cages": [entry(k) for k in keys],
        "unfilled": unfilled,
        "documents": sorted(documents.values(), key=lambda d: d["kind"]),
        "reconciliation": reconciliation,
        "due_dates": result["due_dates"],
        "next_year_instalments": result["next_year_instalments"],
        "warnings": result["warnings"],
        "notes": result["notes"],
        "assumptions": result["assumptions"] + draft.assumptions,
        "calculator": {k: result[k] for k in ("assessable_income", "taxable_income", "tax", "credits",
                                              "balance_payable", "refund_claimable", "trace")},
    }


def render_markdown(draft: dict) -> str:
    lines = [f"# Draft return of income – Y/A {draft['assessment_year']}", "",
             f"Status: {draft['status']}. Review every figure, then enter it on the IRD e-Services portal.", ""]
    s = draft["summary"]
    lines += ["| Assessable income (50) | Taxable income (120) | Total tax (170) | Credits (180) | Balance payable (190) | Refund (200) |",
              "| ---: | ---: | ---: | ---: | ---: | ---: |",
              f"| {s['50']} | {s['120']} | {s['170']} | {s['180']} | {s['190']} | {s['200']} |", ""]
    if draft["warnings"]:
        lines += ["## Warnings", ""] + [f"- {w}" for w in draft["warnings"]] + [""]
    groups: dict[str, list[dict]] = {}
    for c in draft["cages"]:
        title = "Return of income (Asmt_IIT_001)" if c["form"] == "Asmt_IIT_001" else f"Schedule {c['schedule']} (Asmt_IIT_002)"
        groups.setdefault(title, []).append(c)
    for title, cages in groups.items():
        lines += [f"## {title}", "", "| Cage | Label | Value | From | Source |", "| --- | --- | ---: | --- | --- |"]
        for c in cages:
            cit = c["citation"]
            lines.append(f"| {c['cage']} | {c['label']} | {c['value']} | {c['from']} | "
                         f"{Path(cit['document']).name} p.{cit['page']} |")
        lines.append("")
    lines += ["## Not filled", "", "| Cage | Label | Why |", "| --- | --- | --- |"]
    lines += [f"| {u['id']} | {u['label']} | {u['reason']} |" for u in draft["unfilled"]] + [""]
    lines += ["## Documents to collect", ""]
    for d in draft["documents"]:
        cit = d["citation"]
        lines.append(f"- {d['description']} (cages {', '.join(d['for_cages'])}; {Path(cit['document']).name} p.{cit['page']})")
    lines += ["", "## Due dates", ""]
    due = draft["due_dates"]
    lines += [f"- Quarterly instalments: {', '.join(due.get('instalment_due_dates') or ['unconfirmed'])}",
              f"- Final payment: {due.get('final_payment_due_date') or 'unconfirmed'}",
              f"- Return: {due.get('return_due_date') or 'unconfirmed'}", ""]
    nxt = draft["next_year_instalments"]
    lines += [f"## Instalments for {nxt['assessment_year']}", ""]
    if nxt["status"] == "computed":
        lines += [f"- {r['number']}: Rs. {r['amount']} by {r['due_date']}" for r in nxt["instalments"]]
    else:
        lines.append(f"- Not computed: {nxt.get('reason')}")
    lines += ["", "## Assumptions", ""] + [f"- {a}" for a in draft["assumptions"]]
    if draft["notes"]:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in draft["notes"]]
    r = draft["reconciliation"]
    lines += ["", f"Reconciled: {r['calculator_cages_matched']} return cages match the calculator; "
                  f"{r['printed_formulas_checked']} printed formulas hold.", ""]
    return "\n".join(lines)


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def ensure_untracked_location(path: Path) -> None:
    """Refuse a path that git would track: inside a work tree and not ignored (or already tracked)."""
    target = path.resolve()
    probe = target.parent
    while not probe.exists():
        probe = probe.parent
    top = _git(["rev-parse", "--show-toplevel"], probe)
    if top.returncode != 0:
        return
    root = Path(top.stdout.strip()).resolve()
    rel = target.relative_to(root).as_posix()
    if _git(["ls-files", "--error-unmatch", "--", rel], root).returncode == 0:
        raise UnsafeOutput(f"{path} is tracked by git; drafts hold personal figures and go under private/")
    ignored = _git(["check-ignore", "-q", "--no-index", "--", rel], root)
    if ignored.returncode != 0:
        raise UnsafeOutput(f"{path} is not ignored by git, so the draft could be committed; write it under private/ "
                           f"(git-ignored) or outside the repository")


def write_draft(draft: dict, out_dir: Path) -> tuple[Path, Path]:
    json_path, md_path = out_dir / "draft.json", out_dir / "draft.md"
    for p in (json_path, md_path):
        ensure_untracked_location(p)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(draft), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("facts", type=Path, help="facts JSON file (see data/rules/README.md)")
    parser.add_argument("--out-dir", type=Path, help="default: private/<YYYY-YYYY>/ in this repository")
    parser.add_argument("--rules-dir", type=Path, default=check_rules.RULES_DIR)
    parser.add_argument("--forms-dir", type=Path, default=form_map.FORMS_DIR)
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.facts.read_text(encoding="utf-8"), parse_float=Decimal)
        draft = build(raw, args.rules_dir, args.forms_dir)
        out_dir = args.out_dir or PRIVATE_DIR / draft["assessment_year"].replace("/", "-")
        json_path, md_path = write_draft(draft, out_dir)
    except (calc_iit.CalcError, DraftError) as exc:
        print(json.dumps({"error": exc.as_dict()}, indent=2), file=sys.stderr)
        return exc.exit_code
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": {"kind": "invalid_input", "message": str(exc)}}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps({"draft_json": str(json_path), "draft_markdown": str(md_path), "summary": draft["summary"],
                      "reconciliation": draft["reconciliation"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
