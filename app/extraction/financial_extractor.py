"""Financial data extraction from bills, claims, and invoices."""

from __future__ import annotations
import re
from loguru import logger
from app.models.schemas import FinancialExtraction, FinancialInfo, BillingLineItem


class FinancialExtractor:
    """Extracts financial/billing information from medical documents."""

    # Common currency patterns
    CURRENCY_PATTERN = r"(?:Rs\.?|INR|₹|\$|USD)?\s*([,\d]+\.?\d{0,2})"

    def extract(self, text: str) -> FinancialExtraction:
        """Extract all financial data from text."""
        if not text:
            return FinancialExtraction()

        return FinancialExtraction(
            financial=FinancialInfo(
                total_charges=self._extract_total(text, "charges"),
                total_paid=self._extract_total(text, "paid"),
                insurance_covered=self._extract_total(text, "insurance"),
                patient_responsibility=self._extract_total(text, "patient"),
                line_items=self._extract_line_items(text),
                claim_number=self._extract_claim_number(text),
                bill_date=self._extract_bill_date(text),
            )
        )

    def _extract_total(self, text: str, field_type: str) -> float | None:
        """Extract total amounts by type."""
        patterns = {
            "charges": [
                r"(?:total\s+(?:charges?|amount|bill))[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:grand\s+total)[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:net\s+(?:amount|payable))[:\s]*" + self.CURRENCY_PATTERN,
            ],
            "paid": [
                r"(?:(?:total\s+)?(?:amount\s+)?paid)[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:payment\s+received)[:\s]*" + self.CURRENCY_PATTERN,
            ],
            "insurance": [
                r"(?:insurance\s+(?:covered|paid|amount))[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:tpa\s+(?:approved|paid))[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:insurer\s+(?:share|amount))[:\s]*" + self.CURRENCY_PATTERN,
            ],
            "patient": [
                r"(?:patient\s+(?:responsibility|share|payable|due))[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:co[\s-]?pay(?:ment)?)[:\s]*" + self.CURRENCY_PATTERN,
                r"(?:out[\s-]?of[\s-]?pocket)[:\s]*" + self.CURRENCY_PATTERN,
            ],
        }

        for pattern in patterns.get(field_type, []):
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return self._parse_amount(match.group(1))
        return None

    def _extract_line_items(self, text: str) -> list[BillingLineItem]:
        """Extract billing line items."""
        items = []

        # Pattern: description followed by amounts
        # Matches lines like: "Room Charges (5 days)    5,000.00    25,000.00"
        line_pattern = r"(?:^|\n)\s*(?:\d+[\.\)]?\s+)?([A-Za-z][\w\s/\(\)\-,]+?)\s{2,}" + self.CURRENCY_PATTERN + r"(?:\s+" + self.CURRENCY_PATTERN + r")?"

        for match in re.finditer(line_pattern, text, re.MULTILINE):
            desc = match.group(1).strip()
            if desc and len(desc) > 2:
                amount1 = self._parse_amount(match.group(2))
                amount2 = self._parse_amount(match.group(3)) if match.lastindex >= 3 and match.group(3) else None

                items.append(BillingLineItem(
                    description=desc,
                    unit_price=amount1,
                    total_price=amount2 or amount1,
                ))

        # Pattern for table-like formats: code | description | qty | amount
        table_pattern = r"(\d{5})\s*\|?\s*(.+?)\s*\|?\s*(\d+)\s*\|?\s*" + self.CURRENCY_PATTERN
        for match in re.finditer(table_pattern, text):
            items.append(BillingLineItem(
                description=match.group(2).strip(),
                code=match.group(1),
                quantity=int(match.group(3)),
                total_price=self._parse_amount(match.group(4)),
            ))

        return items[:50]

    def _extract_claim_number(self, text: str) -> str | None:
        patterns = [
            r"(?:claim\s+(?:no|number|id|#))[:\s]+(\S+)",
            r"(?:claim)[:\s#]+([A-Z0-9\-]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None

    def _extract_bill_date(self, text: str) -> str | None:
        patterns = [
            r"(?:bill|invoice|billing)\s+date[:\s]+(\S+)",
            r"(?:date\s+of\s+(?:bill|invoice))[:\s]+(\S+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return None

    def _parse_amount(self, amount_str: str | None) -> float | None:
        """Parse amount string to float."""
        if not amount_str:
            return None
        try:
            cleaned = amount_str.replace(",", "").strip()
            return float(cleaned)
        except (ValueError, AttributeError):
            return None
