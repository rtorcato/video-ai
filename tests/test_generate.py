"""video-generate: nothing is spent without a yes for this price and these settings.

The `higgsfield` CLI here is a fake written by the test: no network, no account, no credits. PATH holds only
the fake and HOME is empty, so the real CLI can't be reached even if the fake were missing.
Run from the repo root: python -m unittest discover -s tests
"""
import contextlib
import http.client
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "video-generate" / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "video-basic" / "scripts"))
import clips  # noqa: E402
import generate  # noqa: E402

JOB = "11111111-2222-3333-4444-555555555555"
JOB2 = "66666666-7777-8888-9999-000000000000"

FAKE = '''#!%s
import json, os, sys
from pathlib import Path
here = Path(__file__).resolve().parent
state = json.loads((here / "state.json").read_text())
args = sys.argv[1:]
with open(here / "calls.jsonl", "a") as f:
    f.write(json.dumps(args) + "\\n")
key = " ".join(args[:2])
answer = state.get(key)
if answer is None:
    sys.exit(0)
if "fail" in answer:
    print(answer["fail"], file=sys.stderr)
    sys.exit(4)
print(answer["out"])
'''


def out(data):
    return {"out": json.dumps(data)}


class Response(io.BytesIO):
    length = 0  # nothing left to arrive

    def __init__(self, url, body=b"made by a fake"):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


def served(raw, url):
    """The real response object urllib hands back, reading `raw` as if it came off the wire."""
    sock = mock.Mock()
    sock.makefile.return_value = io.BytesIO(raw)
    response = http.client.HTTPResponse(sock)
    response.begin()
    response.url = url
    return response


@unittest.skipIf(os.name == "nt", "the fake CLI is a shebang script")
class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin, self.video = self.tmp / "bin", self.tmp / "video"
        self.bin.mkdir()
        self.video.mkdir()
        fake = self.bin / "higgsfield"
        fake.write_text(FAKE % sys.executable)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.state = {
            "generate cost": out({"credits": 15}),
            "account status": out({"credits": 270, "email": "someone@example.com", "subscription_plan_type": "starter"}),
            "generate create": out([JOB]),
            "generate get": out({"id": JOB, "status": "completed", "result_url": "https://cdn.example/a/result.png"}),
        }
        self.save()
        env = mock.patch.dict(os.environ, {"PATH": str(self.bin), "HOME": str(self.tmp)})
        env.start()
        self.addCleanup(env.stop)
        self.assertEqual(shutil.which("higgsfield"), str(fake))
        self.downloaded = []

        def urlopen(request, timeout):
            self.downloaded.append(request.full_url)
            return Response(request.full_url)

        net = mock.patch("urllib.request.urlopen", urlopen)
        net.start()
        self.addCleanup(net.stop)

    def save(self):
        (self.bin / "state.json").write_text(json.dumps(self.state))

    def calls(self, verb=None):
        f = self.bin / "calls.jsonl"
        all_ = [json.loads(x) for x in f.read_text().splitlines()] if f.is_file() else []
        return [a for a in all_ if verb is None or a[:2] == ["generate", verb]]

    def run_(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = generate.main([*argv, "--dir", str(self.video)])
        return code, buf.getvalue()

    BASE = ("seedance_2_5", "--prompt", "a harbour at dawn", "--duration", "5", "--draft", "true")

    def yes(self, *args):
        code, text = self.run_("price", *(args or self.BASE))
        self.assertEqual(code, 0, text)
        return text.rsplit("--yes ", 1)[1].split()[0]

    def log(self):
        return json.loads((self.video / generate.LOG).read_text())["generations"]

    def manifest(self):
        return json.loads((self.video / "clips.json").read_text())["clips"]


class Spending(Case):
    def test_price_shows_cost_and_balance_and_spends_nothing(self):
        code, text = self.run_("price", *self.BASE)
        self.assertEqual(code, 0)
        self.assertIn("cost      15 credits", text)
        self.assertIn("balance   270 credits (255 after)", text)
        self.assertNotIn("example.com", text)  # the account's address stays out of the output
        self.assertEqual(self.calls("create"), [])
        self.assertEqual(sorted(p.name for p in self.video.iterdir()), [])

    def test_run_without_a_yes_spends_nothing(self):
        for extra in ((), ("--yes", "15"), ("--yes", "15-00000000"), ("--yes", "")):
            code, text = self.run_("run", *self.BASE, *extra)
            self.assertEqual(code, generate.NEEDS_YES, (extra, text))
            self.assertIn("nothing was generated", text)
        self.assertEqual(self.calls("create"), [])

    def test_a_changed_price_asks_again(self):
        code_ = self.yes()
        self.state["generate cost"] = out({"credits": 30})
        self.save()
        code, text = self.run_("run", *self.BASE, "--yes", code_)
        self.assertEqual(code, generate.NEEDS_YES)
        self.assertIn("cost      30 credits", text)
        self.assertEqual(self.calls("create"), [])

    def test_a_changed_setting_asks_again_even_at_the_same_price(self):
        code_ = self.yes()
        for changed in (("seedance_2_0", *self.BASE[1:]), (*self.BASE[:2], "a harbour at dusk", *self.BASE[3:]),
                        (*self.BASE, "--resolution", "1080p"), self.BASE[:-2]):
            code, _ = self.run_("run", *changed, "--yes", code_)
            self.assertEqual(code, generate.NEEDS_YES, changed)
        self.assertEqual(self.calls("create"), [])

    def test_a_yes_from_another_folder_does_not_count(self):
        code_ = self.yes()
        other = self.tmp / "other"
        other.mkdir()
        self.video = other
        self.assertEqual(self.run_("run", *self.BASE, "--yes", code_)[0], generate.NEEDS_YES)
        self.assertEqual(self.calls("create"), [])

    def test_a_yes_works_once(self):
        code_ = self.yes()
        self.assertEqual(self.run_("run", *self.BASE, "--yes", code_)[0], 0)
        code, text = self.run_("run", *self.BASE, "--yes", code_)
        self.assertEqual(code, generate.NEEDS_YES)
        self.assertIn("already used", text)
        self.assertEqual(len(self.calls("create")), 1)

    def test_a_yes_is_spent_even_when_the_answer_is_lost(self):
        for answer in ({"fail": "connection reset"}, {"out": "not json"}, out({"message": "queued"})):
            self.state["generate create"] = answer
            self.save()
            code_ = self.yes()
            code, text = self.run_("run", *self.BASE, "--yes", code_)
            self.assertEqual(code, 1, text)
            self.assertIn("generate list", text)
            self.assertEqual(self.run_("run", *self.BASE, "--yes", code_)[0], generate.NEEDS_YES)
        self.assertEqual(len(self.calls("create")), 3)
        self.assertEqual([e["status"] for e in self.log()], ["unknown"] * 3)

    def test_an_unknown_price_stops(self):
        for answer in (out({}), out({"credits": None}), out({"credits": "15"}), out({"credits": True}), out([]),
                       out({"credits": 0}), out({"credits": -1}), {"out": '{"credits": NaN}'}, {"out": "15 credits"},
                       {"fail": "No model"}):
            self.state["generate cost"] = answer
            self.save()
            code, text = self.run_("run", *self.BASE, "--yes", "15-00000000")
            self.assertEqual(code, 1, (answer, text))
        self.assertEqual(self.calls("create"), [])

    def test_an_unknown_balance_stops(self):
        for answer in (out({"email": "someone@example.com"}), {"fail": "Session expired"}):
            self.state["account status"] = answer
            self.save()
            code, text = self.run_("price", *self.BASE)
            self.assertEqual(code, 1)
            self.assertNotIn("--yes", text)
            self.assertNotIn("example.com", text)

    def test_too_small_a_balance_stops(self):
        self.state["account status"] = out({"credits": 10})
        self.save()
        code, text = self.run_("price", *self.BASE)
        self.assertEqual(code, 1)
        self.assertIn("not enough", text)
        self.assertNotIn("--yes", text)
        self.assertEqual(self.run_("run", *self.BASE, "--yes", "15-00000000")[0], 1)
        self.assertEqual(self.calls("create"), [])

    def test_a_broken_clips_json_or_log_stops_before_spending(self):
        for name in ("clips.json", generate.LOG):
            (self.video / name).write_text("{")
            code, text = self.run_("run", *self.BASE, "--yes", "15-00000000")
            self.assertEqual(code, 1, text)
            (self.video / name).rename(self.tmp / f"broken-{name}")
        self.assertEqual(self.calls("create"), [])

    def test_no_cli_stops(self):
        (self.bin / "higgsfield").rename(self.bin / "elsewhere")
        code, text = self.run_("price", *self.BASE)
        self.assertEqual(code, 1)
        self.assertIn("doesn't install it", text)

    def test_it_never_installs_or_logs_in(self):
        self.run_("run", *self.BASE, "--yes", self.yes())
        self.assertEqual({a[0] for a in self.calls()}, {"generate", "account"})


class Arguments(Case):
    def refused(self, *args):
        for mode in ("price", "run"):
            code, text = self.run_(mode, *args)
            self.assertEqual(code, 1, (args, text))
        self.assertEqual(self.calls(), [], args)  # not even priced: pricing uploads files
        return text

    def test_local_files_are_never_handed_to_the_cli(self):
        photo = self.tmp / "me.png"
        photo.write_bytes(b"x")
        for flag in ("--start-image", "--start_image", "--end-image", "--image", "--video", "--audio",
                     "--image-references", "--video_references", "--audio-references"):
            for value in (str(photo), "./missing.png", f"{JOB},{photo}"):
                self.assertIn("upload create", self.refused("seedance_2_5", "--prompt", "x", flag, value))
        for flag in ("--sketch", "--whatever"):
            self.assertIn("would upload", self.refused("seedance_2_5", flag, str(photo)))
        self.assertIn("would upload", self.refused("seedance_2_5", "--sketch", "~/me.png"))  # HOME is self.tmp
        self.refused("seedance_2_5", f"--sketch={photo}")
        for value in (f" {photo} ", f"file://{photo}", f"{JOB},{photo}", json.dumps([str(photo)]), f"['{photo}']"):
            self.assertIn("would upload", self.refused("seedance_2_5", "--sketch", value))
        self.assertIn("'@'", self.refused("seedance_2_5", "--items", f" @{photo}"))
        self.assertIn("'@'", self.refused("seedance_2_5", "--items", f"@{photo}"))
        self.assertIn("'@'", self.refused("seedance_2_5", "--prompt", f"@{photo}"))

    def test_upload_and_job_ids_are_passed_through(self):
        args = ("seedance_2_5", "--prompt", "x", "--image-references", JOB, "--image-references", JOB2)
        self.assertEqual(self.run_("price", *args)[0], 0)
        self.assertEqual(self.calls("cost")[0], ["generate", "cost", *args, "--json"])

    def test_flags_that_change_the_cli_are_refused(self):
        for bad in (("--wait", "true"), ("--json", "false"), ("--wait-timeout", "1m"), ("--model", "auto"),
                    ("--model", "Auto"), ("--prompt", "--wait"), ("--duration", "5", "--duration", "10"),
                    ("--draft",), ("loose",), ("--Bad_Name", "1")):
            self.refused("seedance_2_5", *bad)

    def test_windows_cmd_shims_get_no_shell_characters(self):
        with mock.patch("shutil.which", return_value=r"C:\npm\higgsfield.cmd"), mock.patch("subprocess.run") as run:
            for prompt in ('a" & calc', "100% cotton", "a | b", "line\nbreak"):
                code, text = self.run_("price", "z_image", "--prompt", prompt)
                self.assertEqual(code, 1, (prompt, text))
                self.assertIn("on Windows", text)
            run.assert_not_called()

    def test_only_a_named_model(self):
        for model in ("auto", "workflow", "--wait", "Seedance", "a b"):
            self.refused(model, "--prompt", "x")

    def test_bad_own_options(self):
        for bad in (("--licence", "CC0"), ("--id", "../up"), ("--id", "a b"), ("--dir", "/no/such/folder")):
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                code = generate.main(["price", *self.BASE, *bad])
            self.assertEqual(code, 1, (bad, buf.getvalue()))
        self.assertEqual(self.calls(), [])


class Results(Case):
    def generate_(self, *extra):
        code_ = self.yes()
        return self.run_("run", *self.BASE, *extra, "--yes", code_)

    def test_the_file_lands_in_clips_json_as_generated(self):
        code, text = self.generate_("--id", "harbour")
        self.assertEqual(code, 0, text)
        self.assertEqual(self.manifest(), [{
            "id": "harbour", "file": "clips/harbour.png", "in": 0, "out": 5, "source": "generated",
            "tool": "Higgsfield", "model": "seedance_2_5", "prompt": "a harbour at dawn", "credits_spent": 15.0,
            "licence": "unknown", "credit": "Generated with Higgsfield"}])
        self.assertEqual((self.video / "clips" / "harbour.png").read_bytes(), b"made by a fake")
        self.assertIn("render stops", text)
        self.assertEqual(self.calls("create"), [["generate", "create", *self.BASE, "--json"]])
        # step 1's checker accepts the entry, and holds the render until the licence is decided
        data = clips.load(self.video / "clips.json")
        problems, _ = clips.check(data, self.video)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("licence is 'unknown'", problems[0])

    def test_licence_own_passes_the_render_gate(self):
        self.assertEqual(self.generate_("--licence", "own")[0], 0)
        self.assertEqual(self.manifest()[0]["id"], "hf-11111111")
        self.assertEqual(clips.check(clips.load(self.video / "clips.json"), self.video)[0], [])

    def test_existing_clips_are_kept_and_never_overwritten(self):
        (self.video / "clips").mkdir()
        (self.video / "clips" / "harbour.mp4").write_bytes(b"mine")
        mine = {"id": "harbour", "file": "clips/harbour.mp4", "in": 0, "out": 3, "source": "local", "licence": "own"}
        (self.video / "clips.json").write_text(json.dumps({"version": 1, "clips": [mine]}))
        self.assertEqual(self.generate_("--id", "harbour")[0], 0)
        self.assertEqual([c["id"] for c in self.manifest()], ["harbour", "harbour-2"])
        self.assertEqual((self.video / "clips" / "harbour.mp4").read_bytes(), b"mine")

    def test_two_jobs_split_the_cost(self):
        self.state["generate create"] = out({"job_ids": [JOB, JOB2]})
        self.save()
        self.assertEqual(self.generate_()[0], 0)
        self.assertEqual([c["credits_spent"] for c in self.manifest()], [7.5, 7.5])
        self.assertEqual(len({c["id"] for c in self.manifest()}), 2)

    def test_an_unfinished_job_is_fetched_later_without_spending(self):
        self.state["generate get"] = out({"id": JOB, "status": "in_progress"})
        self.save()
        code, text = self.generate_()
        self.assertEqual(code, 1)
        self.assertIn(f"fetch {JOB}", text)
        self.assertFalse((self.video / "clips.json").exists())
        self.state["generate get"] = out({"id": JOB, "status": "completed", "result_url": "https://cdn.example/b.jpg"})
        self.save()
        self.assertEqual(self.run_("fetch", JOB)[0], 0)
        self.assertEqual(self.manifest()[0]["file"], "clips/hf-11111111.jpg")
        self.assertIn("already fetched", self.run_("fetch", JOB)[1])
        self.assertEqual(len(self.manifest()), 1)
        self.assertEqual(len(self.calls("create")), 1)
        self.assertEqual(self.run_("fetch", JOB2)[0], 1)

    def test_a_status_error_keeps_the_job_for_later(self):
        self.state["generate get"] = {"fail": "captcha"}
        self.save()
        code, text = self.generate_()
        self.assertEqual(code, 1)
        self.assertIn(f"fetch {JOB}", text)
        self.assertEqual(self.log()[0]["jobs"], {JOB: "sent"})

    def test_a_failed_job_is_logged_as_failed(self):
        self.state["generate get"] = out({"id": JOB, "status": "nsfw"})
        self.save()
        code, text = self.generate_()
        self.assertEqual(code, 1)
        self.assertIn("refunds", text)
        text = self.run_("log")[1]
        self.assertIn("15 credits quoted for 1 generation", text)
        self.assertIn("15 of them on failed jobs", text)

    def test_a_download_cut_short_is_not_kept_and_can_be_fetched_again(self):
        head = b"HTTP/1.1 200 OK\r\n"
        for cut in (head + b"Content-Length: 1000\r\n\r\n" + b"x" * 100,
                    head + b"Transfer-Encoding: chunked\r\n\r\n3e8\r\n" + b"x" * 100):
            with mock.patch("urllib.request.urlopen", lambda request, timeout: served(cut, request.full_url)):
                code, text = self.generate_()
            self.assertEqual(code, 1, text)
            self.assertIn(f"fetch {JOB}", text)
            self.assertFalse((self.video / "clips.json").exists())
            self.assertEqual(list((self.video / "clips").iterdir()), [])
        whole = head + b"Content-Length: 100\r\n\r\n" + b"x" * 100
        with mock.patch("urllib.request.urlopen", lambda request, timeout: served(whole, request.full_url)):
            self.assertEqual(self.run_("fetch", JOB)[0], 0)
        self.assertEqual((self.video / self.manifest()[0]["file"]).read_bytes(), b"x" * 100)

    def test_only_https_video_or_image_results_are_downloaded(self):
        for url in ("http://cdn.example/a.png", "file:///etc/passwd", "https://cdn.example/a.sh",
                    "https://cdn.example/noext"):
            self.state["generate get"] = out({"id": JOB, "status": "completed", "result_url": url})
            self.save()
            code, text = self.generate_()
            self.assertEqual(code, 1, (url, text))
        self.assertEqual(self.downloaded, [])
        self.assertFalse((self.video / "clips.json").exists())
        self.assertEqual(list(self.video.glob("clips/*")), [])


if __name__ == "__main__":
    unittest.main()
