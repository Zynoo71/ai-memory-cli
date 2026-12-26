"""Secret and IP address scanner shared by memory-sync and memory-approve.

As a script: secret_scan.py FILE prints the first finding and exits 1, or exits 0 if clean.
"""
import ipaddress
import re
import sys

# A value assigned to one of these names is treated as a secret. A prefix such as DB_ or OPENAI_ is allowed.
_NAMES = (
    r"(?:api|secret|access|private|encryption)[_-]?key"
    r"|(?:access|auth|refresh|bearer|bot)?[_-]?token"
    r"|(?:client|app)?[_-]?secret"
    r"|passw(?:or)?d|pwd"
    r"|密码|口令|密钥|令牌"
)
_VALUE = r"['\"]?([!#-&(-_a-~]{8,})"

_TOKEN_PATTERNS = [
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("api-sk-token", re.compile(r"\bsk-(?:proj-|ant-api\d+-)?[A-Za-z0-9_-]{20,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("vendor-token", re.compile(r"\b(?:glpat-|hf_|npm_|sk_live_|xai-)[A-Za-z0-9_-]{20,}\b")),
    ("private-key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]
_ASSIGNED = re.compile(rf"(?i)(?<![A-Za-z0-9])(?:{_NAMES})\s*(?:[:=：]|是|为)\s*{_VALUE}")
_URL_PASSWORD = re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s/@]{6,})@")

_PLACEHOLDER = re.compile(
    r"(?i)your[_-]|example|placeholder|redacted|changeme|\*{4,}|x{6,}|<[^>]+>|\$\{[^}]+\}|getenv|environ|process\.env"
)
# $NAME, $(command), a path under ~ and a web page all point at a secret kept elsewhere.
_REFERENCE = re.compile(r"\$[A-Z_][A-Z0-9_]*$|\$\(|~/|https?://")

_IPV4 = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.]*\d)")
_IPV6 = re.compile(r"(?<![\w:.])[0-9A-Fa-f]{1,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])")
_DOC_NETS = [
    ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")
]


def _is_secret_value(value):
    if _PLACEHOLDER.search(value) or _REFERENCE.match(value):
        return False
    if value.lower() in ("password", "passwd"):
        return False
    has_digit = any(c.isdigit() for c in value)
    has_alpha = any(c.isalpha() for c in value)
    return len(value) >= 12 or (has_digit and has_alpha)


def _is_device_ip(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False
    if ip.is_loopback or ip.is_unspecified or ip.is_multicast or text == "255.255.255.255":
        return False
    # A trailing zero is a network (10.0.0.0/8) or a version number, not a device.
    if text.endswith((".0", "::")):
        return False
    return not any(ip in net for net in _DOC_NETS if net.version == ip.version)


def find_in_line(line):
    """Return the label of the first secret or device IP in the line, or None."""
    for label, rx in _TOKEN_PATTERNS:
        if any(not _PLACEHOLDER.search(m.group(0)) for m in rx.finditer(line)):
            return label
    if any(_is_secret_value(m.group(1)) for m in _ASSIGNED.finditer(line)):
        return "assigned-secret"
    if any(_is_secret_value(m.group(1)) for m in _URL_PASSWORD.finditer(line)):
        return "url-password"
    if any(_is_device_ip(m.group(0)) for rx in (_IPV4, _IPV6) for m in rx.finditer(line)):
        return "ip-address"
    return None


def find_in_text(text):
    """Return "line N (label)" for the first finding, or None."""
    for lineno, line in enumerate(text.split("\n"), 1):
        label = find_in_line(line)
        if label:
            return f"line {lineno} ({label})"
    return None


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        finding = find_in_text(fh.read())
    if finding:
        print(finding)
        sys.exit(1)
