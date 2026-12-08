---
inclusion: fileMatch
fileMatchPattern: 'docker*'
---

# Правила работы с Docker

Правила работы с Docker экосистемой в проекте. В контейнер собирается только `api` (вместе с собранным фронтендом и ядром `core`); `shared` и `core` входят в базовый образ, `cli` в Docker не нужен.

1. **Разделение ответственности:**
   - `docker-bake.hcl` — сборка всех образов с зависимостями
   - `docker-compose.yml` — только оркестрация и runtime конфигурация (ports, environment, volumes, restart)
   - Никогда не используй секцию `build` в docker-compose.yml

2. **Структура образов:**
   - `common/Dockerfile.base` — базовый образ с общими зависимостями (`shared`, `core`)
   - `common/Dockerfile.service` — шаблон для всех сервисов, использует ARG SERVICE_NAME
   - Все образы собираются через `docker buildx bake`
   - В `docker-bake.hcl` для каждого сервиса указывается `SERVICE_NAME` через build args

3. **Сборка:**
   - Используй `make build` или `docker buildx bake` для сборки всех образов
   - Bake автоматически обрабатывает зависимости между образами

4. **Запуск:**
   - Используй `docker compose up` для запуска сервисов
   - Используй `docker compose watch` или `make watch` для запуска с автоматической синхронизацией изменений
   - Compose только запускает уже собранные образы, не собирает их

5. **Автоматическая синхронизация изменений:**
   - Используй `develop.watch` с `action: sync+restart` в docker-compose.yml
   - Отслеживай изменения в `src/<service>/` для каждого сервиса
   - Отслеживай изменения в `src/shared/` и `src/core/` для всех сервисов (они используются везде)
   - При изменении файлов Compose автоматически синхронизирует их в контейнер и перезапускает сервис

6. **При создании нового сервиса:**
   - Добавь target в `docker-bake.hcl` с зависимостью от `base`
   - Используй `dockerfile = "common/Dockerfile.service"` и передай `SERVICE_NAME` через build args
   - Добавь service в `docker-compose.yml` с указанием `image` (без `build`)
   - Добавь `develop.watch` секцию для отслеживания изменений в `src/<service>/` и `src/shared/`
