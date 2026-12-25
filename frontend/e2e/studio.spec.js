import { test, expect } from '@playwright/test'
import { preview } from 'vite'
import { readFile } from 'node:fs/promises'

test('网关子路径下试听与下载复用同一合成结果', async ({ page }) => {
  const wav = Buffer.alloc(8044)
  wav.write('RIFF')
  wav.writeUInt32LE(wav.length - 8, 4)
  wav.write('WAVEfmt ', 8)
  Buffer.from('1000000001000100401f0000803e00000200100064617461', 'hex').copy(wav, 16)
  wav.writeUInt32LE(wav.length - 44, 40)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let jobs = 0
  const asset = { id: 'clip', voice: 'test', title: '测试', bytes: wav.length }
  const server = await preview({ preview: { host: '127.0.0.1', port: 4173, strictPort: true }, plugins: [{
    name: 'mock-studio',
    configurePreviewServer(server) {
      server.middlewares.use('/app/mimotts/api', (request, response) => {
        request.resume()
        const path = request.url.slice(1).split('?')[0]
        if (path === 'assets/clip/audio')
          return response.writeHead(200, { 'Content-Type': 'audio/wav' }).end(wav)
        if (path === 'jobs' && request.method === 'POST') {
          jobs++
          return response.end(JSON.stringify({ id: 'one', state: 'running' }))
        }
        const responses = {
          session: { configured: true, csrf: 'mock', voices: [] },
          assets: jobs ? [asset] : [],
          'jobs/one': { id: 'one', state: 'completed', assetId: asset.id }
        }
        response.end(JSON.stringify(responses[path] ?? []))
      })
    }
  }]
  })
  try {
    await page.goto('http://127.0.0.1:4173/app/mimotts/')
    await page.getByLabel('多行语音脚本').fill('你好，世界！')
    await page.getByRole('button', { name: /生成语音/ }).click()
    await page.getByLabel('浏览器音频试听').evaluate(audio => audio.play())
    const download = page.waitForEvent('download')
    await page.getByText('↓ 下载 WAV').click()
    expect(await readFile(await (await download).path())).toEqual(wav)
    expect(jobs).toBe(1)
    expect(errors).toEqual([])
  } finally { await server.close() }
})
