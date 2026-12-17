import { ChevronDown, CircleCheck, CircleHelp, CircleX, Play, TriangleAlert } from 'lucide-react'
import type { Condition, Diagnostic, FunctionReport, Span, Status, Values } from './api'
import type { Signature } from './language'

const states = {
  proved: { icon: CircleCheck, label: 'Доказано' },
  failed: { icon: CircleX, label: 'Опровергнуто' },
  unknown: { icon: CircleHelp, label: 'Неизвестно' },
}
const titles = {
  entry: 'Вход в функцию',
  loop_preserve: 'Сохранение инварианта',
  loop_exit: 'Выход из цикла',
}

type Jump = (span: Span) => void
type Replay = (name: string, inputs: Values) => void

export function Issue({ issue, jump }: { issue: Diagnostic; jump: Jump }) {
  const { span, message } = issue
  return (
    <div className="reason">
      <TriangleAlert />
      <div>
        {message}{' '}
        {span && (
          <button type="button" className="link" onClick={() => jump(span)}>
            Строка {span.line}
          </button>
        )}
      </div>
    </div>
  )
}

export function Variables({ values, previews }: { values: Values; previews?: Values }) {
  return (
    <div className="tags">
      {Object.entries(values).map(([name, value]) => (
        <span className="val" key={name}>
          {name} = <em>{previews && Object.hasOwn(previews, name) ? previews[name] : value}</em>
        </span>
      ))}
    </div>
  )
}

function StateIcon({ status, label = states[status].label }: { status: Status; label?: string }) {
  const { icon: Icon } = states[status]
  return (
    <span className={'state ' + status} title={label} aria-label={label}>
      <Icon />
    </span>
  )
}

interface ResultProps {
  result: FunctionReport
  signature?: Signature
  jump: Jump
  replay: Replay
}

function Counterexample({
  condition,
  signature,
  replay,
  jump,
}: Omit<ResultProps, 'result'> & { condition: Condition }) {
  const { counterexample, explanation, kind } = condition
  if (!counterexample) return null
  const model = explanation?.inputs ?? counterexample
  const canRun =
    kind === 'entry' && signature && signature.parameters.every((p) => Object.hasOwn(model, p.name))
  const inputs = canRun
    ? Object.fromEntries(signature.parameters.map((p) => [p.name, model[p.name]]))
    : null
  const otherValues = Object.fromEntries(
    Object.entries(counterexample).filter(([name]) => !inputs || !Object.hasOwn(inputs, name)),
  )
  return (
    <>
      <h3>Контрпример</h3>
      {kind !== 'entry' && (
        <p className="note">
          Это состояние допускает инвариант, но оно может быть недостижимо при запуске.
          Проверьте инвариант и тело цикла.
        </p>
      )}
      <Variables values={inputs ?? counterexample} previews={condition.counterexample_previews} />
      {inputs && Object.keys(otherValues).length > 0 && (
        <details className="additional">
          <summary className="mini">
            Остальные переменные <ChevronDown />
          </summary>
          <Variables values={otherValues} previews={condition.counterexample_previews} />
        </details>
      )}
      {explanation && <Issue issue={explanation} jump={jump} />}
      {inputs && signature && (
        <button className="replay" onClick={() => replay(signature.name, inputs)}>
          <Play />
          Запустить с этими значениями
        </button>
      )}
    </>
  )
}

export function FunctionResult({ result, signature, jump, replay }: ResultProps) {
  const { status, conditions, name } = result
  const loopFailure =
    status === 'failed' && !conditions.some((c) => c.kind === 'entry' && c.status === 'failed')
  const label = loopFailure ? 'Не доказано' : states[status].label
  const expanded = conditions.find((c) => c.status === status)
  return (
    <article>
      <div className="summary">
        <h2>{name}</h2>
        <span className={'status ' + status}>
          <StateIcon status={status} label={label} />
          {label}
        </span>
      </div>
      <div className="heading">
        Условия корректности
        <div className="space" />
        <small>Всего: {conditions.length}</small>
      </div>
      {conditions.map((c) => (
        <details key={c.id} open={c === expanded}>
          <summary className="row">
            <StateIcon status={c.status} />
            {titles[c.kind]}
            <div className="space" />
            {c.span && <small>стр. {c.span.line}</small>}
            <ChevronDown />
          </summary>
          <div className="detail">
            <p className="description">
              {c.description}{' '}
              {c.span && (
                <button className="link" onClick={() => c.span && jump(c.span)}>
                  Строка {c.span.line}
                </button>
              )}
            </p>
            {c.reason && (
              <p className="note">{c.reason === 'timeout' ? 'Истекло время проверки' : c.reason}</p>
            )}
            {c.formula === '…' && (
              <p className="note">
                Формула слишком длинная для показа. Решатель получил её целиком.
              </p>
            )}
            {c.formula && c.formula !== '…' && (
              <details open>
                <summary className="mini">
                  Формула <ChevronDown />
                </summary>
                <div className="formula">{c.formula}</div>
              </details>
            )}
            {c.smtlib && (
              <details>
                <summary className="mini">
                  SMT-LIB <ChevronDown />
                </summary>
                <pre>{c.smtlib}</pre>
              </details>
            )}
            <Counterexample condition={c} signature={signature} jump={jump} replay={replay} />
          </div>
        </details>
      ))}
    </article>
  )
}
