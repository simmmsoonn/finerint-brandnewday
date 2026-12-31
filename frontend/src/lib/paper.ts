/** Turns a stored page's text into paragraphs and table rows, with the quote marked. */
export type Piece = { text: string; marked: boolean };
export type Block = { kind: "text"; pieces: Piece[] } | { kind: "table"; rows: Piece[][][] };

/** The backend counts whole characters. JavaScript counts some, such as emoji, as two. */
export function place(text: string, index: number): number {
  if (!/[\ud800-\udbff]/.test(text)) return index;
  let units = 0;
  let count = 0;
  for (const character of text) {
    if (count++ === index) break;
    units += character.length;
  }
  return units;
}

export function paperBlocks(text: string, quoteStart?: number | null, quoteEnd?: number | null): Block[] {
  const [from, to] = quoteStart == null || quoteEnd == null ? [-1, -1] : [place(text, quoteStart), place(text, quoteEnd)];
  const cut = (start: number, end: number): Piece[] => {
    const [a, b] = [Math.max(start, from), Math.min(end, to)];
    if (a >= b) return [{ text: text.slice(start, end), marked: false }];
    return [{ text: text.slice(start, a), marked: false }, { text: text.slice(a, b), marked: true }, { text: text.slice(b, end), marked: false }].filter((piece) => piece.text);
  };
  const blocks: Block[] = [];
  let start = 0;
  for (const line of text.split("\n")) {
    const end = start + line.length;
    if (/(^|\s)\|(\s|$)/.test(line)) {
      const cells: Piece[][] = [];
      let at = start;
      for (const cell of line.split("|")) {
        const skipped = cell.length - cell.trimStart().length;
        cells.push(cut(at + skipped, at + skipped + cell.trim().length));
        at += cell.length + 1;
      }
      const last = blocks.at(-1);
      if (last?.kind === "table") last.rows.push(cells);
      else blocks.push({ kind: "table", rows: [cells] });
    } else if (line.trim()) blocks.push({ kind: "text", pieces: cut(start, end) });
    start = end + 1;
  }
  return blocks;
}

/** True for a cell that holds a number, which stands on the right. */
export const isNumber = (pieces: Piece[]) => /^[-(]?\s*(?:RMB|HK\$|US\$|\$)?\s*[\d][\d,.\s]*[)%x]*$|^[-–—]$/.test(pieces.map((piece) => piece.text).join("").trim());
