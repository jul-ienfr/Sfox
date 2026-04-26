"""Log masking filter to prevent PII/card data leaks in logs."""

import re
import logging


class SensitiveDataFilter(logging.Filter):
    """Filters sensitive data from log records."""

    # Card number pattern (13-19 digits, possibly with spaces/dashes)
    _CARD_RE = re.compile(r'\b(\d{4})[- ]?(\d{4})[- ]?(\d{4})[- ]?(\d{1,7})\b')
    # CVV pattern (3-4 digits after keywords)
    _CVV_RE = re.compile(r'(cvv|cvc|csv|security.?code)["\s:=]+(\d{3,4})\b', re.IGNORECASE)
    # Email pattern
    _EMAIL_RE = re.compile(r'\b([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b')
    # Phone pattern (international)
    _PHONE_RE = re.compile(r'(\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b')

    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = self._mask(record.msg)
        if record.args:
            record.args = tuple(
                self._mask(str(a)) if isinstance(a, str) else a
                for a in (record.args if isinstance(record.args, tuple) else (record.args,))
            )
        return True

    def _mask(self, text: str) -> str:
        # Mask card numbers: keep first 4 and last 4
        text = self._CARD_RE.sub(r'\1 **** **** \4', text)
        # Mask CVV
        text = self._CVV_RE.sub(r'\1: ***', text)
        # Mask emails: keep first 2 chars + domain
        text = self._EMAIL_RE.sub(lambda m: m.group(1)[:2] + '***@' + m.group(2), text)
        return text


def install_log_masking():
    """Install the sensitive data filter on the root logger."""
    root = logging.getLogger()
    # Avoid double-install
    if not any(isinstance(f, SensitiveDataFilter) for f in root.filters):
        root.addFilter(SensitiveDataFilter())
