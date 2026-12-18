import { Plus, X } from 'lucide-react'
import type { ExampleSummary } from './api'
import { arrange, variantLabel } from './catalogue'
import { StatusGlyph } from './icons'
import { ExamplesSkeleton } from './Skeleton'

interface Props {
  examples: ExampleSummary[]
  current: string | null
  error: string
  open: boolean
  onClose: () => void
  onLoad: (id: string) => void
  onEmpty: () => void
}

export function Examples({ examples, current, error, open, onClose, onLoad, onEmpty }: Props) {
  return (
    <>
      <div className={'scrim' + (open ? ' open' : '')} onClick={onClose} />
      <nav className={'drawer' + (open ? ' open' : '')} aria-label="Примеры" aria-hidden={!open}>
        <div className="dr-head">
          <h2>Примеры</h2>
          <button className="closeb" title="Закрыть" onClick={onClose}>
            <X />
          </button>
        </div>
        <p className="dr-lede">
          Сгруппированы как в задании. Верная и сломанные версии стоят рядом, справа вердикт,
          который должен получиться.
        </p>
        {error && <p className="dr-error">{error}</p>}
        <div className="grp">
          <div className="fam">
            <button className="card" onClick={onEmpty}>
              <span className="vt">с нуля</span>
              <span className="ct">
                <b>Пустая программа</b>
                <span className="cd">Собрать из блоков палитры, на русском</span>
              </span>
              <Plus />
            </button>
          </div>
        </div>
        {!examples.length && !error && <ExamplesSkeleton />}
        {arrange(examples).map((group) => (
          <div className="grp" key={group.title}>
            <h3>{group.title}</h3>
            <p className="gn">{group.note}</p>
            {group.families.map((family) => (
              <div className="fam" key={family.title}>
                {family.variants.map((example) => (
                  <button
                    className={'card' + (example.id === current ? ' cur' : '')}
                    key={example.id}
                    data-example={example.id}
                    onClick={() => onLoad(example.id)}
                  >
                    <span className="vt">{variantLabel(example)}</span>
                    <span className="ct">
                      <b>{example.title}</b>
                      <span className="cd">{example.description}</span>
                    </span>
                    <span className="exp-chip">
                      <StatusGlyph status={example.expected === 'proved' ? 'proved' : 'failed'} />
                      {example.expected === 'proved' ? 'доказано' : 'ошибка'}
                    </span>
                  </button>
                ))}
              </div>
            ))}
          </div>
        ))}
      </nav>
    </>
  )
}
