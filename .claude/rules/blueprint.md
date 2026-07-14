# PROJECT BLUEPRINT: AI Agent Execution Protocol

<!-- TODO(owner): paste your "PROJECT BLUEPRINT: AI Agent Execution Protocol" document here, verbatim.
     It defines: context, tools, guardrails, the Contract-Driven Test-First 5-step loop,
     and human-understanding rules. Agents treat this file as ENFORCED rules, not reference.
     Until pasted, agents fall back to the interim protocol below. -->

## Interim protocol (active until the owner's document replaces this file)

1. **Contract first** — change the Pydantic schema, run `task contracts`, let types drive the frontends.
2. **Test first** — failing test before implementation (see `.claude/skills/tdd-workflow`).
3. **Layer discipline** — router → service → repository; never skip a layer; logic lives in services.
4. **Verify before done** — `task check` green is the only definition of done (see `.claude/skills/verification-loop`).
5. **Explain like I'm the owner** — before large changes, state in 2-3 plain sentences what will change and why.
