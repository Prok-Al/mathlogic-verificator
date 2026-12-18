import type { Condition, FunctionReport, Values } from './api'
import type { Func } from './syntax'
import { hasLoop } from './tree.ts'

export type Tone = 't-ok' | 't-bad' | 't-unk'

export function minus(value: string) {
  return value.replace(/-/g, '−')
}

export function values(record: Values) {
  return Object.entries(record)
    .map(([name, value]) => `${name} = ${minus(value)}`)
    .join(', ')
}

export function plural(count: number, one: string, few: string, many: string) {
  const tens = count % 100
  const units = count % 10
  if (units === 1 && tens !== 11) return one
  return units >= 2 && units <= 4 && (tens < 10 || tens >= 20) ? few : many
}

export function tone(status: Condition['status']): Tone {
  return status === 'proved' ? 't-ok' : status === 'unknown' ? 't-unk' : 't-bad'
}

export function statusWord(condition: Condition) {
  if (condition.status === 'proved') return 'доказано'
  if (condition.status === 'unknown') return 'неизвестно'
  return condition.explanation ? 'опровергнуто' : 'не доказано'
}

/**
 * Names the verdict of a function.
 *
 * A failed loop condition without a replayed explanation is «Не доказано»:
 * its counterexample is a state the invariant allows, which a real run may
 * never reach, so calling the program refuted would claim too much.
 */
export function verdictLabel(report: FunctionReport) {
  if (report.status === 'proved') return 'Доказано'
  if (report.status === 'unknown') return 'Неизвестно'
  const failed = report.conditions.find((condition) => condition.status === 'failed')
  return failed?.explanation ? 'Опровергнуто' : 'Не доказано'
}

export function loopLine(condition: Condition) {
  const match = condition.id.match(/loop@(\d+)/)
  return match ? Number(match[1]) : undefined
}

export function conditionTitle(kind: Condition['kind'], func: Func | null) {
  if (kind === 'entry') return func && hasLoop(func) ? 'Вход в цикл' : 'Вся функция'
  return kind === 'loop_preserve' ? 'Шаг цикла' : 'Выход из цикла'
}

export function conditionName(condition: Condition, func: Func | null): [string, string] {
  const title = conditionTitle(condition.kind, func)
  const line = loopLine(condition)
  const where = line ? ', строка\u00a0' + line : ''
  if (condition.kind === 'entry')
    return [
      title,
      title === 'Вход в цикл'
        ? 'от «дано» до инварианта цикла'
        : 'от «дано» до «должно получиться»',
    ]
  if (condition.kind === 'loop_preserve') return [title, 'тело цикла сохраняет инвариант' + where]
  return [title, 'инвариант и выход дают «должно получиться»' + where]
}
