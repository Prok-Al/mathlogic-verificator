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
