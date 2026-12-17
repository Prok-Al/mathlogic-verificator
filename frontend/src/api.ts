export type Solver = 'z3' | 'dpll'
export type Status = 'proved' | 'failed' | 'unknown'
export type Values = Record<string, string>

export interface Span {
  line: number
  column: number
  end_line: number
  end_column: number
}

export interface Diagnostic {
  message: string
  span: Span | null
}

interface Explanation extends Diagnostic {
  inputs: Values
  outputs: Values
}

export interface Condition {
  id: string
  kind: 'entry' | 'loop_preserve' | 'loop_exit'
  description: string
  span: Span | null
  status: Status
  formula: string
  smtlib: string | null
  counterexample: Values | null
  counterexample_previews: Values
  explanation: Explanation | null
  reason: string | null
}

export interface FunctionReport {
  name: string
  status: Status
  conditions: Condition[]
  duration_ms: number
}

export interface VerificationReport {
  solver: string
  errors: Diagnostic[]
  functions: FunctionReport[]
}

export interface RunReport {
  function: string
  stop_reason: string | null
  quantifier_notice: string | null
  outputs: Values
  steps: number
  errors: Diagnostic[]
  violation:
    | (Diagnostic & {
        kind: 'requires' | 'ensures' | 'assert' | 'invariant_entry' | 'invariant_preserve'
      })
    | null
}

export interface ExampleSummary {
  id: string
  title: string
  description: string
  expected: Status
}

export interface ExampleDetail extends ExampleSummary {
  file: string
  failing: string[]
  source: string
}

async function request<T>(path: string, signal: AbortSignal, data?: object): Promise<T> {
  const response = await fetch('/api/' + path, {
    signal,
    method: data ? 'POST' : 'GET',
    headers: data ? { 'Content-Type': 'application/json' } : {},
    body: data && JSON.stringify(data),
  })
  const json = response.headers.get('content-type')?.includes('application/json')
  const result = json ? await response.json() : null
  if (!response.ok || !result) {
    const detail = result?.detail
    throw new Error(
      typeof detail === 'string' ? detail : 'Ошибка API (HTTP ' + response.status + ')',
    )
  }
  return result
}

export const api = {
  examples: (signal: AbortSignal) => request<ExampleSummary[]>('examples', signal),
  example: (id: string, signal: AbortSignal) =>
    request<ExampleDetail>('examples/' + encodeURIComponent(id), signal),
  verify: (source: string, solver: Solver, signal: AbortSignal) =>
    request<VerificationReport>('verify', signal, { source, solver }),
  run: (source: string, name: string, inputs: Values, signal: AbortSignal) =>
    request<RunReport>('run', signal, { source, function: name, inputs }),
}

export function errorMessage(error: unknown) {
  if (error instanceof TypeError) return 'Нет связи с сервером. Проверьте подключение к API.'
  return error instanceof Error ? error.message : 'Не удалось выполнить запрос.'
}
