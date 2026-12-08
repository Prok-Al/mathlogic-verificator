---
inclusion: manual
---

# Добавление нового пакета в workspace

В проекте два вида пакетов в `src/`:
- **библиотеки** (`shared`, `core`): без `main.py` и без Docker;
- **приложения** (`cli`, `api`): с `main.py`; в Docker собирается только то, что нужно для демо (сейчас `api`).

## Критичные правила

1. **Имя пакета ДОЛЖНО совпадать с именем директории**: `src/<name>/` = имя пакета в `pyproject.toml`.
2. **НЕ создавай отдельные Dockerfile**: используй общий `common/Dockerfile.service`.
3. **НЕ синхронизируй зависимости**: пользователь сам делает `uv lock` и синхронизацию (см. #[[file:.kiro/steering/deps.md]]).
4. **Точка входа приложения**: `uv run python -m <name>.main`.

## Шаг 1: Структура директории

```
src/<name>/
├── __init__.py
├── main.py              # только для приложений
└── pyproject.toml
```

В `pyproject.toml` обязательно:
- `name = "<name>"`;
- зависимости `"shared"` и, для приложений, `"core"`;
- `[tool.uv.sources] shared = { workspace = true }` (и `core = { workspace = true }`).

## Шаг 2: Корневой pyproject.toml

1. `[tool.uv.workspace] members`: добавь `"src/<name>"`.
2. `[tool.ruff.lint.isort] known-first-party`: добавь `"<name>"`.

## Шаг 3: Docker (только если приложение нужно в контейнере)

`docker-bake.hcl`: добавь `"<name>"` в `group "default"` и блок:

```hcl
target "<name>" {
  inherits = ["service"]
  tags = ["mathlogic-verificator-<name>:latest"]
  args = {
    SERVICE_NAME = "<name>"
  }
}
```

`docker-compose.yml`:

```yaml
<name>:
  <<: *common-service
  image: mathlogic-verificator-<name>:latest
  develop:
    watch:
      - path: ./src/<name>
        action: sync+restart
        target: /app/<name>
      - <<: *watch-shared
```

Подробнее: #[[file:.kiro/steering/docker.md]].

## Шаг 4: Проверка

1. `uv run python -m <name>.main --help` (для приложений)
2. `make build` и `docker compose up <name>` (для контейнеризованных)
