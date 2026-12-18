export type Lang = 'en' | 'ru'
export type TypeName = 'int' | 'rat' | 'bool' | 'poly'
export type ClaimKind = 'requires' | 'ensures' | 'invariant' | 'variant' | 'assert' | 'assume'

export interface Decl {
  name: string
  type: TypeName
}

interface Base {
  id: string
  line?: number
}

export interface Comment extends Base {
  kind: 'comment'
  text: string
}

export interface VarDecl extends Base {
  kind: 'var'
  names: string
  type: TypeName
}

export interface Assign extends Base {
  kind: 'assign'
  target: string
  value: string
}

export interface Store extends Base {
  kind: 'store'
  target: string
  index: string
  value: string
}

export interface Claim extends Base {
  kind: ClaimKind
  formula: string
}

export interface Skip extends Base {
  kind: 'skip'
}

export interface If extends Base {
  kind: 'if'
  condition: string
  then: Statement[]
  otherwise: Statement[] | null
}

export interface While extends Base {
  kind: 'while'
  condition: string
  invariants: Claim[]
  body: Statement[]
}

export interface Func extends Base {
  kind: 'function'
  name: string
  params: Decl[]
  results: Decl[]
  requires: Claim[]
  ensures: Claim[]
  body: Statement[]
}

export type Statement = Comment | VarDecl | Assign | Store | Claim | Skip | If | While
export type Block = Statement | Func
export type Kind = Block['kind']

export interface Program {
  items: (Func | Comment)[]
  lang: Lang
}

export class ParseFailure extends Error {
  line: number

  constructor(message: string, line: number) {
    super(message)
    this.line = line
  }
}

const russian: Record<string, string> = {
  function: 'функция',
  returns: 'возвращает',
  requires: 'требует',
  ensures: 'гарантирует',
  var: 'перем',
  if: 'если',
  else: 'иначе',
  while: 'пока',
  invariant: 'инвариант',
  variant: 'вариант',
  assert: 'утвердить',
  assume: 'допустим',
  skip: 'пропуск',
  forall: 'для_всех',
  exists: 'существует',
  true: 'истина',
  false: 'ложь',
  div: 'дел',
  mod: 'ост',
  int: 'цел',
  rat: 'рац',
  bool: 'лог',
  poly: 'полином',
}
const english = Object.fromEntries(Object.entries(russian).map(([en, ru]) => [ru, en]))
const letters = 'A-Za-zА-Яа-яЁё_'
const identifier = new RegExp(`[${letters}][${letters}0-9]*`, 'g')
const identifierAt = new RegExp(identifier.source, 'y')
const typeNames: readonly string[] = ['int', 'rat', 'bool', 'poly']

export const types = typeNames as readonly TypeName[]

export function canonical(word: string): string | null {
  if (Object.hasOwn(russian, word)) return word
  return Object.hasOwn(english, word) ? english[word] : null
}

export function keyword(word: string, lang: Lang) {
  return lang === 'ru' ? russian[word] : word
}

export function translate(text: string, lang: Lang) {
  return text.replace(identifier, (word) => {
    const known = canonical(word)
    return known ? keyword(known, lang) : word
  })
}

export function symbols(text: string) {
  const boundary = `(^|[^${letters}0-9])`
  const end = `(?![${letters}0-9])`
  return text
    .replace(/<==>/g, '↔')
    .replace(/==>/g, '→')
    .replace(/&&/g, '∧')
    .replace(/\|\|/g, '∨')
    .replace(/!=/g, '≠')
    .replace(/<=/g, '≤')
    .replace(/>=/g, '≥')
    .replace(/!/g, '¬')
    .replace(new RegExp(`${boundary}(?:forall|для_всех)${end}`, 'g'), '$1∀')
    .replace(new RegExp(`${boundary}(?:exists|существует)${end}`, 'g'), '$1∃')
}

export function display(text: string, lang: Lang) {
  return translate(symbols(text), lang)
}

let counter = 0

export function freshId() {
  counter += 1
  return 'b' + counter
}

/**
 * Parses a program into blocks.
 *
 * Only statement structure is parsed; formulas and expressions stay text,
 * so the server remains the single authority on their syntax.
 *
 * Args:
 *   source: Program text in either keyword language.
 *
 * Returns:
 *   The block tree and the language of the first function keyword.
 *
 * Raises:
 *   ParseFailure: If the statement structure cannot be read.
 */
export function parse(source: string): Program {
  let at = 0
  let lang: Lang | null = null
  const size = source.length
  const starts = [0]
  for (let k = 0; k < size; k++) if (source[k] === '\n') starts.push(k + 1)

  function lineAt(position: number) {
    let low = 0
    let high = starts.length - 1
    while (low < high) {
      const middle = (low + high + 1) >> 1
      if (starts[middle] <= position) low = middle
      else high = middle - 1
    }
    return low + 1
  }
  function fail(message: string, position = at): never {
    throw new ParseFailure(message, lineAt(position))
  }
  function space() {
    while (at < size && /\s/.test(source[at])) at++
  }
  function peekWord() {
    identifierAt.lastIndex = at
    return identifierAt.exec(source)?.[0] ?? null
  }
  function takeWord() {
    const word = peekWord()
    if (word) at += word.length
    return word
  }
  function peekKeyword() {
    return canonical(peekWord() ?? '')
  }
  function expect(text: string, where = '') {
    space()
    if (!source.startsWith(text, at)) fail(`Ожидалось «${text}»${where && ' ' + where}`)
    at += text.length
  }
  function comment(): Comment {
    const start = at
    let end = source.indexOf('\n', at)
    if (end < 0) end = size
    const text = source.slice(at + 2, end).replace(/^ /, '')
    at = end
    return { kind: 'comment', id: freshId(), text, line: lineAt(start) }
  }
  function balanced(open: string, close: string) {
    const start = at
    let depth = 1
    while (at < size) {
      const char = source[at]
      if (char === open) depth++
      else if (char === close) {
        depth--
        if (!depth) {
          const text = source.slice(start, at)
          at++
          return text.trim()
        }
      } else if (char === '{' || char === '}' || char === ';') break
      at++
    }
    return fail(`Не закрыта скобка «${open}»`, start)
  }
  function expression(stops: string[], where: string) {
    space()
    const start = at
    let depth = 0
    while (at < size) {
      const char = source[at]
      if (char === '(' || char === '[') depth++
      else if (char === ')' || char === ']') {
        if (!depth) break
        depth--
      } else if (!depth && (char === ';' || char === '{' || char === '}')) break
      else if (!depth && stops.length && !/[A-Za-zА-Яа-яЁё0-9_]/.test(source[at - 1] ?? '')) {
        const word = peekWord()
        if (word && stops.includes(canonical(word) ?? '')) break
      }
      at++
    }
    const text = source.slice(start, at).trim()
    if (!text) fail('Пустая формула' + (where && ' ' + where), start)
    return text
  }
  function declarations(text: string, position: number) {
    const result: Decl[] = []
    if (!text.trim()) return result
    let pending: string[] = []
    for (const part of text.split(',')) {
      const match = part
        .trim()
        .match(new RegExp(`^([${letters}][${letters}0-9]*)\\s*(?::\\s*([${letters}]+))?$`))
      if (!match) return fail(`Не понял объявление «${part.trim()}»`, position)
      pending.push(match[1])
      if (match[2]) {
        const type = canonical(match[2])
        if (!type || !typeNames.includes(type))
          return fail(`Неизвестный тип «${match[2]}»`, position)
        for (const name of pending) result.push({ name, type: type as TypeName })
        pending = []
      }
    }
    if (pending.length) fail(`Не указан тип у «${pending.join(', ')}»`, position)
    return result
  }
  function claims(kinds: ClaimKind[], where: string) {
    const result: Claim[] = []
    for (;;) {
      space()
      const word = peekKeyword() as ClaimKind | null
      if (word && kinds.includes(word)) {
        const line = lineAt(at)
        takeWord()
        result.push({ kind: word, id: freshId(), formula: expression(kinds, where), line })
      } else if (source.startsWith('//', at)) comment()
      else return result
    }
  }
  function block() {
    expect('{')
    const body: Statement[] = []
    for (;;) {
      space()
      if (at >= size) fail('Не закрыта фигурная скобка «{»')
      if (source[at] === '}') {
        at++
        return body
      }
      body.push(statement())
    }
  }
  function statement(): Statement {
    space()
    const start = at
    if (source.startsWith('//', at)) return comment()
    const word = peekKeyword()
    const line = lineAt(start)
    if (word === 'var') {
      takeWord()
      space()
      const end = source.indexOf(';', at)
      if (end < 0) fail('Нет «;» после объявления')
      const list = declarations(source.slice(at, end), at)
      at = end + 1
      if (!list.length) fail('Пустое объявление переменных', start)
      const type = list[0].type
      if (list.some((item) => item.type !== type))
        fail('Переменные разных типов объявите отдельно', start)
      return {
        kind: 'var',
        id: freshId(),
        names: list.map((item) => item.name).join(', '),
        type,
        line,
      }
    }
    if (word === 'if') {
      takeWord()
      expect('(', 'после «если»')
      const condition = balanced('(', ')')
      const then = block()
      space()
      let otherwise: Statement[] | null = null
      if (peekKeyword() === 'else') {
        takeWord()
        space()
        otherwise = peekKeyword() === 'if' ? [statement()] : block()
      }
      return { kind: 'if', id: freshId(), condition, then, otherwise, line }
    }
    if (word === 'while') {
      takeWord()
      expect('(', 'после «пока»')
      const condition = balanced('(', ')')
      const invariants = claims(['invariant', 'variant'], 'в инварианте')
      return { kind: 'while', id: freshId(), condition, invariants, body: block(), line }
    }
    if (word === 'assert' || word === 'assume') {
      takeWord()
      const formula = expression([], '')
      expect(';')
      return { kind: word, id: freshId(), formula, line }
    }
    if (word === 'skip') {
      takeWord()
      expect(';')
      return { kind: 'skip', id: freshId(), line }
    }
    if (word) fail(`Здесь не может стоять «${peekWord()}»`)
    const target = takeWord()
    if (!target) return fail('Ожидалась команда')
    space()
    if (source[at] === '[') {
      at++
      const index = balanced('[', ']')
      expect(':=', 'в записи коэффициента')
      const value = expression([], '')
      expect(';')
      return { kind: 'store', id: freshId(), target, index, value, line }
    }
    expect(':=', `после «${target}»`)
    const value = expression([], 'справа от «:=»')
    expect(';')
    return { kind: 'assign', id: freshId(), target, value, line }
  }
  function func(): Func {
    const line = lineAt(at)
    const head = takeWord()
    lang ??= head === russian.function ? 'ru' : 'en'
    space()
    const name = takeWord()
    if (!name) return fail('Нет имени функции')
    expect('(', 'после имени функции')
    const paramsAt = at
    const params = declarations(balanced('(', ')'), paramsAt)
    space()
    let results: Decl[] = []
    if (peekKeyword() === 'returns') {
      takeWord()
      expect('(')
      const resultsAt = at
      results = declarations(balanced('(', ')'), resultsAt)
    }
    const spec = claims(['requires', 'ensures'], 'в спецификации')
    space()
    if (source[at] !== '{') fail('Ожидалось «{», начало тела функции')
    return {
      kind: 'function',
      id: freshId(),
      name,
      params,
      results,
      requires: spec.filter((claim) => claim.kind === 'requires'),
      ensures: spec.filter((claim) => claim.kind === 'ensures'),
      body: block(),
      line,
    }
  }

  const items: (Func | Comment)[] = []
  for (;;) {
    space()
    if (at >= size) break
    if (source.startsWith('//', at)) items.push(comment())
    else if (peekKeyword() === 'function') items.push(func())
    else fail('Ожидалось «функция» или комментарий')
  }
  return { items, lang: lang ?? 'ru' }
}

export interface Printed {
  text: string
  lines: Record<string, number>
}

/**
 * Prints blocks as program text.
 *
 * Args:
 *   program: Block tree to print.
 *   lang: Keyword language of the output.
 *
 * Returns:
 *   The text and the line each block starts on, keyed by block id.
 */
export function print(program: Program, lang: Lang): Printed {
  const output: string[] = []
  const lines: Record<string, number> = {}
  const word = (name: string) => keyword(name, lang)
  const text = (formula: string) => display(formula, lang)
  const declare = (list: Decl[]) =>
    list.map((item) => `${item.name}: ${word(item.type)}`).join(', ')

  function put(indent: number, line: string, block?: Block) {
    output.push('  '.repeat(indent) + line)
    if (block && !(block.id in lines)) lines[block.id] = output.length
  }
  function body(list: Statement[], indent: number) {
    for (const item of list) statement(item, indent)
  }
  function statement(item: Statement, indent: number) {
    switch (item.kind) {
      case 'comment':
        return put(indent, '// ' + item.text, item)
      case 'var':
        return put(indent, `${word('var')} ${item.names}: ${word(item.type)};`, item)
      case 'assign':
        return put(indent, `${item.target} := ${text(item.value)};`, item)
      case 'store':
        return put(indent, `${item.target}[${text(item.index)}] := ${text(item.value)};`, item)
      case 'skip':
        return put(indent, word('skip') + ';', item)
      case 'if':
        put(indent, `${word('if')} (${text(item.condition)}) {`, item)
        body(item.then, indent + 1)
        if (item.otherwise) {
          put(indent, `} ${word('else')} {`)
          body(item.otherwise, indent + 1)
        }
        return put(indent, '}')
      case 'while': {
        put(indent, `${word('while')} (${text(item.condition)})`, item)
        const ordered = [...item.invariants].sort(
          (a, b) => Number(a.kind === 'variant') - Number(b.kind === 'variant'),
        )
        for (const claim of ordered)
          put(indent + 1, `${word(claim.kind)} ${text(claim.formula)}`, claim)
        put(indent, '{')
        body(item.body, indent + 1)
        return put(indent, '}')
      }
      default:
        return put(indent, `${word(item.kind)} ${text(item.formula)};`, item)
    }
  }

  let first = true
  for (const item of program.items) {
    if (item.kind === 'comment') {
      put(0, '// ' + item.text, item)
      continue
    }
    const last = output.at(-1)
    if (!first && last !== undefined && last !== '' && !last.startsWith('//')) output.push('')
    first = false
    const results = item.results.length ? ` ${word('returns')} (${declare(item.results)})` : ''
    put(0, `${word('function')} ${item.name}(${declare(item.params)})${results}`, item)
    for (const claim of [...item.requires, ...item.ensures])
      put(1, `${word(claim.kind)} ${text(claim.formula)}`, claim)
    put(0, '{')
    body(item.body, 1)
    put(0, '}')
  }
  return { text: output.join('\n') + '\n', lines }
}
