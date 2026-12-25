"""
ZUGZWANG - Jobsuche API client
Lightweight client for the Arbeitsagentur Jobsuche JSON endpoints.

This client is intentionally small:
- fetches structured search results directly from the API
- converts them into the app's LeadRecord shape
- leaves browser detail crawling to the existing scraper as fallback
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

from ..core.logger import get_logger
from ..core.models import EmailSource, LeadDeduplicator, LeadRecord, SearchConfig, SourceType
from .email_extractor import deduplicate_emails, extract_emails_from_text

logger = get_logger(__name__)

API_BASE_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service"
API_SEARCH_PATH = "/pc/v6/jobs"
API_DETAIL_PATH = "/pc/v4/jobdetails"
DEFAULT_API_KEY = "jobboerse-jobsuche"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


class JobsucheAPIError(RuntimeError):
    """Raised when the Jobsuche API request fails or returns malformed data."""


@dataclass(frozen=True)
class JobsucheQuery:
    params: dict[str, Any]
    url: str


def resolve_offer_type_code(offer_type: str) -> Optional[int]:
    mapping = {
        "arbeit": 1,
        "ausbildung": 4,
        "ausbildung/duales studium": 4,
        "praktikum": 34,
        "praktikum/trainee/werkstudent": 34,
        "selbstständigkeit": 2,
        "selbstaendigkeit": 2,
        "selbststÃ¤ndigkeit": 2,
    }
    return mapping.get((offer_type or "").strip().lower())


def build_jobsuche_query(config: SearchConfig, page: int, page_size: int) -> JobsucheQuery:
    location = config.city or config.region
    if not location and config.country and config.country != "Germany":
        location = config.country

    params: dict[str, Any] = {
        "page": page,
        "size": page_size,
        "pav": "false",
    }

    if config.job_title:
        params["was"] = config.job_title
    if location:
        params["wo"] = location

    offer_code = resolve_offer_type_code(config.offer_type)
    if offer_code is not None:
        params["angebotsart"] = offer_code
        
    if config.radius:
        params["umkreis"] = config.radius

    if getattr(config, "published_days", None):
        days = int(config.published_days)
        if days > 0:
            params["veroeffentlichtseit"] = min(100, days)

    query_string = urlencode(params, doseq=True)
    return JobsucheQuery(
        params=params,
        url=f"{API_BASE_URL}{API_SEARCH_PATH}?{query_string}",
    )


def _format_address(arbeitsort: dict[str, Any]) -> str:
    parts: list[str] = []

    street = str(arbeitsort.get("strasse") or "").strip()
    postal = str(arbeitsort.get("plz") or "").strip()
    city = str(arbeitsort.get("ort") or "").strip()
    region = str(arbeitsort.get("region") or "").strip()
    country = str(arbeitsort.get("land") or "").strip()

    if street:
        parts.append(street)
    line_two_bits = " ".join(part for part in [postal, city] if part)
    if line_two_bits:
        parts.append(line_two_bits)
    if region and region not in {city, postal}:
        parts.append(region)
    if country and country not in {city, region}:
        parts.append(country)

    return ", ".join(parts)


def _extract_location(payload: dict[str, Any]) -> dict[str, Any]:
    arbeitsort = payload.get("arbeitsort")
    if isinstance(arbeitsort, dict) and arbeitsort:
        return arbeitsort
    locs = payload.get("stellenlokationen")
    if isinstance(locs, list) and locs:
        first = locs[0]
        if isinstance(first, dict) and isinstance(first.get("adresse"), dict):
            return first["adresse"]
    return {}


def _clean_description_emails(text: str) -> list[str]:
    if not text:
        return []
    # Separate concatenated labels like ".deTelefon:" or ".comFax" before extraction
    normalized = re.sub(
        r"(\.[a-z]{2,4})(Telefon|Tel|Fax|Mobil|Handy|Web|Homepage|E-Mail|Mail|Ansprechpartner)\b",
        r"\1 \2",
        text,
        flags=re.IGNORECASE,
    )
    return deduplicate_emails(extract_emails_from_text(normalized))


def job_payload_to_record(payload: dict[str, Any], config: SearchConfig) -> LeadRecord:
    arbeitsort = _extract_location(payload)
    city = str(arbeitsort.get("ort") or arbeitsort.get("region") or "").strip()
    postal_code = str(arbeitsort.get("plz") or "").strip() or None
    region = str(arbeitsort.get("region") or "").strip() or None
    country = str(arbeitsort.get("land") or config.country or "").strip() or None

    company = str(payload.get("firma") or payload.get("arbeitgeber") or "").strip() or None
    title = str(
        payload.get("stellenangebotsTitel")
        or payload.get("beruf")
        or payload.get("titel")
        or payload.get("hauptberuf")
        or ""
    ).strip() or None
    pub_date = str(
        payload.get("datumErsteVeroeffentlichung")
        or payload.get("aktuelleVeroeffentlichungsdatum")
        or ""
    ).strip() or None
    ext_url = str(payload.get("externeURL") or "").strip() or None

    record = LeadRecord(
        source_type=SourceType.JOBSUCHE,
        source_url=None,
        search_query=" · ".join(filter(None, [config.job_title, config.city or config.region, config.country])),
        company_name=company,
        job_title=title,
        website=ext_url,
        publication_date=pub_date,
        address=_format_address(arbeitsort) or None,
        city=city or None,
        region=region,
        country=country,
        postal_code=postal_code,
        notes=_build_notes(payload),
    )
    return record.normalize()


def _build_notes(payload: dict[str, Any]) -> Optional[str]:
    notes: list[str] = []
    refnr = payload.get("referenznummer") or payload.get("refnr")
    if refnr:
        notes.append(f"refnr={refnr}")
    if payload.get("hashId"):
        notes.append(f"hashId={payload['hashId']}")
    eintritt = payload.get("eintrittsdatum") or (payload.get("eintrittszeitraum") or {}).get("von")
    if eintritt:
        notes.append(f"eintrittsdatum={eintritt}")
    mod_ts = payload.get("aenderungsdatum") or payload.get("modifikationsTimestamp")
    if mod_ts:
        notes.append(f"modifikationsTimestamp={mod_ts}")
    return " | ".join(notes) if notes else None


class JobsucheAPIClient:
    """Small async client for Jobsuche listing requests."""

    def __init__(self, api_key: Optional[str] = None, verify: bool = False):
        self.api_key = api_key or os.getenv("JOBSUCHE_API_KEY") or DEFAULT_API_KEY
        self.verify = verify
        self._headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Host": "rest.arbeitsagentur.de",
            "X-API-Key": self.api_key,
            "Connection": "keep-alive",
            "Accept": "application/json",
        }

    async def _enrich_detail(
        self,
        client: httpx.AsyncClient,
        sem: asyncio.Semaphore,
        record: LeadRecord,
        refnr: str,
    ) -> None:
        if not refnr:
            return
        encoded = base64.b64encode(refnr.encode("utf-8")).decode("ascii")
        async with sem:
            try:
                resp = await client.get(f"{API_DETAIL_PATH}/{encoded}")
                if resp.status_code != 200:
                    return
                detail = resp.json()
                desc = str(detail.get("stellenangebotsBeschreibung") or "").strip()
                if desc and not record.description:
                    clean_desc = re.sub(r"[*_`#]+", "", desc)
                    clean_desc = re.sub(r"\s+", " ", clean_desc).strip()
                    record.description = clean_desc[:1200]
                emails = _clean_description_emails(desc)
                if emails and not record.email:
                    record.email = emails[0]
                    record.email_source = EmailSource.JOB_LISTING
            except Exception:
                pass

    async def fetch_records(
        self,
        config: SearchConfig,
        include_details: bool = False,
    ) -> list[LeadRecord]:
        records: list[LeadRecord] = []
        refnrs: list[str] = []
        dedup = LeadDeduplicator(dedupe_by_company_name=True)
        max_results = max(1, int(config.max_results or 100))
        page_size = min(100, max_results)
        page = 1

        async with httpx.AsyncClient(
            base_url=API_BASE_URL,
            headers=self._headers,
            timeout=httpx.Timeout(8.0, connect=4.0),
            verify=self.verify,
        ) as client:
            while len(records) < max_results:
                query = build_jobsuche_query(config, page=page, page_size=page_size)
                response = await client.get(API_SEARCH_PATH, params=query.params)
                response.raise_for_status()

                payload = response.json()
                raw_items = payload.get("ergebnisliste")
                if raw_items is None:
                    raw_items = payload.get("stellenangebote")
                items = raw_items or []
                if not isinstance(items, list):
                    raise JobsucheAPIError("Unexpected Jobsuche API response: job list missing")

                if not items:
                    break

                for item in items:
                    if not isinstance(item, dict):
                        continue

                    record = job_payload_to_record(item, config)
                    record.source_url = query.url
                    is_new, _ = dedup.add(record.normalize())
                    if not is_new:
                        continue
                    records.append(record)
                    refnrs.append(str(item.get("referenznummer") or item.get("refnr") or "").strip())
                    if len(records) >= max_results:
                        break

                if len(items) < page_size:
                    break
                page += 1

            if include_details and records:
                sem = asyncio.Semaphore(24)
                tasks = [
                    asyncio.create_task(self._enrich_detail(client, sem, rec, ref))
                    for rec, ref in zip(records, refnrs)
                ]
                done, pending = await asyncio.wait(tasks, timeout=22.0)
                for t in pending:
                    t.cancel()

        if config.latest_offers_only:
            records.sort(
                key=_publication_sort_key,
                reverse=True,
            )

        if include_details and records:
            records, _ = LeadDeduplicator.deduplicate_list(records)

        logger.info("Jobsuche API returned %s structured records", len(records))
        return records


def _publication_sort_key(record: LeadRecord) -> tuple[int, str]:
    if not record.publication_date:
        return (0, "")

    value = record.publication_date.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            dt = datetime.strptime(value, fmt)
            return (1, dt.isoformat())
        except ValueError:
            continue

    return (1, value)

# 1.5.3
