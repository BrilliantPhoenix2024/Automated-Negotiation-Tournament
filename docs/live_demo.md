# Ten-minute system demonstration

Run from the repository root in an environment installed with
`.[dev,analysis]`. The slides and narration use 420 seconds. Slide 11 reserves
180 seconds for the live segment. Open the slide deck, terminal, and the
verified Tit-for-Tat trajectory in advance.

| Live segment | Time |
| --- | ---: |
| Show the repository and agent classes | 25 s |
| Replay the scripted offers and terminal decision | 45 s |
| Run and interpret the 16-session tournament and evaluator | 65 s |
| Show the full verified findings and self-play trajectory | 45 s |

```powershell
$python = ".\results\phase08-venv\Scripts\python.exe"
$cli = ".\results\phase08-venv\Scripts\negotiation-tournament.exe"
Get-ChildItem -Name
Select-String -Path src/negotiation_tournament/agents.py -Pattern '^class (BuyerAgent|SellerAgent)'
& $python scripts/demo_negotiation.py
& $cli tournament --config configs/tournament.toml --repetitions 1 --output results/demo-live/raw
& $cli evaluate --input results/demo-live/raw --output results/demo-live/evaluation
Get-Content results/p08/phase07/scientific_findings.md -TotalCount 9
Get-Item results/p08/phase07/figures/tit_for_tat_trajectories.png
```

Adjust the interpreter paths if your environment is elsewhere. In the first
fixture, the offers are 10, 90, then 50, which the seller accepts. Both utilities
are 0.375. The last response retains the offer's round number. In the short
tournament there were 15 agreements in 16 sessions. The evaluator printed
93.75% agreement, 0.386793 buyer utility, 0.316332 seller utility, 12.266667
mean agreement rounds and 0.821968 mean defined fairness. The short run uses
one repetition per matchup. Use the full evidence for balanced comparisons.

Measured command times on the validated Windows host were 0.17 s for the
scripted demo, 0.38 s for the small tournament, 0.37 s for its evaluation and
0.06 s for listing the full findings and trajectory. These times measure
commands only. The English script has 708 words. At 105–120 words per minute,
reading those words takes approximately 5:54–6:45, including the remarks for
the live segment. The ten-minute allocation leaves time for pauses and
navigation. No timed spoken rehearsal was performed.

## Contingency

If the terminal fails, show the offer sequence on slide 4 and the saved
`results/demo-live/evaluation/overall_metrics.json` for the short run. If that
file is unavailable, use slide 8 for the distinct full baseline. Show the
saved trajectory or slide 10 for Tit-for-Tat. Reproduce the full results
before the examination using the [reproducibility guide](reproducibility.md).
The live segment uses the short tournament and pre-generated full evidence.

## Optional 90-second Streamlit demonstration

Prepare the [dashboard](dashboard.md) before the defense. Keep the
terminal demonstration above available if the browser fails.

| Time | Action and interpretation |
| --- | --- |
| 0–15 s | Introduce agreement probability and mean offer rounds among agreements. |
| 15–30 s | Select Live Tournament, Quick Demo, seed 42 and Run Tournament. Point out 15 agreements in 16 sessions and 12.27 rounds on average. |
| 30–45 s | Compare the four bars and sample counts. Use utility and fairness to explain why speed alone cannot identify a winner. |
| 45–65 s | Select Tit-for-Tat as buyer and seller. Show the deadline in Session explorer. Zero agreements leave speed undefined. |
| 65–90 s | Reset filters, select Full Baseline, check 30 repetitions and seed 42, then run. Compare 450/480 with the short sample and explain balanced opening roles. |
