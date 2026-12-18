import assert from 'node:assert/strict'
import test from 'node:test'
import { parse, print } from '../src/syntax.ts'
import {
  ROOT,
  emptySlots,
  find,
  insert,
  landing,
  legal,
  linesIn,
  make,
  move,
  remove,
  variables,
} from '../src/tree.ts'

const source = [
  'function gcd(a: int, b: int) returns (r: int)',
  '  requires a >= 0',
  '  ensures r >= 0',
  '{',
  '  var x, y: int;',
  '  x := a;',
  '  while (y != 0)',
  '    invariant x >= 0',
  '  {',
  '    y := x % y;',
  '  }',
  '  r := x;',
  '}',
].join('\n')

function sample() {
  const program = parse(source)
  const [func] = program.items
  const loop = func.body.find((item) => item.kind === 'while')
  return { program, func, loop }
}

test('offers each block only the places the language allows', () => {
  const { program, func, loop } = sample()
  const body = { owner: func.id, field: 'body' }
  const inner = { owner: loop.id, field: 'body' }
  const invariants = { owner: loop.id, field: 'invariants' }
  assert.equal(legal(program, 'invariant', invariants), true)
  assert.equal(legal(program, 'invariant', inner), false)
  assert.equal(legal(program, 'invariant', body), false)
  assert.equal(legal(program, 'requires', { owner: func.id, field: 'requires' }), true)
  assert.equal(legal(program, 'requires', { owner: func.id, field: 'ensures' }), false)
  assert.equal(legal(program, 'var', body), true)
  assert.equal(legal(program, 'var', inner), false)
  assert.equal(legal(program, 'function', { owner: ROOT, field: 'items' }), true)
  assert.equal(legal(program, 'assign', { owner: ROOT, field: 'items' }), false)
  assert.equal(legal(program, 'while', inner, loop.id), false)
})

test('allows one variant per loop', () => {
  const { program, loop } = sample()
  const place = { owner: loop.id, field: 'invariants' }
  const once = insert(program, make('variant', null), place, 1)
  assert.equal(legal(program, 'variant', place), true)
  assert.equal(legal(once, 'variant', place), false)
})

test('moves, removes and inserts without touching the original', () => {
  const { program, func, loop } = sample()
  const before = print(program, 'en').text
  const first = func.body[1]
  const moved = move(program, first.id, { owner: loop.id, field: 'body' }, 1)
  assert.equal(find(moved, first.id).parent.id, loop.id)
  assert.equal(find(moved, first.id).index, 1)
  assert.equal(find(remove(program, loop.id), loop.id), null)
  const down = move(program, first.id, { owner: func.id, field: 'body' }, 4)
  assert.equal(find(down, first.id).index, 3)
  assert.equal(print(program, 'en').text, before)
})

test('lands a picked block after the selection or in the only sensible place', () => {
  const { program, func, loop } = sample()
  assert.deepEqual(landing(program, 'invariant', null, null), {
    owner: loop.id,
    field: 'invariants',
    index: 1,
  })
  assert.deepEqual(landing(program, 'assign', func.body[1].id, null), {
    owner: func.id,
    field: 'body',
    index: 2,
  })
  assert.deepEqual(landing(program, 'var', null, null), { owner: func.id, field: 'body', index: 1 })
  assert.deepEqual(landing(program, 'ensures', null, null), {
    owner: func.id,
    field: 'ensures',
    index: 1,
  })
  assert.equal(landing({ items: [], lang: 'ru' }, 'assign', null, null), null)
})

test('counts unfilled fields and collects declared names', () => {
  const { program, func } = sample()
  assert.equal(emptySlots(program), 0)
  const place = { owner: func.id, field: 'body' }
  assert.equal(emptySlots(insert(program, make('assign', func), place, 0)), 1)
  assert.deepEqual(variables(func), ['a', 'b', 'r', 'x', 'y'])
})

test('matches blocks to the lines of the verified text', () => {
  const { program, func, loop } = sample()
  const lines = linesIn(program, source)
  assert.equal(lines[func.id], 1)
  assert.equal(lines[loop.id], 7)
  assert.equal(lines[loop.invariants[0].id], 8)
  assert.equal(lines[func.body.at(-1).id], 12)
})
