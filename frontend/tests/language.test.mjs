import assert from 'node:assert/strict'
import test from 'node:test'
import { signatures } from '../src/language.ts'

test('reads mixed-language parameters and ignores commented declarations', () => {
  const code = [
    '// function example(n: int) returns () {}',
    'функция нод(',
    '  а: цел, // первый аргумент',
    '  b: int',
    ') возвращает (ответ: цел) {}',
    'function empty() returns (r: bool) {}',
  ].join('\n')
  assert.deepEqual(signatures(code), [
    {
      name: 'нод',
      parameters: [
        { name: 'а', type: 'цел' },
        { name: 'b', type: 'int' },
      ],
    },
    { name: 'empty', parameters: [] },
  ])
})

test('does not interpret a partial declaration as a runnable function', () => {
  assert.deepEqual(signatures('function derivative(p: poly'), [])
  assert.deepEqual(signatures('my_function(x: int)'), [])
})
