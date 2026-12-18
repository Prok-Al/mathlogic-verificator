import assert from 'node:assert/strict'
import test from 'node:test'
import { breakdown } from '../src/conditions.ts'

const texts = (items) =>
  items.map((item) => ('items' in item ? [item.quantifier, texts(item.items)] : item.text))

test('keeps an equivalence whole instead of cutting it at ∧', () => {
  const parts = breakdown('a ↔ s ∧ a ∨ ¬s ∧ b')
  assert.deepEqual(texts(parts.given), [])
  assert.deepEqual(texts(parts.goal), ['a ↔ s ∧ a ∨ ¬s ∧ b'])
})

test('splits an implication into given facts and goals', () => {
  const parts = breakdown('a ≥ 0 ∧ b ≥ 0 → a ≥ 0 ∧ (a > 0 ∨ b > 0)')
  assert.deepEqual(texts(parts.given), ['a ≥ 0', 'b ≥ 0'])
  assert.deepEqual(texts(parts.goal), ['a ≥ 0', 'a > 0 ∨ b > 0'])
})

test('chains implications to the right', () => {
  const parts = breakdown('a → b → c')
  assert.deepEqual(texts(parts.given), ['a', 'b'])
  assert.deepEqual(texts(parts.goal), ['c'])
})

test('keeps a bound variable inside its quantifier', () => {
  const formula =
    '∃ k: int :: 0 ≤ i ∧ (∀ k: int :: 0 ≤ k ∧ k < i → d[k] == p[k]) ∧ i < len(d) → (∀ k: int :: 0 ≤ i + 1 ∧ (0 ≤ k ∧ k < i + 1 → d[k] == p[k]))'
  const parts = breakdown(formula)
  assert.deepEqual(texts(parts.given), [
    '0 ≤ i',
    ['для любого k: int', ['0 ≤ k ∧ k < i → d[k] == p[k]']],
    'i < len(d)',
  ])
  assert.deepEqual(texts(parts.goal), [
    '0 ≤ i + 1',
    ['для любого k: int', ['0 ≤ k ∧ k < i + 1 → d[k] == p[k]']],
  ])
  assert.deepEqual(parts.scope, [])
})

test('moves a premise without the bound variable out of the quantifier', () => {
  const parts = breakdown('∀ k: int :: len(p) ≥ 1 → len(d) == 0 ∧ (0 ≤ k → d[k] == 0)')
  assert.deepEqual(texts(parts.given), ['len(p) ≥ 1'])
  assert.deepEqual(texts(parts.goal), ['len(d) == 0', ['для любого k: int', ['0 ≤ k → d[k] == 0']]])
})
