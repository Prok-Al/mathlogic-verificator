import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import test from 'node:test'
import { ParseFailure, display, parse, print } from '../src/syntax.ts'

const root = new URL('../../examples/', import.meta.url)
const files = readdirSync(root, { recursive: true }).filter((name) => name.endsWith('.vrf'))

function shape(value) {
  if (Array.isArray(value)) return value.map(shape)
  if (!value || typeof value !== 'object')
    return typeof value === 'string' ? display(value, 'en') : value
  return Object.fromEntries(
    Object.entries(value)
      .filter(([key]) => key !== 'id' && key !== 'line')
      .map(([key, item]) => [key, shape(item)]),
  )
}

function code(source) {
  return display(source.replace(/\/\/[^\n]*/g, ''), 'en').replace(/\s+/g, '')
}

test('finds every example program', () => {
  assert.equal(files.length, 20)
})

for (const file of files) {
  const source = readFileSync(new URL(file, root), 'utf8')

  test(`${file} survives blocks and back`, () => {
    const program = parse(source)
    const printed = print(program, program.lang).text
    assert.equal(code(printed), code(source))
    assert.deepEqual(shape(parse(printed).items), shape(program.items))
  })

  test(`${file} survives translation to the other language and back`, () => {
    const program = parse(source)
    const other = program.lang === 'ru' ? 'en' : 'ru'
    const translated = parse(print(program, other).text)
    assert.equal(translated.lang, other)
    assert.equal(code(print(translated, program.lang).text), code(source))
  })
}

test('reports the line of a structural error', () => {
  assert.throws(
    () => parse('function f(x: int) returns (r: int)\n{\n  r := x\n}\n'),
    (error) => error instanceof ParseFailure && error.line === 4,
  )
})

test('maps printed blocks to their lines', () => {
  const program = parse('function f(x: int) returns (r: int)\n  ensures r == x\n{\n  r := x;\n}\n')
  const { lines } = print(program, 'en')
  const [func] = program.items
  assert.equal(lines[func.id], 1)
  assert.equal(lines[func.ensures[0].id], 2)
  assert.equal(lines[func.body[0].id], 4)
})
