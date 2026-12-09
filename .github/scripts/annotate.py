"""Run a command and publish its output as a GitHub annotation when it fails."""

import subprocess
import sys

MAX_ANNOTATION_LENGTH = 60_000


def escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def main() -> int:
    title, command = sys.argv[1], sys.argv[3:]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    output = completed.stdout + completed.stderr
    print(output)
    if completed.returncode != 0:
        print(f"::error title={title}::{escape(output[-MAX_ANNOTATION_LENGTH:])}")
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
