import assert from 'node:assert/strict'
import test from 'node:test'
import { parse } from '../src/syntax.ts'
import { functions } from '../src/tree.ts'
import { conditionName, conditionTitle } from '../src/wording.ts'

const looped = functions(
  parse(
    'function f(a: int) returns (r: int) {\n  while (a != 0)\n    invariant true\n  {\n    a := 0;\n  }\n  r := a;\n}',
  ),
)[0]
const straight = functions(parse('function g(a: int) returns (r: int) {\n  r := a;\n}'))[0]

test('names a proof obligation before any report exists', () => {
  assert.equal(conditionTitle('entry', looped), 'Вход в цикл')
  assert.equal(conditionTitle('entry', straight), 'Вся функция')
  assert.equal(conditionTitle('entry', null), 'Вся функция')
  assert.equal(conditionTitle('loop_preserve', looped), 'Шаг цикла')
  assert.equal(conditionTitle('loop_exit', looped), 'Выход из цикла')
})

test('keeps the line reference of a loop condition on one line', () => {
  const [title, note] = conditionName({ id: 'f:loop@2:preserve', kind: 'loop_preserve' }, looped)
  assert.equal(title, 'Шаг цикла')
  assert.equal(note, 'тело цикла сохраняет инвариант, строка\u00a02')
  assert.deepEqual(conditionName({ id: 'f:entry', kind: 'entry' }, straight), [
    'Вся функция',
    'от «дано» до «должно получиться»',
  ])
})
