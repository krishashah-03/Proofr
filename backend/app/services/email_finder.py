"""
Founder email finding + verification (free, no API keys).

1. candidates  first@, first.last@, firstlast@, flast@, f.last@, firstl@
2. MX lookup   does the domain receive mail at all?
3. SMTP RCPT   ask the mail server if the mailbox exists (nothing is sent)
4. catch-all   if a random address is also accepted, results are unverifiable

Port 25 is blocked on most home ISPs; then we stop at MX + pattern and say so.
"""

import random
import re
import smtplib
import string
import time
from typing import Dict, List, Optional

import dns.resolver


def candidates(full_name: str, domain: str) -> List[str]:
    parts = [re.sub(r"[^a-z]", "", p) for p in (full_name or "").lower().split()]
    parts = [p for p in parts if p]
    if not parts or not domain:
        return []
    f, l = parts[0], (parts[-1] if len(parts) > 1 else "")
    out = [f"{f}@{domain}"]
    if l:
        out += [f"{f}.{l}@{domain}", f"{f}{l}@{domain}", f"{f[0]}{l}@{domain}",
                f"{f[0]}.{l}@{domain}", f"{f}{l[0]}@{domain}"]
    return out


def mx_host(domain: str) -> Optional[str]:
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=5)
        return str(sorted(answers, key=lambda r: r.preference)[0].exchange).rstrip(".")
    except Exception:
        return None


def rcpt_ok(mx: str, email: str) -> Optional[bool]:
    """True/False, or None if the check couldn't run (port 25 blocked, timeout)."""
    try:
        with smtplib.SMTP(mx, 25, timeout=8) as s:
            s.helo("example.com")
            s.mail("probe@example.com")
            code, _ = s.rcpt(email)
            return code in (250, 251)
    except Exception:
        return None


def verify(full_name: str, domain: str, known_email: Optional[str] = None) -> Dict:
    mx = mx_host(domain)
    result = {"mx": bool(mx), "mx_host": mx, "smtp": None, "catch_all": None,
              "email": known_email, "status": "no_mx"}
    if not mx:
        return result
    fake = "".join(random.choices(string.ascii_lowercase, k=12)) + "@" + domain
    catch_all = rcpt_ok(mx, fake)
    result["catch_all"] = catch_all
    to_check = ([known_email] if known_email else []) + candidates(full_name, domain)
    if catch_all is None:
        result.update(status="mx_only_smtp_blocked", email=known_email or (to_check[:1] or [None])[0])
        return result
    if catch_all:
        result.update(status="likely_catch_all", email=known_email or (to_check[:1] or [None])[0])
        return result
    for e in dict.fromkeys(to_check):
        time.sleep(1)  # be polite to mail servers
        if rcpt_ok(mx, e):
            result.update(status="verified", smtp=True, email=e)
            return result
    result.update(status="not_found", smtp=False)
    return result
