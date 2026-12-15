import mock from '../../examples/mock-report.json'
import type { VerificationReport } from './api'

function gcdSource(broken: boolean) {
  return [
    'function ' + (broken ? 'gcd_broken' : 'gcd') + '(a: int, b: int) returns (r: int)',
    '  requires a ≥ 0 ∧ b ≥ 0' + (broken ? '' : ' ∧ (a > 0 ∨ b > 0)'),
    '  ensures  r > 0 ∧ r == gcd(a, b)',
    '{',
    '  var x, y, t: int;',
    '  x := a;  y := b;',
    '  while (y ≠ 0)',
    '    invariant x ≥ 0 ∧ y ≥ 0 ∧ (x > 0 ∨ y > 0)',
    '    invariant gcd(x, y) == gcd(a, b)',
    '  {',
    '    t := y;',
    '    y := x % y;',
    '    x := t;',
    '  }',
    '  r := x;',
    '}',
  ].join('\n')
}

export const demos = [
  { title: 'НОД · алгоритм Евклида', file: 'gcd.vrf', source: gcdSource(false) },
  { title: 'НОД · слабое предусловие', file: 'gcd_broken.vrf', source: gcdSource(true) },
]

export function sampleReport(index: number): VerificationReport {
  const report = mock as VerificationReport
  return { ...report, functions: [report.functions[index]] }
}
