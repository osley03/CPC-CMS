import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const directory = mkdtempSync(join(tmpdir(), 'icpcms-e2e-'));
const python = process.env.ICPCMS_TEST_PYTHON ||
  resolve(process.platform === 'win32' ? '../.venv/Scripts/python.exe' : '../.venv/bin/python');
const apiPort = process.env.ICPCMS_API_PORT || "8000";
const uiPort = process.env.ICPCMS_UI_PORT || "5173";
const origin = "http://127.0.0.1:" + uiPort;
const options = {
  cwd: resolve('../backend'),
  env: { ...process.env, DJANGO_DEBUG: '1', DJANGO_TRUSTED_ORIGINS: origin, ICPCMS_PUBLIC_URL: origin, ICPCMS_DEV_DB: join(directory, 'test.sqlite3'),
    ICPCMS_EVIDENCE_DIR: join(directory, 'evidence'), POSTGRES_HOST: '' },
  stdio: 'inherit',
};
for (const args of [['migrate', '--noinput'], ['seed_demo']]) {
  const result = spawnSync(python, ['manage.py', ...args], options);
  if (result.error || result.status !== 0) {
    if (result.error) console.error(result.error);
    process.exit(result.status || 1);
  }
}
const server = spawn(python, ['manage.py', 'runserver', '127.0.0.1:' + apiPort, '--noreload'], options);
for (const signal of ['SIGTERM', 'SIGINT']) {
  process.on(signal, () => server.kill(signal));
}
server.on('exit', code => process.exit(code ?? 0));
