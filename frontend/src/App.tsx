import { useEffect, useMemo, useRef, useState } from 'react'
import { BookOpen, CheckCheck, Clock3, ListChecks, Play, SquareTerminal } from 'lucide-react'
import {
  api,
  errorMessage,
  type ExampleSummary,
  type Solver,
  type Span,
  type VerificationReport,
} from './api'
import { demos, sampleReport } from './examples'
import { signatures } from './language'
import { Menu } from './Menu'
import { range, type CodeEditor } from './monaco'
import { ProgramEditor } from './ProgramEditor'
import { FunctionResult, Issue } from './Results'
import { RunPanel, type RunState } from './RunPanel'

interface DocumentState {
  file: string
  source: string
}

type Task = 'example' | 'run' | 'verify'

export function App() {
  const [catalog, setCatalog] = useState<ExampleSummary[]>([])
  const [libraryError, setLibraryError] = useState('')
  const [program, setProgram] = useState<DocumentState>(demos[1])
  const [source, setSource] = useState(program.source)
  const [version, setVersion] = useState(0)
  const [solver, setSolver] = useState<Solver>('z3')
  const [report, setReport] = useState<VerificationReport | null>(() => sampleReport(1))
  const [sample, setSample] = useState(true)
  const [form, setForm] = useState<RunState | null>(null)
  const [full, setFull] = useState(false)
  const [busy, setBusy] = useState<Task | null>(null)
  const [error, setError] = useState('')
  const request = useRef<AbortController | null>(null)
  const editor = useRef<CodeEditor | null>(null)
  const panel = useRef<HTMLDivElement>(null)
  const functions = useMemo(() => signatures(source), [source])

  useEffect(() => {
    const controller = new AbortController()
    api
      .examples(controller.signal)
      .then(setCatalog)
      .catch((err) => {
        if (!controller.signal.aborted) setLibraryError(errorMessage(err))
      })
    return () => {
      controller.abort()
      request.current?.abort()
    }
  }, [])

  function cancel() {
    request.current?.abort()
    setBusy(null)
    setError('')
  }

  async function perform<T>(
    task: Task,
    fetchData: (signal: AbortSignal) => Promise<T>,
    apply: (result: T) => void,
  ) {
    cancel()
    const controller = new AbortController()
    request.current = controller
    setBusy(task)
    try {
      const data = await fetchData(controller.signal)
      if (!controller.signal.aborted) apply(data)
    } catch (err) {
      if (!controller.signal.aborted) setError(errorMessage(err))
    } finally {
      if (!controller.signal.aborted) setBusy(null)
    }
  }

  function showPanel() {
    setFull(false)
    requestAnimationFrame(() => {
      if (panel.current) {
        panel.current.scrollTop = 0
        if (window.matchMedia('(max-width:800px)').matches)
          panel.current.closest('section')?.scrollIntoView()
      }
    })
  }

  function loadProgram(next: DocumentState, index?: number) {
    setProgram(next)
    setSource(next.source)
    setVersion((v) => v + 1)
    setForm(null)
    setSample(index !== undefined)
    setReport(index === undefined ? null : sampleReport(index))
    if (index !== undefined) setSolver('z3')
    setFull(false)
  }

  function chooseExample(example: ExampleSummary | number) {
    if (source !== program.source && !window.confirm('Заменить изменённый код выбранным примером?'))
      return
    cancel()
    if (typeof example !== 'number') {
      void perform(
        'example',
        (signal) => api.example(example.id, signal),
        (item) => {
          loadProgram(item)
        },
      )
    } else loadProgram(demos[example], example)
  }

  function clearReport() {
    cancel()
    setSample(false)
    setReport(null)
    setForm(null)
  }

  function verify() {
    cancel()
    setForm(null)
    if (!sample) setReport(null)
    showPanel()
    void perform(
      'verify',
      (signal) => api.verify(source, solver, signal),
      (result) => {
        setSample(false)
        setReport(result)
      },
    )
  }

  function run(next: RunState) {
    setForm(next)
    showPanel()
    void perform(
      'run',
      (signal) => api.run(source, next.name, next.inputs, signal),
      (result) => setForm({ ...next, result }),
    )
  }

  function jump(span: Span) {
    const instance = editor.current
    if (!instance) return
    instance.getDomNode()?.scrollIntoView({ block: 'nearest' })
    instance.setSelection(range(span))
    instance.revealLineInCenterIfOutsideViewport(span.line)
    instance.focus()
  }

  const conditions = report?.functions.flatMap((f) => f.conditions) ?? []
  const failed = conditions.filter((c) => c.status === 'failed')
  const violations = failed.flatMap((c) => (c.explanation ? [c.explanation] : []))
  const runResult = form?.result
  const markers = form
    ? [...(runResult?.errors ?? []), ...(runResult?.violation ? [runResult.violation] : [])]
    : [...(report?.errors ?? []), ...violations]
  const failures = form
    ? markers.flatMap((issue) => (issue.span ? [issue.span] : []))
    : failed.flatMap((c) => [c.span, c.explanation?.span].filter((s): s is Span => !!s))
  const duration = report?.functions.reduce((total, f) => total + f.duration_ms, 0)

  return (
    <div
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          e.preventDefault()
          verify()
        }
        if (e.key === 'Escape' && full) setFull(false)
      }}
    >
      <header>
        <div className="brand">
          <div className="logo" aria-hidden="true">
            ⊢
          </div>
          Верификатор
        </div>
        <div className="rule" />
        <Menu
          plain
          label={
            <>
              <BookOpen />
              Примеры
            </>
          }
        >
          {libraryError && <p className="note">{libraryError}</p>}
          {catalog.map((item) => (
            <button key={item.id} title={item.description} onClick={() => chooseExample(item)}>
              {item.title}
            </button>
          ))}
          {!catalog.length &&
            demos.map((demo, i) => (
              <button key={demo.file} onClick={() => chooseExample(i)}>
                {demo.title}
              </button>
            ))}
        </Menu>
        <div className="space" />
        <span className="solver-label">Решатель</span>
        <Menu label={solver.toUpperCase()}>
          {(['z3', 'dpll'] as const).map((s) => (
            <button
              key={s}
              onClick={() => {
                if (s !== solver) {
                  clearReport()
                  setSolver(s)
                }
              }}
            >
              {s.toUpperCase()}
            </button>
          ))}
        </Menu>
        <div className="rule" />
        <button
          onClick={() => {
            cancel()
            setForm(form ?? { name: functions[0]?.name ?? '', inputs: {} })
            showPanel()
          }}
        >
          <Play />
          Запустить
        </button>
        <button className="primary" onClick={verify} disabled={busy === 'verify'}>
          <CheckCheck />
          {busy === 'verify' ? 'Проверка…' : 'Проверить'}
          <kbd>Ctrl ↵</kbd>
        </button>
      </header>
      <main className={full ? 'only' : ''}>
        <ProgramEditor
          key={version}
          file={program.file}
          source={program.source}
          onReady={(instance) => {
            editor.current = instance
          }}
          onChange={(value) => {
            setSource(value)
            clearReport()
          }}
          full={full}
          toggle={() => setFull(!full)}
          markers={markers}
          failures={failures}
        />
        <section className="output" aria-label="Результаты">
          <div className="bar">
            {form ? <SquareTerminal /> : <ListChecks />}
            <strong>
              {form ? 'Запуск программы' : sample ? 'Пример отчёта' : 'Результаты проверки'}
            </strong>
            <div className="space" />
            {!form && !!report?.functions.length && (
              <span className="time">
                <Clock3 />
                {duration} мс
              </span>
            )}
          </div>
          <div id="results" ref={panel} aria-live="polite">
            {error && (
              <div className="reason" role="alert">
                {error}
              </div>
            )}
            {busy === 'example' && <p>Загружаем пример…</p>}
            {form ? (
              <RunPanel
                functions={functions}
                form={form}
                busy={busy === 'run'}
                jump={jump}
                change={(next) => {
                  cancel()
                  setForm(next)
                }}
                run={run}
                back={() => {
                  cancel()
                  setForm(null)
                }}
              />
            ) : (
              <>
                {!report && !error && (
                  <p className="note">
                    {busy === 'verify'
                      ? 'Проверяем условия корректности…'
                      : 'Нажмите «Проверить», чтобы получить результат.'}
                  </p>
                )}
                {report?.errors.map((issue, index) => (
                  <Issue key={index} issue={issue} jump={jump} />
                ))}
                {report?.functions.map((result) => (
                  <FunctionResult
                    key={result.name}
                    result={result}
                    signature={functions.find((f) => f.name === result.name)}
                    jump={jump}
                    replay={(name, inputs) => run({ name, inputs })}
                  />
                ))}
              </>
            )}
          </div>
        </section>
      </main>
    </div>
  )
}
