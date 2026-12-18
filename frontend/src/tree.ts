import {
  freshId,
  parse,
  type Block,
  type Claim,
  type Comment,
  type Func,
  type Kind,
  type Program,
  type Statement,
  type TypeName,
} from './syntax.ts'

export type Field = 'items' | 'requires' | 'ensures' | 'body' | 'then' | 'otherwise' | 'invariants'
export type Slot = 'top' | 'function' | 'nested' | 'requires' | 'ensures' | 'invariants'

export interface Place {
  owner: string
  field: Field
}

export interface Found {
  block: Block
  parent: Block | null
  field: Field
  index: number
}

export const ROOT = 'root'

const accepted: Record<Kind, Slot[]> = {
  function: ['top'],
  comment: ['top', 'function', 'nested'],
  var: ['function'],
  assign: ['function', 'nested'],
  store: ['function', 'nested'],
  if: ['function', 'nested'],
  while: ['function', 'nested'],
  assert: ['function', 'nested'],
  assume: ['function', 'nested'],
  skip: ['function', 'nested'],
  requires: ['requires'],
  ensures: ['ensures'],
  invariant: ['invariants'],
  variant: ['invariants'],
}

function lists(block: Block): [Field, Block[]][] {
  switch (block.kind) {
    case 'function':
      return [
        ['requires', block.requires],
        ['ensures', block.ensures],
        ['body', block.body],
      ]
    case 'if':
      return block.otherwise
        ? [
            ['then', block.then],
            ['otherwise', block.otherwise],
          ]
        : [['then', block.then]]
    case 'while':
      return [
        ['invariants', block.invariants],
        ['body', block.body],
      ]
    default:
      return []
  }
}

export function walk(
  list: Block[],
  visit: (found: Found) => void,
  parent: Block | null = null,
  field: Field = 'items',
) {
  list.forEach((block, index) => {
    visit({ block, parent, field, index })
    for (const [name, inner] of lists(block)) walk(inner, visit, block, name)
  })
}

export function find(program: Program, id: string): Found | null {
  let result: Found | null = null
  walk(program.items, (found) => {
    if (found.block.id === id) result = found
  })
  return result
}

export function contains(block: Block, id: string) {
  let hit = false
  walk([block], (found) => {
    if (found.block.id === id) hit = true
  })
  return hit
}

export function functions(program: Program) {
  return program.items.filter((item): item is Func => item.kind === 'function')
}

export function functionOf(program: Program, id: string) {
  return functions(program).find((item) => contains(item, id)) ?? null
}

export function loopAround(program: Program, id: string) {
  let loop: Block | null = null
  walk(program.items, ({ block }) => {
    if (block.kind === 'while' && contains(block, id)) loop = block
  })
  return loop as Block | null
}

export function hasLoop(func: Func) {
  let hit = false
  walk(func.body, ({ block }) => {
    if (block.kind === 'while') hit = true
  })
  return hit
}

export function variables(func: Func | null, type?: TypeName) {
  if (!func) return []
  const names = [...func.params, ...func.results]
    .filter((item) => !type || item.type === type)
    .map((item) => item.name)
  walk(func.body, ({ block }) => {
    if (block.kind !== 'var' || (type && block.type !== type)) return
    for (const name of block.names.split(',')) {
      const trimmed = name.trim()
      if (trimmed && !names.includes(trimmed)) names.push(trimmed)
    }
  })
  return names
}

export function emptySlots(program: Program) {
  let count = 0
  walk(program.items, ({ block }) => {
    const texts: string[] = []
    if ('formula' in block) texts.push(block.formula)
    if ('condition' in block) texts.push(block.condition)
    if ('value' in block) texts.push(block.value)
    if (block.kind === 'store') texts.push(block.index)
    if (block.kind === 'function') texts.push(block.name)
    if (block.kind === 'var') texts.push(block.names)
    count += texts.filter((text) => !text.trim()).length
  })
  return count
}

export function make(kind: Kind, func: Func | null): Block {
  const id = freshId()
  switch (kind) {
    case 'function':
      return {
        kind,
        id,
        name: 'f',
        params: [{ name: 'x', type: 'int' }],
        results: [{ name: 'r', type: 'int' }],
        requires: [],
        ensures: [],
        body: [],
      }
    case 'var':
      return { kind, id, names: 'i', type: 'int' }
    case 'comment':
      return { kind, id, text: '' }
    case 'assign':
      return { kind, id, target: func?.results[0]?.name ?? '', value: '' }
    case 'store':
      return { kind, id, target: variables(func, 'poly')[0] ?? '', index: '', value: '' }
    case 'if':
      return { kind, id, condition: '', then: [], otherwise: [] }
    case 'while':
      return { kind, id, condition: '', invariants: [], body: [] }
    case 'skip':
      return { kind, id }
    default:
      return { kind, id, formula: '' }
  }
}

function slotOf(program: Program, place: Place): Slot | null {
  if (place.owner === ROOT) return 'top'
  const owner = find(program, place.owner)?.block
  if (!owner) return null
  if (owner.kind === 'function') return place.field === 'body' ? 'function' : (place.field as Slot)
  if (owner.kind === 'while' && place.field === 'invariants') return 'invariants'
  return 'nested'
}

export function legal(program: Program, kind: Kind, place: Place, moving?: string) {
  const slot = slotOf(program, place)
  if (!slot || !accepted[kind].includes(slot)) return false
  if (place.owner === ROOT) return true
  const owner = find(program, place.owner)?.block
  if (!owner) return false
  if (moving) {
    const moved = find(program, moving)?.block
    if (moved && contains(moved, place.owner)) return false
  }
  if (kind === 'variant' && owner.kind === 'while')
    return !owner.invariants.some((claim) => claim.kind === 'variant' && claim.id !== moving)
  return true
}

function rebuild(program: Program, change: (list: Block[], place: Place) => Block[]): Program {
  function inner(block: Block): Block {
    const place = (field: Field) => ({ owner: block.id, field })
    switch (block.kind) {
      case 'function':
        return {
          ...block,
          requires: nested(block.requires, place('requires')) as Claim[],
          ensures: nested(block.ensures, place('ensures')) as Claim[],
          body: nested(block.body, place('body')) as Statement[],
        }
      case 'if':
        return {
          ...block,
          then: nested(block.then, place('then')) as Statement[],
          otherwise:
            block.otherwise && (nested(block.otherwise, place('otherwise')) as Statement[]),
        }
      case 'while':
        return {
          ...block,
          invariants: nested(block.invariants, place('invariants')) as Claim[],
          body: nested(block.body, place('body')) as Statement[],
        }
      default:
        return block
    }
  }
  function nested(list: Block[], place: Place) {
    return change(list, place).map(inner)
  }
  return {
    ...program,
    items: nested(program.items, { owner: ROOT, field: 'items' }) as (Func | Comment)[],
  }
}

export function update(program: Program, id: string, change: (block: Block) => Block) {
  return rebuild(program, (list) => list.map((block) => (block.id === id ? change(block) : block)))
}

export function remove(program: Program, id: string) {
  return rebuild(program, (list) => list.filter((block) => block.id !== id))
}

export function insert(program: Program, block: Block, place: Place, index: number) {
  return rebuild(program, (list, at) =>
    at.owner === place.owner && at.field === place.field
      ? [...list.slice(0, index), block, ...list.slice(index)]
      : list,
  )
}

export function move(program: Program, id: string, place: Place, index: number) {
  const found = find(program, id)
  if (!found) return program
  const owner = found.parent?.id ?? ROOT
  const same = owner === place.owner && found.field === place.field
  const target = same && found.index < index ? index - 1 : index
  return insert(remove(program, id), found.block, place, target)
}

export function length(program: Program, place: Place) {
  if (place.owner === ROOT) return program.items.length
  const owner = find(program, place.owner)?.block
  const list = owner && lists(owner).find(([field]) => field === place.field)
  return list ? list[1].length : 0
}

/**
 * Finds where a block picked in the palette should land without dragging.
 *
 * Args:
 *   program: Current blocks.
 *   kind: Kind of the new block.
 *   selected: Id of the selected block, if any.
 *   target: Empty list the user pointed at, if any.
 *
 * Returns:
 *   The list and index for the new block, or null when the language has no
 *   place for it yet.
 */
export function landing(
  program: Program,
  kind: Kind,
  selected: string | null,
  target: Place | null,
): (Place & { index: number }) | null {
  const chosen = selected ? find(program, selected) : null
  const func = (selected && functionOf(program, selected)) || functions(program)[0] || null
  const end = (place: Place) => ({ ...place, index: length(program, place) })
  if (kind === 'function') return end({ owner: ROOT, field: 'items' })
  if (kind === 'requires' || kind === 'ensures') return func && end({ owner: func.id, field: kind })
  if (kind === 'invariant' || kind === 'variant') {
    let loop =
      chosen?.block.kind === 'while'
        ? chosen.block
        : selected
          ? loopAround(program, selected)
          : null
    if (!loop)
      walk(program.items, ({ block }) => {
        if (block.kind === 'while') loop = block
      })
    if (!loop || loop.kind !== 'while') return null
    const place: Place = { owner: loop.id, field: 'invariants' }
    if (!legal(program, kind, place)) return null
    const invariants = loop.invariants.filter((claim) => claim.kind === 'invariant').length
    return { ...place, index: kind === 'variant' ? loop.invariants.length : invariants }
  }
  if (target && legal(program, kind, target)) return end(target)
  if (chosen && (chosen.block.kind === 'while' || chosen.block.kind === 'if')) {
    const field: Field = chosen.block.kind === 'while' ? 'body' : 'then'
    const place = { owner: chosen.block.id, field }
    if (!length(program, place) && legal(program, kind, place)) return end(place)
  }
  if (chosen?.parent && ['body', 'then', 'otherwise'].includes(chosen.field)) {
    const place = { owner: chosen.parent.id, field: chosen.field }
    if (legal(program, kind, place)) return { ...place, index: chosen.index + 1 }
  }
  if (kind === 'comment' && !func) return end({ owner: ROOT, field: 'items' })
  if (!func) return null
  const place: Place = { owner: func.id, field: 'body' }
  if (kind !== 'var') return end(place)
  const declared = func.body.findIndex((item) => item.kind !== 'var')
  return { ...place, index: declared < 0 ? func.body.length : declared }
}

/**
 * Gives each block the line it has in a verified text.
 *
 * The report speaks in line numbers of the text that was sent; blocks are
 * matched to that text by position, comments aside.
 *
 * Args:
 *   program: Blocks shown to the user.
 *   source: Text that was sent to the server.
 *
 * Returns:
 *   Line numbers keyed by block id; empty when the text does not parse.
 */
export function linesIn(program: Program, source: string): Record<string, number> {
  const lines: Record<string, number> = {}
  let other: Program
  try {
    other = parse(source)
  } catch {
    return lines
  }
  const code = (list: Block[]) => list.filter((block) => block.kind !== 'comment')
  function pair(mine: Block[], theirs: Block[]) {
    const left = code(mine)
    const right = code(theirs)
    left.slice(0, right.length).forEach((block, index) => {
      const twin = right[index]
      if (twin.line) lines[block.id] = twin.line
      const inner = lists(twin)
      lists(block).forEach(([, list], at) => inner[at] && pair(list, inner[at][1]))
    })
  }
  pair(program.items, other.items)
  return lines
}

export function blockAt(func: Func, lines: Record<string, number>, line: number | undefined) {
  if (!line) return null
  let result: Block | null = null
  walk([func], ({ block }) => {
    if (!result && lines[block.id] === line) result = block
  })
  return result as Block | null
}
