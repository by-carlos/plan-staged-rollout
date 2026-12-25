// The whole-run offer in the VS Code extension. The desktop app gets a card at
// a stage's end; VS Code has none, so this draws a button above the prompt box
// that runs /plan-run-local. `skills/staged-rollout/references/next-stage-cards.md` and
// `commands/plan-stages.md` call the tool where they would make the card.
import type { Register } from 'claude-code'

const RUN = 'plan-staged-rollout:plan-run-local'
const NAME = 'offer_whole_run'
const TOOL = 'mcp__plan-staged-rollout__offer_whole_run'

export const register: Register = on => {
  // The plan the button is offered for, or null for no button.
  let plan: string | null = null

  // Only the VS Code extension gets the tool, so no other session lists it.
  on('session.start', async ($, e, next) => {
    if ((await $.env.get('CLAUDE_CODE_ENTRYPOINT')) === 'claude-vscode') {
      await $.tool.register({
        name: NAME,
        description:
          'Put a "Run to the end" button for a staged-rollout plan above the ' +
          'prompt box. Call it only where the plan-stages or stage-run ' +
          'command says to offer the whole run.',
        inputSchema: {
          type: 'object',
          properties: {
            plan: { type: 'string', description: 'The plan slug, without "plan-".' },
          },
          required: ['plan'],
        },
        isDeferred: false,
      })
    }

    return next(e)
  })

  // Answered here, not at tool.run, so drawing a button asks for no permission.
  on('tool.call', { tool: TOOL }, async ($, e) => {
    const slug = 'plan' in e ? String(e.plan) : ''
    if (!/^[A-Za-z0-9._-]{1,80}$/.test(slug)) {
      return { deny: 'plan must be the plan slug: letters, digits, ".", "_" or "-".' }
    }
    plan = slug
    $.ui.invalidate('ui.render')

    return { result: 'The button is above the prompt box.' }
  })

  // Typed by hand or pressed, the offer has been taken.
  on('command.run', { command: RUN }, ($, e, next) => {
    plan = null
    $.ui.invalidate('ui.render')

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, ($, e, next) => {
    if (e.surface !== 'vscode' || plan === null || e.props.hasSurvey) {
      return next(e)
    }
    const { Box, Button, Text } = $.ui.resolve(e)
    const close = () => {
      plan = null
      $.ui.invalidate('ui.render')
    }

    return (
      <Box gap="sm">
        <Text>Run every remaining stage of plan-{plan} from this session.</Text>
        <Button
          key="run"
          label="Run to the end"
          onPress={async () => {
            const offered = plan
            close()
            try {
              await $.command.run({ command: RUN })
            } catch {
              plan = offered
              $.ui.invalidate('ui.render')
              $.ui.toast(`Could not start it. Type /${RUN} instead.`)
            }
          }}
        />
        <Button key="dismiss" label="Dismiss" onPress={close} />
      </Box>
    )
  })
}
