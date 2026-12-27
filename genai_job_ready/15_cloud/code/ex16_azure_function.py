"""An HTTP-triggered Azure Function (Python v2 model). The handler runs offline; NOT DEPLOYED.

In a real function app this file is named function_app.py.
"""
import json

import azure.functions as func

app = func.FunctionApp()


@app.route(route="ask", methods=["POST"], auth_level=func.AuthLevel.FUNCTION)
def ask(req: func.HttpRequest) -> func.HttpResponse:
    try:
        question = req.get_json()["question"]
    except (ValueError, KeyError, TypeError):
        return func.HttpResponse('{"error": "question is required"}', status_code=422,
                                 mimetype="application/json")
    return func.HttpResponse(json.dumps({"answer": answer(question)}), mimetype="application/json")


def answer(question):
    return "stub: " + question          # call your model here (see ex07)


if __name__ == "__main__":
    handler = ask.build().get_user_function()
    for body in (b'{"question": "leave days?"}', b"{}"):
        res = handler(func.HttpRequest("POST", "/api/ask", body=body))
        print(res.status_code, res.get_body().decode())
