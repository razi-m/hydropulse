"""Metadata of a CKAN dataset on the National Water Data Portal."""

import json
from urllib.parse import quote

from .archive import Resource
from .fetch import FetchError, Fetcher

BASE = "https://nwdp.nwic.gov.in/api/3/action"
GROUNDWATER = "ground-water-level-telemetry-daily-telangana-gw"
DATASETS = {
    "groundwater": GROUNDWATER,
    "rainfall-telangana": "rainfall-telemetry-hourly-telangana-sw",
    "rainfall-cwc": "rainfall-cwc-telemetry-hourly",
    "rainfall-imd": "rainfall-daily-imd",
}


def package(fetcher: Fetcher, dataset_id: str, base: str = BASE) -> dict:
    body = fetcher.get_bytes(f"{base}/package_show?id={quote(dataset_id)}")
    try:
        reply = json.loads(body.decode("utf-8"))
        if not reply["success"]:
            raise FetchError("the portal reported failure")
        return reply["result"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise FetchError(f"unexpected metadata reply: {error}") from error


def resources(result: dict) -> list[Resource]:
    out = []
    for item in result.get("resources", []):
        checksum = (item.get("hash") or "").strip().lower().removeprefix("md5:")
        size = item.get("size")
        out.append(Resource(
            dataset_id=result.get("name", ""), resource_id=str(item.get("id", "")),
            url=str(item.get("url", "")), name=str(item.get("name", "")),
            extension=str(item.get("format") or "csv").strip().lower() or "csv",
            publisher_md5=checksum if len(checksum) == 32
            and all(c in "0123456789abcdef" for c in checksum) else None,
            published_modified=item.get("last_modified") or item.get("metadata_modified"),
            published_size=int(size) if str(size).isdigit() else None,
            licence=result.get("license_title") or result.get("license_id")))
    return out
