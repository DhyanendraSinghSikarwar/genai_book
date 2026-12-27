"""The model MLflow registers in ex_mlflow.py."""
import mlflow


class Assistant(mlflow.pyfunc.PythonModel):
    def predict(self, context, model_input: list[str]) -> list[str]:
        return [f"echo: {q}" for q in model_input]  # real code would call your pipeline


mlflow.models.set_model(Assistant())
