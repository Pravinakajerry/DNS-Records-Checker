# DNS Checker API

Minimal FastAPI service for verifying domain connectivity by querying DNS records directly (no third-party lookups).

## Quick Start

1. **Create & activate a virtualenv** (directory name must avoid `:` on macOS):
   ```bash
   python3 -m venv ~/.virtualenvs/dns-checker
   source ~/.virtualenvs/dns-checker/bin/activate
   ```
2. **Install dependencies**:
   ```bash
   pip install -r "requirements.txt"
   ```
3. **Run the API**:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```

## Usage

Send the domain (optionally specific record types) to `/dns/lookup`.

```bash
curl -X POST http://127.0.0.1:8000/dns/lookup \
     -H 'Content-Type: application/json' \
     -d '{"domain":"example.com"}'
```

The response lists every requested record type. Empty arrays mean the domain does not publish that record (helpful when verifying A/AAAA, NS, MX, etc.).

```json
{
  "domain": "nodes.agency",
  "records": {
    "A": ["216.198.79.1"],
    "AAAA": [],
    "NS": ["dns2.registrar-servers.com", "dns1.registrar-servers.com"],
    "TXT": ["v=spf1 include:spf.efwd.registrar-servers.com ~all"]
  }
}
```

Health check: `GET /health` returns `{"status": "ok"}`.

> Built to support the domain connection verification workflow—confirm addressability, authoritative nameservers, and other DNS signals in one shot.
