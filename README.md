# Screening for shareholder dissent with selective verification of vote counts

This archive supports an anonymous research article. It contains the proposed decisions, the underlying vote pairs, the reader's candidate sets, the generated responses and the code used to evaluate review policies. The research question concerns the monitoring of disclosed shareholder votes after an annual meeting.

## Cross-sample evidence and score sensitivity

The secondary analysis uses archived records. It needs neither an API key nor an internet connection. Before rebuilding, verify a fresh extraction with the standard-library command below. Use the pinned Python 3.11 dependencies in requirements.txt. Run from the archive root with assertions enabled.

~~~text
python code/check_archive.py
python -u code/replay.py --part revision --jobs 3
python -m unittest discover -s tests -p test_review_revision.py -v
~~~

The second command rebuilds six outputs from existing analysis tables and overwrites those six files. For a full numerical replay without any precomputed tables, use the instructions below. The full run also includes this stage. See [the analysis plan](protocol/review_revision.md) for design timing, units and estimands.

| Question | File in analysis |
| --- | --- |
| Which votes needed review and which alerts were retained? | review_pooled.csv |
| How much changed across matched workloads, caps and populations? | review_pooled_intervals.csv |
| How sensitive is the difference to a single issuer? | review_leave_firm.csv |
| Does reviewer accuracy change the mid-cap ranking? | review_crossovers.csv |
| How do joint refits and scaling affect ranking? | review_refit.csv |
| Are average predicted and observed rates close? | review_calibration.csv |

The reported comparison is population pooled, metric equal_gain_alerts or equal_gain_loss100. The first counts alerts on the finished list. The difference in alerts sent for review is equal_extra_referred. The two measures differ because two true alerts at CVS are automatic. All three metrics include every bootstrap sample. Intervals in the tables are percentile limits. Per-vote gains and counts do not share a common scale.

## Fast inspection

Open **tools/Review_planner.html** in a browser. Click English or append #en to the file URL. The page compares the three deterministic policies on all five evaluation periods or samples, varies the cost parameters and exports a proposal-level CSV. Clicking a filing link opens EDGAR. Calculation and export are local.

| Question | First file to inspect |
|---|---|
| Which votes and recommendations were matched? | data/items.csv, external/items.csv, reserve/items.csv and mid/items.csv |
| How do the samples relate? | analysis/cohorts.csv and analysis/sample_flow.csv |
| What could the scanner actually see? | data/candidate_pairs.jsonl and mid/candidate_pairs.jsonl |
| Which problems survive agreement? | analysis/candidate_omissions.csv |
| How many checks complete the list? | analysis/mandates.csv and analysis/work_saved.csv |
| Does changing the order of review help at the same workload? | analysis/review_path.csv and analysis/review_components.csv |
| What happens at a cap or with imperfect review? | analysis/set_curves.csv, analysis/set_sensitivity.csv and analysis/cost_sensitivity.csv |
| Which errors contribute to reported model loss? | analysis/loss_dashboard.csv and analysis/transfer_dashboard.csv |
| Where does the pay-only comparison start? | The later_PAY rows of analysis/portfolio.csv give the 172-vote pay subset. The other rows of the paper's transfer table come from analysis/transfer_dashboard.csv. |
| What happens if the same checkpoint is used across all evaluation samples? | See analysis/proposal_type_transfer.csv and analysis/proposal_type_items.csv for the 1,115 pay votes and 203 shareholder proposals separately. |
| How often would the model need to run? | analysis/targeted_calls.csv and analysis/targeted_items.csv replay a rule that queries only unresolved decisions and automated alerts. |
| How does a change of recommendation affect two readings? | analysis/counter_all.csv and analysis/counter_intervals.csv |
| What does each additional data source measure? | analysis/fund_contrasts.csv, analysis/fund_units.csv, analysis/followup_summary.csv and analysis/watchlist.csv |
| How slow can the remaining cases be? | analysis/review_bounds.csv, analysis/review_queues.csv and analysis/review_ratios.csv separate observed quantities from the break-even ratio for unknown times. |

## Offline replication

Use a fresh copy. The commands below verify the archive, run the full analysis on the logged responses, and cross-check the results. The replay writes to the analysis, manuscript, tools, qa, figure_data and figures_editable folders of that copy. It needs no SEC access, API credential, model weights, office software or GPU. Dependencies are listed for Python 3.11. The original computation used Windows x64. A different BLAS, font or library build can affect numerical ties and plot dimensions.

~~~text
python code/check_archive.py
python -m pip install -r requirements.txt
python -u code/replay.py
python -m unittest discover -s tests -p test_replay.py
python -m unittest discover -s tests -p test_bounds.py
python -m unittest discover -s tests -p test_article.py
python -m unittest discover -s tests -p test_review_revision.py
~~~

The first command uses only the standard library. Run it before rebuilding any outputs. A fresh copy can also be run without its precomputed analysis files. Leave the input CSV and JSON files in their original directories. Keep Python assertions enabled. The input files preserve the original line endings because hashes cover exact bytes.

For the review-time section alone, run python code/review_bounds.py on the supplied archive. This uses the Python standard library and reads the numerical records, the candidate sets, the passage lengths and two existing policy tables. A full replay also rebuilds the tables from the original inputs. No human responses are required.

For a faster policy-only check use the following commands in order.

~~~text
python code/replay.py --part rules
python code/replay.py --part institutions
~~~

The first command recreates the decision rules, staffing comparisons and planner. The second calculates the fund and annual follow-up results and the two archival illustrations. To reproduce the remaining tables in stages, use the models, extensions, revision and figures parts in that order. See [reproduction details](REPRODUCIBILITY.md), [variable definitions](COLUMNS.md), [design chronology](CHANGELOG.md) and [sources](CITATIONS.md).

## Reading the outcomes

The unit of evaluation is one proposal at one meeting. Three model readings of a proposal remain three measurements on the same underlying votes. The threshold is strictly greater than 30% of votes cast for or against the proposal that opposed the board. The default action for a missing record is no follow-up. A majority against the board and a high-dissent alert are different events.

The later sample contains 375 items. Complete use of its 10% budget means 37 checks. In the mid-cap test the same percentage also allows 37 checks. There, 65 vacant entries under the unique-pair policy and 16 under the common-action policy describe the effort to fill every gap without imposing a cap. The common-action rule leaves exact numbers blank when competing tallies agree on an action.

Loss is expressed per 100 proposals in units of one false escalation. The baseline prices a miss at five units and a verification at 0.1. Wages are an independent labor calculation. Neither an analyst's handling time nor a realized financial loss was observed. The simulation uses the actual errors, counts and reports. A perfect check is an explicit scenario. See the lower correction rates and erroneous reversals in the sensitivity files.

The archived supporting studies use only categorical records. No individual annotator files or participant timings are included. No remote evaluation or automatic submission is part of the replay.

## Figures and typeset tables

Run `python code/replay.py --part figures` on a clean extraction. It writes the eight main figures and the graphical abstract under `manuscript/figures` (PDF) and `figures_editable` (SVG). The corresponding numbered CSV files are in `figure_data`. The figures stage also generates retention_rows.tex, Table_2_retention.csv, probe_rows.tex and routing_rows.tex in manuscript/. The models and extensions stages supply model_rows.tex and transfer_rows.tex. The manuscript and bibliography are distributed separately.

| Figure | Inputs in analysis/ except where noted |
| --- | --- |
| 1. Linking a recommendation to its tally | set_items.csv, Arista and CVS in the later sample |
| 2. Dissent bounds and eight comparisons | set_items.csv, data/candidate_pairs.jsonl and mid/candidate_pairs.jsonl |
| 3. Checks and loss | review_pooled.csv, set_ci.csv, set_summaries.csv, review_path.csv |
| 4. Alert retention at equal workloads | review_pooled.csv, set_items.csv |
| 5. Coverage, time, retention and workload | review_bounds.csv, review_ratios.csv, review_pooled.csv, set_items.csv |
| 6. The effect of showing a single row | field_rates.csv, counter_intervals.csv |
| 7. Ranking and refitted uncertainty | curves.csv, review_refit.csv |
| 8. Institutional votes and annual follow-up | fund_contrasts.csv, followup_summary.csv |
| Graphical abstract | set_items.csv |
| Tables 2, 3 and 6 | review_pooled.csv, probe_summary.csv and targeted_calls.csv |

The data panels are generated in Matplotlib. OpenAI Codex assisted with the plotting code. In the two explanatory figures, OpenAI ImageGen produced the artwork. Each of those two SVG and PDF illustrations in `illustrations` is a fixed vector tracing. The labels are outlines. The plotting script verifies their hashes and separately recalculates the quantities from the archived data. It does not request new images or model outputs. Reproduction of these two figures uses these fixed inputs.

At 30% dissent, the rule checks 22 conflicts and 31 empty sets across the four samples. There are nine true alerts among the 178 tally gaps. Seven lie in conflicts and two CVS votes are flagged automatically. The uniform policy draws without replacement from each sample's gaps and assigns no alert to unchecked gaps. In Figure 5c, the probability of retaining k alerts is the convolution of four independent hypergeometric probability mass functions with (gaps, alerts, checks) equal to (26, 5, 16), (34, 0, 7), (53, 1, 14) and (65, 3, 16). This distribution is conditional on the observed records. The issuer bootstrap in the article concerns a different source of uncertainty. Figure 5a instead asks about the chance of reaching all three mid-cap alerts. In the ranked queue all three lie in the first priority group of five, with random ties.

Use `python -m unittest discover -s tests -p test_figure_sources.py` to verify the figure inputs and the exact distribution by integer counting. Arial and Times New Roman were installed for production, with alternatives listed in chart_style.py. Fonts can affect spacing and PDF bytes. The data plots retain live SVG labels. Optional diagnostic layout checks require a local toolkit only when NATURE_FIGURE_SCRIPTS is set.

## Reproducing the displayed values

Table 2 separates alerts retained without verification from those found by checking a report. For each sample, the expected number under uniform selection is the number of checks multiplied by the proportion of true alerts among tally gaps. Sum these unrounded expectations before rounding the combined row. Table 2, Figures 3–5 and the text use the same candidate sets and a strict threshold of 30%. A zero cost of a second reading is a scenario, not an observed wage or fee.

The PDF figures are 468 points wide. The production font set includes Arial and Times New Roman. In the SVG files the labels of the data plots are editable, while Figures 1 and 4 use outlines. This protects their native artwork and preserves their appearance across platforms.

## Reading Tables 2 and 6

Table 2 counts 178 proposals with zero or multiple candidate tallies. In Table 6, Undecided refers only to the 53 cases for which the common-action rule could not settle a decision (41 pay votes and 12 shareholder proposals). The internal policy identifiers gaps and gaps_alerts remain unchanged. The wording of these two row labels has changed. All data, numeric table entries, input files, and plotted values remain unchanged.
