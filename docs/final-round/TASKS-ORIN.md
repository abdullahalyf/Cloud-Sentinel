# Orin's final-round task

## OR-1 Summarize team pull requests

Help Taseen see what teammates submitted and which PRs need his attention. Give your agent the prompt below, skim the report, and send it to Taseen in chat. Do one pass when Taseen asks for a status update.

## Copy this prompt into your agent

Work on OR-1. Read the final-round README and Git workflow. Use GitHub in read-only mode. Review open and merged feature PRs targeting final-dev in Taseen's fork, irfanulhoquetaseen/Cloud-Sentinel. Skip planning and workflow-only PRs. Include mixed PRs when they deliver a feature.

For each PR, give Taseen one row with the PR number and link, author, one sentence about what changed, and whether it is open or already merged. Check these five required jobs individually on GitHub: test, adapters, compose, secrets, and folder-guard. Record each as passed, failed, pending, skipped, or unavailable. Add a brief note if a failed or missing check needs attention. Include any reported benchmark only if the PR gives a source. Identify the commit you checked when GitHub shows it.

Return the report in chat with the date checked. If there are no feature PRs, say so. If you cannot see GitHub checks, mark them unavailable. Leave merge and release decisions to Taseen. Keep the repository, PRs, and live demo untouched.

[View pull requests on Taseen's fork](https://github.com/irfanulhoquetaseen/Cloud-Sentinel/pulls?q=base%3Afinal-dev)
