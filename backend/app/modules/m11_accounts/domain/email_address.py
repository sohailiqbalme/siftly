"""Email canonicalization: one form for storage, lookup, and rate-limit keys."""

import unicodedata


def normalize_email(email: str) -> str:
    """Return the canonical form of `email` (NFKC, trimmed, casefolded).

    NFKC folds compatibility variants (e.g. fullwidth ``ｕｓｅｒ＠…``)
    onto the plain form, so a variant spelling can never register a
    second account, bypass a lockout, or split a rate-limit bucket
    from the account it targets. Register, login, password reset,
    admin creation, and every auth rate-limit key use this one form.
    """
    return unicodedata.normalize("NFKC", email).strip().casefold()
