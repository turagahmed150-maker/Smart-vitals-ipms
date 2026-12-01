# My notes: the code blanks in notebook 01

These blanks were filled by Claude Code (see `docs/ai-use-log.md`). One plain sentence each, so I can explain them.

| Step | What was typed | What it does |
|---|---|---|
| 4b | `test_share = 0.2` | Keeps back 20% of the **patients** (12 of 60) as a test set the model never sees, so the scores show how it does on new patients. |
| 5b | `DummyClassifier(strategy="most_frequent")` | Builds the baseline: a "model" that ignores the vitals and always answers the most common label (Normal), which my real model must beat. |
| 6b (blank 1) | `n_estimators=200` | Tells the random forest to grow 200 decision trees that each vote on the answer; more trees give steadier answers but take longer. |
| 6b (blank 2) | `make_pipeline(SimpleImputer(strategy="median"), learner)` | Puts the forest last in the pipeline, so every reading first has its gaps (sensor dropouts) filled with the median and then goes to the forest. |
| 8b | `joblib.dump(model, path)` | Saves the trained model to `models/first_model.joblib` so the Week 8 API can load it and classify readings without retraining. |
