#!/usr/bin/env python3
"""Extract AMASS .tar.bz2 archives into their download directory."""

import argparse
import tarfile
from contextlib import ExitStack
from pathlib import Path

from tqdm import tqdm
from tqdm.utils import CallbackIOWrapper


def extract_amass(data_dir: Path) -> None:
    data_dir = data_dir.resolve()
    archives = sorted(data_dir.glob("*.tar.bz2"))
    if not archives:
        raise FileNotFoundError(f"No AMASS .tar.bz2 archives found in {data_dir}")
    with ExitStack() as stack:
        bars = [
            stack.enter_context(
                tqdm(
                    desc=archive.name,
                    position=index,
                    total=archive.stat().st_size,
                    unit="B",
                    unit_scale=True,
                    dynamic_ncols=True,
                    ascii="-+",
                    bar_format="{desc}: waiting",
                )
            )
            for index, archive in enumerate(archives)
        ]
        for archive, progress in zip(archives, bars, strict=True):
            progress.bar_format = None
            progress.set_postfix_str("extracting")
            with (
                archive.open("rb") as source,
                tarfile.open(fileobj=CallbackIOWrapper(progress.update, source, "read"), mode="r|bz2") as contents,
            ):
                contents.extractall(path=data_dir, filter="data")
            progress.update(progress.total - progress.n)
            progress.set_postfix_str("done")
    print(f"Extracted {len(archives)} archives into {data_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data_dir", type=Path, help="AMASS download directory")
    args = parser.parse_args()
    extract_amass(args.data_dir)


if __name__ == "__main__":
    main()
