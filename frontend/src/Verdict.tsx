import { useState, type ReactNode } from 'react'
import { Check, ChevronRight, Minus, Play } from 'lucide-react'
import type {
  Condition,
  Diagnostic,
  FunctionReport,
  Span,
  Status,
  Values,
  VerificationReport,
} from './api'
import { breakdown, type Item } from './conditions'
import { StatusGlyph } from './icons'
import { VerdictSkeleton } from './Skeleton'
import { display, translate, type Func, type Lang, type Program } from './syntax'
import { blockAt, functions } from './tree'
import {
  conditionName,
  loopLine,
  minus,
  plural,
  statusWord,
  tone,
  values,
  verdictLabel,
} from './wording'

export type Mode = 'z3' | 'dpll' | 'both'
export type Reports = Partial<Record<'z3' | 'dpll', VerificationReport>>

interface Props {
  reports: Reports | null
  mode: Mode
  program: Program | null
  lines: Record<string, number>
  lang: Lang
  stale: boolean
  busy: boolean
  booting: boolean
  error: string
  expected: Status | null
  missing: number
  open: string | null
  hot: string | null
  onOpen: (id: string | null) => void
  onHot: (id: string | null) => void
  onVerify: () => void
  onReplay: (name: string, inputs: Values) => void
  onJump: (span: Span) => void
}

const solverNames = { z3: 'Z3', dpll: 'DPLL' }

function Value({ record }: { record: Values }) {
  return Object.entries(record).map(([name, value], index) => (
    <span key={name}>
      {index > 0 && ', '}
      <span className="val">
        {name} = {minus(value)}
      </span>
    </span>
  ))
}

function parameters(func: Func | null, record: Values | null) {
  const result: Values = {}
  for (const param of func?.params ?? [])
    if (record && Object.hasOwn(record, param.name)) result[param.name] = record[param.name]
  return result
}

function replayInputs(report: FunctionReport, func: Func | null) {
  const failed = report.conditions.find((condition) => condition.status === 'failed')
  if (!failed) return null
  if (failed.explanation) return failed.explanation.inputs
  const inputs = parameters(func, failed.counterexample)
  return Object.keys(inputs).length ? inputs : null
}

function Parts({ items }: { items: Item[] }) {
  return items.map((item, index) =>
    'items' in item ? (
      <li className="qgrp" key={index}>
        <span className="qh">{item.quantifier}:</span>
        <ul>
          <Parts items={item.items} />
        </ul>
      </li>
    ) : (
      <li key={index}>{item.text}</li>
    ),
  )
}

function Counterexample({ condition }: { condition: Condition }) {
  const { explanation, counterexample, counterexample_previews: previews } = condition
  const shown = (record: Values) =>
    Object.entries(record).map(([name, value]) => (
      <span key={name}>
        {name} = {minus(previews && Object.hasOwn(previews, name) ? previews[name] : value)}
      </span>
    ))
  if (explanation)
    return (
      <>
        <h4>Контрпример: входные значения</h4>
        <div className="cex">{shown(explanation.inputs)}</div>
        {Object.keys(explanation.outputs).length > 0 && (
          <>
            <h4>С ними программа вернула</h4>
            <div className="cex">{shown(explanation.outputs)}</div>
          </>
        )}
      </>
    )
  if (!counterexample) return null
  const named = new Set(condition.formula.match(/[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*/g) ?? [])
  const relevant = Object.fromEntries(
    Object.entries(counterexample).filter(([name]) => named.has(name)),
  )
  const meaning = {
    loop_exit:
      'состояние при выходе из цикла. Инвариант верен, условие цикла ложно, а «должно получиться» не выполняется',
    loop_preserve:
      'состояние перед шагом цикла. Инвариант и условие цикла верны, а после шага инвариант нарушается',
    entry: 'значения, при которых условие ложно',
  }[condition.kind]
  return (
    <>
      <h4>Контрпример: {meaning}</h4>
      <div className="cex">{shown(Object.keys(relevant).length ? relevant : counterexample)}</div>
    </>
  )
}

interface ConditionProps {
  condition: Condition
  other?: Condition
  func: Func | null
  lang: Lang
  open: boolean
  hot: boolean
  onToggle: () => void
  onHot: (id: string | null) => void
}

function ConditionItem({
  condition,
  other,
  func,
  lang,
  open,
  hot,
  onToggle,
  onHot,
}: ConditionProps) {
  const [raw, setRaw] = useState(false)
  const [smt, setSmt] = useState(false)
  const [name, note] = conditionName(condition, func)
  const worst =
    other && condition.status === 'proved' && other.status !== 'proved' ? other : condition
  const long = condition.formula === '…'
  const parts = long || !condition.formula ? null : breakdown(translate(condition.formula, lang))
  const state = (item: Condition, solver?: string) => (
    <span className={'st ' + tone(item.status)}>
      {solver && <i>{solver}</i>}
      {statusWord(item)}
    </span>
  )
  const reason = (text: string) => (text === 'timeout' ? 'Истекло время проверки' : text)
  return (
    <li
      className={`cond ${open ? 'open' : ''} ${hot ? 'hl' : ''}`}
      onMouseEnter={() => onHot(condition.id)}
      onMouseLeave={() => onHot(null)}
    >
      <button className="c-row" onClick={onToggle} aria-expanded={open}>
        <span className={'sti ' + tone(worst.status)}>
          <StatusGlyph status={worst.status} />
        </span>
        <span className="nm">
          {name}
          <small>{note}</small>
        </span>
        {other ? (
          <span className="sts">
            {state(condition, 'Z3')}
            {state(other, 'DPLL')}
          </span>
        ) : (
          state(condition)
        )}
        <ChevronRight className="chev" />
      </button>
      {open && (
        <div className="c-body">
          {long && (
            <p className="reason">
              Формула слишком длинная для показа. Решатель получил её целиком.
            </p>
          )}
          {parts && (
            <div className={'vcb' + (parts.scope.length ? ' scoped' : '')}>
              {parts.scope.length > 0 && <p className="quant">{parts.scope.join(', ')}:</p>}
              {parts.given.length > 0 && (
                <>
                  <h4>Дано</h4>
                  <ul>
                    <Parts items={parts.given} />
                  </ul>
                </>
              )}
              <h4>Нужно доказать</h4>
              <ul className="goal">
                <Parts items={parts.goal} />
              </ul>
            </div>
          )}
          <Counterexample condition={condition} />
          {condition.reason && <div className="reason">{reason(condition.reason)}</div>}
          {other?.reason && <div className="reason">DPLL: {reason(other.reason)}</div>}
          <div className="smt-row">
            {parts && (
              <button className="smt-btn" onClick={() => setRaw(!raw)}>
                {raw ? 'Скрыть формулу' : 'Формула целиком'}
              </button>
            )}
            {condition.smtlib && (
              <button className="smt-btn" onClick={() => setSmt(!smt)}>
                {smt ? 'Скрыть SMT-LIB' : 'Показать SMT-LIB'}
              </button>
            )}
          </div>
          {raw && (
            <div className="raw">
              <small>Как её прислал сервер</small>
              {condition.formula}
            </div>
          )}
          {smt && <pre className="smt">{condition.smtlib}</pre>}
        </div>
      )}
    </li>
  )
}

function sentence(
  report: FunctionReport,
  func: Func | null,
  lines: Record<string, number>,
  lang: Lang,
) {
  const count = report.conditions.length
  if (report.status === 'proved')
    return count === 1
      ? 'Единственное условие корректности выполняется при любых входных значениях, которые допускает «дано».'
      : `Все ${count} ${plural(count, 'условие', 'условия', 'условий')} корректности выполняются при любых входных значениях, которые допускает «дано».`
  if (report.status === 'unknown') {
    const reason =
      report.conditions.find((condition) => condition.status === 'unknown')?.reason ?? ''
    if (reason === 'timeout') return 'Решатель не успел ответить за отведённое время.'
    if (/арифметик/.test(reason))
      return `DPLL работает только с логическими формулами, а в условиях есть арифметика. Ответ решателя: «${reason}».`
    return `Решатель не дал ответа: ${reason || 'причина не указана'}.`
  }
  const failed = report.conditions.find((condition) => condition.status === 'failed')
  if (!failed) return 'Одно из условий корректности не выполняется.'
  const { explanation } = failed
  if (explanation) {
    const block = func && blockAt(func, lines, explanation.span?.line)
    const text =
      block && 'formula' in block
        ? block.formula
        : block && 'condition' in block
          ? block.condition
          : ''
    const formula = text ? <code>{display(text, lang)}</code> : null
    const inputs = <Value record={explanation.inputs} />
    if (/инвариант при входе/.test(explanation.message))
      return (
        <>
          При {inputs} программа доходит до цикла, а инвариант {formula} уже неверен.
        </>
      )
    if (/постусловие/.test(explanation.message))
      return (
        <>
          При {inputs} программа возвращает <Value record={explanation.outputs} />, а «должно
          получиться» {formula} неверно.
        </>
      )
    return (
      <>
        При {inputs}: {explanation.message.toLowerCase()} {formula}
      </>
    )
  }
  const model = failed.counterexample ?? {}
  const inputs = parameters(func, model)
  const loop = func && blockAt(func, lines, loopLine(failed))
  const text =
    loop?.kind === 'while'
      ? [loop.condition, ...loop.invariants.map((claim) => claim.formula)].join(' ')
      : ''
  const names = new Set(text.match(/[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*/g) ?? [])
  const state = Object.fromEntries(
    Object.entries(model).filter(
      ([name]) => !Object.hasOwn(inputs, name) && (!text || names.has(name)),
    ),
  )
  if (failed.kind === 'loop_preserve')
    return (
      <>
        Инвариант не сохраняется телом цикла: из состояния <Value record={model} />, которое
        инвариант допускает, одна итерация его нарушает. Запуск с <Value record={inputs} /> покажет,
        встречается ли это на самом деле.
      </>
    )
  if (failed.kind === 'loop_exit')
    return (
      <>
        Из инварианта не следует «должно получиться»: инвариант допускает состояние{' '}
        <Value record={state} /> при <Value record={inputs} />, а результат при нём неверен. Если
        при настоящем запуске такого состояния нет, значит инвариант слишком слабый.
      </>
    )
  return (
    <>
      Условие нарушается при <Value record={model} />.
    </>
  )
}

function Issue({ issue, onJump }: { issue: Diagnostic; onJump: (span: Span) => void }) {
  const { span } = issue
  return (
    <p className="v-sent">
      {span && (
        <button className="line-link" onClick={() => onJump(span)}>
          Строка {span.line}
        </button>
      )}
      {span && ': '}
      {issue.message}
    </p>
  )
}

export function Verdict(props: Props) {
  const { reports, mode, program, lines, lang, stale, busy, error, expected, missing, open, hot } =
    props
  const primary = reports?.[mode === 'dpll' ? 'dpll' : 'z3']
  const second = mode === 'both' ? reports?.dpll : undefined
  let content: ReactNode
  if (error)
    content = (
      <>
        <div className="v-head t-unk">
          <div className="v-label">Нет ответа</div>
        </div>
        <p className="v-sent">{error}</p>
      </>
    )
  else if (missing)
    content = (
      <>
        <div className="v-head t-unk">
          <div className="v-label">Не заполнено</div>
        </div>
        <p className="v-sent">
          {missing}{' '}
          {plural(
            missing,
            'поле осталось пустым',
            'поля остались пустыми',
            'полей остались пустыми',
          )}
          , они отмечены в программе. Заполните их и проверьте снова.
        </p>
      </>
    )
  else if (!primary && busy) content = <VerdictSkeleton late={!props.booting} />
  else if (!primary)
    content = (
      <>
        <div className="v-head t-idle">
          <div className="v-label">Не проверено</div>
          <div className="v-note">Вердикт появится здесь и останется на месте</div>
        </div>
        <p className="idle-p">
          Нажмите «Проверить» или <kbd>Ctrl</kbd>
          <kbd>Enter</kbd>
        </p>
        {expected && (
          <p className="idle-p">
            Для этого примера ожидается: {expected === 'proved' ? 'доказано' : 'ошибка'}
          </p>
        )}
      </>
    )
  else if (primary.errors.length)
    content = (
      <>
        <div className="v-head t-unk">
          <div className="v-label">Ошибка в программе</div>
          <div className="v-note">Сервер не смог разобрать или проверить типы</div>
        </div>
        {primary.errors.map((issue, index) => (
          <Issue key={index} issue={issue} onJump={props.onJump} />
        ))}
      </>
    )
  else if (!primary.functions.length)
    content = (
      <>
        <div className="v-head t-idle">
          <div className="v-label">Нечего проверять</div>
        </div>
        <p className="v-sent">В программе нет ни одной функции.</p>
      </>
    )
  else
    content = primary.functions.map((report) => {
      const func = (program && functions(program).find((item) => item.name === report.name)) ?? null
      const twin = second?.functions.find((item) => item.name === report.name)
      const replay = replayInputs(report, func)
      const same = twin && twin.status === report.status
      return (
        <section className="v-func" key={report.name}>
          {twin ? (
            <>
              <div className="both">
                {(
                  [
                    ['Z3', report],
                    ['DPLL', twin],
                  ] as const
                ).map(([solver, item]) => (
                  <div className={'bcol ' + tone(item.status)} key={solver}>
                    <div className="sv">
                      <span>
                        {primary.functions.length > 1 && report.name + ' · '}
                        {solver}
                      </span>
                      <span>{item.duration_ms} мс</span>
                    </div>
                    <div className="bl">{verdictLabel(item)}</div>
                  </div>
                ))}
              </div>
              <div className={'agree ' + (same ? 't-ok' : 't-unk')}>
                {same ? <Check /> : <Minus />}
                <div>
                  {same ? 'Совпадают' : 'Расходятся'}
                  <small>
                    {same
                      ? `Z3 и DPLL дают один вердикт: ${verdictLabel(report).toLowerCase()}` +
                        (report.status === 'failed'
                          ? '. Контрпримеры могут быть разными, верен каждый'
                          : '')
                      : `Z3: ${verdictLabel(report).toLowerCase()}, DPLL: ${verdictLabel(twin).toLowerCase()}` +
                        (twin.status === 'unknown'
                          ? '. DPLL не работает с арифметикой, для этой программы так и должно быть'
                          : '')}
                  </small>
                </div>
              </div>
            </>
          ) : (
            <div className={'v-head ' + tone(report.status)}>
              <div className="v-label">{verdictLabel(report)}</div>
              <div className="v-meta">
                {report.name} · {solverNames[mode === 'dpll' ? 'dpll' : 'z3']} ·{' '}
                {report.duration_ms} мс
              </div>
            </div>
          )}
          <p className="v-sent">{sentence(report, func, lines, lang)}</p>
          {twin && (!same || report.status === 'failed') && (
            <p className="v-sub">
              <b>DPLL:</b> {sentence(twin, func, lines, lang)}
            </p>
          )}
          {replay && (
            <button className="replay" onClick={() => props.onReplay(report.name, replay)}>
              <Play />
              Запустить с {values(replay)}
            </button>
          )}
          <div className="v-sec">
            <span>Условия корректности</span>
            <span className="n">{report.conditions.length}</span>
          </div>
          <ol className="conds">
            {report.conditions.map((condition, index) => (
              <ConditionItem
                key={condition.id}
                condition={condition}
                other={twin?.conditions[index]}
                func={func}
                lang={lang}
                open={open === condition.id}
                hot={hot === condition.id}
                onToggle={() => props.onOpen(open === condition.id ? null : condition.id)}
                onHot={props.onHot}
              />
            ))}
          </ol>
        </section>
      )
    })
  return (
    <aside
      className={
        'col verdict' + (stale && primary ? ' stale' : '') + (busy && primary ? ' checking' : '')
      }
      aria-live="polite"
      aria-busy={busy}
    >
      {stale && primary && (
        <div className="v-banner">
          <span>Программа изменена после проверки. Вердикт относится к прежней версии.</span>
          <button onClick={props.onVerify}>Проверить заново</button>
        </div>
      )}
      <div className="v-body">{content}</div>
    </aside>
  )
}
