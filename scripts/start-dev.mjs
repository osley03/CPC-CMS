import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = new URL('../', import.meta.url);
const backend = fileURLToPath(new URL('backend/', root));
const frontend = fileURLToPath(new URL('frontend/', root));
const vite = fileURLToPath(new URL('frontend/node_modules/vite/bin/vite.js', root));
const defaultPython = process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python';
const python = process.env.ICPCMS_TEST_PYTHON || fileURLToPath(new URL(defaultPython, root));
const apiPort = process.env.ICPCMS_API_PORT || '8000';
const uiPort = process.env.ICPCMS_UI_PORT || '5173';
for (const port of [apiPort, uiPort]) {
  if (!/^\d{1,5}$/.test(port) || Number(port) < 1024 || Number(port) > 65535) throw new Error('Invalid development port.');
}
const origin = 'http://127.0.0.1:' + uiPort;
const env = { ...process.env, DJANGO_DEBUG: '1', ICPCMS_API_PORT: apiPort, ICPCMS_PUBLIC_URL: origin,
  DJANGO_TRUSTED_ORIGINS: [origin, 'http://localhost:' + uiPort].join(',') };
if (!existsSync(vite)) throw new Error('Run npm ci in frontend before starting ICPCMS.');
for (const args of [['migrate', '--noinput'], ['seed_demo']]) {
  const result = spawnSync(python, ['manage.py', ...args], { cwd: backend, env, stdio: 'inherit' });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}
const django = spawn(python, ['manage.py', 'runserver', '127.0.0.1:' + apiPort, '--noreload'],
  { cwd: backend, env, stdio: 'inherit' });
const ui = spawn(process.execPath, [vite, '--host', '127.0.0.1', '--port', uiPort, '--strictPort'],
  { cwd: frontend, env, stdio: 'inherit' });
let stopping = false;
function stop(code) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of [django, ui]) if (child.exitCode === null) child.kill();
}
for (const child of [django, ui]) {
  child.on('exit', code => stop(code ?? 1));
  child.on('error', error => { console.error(error); stop(1); });
}
process.on('SIGINT', () => stop(0));
process.on('SIGTERM', () => stop(0));
