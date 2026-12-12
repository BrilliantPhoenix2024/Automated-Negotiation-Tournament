# Project limitations

- The project is a sequential, in-process multi-agent simulation. It
  has no networking, processes per agent, or distributed fault tolerance.
  Reservation data is hidden by the policy interface. Python code
  sharing the process can still introspect objects.
- Round deadlines limit completed protocol turns. They cannot forcibly
  interrupt a policy callable that does not return.
- The model negotiates one price with synthetic reservation values and
  linear utility functions. Conclusions apply to the tested scenarios
  and strategy parameters.
- Common random seeds support controlled comparisons. Deterministic
  repetitions under identical conditions do not supply independent
  stochastic observations. Descriptive effects of opening order and seed
  variation do not establish statistical significance.
- Jain fairness measures equality of positive monetary gains. It remains
  undefined for disagreements and zero-gain agreements. Equal monetary
  gains can correspond to different normalized utilities.
- The runner keeps records and histories in memory. Generated outputs
  can be large. Use distinct output directories for concurrent runs.
- The Python 3.11 minimum has not been empirically validated. Phase 08
  evidence covers Windows and CPython 3.13.16.
- The optional LLM negotiator is outside scope. The final academic
  report, presentation, and examination preparation remain Phase 09 work.
