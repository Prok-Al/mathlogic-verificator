import tomllib
from pathlib import Path
from typing import Any

from core.library.exceptions import ExampleCatalogError, ExampleNotFoundError
from core.library.models import ExampleProgram, ExpectedVerdict

CATALOG_FILE = "expected.toml"


class ProgramRepository:
    """Read-only access to the example programs described in ``expected.toml``."""

    def __init__(self, examples_dir: Path) -> None:
        self._examples_dir = examples_dir

    def list_all(self) -> list[ExampleProgram]:
        return [self._load(entry) for entry in self._entries()]

    def get(self, example_id: str) -> ExampleProgram:
        for entry in self._entries():
            if entry.get("id") == example_id:
                return self._load(entry)
        raise ExampleNotFoundError(example_id)

    def _entries(self) -> list[dict[str, Any]]:
        catalog = self._examples_dir / CATALOG_FILE
        if not catalog.exists():
            return []
        with catalog.open("rb") as file:
            data = tomllib.load(file)
        entries = data.get("example", [])
        if not isinstance(entries, list):
            raise ExampleCatalogError(f"{catalog}: ожидался массив таблиц [[example]]")
        for index, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict):
                raise ExampleCatalogError(f"{catalog}: запись {index}: ожидалась таблица примера")
            for field in ("id", "file", "expected", "title", "description"):
                if field in ("title", "description") and field not in entry:
                    continue
                if not isinstance(entry.get(field), str):
                    raise ExampleCatalogError(
                        f"{catalog}: запись {index}: поле '{field}' должно быть строкой"
                    )
            failing = entry.get("failing", [])
            if not isinstance(failing, list) or not all(isinstance(item, str) for item in failing):
                raise ExampleCatalogError(
                    f"{catalog}: запись {index}: поле 'failing' должно быть массивом строк"
                )
        return entries

    def _load(self, entry: dict[str, Any]) -> ExampleProgram:
        try:
            relative_path = entry["file"]
            return ExampleProgram(
                id=entry["id"],
                file=relative_path,
                title=entry.get("title", entry["id"]),
                description=entry.get("description", ""),
                expected=ExpectedVerdict(entry["expected"]),
                failing=tuple(entry.get("failing", [])),
                source=(self._examples_dir / relative_path).read_text(encoding="utf-8"),
            )
        except (KeyError, ValueError, OSError) as error:
            raise ExampleCatalogError(f"Некорректная запись примера {entry!r}: {error}") from error
