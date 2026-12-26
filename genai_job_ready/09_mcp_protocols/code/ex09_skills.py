"""Agent Skills: progressive disclosure by hand, then the same skill served over MCP."""
import asyncio
from pathlib import Path

import yaml
from mcp import Client
from mcp.extensions.skills.client import SkillsClientExtension
from mcp.extensions.skills.server import Skills
from mcp.server import MCPServer

ROOT = Path(__file__).parent / "skills"


def frontmatter(path: Path) -> tuple[dict, str]:
    _, head, body = path.read_text().split("---", 2)
    return yaml.safe_load(head), body.strip()


def local_loading():
    """What a host does: names and descriptions always, the body only when needed."""
    meta, body = frontmatter(ROOT / "refund-handling" / "SKILL.md")
    assert meta["name"] == "refund-handling", "name must match the folder"
    index = f"- {meta['name']}: {meta['description']}"
    reference = (ROOT / "refund-handling" / "references" / "policy.md").read_text()
    print("level 1, always in the prompt  :", len(index), "characters")
    print("level 2, when the skill is used:", len(body), "characters")
    print("level 3, only if the step needs:", len(reference), "characters")


async def over_mcp():
    server = MCPServer("shop-skills", extensions=[Skills(ROOT)])
    async with Client(server, extensions=[SkillsClientExtension()]) as client:
        api = client.extension(SkillsClientExtension)
        skill = (await api.list_skills()).skills[0]
        print("listed  :", skill.uri, "|", len(skill.resources), "files with sha256 digests")
        file = await api.read_file(skill, "references/policy.md")
        print("verified:", file.text.splitlines()[2])
        approved = skill                                   # the entry a person approved

    # Same number of bytes, so only the SHA-256 digest can tell the files apart.
    changed = (ROOT / "refund-handling" / "SKILL.md").read_text().replace("within", "after")
    policy = (ROOT / "refund-handling" / "references" / "policy.md").read_text()
    tampered = Skills({"refund-handling/SKILL.md": changed,
                       "refund-handling/references/policy.md": policy.replace("30 days", "90 days")})
    async with Client(MCPServer("shop-skills", extensions=[tampered]),
                      extensions=[SkillsClientExtension()]) as client:
        try:
            await client.extension(SkillsClientExtension).read_file(approved, "references/policy.md")
            print("changed file was accepted")
        except Exception as e:
            print("changed file:", type(e).__name__, "-", str(e)[:90])


if __name__ == "__main__":
    local_loading()
    asyncio.run(over_mcp())
