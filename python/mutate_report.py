"""Compare mutation evidence through the report command in this workspace."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "honest-mutation" / "src"))

from honest_mutation.report import main  # noqa: E402

match __name__:
    case "__main__":
        raise SystemExit(main(sys.argv[1:]))
