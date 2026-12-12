"""Independent CLI for the Agent Control Plane."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import tomllib

from .catalog import CatalogError
from .generations import Generations


ROOT = Path(__file__).resolve().parents[1]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m controlplane")
    p.add_argument("--state", type=Path, default=ROOT / ".state" / "catalog")
    groups = p.add_subparsers(dest="group", required=True)
    groups.add_parser("inventory")
    groups.add_parser("runtimes", help="observe versions in the project's mise configuration")
    groups.add_parser("harnesses", help="observe local CLI availability and package metadata")
    groups.add_parser("products", help="show evaluated products and the scope of their qualification")
    models = groups.add_parser("project", help="scoped role and model configuration").add_subparsers(dest="action", required=True)
    models.add_parser("show").add_argument("project")
    model_plan = models.add_parser("plan")
    model_plan.add_argument("project")
    model_plan.add_argument("policy", type=Path, help="reviewable JSON with roles, scopes and limits")
    jobs = groups.add_parser("run", help="registered jobs through the private owner service")
    jobs.add_argument("--owner-state", type=Path, default=Path("ButlerPrivateState/web"))
    group = jobs.add_subparsers(dest="action", required=True)
    group.add_parser("list")
    plan = group.add_parser("plan", help="register a skill-inventory job for owner confirmation")
    plan.add_argument("project")
    plan.add_argument("job")
    for action in ("status", "stop", "start"):
        group.add_parser(action).add_argument("plan_id")
    cat = groups.add_parser("catalog").add_subparsers(dest="action", required=True)
    obs = cat.add_parser("status")
    obs.add_argument("project")
    cs = groups.add_parser("change").add_subparsers(dest="action", required=True)
    for kind in ("plan", "rollback"):
        cmd = cs.add_parser(kind, help="prepare an owner-reviewable change")
        cmd.add_argument("project")
        cmd.add_argument("generation")
    for kind in ("apply", "show"):
        cs.add_parser(kind).add_argument("change_id")
    return p


def execute(args) -> dict:
    if args.group == "harnesses":
        from .harnesses import inventory
        return inventory()
    if args.group == "run":
        try:
            from butler.web.owner_client import local_job
        except ModuleNotFoundError as exc:
            if exc.name != "butler":
                raise
            raise CatalogError("run requires the optional AI Butler owner client on PYTHONPATH") from exc
        body = ({k: getattr(args, k) for k in ("project", "job")} if args.action == "plan"
                else {"plan_id": args.plan_id} if hasattr(args, "plan_id") else {})
        return local_job(args.owner_state, args.action, body)
    if args.group == "runtimes":
        from .runtimes import inventory
        return inventory(ROOT)
    if args.group == "products":
        return json.loads(Path(__file__).with_name("products.json").read_text())
    if args.group == "inventory":
        from .harnesses import inventory as harness_inventory
        project_tools = tomllib.loads((ROOT / "mise.toml").read_text())["tools"]
        return {
            "schema_version": 1,
            "language_runtimes": {"manager": "mise", "project_requests": project_tools},
            "harness_observations": harness_inventory(),
            "runtime_verification": "unverified",
        }
    with Generations(args.state) as store:
        if args.group == "project":
            from .projects import ProjectModels
            models = ProjectModels(store)
            if args.action == "show":
                return models.show(args.project)
            if args.policy.stat().st_size > 262144:
                raise CatalogError("model policy file is too large")
            return models.plan(args.project, json.loads(args.policy.read_bytes()))
        if args.group == "catalog":
            return store.observe(args.project)
        if args.action in ("plan", "rollback"):
            return store.plan(args.project, args.generation, rollback=args.action == "rollback")
        if args.action == "show":
            return store.change(args.change_id)
        return store.apply(args.change_id)


def main() -> int:
    args = parser().parse_args()
    try:
        result = execute(args)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
