// Server-only: reads the JSON written by `python -m meridian.publish` at build time.
import fs from 'node:fs'
import path from 'node:path'

const DATA_DIR = path.join(process.cwd(), 'public', 'data')

export function readData<T>(rel: string): T | null {
  try {
    return JSON.parse(fs.readFileSync(path.join(DATA_DIR, rel), 'utf-8')) as T
  } catch {
    return null
  }
}
