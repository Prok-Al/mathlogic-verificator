import { Play } from 'lucide-react'
import type { RunReport, Span, Values } from './api'
import type { Signature } from './language'
import { Issue, Variables } from './Results'

export interface RunState {
  name: string
  inputs: Values
  result?: RunReport
}

interface Props {
  functions: Signature[]
  form: RunState
  change: (form: RunState) => void
  run: (form: RunState) => void
  jump: (span: Span) => void
  back: () => void
  busy: boolean
}

const examples: Record<string, string> = {
  int: '12',
  цел: '12',
  rat: '1/2',
  рац: '1/2',
  poly: '[1, 0, -2]',
  полином: '[1, 0, -2]',
  bool: 'true',
  лог: 'true',
}

export function RunPanel({ functions, form, change, run, jump, back, busy }: Props) {
  const { name, inputs, result } = form
  const selected = functions.find((f) => f.name === name)
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        run(form)
      }}
    >
      {functions.length > 1 && (
        <>
          <label htmlFor="function">Функция</label>
          <select
            id="function"
            value={name}
            onChange={(event) => change({ name: event.target.value, inputs: {} })}
          >
            {functions.map((f) => (
              <option key={f.name}>{f.name}</option>
            ))}
          </select>
        </>
      )}
      {functions.length === 1 && (
        <div className="summary">
          <h2>{name}</h2>
        </div>
      )}
      {!selected && (
        <p className="note">Добавьте объявление функции в редакторе и проверьте программу.</p>
      )}
      {selected?.parameters.map((p) => (
        <label key={p.name}>
          {p.name} · {p.type}
          <input
            required
            autoComplete="off"
            placeholder={examples[p.type]}
            value={Object.hasOwn(inputs, p.name) ? inputs[p.name] : ''}
            onChange={(event) =>
              change({ name, inputs: { ...inputs, [p.name]: event.target.value } })
            }
          />
        </label>
      ))}
      <div className="pair">
        <button className="primary" type="submit" disabled={!selected || busy}>
          <Play />
          {busy ? 'Выполняется…' : 'Запустить'}
        </button>
        <button type="button" onClick={back}>
          К проверке
        </button>
      </div>
      {result && (
        <div aria-live="polite">
          {result.errors.map((error, index) => (
            <Issue issue={error} jump={jump} key={index} />
          ))}
          {result.violation && <Issue issue={result.violation} jump={jump} />}
          {!result.errors.length && (
            <>
              {result.stop_reason && <p className="note">{result.stop_reason}</p>}
              {!result.violation && !result.stop_reason && (
                <h3>{result.quantifier_notice ? 'Запуск завершён' : 'Выполнено'}</h3>
              )}
              {result.quantifier_notice && <p className="note">{result.quantifier_notice}</p>}
              <Variables values={result.outputs} />
              <p className="note">Шагов: {result.steps}</p>
            </>
          )}
        </div>
      )}
    </form>
  )
}
