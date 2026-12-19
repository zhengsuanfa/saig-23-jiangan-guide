import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// Real spoken audio for the fake microphone: macOS `say` -> 16 kHz WAV. Chrome loops this file as mic input.
export default async function globalSetup() {
  const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../test-results/fixtures')
  fs.mkdirSync(dir, { recursive: true })
  const make = (name: string, voice: string, text: string) => {
    const aiff = path.join(dir, `${name}.aiff`)
    const wav = path.join(dir, `${name}.wav`)
    execFileSync('say', ['-v', voice, '-o', aiff, text])
    execFileSync('afconvert', ['-f', 'WAVE', '-d', 'LEI16@16000', aiff, wav])
    fs.rmSync(aiff)
  }
  make('mic-zh', 'Tingting', '巴公房子是哪一年建成的')
  const base = process.env.E2E_BASE_URL || 'http://127.0.0.1:6123'
  const r = await fetch(`${base}/api/v1/ready`)
  if (!r.ok) throw new Error(`test stack not ready at ${base}`)
  const ready = await r.json()
  if (ready.env !== 'test') throw new Error(`E2E must run against APP_ENV=test, got ${ready.env}`)
}
