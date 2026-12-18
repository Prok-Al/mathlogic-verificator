import { keyword, type Kind, type Lang } from './syntax'

interface Entry {
  kind: Kind
  label?: string
  note: string
}

const groups: { title: string; role: string; entries: Entry[] }[] = [
  {
    title: 'Каркас',
    role: 'r-struct',
    entries: [
      { kind: 'function', note: 'заголовок, условия и тело' },
      { kind: 'var', note: 'локальные переменные' },
      { kind: 'comment', label: 'комментарий', note: 'пояснение для людей' },
    ],
  },
  {
    title: 'Условия',
    role: 'r-cond',
    entries: [
      { kind: 'requires', note: 'что дано на входе' },
      { kind: 'ensures', note: 'что должно получиться' },
      { kind: 'invariant', note: 'верно перед каждым шагом' },
      { kind: 'variant', note: 'убывает на каждом шаге' },
      { kind: 'assert', note: 'проверить в этой точке' },
      { kind: 'assume', note: 'принять без проверки' },
    ],
  },
  {
    title: 'Команды',
    role: 'r-cmd',
    entries: [
      { kind: 'assign', label: 'присвоить', note: 'x := выражение' },
      { kind: 'store', label: 'записать коэффициент', note: 'd[i] := выражение' },
      { kind: 'if', note: 'ветвление, «иначе» по желанию' },
      { kind: 'while', note: 'цикл с инвариантом' },
      { kind: 'skip', note: 'ничего не делать' },
    ],
  },
]

export function blockLabel(kind: Kind, lang: Lang) {
  const entry = groups.flatMap((group) => group.entries).find((item) => item.kind === kind)
  if (entry?.label) return entry.label
  return kind === 'if' ? `${keyword('if', lang)} / ${keyword('else', lang)}` : keyword(kind, lang)
}

export function Palette({ lang, onPick }: { lang: Lang; onPick?: (kind: Kind) => void }) {
  return groups.map((group) => (
    <div className="pal-grp" key={group.title}>
      <h3>{group.title}</h3>
      {group.entries.map((entry) => (
        <button
          className={'pal-item ' + group.role}
          data-pal={entry.kind}
          key={entry.kind}
          onClick={onPick && (() => onPick(entry.kind))}
        >
          <b>{blockLabel(entry.kind, lang)}</b>
          <small>{entry.note}</small>
        </button>
      ))}
    </div>
  ))
}
