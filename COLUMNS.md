# File guide and operational definitions

## Indexing

The four roster directories are data, external, reserve and mid. The first includes an earlier development period and a later temporal test. A task key identifies the issuer symbol, meeting date and target. PAY is the advisory pay item. SH followed by a number designates a shareholder proposal. A meeting key groups items from one issuer report. The issuer symbol groups the same firm across years, including a registrant transition at BlackRock. All issuer resampling keeps these clusters intact. The 855 issuers use 856 distinct registrant identifiers in eligible observations.

| Split | Years | Proposals | Alerts | Notes |
|---|---|---:|---:|---|
| earlier | 2022–24 | 684 | 155 | Only source of fitted queue weights |
| later | 2025–26 | 375 | 48 | Primary fixed-effort evaluation |
| external | 2026 | 190 | 8 | First 200 of the remaining large-company frame |
| reserve | 2025–26 | 376 | 18 | Remaining 200, first test of competing tally selection |
| mid | 2026 | 377 | 9 | Additional companies, first test after the common-action rule was fixed |

In items.csv and items.jsonl, rec is the board position, F and A are the integer votes for and against, winner is the larger of F and A, dissent is the fraction opposing the board, and alert is the strict threshold flag. For a FOR recommendation the numerator is A. For an AGAINST recommendation it is F. Both use F+A as denominator. No abstentions or broker non-votes enter the calculation. Defeat in a table refers to a majority opposing the board under this convention. It is not a legal interpretation.

The source URLs and accessions refer to the individual SEC filings. Offsets are zero-based in normalized Unicode text with an exclusive right boundary. Normalization and HTML filtering are in code/filings.py. The hashes for downloaded sources identify the original bytes. The file data/fetch.csv holds 2,746 source locations for prompts and adjacent annual proxies. data/offsets.csv specifies the slices used to recover the complete inputs. data/role_checks.csv gives secondary checks for the 52 cases in which local order needed further analysis. The external_checks, match_index and amendment_review tables retain compact metadata for verification. See also the excluded and corrections files in the individual roster directories.

## Numerical reader

Each line of a candidate_pairs.jsonl file lists one proposal and its distinct candidate triples. The three elements are the for count, the against count and the distance from the end of the rightmost eligible agenda cue to the first count. The first file covers all three earlier rosters. The second contains the mid-cap test. reader_features.jsonl stores the possible adjacent pairs anywhere in the voting passage, scanner outputs under both headings rules, the number of numeric runs and a flag for whether the passage includes the stem recommend. The focus field records the corresponding restricted-passage features. This representation permits exact offline evaluation of the stored outputs without distributing issuer prose.

| Name | Decision before review |
|---|---|
| single | The scanner found one candidate and can release both numbers and a decision |
| invariant | Several candidates give the same decision. The common-action policy releases it without publishing a tally |
| conflict | At least one candidate lies on each side of the threshold |
| none | No pair passes the agenda test |

The set_items table has a row per proposal, threshold and policy. Candidate membership, the endpoints of the interval and actual status do not depend on which policy is being evaluated. The unique policy releases only singletons. The nearest policy also accepts a uniquely closest pair. The set policy uses agreement on a decision and checks conflicts before empty cases. All three stop when no gaps remain. The high-dissent label and inclusion of the reference pair serve only as evaluation fields. A missing action is distinct from a released zero.

The set_summaries table reports the complete sample under group equal to all. Subgroups overlap. In set_ci the difference is lhs minus rhs where rhs is present. The share of checks saved divides the change in unresolved items by all unique-pair gaps, including empty sets. The change in unresolved per 100 divides by the portfolio size instead. The set_curves table uses the floor of each capacity fraction multiplied by the number of proposals. The price and error parameters are recorded explicitly. The field numeric_missing counts unfilled numerical values after the specified checks if each review supplies a pair. The field wrong_pair refers to incorrect numbers the policy released.

## Model responses

The alias, task and condition identify a response within each log directory. Raw responses retain timestamps, finish status, parser status and local runtime usage. Call identifiers hash the checkpoint, task, condition and canonical request. The file data/request_hashes.csv links each condition to the model-specific identifiers. The 11,780 distinct requests per model divide as follows.

| Directory | Requests per checkpoint | Contents |
|---|---:|---|
| predictions | 6,143 | 1,059 each for blind, advice, flipped, focus and full plus 848 sibling substitutions |
| external | 190 | Authentic voting passages |
| sensitivity | 1,027 | Alternative output format for the 375 later passages, 375 advice-only and 277 sibling cases |
| intervention | 2,542 | 1,059 advice reversals per input type and 212 repeated original inputs per type |
| reserve | 376 | Authentic voting passages |
| decision | 1,125 | 375 reference tallies, 375 opposition counts with denominators and 375 percentages |
| mid | 377 | Authentic voting passages |

Only full with the true board position enters the primary operational scores. A blind packet omits the recommendation and has no vote return. Advice and flipped supply a true and reversed recommendation without any return. Focus supplies a labeled target tally. Sibling substitutes another proposal from the same meeting. Intervention changes the advice or repeats the same prompt while holding the return fixed. These are diagnostics with constructed presentations. The decision directory also uses reference counts strictly for diagnosis.

| Screen name in the files | Rule |
|---|---|
| direct | Take the model's explicit alert |
| reported | Calculate dissent from the two model counts |
| literal | Recount if the two model counts occur together in the voting passage |
| agreed | Require the model pair to equal the local-header pair |
| anchor | Use a unique pair with local headings |
| loose | Use a unique matching pair without requiring local headings |
| rescue | Use anchor, falling back to literal |
| union | Use loose, falling back to literal |
| always, never | Constant decisions before review |
| near, quorum | Resolve a nonunique pair by cue distance or the same eligible pair from at least two models |

anchor and loose are also called bound and loose in the original text-only rule files. The screen named union is a source-first fallback. It does not combine vote counts. The empty queue gives missing responses first priority. The uniform queue assigns equal probability. The risk queue ranks expected avoidable loss using earlier data. The oracle uses true losses and is an ex post bound. The model-free screens have identical scores across checkpoint labels and must not be pooled as independent observations.

## Decision cost, uncertainty and external checks

All point estimates and intervals retain missing outcomes unless an explicitly named conditional rate is being computed. Unknowns count as failures in joint accuracy. A silent default turns an unknown decision into zero for portfolio loss. An erroneous positive costs one, an erroneous negative costs the loss ratio. The review price is charged only for slots used. Random ties enter via exact inclusion probabilities, so expected counts can be fractional. Intervals use 10,000 bootstrap portfolios sampled with replacement by issuer and the 2.5th and 97.5th percentiles. Fitted weights and logged responses remain fixed. The alternative prices and thresholds are sensitivity checks.

The main fixed-effort curves spend the full budget. The price comparisons in pricing.csv include early stopping, different defaults and reviewer errors. In mandates.csv, all_tallies checks unresolved counts, actions_only checks only unresolved decisions, tallies_for_flags also requires numbers for positive decisions, and audit_each_alert inspects automated positives even when a unique pair was found. The adjusted wage values exclude administrative overhead and computation charges.

funds/matched.csv gives the original links by series and item, independent of voting direction. A fund can vote part of its holdings each way. Relative_for and relative_against in fund_records are quantities agreeing and disagreeing with management. The fund-level outcome uses the side carrying more directional shares. The unit filter in fund_unit_items requires one-vote proxy language, no listed lexical veto and a common security identifier. Identifiers in row_units are proposal-local aliases. The adjusted calculations are sensitivity checks. Raw shares and corporate votes can have different units.

In proposal_type_transfer, gain is direct loss less recount loss per 100 proposals, at the 30% threshold. The other cutoffs have no direct responses for comparison. The test groups of 1,115 pay and 203 shareholder votes sum to the 1,318 evaluations outside development. Every company can contribute more than one observation. The intervals resample all eligible observations of an issuer together, separately by proposal type. Zero observed errors on one collection of votes do not imply zero loss on future filings.

In resolution_intervals and rule_resolution_intervals the conditional alert rate among gaps is undefined when there are no gaps. The proximity rule in the later period has no gaps in any bootstrap draw. Its empty fields and a count of zero indicate that this conditional rate cannot be estimated.

The followup files link pay votes to adjacent annual proxy statements and the positions of relevant language. The watchlist analysis restricts to two eligible annual pay votes and uses a separate annual capacity for following issuers. Selection probabilities sum to the annual integer quota. Follow-up slots and checks refer to different work.

The review_path and review_components files separate changes in queue order, stopping and action release. The comparison starts from a uniform draw from missing tallies, gives priority to conflicting actions and then empty candidate sets, stops before verifying invariant cases, and finally releases the decisions on those cases. Changes depend on this ordering. matched_volume uses the common-action screen's number of checks with random selection from all count gaps. Intervals rerun the entire path within each resampled portfolio.

The paired_repeat file aligns exactly the same 212 proposals across recommendation reversals and identical requests. Both comparisons use the original response as a reference. changed_known counts explicit changes between FOR and AGAINST and excludes changes to or from an unknown. A change to the action can be required by the new recommendation. The majority side and the counts should remain fixed. The reported difference is a proportion on a zero-to-one scale with its sign retained.

In targeted_calls, the requests column counts those full-passage readings a selective service would need. For none the service accepts the common-action rule with its default. For gaps it asks the model about unresolved actions. For gaps_alerts it also asks about positive actions. For all it uses a model recount on every proposal. On selected items the model recount replaces the rule. If either count is missing the action defaults to no follow-up. loss is the sum of missed-alert and false-alarm charges before adding any inference charge. break_even_per_added_call is the change in total error cost divided by additional queries relative to the preceding row within the group. Negative values mean the change increases error cost even if computation is free. The token column includes logged input and output. These policies make no human checks. Each pooled row and its cohort rows describe the same proposals.

The data/legacy directory contains only archived categorical records and their input identifiers. code/archive.py reconstructs the institutional illustrations. These observations are separate from the firm and review analyses.

The review_bounds table has one row for each evaluation cohort and threshold. The cap is the integer part of 10% of the proposal count. With G tally gaps and D decision gaps, K = min(G, cap) is the size of the uniform draw. For all reported rows 0 < D <= K and D < G. In the absence of setup costs, let r be the mean time for a decision gap divided by the mean time for one of the G minus D other cases. The expected time of the uniform draw, in units of the latter mean, is K times (D times r plus G minus D) divided by G. Targeted time is D times r. Both formulas assume the same cost for a given item under each policy. At G = K there is no finite crossover. Otherwise break_even_ratio equals K(G-D) / [D(G-K)]. Exact fractions appear in ratio_exact. review_ratios uses hypothetical time ratios, with a positive change_pct indicating a percentage saving relative to random selection. These are conditions on unknown times.

review_queues lists only the G tally gaps at each cutoff, with item inclusion probabilities for both policies. Repeated observations at different cutoffs are the same proposals. For a meeting with m such gaps, its probability of appearing at least once in a uniform sample is 1 minus choose(G-m,K) divided by choose(G,K). In review_bounds, the full_ columns count all gaps, the random_ columns give expected totals over uniform draws and decision_ columns count only decision gaps. The reports, whitespace tokens and large numeric strings are counted once per meeting. Tokens here refer to voting passages split on whitespace, separate from the language models' tokenizer. Each reduction is relative to the corresponding expected total under uniform review. min_reduction_pct and max_reduction_pct bound the percentage reduction for any fixed nonnegative linear combination of these input totals, including check counts, with at least one nonzero coefficient. This concerns input quantities, not reader speed. No review duration or error rate is inferred from passage length.

The gap_alerts column counts true alerts without a unique tally. unresolved_alerts counts the subset M of these alerts on the decision-gap list. Some alerts require no check because multiple plausible rows all imply an alert. The fields uniform_reach_all_cap and uniform_reach_all_matched give the probability that the uniform sample of K or D gaps, respectively, contains all M alerts. For a sample of size k this is choose(k,M) divided by choose(G,M). The targeted queue contains all D unresolved items in the reported settings. If M is zero, these probabilities are left blank. Inclusion counts which cases reach review and assumes nothing about the result of a human check. The cohorts were inspected before these descriptive calculations.

## Pooled comparisons at 30 percent dissent

The sample names later, external, reserve and mid correspond to later, outside, reserve and mid-cap in the article. In review_pooled.csv, n and true count proposals and reference alerts. Gaps include conflicts (candidate rows disagree on action), empty sets and agreed sets with competing tallies. The suffix alerts counts reference positives in each group. Remaining is the number of decisions requiring a check. Singles and bad_singles count unique matches and unique matches with wrong counts. The single_fn and single_fp columns are their decision errors. Only the latter errors enter decision loss.

The target policy sends conflicts first and empty sets second, up to the floor of 10 percent of proposals in each sample. It releases decisions supported by all candidates. The equal benchmark draws the same number of checks from all tally gaps in the corresponding sample. The cap benchmark draws as many as the cap and the number of gaps allow. Both benchmarks use a unique match if available and leave unchecked gaps unflagged. The suffix reached counts true gap alerts selected for review, retained automatically only for the target_protected measure. The terms fn, fp and loss100 include all decisions. Target_loss is scaled by 100 and divided by the number of proposals to obtain target_loss100.

For equal and cap, gain_alerts is the reduction in missed alerts. Gain_alerts100 scales it per 100 proposals. Gain_coverage_pp scales it per 100 true alerts among gaps. Extra_referred compares alert referrals alone. Extra_decision_alerts counts the gain for true alerts that require a decision, giving both policies credit for automatically retained alerts while holding the uniform draw fixed. Gain_decision_pp is this contrast per 100 such alerts. Gain_loss100 subtracts target loss from benchmark loss per 100 proposals. Gain_equal_flags_loss100 first credits both policies with the same automatic decisions. All checks are perfect, at 0.1 units each. A miss costs five false alarms.

In review_pooled_intervals.csv, estimate is the observed statistic or its exact expectation over lotteries and ties. The lo and hi columns report paired issuer percentiles. Valid and undefined count draws with and without a defined denominator. Pooled adds totals across four separate queues before scaling. Shared_queue uses one queue for all votes. The without_ labels omit a sample. The pay_only row rebuilds queues on pay votes and outside_and_mid keeps only those two samples. In review_leave_firm.csv the named firm was omitted and the point estimate was recomputed without it. No row represents a new firm.

In review_crossovers.csv, both differences are excess expected loss per 100 mid-cap votes at the prices and correction and reversal probabilities in that row. Harm is the probability of reversing a correct decision. The break-even column gives the correction probability at which reviewing the 16 open cases is as costly as leaving them unflagged. A threshold above one implies no feasible improvement over that default.

In review_refit.csv, point is the ranked gain over uniform review at 10 percent capacity per 100 later proposals. Original limits reuse the earlier evaluation-only bootstrap. The joint_fixed and joint_refit limits use identical cluster draws across periods, holding the earlier fitted score fixed or refitting it. Refit_change compares these two estimates in each draw. Standardized uses means and population standard deviations from the development votes. Ranked_loss and standardized_loss include review. Archived_max_deviation checks fitted probabilities against archived values. In review_calibration.csv, observed and mean_predicted are proportions, signed_difference_pp is prediction minus prevalence in percentage points, and brier is the mean squared probability error. Mean agreement does not establish calibration within subgroups.

## Plotted values

The table for each main figure is supplied under `figure_data`. Empty cells denote fields that do not apply to a panel or row. Sample names follow `analysis`. In the display, Outside denotes external and Mid-cap denotes mid.

- Figure_1 contains two named cases. Low_pct and high_pct use percentages. Decision is the action at a strict threshold of 30%.
- Figure_2 contains all proposals with at least two candidates in the four evaluation samples. Bound_low, bound_high, dissent and other are proportions. Other is the non-target row for the eight examples.
- Figure_3 compares checks for exact tallies and decisions. Panel (c) records endpoints and signed increments before rounding.
- Figure_4 groups the same 178 gaps first by sample and then by state. Do not sum across both sets of rows. Expected_count concerns the uniform policy.
- Figure_5a gives the probability as a percentage of reaching all three mid-cap alerts. Figure_5b uses the duration of a referred vote relative to an agreed vote. Figure_5c uses random_pct for the exact probability of each count at equal workloads. Figure_5d reports four percentage reductions from uniform selection. Shown identifies the 30% cutoff.
- Figure_6 uses percentage points for row minus passage (a) and percentages for each input and task (b). Lo and hi use the same units.
- Figure_7 reports loss per 100 proposals (a) and uniform minus ranked loss at equal capacity (b). Refitted and fixed intervals are distinct. The figure uses the refitted intervals.
- Figure_8 supplies both denominators, event counts, rates in percent and flagged minus other contrasts in percentage points.

The retention_rows.tex and Table_2_retention.csv files contain the rows for Table 2. Auto_alerts counts alerts accepted without a referral. Alerts_found_in_review counts true alerts identified on referral. Alerts_selective is their sum. Alerts_random_expected is an expectation under uniform selection at the same within-sample workload.
