# Codex Stop-Hook Mailbox

This repository includes an experimental file mailbox for independently launched Codex workers.
It uses the official `Stop` hook continuation mechanism; it is not a scheduler or a permanent
background loop.

## Start A Worker

The role is explicit so the coordinator session is unaffected:

```bash
CONNECTPLAY_AGENT_ROLE=cuda codex -C /tmp/connectplay-cuda-worktree
CONNECTPLAY_AGENT_ROLE=neural codex -C /tmp/connectplay-neural-worktree
CONNECTPLAY_AGENT_ROLE=lean codex -C /tmp/connectplay-lean-worktree
```

Review and trust the project hook once with `/hooks`. For a disposable test invocation only,
`--dangerously-bypass-hook-trust` can bypass that review.

When a worker is about to finish a turn, the hook waits up to 15 seconds for one message. A received
message becomes a new continuation prompt. If no message arrives, the worker exits normally; writing
to its inbox later does not wake it.

## Send A Message

Run from the repository root:

```bash
python3 .codex/hooks/stop_mailbox.py send cuda - \
  --expected-head abc123 \
  --ownership 'src/connectplay/inference_*.py tests/test_inference_*.py' \
  --acceptance 'pytest -q tests/test_inference_runtime.py' <<'EOF'
Fix the startup cancellation race and commit the verified result.
EOF
```

Inspect queue counts with:

```bash
python3 .codex/hooks/stop_mailbox.py status
```

Set `CONNECTPLAY_MAILBOX_ROOT` to override the default
`/tmp/connectplay-codex-mailbox`. Set `CONNECTPLAY_MAILBOX_WAIT_SECONDS` between 0 and 25 to change
the bounded long-poll interval. Messages are atomically moved through `inbox`, `processing`, and
`delivered`; malformed messages go to `rejected`.
