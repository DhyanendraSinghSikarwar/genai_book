"""Permissions as data: one policy file, checked in code before every tool call (Cedar)."""
import cedarpy

POLICIES = """
permit(principal, action == Action::"read_ticket", resource)
  when { resource.owner == principal };

permit(principal, action == Action::"read_ticket", resource)
  when { principal.role == "hr" && resource.tenant == principal.tenant };

// The "has" tests matter: Cedar SKIPS a policy that raises an error, so without them a
// record with no tenant would silently switch this forbid off.
forbid(principal, action, resource)
  unless { principal has tenant && resource has tenant && resource.tenant == principal.tenant };
"""

ENTITIES = [
    {"uid": {"type": "User", "id": "asha"}, "attrs": {"tenant": "acme", "role": "employee"}, "parents": []},
    {"uid": {"type": "User", "id": "ravi"}, "attrs": {"tenant": "acme", "role": "hr"}, "parents": []},
    {"uid": {"type": "User", "id": "mei"}, "attrs": {"tenant": "globex", "role": "hr"}, "parents": []},
    {"uid": {"type": "Ticket", "id": "T-1"}, "parents": [],
     "attrs": {"tenant": "acme", "owner": {"__entity": {"type": "User", "id": "asha"}}}},
    # A broken record: somebody forgot the tenant.
    {"uid": {"type": "Ticket", "id": "T-9"}, "parents": [],
     "attrs": {"owner": {"__entity": {"type": "User", "id": "asha"}}}},
]


def allowed(user, action, ticket):
    request = {"principal": f'User::"{user}"', "action": f'Action::"{action}"',
               "resource": f'Ticket::"{ticket}"', "context": {}}
    return cedarpy.is_authorized(request, POLICIES, ENTITIES).allowed


if __name__ == "__main__":
    for user in ("asha", "ravi", "mei"):
        print(user, "read T-1:", allowed(user, "read_ticket", "T-1"))
    print("asha read T-9 (no tenant):", allowed("asha", "read_ticket", "T-9"))
    print("asha delete T-1:", allowed("asha", "delete_ticket", "T-1"), "(nothing permits it)")
