from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import dns.exception
import dns.resolver


DEFAULT_RECORD_TYPES: List[str] = [
    "A",
    "AAAA",
    "CAA",
    "CNAME",
    "MX",
    "NS",
    "PTR",
    "SOA",
    "SRV",
    "TXT",
]


class DNSLookupRequest(BaseModel):
    domain: str = Field(..., description="Domain name or URL to inspect.")
    record_types: List[str] | None = Field(
        None,
        description="Optional list of specific DNS record types to fetch. Defaults to a standard set.",
    )


class DNSLookupResponse(BaseModel):
    domain: str
    records: Dict[str, List[str]]


app = FastAPI(
    title="DNS Lookup Service",
    description="Perform direct DNS lookups for common record types without relying on third-party services.",
)


@app.get("/health", tags=["system"])
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/dns/lookup", response_model=DNSLookupResponse, tags=["dns"])
def dns_lookup(payload: DNSLookupRequest) -> DNSLookupResponse:
    clean_domain = _normalize_domain(payload.domain)
    if not clean_domain:
        raise HTTPException(status_code=400, detail="A valid domain is required")
    record_types = _prepare_record_types(payload.record_types)
    resolver = _build_resolver()

    records: Dict[str, List[str]] = {}
    for record_type in record_types:
        try:
            answer = resolver.resolve(clean_domain, record_type, raise_on_no_answer=False)
        except dns.resolver.NXDOMAIN as exc:
            raise HTTPException(status_code=404, detail=f"Domain '{clean_domain}' does not exist") from exc
        except dns.resolver.Timeout as exc:
            raise HTTPException(status_code=504, detail=f"Timeout querying {record_type} records") from exc
        except dns.resolver.NoNameservers as exc:
            raise HTTPException(status_code=502, detail="No nameservers responded to the query") from exc
        except dns.exception.DNSException as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        if answer.rrset is None:
            records[record_type] = []
            continue

        formatted_values = [_format_rdata(record_type, rdata) for rdata in answer]
        # Filter out empty strings to keep the response clean.
        filtered_values = [value for value in formatted_values if value]
        records[record_type] = filtered_values

    return DNSLookupResponse(domain=clean_domain, records=records)


def _normalize_domain(domain: str) -> str:
    candidate = domain.strip().lower()
    for scheme in ("http://", "https://"):
        if candidate.startswith(scheme):
            candidate = candidate[len(scheme) :]
            break
    candidate = candidate.split("/", 1)[0]
    return candidate.rstrip(".")


def _prepare_record_types(requested_types: List[str] | None) -> List[str]:
    if not requested_types:
        return DEFAULT_RECORD_TYPES

    normalized = []
    for record_type in requested_types:
        trimmed = record_type.strip().upper()
        if not trimmed:
            continue
        normalized.append(trimmed)

    return normalized or DEFAULT_RECORD_TYPES


def _build_resolver() -> dns.resolver.Resolver:
    resolver = dns.resolver.Resolver()
    resolver.timeout = 5.0
    resolver.lifetime = 10.0
    return resolver


def _format_rdata(record_type: str, rdata: Any) -> str:
    match record_type:
        case "A" | "AAAA":
            return rdata.address
        case "NS":
            return str(rdata.target).rstrip(".")
        case "MX":
            return f"{rdata.preference} {str(rdata.exchange).rstrip('.')}"
        case "TXT":
            return "".join(part.decode("utf-8", errors="ignore") for part in rdata.strings)
        case "SOA":
            return " ".join(
                [
                    str(rdata.mname).rstrip("."),
                    str(rdata.rname).rstrip("."),
                    str(rdata.serial),
                    str(rdata.refresh),
                    str(rdata.retry),
                    str(rdata.expire),
                    str(rdata.minimum),
                ]
            )
        case "SRV":
            return f"{rdata.priority} {rdata.weight} {rdata.port} {str(rdata.target).rstrip('.')}"
        case "CNAME":
            return str(rdata.target).rstrip(".")
        case "PTR":
            return str(rdata.target).rstrip(".")
        case "CAA":
            return f"{rdata.flag} {rdata.tag} {rdata.value}"
        case _:
            # Fallback to dnspython's formatting for unhandled record types.
            return rdata.to_text().rstrip(".")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
