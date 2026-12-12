import Editor from '@monaco-editor/react'
import { useEffect, useState } from 'react'
import { Braces, CodeXml, FileCode2, Maximize2, Minimize2, Redo2, Undo2 } from 'lucide-react'
import type { Diagnostic, Span } from './api'
import { snippets, symbols } from './language'
import { insertSnippet, markIssues, type CodeEditor } from './monaco'
import { Menu } from './Menu'

interface Props {
  file: string
  source: string
  onChange: (source: string) => void
  onReady: (editor: CodeEditor) => void
  full: boolean
  toggle: () => void
  markers: Diagnostic[]
  failures: Span[]
}

export function ProgramEditor({
  file,
  source,
  onChange,
  onReady,
  full,
  toggle,
  markers,
  failures,
}: Props) {
  const [language, setLanguage] = useState<keyof typeof snippets>('EN')
  const [editor, setEditor] = useState<CodeEditor>()
  const [cursor, setCursor] = useState({ lineNumber: 1, column: 1 })
  useEffect(() => {
    if (editor) return markIssues(editor, markers, failures)
  }, [editor, markers, failures])

  function mount(instance: CodeEditor) {
    instance.getModel()?.updateOptions({ tabSize: 2, insertSpaces: true })
    instance.onDidChangeCursorPosition((e) => setCursor(e.position))
    setEditor(instance)
    onReady(instance)
    const compact = window.matchMedia('(max-width: 800px)')
    const updateSize = () =>
      instance.updateOptions({
        fontSize: compact.matches ? 13 : 15,
        lineHeight: compact.matches ? 24 : 28,
        lineNumbersMinChars: compact.matches ? 2 : 3,
        lineDecorationsWidth: compact.matches ? 10 : 18,
        wordWrap: compact.matches ? 'on' : 'off',
      })
    updateSize()
    compact.addEventListener('change', updateSize)
    instance.onDidDispose(() => compact.removeEventListener('change', updateSize))
  }

  function command(id: string) {
    editor?.focus()
    editor?.trigger('toolbar', id, null)
  }

  return (
    <section className="editor" aria-label="Редактор программы">
      <div className="bar">
        <FileCode2 />
        <b title={file}>{file}</b>
        <div className="space" />
        <button className="icon" title="Отменить" onClick={() => command('undo')}>
          <Undo2 />
        </button>
        <button className="icon" title="Повторить" onClick={() => command('redo')}>
          <Redo2 />
        </button>
        <div className="rule" />
        <button
          className="icon"
          title={full ? 'Показать результаты' : 'Развернуть редактор'}
          onClick={toggle}
        >
          {full ? <Minimize2 /> : <Maximize2 />}
        </button>
      </div>
      <div className="toolbar">
        <Menu
          plain
          label={
            <>
              <Braces />
              Конструкции
            </>
          }
        >
          {snippets[language].map(([label, template]) => (
            <button key={label} onClick={() => editor && insertSnippet(editor, template)}>
              {label}
            </button>
          ))}
        </Menu>
        <div className="rule" />
        <div className="symbols">
          {symbols.map((symbol) => (
            <button
              key={symbol}
              onClick={() => {
                editor?.focus()
                editor?.trigger('toolbar', 'type', { text: symbol })
              }}
            >
              {symbol}
            </button>
          ))}
        </div>
        <div className="space" />
        <div className="lang" aria-label="Язык конструкций">
          {(['EN', 'RU'] as const).map((lang) => (
            <button aria-pressed={lang === language} key={lang} onClick={() => setLanguage(lang)}>
              {lang}
            </button>
          ))}
        </div>
      </div>
      <div className="pad">
        <Editor
          language="vrf"
          theme="verifier"
          loading="Загрузка редактора…"
          defaultValue={source}
          onMount={mount}
          onChange={(value) => onChange(value ?? '')}
          options={{
            ariaLabel: 'Код программы',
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
            padding: { top: 18, bottom: 18 },
            fixedOverflowWidgets: true,
            bracketPairColorization: { enabled: false },
            guides: { indentation: false },
            scrollbar: { verticalScrollbarSize: 9, horizontalScrollbarSize: 9 },
            unicodeHighlight: { ambiguousCharacters: false, nonBasicASCII: false },
            stickyScroll: { enabled: false },
          }}
        />
      </div>
      <div className="foot">
        <CodeXml />
        Строка {cursor.lineNumber}, столбец {cursor.column}
        <div className="space" />
        UTF-8
      </div>
    </section>
  )
}
