import { Check, LoaderCircle, Play, X } from 'lucide-react'
import type { RunReport, Values } from './api'
import type { Signature } from './language'
import { minus, plural, values } from './wording'

export interface RunState {
  name: string
  inputs: Values
  result: RunReport | null
  note: string
}

interface Props {
  functions: Signature[]
  state: RunState
  busy: boolean
  error: string
  onChange: (state: RunState) => void
  onRun: () => void
}

const samples: Record<string, string> = {
  int: '12',
  цел: '12',
  rat: '1/2',
  рац: '1/2',
  poly: '[1, 0, -2]',
  полином: '[1, 0, -2]',
  bool: 'true',
  лог: 'true',
}

function Result({ result, note }: { result: RunReport; note: string }) {
  const steps = `${result.steps} ${plural(result.steps, 'шаг', 'шага', 'шагов')}`
  const outputs = values(result.outputs)
  const notes = [note, result.quantifier_notice].filter(Boolean)
  const tail = notes.map((text) => (
    <span className="note" key={text}>
      {text}
    </span>
  ))
  if (result.errors.length)
    return (
      <div className="runres bad">
        <X />
        {result.errors
          .map((issue) => issue.message + (issue.span ? ` (строка ${issue.span.line})` : ''))
          .join('; ')}
      </div>
    )
  if (result.violation)
    return (
      <div className="runres bad">
        <X />
        <b>Остановлено:</b> {result.violation.message.toLowerCase()}
        {result.violation.span && ` (строка ${result.violation.span.line})`}
        {outputs && <span className="out">{outputs}</span>}
        <span className="meta">{steps}</span>
        {tail}
      </div>
    )
  if (result.stop_reason)
    return (
      <div className="runres bad">
        <X />
        {result.stop_reason}
        <span className="meta">{steps}</span>
        {tail}
      </div>
    )
  return (
    <div className="runres ok">
      <Check />
      <span className="out">{outputs}</span>
      <span className="meta">без нарушений · {steps}</span>
      {tail}
    </div>
  )
}

export function RunBar({ functions, state, busy, error, onChange, onRun }: Props) {
  const selected = functions.find((item) => item.name === state.name) ?? functions[0]
  if (!selected)
    return (
      <div className="runbar">
        <span className="recs">Запуск появится, когда в программе будет функция</span>
      </div>
    )
  return (
    <form
      className="runbar"
      onSubmit={(event) => {
        event.preventDefault()
        onRun()
      }}
    >
      <div className="call">
        {functions.length > 1 ? (
          <select
            className="sel-t fn"
            aria-label="Функция"
            value={selected.name}
            onChange={(event) =>
              onChange({ name: event.target.value, inputs: {}, result: null, note: '' })
            }
          >
            {functions.map((item) => (
              <option key={item.name}>{item.name}</option>
            ))}
          </select>
        ) : (
          <span className="fn">{selected.name}</span>
        )}
        <span>(</span>
        {selected.parameters.map((param, index) => (
          <span className="arg" key={param.name}>
            {index > 0 && <span>,</span>}
            <label>
              <span>{param.name}</span>
              <input
                required
                autoComplete="off"
                data-in={param.name}
                placeholder={samples[param.type]}
                size={Math.max(4, (state.inputs[param.name] ?? '').length + 1)}
                value={minus(state.inputs[param.name] ?? '')}
                onChange={(event) =>
                  onChange({
                    ...state,
                    name: selected.name,
                    inputs: {
                      ...state.inputs,
                      [param.name]: event.target.value.replace(/−/g, '-'),
                    },
                    result: null,
                    note: '',
                  })
                }
              />
            </label>
          </span>
        ))}
        <span>)</span>
      </div>
      <button className="runbtn" type="submit" disabled={busy} aria-busy={busy}>
        {busy ? <LoaderCircle className="spin" /> : <Play />}
        Запустить
      </button>
      {busy && (
        <div className="runres" role="status" aria-label="Выполняется">
          <span className="sk" />
        </div>
      )}
      {error && <div className="runres bad">{error}</div>}
      {!error && state.result && <Result result={state.result} note={state.note} />}
    </form>
  )
}
