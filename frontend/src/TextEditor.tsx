import Editor from '@monaco-editor/react'
import { useEffect, useState } from 'react'
import type { Diagnostic, Span } from './api'
import { symbols } from './language'
import { markIssues, range, type CodeEditor } from './monaco'
import { CodeLines } from './Skeleton'

interface Props {
  source: string
  onChange: (source: string) => void
  onReady: (reveal: (span: Span) => void) => void
  markers: Diagnostic[]
  failures: Span[]
}

export function TextEditor({ source, onChange, onReady, markers, failures }: Props) {
  const [editor, setEditor] = useState<CodeEditor>()
  useEffect(() => {
    if (editor) return markIssues(editor, markers, failures)
  }, [editor, markers, failures])

  function mount(instance: CodeEditor) {
    instance.getModel()?.updateOptions({ tabSize: 2, insertSpaces: true })
    setEditor(instance)
    onReady((span) => {
      instance.setSelection(range(span))
      instance.revealLineInCenterIfOutsideViewport(span.line)
    })
    const compact = window.matchMedia('(max-width: 900px)')
    const resize = () =>
      instance.updateOptions({
        fontSize: compact.matches ? 13 : 16,
        lineHeight: compact.matches ? 20 : 24,
        lineNumbersMinChars: compact.matches ? 2 : 3,
        wordWrap: compact.matches ? 'on' : 'off',
      })
    resize()
    compact.addEventListener('change', resize)
    instance.onDidDispose(() => compact.removeEventListener('change', resize))
  }

  return (
    <section className="code" aria-label="Текст программы">
      <div className="keys">
        {symbols.map((symbol) => (
          <button
            key={symbol}
            title={symbol}
            onClick={() => {
              editor?.focus()
              editor?.trigger('keys', 'type', { text: symbol })
            }}
          >
            {symbol}
          </button>
        ))}
      </div>
      <div className="pad">
        <Editor
          language="vrf"
          theme="verifier"
          loading={<CodeLines source={source} />}
          defaultValue={source}
          onMount={mount}
          onChange={(value) => onChange(value ?? '')}
          options={{
            ariaLabel: 'Текст программы',
            minimap: { enabled: false },
            automaticLayout: true,
            detectIndentation: false,
            tabSize: 2,
            insertSpaces: true,
            scrollBeyondLastLine: false,
            renderLineHighlight: 'none',
            overviewRulerLanes: 0,
            folding: false,
            glyphMargin: true,
            fontFamily: '"JetBrains Mono Variable", monospace',
            fontLigatures: false,
            padding: { top: 12, bottom: 12 },
            fixedOverflowWidgets: true,
            bracketPairColorization: { enabled: false },
            guides: { indentation: false },
            scrollbar: { verticalScrollbarSize: 8, horizontalScrollbarSize: 8 },
            unicodeHighlight: { ambiguousCharacters: false, nonBasicASCII: false },
            stickyScroll: { enabled: false },
          }}
        />
      </div>
    </section>
  )
}
