import { describe, expect, it } from 'vitest';
import { parseInline, parseMarkdown } from './trainer-markdown';

const plain = (text: string) => [{ style: 'plain', text }];

describe('parseInline', () => {
  it('finds bold, italic and code inside a sentence', () => {
    expect(parseInline('Run **easy** for *30 min* at `Z2`.')).toEqual([
      { style: 'plain', text: 'Run ' },
      { style: 'bold', text: 'easy' },
      { style: 'plain', text: ' for ' },
      { style: 'italic', text: '30 min' },
      { style: 'plain', text: ' at ' },
      { style: 'code', text: 'Z2' },
      { style: 'plain', text: '.' },
    ]);
  });

  it('leaves multiplication and unfinished marks alone', () => {
    expect(parseInline('3 * 10 * 2')).toEqual(plain('3 * 10 * 2'));
    expect(parseInline('**not closed')).toEqual(plain('**not closed'));
  });
});

describe('parseMarkdown', () => {
  it('reads headings, lists and rules', () => {
    expect(
      parseMarkdown('## Week 1\n\n1. Squat\n   - 3 sets\n---\nRest')
    ).toEqual([
      { type: 'heading', level: 2, content: plain('Week 1') },
      { type: 'item', marker: '1.', indent: 0, content: plain('Squat') },
      { type: 'item', marker: '•', indent: 1, content: plain('3 sets') },
      { type: 'rule' },
      { type: 'paragraph', content: plain('Rest') },
    ]);
  });

  it('reads a table and carries on after it', () => {
    expect(
      parseMarkdown('| Day | Session |\n|---|:---:|\n| Mon | **Run** |\nDone')
    ).toEqual([
      {
        type: 'table',
        header: [plain('Day'), plain('Session')],
        rows: [[plain('Mon'), [{ style: 'bold', text: 'Run' }]]],
      },
      { type: 'paragraph', content: plain('Done') },
    ]);
  });

  it('keeps HTML as text', () => {
    expect(parseMarkdown('<img src=x onerror=alert(1)>')).toEqual([
      { type: 'paragraph', content: plain('<img src=x onerror=alert(1)>') },
    ]);
  });
});
