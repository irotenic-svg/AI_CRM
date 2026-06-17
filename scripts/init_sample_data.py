from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seachat.config import load_settings
from seachat.db import connect
from seachat.sample_data import init_sample_data
from seachat.vectorstore import VectorStores


def main() -> None:
    settings = load_settings()
    conn = connect(settings.db_path)
    vs = VectorStores(settings.chroma_dir)
    init_sample_data(conn, vs)
    print("OK: SQLite schema ensured and sample vector data upserted.")


if __name__ == "__main__":
    main()
