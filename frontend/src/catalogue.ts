import type { ExampleSummary } from './api'

export interface Family {
  title: string
  variants: ExampleSummary[]
}

export interface Group {
  title: string
  note: string
  families: Family[]
}

const groups = [
  {
    title: 'НОД',
    note: 'Главная функция задания: верная версия и две сломанные',
    families: ['gcd'],
  },
  {
    title: 'Производная многочлена',
    note: 'Контрпример здесь это конкретный многочлен',
    families: ['derivative'],
  },
  { title: 'Сокращение дроби', note: 'Верная и сломанная версии', families: ['simplify'] },
  {
    title: 'Разминка',
    note: 'Короткие программы без сложной арифметики',
    families: ['countdown', 'abs', 'max', 'average'],
  },
  {
    title: 'Булевы программы',
    note: 'Только логика: здесь DPLL и Z3 проверяют друг друга',
    families: ['xor', 'mux', 'majority'],
  },
]

const familyTitles: Record<string, string> = {
  gcd: 'НОД',
  derivative: 'Производная',
  simplify: 'Сокращение дроби',
  countdown: 'Обратный отсчёт',
  abs: 'Модуль числа',
  max: 'Максимум',
  average: 'Среднее',
  xor: 'Исключающее ИЛИ',
  mux: 'Мультиплексор',
  majority: 'Большинство',
}

const variantLabels: Record<string, string> = {
  'gcd-broken-precondition': 'слабое предусловие',
  'gcd-weak-invariant': 'слабый инвариант',
  'gcd-ru': 'на русском',
  'derivative-broken': 'ошибка в множителе',
  'simplify-broken': 'не сокращён знаменатель',
  'average-broken': 'потеря дроби',
}

function familyId(example: ExampleSummary) {
  return example.id.split('-')[0]
}

export function variantLabel(example: ExampleSummary) {
  if (Object.hasOwn(variantLabels, example.id)) return variantLabels[example.id]
  if (example.id === familyId(example)) return 'верная'
  return example.expected === 'proved' ? example.title : 'ошибка в ветке'
}

export function familyOf(examples: ExampleSummary[], id: string): Family | null {
  const current = examples.find((example) => example.id === id)
  if (!current) return null
  const family = familyId(current)
  const rank = (example: ExampleSummary) =>
    example.id === family ? 0 : example.expected === 'proved' ? 2 : 1
  return {
    title: familyTitles[family] ?? current.title,
    variants: examples
      .filter((example) => familyId(example) === family)
      .sort((a, b) => rank(a) - rank(b)),
  }
}

/**
 * Arranges the server's examples for the picker.
 *
 * Known families keep the order of the assignment; examples the picker has
 * no place for are listed last under their own titles, so a new example on
 * the server is never hidden.
 */
export function arrange(examples: ExampleSummary[]): Group[] {
  const family = (id: string): Family | null => {
    const first = examples.find((example) => familyId(example) === id)
    return first ? familyOf(examples, first.id) : null
  }
  const known = new Set(groups.flatMap((group) => group.families))
  const result: Group[] = groups
    .map((group) => ({
      title: group.title,
      note: group.note,
      families: group.families.map(family).filter((item): item is Family => !!item),
    }))
    .filter((group) => group.families.length)
  const others = [...new Set(examples.map(familyId))].filter((id) => !known.has(id))
  if (others.length)
    result.push({
      title: 'Другие',
      note: 'Остальные примеры с сервера',
      families: others.map(family).filter((item): item is Family => !!item),
    })
  return result
}
