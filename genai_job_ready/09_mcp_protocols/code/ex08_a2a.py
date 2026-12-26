"""A2A: one agent hands a task to another agent. A rules-based "refund specialist", no model."""
import asyncio
import re

import httpx2
from a2a.client import ClientConfig, create_client
from a2a.helpers import (get_artifact_text, get_message_text, new_task_from_user_message,
                         new_text_message, new_text_part)
from a2a.server.agent_execution import AgentExecutor
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (AgentCapabilities, AgentCard, AgentInterface, AgentSkill, Role,
                       SendMessageRequest, TaskState)
from starlette.applications import Starlette

from localnet import Running, free_port
from shop_db import ShopDB, refund_block_reason


class RefundSpecialist(AgentExecutor):
    def __init__(self):
        self.db = ShopDB()

    async def execute(self, context, event_queue):
        if context.current_task is None:                   # first turn: announce the task
            await event_queue.enqueue_event(new_task_from_user_message(context.message))
        task = TaskUpdater(event_queue, context.task_id, context.context_id)
        found = re.search(r"\bO\d{4}\b", context.get_user_input())
        if not found:
            await task.requires_input(task.new_agent_message([new_text_part("Which order id?")]))
            return
        await task.start_work()
        order = self.db.order_for("C001", found.group())   # demo identity; use the caller's token
        if order is None:
            verdict = "No such order for this customer."
        else:
            reason = refund_block_reason(self.db, order)
            verdict = f"Not eligible: {reason}." if reason else f"Eligible for Rs {order['amount']}."
        await task.add_artifact([new_text_part(verdict)], name="eligibility")
        await task.complete()

    async def cancel(self, context, event_queue):
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()


def card(url: str) -> AgentCard:
    return AgentCard(
        name="Refund specialist", version="1.0.0", description="Checks whether an order can be refunded.",
        default_input_modes=["text/plain"], default_output_modes=["text/plain"],
        capabilities=AgentCapabilities(streaming=True),
        supported_interfaces=[AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0")],
        skills=[AgentSkill(id="refund-check", name="Refund check", tags=["refunds"],
                           description="Is this order eligible for a refund?")])


def build_app(base: str) -> Starlette:
    agent_card = card(f"{base}/a2a")
    handler = DefaultRequestHandler(RefundSpecialist(), InMemoryTaskStore(), agent_card)
    return Starlette(routes=create_agent_card_routes(agent_card) + create_jsonrpc_routes(handler, "/a2a"))


async def send(client, text: str, task=None):
    message = new_text_message(text, role=Role.ROLE_USER,
                               task_id=task[0] if task else None, context_id=task[1] if task else None)
    ids, state = None, None
    async for event in client.send_message(SendMessageRequest(message=message)):
        kind = event.WhichOneof("payload")
        if kind == "task":
            ids, state = (event.task.id, event.task.context_id), event.task.status.state
            print("   task          ", TaskState.Name(state))
        elif kind == "status_update":
            state = event.status_update.status.state
            note = get_message_text(event.status_update.status.message)
            print("   status_update ", TaskState.Name(state), note)
        elif kind == "artifact_update":
            print("   artifact      ", get_artifact_text(event.artifact_update.artifact))
    return ids, state


async def client_side(base: str):
    async with httpx2.AsyncClient(trust_env=False) as http:
        found = (await http.get(f"{base}/.well-known/agent-card.json")).json()
        print("agent card:", found["name"], "|", [s["id"] for s in found["skills"]],
              "|", found["supportedInterfaces"][0]["protocolVersion"])
        client = await create_client(base, ClientConfig(httpx_client=http))
        print("user: Can I get a refund?")
        ids, state = await send(client, "Can I get a refund?")
        if state == TaskState.TASK_STATE_INPUT_REQUIRED:
            print("user: Order O1001")
            await send(client, "Order O1001", task=ids)
        print("user: Refund for O1002?")
        await send(client, "Refund for O1002?")


def main():
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    with Running(build_app(base), port):
        asyncio.run(client_side(base))


if __name__ == "__main__":
    main()
