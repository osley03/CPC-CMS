import os
import subprocess
import sys
from pathlib import Path


def main():
    if "--vercel" not in sys.argv[1:]:
        print("Skipping Vercel database migrations outside Vercel.")
        return 0

    environment = os.getenv("VERCEL_ENV")
    if environment is None:
        raise RuntimeError("Enable Vercel system environment variables to run production migrations safely.")
    if environment != "production":
        print(f"Skipping database migrations for the Vercel {environment} environment.")
        return 0

    backend = Path(__file__).resolve().parent
    subprocess.run(
        [sys.executable, str(backend / "manage.py"), "migrate", "--noinput"],
        cwd=backend,
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
