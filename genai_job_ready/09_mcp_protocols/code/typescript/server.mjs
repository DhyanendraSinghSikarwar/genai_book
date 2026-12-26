// The smallest TypeScript MCP server, over stdio (official SDK v2).
import { McpServer } from "@modelcontextprotocol/server";
import { serveStdio } from "@modelcontextprotocol/server/stdio";
import { z } from "zod";

serveStdio(() => {
  const server = new McpServer({ name: "shop-ts", version: "1.0.0" });
  server.registerTool(
    "get_status",
    { description: "Status of one order.", inputSchema: z.object({ order_id: z.string() }) },
    async ({ order_id }) => ({
      content: [{ type: "text", text: order_id === "O1001" ? "delivered" : "not found" }],
    }),
  );
  return server;
});
