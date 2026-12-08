"""Wait until Zenodo serves the archive, or say it is down.

The network jobs of the CI read every database from Zenodo. When Zenodo is
down (it answered 504 for two hours on 2026-12-06), each download waits and
retries, and the job ends cancelled at its time limit, with nothing to say
why. This step runs first: it downloads a few archived files the release
reads, as pyvoa does, and checks them against `pyvoa/archive.json`. It
passes as soon as one round gets them all; after ATTEMPTS rounds, PAUSE
seconds apart, it fails the job with an error naming Zenodo. A file whose
checksum differs fails at once: that is a finding, not an outage.

Standard library only, so that it runs before pyvoa is installed.

Project : pyvoa
Authors : Tristan Beau, Julien Browaeys, Olivier Dadoun
Copyright ©pyvoa_org
License : see the joint LICENSE file
"""

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ATTEMPTS = 15
PAUSE = 60
RECORDS = 3


def probes():
    """Return the files to fetch: the smallest of each record, RECORDS of them.

    The records whose smallest file is the smallest, so that a round takes
    seconds; the Bulk record, with its pages of a few kilobytes, among them.

    Returns
    -------
    list of tuple
        (url, md5) for each file.
    """
    listed = json.loads(Path("pyvoa/archive.json").read_text(encoding="utf-8"))["files"]
    by_record = {}
    for key, entry in listed.items():
        record, name = key.split("/", 1)
        by_record.setdefault(record, []).append((entry["size"], name, entry["md5"]))
    smallest = sorted(by_record, key=lambda r: min(by_record[r]))[:RECORDS]
    files = []
    for record in smallest:
        _, name, md5 = min(by_record[record])
        url = f"https://zenodo.org/api/records/{record}/files/{urllib.parse.quote(name)}/content"
        files.append((url, md5))
    return files


def fetch(url):
    """Return the content of url, or raise what the download met.

    Parameters
    ----------
    url : str
        the address to fetch.

    Returns
    -------
    bytes
        the content.
    """
    request = urllib.request.Request(url, headers={"User-Agent": "pyvoa-ci"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return answer.read()


def summary(line):
    """Print line and add it to the job summary.

    Parameters
    ----------
    line : str
        the text, in GitHub's Markdown.
    """
    print(line)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def main():
    """Probe Zenodo until it serves every file, or ATTEMPTS rounds failed.

    Returns
    -------
    int
        the exit status: 0 when Zenodo serves the archive.
    """
    files = probes()
    for attempt in range(1, ATTEMPTS + 1):
        failures = []
        for url, md5 in files:
            start = time.monotonic()
            try:
                content = fetch(url)
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                failures.append(f"{url}: {error}")
                continue
            if hashlib.md5(content).hexdigest() != md5:
                print(f"::error title=Zenodo archive changed::{url} is not the file "
                      "pyvoa/archive.json lists")
                return 1
            print(f"{url}: 200, {len(content)} bytes in {time.monotonic() - start:.1f} s")
        if not failures:
            if attempt > 1:
                summary(f"Zenodo served the archive at attempt {attempt}.")
            return 0
        for failure in failures:
            print(f"attempt {attempt}/{ATTEMPTS}: {failure}")
        if attempt < ATTEMPTS:
            time.sleep(PAUSE)
    summary(f"**Zenodo unavailable**: {len(failures)} of {len(files)} archived files "
            f"still failing after {ATTEMPTS} attempts, {PAUSE} s apart. "
            "The tests did not run: run the job again once Zenodo answers.")
    for failure in failures:
        summary(f"- {failure}")
    print(f"::error title=Zenodo unavailable::the archive did not answer for "
          f"{ATTEMPTS * PAUSE // 60} minutes; the tests did not run")
    return 1


if __name__ == "__main__":
    sys.exit(main())
