# Academic delivery checklist

- [x] Source repository, installation guide, documentation, and requirements matrix.
- [x] Verified baseline and full experiment evidence from Phase 08.
- [x] Scientific report and slide deck provided as editable files and PDF.
- [x] English presentation notes, Persian study notes, and timed live command sequence.
- [x] Bilingual examination preparation with 44 questions per language.
- [x] AI assistance disclosure and limitations.
- [x] File metadata, page or slide counts, and SHA-256 digests in the delivery manifest.
- [ ] Replace the editable student name and registration number on the report and deck, then regenerate the PDFs and update the delivery hashes.
- [ ] Rehearse the full presentation aloud and time transitions and terminal navigation.
- [x] Obtain explicit approval for the Phase 09 commit and push.

The actual examination demonstration and questioning are performed by the
student. See the [live demo](live_demo.md) and [technical traceability](requirements_traceability.md).

## Final validation evidence

| Requirement | Evidence |
| --- | --- |
| Private-utility buyer and seller with deadlines | Scripted fixture and complete regression suite. |
| Alternating offers and final-offer acceptance | Scripted offers 10, 90, 50 and acceptance in round three. |
| Four autonomous strategies and full round-robin tournament | All 16 baseline pairings and 480 sessions verified. All four policies exercised by the strategy demo. |
| Agreement rate, utility, agreement rounds, and fairness | Independent recalculation and reproduced Phase 06 and 07 scientific exports. |
| Source repository and reproducibility instructions | README, architecture, configurations, and Phase 08 verification script. |
| Scientific report and demonstration materials | Six-page A4 report, 12-slide deck, prepared 600-second plan, and a successfully executed short demo. |

Phase 09 ran the existing project verifier with `--reference results --output results/p09`.
It reported 203 passing tests in 58.67 seconds, clean Ruff and pip checks,
and matching scientific exports for all 22 configurations and 20 plots.
Python 3.11 was unavailable locally. Editable academic files were rendered
using Word and PowerPoint and checked as corresponding PDFs.
