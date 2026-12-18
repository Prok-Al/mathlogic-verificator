export interface Part {
  text: string
}

export interface Scope {
  quantifier: string
  variable: string
  items: Item[]
}

export type Item = Part | Scope

export interface Breakdown {
  scope: string[]
  given: Item[]
  goal: Item[]
}

type Shape =
  | { quantifier: '∀' | '∃'; variable: string; type: string; body: string; text: string }
  | { operator: string; parts: string[]; text: string }
  | { text: string }

const identifier = /[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*/g
const operators = ['↔', '→', '∨', '∧']

function unwrap(formula: string) {
  let text = formula.trim()
  while (text.startsWith('(') && text.endsWith(')')) {
    let depth = 0
    let whole = true
    for (let i = 0; i < text.length; i++) {
      const char = text[i]
      if (char === '(' || char === '[') depth++
      else if (char === ')' || char === ']') depth--
      if (!depth && i < text.length - 1) {
        whole = false
        break
      }
    }
    if (!whole) break
    text = text.slice(1, -1).trim()
  }
  return text
}

/**
 * Finds the main connective of a formula.
 *
 * Follows docs/LANGUAGE.md §3: a quantifier body runs to the end of the
 * expression, then ↔ (left associative), → (right associative), ∨ and ∧
 * bind tighter in that order.
 */
function shape(formula: string): Shape {
  const text = unwrap(formula)
  const head = text.match(/^([∀∃])\s*([^:]+?)\s*:\s*([^:]+?)\s*::\s*/)
  if (head)
    return {
      quantifier: head[1] as '∀' | '∃',
      variable: head[2].trim(),
      type: head[3].trim(),
      body: text.slice(head[0].length),
      text,
    }
  const found: Record<string, number[]> = { '↔': [], '→': [], '∨': [], '∧': [] }
  let depth = 0
  for (let i = 0; i < text.length; i++) {
    const char = text[i]
    if (char === '(' || char === '[') depth++
    else if (char === ')' || char === ']') depth--
    else if (!depth && (char === '∀' || char === '∃')) break
    else if (!depth && Object.hasOwn(found, char)) found[char].push(i)
  }
  for (const operator of operators) {
    const positions = found[operator]
    if (!positions.length) continue
    const cuts =
      operator === '↔'
        ? [positions[positions.length - 1]]
        : operator === '→'
          ? [positions[0]]
          : positions
    const parts: string[] = []
    let from = 0
    for (const cut of cuts) {
      parts.push(text.slice(from, cut).trim())
      from = cut + 1
    }
    parts.push(text.slice(from).trim())
    return { operator, parts, text }
  }
  return { text }
}

function mentions(text: string, variable: string) {
  const found: string[] = text.match(identifier) ?? []
  return found.includes(variable)
}

function bound(text: string, variable: string) {
  if (!mentions(text, variable)) return true
  const top = shape(text)
  return 'quantifier' in top && top.variable === variable
}

function uses(item: Item, variable: string): boolean {
  if ('items' in item)
    return item.variable !== variable && item.items.some((inner) => uses(inner, variable))
  return mentions(item.text, variable)
}

function universal(variable: string, type: string, items: Item[]) {
  const result: Item[] = []
  let scope: Scope | null = null
  for (const item of items) {
    if (!uses(item, variable)) {
      result.push(item)
      continue
    }
    if (!scope) {
      scope = { quantifier: `для любого ${variable}: ${type}`, variable, items: [] }
      result.push(scope)
    }
    scope.items.push(item)
  }
  return result
}

function conjuncts(formula: string): Item[] {
  const top = shape(formula)
  if ('operator' in top && top.operator === '∧') return top.parts.flatMap(conjuncts)
  if ('quantifier' in top && top.quantifier === '∀')
    return universal(top.variable, top.type, conjuncts(top.body))
  return [{ text: top.text }]
}

/**
 * Splits a verification condition into what is given and what must be proved.
 *
 * Only equivalences are applied, so the parts mean exactly what the formula
 * means: A → (B → C) ≡ A ∧ B → C; ∀x (A ∧ B) ≡ ∀x A ∧ ∀x B; ∀x P ≡ P when
 * x is not in P; ∀x (A → B) ≡ A → ∀x B when x is not in A;
 * ∃x (A → B) ≡ (∀x A) → B when x is not free in B. Where none applies the
 * formula stays whole.
 *
 * Args:
 *   formula: Condition in Unicode notation.
 *
 * Returns:
 *   Outer quantifiers that stay around everything, the given facts and the goals.
 */
export function breakdown(formula: string): Breakdown {
  const scope: string[] = []
  let given: Item[] = []
  let top = shape(formula)
  for (;;) {
    if ('quantifier' in top && top.quantifier === '∀') {
      const body = shape(top.body)
      if (!('operator' in body) || body.operator !== '→')
        return { scope, given, goal: conjuncts(top.text) }
      if (!mentions(body.parts[0], top.variable)) {
        given = given.concat(conjuncts(body.parts[0]))
        return {
          scope,
          given,
          goal: conjuncts(`∀ ${top.variable}: ${top.type} :: ${body.parts[1]}`),
        }
      }
      scope.push(`для любого ${top.variable}: ${top.type}`)
      top = body
      continue
    }
    if ('quantifier' in top) {
      const body = shape(top.body)
      if ('operator' in body && body.operator === '→' && bound(body.parts[1], top.variable)) {
        given = given.concat(universal(top.variable, top.type, conjuncts(body.parts[0])))
        top = shape(body.parts[1])
        continue
      }
      return { scope, given, goal: [{ text: top.text }] }
    }
    if ('operator' in top && top.operator === '→') {
      given = given.concat(conjuncts(top.parts[0]))
      top = shape(top.parts[1])
      continue
    }
    return { scope, given, goal: conjuncts(top.text) }
  }
}
