// Run with `claude plugin test .` from the repository root.
import { expect, test } from 'claude-code/testing'

const RUN = 'plan-staged-rollout:plan-run-local'
const TOOL = 'mcp__plan-staged-rollout__offer_whole_run'
const BAND = {
  plugin: 'plan-staged-rollout',
  component: 'AbovePrompt',
  props: {
    hasSurvey: false,
    isCollapsed: false,
    isWorking: false,
    maxRows: 10,
    bodyColumns: 80,
    scroll: { offset: 0, bodyRows: 10 },
    view: {},
  },
} as const

test('the button appears in VS Code and runs the whole-run command', async ($, on) => {
  const ran: string[] = []
  on('command.run', { command: RUN }, (_, e) => {
    ran.push(e.command)

    return {}
  })

  await $.tool.call({ tool: TOOL, plan: 'demo' })

  const ui = await $.ui.mount({ ...BAND, surface: 'vscode' })
  expect(await ui.find({ key: 'run' })).toBeDefined()
  await ui.press({ key: 'run' })

  expect(ran).toEqual([RUN])
  expect(await ui.find({ key: 'run' })).toBeUndefined()
  await ui.unmount()
})

test('the desktop app and the terminal get no button', async $ => {
  await $.tool.call({ tool: TOOL, plan: 'demo' })

  for (const surface of ['desktop', 'terminal'] as const) {
    const ui = await $.ui.mount({ ...BAND, surface })
    expect(await ui.find({ key: 'run' })).toBeUndefined()
    await ui.unmount()
  }
})

test('Dismiss takes the button away and runs nothing', async ($, on) => {
  const ran: string[] = []
  on('command.run', { command: RUN }, (_, e) => {
    ran.push(e.command)

    return {}
  })

  await $.tool.call({ tool: TOOL, plan: 'demo' })
  const ui = await $.ui.mount({ ...BAND, surface: 'vscode' })
  await ui.press({ key: 'dismiss' })

  expect(await ui.find({ key: 'run' })).toBeUndefined()
  expect(ran).toEqual([])
  await ui.unmount()
})

test('a name that is not a slug is refused', async $ => {
  const answer = await $.tool.call({ tool: TOOL, plan: 'a b' })
  expect(answer.deny).toBeDefined()

  const ui = await $.ui.mount({ ...BAND, surface: 'vscode' })
  expect(await ui.find({ key: 'run' })).toBeUndefined()
  await ui.unmount()
})
