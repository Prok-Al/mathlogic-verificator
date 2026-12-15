import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { signatures } from '../src/language.ts'

const programs = [
  ['gcd/gcd', 'gcd', 'int', 'a', 'b'],
  ['gcd/gcd_ru', 'gcd', 'цел', 'a', 'b'],
  ['gcd/gcd_broken_precondition', 'gcd', 'int', 'a', 'b'],
  ['gcd/gcd_weak_invariant', 'gcd', 'int', 'a', 'b'],
  ['warmup/countdown', 'countdown', 'int', 'n'],
  ['warmup/abs', 'abs', 'int', 'n'],
  ['warmup/max', 'max', 'int', 'a', 'b'],
  ['warmup/max_broken', 'max', 'int', 'a', 'b'],
  ['warmup/average', 'average', 'int', 'a', 'b'],
  ['warmup/average_broken', 'average', 'int', 'a', 'b'],
  ['derivative/derivative', 'derivative', 'poly', 'p'],
  ['derivative/derivative_broken', 'derivative', 'poly', 'p'],
  ['simplify/simplify', 'simplify', 'int', 'n', 'm'],
  ['simplify/simplify_broken', 'simplify', 'int', 'n', 'm'],
]

for (const [file, name, type, ...inputs] of programs) {
  test(`reads run parameters from ${file}.vrf`, () => {
    const url = new URL(`../../examples/${file}.vrf`, import.meta.url)
    const parameters = inputs.map((input) => ({ name: input, type }))
    assert.deepEqual(signatures(readFileSync(url, 'utf8')), [{ name, parameters }])
  })
}
