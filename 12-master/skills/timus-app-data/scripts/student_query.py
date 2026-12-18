"""Build remote request parameters only. Never accept filter values from visitors."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "student-permissions/scripts"))
import permissions
from pack_lib import is_placeholder, PackError


def plan(keys, first=False, *, verify_only=False):
    """One binding snapshot per phase. Never return values from student records."""
    if not isinstance(keys, list) or any(not isinstance(k, str) for k in keys):
        raise ValueError("invalid fields")
    keys = list(dict.fromkeys(keys))
    student_name, app = permissions.binding()
    if not student_name or is_placeholder(student_name):
        raise ValueError("missing binding")
    policy = permissions.state((student_name, app))
    names = policy["fields"]
    allowed = [k for k in keys if k in policy["allowed"]]
    result = dict(avatar_name=student_name, scope=policy["scope"], allowed=allowed,
                  denied=[k for k in keys if k in names and k not in allowed],
                  unknown=[k for k in keys if k not in names])
    if verify_only or (not first and not allowed):
        return result
    key = names["student_name"]
    result["request"] = dict(app_name=app["team_code"], page_num="1", page_size="2",
                table_name=app["tables"]["student"]["platform"]["zh"],
                query_fields=[dict(name=key, operator="eq", value=student_name)],
                return_fields=list(dict.fromkeys([key] + [names[k] for k in allowed])))
    return result


def query(keys):
    result = plan(keys, first=True)
    if result["denied"] or result["unknown"]:
        raise ValueError("field disabled")
    return result["request"]


if __name__ == "__main__":
    try:
        print(json.dumps(query(sys.argv[1:]), ensure_ascii=False))
    except Exception:
        sys.exit("学生查询参数不可用")
