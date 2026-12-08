# Хохряков Пётр: спайк Z3 и библиотека аннотированных программ

У тебя две задачи, и обе требуют больше головы, чем кода.

1. **Спайк (Д1–Д2).** Прежде чем команда напишет весь конвейер, нужно убедиться, что Z3 **вообще способен** доказать наши примеры. Ты вручную выписываешь условия корректности (VC) в z3py и проверяешь. От этого зависят решения в адаптере Глеба и в спецификации языка.
2. **Библиотека программ (Д3–Д5).** Корректные и сломанные версии программ с аннотациями, на которых тестируется и демонстрируется весь проект.

## Твои каталоги

- `spikes/`
- `examples/` (кроме `examples/boolean/`, его делает Побегайлов, а `expected.toml` вы ведёте вместе)

## Что прочитать

- [LANGUAGE.md](../LANGUAGE.md) целиком, особенно п. 6.5: как из программы получаются VC.
- Руководство по z3py: `Int`, `Array`, `Store`, `K`, `ForAll`, `Function`, `Solver`, `prove`.

---

## Часть 1. Спайк (Д1–Д2)

Файлы: `spikes/spike_gcd.py`, `spikes/spike_derivative.py`, `spikes/spike_simplify.py`, итог в `spikes/RESULTS.md`. Зависимость `z3-solver` уже есть в окружении.

### gcd: VC уже выписаны, их нужно проверить

Программа: пример gcd из LANGUAGE.md, раздел 1.

```python
from z3 import *

a, b, x, y = Ints("a b x y")
gcd = Function("gcd", IntSort(), IntSort(), IntSort())

u, v = Ints("u v")
axioms = [
    ForAll([u], Implies(u > 0, gcd(u, 0) == u)),
    ForAll([u, v], Implies(And(u >= 0, v > 0), gcd(u, v) == gcd(v, u % v)), patterns=[gcd(u, v)]),
    # A3–A6 из задачи Беспалова Г.: добавляй по одной и смотри, что меняется
]

def inv(x, y):
    return And(x >= 0, y >= 0, Or(x > 0, y > 0), gcd(x, y) == gcd(a, b))

pre = And(a >= 0, b >= 0, Or(a > 0, b > 0))
vc_entry = Implies(pre, inv(a, b))
vc_preserve = Implies(And(inv(x, y), y != 0), inv(y, x % y))
vc_exit = Implies(And(inv(x, y), Not(y != 0)), And(x > 0, x == gcd(a, b)))

def check(name, formula):
    s = Solver()
    s.set(timeout=5000)
    s.add(axioms)
    s.add(Not(formula))
    r = s.check()
    print(name, r, s.model() if r == sat else "")
```

Что проверить:
- [ ] Все три VC дают `unsat` (то есть доказаны), и за какое время.
- [ ] Сломанное предусловие `pre = And(a >= 0, b >= 0)`: VC входа даёт `sat` с моделью `a = 0, b = 0`.
- [ ] Ослабленный инвариант (без `gcd(x, y) == gcd(a, b)`): VC выхода даёт `sat`.
- [ ] **Альтернативная кодировка без функции gcd**: инвариант через делители `ForAll d: d > 0 → ((a % d == 0 ∧ b % d == 0) ↔ (x % d == 0 ∧ y % d == 0))`. Ожидаем `unknown` или таймаут; нужно подтвердить, чтобы обосновать выбор в отчёте.
- [ ] Какой минимальный набор аксиом A1–A6 нужен, и не зацикливается ли Z3 на полном наборе.

### derivative: VC выписать по образцу

Многочлен `p` кодируется массивом `P = Array("p", IntSort(), IntSort())` и длиной `pl = Int("pl")`, аналогично `d`. Инвариант из LANGUAGE.md:

```python
def inv(D, dl, i):
    k = Int("k")
    return And(0 <= i, i <= dl, dl == pl - 1,
               ForAll([k], Implies(And(0 <= k, k < i), D[k] == (k + 1) * P[k + 1])))
```

- [ ] VC входа: `pl >= 1 → inv(K(IntSort(), 0), pl - 1, 0)`.
- [ ] VC сохранения: `inv(D, dl, i) ∧ i < dl → inv(Store(D, i, (i + 1) * P[i + 1]), dl, i + 1)`.
- [ ] VC выхода: `inv(D, dl, i) ∧ ¬(i < dl) → постусловие`.
- [ ] Сломанная версия `d[i] := i * p[i + 1]` должна давать `sat` с понятным многочленом в модели.

### simplify: найти доказуемую спецификацию

Черновик программы (сокращение дроби `n / m`):

```
function simplify(n: int, m: int) returns (rn: int, rm: int)
  requires m > 0
  ensures  rm > 0
  ensures  rn * gcd(abs(n), m) == n && rm * gcd(abs(n), m) == m
  ensures  gcd(abs(rn), rm) == 1
{
  var x: int; var y: int; var t: int;
  x := abs(n); y := m;
  while (y != 0)
    invariant x >= 0 && y >= 0 && (x > 0 || y > 0)
    invariant gcd(x, y) == gcd(abs(n), m)
  {
    t := y; y := x % y; x := t;
  }
  rn := n div x;
  rm := m div x;
}
```

- [ ] Выпиши VC и проверь. Скорее всего, что-то будет `unknown` из-за нелинейности (`rn * gcd(...)`).
- [ ] Варианты спасения, по порядку: добавить `assert` с промежуточными фактами перед делением; добавить аксиому-лемму `A7: ∀x,y. x ≥ 0 ∧ y > 0 → gcd(x div gcd(x, y), y div gcd(x, y)) = 1`; ослабить постусловие (убрать взаимную простоту). Зафиксируй, что сработало.

### Итог: `spikes/RESULTS.md`

Таблица «VC → результат → время», выбранный набор аксиом, итоговые спецификации derivative и simplify. **Срок: Д2, 23:59.** Это читают Глеб (аксиомы в адаптере) и Прокопьев.

---

## Часть 2. Библиотека программ (Д3–Д5)

### Состав

| Каталог | Файлы | Ожидаемый вердикт |
|---|---|---|
| `warmup/` | `countdown.vrf` (из приложения к заданию), `abs.vrf`, `max.vrf`, `average.vrf` (тип `rat`) | proved |
| `warmup/` | `max_broken.vrf`, `average_broken.vrf` | failed |
| `gcd/` | `gcd.vrf`, `gcd_ru.vrf` (то же на русском синтаксисе) | proved |
| `gcd/` | `gcd_broken_precondition.vrf` (нет `a > 0 ∨ b > 0`) | failed, контрпример `a = 0, b = 0` |
| `gcd/` | `gcd_weak_invariant.vrf` (инвариант без `gcd`) | failed на VC выхода |
| `derivative/` | `derivative.vrf` | proved |
| `derivative/` | `derivative_broken.vrf` | failed |
| `simplify/` | `simplify.vrf` | proved (спецификация по итогам спайка) |
| `simplify/` | `simplify_broken.vrf` (делится только числитель) | failed |

Параметры только для чтения, поэтому в `countdown` счётчик заводится локальной переменной:

```
function countdown(n: int) returns (x: int)
  requires n > 0
  ensures  x == 0
{
  x := n;
  while (x > 0)
    invariant x >= 0
  {
    x := x - 1;
  }
}
```

### Оформление каждого файла

- Шапка из комментариев `//`: что делает функция, что именно сломано (для сломанных версий), какой ожидается контрпример.
- Одна функция на файл.

### `examples/expected.toml`

```toml
[[example]]
id = "gcd"
file = "gcd/gcd.vrf"
title = "НОД: алгоритм Евклида"
description = "Классический алгоритм Евклида через остаток от деления."
expected = "proved"

[[example]]
id = "gcd-broken-precondition"
file = "gcd/gcd_broken_precondition.vrf"
title = "НОД: слабое предусловие"
description = "Разрешено a = b = 0, инвариант нарушается уже на входе в цикл."
expected = "failed"
failing = ["gcd/entry"]
```

`failing` необязателен: список `id` VC, которые должны провалиться.

## Готово, когда

- [ ] `spikes/RESULTS.md` готов к Д2.
- [ ] Все файлы из таблицы лежат в `examples/` и записаны в `expected.toml`.
- [ ] До готовности конвейера каждая корректная программа проверена твоим спайком, а каждая сломанная запущена вручную на контрпримере (через интерпретатор Тарасова или в уме).
- [ ] С Д5: `uv run python -m cli.main examples` проходит на всех твоих примерах. Несовпадения разбираешь с владельцем модуля: виноват модуль или аннотация.

## Материал для отчёта (Д6)

1–1,5 страницы: таблица «программа → вердикт → время проверки», по каждой из трёх главных функций инвариант и пояснение, почему он именно такой, и что показывает сломанная версия. Отдельно: почему выбрана функция `gcd` с аксиомами, а не кодировка через делители (по результатам спайка).
