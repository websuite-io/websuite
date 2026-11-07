/**
 * Regeln ohne Code (Core 1.3.4, Stufe 3) - dieselbe Logik wie am Server
 * (`core/backend/database/custom_rules.py`), für die Anzeige im Formular: „sichtbar wenn“,
 * „Pflicht wenn“ und der berechnete Wert, solange man tippt. Entschieden wird am Server; die
 * gemeinsamen Testfälle (`customRules.cases.json`) halten beide gleich.
 *
 * Der Ausdruck wird von einem kleinen eigenen Parser gelesen (rekursiver Abstieg) - nie `eval`,
 * nie `Function`. Grammatik und Grenzen stehen am Server.
 */

export type RuleOp = 'eq' | 'neq' | 'empty' | 'not_empty' | 'gt' | 'lt' | 'contains';
export type RuleType = 'text' | 'number' | 'date' | 'boolean';

export const RULE_OPS: RuleOp[] = ['eq', 'neq', 'empty', 'not_empty', 'gt', 'lt', 'contains'];

export interface ConditionItem {
  field: string;
  op: RuleOp;
  value?: string | number | boolean | null;
}

export interface Condition {
  match: 'all' | 'any';
  items: ConditionItem[];
}

export const RULE_LIMITS = {
  conditions: 20,
  conditionText: 200,
  formula: 500,
  tokens: 200,
  depth: 20,
  args: 20,
  numberLiteral: 20,
  textLiteral: 200,
  textResult: 10000,
  number: 1e15,
  days: 3_000_000
} as const;

export const TYPE_OF_KIND: Record<string, RuleType> = {
  text: 'text',
  longtext: 'text',
  choice: 'text',
  reference: 'text',
  number: 'number',
  date: 'date',
  boolean: 'boolean'
};

/** Welche Vergleiche zu einem Typ passen - wie `clean_condition` am Server. */
export function opsFor(type: RuleType): RuleOp[] {
  return RULE_OPS.filter(
    (op) => !((op === 'gt' || op === 'lt') && type !== 'number' && type !== 'date') && !(op === 'contains' && type !== 'text')
  );
}

export const needsValue = (op: RuleOp) => op !== 'empty' && op !== 'not_empty';

// --- Werte -------------------------------------------------------------------------------------

export function isEmptyValue(value: unknown): boolean {
  return value === undefined || value === null || (typeof value === 'string' && !value.trim());
}

function asNumber(value: unknown): number | null {
  if (typeof value === 'boolean' || value === null || value === undefined) return null;
  let n: number;
  if (typeof value === 'number') n = value;
  else if (typeof value === 'string') {
    const text = value.trim().replace(',', '.');
    // Wie `float()` in Python: nur eine Zahl, nichts dahinter.
    if (!/^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(text)) return null;
    n = Number(text);
  } else return null;
  return Number.isFinite(n) ? n : null;
}

/** Tage seit 0001-01-01 (= 1) - wie `date.toordinal()` in Python; eigener Kalender, kein `Date`. */
function ordinal(y: number, m: number, d: number): number {
  const a = m <= 2 ? 1 : 0;
  const yy = y - a;
  const era = Math.floor(yy / 400);
  const yoe = yy - era * 400;
  const mp = (m + 9) % 12;
  const doy = Math.floor((153 * mp + 2) / 5) + d - 1;
  const doe = yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy;
  // Tage seit 1970-01-01, dann auf 0001-01-01 = 1 verschoben (719163 = Ordinal von 1970-01-01).
  return era * 146097 + doe - 719468 + 719163;
}

function fromOrdinal(days: number): [number, number, number] {
  const z = days - 719163 + 719468;
  const era = Math.floor(z / 146097);
  const doe = z - era * 146097;
  const yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
  const doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
  const mp = Math.floor((5 * doy + 2) / 153);
  const d = doy - Math.floor((153 * mp + 2) / 5) + 1;
  const m = mp < 10 ? mp + 3 : mp - 9;
  return [yoe + era * 400 + (m <= 2 ? 1 : 0), m, d];
}

const MAX_ORDINAL = ordinal(9999, 12, 31);

function daysInMonth(y: number, m: number): number {
  if (m === 2) return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0 ? 29 : 28;
  return [4, 6, 9, 11].includes(m) ? 30 : 31;
}

function asDate(value: unknown): number | null {
  if (typeof value !== 'string') return null;
  const match = /^([0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(value.slice(0, 10));
  if (!match) return null;
  const [y, m, d] = [Number(match[1]), Number(match[2]), Number(match[3])];
  if (y < 1 || m < 1 || m > 12 || d < 1 || d > daysInMonth(y, m)) return null;
  return ordinal(y, m, d);
}

function dateText(days: number | null): string | null {
  if (days === null || days < 1 || days > MAX_ORDINAL) return null;
  const [y, m, d] = fromOrdinal(days);
  return `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
}

export function normalize(value: unknown, type: RuleType): unknown {
  if (isEmptyValue(value)) return null;
  if (type === 'number') return asNumber(value);
  if (type === 'date') {
    const days = asDate(value);
    return days === null ? null : dateText(days);
  }
  if (type === 'boolean') return typeof value === 'boolean' ? value : null;
  return typeof value === 'string' ? value : String(value);
}

export function roundHalfAway(value: number, digits: number): number {
  const factor = 10 ** digits;
  const rounded = Math.floor(Math.abs(value) * factor + 0.5) / factor;
  return value < 0 ? -rounded : rounded;
}

export function numberText(value: number): string {
  if (Math.abs(value) >= 1e9) return String(roundHalfAway(value, 0) + 0);
  const scaled = Math.floor(Math.abs(value) * 1e6 + 0.5);
  const whole = Math.floor(scaled / 1_000_000);
  const fraction = scaled % 1_000_000;
  const sign = value < 0 && scaled ? '-' : '';
  let text = `${sign}${whole}`;
  if (fraction) text += '.' + String(fraction).padStart(6, '0').replace(/0+$/, '');
  return text;
}

// --- Bedingungen -------------------------------------------------------------------------------

export function matches(condition: Condition | null | undefined, record: Record<string, unknown>, types: Record<string, RuleType>): boolean {
  if (!condition || !condition.items?.length) return false;
  const results = condition.items.map((item) => testItem(item, record, types));
  return condition.match === 'any' ? results.some(Boolean) : results.every(Boolean);
}

function testItem(item: ConditionItem, record: Record<string, unknown>, types: Record<string, RuleType>): boolean {
  const type = types[item.field] ?? 'text';
  const value = normalize(record[item.field], type);
  switch (item.op) {
    case 'empty':
      return value === null;
    case 'not_empty':
      return value !== null;
    case 'eq':
      return equal(value, item.value, type);
    case 'neq':
      return !equal(value, item.value, type);
  }
  if (value === null) return false;
  if (item.op === 'gt' || item.op === 'lt') {
    let left: number | null;
    let other: number | null;
    if (type === 'number') {
      left = value as number;
      other = asNumber(item.value);
    } else if (type === 'date') {
      left = asDate(value);
      other = asDate(item.value);
    } else return false;
    if (left === null || other === null) return false;
    return item.op === 'gt' ? left > other : left < other;
  }
  if (item.op === 'contains') {
    return typeof value === 'string' && value.toLowerCase().includes(String(item.value ?? '').toLowerCase());
  }
  return false;
}

function equal(value: unknown, expected: unknown, type: RuleType): boolean {
  if (value === null) return false;
  if (type === 'number') return value === asNumber(expected);
  if (type === 'date') return value === normalize(expected, 'date');
  if (type === 'boolean') return value === expected;
  return value === expected;
}

// --- Ausdruck ----------------------------------------------------------------------------------

export class RuleError extends Error {
  constructor(
    public code: string,
    public params: Record<string, string | number> = {}
  ) {
    super(code);
  }
}

type Token = ['number' | 'text' | 'name' | 'op', string];

type Node =
  | { tag: 'num'; type: 'number'; value: number }
  | { tag: 'str'; type: 'text'; value: string }
  | { tag: 'field'; type: RuleType; name: string }
  | { tag: 'neg'; type: 'number'; operand: Node }
  | { tag: 'bin'; type: RuleType; op: string; left: Node; right: Node }
  | { tag: 'call'; type: RuleType; name: string; args: Node[] };

const FUNCTIONS: Record<string, [number, number]> = {
  round: [1, 2],
  abs: [1, 1],
  min: [1, RULE_LIMITS.args],
  max: [1, RULE_LIMITS.args],
  add_days: [2, 2],
  days_between: [2, 2],
  concat: [1, RULE_LIMITS.args]
};

export const FORMULA_FUNCTIONS = Object.keys(FUNCTIONS);

const TOKEN = /([ \t\r\n]+)|([0-9]+(?:\.[0-9]+)?)|("[^"\n]*"|'[^'\n]*')|([a-z_][a-z0-9_]*)|([-+*/×÷(),])/y;

export function tokenize(source: string): Token[] {
  if (typeof source !== 'string') throw new RuleError('syntax');
  if (source.length > RULE_LIMITS.formula) throw new RuleError('too_long', { max: RULE_LIMITS.formula });
  const tokens: Token[] = [];
  let position = 0;
  while (position < source.length) {
    TOKEN.lastIndex = position;
    const found = TOKEN.exec(source);
    if (!found) throw new RuleError('syntax', { position: position + 1 });
    const start = position;
    position = TOKEN.lastIndex;
    if (found[1] !== undefined) continue;
    if (found[2] !== undefined) {
      if (found[2].length > RULE_LIMITS.numberLiteral) throw new RuleError('too_long', { position: start + 1 });
      tokens.push(['number', found[2]]);
    } else if (found[3] !== undefined) {
      const text = found[3].slice(1, -1);
      if (text.length > RULE_LIMITS.textLiteral) throw new RuleError('too_long', { position: start + 1 });
      tokens.push(['text', text]);
    } else if (found[4] !== undefined) tokens.push(['name', found[4]]);
    else tokens.push(['op', found[5] === '×' ? '*' : found[5] === '÷' ? '/' : found[5]]);
    if (tokens.length > RULE_LIMITS.tokens) throw new RuleError('too_long', { max: RULE_LIMITS.tokens });
  }
  if (!tokens.length) throw new RuleError('syntax');
  return tokens;
}

class Parser {
  index = 0;
  constructor(
    private tokens: Token[],
    private types: Record<string, RuleType>
  ) {}

  peek(): Token | [null, null] {
    return this.index < this.tokens.length ? this.tokens[this.index] : [null, null];
  }

  isOp(value: string): boolean {
    const [kind, found] = this.peek();
    return kind === 'op' && found === value;
  }

  take() {
    const token = this.peek();
    this.index++;
    return token;
  }

  expect(value: string) {
    const [kind, found] = this.take();
    if (kind !== 'op' || found !== value) throw new RuleError('syntax', { expected: value });
  }

  guard(depth: number) {
    if (depth > RULE_LIMITS.depth) throw new RuleError('too_deep', { max: RULE_LIMITS.depth });
  }

  expression(depth: number): Node {
    this.guard(depth);
    let node = this.term(depth);
    while (this.isOp('+') || this.isOp('-')) {
      const [, op] = this.take();
      node = binary(op!, node, this.term(depth));
    }
    return node;
  }

  term(depth: number): Node {
    let node = this.unary(depth);
    while (this.isOp('*') || this.isOp('/')) {
      const [, op] = this.take();
      node = binary(op!, node, this.unary(depth));
    }
    return node;
  }

  unary(depth: number): Node {
    if (this.isOp('-')) {
      this.take();
      this.guard(depth + 1);
      const operand = this.unary(depth + 1);
      if (operand.type !== 'number') throw new RuleError('type');
      return { tag: 'neg', type: 'number', operand };
    }
    return this.atom(depth);
  }

  atom(depth: number): Node {
    const [kind, value] = this.take();
    if (kind === 'number') return { tag: 'num', type: 'number', value: Number(value) };
    if (kind === 'text') return { tag: 'str', type: 'text', value: value! };
    if (kind === 'op' && value === '(') {
      const node = this.expression(depth + 1);
      this.expect(')');
      return node;
    }
    if (kind === 'name') {
      if (this.isOp('(')) return this.call(value!, depth + 1);
      if (!Object.hasOwn(this.types, value!)) throw new RuleError('unknown_field', { name: value! });
      const type = this.types[value!];
      if (type === 'boolean') throw new RuleError('type', { name: value! });
      return { tag: 'field', type, name: value! };
    }
    if (kind === null) throw new RuleError('syntax');
    throw new RuleError('syntax', { token: value! });
  }

  call(name: string, depth: number): Node {
    if (!Object.hasOwn(FUNCTIONS, name)) throw new RuleError('unknown_function', { name });
    this.expect('(');
    const args: Node[] = [];
    if (!this.isOp(')')) {
      args.push(this.expression(depth));
      while (this.isOp(',')) {
        this.take();
        args.push(this.expression(depth));
        if (args.length > RULE_LIMITS.args) throw new RuleError('arity', { name });
      }
    }
    this.expect(')');
    const [low, high] = FUNCTIONS[name];
    if (args.length < low || args.length > high) throw new RuleError('arity', { name, low, high });
    return { tag: 'call', type: functionType(name, args), name, args };
  }
}

function binary(op: string, left: Node, right: Node): Node {
  let type: RuleType;
  if (left.type === 'number' && right.type === 'number') type = 'number';
  else if ((op === '+' || op === '-') && left.type === 'date' && right.type === 'number') type = 'date';
  else if (op === '-' && left.type === 'date' && right.type === 'date') type = 'number';
  else throw new RuleError('type', { operator: op });
  return { tag: 'bin', type, op, left, right };
}

function functionType(name: string, args: Node[]): RuleType {
  const need = (index: number, expected: RuleType) => {
    if (args[index].type !== expected) throw new RuleError('type', { name, position: index + 1 });
  };
  if (['round', 'abs', 'min', 'max'].includes(name)) {
    args.forEach((_, i) => need(i, 'number'));
    return 'number';
  }
  if (name === 'add_days') {
    need(0, 'date');
    need(1, 'number');
    return 'date';
  }
  if (name === 'days_between') {
    need(0, 'date');
    need(1, 'date');
    return 'number';
  }
  return 'text';
}

export function compileFormula(source: string, types: Record<string, RuleType>): Node {
  const tokens = tokenize(source);
  const parser = new Parser(tokens, types);
  const node = parser.expression(0);
  if (parser.index !== tokens.length) throw new RuleError('syntax', { token: String(parser.peek()[1]) });
  return node;
}

/** Die Felder, die ein Ausdruck liest. */
export function fieldsOf(node: Node): Set<string> {
  switch (node.tag) {
    case 'field':
      return new Set([node.name]);
    case 'neg':
      return fieldsOf(node.operand);
    case 'bin':
      return new Set([...fieldsOf(node.left), ...fieldsOf(node.right)]);
    case 'call':
      return new Set(node.args.flatMap((a) => [...fieldsOf(a)]));
    default:
      return new Set();
  }
}

const finite = (value: number | null) =>
  value === null || !Number.isFinite(value) || Math.abs(value) > RULE_LIMITS.number ? null : value;

const whole = (value: number | null) =>
  value === null || !Number.isFinite(value) || Math.abs(value) > RULE_LIMITS.days ? null : roundHalfAway(value, 0) + 0;

const inRange = (days: number) => (days >= 1 && days <= MAX_ORDINAL ? days : null);

export function evaluate(node: Node, record: Record<string, unknown>): string | number | null {
  const value = valueOf(node, record);
  if (node.type === 'date') return dateText(value as number | null);
  if (node.type === 'number') return finite(value as number | null);
  if (typeof value === 'string' && value.length > RULE_LIMITS.textResult) return value.slice(0, RULE_LIMITS.textResult);
  return value as string | null;
}

function valueOf(node: Node, record: Record<string, unknown>): string | number | null {
  switch (node.tag) {
    case 'num':
    case 'str':
      return node.value;
    case 'field': {
      const raw = record[node.name];
      if (isEmptyValue(raw)) return null;
      if (node.type === 'number') return asNumber(raw);
      if (node.type === 'date') return asDate(raw);
      return typeof raw === 'string' ? raw : String(raw);
    }
    case 'neg': {
      const value = valueOf(node.operand, record) as number | null;
      return value === null ? null : -value;
    }
    case 'bin':
      return binaryValue(node, record);
    case 'call':
      return callValue(node, record);
  }
}

function binaryValue(node: Extract<Node, { tag: 'bin' }>, record: Record<string, unknown>): number | null {
  const left = valueOf(node.left, record) as number | null;
  const right = valueOf(node.right, record) as number | null;
  if (left === null || right === null) return null;
  if (node.left.type === 'date' && node.right.type === 'number') {
    const days = whole(right);
    if (days === null) return null;
    return inRange(node.op === '+' ? left + days : left - days);
  }
  if (node.op === '+') return finite(left + right);
  if (node.op === '-') return finite(left - right);
  if (node.op === '*') return finite(left * right);
  if (right === 0) return null;
  return finite(left / right);
}

function callValue(node: Extract<Node, { tag: 'call' }>, record: Record<string, unknown>): string | number | null {
  const values = node.args.map((arg) => valueOf(arg, record));
  if (node.name === 'concat') {
    let out = '';
    for (const [i, value] of values.entries()) {
      if (value === null) continue;
      const type = node.args[i].type;
      out += type === 'number' ? numberText(value as number) : type === 'date' ? (dateText(value as number) ?? '') : (value as string);
      if (out.length > RULE_LIMITS.textResult) break;
    }
    return out;
  }
  if (values.some((v) => v === null)) return null;
  const nums = values as number[];
  switch (node.name) {
    case 'round': {
      let digits = 0;
      if (nums.length === 2) {
        const d = whole(nums[1]);
        if (d === null || d < 0 || d > 6) return null;
        digits = d;
      }
      return finite(roundHalfAway(nums[0], digits));
    }
    case 'abs':
      return Math.abs(nums[0]);
    case 'min':
      return Math.min(...nums);
    case 'max':
      return Math.max(...nums);
    case 'add_days': {
      const days = whole(nums[1]);
      return days === null ? null : inRange(nums[0] + days);
    }
    case 'days_between':
      return nums[1] - nums[0];
  }
  return null;
}

/** Ausrechnen, ohne zu werfen - ein Ausdruck, der nicht passt, ist leer. */
export function formulaValue(source: string, types: Record<string, RuleType>, record: Record<string, unknown>) {
  try {
    return evaluate(compileFormula(source, types), record);
  } catch {
    return null;
  }
}

/** Prüfen für den Editor: `null` heißt in Ordnung, sonst der Fehler. */
export function formulaProblem(source: string, types: Record<string, RuleType>): RuleError | null {
  try {
    compileFormula(source, types);
    return null;
  } catch (e) {
    return e instanceof RuleError ? e : new RuleError('syntax');
  }
}
