"""Read-only, complete Supabase Storage object backup (including old versions).

Run locally: python -m app.scripts.backup_supabase_storage
No packages or database connection required. Credentials are input via
getpass, used only in authenticated HTTPS headers, and never written to disk.
The archive includes a manifest mapping hashed filenames to original keys.
Keep the resulting archive in encrypted/private storage, never GitHub.
"""
from datetime import datetime, timezone
from getpass import getpass
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import argparse
import json
import os
import sys
import zipfile

CHUNK = 1024 * 1024


def request(url, key, body=None):
    headers = {"apikey": key}
    if key.count(".") == 2:  # Legacy service-role JWT
        headers["Authorization"] = f"Bearer {key}"
    if body is not None:
        headers["Content-Type"] = "application/json"
    return urlopen(Request(url, data=None if body is None else json.dumps(body).encode(),
                           headers=headers), timeout=90)


def inventory(base, key, bucket):
    stack = [""]
    objects = {}
    while stack:
        prefix = stack.pop()
        offset = 0
        while True:
            with request(base + "/object/list/" + quote(bucket, safe=""), key, {
                "prefix": prefix, "limit": 100, "offset": offset,
                "sortBy": {"column": "name", "order": "asc"}
            }) as response:
                entries = json.load(response)
            if not isinstance(entries, list):
                raise RuntimeError("Invalid storage listing")
            for entry in entries:
                name = entry["name"]
                path = f"{prefix}/{name}" if prefix else name
                if entry.get("id") is None:
                    stack.append(path)
                else:
                    if path in objects:
                        raise RuntimeError("Duplicate storage key during pagination")
                    meta = entry.get("metadata") or {}
                    objects[path] = {"id": entry["id"], "size": meta.get("size"),
                                     "updated_at": entry.get("updated_at"),
                                     "etag": meta.get("eTag") or meta.get("etag"),
                                     "mimetype": meta.get("mimetype")}
            if len(entries) < 100:
                break
            offset += len(entries)
    return objects


def backup(base, key, bucket, output):
    before = inventory(base, key, bucket)
    if not before:
        raise RuntimeError("Bucket had no accessible objects; verify project and credentials")
    manifest = {"bucket": bucket, "created_utc": datetime.now(timezone.utc).isoformat(), "objects": []}
    temp = output.with_suffix(".partial")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3,
                             allowZip64=True) as archive:
            for index, (path, meta) in enumerate(sorted(before.items()), 1):
                name = "objects/" + sha256(path.encode()).hexdigest()
                digest = sha256()
                size = 0
                with request(base + "/object/authenticated/" + quote(bucket, safe="") + "/" +
                             quote(path, safe="/"), key) as response, archive.open(name, "w", force_zip64=True) as handle:
                    while True:
                        chunk = response.read(CHUNK)
                        if not chunk:
                            break
                        handle.write(chunk)
                        digest.update(chunk)
                        size += len(chunk)
                if meta["size"] is not None and int(meta["size"]) != size:
                    raise RuntimeError("Object size changed during backup; retry")
                manifest["objects"].append({"key": path, "archive_path": name, "bytes": size,
                                            "sha256": digest.hexdigest(), **meta})
                print(f"Verified object {index}/{len(before)}", flush=True)
            if inventory(base, key, bucket) != before:
                raise RuntimeError("Bucket changed during backup; retry after uploads finish")
            archive.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        # Reopen archive and verify contents, not only the download.
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Archive CRC verification failed")
            for item in manifest["objects"]:
                digest = sha256()
                with archive.open(item["archive_path"]) as handle:
                    for chunk in iter(lambda: handle.read(CHUNK), b""):
                        digest.update(chunk)
                if digest.hexdigest() != item["sha256"]:
                    raise RuntimeError("Archive SHA256 verification failed")
        os.replace(temp, output)
        print(f"BACKUP VERIFIED: {len(before)} objects; {sum(x['bytes'] for x in manifest['objects'])} bytes")
        print(f"Archive: {output}")
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-url", default="https://krmayhgoqvludrzyoxoz.supabase.co")
    parser.add_argument("--bucket", default="question-papers")
    parser.add_argument("--output-directory", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SmartPYQ-Backup")
    args = parser.parse_args()
    url = urlsplit(args.project_url.rstrip("/"))
    if url.scheme != "https" or not url.hostname or not url.hostname.endswith(".supabase.co") or url.path or url.query or url.fragment or url.username or url.password or url.port:
        parser.error("Use the HTTPS Supabase project URL only")
    key = getpass("Supabase server-side service-role/secret key (hidden): ").strip()
    if not key:
        parser.error("A server-side storage credential is required")
    args.output_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = args.output_directory / ("smartpyq-storage-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".zip")
    try:
        backup(args.project_url.rstrip("/") + "/storage/v1", key, args.bucket, output)
    except HTTPError as e:
        print(f"BACKUP FAILED: Supabase HTTP {e.code}. No complete archive created.", file=sys.stderr)
        return 1
    except Exception as e:
        # Do not print response bodies or any request headers.
        print(f"BACKUP FAILED: {type(e).__name__}. No complete archive created.", file=sys.stderr)
        return 1
    finally:
        key = None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
