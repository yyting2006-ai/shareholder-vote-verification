# Reproduction details

## Levels of replication

**Offline run.** Follow the commands in README.md. The first stage reads the recorded candidate sets, numerical adjacency and document footprints. It recalculates probabilities, costs, uncertainty intervals and figure data. The model stages parse the logged answers, verify their association with the original queries and fit the historical queue. No full HTML filings are needed for this path. This is a conditional replay of recorded answers.

**Original text.** The next procedure starts from archived source URLs and SHA-256 values. It reads the filings into a local cache, builds normalized text and recovers the same prompts. This step requires internet access unless all original files are already cached. Each download uses the URL in the provided manifest. Configure the SEC_USER_AGENT environment variable with an appropriate organizational contact as requested in the [SEC developer documentation](https://www.sec.gov/about/developer-resources). Follow current SEC fair-access guidance. The script makes serial requests and verifies the original bytes. A revised or unavailable original can block this route without affecting the numerical replay. Do not substitute different source versions silently.

In a fresh extraction run the following commands from the archive root. The initial invocation with --fetch reads approximately 3.36 GB of publicly accessible HTML files. Cache expansion and normalized text require additional disk space. The optional checks use the same cached sources.

~~~text
python code/reconstruct.py --fetch
python code/features.py --prepare
python code/replay.py --from-text
python code/offline.py --verify-text
python -m unittest discover -s tests -p test_design.py
~~~

The supplied offsets and the immutable task records are the starting point for recovery. The author-side --manifest option is not required. Recovered text and prompt files must match the original hashes, accounting for platform newline conventions. The input classifiers are functions of the query and voting passage. Outcome positions are needed only to reconstruct the evaluation sample and controlled probes. The tests compare the independent numerical and text implementations exactly.

The source path can also be used to inspect the secondary cell checks and the annual proxy comparison. Run the following commands after recovering the original filings. The plot stage already creates the qa directory in a standard full run.

~~~text
python code/check_facts.py
python code/labels.py
python code/followup.py --prepare
~~~

**Fund XML.** The six fund reports have separate URLs, sizes and hashes in funds/receipts.csv. The normal offline run starts from the series links, per-record directional quantities and proxy unit markers. Optional recovery from the original XML uses about 525 MB of additional downloads. Use a separate extraction and retain the original receipt file for comparison. The matching procedure also requires the recovered issuer passages above.

~~~text
python code/funds_collect.py --fetch
python code/funds_read.py
python code/funds_link.py
python code/funds_score.py --extract
python code/units.py --prepare
~~~

The source files contain records for more than the relevant fund series. The extraction selects the series in the receipts, locks the issuer, meeting and proposal links, and then reads the direction fields. Item identifiers refer to one-based XML proxyTable order within each accession. The row_units file assigns task-local codes to equal security identifiers. No licensed bulk security-identifier database is included. The full matching text and the XML files stay local.

**New model executions.** The study used the three Q4_K_M checkpoints in protocol/checkpoints.json, a local llama.cpp server (build b10229, revision c745be2a2), greedy decoding, seed 20261217, an 8192-token total context and Q8_0 key and value caches. Complete passage requests used two slots, or one for longer prompts. Short requests used up to eight. The server bound only to the local interface. The ordinary structured record used a 96-token limit. The alternate counts-only interface used 64 and the decision-only probe used 32. Models are separately licensed and are not redistributed.

The platform, request groups, layer arguments and completion times appear in protocol/runtime.json. The Llama primary run resumed after 3,904 short responses using a lower GPU layer limit. The saved prefix was checked against the final response file by SHA-256. DSS_LAYERS controls the requested number of GPU layers. The default is auto. The hardware was shared, and wall time should not be interpreted as a benchmark or a measure of staff hours.

To perform new inference on lawfully obtained local weights, use a separate working copy after text reconstruction. Set LLAMA_SERVER to the server executable and DSS_QWEN, DSS_PHI and DSS_LLAMA to the individual model files. Preserve the archive's original results in another directory. Each runner resumes existing JSONL files by request identity. To obtain fresh answers, start that working copy without the three model-named response files in each of predictions, external, reserve, mid, intervention, sensitivity and decision. Keep the *inputs* in place. The following commands are sequential and can take several hours.

~~~text
python code/campaign.py
python code/extra.py
python code/intervene.py
python code/reserve_infer.py
python code/decision_probe.py
python code/mid_infer.py
python code/replay.py --from-text
~~~

The main prompts have no issuer corrections or inference results in them. Requests contain the target, date, meeting identifier, available recommendation and the experimental evidence. The two outside contested proxy statements have the same generic normalized recommendation header as the other filings. Local generation can vary with batching or numerical kernels. A second execution should be evaluated as a new run. The 212 repeated items in each of two arms measure this issue directly. Report-level intervals do not include variation from training a new queue or regenerating model answers.

## Boundaries of the archive

Roster formation and acquisition scripts are supplied to explain selection. The reference files freeze the realized company and filing lists. Re-querying a current constituent page or EDGAR submission index at another date may yield a different population. Source parsing from scratch beyond the reference list requires the original roster snapshots, manual resolution notes and excluded filings. Exact text replay begins at the supplied manifests and checks the selected sample rather than searching the web for new companies.

The numerical reader uses nonoverlapping runs to generate candidate tallies, but tests for adjacent model counts anywhere in the passage for the literal screen. A standalone number or an explicit zero can defeat these operations. The reference code permits an explicit zero. The common-action policy gives no guarantee if the correct pair is absent from the set.

The earlier institutional comparisons can be recalculated from their categorical files with python code/archive.py. The --build switch is specific to the originating archive. It is unnecessary for the released replication. Those earlier model executions are separate from the 35,340 local corporate tasks.

## Secondary comparisons

The revision stage reads set_items.csv, review_path.csv, set_sensitivity.csv, filings.csv, policy_inputs.csv, loss_intervals.csv and mid_scored.csv in analysis. It is placed after the extensions stage so that the same commands work with or without the original summaries. It creates only the six tables listed in the README. The four issuer streams for common action use NumPy SeedSequence 20261220. The joint refits use 20261221 with one common draw sequence for all three models. Integer multiplicities give repeated firms their original weight each time. The original period split stays fixed. Refits use an unscaled logistic score with an intercept, C of one, the lbfgs solver and tolerance of 1e-9. The code checks an explicit duplicated design for the first three draws in each model. It evaluates the same six screens within each fit. All inference requests are archived. No new responses enter this analysis.

To inspect the setup without writing any of these six files, run python code/review_pool.py --draws 100 and python code/review_refit.py --draws 10. For the reported draws, use python code/replay.py --part revision --jobs 3. The two independent calculations in tests/test_review_revision.py reconstruct the exact uniform expectation from the hypergeometric mass function and reconstruct the four candidate states from counts and bounds. The other tests verify the failure rates, the pooled intervals, the sensitivity formulas, the calibration summaries and the refitted intervals.
