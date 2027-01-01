"""Entry point for the launchers. Running a script (not `-m`) keeps the target project's folder off
sys.path, so a repository cannot shadow the harness with its own `harness` package."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness.cli import main  # noqa: E402

sys.exit(main())
