"""CrewAI: roles and tasks (a Crew), inside an event-driven Flow that holds the control.

    python ex15_crewai.py        # use its own virtual environment (requirements-crewai.txt)
"""
import os

os.environ.update(CREWAI_DISABLE_TELEMETRY="true", CREWAI_DISABLE_TRACKING="true",
                  CREWAI_TRACING_ENABLED="false", OTEL_SDK_DISABLED="true")

from crewai import LLM, Agent, Crew, Process, Task          # noqa: E402
from crewai.flow.flow import Flow, listen, router, start    # noqa: E402
from crewai.tools import tool                               # noqa: E402

import fake_llm                                             # noqa: E402
import shop                                                 # noqa: E402

llm = LLM(model="openai/" + fake_llm.MODEL_NAME, base_url=fake_llm.openai_url(), api_key="x")


@tool("get_order")
def get_order(order_id: str) -> str:
    """Look up one order by its id."""
    return shop.get_order(order_id)


clerk = Agent(role="order clerk", goal="Report the facts of an order",
              backstory="Careful and brief.", tools=[get_order], llm=llm, max_iter=4)
writer = Agent(role="support writer", goal="Write a reply to the customer",
               backstory="Polite and short.", llm=llm, max_iter=2)
facts = Task(description="Find the facts for this request: {request}",
             expected_output="Order facts", agent=clerk)
letter = Task(description="Write the reply. Request: {request}",
              expected_output="A short reply", agent=writer, context=[facts])
crew = Crew(agents=[clerk, writer], tasks=[facts, letter], process=Process.sequential)


class RefundFlow(Flow):
    """Code decides the order of the steps and whether money moves."""

    @start()
    def research(self):
        out = crew.kickoff(inputs={"request": shop.TASK})
        for i, task_out in enumerate(out.tasks_output):
            print(f"task {i + 1} ({task_out.agent}): {task_out.raw[:70]}")
        return out.raw

    @router(research)
    def gate(self):
        approved = True                           # stands in for a person's click
        return "approved" if approved else "refused"

    @listen("approved")
    def pay(self):
        return shop.refund_order("A-1001", 1299)

    @listen("refused")
    def stop(self):
        return "not refunded"


shop.reset()
print("flow result:", RefundFlow().kickoff())
print("refunds:", shop.refunds())
