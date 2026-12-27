/**
 * A small Markdown reader for the answers of the personal trainer.
 *
 * It covers what language models write in a training plan: headings, lists,
 * tables, rules, bold, italic and code. Everything else stays plain text, and
 * nothing is ever turned into HTML.
 */

export type InlineStyle = 'plain' | 'bold' | 'italic' | 'code';

export interface Inline {
  style: InlineStyle;
  text: string;
}

export type Block =
  | { type: 'heading'; level: number; content: Inline[] }
  | { type: 'item'; marker: string; indent: number; content: Inline[] }
  | { type: 'table'; header: Inline[][]; rows: Inline[][][] }
  | { type: 'rule' }
  | { type: 'paragraph'; content: Inline[] };

const INLINE = /\*\*(.+?)\*\*|`([^`]+)`|\*([^\s*](?:[^*]*[^\s*])?)\*/g;
const TABLE_DIVIDER = /^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$/;

export function parseInline(text: string): Inline[] {
  const parts: Inline[] = [];
  const add = (style: InlineStyle, value: string) => {
    if (value) parts.push({ style, text: value });
  };
  let end = 0;
  for (const match of text.matchAll(INLINE)) {
    add('plain', text.slice(end, match.index));
    if (match[1] !== undefined) add('bold', match[1]);
    else if (match[2] !== undefined) add('code', match[2]);
    else add('italic', match[3]);
    end = match.index + match[0].length;
  }
  add('plain', text.slice(end));
  return parts;
}

function parseCells(line: string): Inline[][] {
  return line
    .trim()
    .replace(/^\||\|$/g, '')
    .split('|')
    .map((cell) => parseInline(cell.trim()));
}

export function parseMarkdown(source: string): Block[] {
  const lines = source.split(/\r?\n/);
  const blocks: Block[] = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const text = line.trim();
    if (text === '') continue;

    const next = lines[i + 1]?.trim() ?? '';
    if (text.includes('|') && next.includes('|') && TABLE_DIVIDER.test(next)) {
      const header = parseCells(text);
      const rows: Inline[][][] = [];
      i += 2;
      while (i < lines.length && lines[i].includes('|')) {
        rows.push(parseCells(lines[i]));
        i++;
      }
      i--;
      blocks.push({ type: 'table', header, rows });
      continue;
    }

    const heading = text.match(/^(#{1,6})\s+(.*?)\s*#*$/);
    if (heading) {
      blocks.push({
        type: 'heading',
        level: heading[1].length,
        content: parseInline(heading[2]),
      });
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(text)) {
      blocks.push({ type: 'rule' });
      continue;
    }

    const item = line.match(/^(\s*)(?:[-*+]|(\d+)[.)])\s+(.*)$/);
    if (item) {
      blocks.push({
        type: 'item',
        marker: item[2] ? `${item[2]}.` : '•',
        indent: Math.min(
          3,
          Math.floor(item[1].replace(/\t/g, '  ').length / 2)
        ),
        content: parseInline(item[3]),
      });
      continue;
    }

    blocks.push({ type: 'paragraph', content: parseInline(text) });
  }
  return blocks;
}
