"""Guardrails AI: wrap checks as validators and run them in a Guard.

Ready validators come from the Guardrails Hub (needs an account); we write our own here.
Pin the version: `guardrails-ai==0.10.1` was a malicious release (May 2026).
Version 0.11.0 collects usage metrics unless ~/.guardrailsrc contains `enable_metrics=false`.
"""
from guardrails import Guard, OnFailAction
from guardrails.validators import (FailResult, PassResult, Validator, register_validator)

import guards


@register_validator(name="book/no-unsafe-markdown", data_type="string")
class NoUnsafeMarkdown(Validator):
    def _validate(self, value, metadata):
        cleaned = guards.clean_output(value)
        if cleaned == value:
            return PassResult()
        return FailResult(error_message="unsafe link, image or HTML", fix_value=cleaned)


if __name__ == "__main__":
    text = "Leave is 24 days. ![x](https://evil.example/p.png?d=1)"
    fixing = Guard().use(NoUnsafeMarkdown(on_fail=OnFailAction.FIX))
    print("fix:      ", fixing.validate(text).validated_output)
    strict = Guard().use(NoUnsafeMarkdown(on_fail=OnFailAction.EXCEPTION))
    try:
        strict.validate(text)
    except Exception as error:
        print("exception:", type(error).__name__, "-", str(error)[:80])
    print("clean:    ", strict.validate("Leave is 24 days.").validation_passed)
