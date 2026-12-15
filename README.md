# Duplicate Detective

In a company with many teams, the same API often gets built more than once. One team
has `GET /customers/{id}`, another has `GET /support/clients/{id}`, and neither knows
about the other. Text search doesn't help, because the names are different.

Duplicate Detective scans a set of repositories, finds endpoints that seem to do the
same job, and shows why it thinks so. You can also describe an API you are about to
build and check whether one exists.

![The web page, showing a matched pair of order endpoints](docs/screenshot.png)

## Run it

You need Python 3.10 or newer.

```
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS and Linux
pip install -e ".[dev]"
dupdetect serve
```

Open http://127.0.0.1:5000. It starts with two made-up companies, a shop and a travel
site. To scan your own code, point it at a folder that contains one folder per repository:

```
dupdetect serve path/to/repos
dupdetect scan path/to/repos
dupdetect scan https://github.com/you/service-a https://github.com/you/service-b
dupdetect search path/to/repos "refund a customer's payment"
```

## How it works

1. **Extract.** `extractors.py` reads endpoints from Spring controllers, Flask and
   FastAPI apps, and OpenAPI files, including request and response fields. It never
   runs the code it scans.
2. **Embed.** The name, path, description and fields become one vector per endpoint.
   There are two embedders: TF-IDF (the default, works offline) and the MiniLM
   sentence model.
3. **Find candidates.** FAISS returns each endpoint's nearest neighbours, so later steps
   don't score every pair.
4. **Score.** Three signals are combined: similarity of meaning, shared path words and
   shared fields. The score drops if one endpoint reads data and the other changes it.
5. **Group.** Endpoints join a group only if they match its members on average. Linking
   every pair above the threshold would chain unrelated endpoints together.
6. **Explain.** By default the explanation comes from the scores. With an
   OpenAI-compatible API it is written by a language model.

## How well does it work?

The real duplicates in each sample company are listed in its `labels.json`. Weights and thresholds were
tuned on the shop only. The travel set was written after the TF-IDF settings were fixed
and was not used for tuning.

| | Shop F1 (tuned on) | Travel F1 (held out) | Travel precision | Travel recall |
|---|---|---|---|---|
| Path words only | 0.55 | 0.30 | 0.43 | 0.23 |
| Fields only | 0.75 | 0.27 | 1.00 | 0.15 |
| TF-IDF, text only | 1.00 | 0.56 | 1.00 | 0.38 |
| TF-IDF, all signals | 1.00 | 0.50 | 0.71 | 0.38 |
| MiniLM, text only | 0.91 | 0.61 | 0.50 | 0.77 |
| MiniLM, all signals | 1.00 | 0.60 | 0.86 | 0.46 |

The drop from shop to travel is the main result, and much of it comes from the threshold.
If you ignore the threshold and only rank the pairs, TF-IDF and MiniLM text similarity do
about equally well on travel (average precision 0.86 and 0.84). TF-IDF scores for real
duplicates are simply lower in the new domain, so the tuned cut-off misses them. MiniLM
scores stay level, but unrelated endpoints also score high, so it raises more false alarms.

Other things that came out of it:

- Matching exact path words hurts on travel. Dropping that signal improves the ranking.
- The rule about what an endpoint does (read, list, create, update, remove) helps most.
- The synonym list helps on the shop and makes no difference to F1 on travel.

The details are in the [technical report](paper/report.pdf).

The sets are small (10 and 13 duplicate pairs) and made up, so treat the numbers as a
comparison between methods, not as accuracy on real code.

To reproduce the numbers:

```
python eval/evaluate.py
pip install -e ".[minilm]"
python eval/evaluate.py --embedder minilm
python eval/analysis.py --embedder minilm    # rankings and ablations from the report
```

## Options

`--embedder minilm` works with `scan`, `search` and `serve`. It downloads about 90 MB the
first time.

For explanations written by a language model, set `LLM_BASE_URL`, `LLM_API_KEY` and
`LLM_MODEL` for any OpenAI-compatible service. Endpoint names, paths, descriptions and
field names are sent to that service. Source code is not.

## Known limits

- Java is read with regular expressions, so unusual annotations, constants used as paths
  and inherited mappings are missed.
- Flask response fields are not detected.
- A Python router prefix is only seen in the file that defines the router.
- A match is a suggestion. Two similar endpoints may be separate for good reasons, such
  as different access rules.

## Background

The idea comes from an internal company hackathon, where my team built a prototype and
came second. This repository is a separate implementation. It contains no company code
or data, and the sample services are fictional.

Contributor
Aruna V
https://www.linkedin.com/in/arunav13/
