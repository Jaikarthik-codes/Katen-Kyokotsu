"""Vercel build: build the website into public/ and migrate the production database."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
DIST_DIR = FRONTEND_DIR / "dist"
PUBLIC_DIR = ROOT / "public"


def copy_dist() -> None:
    """Replace public/ with a fresh copy of the built website."""
    if PUBLIC_DIR.exists():
        shutil.rmtree(PUBLIC_DIR)
    shutil.copytree(DIST_DIR, PUBLIC_DIR)


def should_migrate() -> tuple[bool, str]:
    """Migrate only production builds: a preview build may share the production database."""
    if not os.environ.get("DATABASE_URL"):
        return False, "Skipping migrations: DATABASE_URL not set"
    if os.environ.get("VERCEL_ENV", "production") != "production":
        return False, "Skipping migrations: preview build"
    return True, ""


def main() -> int:
    try:
        subprocess.run(["npm", "ci"], cwd=FRONTEND_DIR, check=True)
        subprocess.run(["npm", "run", "build"], cwd=FRONTEND_DIR, check=True)
        copy_dist()
        migrate, reason = should_migrate()
        if migrate:
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True
            )
        else:
            print(reason)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
