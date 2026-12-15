import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/esm/vs/editor/editor.api.js'
import 'monaco-editor/esm/vs/editor/contrib/snippet/browser/snippetController2.js'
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
  inherit: true,
  rules: [
    { token: 'keyword', foreground: '743BD0', fontStyle: 'bold' },
    { token: 'number', foreground: 'BF570F' },
    { token: 'function', foreground: '2357BE' },
    { token: 'type', foreground: '00827C' },
    { token: 'operator', foreground: '586385' },
    { token: 'comment', foreground: '697186', fontStyle: 'italic' },
  ],
  colors: {
    'editor.foreground': '#29304B',
    'editorLineNumber.foreground': '#939BB0',
    'editorLineNumber.activeForeground': '#6046D8',
    'editor.selectionBackground': '#DDD6FF',
    'editorError.foreground': '#DF4356',
    'editorOverviewRuler.border': '#FFFFFF',
  },
})

export type CodeEditor = monaco.editor.IStandaloneCodeEditor

export function insertSnippet(editor: CodeEditor, template: string) {
  const snippets = editor.getContribution<{ insert(text: string): void; dispose(): void }>(
    'snippetController2',
  )
  editor.focus()
  snippets?.insert(template)
}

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
