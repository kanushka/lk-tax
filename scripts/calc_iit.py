"""Deterministic Sri Lanka individual income tax calculator.

Reads a JSON facts file, applies data/rules/<assessment-year>.json and prints a JSON
computation with a trace of every rule used. Refuses (exit 2) when a rule it needs
is unconfirmed; exits 1 on invalid input or an invalid rules file.
See data/rules/README.md for the input and output shapes.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import check_rules

ZERO = Decimal("0")
CENT = Decimal("0.01")

ORDINARY_TYPES = {
    "employment": ("employment", "apit"),
    "business": ("business", "ait_wht"),
    "interest": ("investment", "ait_wht"),
    "rent": ("investment", "ait_wht"),
    "other": ("other", "ait_wht"),
}
FINAL_WHT_TYPES = {"dividends": "wht_dividend", "lottery_winnings": "wht_lottery_winnings"}
INCOME_TYPES = set(ORDINARY_TYPES) | set(FINAL_WHT_TYPES) | {
    "investment_asset_gains", "terminal_benefits", "special_rate_business", "exempt"}
SOURCES = {"local", "foreign_remitted", "foreign_not_remitted"}
TOP_KEYS = {"assessment_year", "residency", "citizen", "senior_citizen", "income", "reliefs",
            "qualifying_payments", "instalments_paid", "next_year", "disputed_facts"}
ITEM_KEYS = {"label", "amount", "tax_withheld", "source", "foreign_tax_paid", "claim_rent_relief",
             "employment_type", "remitted_amount", "category", "self_declaration", "salary_arrears",
             "realised_on"}
EXEMPT_CATEGORIES = {"employment", "business", "investment", "other"}
RELIEF_KEYS = {"solar_panel_unrelieved_cost"}
QP_KEYS = {"approved_charity", "government_donation", "samurdhi_shop"}
NEXT_YEAR_KEYS = {"expected_apit", "expected_ait_wht", "expected_foreign_tax_credit"}


class CalcError(Exception):
    exit_code = 1
    kind = "invalid_input"

    def as_dict(self) -> dict:
        return {"kind": self.kind, "message": str(self)}


class InputError(CalcError):
    pass


class RuleUnconfirmed(CalcError):
    exit_code = 2
    kind = "rule_unconfirmed"

    def __init__(self, rule_id: str, assessment_year: str, purpose: str, note: str | None):
        self.rule_id, self.note = rule_id, note
        super().__init__(f"rule {rule_id!r} for {assessment_year} is not confirmed by the corpus; "
                         f"needed for: {purpose}")

    def as_dict(self) -> dict:
        return {**super().as_dict(), "rule": self.rule_id, "note": self.note}


class Rules:
    def __init__(self, data: dict, path: str):
        self.data, self.path = data, path
        self.year = data["assessment_year"]
        self.trace: dict[str, dict] = {}

    def get(self, rule_id: str, purpose: str):
        rule = self.data["rules"].get(rule_id)
        if rule is None or rule.get("status") != "confirmed":
            raise RuleUnconfirmed(rule_id, self.year, purpose, (rule or {}).get("note", "rule absent from the rules file"))
        entry = self.trace.setdefault(rule_id, {
            "rule": rule_id, "assessment_year": self.year, "rules_file": self.path,
            "value": rule["value"], "citations": rule["citations"], "used_for": []})
        if purpose not in entry["used_for"]:
            entry["used_for"].append(purpose)
        return rule["value"]

    def dec(self, rule_id: str, purpose: str, key: str | None = None) -> Decimal:
        value = self.get(rule_id, purpose)
        return Decimal(value[key] if key else value)


def load_rules(assessment_year: str, rules_dir: Path, validate: bool = True) -> Rules:
    path = check_rules.rules_path(assessment_year, rules_dir)
    if not path.exists():
        raise InputError(f"no rules file for {assessment_year} ({path.name}); the corpus has no rules for that year")
    data = check_rules.load_rules_file(path)
    if validate:
        errors = check_rules.check_rules(data, check_rules.Corpus(), assessment_year)
        if errors:
            raise InputError(f"{path.name} failed validation: " + "; ".join(errors))
    try:
        rel = path.resolve().relative_to(check_rules.REPO_ROOT).as_posix()
    except ValueError:
        rel = path.as_posix()
    return Rules(data, rel)


def money(value, where: str) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise InputError(f"{where}: give money as a string or integer, not {type(value).__name__}")
    try:
        amount = Decimal(str(value)) if not isinstance(value, Decimal) else value
    except InvalidOperation:
        raise InputError(f"{where}: {value!r} is not a number") from None
    if not amount.is_finite() or amount < 0:
        raise InputError(f"{where}: must be a non-negative amount")
    return amount


def check_keys(obj, allowed: set[str], where: str) -> dict:
    if not isinstance(obj, dict):
        raise InputError(f"{where}: must be an object")
    unknown = set(obj) - allowed
    if unknown:
        raise InputError(f"{where}: unknown field(s) {sorted(unknown)}")
    return obj


@dataclass
class Item:
    type: str
    label: str
    amount: Decimal
    tax_withheld: Decimal
    source: str
    foreign_tax_paid: Decimal
    claim_rent_relief: bool
    self_declaration: bool = False
    salary_arrears: Decimal = ZERO
    realised_on: datetime.date | None = None


@dataclass
class Facts:
    assessment_year: str
    residency: str
    citizen: bool
    senior_citizen: bool
    items: list[Item]
    solar_cost: Decimal
    qp: dict[str, Decimal]
    instalments_paid: Decimal
    next_year: dict[str, Decimal]
    disputed_facts: list[str]


def parse_facts(raw: dict) -> Facts:
    check_keys(raw, TOP_KEYS, "facts")
    year = raw.get("assessment_year")
    if not isinstance(year, str) or not check_rules.YEAR_RE.match(year):
        raise InputError("assessment_year is required, like \"2025/2026\"")
    residency = raw.get("residency")
    if residency not in {"resident", "non_resident"}:
        raise InputError("residency must be \"resident\" or \"non_resident\"")
    citizen = raw.get("citizen", True)
    senior = raw.get("senior_citizen", False)
    if not isinstance(citizen, bool) or not isinstance(senior, bool):
        raise InputError("citizen and senior_citizen must be true or false")
    income = check_keys(raw.get("income", {}), INCOME_TYPES, "income")
    items = []
    for kind, entries in income.items():
        if not isinstance(entries, list):
            raise InputError(f"income.{kind}: must be a list")
        for i, e in enumerate(entries):
            where = f"income.{kind}[{i}]"
            check_keys(e, ITEM_KEYS, where)
            if "amount" not in e:
                raise InputError(f"{where}: amount is required")
            source = e.get("source", "local")
            if source not in SOURCES:
                raise InputError(f"{where}: source must be one of {sorted(SOURCES)}")
            if source != "local" and kind not in ORDINARY_TYPES and kind != "exempt":
                raise InputError(f"{where}: only employment, business, interest, rent and other income take a foreign source")
            if "foreign_tax_paid" in e and source == "local":
                raise InputError(f"{where}: foreign_tax_paid needs a foreign source")
            if "claim_rent_relief" in e and (kind != "rent" or not isinstance(e["claim_rent_relief"], bool)):
                raise InputError(f"{where}: claim_rent_relief is a true/false field of rent items")
            if "employment_type" in e and (kind not in {"employment", "terminal_benefits"}
                                           or e["employment_type"] not in {"primary", "secondary"}):
                raise InputError(f"{where}: employment_type is \"primary\" or \"secondary\" on employment and terminal_benefits items")
            if "remitted_amount" in e:
                if source != "foreign_remitted":
                    raise InputError(f"{where}: remitted_amount needs source foreign_remitted")
                money(e["remitted_amount"], f"{where}.remitted_amount")
            if "category" in e and (kind != "exempt" or e["category"] not in EXEMPT_CATEGORIES):
                raise InputError(f"{where}: category is one of {sorted(EXEMPT_CATEGORIES)} on exempt items")
            if "self_declaration" in e and (kind != "interest" or not isinstance(e["self_declaration"], bool)):
                raise InputError(f"{where}: self_declaration is a true/false field of interest items")
            if "salary_arrears" in e and kind != "employment":
                raise InputError(f"{where}: salary_arrears is a field of employment items")
            realised_on = None
            if "realised_on" in e:
                if kind != "investment_asset_gains":
                    raise InputError(f"{where}: realised_on is a field of investment_asset_gains items")
                try:
                    realised_on = datetime.date.fromisoformat(str(e["realised_on"]))
                except ValueError:
                    raise InputError(f"{where}: realised_on must be a date like 2026-07-15") from None
            amount = money(e["amount"], f"{where}.amount")
            arrears = money(e.get("salary_arrears", 0), f"{where}.salary_arrears")
            if arrears > amount:
                raise InputError(f"{where}: salary_arrears cannot exceed amount")
            items.append(Item(kind, str(e.get("label", f"{kind} {i + 1}")), amount,
                              money(e.get("tax_withheld", 0), f"{where}.tax_withheld"), source,
                              money(e.get("foreign_tax_paid", 0), f"{where}.foreign_tax_paid"),
                              e.get("claim_rent_relief", True), e.get("self_declaration", False), arrears,
                              realised_on))
    reliefs = check_keys(raw.get("reliefs", {}), RELIEF_KEYS, "reliefs")
    qp_raw = check_keys(raw.get("qualifying_payments", {}), QP_KEYS, "qualifying_payments")
    paid = raw.get("instalments_paid", [])
    paid_list = paid if isinstance(paid, list) else [paid]
    next_year = check_keys(raw.get("next_year", {}), NEXT_YEAR_KEYS, "next_year")
    disputed = raw.get("disputed_facts", [])
    if not isinstance(disputed, list) or not all(isinstance(d, str) for d in disputed):
        raise InputError("disputed_facts must be a list of strings")
    return Facts(
        assessment_year=year, residency=residency, citizen=citizen, senior_citizen=senior, items=items,
        solar_cost=money(reliefs.get("solar_panel_unrelieved_cost", 0), "reliefs.solar_panel_unrelieved_cost"),
        qp={k: money(qp_raw.get(k, 0), f"qualifying_payments.{k}") for k in sorted(QP_KEYS)},
        instalments_paid=sum((money(p, "instalments_paid") for p in paid_list), ZERO),
        next_year={k: money(next_year.get(k, 0), f"next_year.{k}") for k in sorted(NEXT_YEAR_KEYS)},
        disputed_facts=disputed,
    )


def band_tax(offset: Decimal, amount: Decimal, bands: list[dict], cap: Decimal | None = None) -> list[dict]:
    """Tax `amount` placed in the bands above `offset`, each part at min(band rate, cap)."""
    rows, lo = [], ZERO
    top = offset + amount
    for band in bands:
        hi = lo + Decimal(band["width"]) if band["width"] is not None else None
        start = max(lo, offset)
        end = top if hi is None else min(hi, top)
        if end > start:
            rate = Decimal(band["rate"])
            if cap is not None:
                rate = min(rate, cap)
            rows.append({"from": start, "to": end, "amount": end - start, "rate": rate, "tax": (end - start) * rate})
        if hi is None or hi >= top:
            break
        lo = hi
    return rows


@dataclass
class Out:
    rounded: bool = False

    def m(self, value: Decimal) -> str:
        q = value.quantize(CENT, rounding=ROUND_HALF_UP)
        if q != value:
            self.rounded = True
        return f"{q:.2f}"

    def rows(self, rows: list[dict]) -> list[dict]:
        return [{"from": self.m(r["from"]), "to": self.m(r["to"]), "amount": self.m(r["amount"]),
                 "rate": f"{r['rate']:f}", "tax": self.m(r["tax"])} for r in rows]


def total(rows: list[dict]) -> Decimal:
    return sum((r["tax"] for r in rows), ZERO)


def compute(raw_facts: dict, rules_dir: Path = check_rules.RULES_DIR, validate_rules: bool = True) -> dict:
    facts = parse_facts(raw_facts)
    rules = load_rules(facts.assessment_year, rules_dir, validate_rules)
    out = Out()
    warnings: list[str] = []
    notes: list[str] = []
    assumptions = [
        "Amounts are the taxpayer's figures for the year, net of exempt amounts and of allowable expenses where the guide asks for net income.",
        "Credits are the amounts on the taxpayer's withholding certificates (tax_withheld), not recomputed from rates.",
    ]
    resident = facts.residency == "resident"
    period = rules.get("period", "assessment year")
    slabs = rules.get("progressive_slabs", "progressive rates on balance taxable income")

    if facts.disputed_facts:
        for d in facts.disputed_facts:
            warnings.append(f"Disputed fact: {d}. AGENTS.md sends disputed facts to a qualified Sri Lankan tax professional or IRD.")

    if not resident:
        warnings.append("Non-resident: residence and source rules are cross-border matters; AGENTS.md sends these to a qualified Sri Lankan tax professional or IRD.")
        rules.get("assessable_income_scope_non_resident", "non-resident: Sri Lankan-source income only")
        if not facts.citizen:
            rules.get("non_resident_non_citizen", "non-resident who is not a citizen")
            raise InputError("non-resident who is not a citizen: which payments were final withholding payments "
                             "(s.88(1A)(b)) depends on facts the calculator does not take; not implemented")
    else:
        rules.get("assessable_income_scope_resident", "resident: worldwide income")

    for it in facts.items:
        if resident and it.source == "foreign_not_remitted":
            treatment = rules.get("foreign_income_not_remitted", f"{it.label}: foreign income not remitted through a licensed bank")
            if not treatment["assessable"] or treatment["rate_cap"] is not None:
                raise InputError(f"{it.label}: foreign income not remitted with treatment {treatment!r} is not implemented")
            if it.foreign_tax_paid > 0:
                raise InputError(f"{it.label}: foreign tax credit on foreign income not remitted is not implemented")
        if it.type == "special_rate_business":
            rules.get("special_rate_betting_liquor_tobacco", f"{it.label}: special-rate business income")
            rules.get("special_rate_relief_allocation", f"{it.label}: relief allocation with special-rate income")
            raise InputError(f"{it.label}: special-rate business income is not implemented")

        if it.salary_arrears > 0:
            rules.get("salary_arrears_tax_credit", f"{it.label}: salary arrears")
            rules.get("salary_arrears_prior_year_tax", f"{it.label}: tax on the arrears under earlier years' law (s.96A C)")

    excluded = [i for i in facts.items if not resident and i.source != "local"]
    in_scope = [i for i in facts.items if not any(i is x for x in excluded)]
    for it in excluded:
        notes.append(f"{it.label}: foreign-source income of a non-resident is outside the scope of tax and is left out.")

    ordinary = [i for i in in_scope if i.type in ORDINARY_TYPES]
    foreign_items = [i for i in ordinary if i.source == "foreign_remitted"]
    unremitted_items = [i for i in ordinary if i.source == "foreign_not_remitted"]
    if unremitted_items:
        notes.append("Foreign income not remitted through a bank in foreign currency is taxed with local income at the "
                     "ordinary rates, without the 15% cap.")
    if foreign_items:
        rules.get("foreign_income_remitted_taxable", "remitted foreign-source income is assessable")
    if foreign_items or unremitted_items:
        warnings.append("Foreign-source income: cross-border treatment (remittance through a licensed bank in foreign currency, foreign tax credit) is a matter AGENTS.md sends to a qualified Sri Lankan tax professional or IRD.")
    gains_items = [i for i in in_scope if i.type == "investment_asset_gains"]
    terminal_items = [i for i in in_scope if i.type == "terminal_benefits"]
    final_items = [i for i in in_scope if i.type in FINAL_WHT_TYPES]
    exempt_total = sum((i.amount for i in facts.items if i.type == "exempt"), ZERO)
    if not resident and (gains_items or terminal_items):
        raise InputError("investment-asset gains and terminal benefits of a non-resident are not implemented")

    if final_items:
        rules.get("assessable_income_excludes_final_wht_and_exempt", "final withholding payments left out of assessable income")

    nr_interest_final = ZERO
    nr_interest_credit_share = Decimal(1)
    interest_items = [i for i in ordinary if i.type == "interest"]
    if not resident:
        nr_rule = rules.get("non_resident_citizen_interest", "non-resident citizen's interest within relief headroom")
        relief_amount = rules.dec("personal_relief", "relief threshold for non-resident citizen's interest")
        other_local = sum((i.amount for i in ordinary if i.type != "interest"), ZERO)
        interest_total = sum((i.amount for i in interest_items), ZERO)
        non_final = min(interest_total, max(ZERO, relief_amount - other_local))
        nr_interest_final = interest_total - non_final
        if interest_total > 0 and nr_rule["credit_ait_on_non_final_part_only"]:
            nr_interest_credit_share = non_final / interest_total
            rules.get("wht_interest_non_resident", "final WHT on the rest of a non-resident's interest")

    def assessable(it: Item) -> Decimal:
        if not resident and it.type == "interest":
            return it.amount * nr_interest_credit_share
        return it.amount

    local_ord = sum((assessable(i) for i in ordinary if i.source != "foreign_remitted"), ZERO)
    foreign_ord = sum((assessable(i) for i in foreign_items), ZERO)
    gains = sum((i.amount for i in gains_items), ZERO)
    terminal = sum((i.amount for i in terminal_items), ZERO)
    by_category = {"employment": ZERO, "business": ZERO, "investment": ZERO, "other": ZERO}
    for it in ordinary:
        by_category[ORDINARY_TYPES[it.type][0]] += assessable(it)
    by_category["employment"] += terminal
    by_category["investment"] += gains
    assessable_total = local_ord + foreign_ord + gains + terminal

    # Reliefs and qualifying payments
    rent_relief = solar_relief = ZERO
    rent_base = sum((i.amount for i in ordinary if i.type == "rent" and i.claim_rent_relief), ZERO)
    if resident:
        if rent_base > 0:
            rent_relief = rent_base * rules.dec("rent_relief_rate", "rent relief")
        if facts.solar_cost > 0:
            solar_relief = min(facts.solar_cost, rules.dec("solar_panel_relief_annual_cap", "solar panel relief"))
    else:
        nr_reliefs = rules.get("personal_relief_non_resident_citizen", "reliefs of a non-resident citizen")
        if (rent_base > 0 or facts.solar_cost > 0) and not nr_reliefs["other_reliefs"]:
            notes.append("A non-resident citizen gets the personal relief only; rent and solar-panel relief are not deducted.")
        if any(facts.qp.values()):
            raise InputError("qualifying payments of a non-resident are not implemented: no corpus example covers them")
    personal_relief = rules.dec("personal_relief", "personal relief")

    qp_gov = facts.qp["government_donation"]
    qp_samurdhi = facts.qp["samurdhi_shop"]
    if qp_gov > 0:
        rules.get("qp_government_donation", "donation to the Government")
    if qp_samurdhi > 0:
        rules.get("qp_samurdhi_shop", "contribution to a Samurdhi beneficiary's shop")
    qp_charity = ZERO
    if facts.qp["approved_charity"] > 0:
        qp_charity = min(facts.qp["approved_charity"], rules.dec("qp_approved_charity_fixed_cap", "approved charity cap"))
        rules.get("qp_approved_charity_institution", "which charities are approved")

    capacity = local_ord + foreign_ord
    reliefs_claimed = rent_relief + solar_relief + personal_relief
    if gains > 0:
        rules.get("personal_relief_excludes_investment_asset_gains", "personal relief not set against investment-asset gains")
    room = capacity
    relief_used: dict[str, Decimal] = {}
    for name, amount in (("rent_relief", rent_relief), ("solar_panel_relief", solar_relief), ("personal_relief", personal_relief)):
        relief_used[name] = min(amount, room)
        room -= relief_used[name]
    reliefs_used = sum(relief_used.values(), ZERO)
    unused_reliefs = reliefs_claimed - reliefs_used
    if unused_reliefs > 0 and terminal > 0:
        rules.get("terminal_benefits_relief_interaction", "reliefs exceeding other income where terminal benefits exist")
        notes.append("Reliefs exceeding other income are not set against terminal benefits taxed at the concessionary rates.")
    qp_ordered = [("samurdhi_shop", qp_samurdhi), ("approved_charity", qp_charity), ("government_donation", qp_gov)]
    room = capacity - reliefs_used
    qp_used: dict[str, Decimal] = {"samurdhi_shop": min(qp_samurdhi, room)}
    room -= qp_used["samurdhi_shop"]
    qp_used["approved_charity"] = ZERO
    if qp_charity > 0:
        limit = rules.get("qp_approved_charity_fraction_limit", "fraction-of-income limit on approved-charity donations")
        if limit["fraction"] != "1/3" or limit["base"] != "taxable_income" or not limit["base_after_the_donation"]:
            raise InputError(f"approved-charity limit {limit!r} is not implemented")
        act = min(qp_charity, room, charity_limit(room, qp_gov, gains + terminal))
        guide = min(qp_charity, room, assessable_total / 4)
        qp_used["approved_charity"] = act
        if act != guide:
            warnings.append(f"Approved-charity donation: the Inland Revenue Act (Fifth Schedule para 1(a), one-third of "
                            f"taxable income after the donation) allows Rs. {out.m(act)}; the 2025/2026 return guide "
                            f"(Annexure 3, one fourth of total assessable income) would allow Rs. {out.m(guide)}. The "
                            f"calculator uses the Act; confirm with IRD or a qualified tax professional before claiming "
                            f"the higher amount.")
    room -= qp_used["approved_charity"]
    qp_used["government_donation"] = min(qp_gov, room)
    qp_unused = {name: amount - qp_used[name] for name, amount in qp_ordered}
    if any(qp_unused.values()) and terminal > 0:
        rules.get("terminal_benefits_relief_interaction", "qualifying payments exceeding other income where terminal benefits exist")
    if any(qp_unused.values()) and gains > 0:
        rules.get("qualifying_payments_against_investment_asset_gains",
                  "qualifying payments exceeding ordinary income where gains exist")
    deductions_used = reliefs_used + sum(qp_used.values(), ZERO)
    if foreign_ord > 0:
        rules.get("relief_allocation", "deductions set against local income before foreign income")
    alloc_local = min(deductions_used, local_ord)
    alloc_foreign = deductions_used - alloc_local
    local_taxable = local_ord - alloc_local
    foreign_taxable = foreign_ord - alloc_foreign
    taxable_income = local_taxable + foreign_taxable + gains + terminal

    # Tax
    if not resident:
        rules.get("non_resident_citizen_progressive_rates", "progressive rates for a non-resident citizen")
    local_rows = band_tax(ZERO, local_taxable, slabs)
    foreign_rows: list[dict] = []
    if foreign_taxable > 0:
        cap = rules.dec("foreign_remitted_income_rate_cap", "rate cap on remitted foreign income")
        rules.get("foreign_remitted_income_band_order", "foreign income placed above local income in the bands")
        foreign_rows = band_tax(local_taxable, foreign_taxable, slabs, cap)
    terminal_rows: list[dict] = []
    if terminal > 0:
        terminal_rows = band_tax(ZERO, terminal, rules.get("terminal_benefits_concessionary_bands", "terminal benefits"))
        warnings.append("Terminal benefits: the calculator taxes the whole amount at the concessionary rates of Annexure 6; check that each benefit is in Annexure 5 (others go in employment income).")
    gains_tax = ZERO
    if gains > 0:
        gain_rate = rules.get("investment_asset_gain_rate", "tax on investment-asset gains")
        for it in gains_items:
            gains_tax += it.amount * gain_rate_on(gain_rate, it)
    final_wht_unpaid = ZERO
    final_detail = []
    for it in final_items:
        rate = rules.dec(FINAL_WHT_TYPES[it.type], f"final WHT on {it.type}", "rate")
        rules.get("final_wht_not_deducted_payable", "unpaid final WHT payable with the return")
        short = max(ZERO, it.amount * rate - it.tax_withheld)
        final_wht_unpaid += short
        final_detail.append({"label": it.label, "type": it.type, "amount": out.m(it.amount), "rate": f"{rate:f}",
                             "tax_withheld": out.m(it.tax_withheld), "unpaid": out.m(short)})
    if nr_interest_final > 0:
        rate = rules.dec("wht_interest_non_resident", "final WHT on a non-resident's interest", "rate")
        withheld_final = sum((i.tax_withheld for i in interest_items), ZERO) * (1 - nr_interest_credit_share)
        short = max(ZERO, nr_interest_final * rate - withheld_final)
        final_wht_unpaid += short
        final_detail.append({"label": "interest beyond relief headroom", "type": "interest",
                             "amount": out.m(nr_interest_final), "rate": f"{rate:f}",
                             "tax_withheld": out.m(withheld_final), "unpaid": out.m(short)})
    tax_local, tax_foreign = total(local_rows), total(foreign_rows)
    tax_terminal = total(terminal_rows)
    tax_balance = tax_local + tax_foreign
    tax_total = tax_terminal + gains_tax + tax_balance + final_wht_unpaid

    # Credits
    ftc_total = ZERO
    ftc_detail = []
    ftc_given: list[tuple[Item, Decimal]] = []
    foreign_gross = sum((i.amount for i in foreign_items), ZERO)
    payers = [i for i in foreign_items if i.foreign_tax_paid > 0]
    if payers:
        rules.get("foreign_tax_credit", "foreign tax credit limit")
        if len(payers) > 1 or len(foreign_items) > 1:
            warnings.append("Foreign tax credit: Sri Lankan tax on foreign income is attributed to each foreign item in proportion to its amount; the corpus does not say how to attribute it across several items.")
        cap_rule = rules.get("foreign_tax_credit_average_rate_cap", "Act limit on the foreign tax credit (s.81)")
        if cap_rule["average_rate_tax"] != "s2_1_a_tax_before_credits":
            raise InputError(f"foreign tax credit average rate {cap_rule!r} is not implemented")
        average_rate = (tax_balance + gains_tax + tax_terminal) / taxable_income if taxable_income > 0 else ZERO
        diverging = []
        for it in payers:
            attributable = tax_foreign * it.amount / foreign_gross if foreign_gross > 0 else ZERO
            act_cap = average_rate * it.amount
            guide_credit = min(it.foreign_tax_paid, attributable)
            credit = min(guide_credit, act_cap)
            if credit != guide_credit:
                diverging.append((it, guide_credit, credit))
            ftc_total += credit
            ftc_given.append((it, credit))
            ftc_detail.append({"label": it.label, "foreign_tax_paid": out.m(it.foreign_tax_paid),
                               "sri_lanka_tax_attributable": out.m(attributable),
                               "act_average_rate_cap": out.m(act_cap), "credit": out.m(credit)})
        for it, guide_credit, credit in diverging:
            warnings.append(f"Foreign tax credit on {it.label}: the Inland Revenue Act (s.81(1)(b), average rate of Sri Lankan "
                            f"tax {average_rate * 100:.4f}% applied to that foreign income) allows Rs. {out.m(credit)}; the "
                            f"return guide's method (Sri Lankan tax on the foreign income in the bands) would allow "
                            f"Rs. {out.m(guide_credit)}. The calculator uses the lower; confirm with IRD or a qualified tax "
                            f"professional before claiming the higher amount.")
    apit = sum((i.tax_withheld for i in ordinary if i.type == "employment"), ZERO)
    if apit > 0:
        rules.get("credit_apit", "APIT credit")
    ait = {"interest": ZERO, "rent": ZERO, "business": ZERO, "other": ZERO}
    for it in ordinary:
        if it.type == "employment":
            continue
        share = nr_interest_credit_share if (not resident and it.type == "interest") else Decimal(1)
        ait[it.type] += it.tax_withheld * share
    ait_total = sum(ait.values(), ZERO)
    if ait_total > 0:
        rules.get("credit_ait_wht", "AIT/WHT credit")
    if resident:
        rate = None
        for it in interest_items:
            if it.source == "local" and it.tax_withheld > 0:
                rate = rate or rules.dec("wht_interest_resident", "check AIT on interest against the rate", "rate")
                if it.tax_withheld != (it.amount * rate).quantize(CENT, rounding=ROUND_HALF_UP):
                    notes.append(f"{it.label}: AIT withheld differs from {rate * 100:f}% of the interest; check the certificate.")
    terminal_paid = sum((i.tax_withheld for i in terminal_items), ZERO)
    gains_paid = sum((i.tax_withheld for i in gains_items), ZERO)
    if facts.instalments_paid > 0:
        rules.get("credit_instalments", "instalments credited")
    other_credits = apit + ait_total + terminal_paid + gains_paid + facts.instalments_paid
    if ftc_given and other_credits > 0 and taxable_income > 0:
        literal_rate = max(ZERO, tax_balance + gains_tax + tax_terminal - other_credits) / taxable_income
        lowered = [it.label for it, credit in ftc_given if credit > 0 and literal_rate * it.amount < credit]
        if lowered:
            warnings.append(f"Foreign tax credit on {', '.join(lowered)}: the Inland Revenue Act does not settle whether the "
                            f"other tax credits (APIT, AIT/WHT, instalments and tax paid, s.2(3)(c)) reduce the average rate "
                            f"of s.81(4). The calculator does not reduce it; a literal reading could allow a lower credit. "
                            f"Confirm with IRD or a qualified tax professional.")
    credits_total = ftc_total + other_credits
    balance = tax_total - credits_total
    rules.get("refund_when_credits_exceed_tax", "balance payable or refund")
    balance_payable = max(ZERO, balance)
    refund = max(ZERO, -balance)

    declared = [i for i in interest_items if i.self_declaration]
    if declared:
        rules.get("ait_deposit_interest_self_declaration", "no AIT on deposit interest under a self-declaration")
        names = ", ".join(i.label for i in declared)
        if not resident or taxable_income > 0:
            warnings.append(f"{names}: a self-declaration for interest without AIT needs a resident with no taxable income "
                            f"for the year (s.84(3)(f)); this computation shows taxable income of Rs. {out.m(taxable_income)}. "
                            f"A false or misleading self-declaration carries a penalty of up to Rs. 200,000 (s.178A); "
                            f"AGENTS.md sends penalty matters to a qualified Sri Lankan tax professional or IRD.")
        else:
            notes.append(f"{names}: no AIT is due on this deposit interest under the self-declaration (s.84(3)(f)): "
                         f"no taxable income for the year.")
    only_employment_and_interest = all(i.type in {"employment", "interest", "exempt"} for i in facts.items)
    employment_items = [i for i in ordinary if i.type == "employment"]
    interest_sum = sum((i.amount for i in interest_items), ZERO)
    if (resident and only_employment_and_interest and employment_items
            and all(i.tax_withheld > 0 for i in employment_items) and not facts.instalments_paid):
        limit = rules.dec("return_not_required_apit_employee_small_interest",
                          "whether a return is required", "interest_income_max")
        if interest_sum <= limit and balance_payable == 0:
            notes.append(f"A return may not be required: tax relates only to employment income with APIT deducted, "
                         f"interest is not more than Rs. {limit:f} and no tax is payable on assessment (s.94(1)(c),(d)). "
                         f"A refund is claimed only through a return.")
        elif interest_sum <= limit:
            note = (f"The exemption from filing a return in s.94(1)(c),(d) should not be relied on: Rs. "
                    f"{out.m(balance_payable)} is still payable on assessment (s.82(2)(c)), and s.94(1)(c) needs no tax "
                    f"payable under s.82(2)(b) or (c). The return and payment dates apply.")
            if interest_sum > 0:
                without_interest = {**raw_facts, "income": {k: v for k, v in raw_facts["income"].items() if k != "interest"}}
                if Decimal(compute(without_interest, rules_dir, validate_rules)["balance_payable"]) == 0:
                    note += (" The balance arises only from interest within the Rs. "
                             f"{limit:f} limit of s.94(1)(d), which refers to an individual in s.94(1)(c); how the two "
                             f"fit is not settled, so confirm with IRD.")
            notes.append(note)

    if facts.senior_citizen:
        rules.get("senior_citizen_manual_filing", "senior citizen filing option")
        notes.append("Senior citizen: may file the return manually or electronically.")
        if refund > 0 and ait["interest"] > 0:
            caps = rules.get("senior_citizen_quarterly_ait_refund", "senior citizen quarterly AIT refund")
            fast = rules.get("refund_within_three_months_cap", "refund paid within three months")
            through_return = (f"A refund through the return of up to Rs. {fast['max_per_year']} is paid within "
                              f"{fast['paid_within_months']} months (s.150(2A)(a)).")
            if caps.get("available") is False:
                notes.append(f"Senior citizen: the quarterly AIT refund route is not available for this year (Act No. 11 of 2026 s.27). {through_return}")
            else:
                notes.append(f"Senior citizen: claim the AIT on interest back through the return. {through_return} "
                             f"Act No. 11 of 2026 s.27 replaced the quarterly-refund proviso from {caps['proviso_replaced_from']}; "
                             f"on this reading no quarterly claim is open for this year from that date. For a quarterly claim "
                             f"lodged before then, confirm with IRD how it is treated; do not claim the same AIT twice.")

    special = {"investment_asset_gains": gains_tax, "terminal_benefits": tax_terminal,
               "final_wht_not_subject_to_withholding": final_wht_unpaid}
    instalments = next_year_instalments(facts, rules, rules_dir, validate_rules, tax_balance, special, out)

    basis = rules.data.get("estimate_basis")
    if basis:
        warnings.insert(0, f"Estimate: {basis}")
    result = {
        "assessment_year": facts.assessment_year,
        "status": "estimate" if basis else "computed",
        "period": period,
        "currency": "LKR",
        "residency": facts.residency,
        "citizen": facts.citizen,
        "senior_citizen": facts.senior_citizen,
        "income": [{"label": i.label, "type": i.type, "source": i.source, "amount": out.m(i.amount),
                    "assessable": out.m(assessable(i) if i.type in ORDINARY_TYPES else
                                        (i.amount if i.type in {"investment_asset_gains", "terminal_benefits"} else ZERO)),
                    "in_scope": not any(i is x for x in excluded)} for i in facts.items],
        "assessable_income": {**{k: out.m(v) for k, v in by_category.items()}, "total": out.m(assessable_total)},
        "reliefs": {"claimed": {"rent_relief": out.m(rent_relief), "solar_panel_relief": out.m(solar_relief),
                                "personal_relief": out.m(personal_relief), "total": out.m(reliefs_claimed)},
                    "deducted": {**{k: out.m(v) for k, v in relief_used.items()}, "total": out.m(reliefs_used)},
                    "unused": out.m(unused_reliefs)},
        "qualifying_payments": {"deducted": {k: out.m(v) for k, v in qp_used.items()},
                                "total_deducted": out.m(sum(qp_used.values(), ZERO)),
                                "unused": {k: out.m(v) for k, v in qp_unused.items()},
                                "government_donation_carried_forward": out.m(qp_unused["government_donation"])},
        "taxable_income": {"total": out.m(taxable_income), "local": out.m(local_taxable),
                           "foreign_remitted": out.m(foreign_taxable), "investment_asset_gains": out.m(gains),
                           "terminal_benefits": out.m(terminal)},
        "tax": {
            "terminal_benefits": {"bands": out.rows(terminal_rows), "tax": out.m(tax_terminal)},
            "investment_asset_gains": {"amount": out.m(gains), "tax": out.m(gains_tax)},
            "balance_taxable_income": {"local": {"bands": out.rows(local_rows), "tax": out.m(tax_local)},
                                       "foreign_remitted": {"bands": out.rows(foreign_rows), "tax": out.m(tax_foreign)},
                                       "tax": out.m(tax_balance)},
            "final_wht_not_deducted": {"items": final_detail, "tax": out.m(final_wht_unpaid)},
            "total": out.m(tax_total),
        },
        "credits": {
            "foreign_tax_credit": {"items": ftc_detail, "total": out.m(ftc_total)},
            "apit": out.m(apit),
            "ait_wht": {**{k: out.m(v) for k, v in ait.items()}, "total": out.m(ait_total)},
            "terminal_benefits_tax_deducted": out.m(terminal_paid),
            "investment_asset_gains_tax_paid": out.m(gains_paid),
            "instalments": out.m(facts.instalments_paid),
            "total": out.m(credits_total),
        },
        "balance_payable": out.m(balance_payable),
        "refund_claimable": out.m(refund),
        "return_cages": {
            "10": out.m(by_category["employment"]), "20": out.m(by_category["business"]),
            "30": out.m(by_category["investment"]), "40": out.m(by_category["other"]),
            "50": out.m(assessable_total), "60": out.m(relief_used["rent_relief"]),
            "70": out.m(relief_used["solar_panel_relief"]), "80": out.m(relief_used["personal_relief"]),
            "90": out.m(reliefs_used), "100": out.m(sum(qp_used.values(), ZERO)),
            "110": out.m(deductions_used), "120": out.m(taxable_income), "130": out.m(tax_terminal),
            "140": out.m(gains_tax), "150": out.m(tax_balance), "160": out.m(final_wht_unpaid),
            "170": out.m(tax_total), "180": out.m(credits_total), "190": out.m(balance_payable),
            "200": out.m(refund), "210": out.m(exempt_total),
        },
        "next_year_instalments": instalments,
        "due_dates": due_dates(rules),
        "warnings": warnings,
        "notes": notes,
        "assumptions": assumptions,
        "trace": list(rules.trace.values()),
    }
    if out.rounded:
        warnings.append("Some figures had fractions of a cent and were rounded half-up to the cent; "
                        "the corpus does not confirm the rounding rule (rules.rounding_mode is unconfirmed).")
    return result


def gain_rate_on(rate, item: Item) -> Decimal:
    if not isinstance(rate, list):
        return Decimal(rate)
    if item.realised_on is None:
        raise InputError(f"{item.label}: the gain rate changes during the year; give realised_on (the realisation date)")
    for period in rate:
        if datetime.date.fromisoformat(period["from"]) <= item.realised_on <= datetime.date.fromisoformat(period["to"]):
            return Decimal(period["rate"])
    raise InputError(f"{item.label}: realised_on {item.realised_on} is outside the year of assessment")


def charity_limit(room: Decimal, government: Decimal, flat_rate_income: Decimal) -> Decimal:
    """Largest donation D with 3D <= taxable income after D, when D is deducted before Government donations.

    Taxable income after D is flat_rate_income + max(0, room - government - D).
    """
    rest = room - government
    candidates = []
    if rest >= 0:
        candidates.append(min(rest, (flat_rate_income + rest) / 4))
    if flat_rate_income / 3 > rest:
        candidates.append(flat_rate_income / 3)
    return max([ZERO, *candidates])


def due_dates(rules: Rules) -> dict:
    result = {}
    for key in ("instalment_due_dates", "final_payment_due_date", "return_due_date"):
        try:
            result[key] = rules.get(key, "due dates for the year")
        except RuleUnconfirmed as exc:
            result[key] = None
            result.setdefault("unconfirmed", []).append(exc.rule_id)
    return result


def next_year_label(year: str) -> str:
    start, end = year.split("/")
    return f"{int(start) + 1}/{int(end) + 1}"


def next_year_instalments(facts: Facts, rules: Rules, rules_dir: Path, validate: bool,
                          tax_balance: Decimal, special: dict[str, Decimal], out: Out) -> dict:
    label = next_year_label(facts.assessment_year)
    result: dict = {"assessment_year": label, "status": "not_computed"}
    try:
        nxt = load_rules(label, rules_dir, validate)
    except InputError as exc:
        result["reason"] = str(exc)
        return result
    try:
        method = nxt.get("instalment_method", "quarterly instalments from the preceding year's tax")
        dates = nxt.get("instalment_due_dates", "instalment due dates")
        included = {}
        if any(special.values()):
            included = nxt.get("instalment_a_special_components",
                               "A when the preceding year had gains, terminal benefits or unpaid final WHT")
    except RuleUnconfirmed as exc:
        result.update({"reason": str(exc), "rule": exc.rule_id, "note": exc.note, "trace": list(nxt.trace.values())})
        return result
    if method["A"] != "preceding_year_gross_tax_on_taxable_income":
        result["reason"] = f"instalment method {method['A']!r} is not implemented"
        return result
    a_includes = {k: v for k, v in special.items() if v > 0 and included.get(k)}
    a_gross = tax_balance + sum(a_includes.values(), ZERO)
    ftc = facts.next_year["expected_foreign_tax_credit"] if method.get("foreign_tax_credit_reduces_A") else ZERO
    apit = facts.next_year["expected_apit"] if method.get("expected_apit_reduces_A") else ZERO
    a_net = max(ZERO, a_gross - ftc - apit)
    rows = []
    for number, (row, due) in enumerate(zip(instalment_schedule(a_net, facts.next_year["expected_ait_wht"], method["B"], out),
                                            dates), start=1):
        rows.append({"number": number, "due_date": due, "B": row["B"], "C": out.m(row["C"]), "amount": out.m(row["E"])})
    if not any(facts.next_year.values()):
        result["assumption"] = "No next_year estimates given: expected APIT, AIT/WHT and foreign tax credit treated as zero."
    result.update({
        "status": "computed", "method": "standard basis (Method 1)",
        "A_gross_tax": out.m(a_gross), "A_includes": {k: out.m(v) for k, v in a_includes.items()},
        "less_expected_foreign_tax_credit": out.m(ftc),
        "less_expected_apit": out.m(apit), "A": out.m(a_net),
        "expected_ait_wht_in_C": out.m(facts.next_year["expected_ait_wht"]),
        "instalments": rows,
        "note": "Standard basis from this year's tax. Alternative bases apply only where taxable income is expected to fall or there was none (SEC/2026/E/06).",
        "trace": list(nxt.trace.values()),
    })
    return result


def instalment_schedule(a: Decimal, c: Decimal, b_values: list[int], out: Out | None = None) -> list[dict]:
    """E = (A - C) / B per instalment, C growing by each earlier instalment; rounded to the cent."""
    rows = []
    for b in b_values:
        exact = max(ZERO, (a - c) / Decimal(b))
        e = exact.quantize(CENT, rounding=ROUND_HALF_UP)
        if out is not None and e != exact:
            out.rounded = True
        rows.append({"B": b, "C": c, "E": e})
        c += e
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("facts", type=Path, help="facts JSON file")
    parser.add_argument("--rules-dir", type=Path, default=check_rules.RULES_DIR)
    parser.add_argument("--output", type=Path, help="write the result here instead of stdout")
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.facts.read_text(encoding="utf-8"), parse_float=Decimal)
        result = compute(raw, args.rules_dir)
    except CalcError as exc:
        print(json.dumps({"error": exc.as_dict()}, indent=2), file=sys.stderr)
        return exc.exit_code
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": {"kind": "invalid_input", "message": str(exc)}}, indent=2), file=sys.stderr)
        return 1
    text = json.dumps(result, indent=2, default=str) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
