/**
 * Whether a markdown string needs block rendering: more than one paragraph, a
 * list, or a fenced code block. A capstone brief has all three, and rendering it
 * inline (inside a <p>) would merge its paragraphs and nest a list or a <pre>
 * inside a paragraph, which is invalid HTML.
 */
const BLOCKS = /\n\s*\n|^\s*(?:[-*]|\d+\.)\s|^\s*```/m;

export const hasBlocks = (text: string): boolean => BLOCKS.test(text);
