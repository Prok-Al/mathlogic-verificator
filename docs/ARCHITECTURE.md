# Архитектура

## 1. Конвейер

```
                 исходный текст (.vrf)
                          │
                          ▼
                 ┌─────────────────┐
                 │ parser          │  текст → Program (AST)
                 └────────┬────────┘
                          ▼
                 ┌─────────────────┐
                 │ typecheck       │  проверка объявлений и типов
                 └────────┬────────┘
                          ▼
                 ┌─────────────────┐
                 │ wp + vc         │  Function → list[VerificationCondition]
                 └────────┬────────┘
              ┌───────────┴───────────┐
              ▼                       ▼
     ┌─────────────────┐     ┌─────────────────┐
     │ solvers/z3      │     │ solvers/dpll    │  VC → Verdict
     └────────┬────────┘     └────────┬────────┘
              └───────────┬───────────┘
                          ▼
                 ┌─────────────────┐     ┌─────────────────┐
                 │ verifier        │◄────│ interpreter     │  прогон контрпримера
                 └────────┬────────┘     └─────────────────┘
                          ▼
                 VerificationReport
              ┌───────────┴───────────┐
              ▼                       ▼
          cli (rich)            api (FastAPI) ─► frontend (React)
```

Каждый модуль зависит только от `core.lang` (общий AST) и от модулей **выше** по схеме. Модули одного уровня (`z3` и `dpll`) друг о друге не знают.

## 2. Структура репозитория

```
mathlogic-verificator/
├── pyproject.toml            # uv workspace, ruff, mypy, pytest
├── docker-compose.yml
├── docker-bake.hcl
├── Makefile
├── common/
│   ├── Dockerfile.base
│   └── Dockerfile.service
├── .github/workflows/ci.yml
├── AGENTS.md
├── .agents/rules/           # правила оформления кода
├── docs/
├── examples/                 # библиотека программ
│   ├── expected.toml
│   ├── warmup/
│   ├── gcd/
│   ├── derivative/
│   ├── simplify/
│   └── boolean/
├── spikes/                   # ручные эксперименты с z3py (не часть продукта)
├── frontend/                 # React + Vite + TypeScript + Monaco
├── tests/
│   ├── core/<module>/        # тесты модулей ядра
│   ├── cli/
│   └── api/
└── src/
    ├── shared/               # конфигурация (pydantic-settings)
    │   ├── pyproject.toml
    │   └── config.py
    ├── core/                 # библиотека верификатора, без Dockerfile
    │   ├── pyproject.toml
    │   ├── lang/             # Прокопьев
    │   │   ├── models.py     # AST, Span, Type
    │   │   ├── builders.py   # conjoin, implies, negate
    │   │   ├── printer.py    # AST → текст (ASCII / Unicode)
    │   │   └── exceptions.py # VerificatorError, Diagnostic
    │   ├── parser/           # Беспалов Г.
    │   │   ├── grammar.lark
    │   │   ├── transformer.py
    │   │   ├── service.py    # ParserService
    │   │   └── exceptions.py # ParseError
    │   ├── typecheck/        # Беспалов А.
    │   │   ├── service.py    # TypeChecker, infer_type
    │   │   └── exceptions.py # TypeCheckError
    │   ├── wp/               # Беспалов А.
    │   │   ├── substitution.py
    │   │   └── service.py    # WpCalculator
    │   ├── vc/               # Беспалов А.
    │   │   ├── models.py     # VerificationCondition, VcKind
    │   │   ├── simplifier.py
    │   │   └── service.py    # VcGenerator
    │   ├── solvers/
    │   │   ├── base.py       # Solver (ABC), SmtLibExporter
    │   │   ├── models.py     # Verdict, Value
    │   │   ├── registry.py   # SolverRegistry
    │   │   ├── exceptions.py # UnknownSolverError
    │   │   ├── z3/           # Беспалов Г.
    │   │   │   ├── translator.py
    │   │   │   ├── axioms.py
    │   │   │   └── service.py    # Z3Solver
    │   │   └── dpll/         # Побегайлов
    │   │       ├── models.py     # Literal, Clause, Cnf
    │   │       ├── cnf.py        # NNF, Цейтин
    │   │       ├── abstraction.py
    │   │       ├── dpll.py
    │   │       └── service.py    # DpllSolver
    │   ├── interpreter/      # Тарасов
    │   │   ├── models.py     # ExecutionResult, Violation
    │   │   ├── values.py     # parse_value, format_value
    │   │   ├── exceptions.py # RuntimeFault
    │   │   └── service.py    # Interpreter
    │   ├── library/          # Прокопьев
    │   │   ├── models.py     # ExampleProgram
    │   │   ├── exceptions.py
    │   │   └── repository.py # ProgramRepository
    │   └── verifier/         # Прокопьев
    │       ├── schemas.py    # VerificationReport, RunReport (pydantic)
    │       ├── exceptions.py # UnknownFunctionError
    │       ├── service.py    # VerifierService
    │       └── dependencies.py   # dishka-провайдеры
    ├── cli/                  # Тарасов
    │   ├── pyproject.toml
    │   └── main.py
    └── api/                  # Прокопьев
        ├── pyproject.toml
        ├── main.py
        ├── schemas.py
        └── routes.py
```

## 3. Контракты

Контракты из этого раздела фиксируются в первый день и **не меняются без согласования с Прокопьевым**. Всё, что не перечислено здесь, является внутренним делом владельца модуля.

### 3.1 AST: `core/lang/models.py`

Все узлы являются **неизменяемыми** dataclass'ами (`frozen=True, slots=True`). Поле `span` не участвует в сравнении и хешировании, поэтому в тестах можно сравнивать деревья без позиций, а узлы можно использовать как ключи словаря.

```python
class Type(StrEnum):
    INT = "int"
    RAT = "rat"
    BOOL = "bool"
    POLY = "poly"


@dataclass(frozen=True, slots=True)
class Span:
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(frozen=True, slots=True)
class Node:
    span: Span | None = field(default=None, compare=False, kw_only=True)


class UnaryOperator(StrEnum):
    NEG = "-"
    NOT = "!"


class BinaryOperator(StrEnum):
    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    INT_DIV = "div"
    MOD = "%"
    EQ = "=="
    NE = "!="
    LT = "<"
    LE = "<="
    GT = ">"
    GE = ">="
    AND = "&&"
    OR = "||"
    IMPLIES = "==>"
    IFF = "<==>"


class Quantifier(StrEnum):
    FORALL = "forall"
    EXISTS = "exists"


class Builtin(StrEnum):
    LEN = "len"
    ZEROS = "zeros"
    ABS = "abs"
    GCD = "gcd"


@dataclass(frozen=True, slots=True)
class IntLit(Node):
    value: int

@dataclass(frozen=True, slots=True)
class BoolLit(Node):
    value: bool

@dataclass(frozen=True, slots=True)
class Var(Node):
    name: str

@dataclass(frozen=True, slots=True)
class UnaryOp(Node):
    op: UnaryOperator
    operand: Expr

@dataclass(frozen=True, slots=True)
class BinaryOp(Node):
    op: BinaryOperator
    left: Expr
    right: Expr

@dataclass(frozen=True, slots=True)
class Quantified(Node):
    quantifier: Quantifier
    var: str
    var_type: Type
    body: Expr

@dataclass(frozen=True, slots=True)
class Index(Node):
    target: Expr
    index: Expr

@dataclass(frozen=True, slots=True)
class Call(Node):
    func: Builtin
    args: tuple[Expr, ...]

@dataclass(frozen=True, slots=True)
class Store(Node):
    """Functional poly update; produced only by wp for `p[i] := e`."""
    target: Expr
    index: Expr
    value: Expr

Expr = IntLit | BoolLit | Var | UnaryOp | BinaryOp | Quantified | Index | Call | Store


@dataclass(frozen=True, slots=True)
class Skip(Node): ...

@dataclass(frozen=True, slots=True)
class Assign(Node):
    target: str
    value: Expr

@dataclass(frozen=True, slots=True)
class IndexAssign(Node):
    target: str
    index: Expr
    value: Expr

@dataclass(frozen=True, slots=True)
class Seq(Node):
    commands: tuple[Command, ...]

@dataclass(frozen=True, slots=True)
class If(Node):
    condition: Expr
    then_branch: Command
    else_branch: Command

@dataclass(frozen=True, slots=True)
class While(Node):
    condition: Expr
    invariants: tuple[Expr, ...]
    variant: Expr | None
    body: Command

@dataclass(frozen=True, slots=True)
class Assert(Node):
    condition: Expr

@dataclass(frozen=True, slots=True)
class Assume(Node):
    condition: Expr

Command = Skip | Assign | IndexAssign | Seq | If | While | Assert | Assume


@dataclass(frozen=True, slots=True)
class VarDecl(Node):
    name: str
    type: Type

@dataclass(frozen=True, slots=True)
class Function(Node):
    name: str
    params: tuple[VarDecl, ...]
    returns: tuple[VarDecl, ...]
    locals: tuple[VarDecl, ...]
    requires: tuple[Expr, ...]
    ensures: tuple[Expr, ...]
    body: Command

    def env(self) -> dict[str, Type]: ...

@dataclass(frozen=True, slots=True)
class Program(Node):
    functions: tuple[Function, ...]
```

Соглашения:
- `if` без `else` парсится в `If(..., else_branch=Skip())`.
- `else if` парсится во вложенный `If` в `else_branch`.
- Тело функции и блок всегда `Seq` (возможно, из одной команды или пустой).
- Несколько `requires`/`ensures`/`invariant` хранятся кортежем; конъюнкцию строит потребитель.
- Обход дерева пишется через `match`/`case`, а не через цепочки `isinstance`.

### 3.2 Ошибки: `core/lang/exceptions.py`

```python
@dataclass(frozen=True, slots=True)
class Diagnostic:
    message: str
    span: Span | None


class VerificatorError(Exception):
    def __init__(self, diagnostics: list[Diagnostic]) -> None: ...
```

`ParseError`, `TypeCheckError`, `RuntimeFault` наследуются от `VerificatorError`. Сообщения пишутся **по-русски**, потому что их видит пользователь.

### 3.3 Условия корректности: `core/vc/models.py`

```python
class VcKind(StrEnum):
    ENTRY = "entry"
    LOOP_PRESERVE = "loop_preserve"
    LOOP_EXIT = "loop_exit"


@dataclass(frozen=True, slots=True)
class VerificationCondition:
    id: str
    function: str
    kind: VcKind
    formula: Expr
    span: Span | None
    description: str
```

- `id`: уникальный в пределах функции, например `gcd/entry`, `gcd/loop@7/preserve`, `gcd/loop@7/exit` (`7` означает номер строки цикла).
- `span`: для `ENTRY` это заголовок функции, для циклов строка `while`.
- `description`: человекочитаемо по-русски, например «Инвариант цикла (строка 7) сохраняется телом».
- `formula` **замкнута по смыслу**: VC общезначимо, если оно истинно при любых значениях свободных переменных.

### 3.4 Решатели: `core/solvers/base.py`, `core/solvers/models.py`

```python
Value = int | bool | Fraction | list[int]


@dataclass(frozen=True, slots=True)
class Proved: ...

@dataclass(frozen=True, slots=True)
class Failed:
    model: dict[str, Value]

@dataclass(frozen=True, slots=True)
class Unknown:
    reason: str

Verdict = Proved | Failed | Unknown


class Solver(ABC):
    name: ClassVar[str]
    poly_max_len: int | None = None

    @abstractmethod
    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict: ...

    def check_with_smtlib(
        self, vc: VerificationCondition, env: dict[str, Type]
    ) -> tuple[Verdict, str | None]: ...
```

- `env`: типы переменных функции (`Function.env()`), нужны для выбора сортов в Z3 и для булевой абстракции в DPLL.
- `Failed.model`: ключи являются **именами переменных программы**; служебные и переименованные связанные переменные в модель не попадают.
- Для отчёта `check_with_smtlib` возвращает вердикт и текст SMT-LIB из того же экземпляра Z3 с уточнениями НОД. DPLL возвращает `None` вместо SMT-LIB. Для отдельного экспорта у `Z3Solver` есть `to_smtlib(vc, env) -> str`.

### 3.5 Интерпретатор: `core/interpreter/`

```python
class ViolationKind(StrEnum):
    REQUIRES = "requires"
    ENSURES = "ensures"
    ASSERT = "assert"
    INVARIANT_ENTRY = "invariant_entry"
    INVARIANT_PRESERVE = "invariant_preserve"


@dataclass(frozen=True, slots=True)
class Violation:
    kind: ViolationKind
    span: Span | None
    message: str


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    outputs: dict[str, Value]
    final_state: dict[str, Value]
    violation: Violation | None
    steps: int
    stop_reason: str | None = None
    max_quantifier_radius: int | None = None


class Interpreter:
    def run(self, function: Function, inputs: dict[str, Value]) -> ExecutionResult: ...
```

`run` выбрасывает `RuntimeFault` при ошибке выполнения (деление на ноль, выход за границы, неинициализированная переменная, превышение лимита шагов).

### 3.6 Публичные сервисы модулей

| Модуль | Класс | Метод |
|---|---|---|
| parser | `ParserService` | `parse(source: str) -> Program` |
| typecheck | `TypeChecker` | `check(program: Program) -> None` |
| typecheck | | `infer_type(expr: Expr, env: dict[str, Type]) -> Type` |
| wp | `WpCalculator` | `wp(command: Command, post: Expr, function: str) -> WpResult` |
| wp | | `substitute(expr: Expr, name: str, replacement: Expr) -> Expr` |
| vc | `VcGenerator` | `generate(function: Function) -> list[VerificationCondition]` |
| solvers | `Z3Solver`, `DpllSolver` | `check(vc, env) -> Verdict` |
| interpreter | `Interpreter` | `run(function, inputs) -> ExecutionResult` |
| interpreter | | `parse_value(text: str, type: Type) -> Value`, `format_value(value: Value) -> str` |
| library | `ProgramRepository` | `list_all() -> list[ExampleProgram]`, `get(example_id: str) -> ExampleProgram` |
| solvers | `SolverRegistry` | `get(name: str) -> Solver`, `names() -> list[str]` |
| verifier | `VerifierService` | `verify(source: str, solver: str) -> VerificationReport`, `run(source: str, function_name: str, inputs: Mapping[str, str]) -> RunReport` |

`WpResult` содержит `formula: Expr` и `conditions: list[VerificationCondition]` (VC циклов, собранные по ходу). Параметр `function` нужен для `id` условий.

Вспомогательные конструкторы формул лежат в `core/lang/builders.py`. Это `conjoin` (пустой список даёт `true`), `implies`, `negate`, константы `TRUE` и `FALSE`. В `core/lang/printer.py` функция `to_text(expr, unicode=True)` печатает формулу, которую можно вставить в аннотацию, включая `store`. Для отчёта задаётся `max_chars=100_000`. Более длинная формула обозначается `…`. Проверка и экспорт SMT-LIB используют полную формулу.

### 3.7 Отчёт: `core/verifier/schemas.py` (pydantic)

Это формат, который отдаёт API и рисуют CLI и фронтенд.

```python
Status = Literal["proved", "failed", "unknown"]


class SpanSchema(BaseModel):
    line: int
    column: int
    end_line: int
    end_column: int


class DiagnosticSchema(BaseModel):
    message: str
    span: SpanSchema | None


class ExplanationSchema(BaseModel):
    inputs: dict[str, str]
    outputs: dict[str, str]
    message: str
    span: SpanSchema | None


class VcReport(BaseModel):
    id: str
    kind: VcKind
    description: str
    span: SpanSchema | None
    formula: str
    smtlib: str | None
    status: Status
    counterexample: dict[str, str] | None
    counterexample_previews: dict[str, str] = Field(default_factory=dict)
    reason: str | None
    explanation: ExplanationSchema | None


class FunctionReport(BaseModel):
    name: str
    status: Status
    conditions: list[VcReport]
    duration_ms: int


class VerificationReport(BaseModel):
    solver: str
    functions: list[FunctionReport]
    errors: list[DiagnosticSchema]


class ViolationSchema(BaseModel):
    kind: ViolationKind
    message: str
    span: SpanSchema | None


class RunReport(BaseModel):
    function: str
    stop_reason: str | None = None
    quantifier_notice: str | None = None
    outputs: dict[str, str]
    violation: ViolationSchema | None
    steps: int
    errors: list[DiagnosticSchema]
```

Пример заполненного отчёта для разработки интерфейса: `examples/mock-report.json`.

Значения в `counterexample` и `explanation` уже отформатированы в строки через `format_value` (`"3/4"`, `"[1, 0, -2]"`, `"true"`). Для повторного запуска используются полные значения. Поле `counterexample_previews` содержит сокращённые записи длинных многочленов только для показа в CLI и UI.

При ложном `assume` причину остановки содержит `stop_reason`, поле `outputs` пустое, а `violation` равно `None`. Если при запуске вычислялись кванторы, `quantifier_notice` сообщает о приближённой проверке и максимальном радиусе перебора.

`explanation` заполняется только для проваленных VC вида `ENTRY`: `VerifierService` берёт значения параметров из модели, запускает интерпретатор и сообщает, какая аннотация и в какой строке нарушилась. Для VC циклов модель описывает **произвольное состояние на итерации**, а не входные данные, и UI должен это явно писать.

## 4. HTTP API: `src/api`

| Метод | Путь | Тело запроса | Ответ |
|---|---|---|---|
| GET | `/api/examples` | | `list[ExampleSummary]` |
| GET | `/api/examples/{id}` | | `ExampleProgram` (с исходником) |
| POST | `/api/verify` | `{source: str, solver: "z3" \| "dpll"}` | `VerificationReport` |
| POST | `/api/run` | `{source: str, function: str, inputs: dict[str, str]}` | `RunReport` |
| GET | `/api/health` | | `{status: "ok"}` |

Собранный фронтенд раздаётся тем же процессом FastAPI как статика, поэтому на демо работает один контейнер.

## 5. Внедрение зависимостей

`core/verifier/dependencies.py` содержит dishka-провайдер, который собирает `ParserService`, `TypeChecker`, `VcGenerator`, оба решателя (в виде реестра `name → Solver`), `Interpreter`, `ProgramRepository` и `VerifierService`. `cli` создаёт контейнер через `create_container()`, `api` через `create_async_container()`, и оба запрашивают `VerifierService`. Остальные модули ядра о dishka не знают: зависимости приходят через конструктор.

## 6. Конфигурация: `src/shared/config.py`

| Параметр | По умолчанию | Смысл |
|---|---|---|
| `z3_timeout_ms` | `10000` | Таймаут Z3 на одно VC |
| `interpreter_max_steps` | `100000` | Лимит шагов интерпретатора |
| `quantifier_check_range` | `32` | Радиус перебора при проверке кванторов в интерпретаторе |
| `quantifier_max_iterations` | `100000` | Суммарный лимит вычислений тел кванторов за запуск, отдельно от счётчика команд |
| `model_poly_max_len` | `16` | Сколько коэффициентов многочлена показывать в контрпримере |
| `examples_dir` | `examples` | Каталог библиотеки программ |
| `frontend_dist` | `frontend/dist` | Собранный фронтенд, раздаётся API |
| `api_host` | `127.0.0.1` | Адрес HTTP API |
| `api_port` | `8000` | Порт HTTP API |

Все параметры переопределяются переменными окружения с префиксом `VERIFICATOR_` (например, `VERIFICATOR_Z3_TIMEOUT_MS=10000`) или файлом `.env`.

## 7. Ключевые решения и их причины

| Решение | Причина |
|---|---|
| Выражения и формулы являются одним AST | Подстановка `Q[e/x]`, печать и трансляция пишутся один раз |
| Неизменяемый AST | wp строит новые формулы из старых; изменяемые узлы привели бы к трудноуловимым ошибкам |
| Параметры только для чтения | `ensures` может ссылаться на исходные значения без `old(...)` |
| `gcd` как логическая функция с аксиомами | Квантор по делителям вместе с `%` от переменной заставляет Z3 отвечать `unknown` |
| Многочлен как пара (массив, длина) | Теория массивов Z3 разрешима и хорошо поддерживается |
| Lark вместо ручного парсера | Готовые позиции в исходнике для подсветки строк, грамматика в одном файле |
| z3py вместо генерации текста SMT-LIB | Типобезопасно; текст SMT-LIB получаем через `sexpr()` для показа |
| Интерпретатор как часть ядра | Объясняет контрпример («функция вернула 0») и даёт кнопку «Запустить» |
| Один контейнер для демо | Меньше точек отказа на защите |

## 8. Процесс разработки

- Ветка на задачу: `feat/<модуль>` или `fix/<модуль>-<суть>`. Прямые коммиты в `main` запрещены всем, кроме Прокопьева.
- PR в `main`, ревьюер всегда Прокопьев. Мержим только при зелёном CI.
- Сообщения коммитов в стиле Conventional Commits: `feat(parser): ...`, `fix(z3): ...`, `test(dpll): ...`.
- Чужие модули не правим. Нашёл баг в чужом модуле: пиши владельцу или заводи issue.
- Изменение контракта из раздела 3: сначала обсуждение с Прокопьевым, потом PR, затрагивающий всех потребителей.
- CI на каждый PR: `ruff check`, `ruff format --check`, `mypy`, `pytest`, а с Д5 ещё и `python -m cli.main examples`.
- Тесты к своему модулю пишет его владелец. Минимум: тесты из раздела «Готово, когда» своей задачи.
