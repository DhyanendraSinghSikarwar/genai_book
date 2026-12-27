"""The same drift question with the Evidently library (separate environment)."""
import pandas as pd
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

from ops.drift import sample


def frame(texts):
    df = pd.DataFrame({"question": texts, "words": [len(t.split()) for t in texts]})
    return Dataset.from_pandas(df, data_definition=DataDefinition(
        text_columns=["question"], numerical_columns=["words"]))


reference = frame(sample(500, 0.0, seed=1))
for name, current in (("same mix", sample(500, 0.0, seed=2)), ("40% new topic", sample(500, 0.4, seed=3))):
    result = Report([DataDriftPreset()]).run(frame(current), reference).dict()
    print(name)
    for metric in result["metrics"]:
        print("  ", metric["metric_name"], "->", metric["value"])
