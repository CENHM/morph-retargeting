#!/usr/bin/env python3
"""Download the selected AMASS SMPL+H G archives."""

import argparse
import os
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests
from tqdm import tqdm


def download_data(url_file: Path, out_folder: Path, dry_run: bool) -> None:
    urls = [
        line.strip()
        for line in url_file.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if dry_run:
        print(f"Selected {len(urls)} archives; output: {out_folder.resolve()}")
        print("\n".join(urls))
        return

    print(f"Downloading {len(urls)} archives")
    post_data = {"username": os.environ["AMASS_USERNAME"], "password": os.environ["AMASS_PASSWORD"]}
    out_folder.mkdir(parents=True, exist_ok=True)
    filenames = [Path(parse_qs(urlparse(url).query)["sfile"][0]).name for url in urls]
    with ExitStack() as stack:
        bars = [
            stack.enter_context(
                tqdm(
                    desc=filename,
                    position=index,
                    total=0,
                    unit="B",
                    unit_scale=True,
                    dynamic_ncols=True,
                    ascii="-+",
                    bar_format="{desc}: waiting",
                )
            )
            for index, filename in enumerate(filenames)
        ]
        for url, filename, progress in zip(urls, filenames, bars, strict=True):
            destination = out_folder / filename
            partial = out_folder / (filename + ".part")
            with requests.post(url, data=post_data, stream=True, timeout=(30, 120)) as response:
                response.raise_for_status()
                if "text/html" in response.headers.get("Content-Type", "").lower():
                    raise RuntimeError(f"Received a login/error page for {filename}; check AMASS account and license")
                progress.total = int(response.headers.get("Content-Length", 0)) or None
                progress.bar_format = None
                progress.set_postfix_str("downloading")
                with partial.open("wb") as output:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        output.write(chunk)
                        progress.update(len(chunk))
            partial.replace(destination)
            progress.set_postfix_str("done")
    print(f"Downloaded {len(urls)} archives to {out_folder.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    # parser.add_argument("--url_file", type=Path, default=Path(__file__).with_name("download_amass_selected.txt"))
    parser.add_argument("--url_file", type=Path, default=Path(__file__).with_name("download_amass_mini.txt"))
    parser.add_argument("--out_folder", type=Path, default=Path("downloads/amass"))
    parser.add_argument("--dry_run", action="store_true", help="Print the download plan without downloading")
    args = parser.parse_args()
    download_data(args.url_file, args.out_folder, args.dry_run)


if __name__ == "__main__":
    main()
