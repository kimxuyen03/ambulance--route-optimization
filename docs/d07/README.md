# D07 - Hugging Face Research Artifact Release

## 1. Delivery Status

Technical verification: PASS

Gate decision: GO

Verified at: 2027-01-01T03:33:25.872711+00:00

The complete protocol-aligned dataset and trained
machine learning model have been uploaded to Hugging Face.

All released payload files were downloaded again from
their recorded repository revisions and independently
verified using SHA256.

## 2. Hugging Face Repositories

| Repository | URL |
|---|---|
| Dataset | https://huggingface.co/datasets/NgocMinh1107/hanoi-ambulance-routing-dataset |
| Model | https://huggingface.co/NgocMinh1107/hanoi-ambulance-routing-ml |

### Verified Dataset Revision

Commit: `feef9bcbcb9e6580b79fa58010d8bae8e9327e06`

https://huggingface.co/datasets/NgocMinh1107/hanoi-ambulance-routing-dataset/tree/feef9bcbcb9e6580b79fa58010d8bae8e9327e06

### Verified Model Revision

Commit: `f727454acb3f82de220753f766f4ba713e66d785`

https://huggingface.co/NgocMinh1107/hanoi-ambulance-routing-ml/tree/f727454acb3f82de220753f766f4ba713e66d785

These revision-specific URLs identify the exact
artifact versions that passed verification.

## 3. Dataset Delivery

The dataset contains:

- Frozen Hanoi road graph.
- 37,941 nodes and 74,866 directed edges.
- Three hospital destination mappings.
- Thirty origin-destination pairs.
- Ninety frozen test scenarios.
- Twenty training surrogate goals.
- Five validation surrogate goals.
- Raw Reverse Dijkstra labels.
- Protocol-sampled labels.
- 29,250 training feature rows.
- 7,500 validation feature rows.
- Thirteen model input features.
- Data manifests and validation evidence.
- Dataset Card.

## 4. Model Delivery

The model repository contains:

- HistGradientBoostingRegressor serialized as model.joblib.
- Protocol-aligned feature extractor.
- Model schema and feature manifest.
- Training and validation evidence.
- Reproducibility evidence.
- Runtime dependencies and requirements.
- Model Card.

The runtime uses the final thirteen-feature schema.

## 5. Verification Results

| Item | Result |
|---|---|
| Dataset payload files | 29 PASS |
| Model payload files | 13 PASS |
| Total payload files | 42 PASS |
| Checksum manifests | 2 PASS |
| Frozen graph | PASS |
| Training features | PASS |
| Validation features | PASS |
| Trained model | PASS |
| Feature extractor | PASS |

### Critical SHA256 Values

Graph:

`7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0`

Training features:

`2be0e3caeb500d9db5af16b65a8abebc7f04983e33c957a5899a3bd76754f2bf`

Validation features:

`f2cea860ae5c7ffdd2133b00ec6d0eeb802d8f67e56a08624e325ec778f7a274`

Model:

`ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2`

Feature extractor:

`ee40c124355650ccfaa0b85d446046c4e078318f29f15226c4a7af252866cdde`

## 6. Repository Access

Dataset private at verification: True

Model private at verification: True

Public access review: pending

Technical delivery has passed verification.

Team access and public redistribution permissions
must be confirmed before declaring public release complete.

The OpenStreetMap-derived database requires the
appropriate OSM attribution and ODbL compliance.

## 7. Research Limitations

The model was evaluated on a frozen road graph
under simulated traffic conditions.

A*-ML improves prediction accuracy and reduces
node expansions, but has higher query runtime
and does not guarantee optimal routes.

The artifacts are intended for academic research,
not operational ambulance dispatch.

## 8. GitHub Handoff Contents

This directory contains the dataset and model cards,
artifact checksums, runtime evidence, Hugging Face
verification report, and verification script.

The large research files are hosted on Hugging Face
rather than duplicated in the GitHub repository.

The verification script was executed in the original
D07 workspace with dataset and model directories
available locally.

The signed-in Hugging Face account must have access
to the corresponding repositories for verification.

## 9. Task Dependencies

D07 depends on the protocol-aligned D03 and D04
artifacts and the final D05-D06 research results.

No graph regeneration, model retraining, or benchmark
rerun was performed during D07.
