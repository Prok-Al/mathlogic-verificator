import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/esm/vs/editor/editor.api.js'
import 'monaco-editor/esm/vs/editor/contrib/find/browser/findController.js'
import 'monaco-editor/esm/vs/editor/contrib/clipboard/browser/clipboard.js'
import 'monaco-editor/esm/vs/editor/contrib/comment/browser/comment.js'
import 'monaco-editor/esm/vs/editor/contrib/hover/browser/hoverContribution.js'
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker'
import type { Diagnostic, Span } from './api'

self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })
monaco.languages.register({ id: 'vrf', extensions: ['.vrf'] })
monaco.languages.setLanguageConfiguration('vrf', {
  comments: { lineComment: '//' },
  brackets: [
    ['{', '}'],
    ['(', ')'],
    ['[', ']'],
  ],
  autoClosingPairs: [
    { open: '{', close: '}' },
    { open: '(', close: ')' },
    { open: '[', close: ']' },
  ],
})
monaco.languages.setMonarchTokensProvider('vrf', {
  keywords: [
    'function',
    'returns',
    'requires',
    'ensures',
    'var',
    'if',
    'else',
    'while',
    'invariant',
    'variant',
    'assert',
    'assume',
    'skip',
    'true',
    'false',
    'div',
    'mod',
    'forall',
    'exists',
    'функция',
    'возвращает',
    'требует',
    'гарантирует',
    'перем',
    'если',
    'иначе',
    'пока',
    'инвариант',
    'вариант',
    'утвердить',
    'допустим',
    'пропуск',
    'истина',
    'ложь',
    'дел',
    'ост',
    'для_всех',
    'существует',
  ],
  types: ['int', 'rat', 'poly', 'bool', 'цел', 'рац', 'полином', 'лог'],
  tokenizer: {
    root: [
      [/\/\/.*/, 'comment'],
      [
        /[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*(?=\s*\()/,
        { cases: { '@keywords': 'keyword', '@default': 'function' } },
      ],
      [
        /[A-Za-zА-Яа-яЁё_][A-Za-zА-Яа-яЁё0-9_]*/,
        { cases: { '@keywords': 'keyword', '@types': 'type', '@default': 'identifier' } },
      ],
      [/\d+/, 'number'],
      [/[∃∀]/, 'keyword'],
      [/[∧∨¬→↔≤≥≠!%&|=<>:*+\/-]+/, 'operator'],
    ],
  },
})
monaco.editor.defineTheme('verifier', {
  base: 'vs',
  inherit: false,
  rules: [
    { token: '', foreground: '171717' },
    { token: 'keyword', foreground: '171717', fontStyle: 'bold' },
    { token: 'operator', foreground: '525252' },
    { token: 'comment', foreground: '6B6B6B' },
  ],
  colors: {
    'editor.background': '#FFFFFF',
    'editor.foreground': '#171717',
    'editorLineNumber.foreground': '#6B6B6B',
    'editorLineNumber.activeForeground': '#171717',
    'editorCursor.foreground': '#171717',
    'editor.selectionBackground': '#DCE2F5',
    'editorError.foreground': '#C42B2B',
    'editorOverviewRuler.border': '#FFFFFF',
    'editorBracketHighlight.foreground1': '#171717',
    'editorBracketHighlight.foreground2': '#171717',
    'editorBracketHighlight.foreground3': '#171717',
    'editorBracketHighlight.foreground4': '#171717',
    'editorBracketHighlight.foreground5': '#171717',
    'editorBracketHighlight.foreground6': '#171717',
    'editorBracketHighlight.unexpectedBracket.foreground': '#C42B2B',
    'editorBracketMatch.background': '#F1F1F3',
    'editorBracketMatch.border': '#00000000',
  },
})

export type CodeEditor = monaco.editor.IStandaloneCodeEditor

export function range(span: Span) {
  return new monaco.Range(span.line, span.column, span.end_line, span.end_column)
}

export function markIssues(editor: CodeEditor, diagnostics: Diagnostic[], failures: Span[]) {
  const model = editor.getModel()
  if (!model) return
  const markers = diagnostics.flatMap(({ message, span }) =>
    span
      ? [
          {
            ...model.validateRange(range(span)),
            severity: monaco.MarkerSeverity.Error,
            message,
          },
        ]
      : [],
  )
  monaco.editor.setModelMarkers(model, 'verification', markers)
  const decorations = editor.createDecorationsCollection(
    failures.map((span) => ({
      range: new monaco.Range(span.line, 1, span.line, 1),
      options: {
        isWholeLine: true,
        className: 'failed-line',
        glyphMarginClassName: 'failed-glyph',
      },
    })),
  )
  return () => {
    if (!model.isDisposed()) monaco.editor.setModelMarkers(model, 'verification', [])
    decorations.clear()
  }
}
