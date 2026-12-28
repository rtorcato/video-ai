"""Generate a clip or a still with the user's own Higgsfield credits, never without a yes for the price.

  python3 generate.py price <model> --prompt TEXT [--<param> VALUE ...]   -> cost, balance, and the yes code
  python3 generate.py run   <model> --prompt TEXT [...] --yes CODE [--id NAME] [--licence own]
  python3 generate.py fetch <job id>       -> wait for a job `run` started and add its file; spends nothing
  python3 generate.py log                  -> what was spent on this video

All four take --dir DIR, the video's folder (default: here). <model> and the params are the official
`higgsfield` CLI's own (`higgsfield model get <model>`). This script never installs the CLI or logs in.

The yes code is the price plus a hash of the folder, the model, every setting and how often this exact
generation has been run. A changed price or setting needs a new code, and a code works once. `run`
re-prices first, so it can't spend on a stale quote. An unreadable price or balance stops.

Local files are refused: the CLI uploads them, even to price a job. Pass upload or job ids instead.

Finished files go to clips/ and into clips.json as source "generated", with licence "unknown" unless
--licence own, so the render stops until the user has decided they may use them. Every submission is
recorded in higgsfield-log.json before it is sent.

Stdlib only; ffprobe, when present, reads a video's length. Needs the `higgsfield` CLI.
"""
import contextlib
import datetime
import hashlib
import http.client
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

LOG = "higgsfield-log.json"
LOCK = "higgsfield-log.lock"
MANIFEST = "clips.json"
# params that name a media file: the CLI uploads a path given to any of these
MEDIA = {"image", "video", "audio", "image_references", "video_references", "audio_references",
         "start_image", "end_image"}
# flags that change how the CLI behaves, not what it makes; this script sets the ones it needs
RESERVED = {"wait", "wait_timeout", "wait_interval", "json", "no_color", "help", "h", "version"}
VIDEO_EXT, STILL_EXT = (".mp4", ".mov", ".webm"), (".png", ".jpg", ".jpeg", ".webp")
FAILED = ("failed", "nsfw", "ip_detected", "canceled", "cancelled")
UUID = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
NEEDS_YES = 3


class Stop(Exception):
    """A reason to stop, shown to the user as it is."""


# ---------- arguments ----------

def parse_params(argv):
    """(own options, [(name, value)]) from the arguments after the model."""
    own, params, seen, i = {"dir": ".", "yes": None, "id": None, "licence": "unknown"}, [], set(), 0
    while i < len(argv):
        a = argv[i]
        if not a.startswith("--"):
            raise Stop(f"unexpected argument {a!r}: every setting is --name value")
        name, eq, value = a[2:].partition("=")
        if not eq:
            if i + 1 >= len(argv):
                raise Stop(f"--{name} needs a value (for a switch write --{name} true)")
            value, i = argv[i + 1], i + 1
        i += 1
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", name):
            raise Stop(f"not a setting name: --{name}")
        key = name.replace("-", "_")
        if key in seen and key not in MEDIA:  # several reference files are normal
            raise Stop(f"--{name} is given twice")
        seen.add(key)
        if key in own:
            own[key] = value
            continue
        check_value(key, name, value)
        params.append((name, value))
    if own["licence"] not in ("unknown", "own"):
        raise Stop("--licence is 'own' or left out")
    if own["id"] is not None and not NAME.fullmatch(own["id"]):
        raise Stop("--id may hold letters, digits, dot, dash and underscore")
    return own, params


def check_value(key, name, value):
    """Refuse a setting that would change what the CLI does, or make it read or upload a local file."""
    if key in RESERVED:
        raise Stop(f"--{name} is not a generation setting")
    if value.startswith("-") and not re.fullmatch(r"-\d+(\.\d+)?", value):
        raise Stop(f"--{name}: a value can't start with '-'")
    if value.strip().startswith("@"):
        raise Stop(f"--{name}: a value can't start with '@', which makes the CLI read a file")
    if key == "model" and value.strip().lower() == "auto":
        raise Stop("name the model: 'auto' has no price to agree to")
    if key in MEDIA:
        if not UUID.fullmatch(value):
            raise Stop(f"--{name} takes an upload id or a job id, not a file. To use your own file, run "
                       "`higgsfield upload create <file>` yourself (it sends the file to Higgsfield) and pass the id")
    elif key != "prompt" and names_a_file(value):
        raise Stop(f"--{name}: {value!r} names a file here, and the CLI would upload it")


def names_a_file(value):
    """True when the value, or an item of it as a list, is a path that exists."""
    for part in [value, *re.split(r"""[,\[\]"']""", value)]:
        part = part.strip().removeprefix("file://")
        if part and os.path.exists(os.path.expanduser(part)):
            return True
    return False


def check_model(model):
    if not re.fullmatch(r"[a-z0-9_]+", model) or model in ("auto", "workflow"):
        raise Stop(f"name one model (see `higgsfield model list`), not {model!r}")


def flags(params):
    return [x for name, value in params for x in (f"--{name}", value)]


# ---------- the CLI ----------

def cli(args, timeout):
    exe = shutil.which("higgsfield")
    if not exe:
        raise Stop("the `higgsfield` CLI is not installed. This skill doesn't install it: see SKILL.md")
    # Windows runs a .cmd through cmd.exe, which reads these in an argument as commands of its own
    if exe.lower().endswith((".cmd", ".bat")) and any(re.search(r'[&|<>^%!"\r\n]', a) for a in args):
        raise Stop('on Windows, a setting or prompt can\'t hold any of & | < > ^ % ! " or a line break')
    # no stdin, so the CLI can't sit waiting at a login or confirm prompt
    return subprocess.run([exe, *args], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)


def cli_json(args, timeout=120):
    what = "higgsfield " + " ".join(args[:2])
    try:
        r = cli(args, timeout)
    except subprocess.TimeoutExpired:
        raise Stop(f"`{what}` did not answer in {timeout} s") from None
    if r.returncode != 0:
        raise Stop(f"`{what}` failed: {r.stderr.strip()[-600:] or 'no message'}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise Stop(f"`{what}` did not print JSON; is the CLI up to date?") from None


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def fmt(credits):
    return f"{credits:.4f}".rstrip("0").rstrip(".")


def price_of(model, params):
    data = cli_json(["generate", "cost", model, *flags(params), "--json"])
    cost = data.get("credits") if isinstance(data, dict) else None
    if not number(cost) or cost <= 0:
        raise Stop("the price is unknown, so nothing is generated")
    return cost


def balance():
    data = cli_json(["account", "status", "--json"])
    left = data.get("credits") if isinstance(data, dict) else None
    if not number(left):
        raise Stop("the balance can't be read, so nothing is generated")
    return left


# ---------- the log and the manifest ----------

@contextlib.contextmanager
def locked(folder):
    path = folder / LOCK
    for _ in range(100):
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            time.sleep(0.1)
    else:
        raise Stop(f"{path} is held by another run. If none is running, delete it")
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def read_json(path, key):
    """The object in `path`, whose `key` is a list; an empty one when there is no file."""
    if not path.is_file():
        return {key: []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not all(isinstance(x, dict) for x in data[key]):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise Stop(f"{path} is not readable as expected; fix it first") from None
    return data


def write_json(path, data):
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(part, path)


def read_log(folder):
    return read_json(folder / LOG, "generations")


def read_manifest(folder):
    data = read_json(folder / MANIFEST, "clips")
    data.setdefault("version", 1)
    return data


def update_entry(folder, code, change):
    with locked(folder):
        log = read_log(folder)
        entry = next(e for e in log["generations"] if e["yes"] == code)
        change(entry)
        write_json(folder / LOG, log)


# ---------- quoting ----------

def yes_code(spec, cost, log):
    """The code that agrees to `cost` for this spec, now that the log holds what it holds."""
    runs = sum(e.get("spec") == spec for e in log["generations"])
    return f"{fmt(cost)}-{hashlib.sha256(f'{spec}|{fmt(cost)}|{runs}'.encode()).hexdigest()[:8]}"


def quote(folder, model, params, log):
    """(cost, balance, spec, code) for this generation as it stands now."""
    cost, left = price_of(model, params), balance()
    spec = hashlib.sha256(json.dumps([str(folder), model, sorted(params)]).encode()).hexdigest()[:16]
    return cost, left, spec, yes_code(spec, cost, log)


def show(model, params, cost, left, code):
    settings = " ".join(f"{n}={v}" for n, v in params if n != "prompt")
    print(f"model     {model}")
    print(f"settings  {settings or '(defaults)'}")
    print(f"prompt    {dict(params).get('prompt', '(none)')}")
    print(f"cost      {fmt(cost)} credits")
    if cost > left:
        print(f"balance   {fmt(left)} credits: not enough for this")
    else:
        print(f"balance   {fmt(left)} credits ({fmt(left - cost)} after)")
        print(f"after the user says yes to {fmt(cost)} credits, run it with:  --yes {code}")


# ---------- results ----------

def job_ids(data):
    """The job ids in `generate create`'s answer: ids, or objects that carry one."""
    if isinstance(data, dict):
        data = data.get("job_ids") or data.get("jobs") or [data]
    if not isinstance(data, list):
        return []
    ids = [x.get("id") or x.get("job_id") if isinstance(x, dict) else x for x in data]
    return [x for x in ids if isinstance(x, str) and UUID.fullmatch(x)]


def download(url, dest):
    if urllib.parse.urlparse(url).scheme != "https":
        raise OSError("the result is not an https address")
    part = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "video-ai"})
    try:
        with urllib.request.urlopen(request, timeout=300) as response, open(part, "wb") as out:
            if urllib.parse.urlparse(response.geturl()).scheme != "https":
                raise OSError("the download left https")
            shutil.copyfileobj(response, out)
            # a connection that drops early raises nothing: the bytes still owed are the only sign
            if response.length:
                raise OSError(f"cut short, {response.length} bytes missing")
        os.replace(part, dest)
    finally:
        part.unlink(missing_ok=True)


def seconds(path, asked):
    """How long the clip shows: the file's own length, else what was asked for, else 5."""
    if path.suffix in VIDEO_EXT and shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                            str(path)], capture_output=True, text=True)
        with contextlib.suppress(ValueError):
            length = math.floor(float(r.stdout.strip()) * 100) / 100
            if length > 0:
                return length
    with contextlib.suppress(TypeError, ValueError):
        if path.suffix in VIDEO_EXT and float(asked) > 0:
            return float(asked)
    return 5


def collect(folder, code, job):
    """Wait for one job and add its file to clips/ and clips.json. True when the file is there."""
    later = f"later, without spending again:  python3 generate.py fetch {job}"
    try:
        with contextlib.suppress(subprocess.TimeoutExpired):
            cli(["generate", "wait", job, "--timeout", "20m", "--quiet"], timeout=1300)
        info = cli_json(["generate", "get", job, "--json"])
    except Stop as e:
        print(f"job {job}: {e}\n{later}")
        return False
    if isinstance(info, list) and info:
        info = info[0]
    info = info if isinstance(info, dict) else {}
    status = str(info.get("status") or "unknown")
    update_entry(folder, code, lambda e: e["jobs"].update({job: status}))
    if status in FAILED:
        print(f"job {job} ended as {status!r}. Higgsfield usually refunds a failed job; check the account")
        return False
    url = info.get("result_url")
    if status != "completed" or not isinstance(url, str):
        print(f"job {job} is {status!r}, no file yet; {later}")
        return False
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if ext not in VIDEO_EXT + STILL_EXT:
        print(f"job {job}: not a video or a still this can use: {url}")
        return False

    entry = next(e for e in read_log(folder)["generations"] if e["yes"] == code)
    taken = {c.get("id") for c in read_manifest(folder)["clips"]}
    base = entry["id"] if NAME.fullmatch(str(entry["id"] or "")) else f"hf-{job[:8]}"
    clips_dir = folder / "clips"
    clips_dir.mkdir(exist_ok=True)
    name, n = base, 1
    while name in taken or any((clips_dir / (name + e)).exists() for e in VIDEO_EXT + STILL_EXT):
        n += 1
        name = f"{base}-{n}"
    dest = clips_dir / (name + ext)
    try:
        download(url, dest)
    except (OSError, http.client.HTTPException) as e:
        print(f"job {job} finished but the download failed ({e}); {later}")
        return False
    length = seconds(dest, entry["params"].get("duration"))
    with locked(folder):
        manifest = read_manifest(folder)
        manifest["clips"].append({
            "id": name, "file": f"clips/{dest.name}", "in": 0, "out": length, "source": "generated",
            "tool": "Higgsfield", "model": entry["model"], "prompt": entry["params"].get("prompt", ""),
            "credits_spent": round(entry["credits"] / max(1, len(entry["jobs"])), 4),
            "licence": entry["licence"], "credit": "Generated with Higgsfield"})
        write_json(folder / MANIFEST, manifest)
    update_entry(folder, code, lambda e: e["files"].update({job: f"clips/{dest.name}"}))
    print(f"added {folder / 'clips' / dest.name} to {MANIFEST} as {name!r}")
    if entry["licence"] == "unknown":
        print("its licence is 'unknown', so the render stops: set it to 'own' once the user confirms "
              "Higgsfield's terms let them use it")
    return True


# ---------- commands ----------

def video_folder(path):
    folder = Path(path).expanduser().resolve()
    if not folder.is_dir():
        raise Stop(f"no such folder: {path}")
    return folder


def price_or_run(mode, model, rest):
    check_model(model)
    own, params = parse_params(rest)
    folder = video_folder(own["dir"])
    # both files are read before anything is spent, so a broken one can't lose a result
    read_manifest(folder)
    cost, left, spec, code = quote(folder, model, params, read_log(folder))
    if mode == "price":
        show(model, params, cost, left, code)
        return 0 if cost <= left else 1
    if cost > left:
        show(model, params, cost, left, code)
        raise Stop("nothing was generated")
    with locked(folder):
        log = read_log(folder)
        fresh = yes_code(spec, cost, log)  # again, under the lock: another run may have used it
        agreed = own["yes"] == fresh
        if agreed:  # recorded before it is sent: the code is spent even if the answer never arrives
            log["generations"].append({
                "yes": fresh, "spec": spec, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                "model": model, "params": dict(params), "credits": cost, "id": own["id"], "licence": own["licence"],
                "status": "sending", "jobs": {}, "files": {}})
            write_json(folder / LOG, log)
    if not agreed:
        if own["yes"]:
            print("that yes is not for this price and these settings, or was already used.\n")
        show(model, params, cost, left, fresh)
        print("nothing was generated.")
        return NEEDS_YES

    unsure = ("it may or may not have been submitted. Look at `higgsfield generate list` before running "
              "anything again")
    try:
        ids = job_ids(cli_json(["generate", "create", model, *flags(params), "--json"], timeout=600))
    except Stop as e:
        update_entry(folder, fresh, lambda x: x.update(status="unknown"))
        raise Stop(f"{e}\n{unsure}") from None
    if not ids:
        update_entry(folder, fresh, lambda x: x.update(status="unknown"))
        raise Stop(f"no job id came back; {unsure}")
    update_entry(folder, fresh, lambda x: x.update(status="sent", jobs={j: "sent" for j in ids}))
    print(f"sent: {', '.join(ids)} ({fmt(cost)} credits)")
    ok = [collect(folder, fresh, j) for j in ids]
    return 0 if all(ok) else 1


def fetch(job, rest):
    own, params = parse_params(rest)
    if params:
        raise Stop("fetch takes only --dir")
    folder = video_folder(own["dir"])
    read_manifest(folder)
    entry = next((e for e in read_log(folder)["generations"] if job in e.get("jobs", {})), None)
    if not entry:
        raise Stop(f"{folder / LOG} has no job {job}")
    if job in entry["files"]:
        print(f"already fetched: {entry['files'][job]}")
        return 0
    return 0 if collect(folder, entry["yes"], job) else 1


def spent(rest):
    own, params = parse_params(rest)
    if params:
        raise Stop("log takes only --dir")
    entries = read_log(video_folder(own["dir"]))["generations"]
    total = failed = 0.0
    for e in entries:
        states = list(e["jobs"].values())
        lost = bool(states) and all(s in FAILED for s in states)
        total += e["credits"]
        failed += e["credits"] if lost else 0
        print(f"{e['at']}  {e['model']:<20} {fmt(e['credits']):>8} credits  {', '.join(states) or e['status']}")
    print(f"{fmt(total)} credits quoted for {len(entries)} generation(s) in this folder")
    if failed:
        print(f"{fmt(failed)} of them on failed jobs, which Higgsfield usually refunds; check the account")
    return 0


def main(argv):
    try:
        if argv[:1] == ["log"]:
            return spent(argv[1:])
        if len(argv) >= 2 and argv[0] in ("price", "run"):
            return price_or_run(argv[0], argv[1], argv[2:])
        if len(argv) >= 2 and argv[0] == "fetch":
            return fetch(argv[1], argv[2:])
        print(__doc__)
        return 0 if argv[:1] in ([], ["-h"], ["--help"]) else 2
    except Stop as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
