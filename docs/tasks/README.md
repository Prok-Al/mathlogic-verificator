# Задачи участников

| Участник | Задача | Модули |
|---|---|---|
| Прокопьев Александр | [prokopyev.md](prokopyev.md) | `lang`, `verifier`, `library`, `api`, `frontend`, CI, отчёт |
| Беспалов Глеб | [bespalov-g.md](bespalov-g.md) | `parser`, `solvers/z3` |
| Беспалов Александр | [bespalov-a.md](bespalov-a.md) | `typecheck`, `wp`, `vc` |
| Побегайлов Михаил | [pobegaylov.md](pobegaylov.md) | `solvers/dpll`, `examples/boolean` |
| Хохряков Пётр | [khokhryakov.md](khokhryakov.md) | `spikes`, `examples` |
| Тарасов Юрий | [tarasov.md](tarasov.md) | `interpreter`, `cli` |

## Общее для всех

### Перед началом

1. Прочитай [LANGUAGE.md](../LANGUAGE.md) целиком (15 минут) и раздел 3 [ARCHITECTURE.md](../ARCHITECTURE.md) (контракты).
2. Склонируй репозиторий и выполни:
   ```bash
   uv sync
   uv run pytest
   ```
3. Создай ветку `feat/<твой-модуль>`.

### Как работаем

- Пишешь код **только в своих каталогах** (они перечислены в твоей задаче). Нужно что-то поменять в чужом модуле или в контракте: напиши Прокопьеву.
- Пока соседний модуль не готов, **не жди его**: собирай AST вручную прямо в тестах.
- Перед PR локально:
  ```bash
  uv run ruff check --fix
  uv run ruff format
  uv run mypy src
  uv run pytest
  ```
- PR в `main`, ревьюер Прокопьев. В описании PR: что сделано, как проверить, что не успел.
- Сообщения коммитов: `feat(parser): support else-if`, `fix(dpll): handle empty clause`, `test(wp): add substitution cases`.
- Застрял больше чем на 2 часа: пиши в общий чат, не сиди молча.

### Сроки

Общий план по дням: [PLAN.md](../PLAN.md). Самая важная дата для всех: **Д4 (суббота, 12.12), 23:59, открыт PR своего модуля с зелёным CI**.
