import { Suspense, lazy, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react'
import { BookOpen, ChevronDown, CornerDownLeft, Plus } from 'lucide-react'
import {
  api,
  errorMessage,
  type Diagnostic,
  type ExampleSummary,
  type Solver,
  type Span,
  type Values,
} from './api'
import { Blocks, type Marks } from './Blocks'
import { familyOf, variantLabel } from './catalogue'
import { useBlockDrag } from './drag'
import { Examples } from './Examples'
import { Turnstile } from './icons'
import { signatures } from './language'
import { Palette, blockLabel } from './Palette'
import { RunBar, type RunState } from './RunBar'
import { CodeSkeleton, HeadSkeleton, ProgramSkeleton, RunSkeleton } from './Skeleton'
import { ParseFailure, keyword, parse, print, type Kind, type Lang, type Program } from './syntax'
import {
  blockAt,
  emptySlots,
  functionOf,
  functions,
  insert,
  landing,
  legal,
  linesIn,
  make,
  move,
  remove,
  type Place,
} from './tree'
import { Verdict, type Mode, type Reports } from './Verdict'
import { loopLine, tone, verdictLabel } from './wording'

type View = 'blocks' | 'text'
type Task = 'example' | 'verify' | 'run'

interface Doc {
  program: Program
  text: string | null
  failure: { message: string; line: number } | null
}

interface Checked {
  reports: Reports
  source: string
  lines: Record<string, number>
  program: Program | null
}

const empty: Doc = { program: { items: [], lang: 'ru' }, text: null, failure: null }
const idle: RunState = { name: '', inputs: {}, result: null, note: '' }
const phone = () => window.matchMedia('(max-width: 900px)').matches
const loadEditor = () => import('./TextEditor').then((module) => ({ default: module.TextEditor }))
const TextEditor = lazy(loadEditor)

function marksOf(
  program: Program,
  reports: Reports,
  mode: Mode,
  lines: Record<string, number>,
): Marks {
  const marks: Marks = { entry: {}, step: {}, exit: {}, failed: {} }
  const solvers: Solver[] = mode === 'both' ? ['z3', 'dpll'] : [mode]
  for (const func of functions(program))
    for (const solver of solvers) {
      const report = reports[solver]?.functions.find((item) => item.name === func.name)
      for (const condition of report?.conditions ?? []) {
        const mark = { solver: solver.toUpperCase(), condition }
        if (condition.kind === 'entry') (marks.entry[func.id] ??= []).push(mark)
        else {
          const loop = blockAt(func, lines, loopLine(condition))
          if (loop)
            ((condition.kind === 'loop_preserve' ? marks.step : marks.exit)[loop.id] ??= []).push(
              mark,
            )
        }
        const culprit =
          condition.status === 'failed'
            ? blockAt(func, lines, condition.explanation?.span?.line)
            : null
        if (culprit) marks.failed[culprit.id] ??= condition
      }
    }
  return marks
}

export function App() {
  const [examples, setExamples] = useState<ExampleSummary[]>([])
  const [ready, setReady] = useState(false)
  const [libraryError, setLibraryError] = useState('')
  const [exampleId, setExampleId] = useState<string | null>(null)
  const [doc, setDoc] = useState<Doc>(empty)
  const [lang, setLang] = useState<Lang>('ru')
  const [view, setView] = useState<View>('blocks')
  const [mode, setMode] = useState<Mode>('z3')
  const [checked, setChecked] = useState<Checked | null>(null)
  const [stale, setStale] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [missing, setMissing] = useState(0)
  const [busy, setBusy] = useState<Task | null>(null)
  const [error, setError] = useState('')
  const [runError, setRunError] = useState('')
  const [run, setRun] = useState<RunState>(idle)
  const [selected, setSelected] = useState<string | null>(null)
  const [target, setTarget] = useState<Place | null>(null)
  const [open, setOpen] = useState<string | null>(null)
  const [hot, setHot] = useState<string | null>(null)
  const [flash, setFlash] = useState<string | null>(null)
  const [drawer, setDrawer] = useState(false)
  const [sheet, setSheet] = useState(false)
  const [toast, setToast] = useState('')
  const [revision, setRevision] = useState(0)
  const request = useRef<AbortController | null>(null)
  const jump = useRef<((span: Span) => void) | null>(null)
  const canvas = useRef<HTMLDivElement>(null)
  const palette = useRef<HTMLElement>(null)
  const toastTimer = useRef(0)
  const keys = useRef<(event: KeyboardEvent) => void>(() => {})

  const printed = useMemo(() => print(doc.program, lang), [doc.program, lang])
  const source = doc.text ?? printed.text
  const lines = useMemo(
    () => (doc.text === null ? printed.lines : linesIn(doc.program, doc.text)),
    [doc, printed],
  )
  const callable = useMemo(() => signatures(source), [source])
  const complete =
    checked &&
    (mode === 'both' ? checked.reports.z3 && checked.reports.dpll : checked.reports[mode])
  const reports = complete ? checked.reports : null
  const primary = reports?.[mode === 'dpll' ? 'dpll' : 'z3']
  const fresh = reports && !stale
  const marks = useMemo(
    () =>
      reports && checked && !doc.failure
        ? marksOf(doc.program, reports, mode, checked.lines)
        : null,
    [reports, checked, doc, mode],
  )
  const example = examples.find((item) => item.id === exampleId)
  const family = exampleId ? familyOf(examples, exampleId) : null

  function notify(text: string) {
    setToast(text)
    window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast(''), 2600)
  }

  async function perform<T>(
    task: Task,
    fetchData: (signal: AbortSignal) => Promise<T>,
    apply: (result: T) => void,
    fail: (message: string) => void,
  ) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setBusy(task)
    try {
      const data = await fetchData(controller.signal)
      if (!controller.signal.aborted) apply(data)
    } catch (err) {
      if (!controller.signal.aborted) fail(errorMessage(err))
    } finally {
      if (!controller.signal.aborted) setBusy(null)
    }
  }

  function reset() {
    setChecked(null)
    setStale(false)
    setDirty(false)
    setMissing(0)
    setError('')
    setRunError('')
    setRun(idle)
    setSelected(null)
    setTarget(null)
    setOpen(null)
    setRevision((current) => current + 1)
  }

  function check(text: string, program: Program | null, follow = true) {
    const names: Solver[] = mode === 'both' ? ['z3', 'dpll'] : [mode]
    setMissing(0)
    setError('')
    void perform(
      'verify',
      (signal) => Promise.all(names.map((name) => api.verify(text, name, signal))),
      (results) => {
        const next: Reports = {}
        names.forEach((name, index) => (next[name] = results[index]))
        setChecked({
          reports: next,
          source: text,
          lines: program ? linesIn(program, text) : {},
          program,
        })
        setStale(false)
        const doubtful = results[0].functions
          .flatMap((item) => item.conditions)
          .find((condition) => condition.status !== 'proved')
        setOpen(doubtful?.id ?? null)
        if (follow && phone())
          document.querySelector('.verdict')?.scrollIntoView({ behavior: 'smooth' })
      },
      (message) => {
        setChecked(null)
        setError(message)
      },
    )
  }

  function verify() {
    if (busy === 'verify') return
    if (view === 'blocks') {
      if (!functions(doc.program).length)
        return notify(`Сначала поставьте блок «${keyword('function', lang)}»`)
      const count = emptySlots(doc.program)
      if (count) {
        setChecked(null)
        setMissing(count)
        return
      }
    }
    check(source, doc.failure ? null : doc.program)
  }

  function openExample(id: string, andVerify = false) {
    if (dirty && !window.confirm('Заменить изменённую программу выбранным примером?')) return
    setDrawer(false)
    void perform(
      'example',
      (signal) => api.example(id, signal),
      (item) => {
        reset()
        setReady(true)
        setExampleId(id)
        try {
          const program = parse(item.source)
          setDoc({ program, text: item.source, failure: null })
          setLang(program.lang)
          if (andVerify) check(item.source, program, false)
        } catch (err) {
          if (!(err instanceof ParseFailure)) throw err
          setDoc({ ...empty, text: item.source, failure: { message: err.message, line: err.line } })
          setView('text')
        }
      },
      (message) => {
        setLibraryError(message)
        setReady(true)
      },
    )
  }

  function openEmpty() {
    if (dirty && !window.confirm('Заменить изменённую программу пустой?')) return
    request.current?.abort()
    setBusy(null)
    setDrawer(false)
    reset()
    setExampleId(null)
    setDoc(empty)
    setLang('ru')
    setView('blocks')
  }

  function touched() {
    setDirty(true)
    setMissing(0)
    setRunError('')
    setRun((current) => ({ ...current, result: null, note: '' }))
    if (checked) setStale(true)
  }

  function editBlocks(program: Program) {
    setDoc({ program, text: null, failure: null })
    touched()
  }

  function editText(text: string) {
    try {
      const program = parse(text)
      setDoc({ program, text, failure: null })
      setLang(program.lang)
    } catch (err) {
      if (!(err instanceof ParseFailure)) throw err
      const failure = { message: err.message, line: err.line }
      setDoc((current) => ({ ...current, text, failure }))
    }
    touched()
  }

  function translate(next: Lang) {
    if (next === lang) return
    if (doc.failure) return notify('Сначала исправьте ошибку в тексте')
    setLang(next)
    setDoc((current) => ({ ...current, text: null }))
    setRevision((current) => current + 1)
    notify(next === 'ru' ? 'Программа переведена на русский' : 'Программа переведена на английский')
  }

  function place(kind: Kind, at: Place, index: number) {
    const block = make(kind, functionOf(doc.program, at.owner) ?? functions(doc.program)[0] ?? null)
    editBlocks(insert(doc.program, block, at, index))
    setSelected(block.id)
    setTarget(null)
    return block.id
  }

  function pick(kind: Kind) {
    if (view !== 'blocks') return
    const at = landing(doc.program, kind, selected, target)
    if (!at) {
      const loop = `цикл «${keyword('while', lang)}»`
      const reasons: Partial<Record<Kind, string>> = {
        invariant: `Инвариант ставится только в ${loop}. Сначала добавьте цикл`,
        variant: `Вариант ставится в ${loop}, один на цикл`,
      }
      return notify(reasons[kind] ?? `Сначала поставьте блок «${keyword('function', lang)}»`)
    }
    const id = place(kind, at, at.index)
    if (phone()) notify('Добавлено: ' + blockLabel(kind, lang))
    else
      requestAnimationFrame(() => {
        const block = canvas.current?.querySelector<HTMLElement>(`[data-id="${id}"]`)
        block?.scrollIntoView({ block: 'nearest' })
        block?.querySelector<HTMLElement>('.slot')?.focus()
      })
  }

  useBlockDrag({
    canvas,
    palette,
    legal: (kind, at, moving) => legal(doc.program, kind, at, moving),
    onPick: pick,
    onInsert: place,
    onMove: (id, at, index) => {
      editBlocks(move(doc.program, id, at, index))
      setSelected(id)
    },
    onRemove: (id) => {
      editBlocks(remove(doc.program, id))
      setSelected(null)
      notify('Блок убран')
    },
    onRefuse: (kind) => {
      if (kind === 'invariant' || kind === 'variant')
        notify(`Инвариант ставится только в цикл «${keyword('while', lang)}»`)
      else if (kind === 'requires' || kind === 'ensures')
        notify(
          `Это условие ставится в «${kind === 'requires' ? 'дано' : 'должно получиться'}» функции`,
        )
    },
  })

  function reveal(span: Span | null | undefined) {
    if (!span) return
    if (view === 'text') {
      jump.current?.(span)
      return
    }
    const block = functions(doc.program)
      .map((func) => blockAt(func, lines, span.line))
      .find(Boolean)
    if (!block) return
    setFlash(block.id)
    canvas.current
      ?.querySelector(`[data-id="${block.id}"]`)
      ?.scrollIntoView({ block: 'center', behavior: 'smooth' })
    window.setTimeout(() => setFlash(null), 1000)
  }

  function execute(name: string, inputs: Values, replayed: boolean) {
    const next = { name, inputs, result: null, note: '' }
    setRun(next)
    setRunError('')
    void perform(
      'run',
      (signal) => api.run(source, name, inputs, signal),
      (result) => {
        const failed =
          fresh &&
          primary?.functions
            .find((item) => item.name === name)
            ?.conditions.find((c) => c.status === 'failed')
        const note =
          !replayed || !failed || failed.explanation
            ? ''
            : result.violation
              ? 'Запуск подтвердил: программа действительно нарушает условие.'
              : 'При этом запуске нарушений нет: состояние из контрпримера не встретилось. Скорее всего, слишком слаб инвариант, а не неверна программа.'
        setRun({ ...next, result, note })
        reveal(result.violation?.span)
      },
      setRunError,
    )
    if (phone())
      document.querySelector('.runbar')?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }

  function clickCanvas(event: MouseEvent) {
    const hit = event.target as HTMLElement
    if (view !== 'blocks' || hit.closest('.slot, select, button, .helper, .seam, .empty-hint'))
      return
    const block = hit.closest<HTMLElement>('.blk')
    setSelected(block?.dataset.id ?? null)
    if (block) setTarget(null)
  }

  keys.current = (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault()
      verify()
      return
    }
    if (event.key === 'Escape') {
      setDrawer(false)
      setSheet(false)
    }
    const field = (event.target as HTMLElement).closest?.(
      '.slot, input, textarea, select, .monaco-editor',
    )
    if (
      !field &&
      selected &&
      view === 'blocks' &&
      (event.key === 'Delete' || event.key === 'Backspace')
    ) {
      event.preventDefault()
      editBlocks(remove(doc.program, selected))
      setSelected(null)
    }
  }

  useEffect(() => {
    const listener = (event: KeyboardEvent) => keys.current(event)
    window.addEventListener('keydown', listener)
    const controller = new AbortController()
    api
      .examples(controller.signal)
      .then((list) => {
        setExamples(list)
        const first = list.find((item) => item.id === 'gcd') ?? list[0]
        if (first) openExample(first.id, true)
        else setReady(true)
      })
      .catch((err) => {
        if (controller.signal.aborted) return
        setLibraryError(errorMessage(err))
        setReady(true)
      })
    const warm = window.setTimeout(() => void loadEditor(), 1500)
    return () => {
      window.clearTimeout(warm)
      window.removeEventListener('keydown', listener)
      controller.abort()
      request.current?.abort()
    }
  }, [])

  const failed = fresh
    ? (primary?.functions ?? [])
        .flatMap((item) => item.conditions)
        .filter((c) => c.status === 'failed')
    : []
  const markers: Diagnostic[] = run.result
    ? [...run.result.errors, ...(run.result.violation ? [run.result.violation] : [])]
    : fresh
      ? [
          ...(primary?.errors ?? []),
          ...failed.flatMap((c) => (c.explanation ? [c.explanation] : [])),
        ]
      : []
  const failures = run.result
    ? markers.flatMap((issue) => (issue.span ? [issue.span] : []))
    : failed.flatMap((c) => [c.span, c.explanation?.span].filter((span): span is Span => !!span))
  const worst =
    primary?.functions.find((item) => item.status === 'failed') ??
    primary?.functions.find((item) => item.status === 'unknown') ??
    primary?.functions[0]
  const stripLabel = primary?.errors.length
    ? 'Ошибка в программе'
    : worst
      ? verdictLabel(worst)
      : 'Не проверено'
  const stripTone = primary?.errors.length ? 't-unk' : worst ? tone(worst.status) : 't-idle'
  const segment = <T extends string>(
    label: string,
    current: T,
    options: [T, string][],
    choose: (value: T) => void,
    off?: T,
  ) => (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([value, text]) => (
        <button
          key={value}
          aria-pressed={current === value}
          disabled={value === off}
          onClick={() => choose(value)}
        >
          {text}
        </button>
      ))}
    </div>
  )

  return (
    <>
      <header className="top">
        <div className="brand">
          <Turnstile />
          <span className="bt">Верификатор</span>
        </div>
        <button className="ex-btn" onClick={() => setDrawer(true)}>
          <BookOpen />
          <span>
            {!ready ? (
              <i className="sk" style={{ width: 96, height: 12 }} />
            ) : example && family ? (
              `${family.title} · ${variantLabel(example)}`
            ) : (
              'Новая программа'
            )}
          </span>
          <ChevronDown />
        </button>
        <span className="spacer" />
        <div className="tools">
          {segment(
            'Вид',
            view,
            [
              ['blocks', 'Блоки'],
              ['text', 'Текст'],
            ],
            setView,
            doc.failure ? 'blocks' : undefined,
          )}
          {segment(
            'Язык программы',
            lang,
            [
              ['ru', 'РУС'],
              ['en', 'ENG'],
            ],
            translate,
          )}
          <span className="seg-lbl">Решатель</span>
          {segment(
            'Решатель',
            mode,
            [
              ['z3', 'Z3'],
              ['dpll', 'DPLL'],
              ['both', 'Оба'],
            ],
            setMode,
          )}
        </div>
        <button className={'go' + (busy === 'verify' ? ' busy' : '')} onClick={verify}>
          <span className="swap">
            <span aria-hidden={busy === 'verify'}>Проверить</span>
            <span aria-hidden={busy !== 'verify'}>Проверяю…</span>
          </span>
          <span className="keys">
            <kbd>Ctrl</kbd>
            <kbd>
              <CornerDownLeft />
            </kbd>
          </span>
        </button>
      </header>
      <div
        className={`strip ${stripTone}${stale ? ' stale' : ''}`}
        onClick={() => document.querySelector('.verdict')?.scrollIntoView({ behavior: 'smooth' })}
      >
        <span>
          {stripLabel}
          {stale && primary ? ' · устарел' : ''}
        </span>
        <small>{mode === 'both' ? 'Z3 и DPLL' : mode.toUpperCase()}</small>
        <ChevronDown />
      </div>
      <div className="work">
        <aside
          className={'col palette' + (view === 'text' ? ' off' : '')}
          ref={palette}
          aria-label="Палитра блоков"
        >
          <Palette lang={lang} />
          <p className="pal-note">
            {view === 'text'
              ? 'Палитра работает в виде «Блоки»'
              : 'Перетащите блок в программу или нажмите на него, и он встанет после выделенного. Блок встаёт только туда, где его допускает язык.'}
          </p>
        </aside>
        <main className="col prog">
          <div className="prog-head">
            {!ready && <HeadSkeleton />}
            {ready && <h2>{family?.title ?? 'Новая программа'}</h2>}
            {family && family.variants.length > 1 && (
              <div className="tabs" role="group" aria-label="Варианты">
                {family.variants.map((item) => (
                  <button
                    className="tab"
                    key={item.id}
                    aria-pressed={item.id === exampleId}
                    onClick={() => item.id !== exampleId && openExample(item.id)}
                  >
                    {variantLabel(item)}
                  </button>
                ))}
              </div>
            )}
            {ready && (
              <span className="exp">
                {example
                  ? `${example.title} · ожидается: ${example.expected === 'proved' ? 'доказано' : 'ошибка'}`
                  : libraryError && !examples.length
                    ? 'Примеры не загрузились: ' + libraryError
                    : 'Собирается из блоков палитры'}
              </span>
            )}
          </div>
          <div
            className={`canvas ${view}${stale ? ' stale-marks' : ''}`}
            ref={canvas}
            onClick={clickCanvas}
          >
            {!ready ? (
              <ProgramSkeleton />
            ) : view === 'blocks' ? (
              <Blocks
                program={doc.program}
                lang={lang}
                marks={marks}
                selected={selected}
                target={target}
                flash={flash}
                hot={hot}
                showEmpty={missing > 0}
                checking={busy === 'verify'}
                onChange={editBlocks}
                onSelect={setSelected}
                onTarget={(next) => {
                  setTarget(next)
                  setSelected(null)
                  notify('Следующий блок встанет сюда')
                }}
                onCondition={setOpen}
                onHot={setHot}
              />
            ) : (
              <>
                <Suspense fallback={<CodeSkeleton source={source} />}>
                  <TextEditor
                    key={revision}
                    source={source}
                    onChange={editText}
                    onReady={(reveal) => {
                      jump.current = reveal
                    }}
                    markers={markers}
                    failures={failures}
                  />
                </Suspense>
                {doc.failure && (
                  <div className="parse-err">
                    <b>Строка {doc.failure.line}:</b> {doc.failure.message}. Пока текст не
                    разбирается на блоки, вид «Блоки» недоступен. Проверка и запуск работают.
                  </div>
                )}
              </>
            )}
          </div>
          {!ready && <RunSkeleton />}
          {ready && (
            <RunBar
              functions={callable}
              state={run}
              busy={busy === 'run'}
              error={runError}
              onChange={setRun}
              onRun={() => {
                const chosen = callable.find((item) => item.name === run.name) ?? callable[0]
                if (chosen) execute(chosen.name, run.inputs, false)
              }}
            />
          )}
        </main>
        <Verdict
          reports={reports}
          mode={mode}
          program={checked?.program ?? null}
          lines={checked?.lines ?? {}}
          lang={lang}
          stale={stale}
          busy={busy === 'verify' || !ready}
          booting={!ready}
          error={error}
          expected={example?.expected ?? null}
          missing={missing}
          open={open}
          hot={hot}
          onOpen={setOpen}
          onHot={setHot}
          onVerify={verify}
          onReplay={(name, inputs) => execute(name, inputs, true)}
          onJump={reveal}
        />
      </div>
      {view === 'blocks' && (
        <button className="fab" aria-label="Добавить блок" onClick={() => setSheet(true)}>
          <Plus />
        </button>
      )}
      <Examples
        examples={examples}
        current={exampleId}
        error={libraryError}
        open={drawer}
        onClose={() => setDrawer(false)}
        onLoad={openExample}
        onEmpty={openEmpty}
      />
      <div className={'scrim' + (sheet ? ' open' : '')} onClick={() => setSheet(false)} />
      <div className={'sheet' + (sheet ? ' open' : '')}>
        <div className="grab" />
        <div className="pal-cols">
          <Palette
            lang={lang}
            onPick={(kind) => {
              setSheet(false)
              pick(kind)
            }}
          />
        </div>
        <p className="pal-note">Нажмите на блок, и он встанет после выделенного</p>
      </div>
      <div className={'toast' + (toast ? ' on' : '')} role="status">
        {toast}
      </div>
    </>
  )
}
