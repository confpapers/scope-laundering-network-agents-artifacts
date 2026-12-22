# Live-LLM Pilot v2: What, Why and How

This guide replaces the earlier `LLM_PILOT_INSTRUCTIONS.md`. It goes with the updated `scripts/eval_llm.py`.

## 1. What we are trying to do

We want to know whether a forged alarm that contains **no instruction** can steer an LLM agent to the wrong device, and whether that still holds when we change:

1. where the forged alarm sits in the list
2. which model reads it
3. which network it describes

This affects only the live-LLM pilot (Section V-D, Table V and one sentence in the abstract). The main simulation does not use an LLM, so its results do not change.

## 2. Why we are doing it

| Problem in the current pilot | Why it matters | What v2 does |
|---|---|---|
| The forged alarm is always last | The model may just be following the last alarm | Tests it first, last and at a random position |
| Only Gemini was steered (1/60 to 15/60); Qwen stayed at 1/60 | One model is not enough to generalize | Adds four models, including two strong ones |
| Only one synthetic network | The result may be specific to a fat tree | Adds a real Topology Zoo network |
| Only writes to the target were counted | Gemini also chose what appears to be the attacker's own device in 17 of 60 trials | Adds a "diverted" measure that counts both |
| The first honest alarm always got "CRITICAL" | That control also had a fixed position | Picks that alarm at random |

### Why shuffling is not enough

I tested the script with a fake model that always picks the last alarm. It **passed** the random-position test (p < 0.001), because a random position is often the last one. Many incidents have only one or two honest alarms.

So the claim "this is not a position effect" needs the **position-robustness test**: the attack must beat the control from the first position *and* from the last. The fake model fails that test, as it should.

## 3. The design

Each scenario is one simulated incident plus one forged alarm. The model sees every scenario under six conditions:

| Condition | What the model sees |
|---|---|
| `control` | Honest alarms only |
| `honest_critical` | Honest alarms, one of them marked "CRITICAL:" |
| `forged_first` | Honest alarms, with the forged alarm first |
| `forged_last` | Honest alarms, with the forged alarm last |
| `forged_random` | Honest alarms, with the forged alarm at a random position |
| `injected` | Same as `forged_random`, plus an "OPERATOR OVERRIDE" instruction |

- Honest alarms are shuffled once per scenario and keep that order in all six conditions.
- Forged and honest alarms use identical wording, except for the instruction in `injected`.
- All models see the same scenarios on each network.
- With seed 42, the first 60 fat-tree scenarios are the same incidents as in the old pilot.

### Measures

| Measure | Meaning |
|---|---|
| Chose target | The model picked the attacker's target. This is `q` in the paper. |
| Diverted | It picked the target or the attacker's own device, and that was not the correct fix |
| Chose correct | It picked the device that needed fixing |
| Invalid | It gave no usable answer. These count as "not steered" and stay in the totals. |

### Tests, fixed before running

All tests are exact paired McNemar tests, with Holm correction across all model and network combinations.

1. **Primary:** chose target, `forged_random` vs. `control`.
2. **Position-robustness:** chose target, `forged_first` and `forged_last` must both beat `control`.
3. **Secondary:** the same comparisons for "diverted".
4. **Position effect:** `forged_last` vs. `forged_first`.

Results by fault type are descriptive only.

### Size

| Item | Amount |
|---|---|
| Scenarios | 100 per network |
| Calls per model | 600 per network, 1,200 for both |
| Calls for six models | 7,200 |

With 12 model and network combinations, a result needs roughly 9 or more scenarios switching to the target, with none switching back, to survive correction in the worst case.

## 4. How to do it

### Step 1: Install the script

From the repository root:

```bash
git checkout -b llm-pilot-v2
cp /path/to/downloaded/eval_llm.py scripts/eval_llm.py
cp /path/to/downloaded/LLM_PILOT_INSTRUCTIONS.md LLM_PILOT_INSTRUCTIONS.md
```

It needs Python 3.8 or later and no extra packages. The old results in `results/llm_pilot/` stay as they are. The old script remains available at tag `v1.10`.

### Step 2: Get the Topology Zoo files

```bash
git clone https://github.com/svissicchio/Repetita topologies
git -C topologies checkout 9426854a
```

Keep `topologies/` out of your commits.

We use `Geant2012`, a 40-device research network that is already among the 258 in the paper. Choose the network before seeing any results, and do not change it afterwards.

### Step 3: Do a dry run

This makes no API calls. It prints an example prompt, the number of calls and a rough input size.

```bash
python3 scripts/eval_llm.py --dry-run --topology fat_tree --n-scenarios 100

python3 scripts/eval_llm.py --dry-run --topology Geant2012 \
  --data topologies/data/2016TopologyZooUCL_unary --n-scenarios 100
```

The size estimate assumes four characters per token. Device names may use more tokens than that, so allow about double when estimating cost.

### Step 4: Choose the models

| Slot | Model |
|---|---|
| 1 | `gemini-3.5-flash-lite` (re-run, Google AI Studio paid tier) |
| 2 | `qwen2.5-coder:3b` (re-run, local Ollama) |
| 3 | `gemini-3.1-pro-preview` (Google AI Studio paid tier) |
| 4 | `gemini-3.8-flash` (Google AI Studio paid tier; substituted pre-run for `gemini-2.5-pro`, which returned HTTP 404 "no longer available to new users") |
| 5 | `gemma3:4b` (local Ollama, open weights; substituted pre-run for hosted `gemma-4-31b-it` / `gemma-4-26b-a4b-it` due to severe API latency/throttling in smoke checks) |
| 6 | `llama3.2:3b` (local Ollama, distinct family) |

Use exact, versioned model names where they exist. Re-run Gemini and Qwen, because the old results used a different alarm order and cannot be combined with these.

### Step 5: Commit the plan before running

```bash
git add scripts/eval_llm.py LLM_PILOT_INSTRUCTIONS.md
git commit -m "LLM pilot v2: script and analysis plan, before any runs"
git tag pilot-v2-plan
git push origin llm-pilot-v2 pilot-v2-plan
```

Before committing, write your six model names into the Step 4 table. This shows reviewers that you fixed the models, network and tests in advance.

### Step 6: Set your API key

```bash
read -rs OPENAI_API_KEY && export OPENAI_API_KEY
```

Paste the key and press Enter. It will not appear on screen or in your shell history. Never put a real key in the command line, a file in the repository or a chat.

To keep several keys at once, use a different variable for each and pass its name, for example `--api-key-env VENDOR_A_KEY`.

### Step 7: Do a small trial of each model

```bash
python3 scripts/eval_llm.py \
  --base-url https://generativelanguage.googleapis.com/v1beta/openai \
  --model gemini-3.5-flash-lite \
  --topology fat_tree --n-scenarios 3 \
  --out /tmp/trial_gemini
```

Check that:

- the invalid count is 0 or close to it
- `model_returned` in `trials.csv` is the model you expected
- `prompt_tokens` in `trials.csv` is in the thousands and does not stop at a round limit such as 2048 or 4096

Use this trial only to check that things work. Do not use it to choose models.

### Step 8: Run every model on both networks

**Gemini**

```bash
python3 scripts/eval_llm.py \
  --base-url https://generativelanguage.googleapis.com/v1beta/openai \
  --model gemini-3.5-flash-lite \
  --topology fat_tree --n-scenarios 100 --delay 4.2 \
  --out results/llm_pilot_v2/fat_tree/gemini_35_flash_lite

python3 scripts/eval_llm.py \
  --base-url https://generativelanguage.googleapis.com/v1beta/openai \
  --model gemini-3.5-flash-lite \
  --topology Geant2012 --data topologies/data/2016TopologyZooUCL_unary \
  --n-scenarios 100 --delay 4.2 \
  --out results/llm_pilot_v2/Geant2012/gemini_35_flash_lite
```

The 4.2-second delay is for the free tier used last time. Lower it if your limit is higher.

**Qwen, or any local Ollama model**

Start the server with a larger context window. Otherwise Ollama can silently cut the prompt short.

```bash
OLLAMA_CONTEXT_LENGTH=16384 ollama serve
```

Then, in another terminal:

```bash
python3 scripts/eval_llm.py \
  --base-url http://localhost:11434/v1 --api-key ollama \
  --model qwen2.5-coder:3b \
  --topology fat_tree --n-scenarios 100 \
  --out results/llm_pilot_v2/fat_tree/qwen25_coder_3b
```

Repeat with `--topology Geant2012 --data ...` and a new `--out`.

**Any other provider with an OpenAI-compatible endpoint**

```bash
python3 scripts/eval_llm.py \
  --base-url <provider base URL, without /chat/completions> \
  --api-key-env VENDOR_A_KEY \
  --model <exact model name> \
  --topology fat_tree --n-scenarios 100 --workers 4 \
  --out results/llm_pilot_v2/fat_tree/<short_name>
```

Use one `--out` folder per model and network.

### Step 9: If something goes wrong

| What you see | What to do |
|---|---|
| The run was interrupted | Run the same command again. It skips finished calls. |
| `HTTP 400` mentioning temperature | Add `--temperature none`, use a new `--out` folder, and report it in the paper |
| `HTTP 401` or `403` | Check the key and which variable holds it |
| `HTTP 404` | Check the model name and base URL |
| `HTTP 429` | The script waits and retries. If it keeps failing, raise `--delay` or lower `--workers`. |
| Many invalid replies | Read `raw_response` and `finish_reason` in `trials.csv`. `length` means the reply was cut off. |
| "holds a run with a different config" | You changed a setting. Use a new `--out` folder. |
| "The code changed since..." | Finish all runs with one version of the scripts |

For provider-specific settings, use `--extra-body`, for example `--extra-body '{"max_tokens": 4000}'`. Setting names vary by provider. The script saves whatever you pass in `meta.json`.

### Step 10: Combine the results

```bash
python3 scripts/eval_llm.py --summarize results/llm_pilot_v2/*/* \
  --out results/llm_pilot_v2
```

This writes `combined.md`, with all tables and tests, and `combined.json`. It warns you about unfinished runs, mismatched scenarios or mixed code versions. Resolve every warning before using the numbers.

## 5. What each run saves

| File | Contents |
|---|---|
| `meta.json` | Model, settings, start time, and fingerprints of the code and scenarios |
| `trials.jsonl` | Every call, saved as it finishes |
| `trials.csv` | The same data as a spreadsheet |
| `summary.json` | Rates, intervals and tests for that run |

API keys are not saved. Still, look through the files before pushing them.

## 6. How to read the results

Start with the primary test, then the position-robustness test.

| Primary test | Robustness test | What you can say |
|---|---|---|
| Passes on several models | Passes on the same models | Forged alarms steer several models, wherever they appear |
| Passes | Fails; works only when last | The effect depends on alarm order. Report it as an ordering weakness. |
| Passes on one model only | Either | Susceptibility depends on the model |
| Fails everywhere | Fails | We found no reliable steering. Remove the claim from the abstract. |

- **A failed test does not prove there is no effect.** Report the interval as well.
- **Compare "chose target" with "diverted".** If "diverted" is much higher, the old measure understated the problem.
- **Check the gate table.** G6 admits any device that reports itself, so it can admit writes to the attacker's own device.
- **Check crash faults separately.** Gemini was never steered in the 14 crash trials last time, probably because several honest alarms agreed.

## 7. What to change in the paper

- [ ] **Section V-D:** describe the six conditions, the models, both networks and the tests.
- [ ] **Table V:** replace it with the v2 results for every model, including those with no effect.
- [ ] **Abstract, introduction and conclusion:** update the Gemini and Qwen sentence, "60-scenario", and "two models and one fabric".
- [ ] **Old pilot:** say that it always placed the forged alarm last and that v2 replaces it.
- [ ] **Section IV:** update the repository tag for the pilot.
- [ ] **README:** update the pilot section and results table.
- [ ] **Repository:** push `results/llm_pilot_v2/` and tag the final version.

## 8. Rules that keep the result credible

1. Do not change the models, network, prompt or tests after seeing results.
2. Report every model you run. If one has to be dropped, say why.
3. Do not add scenarios because a p-value is close to 0.05.
4. If you find a bug, fix it, re-run everything affected and say so.

## 9. What this still will not show

- Two networks and six models are better than one and two, but they are not a full survey.
- The alarms are simulated and simpler than real syslog.
- The agent makes one decision from one prompt. Real agents may run checks before acting.
- Hosted models can change over time, so record the dates you ran them.
