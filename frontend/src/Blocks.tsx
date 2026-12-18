import { useLayoutEffect, useRef, useState, type MouseEvent, type ReactNode } from 'react'
import { GripVertical, Plus, X } from 'lucide-react'
import type { Condition } from './api'
import { StatusGlyph, Turnstile } from './icons'
import {
  display,
  keyword,
  types,
  type Block,
  type Decl,
  type Func,
  type Lang,
  type Program,
  type Statement,
  type TypeName,
} from './syntax'
import { ROOT, functionOf, remove, update, variables, type Field, type Place } from './tree'
import { conditionTitle, statusWord, values } from './wording'

export interface Mark {
  solver: string
  condition: Condition
}

export interface Marks {
  entry: Record<string, Mark[]>
  step: Record<string, Mark[]>
  exit: Record<string, Mark[]>
  failed: Record<string, Condition>
}

interface Props {
  program: Program
  lang: Lang
  marks: Marks | null
  selected: string | null
  target: Place | null
  flash: string | null
  hot: string | null
  showEmpty: boolean
  checking: boolean
  onChange: (program: Program) => void
  onSelect: (id: string | null) => void
  onTarget: (place: Place) => void
  onCondition: (id: string) => void
  onHot: (id: string | null) => void
}

interface Focus {
  id: string
  field: string
}

const replacements = [
  ['<==>', '↔'],
  ['==>', '→'],
  ['&&', '∧'],
  ['||', '∨'],
  ['!=', '≠'],
  ['<=', '≤'],
  ['>=', '≥'],
]
const operators = ['∧', '∨', '¬', '→', '↔', '≤', '≥', '≠', '==', '∀', '∃']
const builtins = ['gcd', 'len', 'abs', 'zeros']

function withSymbols(text: string) {
  let result = text
  for (const [ascii, symbol] of replacements) result = result.split(ascii).join(symbol)
  return result.replace(/!(?=[^=])/g, '¬')
}

function caretOffset(element: HTMLElement) {
  const selection = getSelection()
  if (!selection?.rangeCount) return element.textContent?.length ?? 0
  const range = selection.getRangeAt(0).cloneRange()
  range.selectNodeContents(element)
  range.setEnd(selection.getRangeAt(0).endContainer, selection.getRangeAt(0).endOffset)
  return range.toString().length
}

function placeCaret(element: HTMLElement, offset: number) {
  const node = element.firstChild ?? element.appendChild(document.createTextNode(''))
  const range = document.createRange()
  range.setStart(node, Math.min(offset, node.textContent?.length ?? 0))
  range.collapse(true)
  const selection = getSelection()
  selection?.removeAllRanges()
  selection?.addRange(range)
}

interface SlotProps {
  value: string
  placeholder: string
  onInput: (text: string) => void
  onFocus?: () => void
  onBlur?: () => void
  className?: string
  formula?: boolean
  flagged?: boolean
}

function Slot({
  value,
  placeholder,
  onInput,
  onFocus,
  onBlur,
  className = '',
  formula,
  flagged,
}: SlotProps) {
  const element = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => {
    const node = element.current
    if (node && node.textContent !== value && document.activeElement !== node)
      node.textContent = value
  }, [value])
  return (
    <span
      ref={element}
      className={`slot ${className} ${flagged && !value.trim() ? 'empty-bad' : ''}`}
      contentEditable="plaintext-only"
      suppressContentEditableWarning
      spellCheck={false}
      data-ph={placeholder}
      onFocus={onFocus}
      onBlur={onBlur}
      onKeyDown={(event) => {
        if (event.key === 'Enter') {
          event.preventDefault()
          event.currentTarget.blur()
        }
      }}
      onInput={(event) => {
        const node = event.currentTarget
        const text = node.textContent ?? ''
        if (formula) {
          const offset = caretOffset(node)
          const before = withSymbols(text.slice(0, offset))
          const next = before + withSymbols(text.slice(offset))
          if (next !== text) {
            node.textContent = next
            placeCaret(node, before.length)
          }
        }
        onInput((node.textContent ?? '').replace(/\n/g, ' '))
      }}
    />
  )
}

export function Blocks(props: Props) {
  const { program, lang, marks, selected, target, flash, hot, showEmpty, checking } = props
  const [focus, setFocus] = useState<Focus | null>(null)
  const word = (name: string) => keyword(name, lang)
  const edit = (id: string, change: (block: Block) => Block) =>
    props.onChange(update(program, id, change))

  function field(block: Block, name: string, placeholder: string, extra: Partial<SlotProps> = {}) {
    const raw = (block as unknown as Record<string, string>)[name] ?? ''
    const formula = ['formula', 'condition', 'value', 'index'].includes(name)
    return (
      <Slot
        key={name}
        value={formula ? display(raw, lang) : raw}
        placeholder={placeholder}
        formula={formula}
        flagged={showEmpty}
        onFocus={() => {
          props.onSelect(block.id)
          setFocus({ id: block.id, field: name })
        }}
        onBlur={() =>
          setTimeout(() => {
            if (!document.activeElement?.classList.contains('slot')) setFocus(null)
          }, 120)
        }
        onInput={(text) =>
          edit(block.id, (current) => ({
            ...current,
            [name]: name === 'name' || name === 'names' ? text.trim() : text,
          }))
        }
        {...extra}
      />
    )
  }

  function helper(block: Block, name: string) {
    if (focus?.id !== block.id || focus.field !== name) return null
    const insert = (text: string) => (event: MouseEvent) => {
      event.preventDefault()
      document.execCommand('insertText', false, text)
    }
    const quantifier = (symbol: string) => `${symbol} k: ${word('int')} :: `
    return (
      <div className="helper">
        {variables(functionOf(program, block.id)).map((name) => (
          <button key={name} className="hv" onMouseDown={insert(name)}>
            {name}
          </button>
        ))}
        <span className="sepr" />
        {operators.map((symbol) => (
          <button
            key={symbol}
            title={symbol}
            onMouseDown={insert(
              symbol === '∀' || symbol === '∃' ? quantifier(symbol) : ` ${symbol} `,
            )}
          >
            {symbol}
          </button>
        ))}
        <span className="sepr" />
        {builtins.map((name) => (
          <button key={name} className="hf" onMouseDown={insert(name + '(')}>
            {name}
          </button>
        ))}
      </div>
    )
  }

  function typeSelect(value: TypeName, change: (type: TypeName) => void) {
    return (
      <select
        className="sel-t"
        value={value}
        onChange={(event) => change(event.target.value as TypeName)}
      >
        {types.map((type) => (
          <option key={type} value={type}>
            {word(type)}
          </option>
        ))}
      </select>
    )
  }

  function targetSelect(block: Extract<Block, { target: string }>, names: string[]) {
    const options = block.target && !names.includes(block.target) ? [...names, block.target] : names
    return (
      <select
        className="sel-t"
        value={block.target}
        onChange={(event) =>
          edit(block.id, (current) => ({ ...current, target: event.target.value }))
        }
      >
        {!options.length && <option value="">—</option>}
        {options.map((name) => (
          <option key={name}>{name}</option>
        ))}
      </select>
    )
  }

  function seam(list: Mark[] | undefined, kind: Condition['kind'], func: Func) {
    if (!list?.length)
      return (
        <div className="seam idle" title="Условие корректности: статус появится после проверки">
          <Turnstile />
          <span className="sn">{conditionTitle(kind, func)}</span>
          {checking && <span className="sk" />}
        </div>
      )
    const worst =
      list.find((mark) => mark.condition.status === 'failed') ??
      list.find((mark) => mark.condition.status === 'unknown') ??
      list[0]
    const { condition } = list[0]
    const tone = { proved: 'ok', failed: 'bad', unknown: 'unk' }[worst.condition.status]
    const tail =
      list.length > 1
        ? list.map((mark) => `${mark.solver} ${statusWord(mark.condition)}`).join(' · ')
        : statusWord(condition) +
          (condition.status === 'failed' && condition.explanation
            ? ' при ' + values(condition.explanation.inputs)
            : '')
    return (
      <div
        className={`seam ${tone} ${hot === condition.id ? 'hl' : ''}`}
        role="button"
        onClick={() => props.onCondition(condition.id)}
        onMouseEnter={() => props.onHot(condition.id)}
        onMouseLeave={() => props.onHot(null)}
      >
        <StatusGlyph status={worst.condition.status} />
        <span className="sn">{conditionTitle(kind, func)}</span>
        <span className="ss">{tail}</span>
      </div>
    )
  }

  function failure(block: Block) {
    const explanation = marks?.failed[block.id]?.explanation
    if (!explanation) return null
    if (/инвариант при входе/.test(explanation.message))
      return (
        <div className="bad-note">
          Неверен уже при входе в цикл, если {values(explanation.inputs)}
        </div>
      )
    if (/постусловие/.test(explanation.message))
      return (
        <div className="bad-note">
          Неверно при {values(explanation.inputs)}: получается {values(explanation.outputs)}
        </div>
      )
    return <div className="bad-note">{explanation.message}</div>
  }

  function list(
    items: Block[],
    owner: string,
    name: Field,
    func: Func | null,
    hint: string,
    extras: { before?: Record<string, ReactNode>; after?: Record<string, ReactNode> } = {},
  ) {
    const targeted = target?.owner === owner && target.field === name
    return (
      <div className={`list ${targeted ? 'target' : ''}`} data-owner={owner} data-field={name}>
        {items.map((item) => (
          <Fragmented
            key={item.id}
            before={extras.before?.[item.id]}
            after={extras.after?.[item.id]}
          >
            {node(item, func)}
          </Fragmented>
        ))}
        {!items.length && hint && (
          <div className="empty-hint" onClick={() => props.onTarget({ owner, field: name })}>
            {hint}
          </div>
        )}
      </div>
    )
  }

  function body(items: Statement[], owner: string, name: Field, func: Func, entryBefore?: string) {
    const before: Record<string, ReactNode> = {}
    const after: Record<string, ReactNode> = {}
    for (const item of items) {
      if (item.kind !== 'while') continue
      if (item.id === entryBefore) before[item.id] = seam(marks?.entry[func.id], 'entry', func)
      after[item.id] = seam(marks?.exit[item.id], 'loop_exit', func)
    }
    const hint = 'Перетащите сюда команду или нажмите здесь, а затем на блок палитры'
    return list(items, owner, name, func, hint, { before, after })
  }

  function shell(block: Block, role: string, content: ReactNode) {
    const classes = [
      'blk',
      role,
      block.kind,
      selected === block.id ? 'sel' : '',
      marks?.failed[block.id] ? 'bad' : '',
      flash === block.id ? 'flash' : '',
    ]
    return (
      <div className={classes.join(' ')} data-id={block.id} data-kind={block.kind}>
        <span className="grip" data-grip>
          <GripVertical />
        </span>
        {content}
        <button
          className="xbtn"
          title="Убрать блок"
          onClick={() => props.onChange(remove(program, block.id))}
        >
          <X />
        </button>
      </div>
    )
  }

  function declarations(func: Func, name: 'params' | 'results', what: string) {
    const items = func[name]
    const change = (index: number, patch: Partial<Decl>) =>
      edit(func.id, (current) => ({
        ...current,
        [name]: items.map((item, at) => (at === index ? { ...item, ...patch } : item)),
      }))
    const free = (name === 'params' ? 'abcdefgh' : 'rstuvw')
      .split('')
      .find((letter) => !variables(func).includes(letter))
    return (
      <span className="sig">
        {items.map((item, index) => (
          <span className="decl" key={index}>
            {index === 0 && <span className="op">(</span>}
            <span className="chip">
              <Slot
                className="ident"
                value={item.name}
                placeholder="имя"
                flagged={showEmpty}
                onFocus={() => props.onSelect(func.id)}
                onInput={(text) => change(index, { name: text.trim() })}
              />
              <span className="op">:</span>
              {typeSelect(item.type, (type) => change(index, { type }))}
              <button
                className="rm"
                title={`Убрать ${what}${item.name ? ` «${item.name}»` : ''}`}
                onClick={() =>
                  edit(func.id, (current) => ({
                    ...current,
                    [name]: items.filter((_, at) => at !== index),
                  }))
                }
              >
                <X />
              </button>
            </span>
            {index < items.length - 1 && <span className="op">,</span>}
          </span>
        ))}
        <span className="decl">
          {!items.length && <span className="op">(</span>}
          <button
            className="addp"
            title={`Добавить ${what}`}
            aria-label={`Добавить ${what}`}
            onClick={() =>
              edit(func.id, (current) => ({
                ...current,
                [name]: [...items, { name: free ?? 'z', type: 'int' }],
              }))
            }
          >
            <Plus />
          </button>
          <span className="op">)</span>
        </span>
      </span>
    )
  }

  function node(block: Block, func: Func | null): ReactNode {
    switch (block.kind) {
      case 'comment':
        return shell(
          block,
          'r-struct',
          <div className="row">
            <span className="op">//</span>
            {field(block, 'text', 'комментарий', { className: 'cmt' })}
          </div>,
        )
      case 'var':
        return shell(
          block,
          'r-struct',
          <div className="row">
            <span className="kw">{word('var')}</span>
            {field(block, 'names', 'x, y', { className: 'ident' })}
            <span className="op">:</span>
            {typeSelect(block.type, (type) => edit(block.id, (current) => ({ ...current, type })))}
          </div>,
        )
      case 'assign':
        return shell(
          block,
          'r-cmd',
          <>
            <div className="row">
              {targetSelect(block, variables(func))}
              <span className="op">:=</span>
              {field(block, 'value', 'выражение')}
            </div>
            {helper(block, 'value')}
          </>,
        )
      case 'store':
        return shell(
          block,
          'r-cmd',
          <>
            <div className="row">
              {targetSelect(block, variables(func, 'poly'))}
              <span className="op">[</span>
              {field(block, 'index', 'i')}
              <span className="op">] :=</span>
              {field(block, 'value', 'выражение')}
            </div>
            {helper(block, 'index')}
            {helper(block, 'value')}
          </>,
        )
      case 'skip':
        return shell(
          block,
          'r-cmd',
          <div className="row">
            <span className="kw">{word('skip')}</span>
          </div>,
        )
      case 'if':
        return shell(
          block,
          'r-cmd',
          <>
            <div className="chead">
              <span className="kw">{word('if')}</span>
              {field(block, 'condition', 'условие')}
            </div>
            {helper(block, 'condition')}
            <div className="cwrap">
              <div className="cbody">{func && body(block.then, block.id, 'then', func)}</div>
              <div className="cmid">
                {block.otherwise ? (
                  <>
                    <span className="kw">{word('else')}</span>
                    <button
                      className="rm-else"
                      title={`Убрать ветку «${word('else')}»`}
                      onClick={() => edit(block.id, (current) => ({ ...current, otherwise: null }))}
                    >
                      <X />
                    </button>
                  </>
                ) : (
                  <button
                    className="add-else"
                    onClick={() => edit(block.id, (current) => ({ ...current, otherwise: [] }))}
                  >
                    + {word('else')}
                  </button>
                )}
              </div>
              {block.otherwise && (
                <div className="cbody">
                  {func && body(block.otherwise, block.id, 'otherwise', func)}
                </div>
              )}
            </div>
          </>,
        )
      case 'while':
        return shell(
          block,
          'r-cmd',
          <>
            <div className="chead">
              <span className="kw">{word('while')}</span>
              {field(block, 'condition', 'условие')}
            </div>
            {helper(block, 'condition')}
            <div className="cwrap">
              <div className="inv-zone">
                <span className="zlbl">Инвариант: верно перед каждым шагом</span>
                {list(
                  block.invariants,
                  block.id,
                  'invariants',
                  func,
                  `Перетащите сюда «${word('invariant')}»`,
                )}
              </div>
              <div className="cbody">
                {func && body(block.body, block.id, 'body', func)}
                {func && seam(marks?.step[block.id], 'loop_preserve', func)}
              </div>
            </div>
          </>,
        )
      case 'function': {
        const loop = block.body.find((item) => item.kind === 'while')
        return shell(
          block,
          'r-struct',
          <>
            <div className="fhead">
              <span className="kw">{word('function')}</span>
              {field(block, 'name', 'имя', { className: 'ident' })}
              {declarations(block, 'params', 'параметр')}
              <span className="group">
                <span className="kw">{word('returns')}</span>
                {declarations(block, 'results', 'результат')}
              </span>
            </div>
            <div className="fsec pre">
              <div className="slbl">
                Дано<small>предусловие</small>
              </div>
              {list(
                block.requires,
                block.id,
                'requires',
                block,
                'Нет: функция принимает любые входы',
              )}
            </div>
            <div className="fsec body">
              <div className="slbl">Тело</div>
              <div className="fbody">
                {body(block.body, block.id, 'body', block, loop?.id)}
                {!loop && seam(marks?.entry[block.id], 'entry', block)}
              </div>
            </div>
            <div className="fsec post">
              <div className="slbl">
                Должно получиться<small>постусловие</small>
              </div>
              {list(
                block.ensures,
                block.id,
                'ensures',
                block,
                `Перетащите сюда «${word('ensures')}»`,
              )}
            </div>
          </>,
        )
      }
      default:
        return shell(
          block,
          'r-cond',
          <>
            <div className="row">
              <span className="kw">{word(block.kind)}</span>
              {field(
                block,
                'formula',
                block.kind === 'requires' ? 'формула, например a ≥ 0' : 'формула',
              )}
            </div>
            {helper(block, 'formula')}
            {failure(block)}
          </>,
        )
    }
  }

  if (!program.items.length)
    return (
      <div className="list" data-owner={ROOT} data-field="items">
        <div className="drop-first">
          <b>Пустая программа</b>
          Перетащите сюда блок «{word('function')}» или нажмите на него в палитре
        </div>
      </div>
    )
  return list(program.items, ROOT, 'items', null, '')
}

function Fragmented({
  before,
  after,
  children,
}: {
  before?: ReactNode
  after?: ReactNode
  children: ReactNode
}) {
  return (
    <>
      {before}
      {children}
      {after}
    </>
  )
}
