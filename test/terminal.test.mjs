// VS Code's terminal reads fonts with this library, not with the system's text engine.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';
import fontLigatures from 'font-ligatures';

const rules = fs.readFileSync(new URL('../rules.txt', import.meta.url), 'utf8')
  .split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')).map((l) => l.replace(/\*$/, ''));

for (const file of fs.readdirSync(new URL('../fonts/', import.meta.url)).filter((f) => f.endsWith('.ttf'))) {
  test(`${file} works in the terminal's font reader`, async () => {
    const data = fs.readFileSync(new URL(`../fonts/${file}`, import.meta.url));
    const font = await fontLigatures.loadBuffer(data.buffer.slice(data.byteOffset, data.byteOffset + data.length));
    const changed = (text) => {
      const { inputGlyphs, outputGlyphs } = font.findLigatures(text);
      return [...text].filter((_, i) => inputGlyphs[i] !== outputGlyphs[i]).join('');
    };
    for (const rule of rules) assert.equal(changed(`x; ${rule} y`), rule);
    for (const safe of ['npm run build && git status', 'git push --force-with-lease', 'rm -r build', 'ls | shuf']) assert.equal(changed(safe), '');
  });
}
