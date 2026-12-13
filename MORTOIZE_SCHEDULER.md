# Original WotLK scheduler maintenance

The December 6 FIFO/1024 revision was completed on a historical proposal branch,
while our December 10 default-branch preservation imported the earlier installed
64-callback/2 ms overlay. This change completes the integration into our own fork.

The scheduler preserves normal finite zero-delay chains in the same update,
equal-time FIFO ordering, nil arguments, cancellation, countdowns, zone/module
updates and the original callback-error and negative-delay semantics. Only due
work beyond 1024 completed callbacks is deferred. This is a fail-safe, not a
2 ms frame-time guarantee; one running callback cannot be preempted.

Our optional `DBMScheduler.MortoizeStability` diagnostics retain their existing
numeric fields. `budgetYields` now counts fail-safe backlog deferrals;
`policy = "same-update-failsafe"` and `maxTasksPerUpdate = 1024` identify the policy.

Validation: `python -B -m unittest discover -s tests -p 'test_*.py' -v`.
The focused scheduler tests include 1/64/65/1023/1024/1025 task boundaries,
same-update order, FIFO after cancellation/cache reuse, overload recovery,
bounded self-rescheduling, nil arguments, errors, countdowns and diagnostics.

No upstream pull request is created or modified. Native original-WotLK encounter
timing and performance acceptance remain separate from offline replay. This
source change alone does not install files into the game or create a release.
