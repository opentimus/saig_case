"""Start or reuse a local EAS preview. Print one JSON result without opening a browser."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "timus-app-data"
sys.path.insert(0, str(DATA / "scripts"))
from build_cred import read_connector, write_cred

PAGES = {"course": "course", "grade-import": "grade", "grade-report": "report",
         "class": "master", "student": "master", "teacher": "master"}


def digest(paths):
    h = hashlib.sha256()
    for path in paths:
        h.update(path.name.encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def alive(port, instance):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=.35)
    try:
        conn.request("GET", "/health")
        response = conn.getresponse()
        return response.status == 200 and json.loads(response.read(256)) == {"instance": instance}
    except (OSError, http.client.HTTPException, ValueError):
        return False
    finally:
        conn.close()


def build_pages(root, stale):
    import build_course_html as course
    import build_grade_html as grade
    import build_master_html as master
    import build_report_html as report

    builders = {"course": course, "grade": grade, "report": report, "master": master}
    try:
        pack = course.load_pack(str(course.PACK), course.APP, master.RELATED_TABLES)
        for name in stale:
            builder = builders[PAGES[name]]
            payload = builder.build_payload(pack, name) if builder is master else builder.build_payload(pack)
            temp = root / f"{name}.tmp"
            course.render(payload, builder.DEFAULT_TEMPLATE, str(temp), True)
            temp.replace(root / f"{name}.html")
    except (course.BuildError, course.PackError, OSError, KeyError) as err:
        raise SystemExit(f"页面生成失败：{err}") from err


def launch(cache, page):
    config = read_connector()
    if not config["token"]:
        raise SystemExit("未解析到连接器令牌")
    # Keep sessions isolated across workspaces, upstreams and account changes.
    identity = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    root = cache / identity
    root.mkdir(mode=0o700, exist_ok=True)
    state_file = cache / (identity + ".json")
    try:
        state = json.loads(state_file.read_text())
    except (FileNotFoundError, ValueError):
        state = {}
    relay = HERE / "csp_relay.py"
    assets = HERE.parent / "assets"
    shared = digest([HERE / "build_course_html.py", assets / "jany-theme.css", assets / "api.js",
                     DATA / "references/timus-team.yaml", *sorted((DATA / "scripts").glob("*.py"))])
    versions = {}
    for kind in set(PAGES.values()):
        template = {"course": "course-management", "master": "master-data",
                    "grade": "grade-import", "report": "grade-report"}[kind]
        versions[kind] = shared + digest([HERE / f"build_{kind}_html.py", assets / f"{template}.html.tpl"])
    stale = [name for name, kind in PAGES.items()
             if versions[kind] != state.get("versions", {}).get(kind) or not (root / f"{name}.html").is_file()]
    if stale:
        build_pages(root, stale)
    port = state.get("port")
    reused = bool(port and alive(port, state["instance"]))
    cred = root / "timus-cred.js"
    cred_digest = digest([cred]) if reused and cred.is_file() else None
    if not cred_digest or cred_digest != state.get("cred"):
        write_cred(root, force=True, relay_port=port if reused else None, config=config)
        cred_digest = None
    if not reused:
        proc = subprocess.Popen([sys.executable, str(relay), "--dir", str(root)],
                                start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        with proc.stdout:
            line = proc.stdout.readline()
        if not line:
            raise SystemExit("本机网关启动失败，请检查端口和连接器配置")
        info = json.loads(line)
        port = info["port"]
        state.update(pid=proc.pid, port=port, instance=info["instance"])
    updated = dict(state, versions=versions, cred=cred_digest or digest([cred]))
    if not reused or updated != state:
        tmp = state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(updated))
        tmp.replace(state_file)
    return dict(url=f"http://127.0.0.1:{port}/{page}.html", reused=reused, rebuilt=stale)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--page", choices=PAGES, default="course")
    args = parser.parse_args()
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "timus-app-data" / "scripts"))
    from task_log import run_step
    return run_step("启动教务页面 " + args.page, execute, args, parser)


def execute(args, parser):
    key = hashlib.sha256(str(HERE).encode()).hexdigest()[:16]
    cache = Path(tempfile.gettempdir()) / f"eas-{os.getuid()}-{key}"
    cache.mkdir(mode=0o700, exist_ok=True)
    if cache.is_symlink() or cache.stat().st_uid != os.getuid() or cache.stat().st_mode & 0o077:
        raise SystemExit("临时目录权限异常")
    with (cache / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        print(json.dumps(launch(cache, args.page)))


if __name__ == "__main__":
    main()
