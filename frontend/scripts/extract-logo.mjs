import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const dir = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(dir, '../src/preview/prototypeScript.reference.js');
const out = path.join(dir, '../src/assets/projectTrackLogo.ts');
const s = fs.readFileSync(src, 'utf8');
const m =
  s.match(/<img src="(data:image\/png;base64,[^"]+)"/) ||
  s.match(/PROJECT_TRACK_LOGO.*?"(data:image[^"]+)"/);
if (!m) {
  console.error('logo not found');
  process.exit(1);
}
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, `export const PROJECT_TRACK_LOGO_DATA_URL = ${JSON.stringify(m[1])};\n`);
console.log('wrote', out, m[1].length);