export interface Signature {
  name: string
  parameters: { name: string; type: string }[]
}

export function signatures(source: string): Signature[] {
  const code = source.replace(/\/\/[^\r\n]*/g, '')
  const header = /(?<![\p{L}\d_])(?:function|функция)\s+([\p{L}_][\p{L}\d_]*)\s*\(([^()]*)\)/gu
  const declarations = []
  for (const match of code.matchAll(header)) {
    const parameters = []
    for (const part of match[2].split(',')) {
      const pair = part.trim().match(/^([\p{L}_][\p{L}\d_]*)\s*:\s*([\p{L}]+)$/u)
      if (pair) parameters.push({ name: pair[1], type: pair[2] })
    }
    declarations.push({ name: match[1], parameters })
  }
  return declarations
}

export const symbols = [...'∧∨¬→↔≤≥≠∀∃']

export const snippets = {
  EN: [
    ['function', 'function ${1:f}(${2:x}: ${3:int}) returns (${4:r}: ${5:int})\n{\n\t${0}\n}'],
    ['requires', 'requires ${1:x ≥ 0}'],
    ['ensures', 'ensures ${1:r ≥ 0}'],
    ['if / else', 'if (${1:x > 0}) {\n\t${2:skip;}\n} else {\n\t${3:skip;}\n}'],
    ['while + invariant', 'while (${1:x > 0})\n  invariant ${2:x ≥ 0}\n{\n\t${0}\n}'],
    ['assert', 'assert ${1:x ≥ 0};'],
    ['∀ forall', '∀ ${1:k}: int :: ${2:k * k ≥ 0}'],
    ['∃ exists', '∃ ${1:k}: int :: ${2:k > 0}'],
  ],
  RU: [
    ['функция', 'функция ${1:f}(${2:x}: ${3:цел}) возвращает (${4:r}: ${5:цел})\n{\n\t${0}\n}'],
    ['требует', 'требует ${1:x ≥ 0}'],
    ['гарантирует', 'гарантирует ${1:r ≥ 0}'],
    ['если / иначе', 'если (${1:x > 0}) {\n\t${2:пропуск;}\n} иначе {\n\t${3:пропуск;}\n}'],
    ['пока + инвариант', 'пока (${1:x > 0})\n  инвариант ${2:x ≥ 0}\n{\n\t${0}\n}'],
    ['утвердить', 'утвердить ${1:x ≥ 0};'],
    ['∀ для всех', '∀ ${1:k}: цел :: ${2:k * k ≥ 0}'],
    ['∃ существует', '∃ ${1:k}: цел :: ${2:k > 0}'],
  ],
}
