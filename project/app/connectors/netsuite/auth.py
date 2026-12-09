"""
NetSuite Authentication Helpers:
1. SuiteAnalytics Connect (ODBC) TBA HMAC-SHA256 Token Password
2. SuiteTalk REST / SuiteQL OAuth 1.0a TBA Authorization Header (HMAC-SHA256)
3. OAuth 2.0 Bearer Header helper
"""
import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import quote, urlparse, parse_qsl


def _pct_encode(value: str) -> str:
    return quote(str(value), safe="~")


def generate_odbc_tba_password(
    account_id: str,
    consumer_key: str,
    consumer_secret: str,
    token_id: str,
    token_secret: str,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> str:
    """
    Generate the 5-minute HMAC-SHA256 TBA password required by NetSuite SuiteAnalytics Connect (ODBC).
    Format: <AccountID>&<ConsumerKey>&<TokenID>&<Nonce>&<Timestamp>&<Signature>&HMAC-SHA256
    """
    nonce_val = nonce or secrets.token_hex(10)
    ts_val = timestamp or str(int(time.time()))
    base_string = f"{account_id}&{consumer_key}&{token_id}&{nonce_val}&{ts_val}"
    key = f"{consumer_secret}&{token_secret}".encode("utf-8")
    sig_raw = hmac.new(key, base_string.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.b64encode(sig_raw).decode("utf-8")
    return f"{base_string}&{sig_b64}&HMAC-SHA256"


def build_oauth1_tba_header(
    method: str,
    url: str,
    account_id: str,
    consumer_key: str,
    consumer_secret: str,
    token_id: str,
    token_secret: str,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> str:
    """
    Build an OAuth 1.0a HMAC-SHA256 Authorization header for NetSuite SuiteTalk REST / SuiteQL.
    Note: NetSuite realm uses uppercase account ID (e.g., 123456_SB1).
    """
    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

    oauth_params = {
        "oauth_consumer_key": consumer_key,
        "oauth_nonce": nonce or secrets.token_hex(12),
        "oauth_signature_method": "HMAC-SHA256",
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_token": token_id,
        "oauth_version": "1.0",
    }

    # Include query parameters in signature base string per OAuth 1.0a spec
    all_params: list[tuple[str, str]] = list(oauth_params.items())
    for k, v in parse_qsl(parsed.query, keep_blank_values=True):
        all_params.append((k, v))

    sorted_params = sorted((_pct_encode(k), _pct_encode(v)) for k, v in all_params)
    param_str = "&".join(f"{k}={v}" for k, v in sorted_params)

    base_string = "&".join([
        method.upper(),
        _pct_encode(base_url),
        _pct_encode(param_str),
    ])

    signing_key = f"{_pct_encode(consumer_secret)}&{_pct_encode(token_secret)}".encode("utf-8")
    sig_raw = hmac.new(signing_key, base_string.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.b64encode(sig_raw).decode("utf-8")

    realm = account_id.upper().replace("-", "_")
    header_parts = [f'realm="{_pct_encode(realm)}"']
    for k, v in sorted(oauth_params.items()):
        header_parts.append(f'{k}="{_pct_encode(v)}"')
    header_parts.append(f'oauth_signature="{_pct_encode(sig_b64)}"')

    return "OAuth " + ", ".join(header_parts)
