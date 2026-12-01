# Model comparison (01 Dec 2026)

Data: `demo_vitals.csv` (synthetic). Test set: 12 patients the models never saw (GroupShuffleSplit, test_size=0.2, random_state=42), the same split as notebook 01.

## Scores on the unseen patients

| | baseline | random forest | gradient boosting |
|---|---|---|---|
| accuracy | 0.758 | 0.933 | 0.928 |
| balanced accuracy | 0.333 | 0.847 | 0.782 |
| precision (macro) | 0.253 | 0.834 | 0.82 |
| recall (macro) | 0.333 | 0.847 | 0.782 |
| F1 (macro) | 0.288 | 0.837 | 0.799 |
| recall: Critical | 0.0 | 0.814 | 0.78 |
| precision: Critical | 0.0 | 0.923 | 0.902 |
| missed Critical (count) | 59 | 11 | 13 |
| false Critical alarms (count) | 0.0 | 4 | 5 |

## 5-fold cross-validation by patient (GroupKFold)

| | random forest | gradient boosting |
|---|---|---|
| recall_critical (mean ± sd) | 0.899 ± 0.029 | 0.862 ± 0.065 |
| f1_macro (mean ± sd) | 0.854 ± 0.028 | 0.854 ± 0.048 |
| balanced_accuracy (mean ± sd) | 0.859 ± 0.041 | 0.839 ± 0.055 |
| recall_critical per fold | 0.91, 0.94, 0.86, 0.89, 0.89 | 0.94, 0.92, 0.76, 0.86, 0.84 |

## Cost (on the development laptop)

| | random forest | gradient boosting |
|---|---|---|
| train time (s) | 0.28 | 0.59 |
| classify one reading (ms) | 9.08 | 5.86 |
| size on disk (KB) | 4342 | 1367 |

Confusion matrices: `docs/results/confusion_matrices.png`.
