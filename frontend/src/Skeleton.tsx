import { useState, type CSSProperties } from 'react'
import { symbols } from './language'

function Bar({ width, height = 12 }: { width: CSSProperties['width']; height?: number }) {
  return <span className="sk" style={{ width, height }} />
}

function Row({ width, role = '' }: { width: string; role?: string }) {
  return (
    <div className={'blk ' + role}>
      <div className="row">
        <Bar width={width} />
      </div>
    </div>
  )
}

export function HeadSkeleton() {
  return (
    <>
      <h2 className="skel">
        <Bar width={72} height={20} />
      </h2>
      <span className="exp skel">
        <Bar width={264} height={10} />
      </span>
    </>
  )
}

export function ProgramSkeleton() {
  return (
    <div className="skel" aria-hidden="true">
      <Row width="46%" role="comment" />
      <div className="blk function">
        <div className="fhead">
          <Bar width={64} />
          <Bar width={36} />
          <Bar width={148} />
          <Bar width={60} />
          <Bar width={80} />
        </div>
        <div className="fsec">
          <div className="slbl">
            <Bar width={36} />
          </div>
          <Row width="52%" role="r-cond" />
        </div>
        <div className="fsec">
          <div className="slbl">
            <Bar width={32} />
          </div>
          <div className="fbody">
            <Row width="24%" />
            <Row width="12%" />
            <Row width="12%" />
            <div className="blk while">
              <div className="chead">
                <Bar width="18%" />
              </div>
              <div className="cwrap">
                <div className="cbody">
                  <Row width="12%" />
                  <Row width="18%" />
                  <Row width="12%" />
                </div>
              </div>
            </div>
            <Row width="12%" />
          </div>
        </div>
        <div className="fsec">
          <div className="slbl">
            <Bar width={104} />
          </div>
          <Row width="40%" role="r-cond" />
        </div>
      </div>
    </div>
  )
}

export function RunSkeleton() {
  return (
    <div className="runbar skel" aria-hidden="true">
      <Bar width={36} height={14} />
      <Bar width={112} height={36} />
      <Bar width={112} height={36} />
      <Bar width={124} height={36} />
    </div>
  )
}

export function VerdictSkeleton({ late }: { late: boolean }) {
  const [delayed] = useState(late)
  return (
    <div className={'vskel' + (delayed ? ' late' : '')} role="status" aria-label="Проверяю">
      <div className="vs-label">
        <Bar width={188} height={28} />
      </div>
      <div className="vs-meta">
        <Bar width={124} height={10} />
      </div>
      <div className="vs-sent">
        <Bar width="100%" height={14} />
        <Bar width="92%" height={14} />
        <Bar width="58%" height={14} />
      </div>
      <div className="vs-sec">
        <Bar width={148} height={10} />
      </div>
      <div className="conds">
        {[112, 84, 124].map((width) => (
          <div className="cond" key={width}>
            <div className="c-row">
              <Bar width={16} height={16} />
              <span className="vs-name">
                <Bar width={width} />
                <Bar width={width + 96} height={10} />
              </span>
              <Bar width={64} height={10} />
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function CodeLines({ source }: { source: string }) {
  return (
    <div className="code-lines" aria-hidden="true">
      {source.split('\n').map((line, index) => {
        const text = line.trimStart()
        return (
          <div className="cl" key={index}>
            <i style={{ width: `${line.length - text.length}ch` }} />
            <Bar width={`${text.trimEnd().length}ch`} height={10} />
          </div>
        )
      })}
    </div>
  )
}

export function CodeSkeleton({ source }: { source: string }) {
  return (
    <section className="code" aria-busy="true" aria-label="Текст программы">
      <div className="keys">
        {symbols.map((symbol) => (
          <button key={symbol} disabled>
            {symbol}
          </button>
        ))}
      </div>
      <div className="pad">
        <CodeLines source={source} />
      </div>
    </section>
  )
}

export function ExamplesSkeleton() {
  return (
    <div className="skel" aria-hidden="true">
      {[3, 2].map((count) => (
        <div className="grp" key={count}>
          <h3>
            <Bar width={96} />
          </h3>
          <p className="gn">
            <Bar width={248} height={10} />
          </p>
          <div className="fam">
            {Array.from({ length: count }, (_, index) => (
              <div className="card" key={index}>
                <Bar width={96} height={10} />
                <span className="vs-name">
                  <Bar width={184} />
                  <Bar width="88%" height={10} />
                </span>
                <Bar width={72} height={10} />
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
