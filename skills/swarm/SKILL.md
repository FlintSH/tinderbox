---
name: swarm
description: Use when the user asks to swarm a task, run a swarm, use /swarm, or parallelize as much as possible. Also applies to equivalent requests for maximum parallelism. Skip ordinary delegation, discussion of swarms, quoted examples and opt-outs.
---

# Swarm

Keep every useful, independent piece of the user's task moving at once. Preserve the host's usual provider and model selection. Follow explicit user limits and the host's delegation, isolation and permission rules.

## Find the available parallelism

- Inventory concrete outputs, dependencies and shared resources. Start known independent work while discovery continues. A first pass of “frontend, backend, tests, review” is a list of areas. Split each area again by independently verifiable outcome.
- For each proposed assignment, ask whether two people could start parts of it now, return useful results separately and avoid blocking each other. If so, split again. Stop at a coherent result someone can check. Keep trivial operations together when dispatch and reconciliation would cost more than doing them.
- Separate the part that actually has to wait. A shared API decision can block wiring while fixtures, characterization tests and consumer inventories proceed. Revisit the split as soon as a decision lands or new work appears.
- Track scope, owner, dependencies, status and evidence in one compact ledger. Give each worker the necessary context, precise output, allowed writes, exclusions and a concrete check. Include relevant decisions in the brief when the child starts without conversation history.

## Choose the worker count

Estimate the fastest useful split before choosing a count. Compare the time until the last required result is integrated at different widths. Include startup, repeated context loading, local resource contention and integration overhead. Group similar short items when extra workers would save little elapsed time. Split slow groups that would leave everyone waiting.

For example, if 20 workers handling four changes each finish almost as quickly as 80 handling one each, use 20. If 80 long independent checks would otherwise take four rounds, propose 80. The same reasoning can justify 3, 50, 100 or more. Never treat an example, an initial set of roles or a familiar pool size as the target.

## Ask once above 20 concurrent workers

Count all concurrent workers across every delegation route and depth, including leads and reviewers. Exclude only the root coordinator. Count pending launches against capacity until they resolve. Completed workers free slots. A hundred launches over time at a peak of 20 need no approval.

When more than 20 at once would materially help, start up to 20 immediately and use the host's ask tool once for the whole task. For example, “I can run 60 independent checks at once. Allow more than 20 concurrent workers for this task, including work discovered later?” Keep working within 20 while waiting. If the tool is unavailable, ask directly. Silence leaves the limit in place.

Approval lifts this threshold for the rest of the current task, including later discoveries. Honor any narrower answer. If declined, keep refilling within the limit without asking again. Carry the decision across handoffs. A clear prior authorization for this task counts. A generic request to swarm alone does not waive the threshold.

Keep scheduling details internal. Skip routine headcounts, launch plans and utilization reports. Surface decisions the user needs to make, meaningful blockers and the verified outcome.

## Dispatch continuously

Use the host's supported delegation mechanisms. Where native slots and additional delegated tasks coexist, use the additional route for overflow according to host instructions. A native pool of four including the parent leaves three native workers. It says nothing about the capacity of the other route. Never substitute unrelated top-level threads.

Issue independent launches without waiting for each result. Distinguish a per-call batch size from a concurrency limit. On a real capacity limit, queue remaining work, prioritize tasks that unblock others and refill capacity as completions arrive. Follow the host's completion protocol. Keep unrelated work running through a slow result or a failed assignment.

Limit heavy local operations separately. Two available browser sessions can serve a much larger group of agents preparing cases, inspecting code or analyzing results. Coordinate ports, fixtures, build directories and other mutable resources as carefully as source files.

## Coordinate ownership and finish

- Use judgment about direct dispatch, team leads and further delegation where supported. Share the same task-wide limits and ownership map at every level. Reserve capacity before handing out spawning authority so independent leads cannot count the same slot twice. A worker receiving a swarm brief inherits its assignment, not an instruction to launch a whole new swarm.
- Give each shared file or mutable resource one writer at a time across the swarm. For twelve changes to one registry, one owner integrates the entries while others prepare proposed changes, inspect callers or write separate tests. Follow repository isolation rules. Separate checkouts still need an owner for the combined result.
- For a difficult bug, use judgment about whether competing hypotheses, independent reproduction, second opinions or a focused investigation will help. A single safe writer leaves room for parallel analysis. Avoid creating jobs just to raise the count.
- Reconcile completed work as it arrives. Before reassigning a failed or stalled write, confirm the previous writer has stopped and inspect partial changes. Resolve disagreements against evidence, check the combined result against the original request and report gaps. The coordinator owns final verification.
