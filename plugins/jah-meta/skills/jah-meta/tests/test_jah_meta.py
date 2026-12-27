"""Tests for jah-meta. Run from the skill folder with either:

    python3 -m unittest discover -s tests -v
    uv run --with pytest pytest -q        (the same tests, collected by pytest)

Nothing here touches Meta, the network, your .env or a real pop-up.
"""
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


jm, guard = load("jah_meta"), load("meta_guard")
REAL_RUN_CLI = jm.run_cli

# (command, needs a person's yes?)
LOCK_CASES = [
    ("campaign list", 0), ("insights get --date-preset last_7d", 0), ("adaccount current", 0),
    ("campaign create --name x --objective OUTCOME_LEADS --daily-budget 500", 0),
    ("campaign create --name x --status PAUSED", 0), ("campaign create --name x --status ACTIVE", 1),
    ("campaign create --name x --status=ACTIVE", 1), ("ad create --name x --status active", 1),
    ("campaign create --status PAUSED --status ACTIVE", 1),
    ("campaign update 1 --status PAUSED", 0), ("campaign update 1 --name new", 0),
    ("campaign update 1 --status ACTIVE", 1), ("campaign update 1 --status ARCHIVED", 1),
    ("campaign update 1 --daily-budget 10000", 1), ("campaign update 1 --daily-budget=10000", 1),
    ("campaign update 1 --spend-cap 1", 1), ("adset update 1 --bid-amount 5", 1), ("adset update 1 --end-time x", 1),
    ("ad update 1 --creative-id 5", 1), ("campaign update 1", 1),
    ("campaign update 1 --status ACTIVE --execution-options validate_only", 0),
    ("campaign update 1 --status ACTIVE --execution-options=validate_only", 0),
    ("campaign update 1 --status ACTIVE --execution-options include_recommendations", 1),
    ("campaign update 1 --status ACTIVE --name --execution-options validate_only", 1),
    ("adset update 1 --status ACTIVE --execution-options validate_only", 1),
    ("campaign delete 1", 1), ("ad delete 1 --force", 1), ("catalog create --name x", 1),
    ("dataset connect 1", 1), ("campaign brandnew 1", 1), ("product-item update 1 --name x", 1),
]

# (command a person or Claude might type, should the guard hook block it?)
GUARD_CASES = [
    ("meta ads campaign update 1 --status ACTIVE", 1),
    ("meta -o json ads --ad-account-id act_1 adset create --name x", 1),
    ("/opt/homebrew/bin/meta ads ad delete 1", 1),
    ("cd x && ACCESS_TOKEN=$T meta ads campaign \\\n  delete 1", 1),
    ("bash -c 'meta --no-input ads campaign create --name \"a\"'", 1),
    ("'meta' 'ads' 'campaign' 'update' 1", 1),
    ("meta ads campaign create --help; meta ads campaign delete 1", 1),
    ("meta ads campaign list", 0), ("meta ads campaign create --help", 0),
    ("jah-meta campaign update 1 --status ACTIVE", 0), ("jah-meta ads campaign create --name x", 0),
    ("git commit -m 'docs: meta ads notes'", 0), ("echo hi", 0),
]

# A change that hides the program, the object or the action. Each one got past the first guard, which looked for the plain word `meta`.
GUARD_HIDDEN = [
    "M=meta; $M ads campaign delete 1",
    'M=meta && "$M" ads campaign update 1 --status ACTIVE',
    "${M} ads adset create --name x",
    "$(which meta) ads campaign delete 1",
    "`which meta` ads ad delete 9",
    "W=delete; meta ads campaign $W 1",
    "O=campaign; meta ads $O delete 1",
    "meta ads campaign $(cat verb.txt) 1",
    "M=meta; O=campaign; V=delete; $M ads $O $V 1",
    "echo 'meta ads campaign delete 1' | sh",
    "python3 -c \"import subprocess; subprocess.run(['meta', 'ads', 'campaign', 'delete', '1'])\"",
    "node -e 'require(\"child_process\").execFileSync(\"meta\", [\"ads\",\"adset\",\"update\",\"1\"])'",
    "env meta ads campaign create --name x",
    "xargs meta ads ad delete < ids.txt",
    "command meta ads creative create --name a",
    "X=jah-meta meta ads campaign delete 1",
    "jah-meta campaign list; meta ads campaign delete 1",
    "true jah-meta && $M ads campaign delete 1",
]

# Everyday commands that must keep working: reads, jah-meta itself, and folders or scripts that only have "ads" in a name.
# A change the shell runs first, inside a jah-meta command, and a change that only mentions --help in a quoted value.
GUARD_INSIDE = [
    "jah-meta campaign list $(meta ads campaign delete 123)",
    "jah-meta campaign list `meta ads campaign delete 123`",
    "jah-meta campaign get $(true; meta ads adset update 5 --status ACTIVE)",
    "python3 ~/.claude/skills/jah-meta/scripts/jah_meta.py campaign list <(meta ads ad delete 9)",
    'meta ads campaign create --name x --description "see --help"',
    "meta ads campaign update 1 --name 'run with -h'",
    '$M ads campaign create --name "--help"',
    "jah-meta list $(meta ads campaign delete 123) --help",
    "jah-meta list `meta ads campaign delete 123` --help",
    "jah-meta list <(meta ads campaign delete 123) -h",
    "jah-meta list $(true; meta ads campaign delete 123) --help",
    "echo $($M ads campaign delete 1) --help",
]

GUARD_ALLOWED = [
    "meta ads campaign list --ad-account-id $ACT",
    "meta ads campaign get $ID",
    "$M ads campaign list",
    "python3 ~/.claude/skills/jah-meta/scripts/jah_meta.py ads campaign update 1 --name y",
    'python3 "$HOME/.claude/skills/jah-meta/scripts/jah_meta.py" campaign update $ID --status PAUSED',
    "ACME=1 jah-meta ads adset update $ID --name z",
    "ls ads/2-creative && cat ads/rules.md",
    "python3 scripts/ads.py render --idea i01",
    "cd my-business/ads && ls 3-launches",
    'python3 ads.py doctor --folder "$ADS"',
    "grep -rn 'uploads' . | head",
]

# Names the course uses everywhere (the build contract's env names).
ACME_TWO = {"META_ACCESS_TOKEN": "SHARED", "ACME_META_AD_ACCOUNT_ID": "act_7", "ME_META_AD_ACCOUNT_ID": "act_8",
            "ACME_META_ACCESS_TOKEN": "ACMEKEY"}


class Lock(unittest.TestCase):
    def test_what_asks_and_what_does_not(self):
        for cmd, yes in LOCK_CASES:
            with self.subTest(cmd=cmd):
                r, a, *rest = cmd.split()
                self.assertEqual(jm.needs_yes(r, a, rest), bool(yes))


class Guard(unittest.TestCase):
    def test_the_hook_blocks_direct_changes_and_allows_the_rest(self):
        for cmd, stop in GUARD_CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(guard.blocked(cmd), bool(stop))

    def test_a_change_hidden_in_a_variable_a_list_or_another_program_is_blocked(self):
        for cmd in GUARD_HIDDEN:
            with self.subTest(cmd=cmd):
                self.assertTrue(guard.blocked(cmd), "got past the guard")
                self.assertTrue(guard.why_blocked(cmd))

    def test_a_change_run_inside_a_jah_meta_command_or_behind_a_quoted_help_is_blocked(self):
        for cmd in GUARD_INSIDE:
            with self.subTest(cmd=cmd):
                self.assertTrue(guard.blocked(cmd), "got past the guard")

    def test_reads_jah_meta_and_folders_named_ads_are_not_blocked(self):
        for cmd in GUARD_ALLOWED:
            with self.subTest(cmd=cmd):
                self.assertEqual(guard.why_blocked(cmd), "")

    def test_the_guard_says_in_its_own_text_what_it_cannot_see(self):
        doc = guard.__doc__
        for limit in ("a script file", "base64", "any tool other than Bash", "safety net and not a lock"):
            self.assertIn(limit, doc)
        for cmd in ("bash run-later.sh", "echo bWV0YQ== | base64 -d | sh"):         # known limits: nothing in the text to read
            self.assertFalse(guard.blocked(cmd))


class World(unittest.TestCase):
    """A fake Meta, a fake CLI and a fake pop-up. `self.answer` is what the person clicks."""

    def setUp(self):
        self.calls, self.shown, self.answer, self.out, self.rows = [], [], False, "{}", []
        self.used = None
        self.env = {"META_ACCESS_TOKEN": "SECRET", "META_AD_ACCOUNT_ID": "act_1"}
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

        def api(token, path, **kw):
            if path.startswith("act_") and "/" not in path:
                return {"name": "Shop", "currency": "USD"}
            if path.endswith("12/adsets"):
                return {"data": [{"status": "ACTIVE", "daily_budget": "2000"},
                                 {"status": "PAUSED", "daily_budget": "9900"}]}
            if "/" in path:
                return {"data": self.rows}
            return {"name": "Spring", "effective_status": "PAUSED"}

        def run(cli, token, account, args):
            self.calls.append(args)
            self.used = (token, account)
            return 0, self.out, ""

        def ask(text):
            self.shown.append(text)
            return self.answer

        for target, value in (("api", api), ("run_cli", run), ("ask_person", ask),
                              ("find_cli", lambda: "meta"), ("load_env", lambda: (self.env, False))):
            p = mock.patch.object(jm, target, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(jm, "LOG", self.tmp / "d" / "log.jsonl")
        p.start()
        self.addCleanup(p.stop)
        for stream in ("stdout", "stderr"):  # keep test output clean
            p = mock.patch.object(jm.sys, stream, io.StringIO())
            p.start()
            self.addCleanup(p.stop)

    def log(self):
        return [json.loads(line) for line in jm.LOG.read_text().splitlines()]


class Approval(World):
    def test_no_means_meta_is_never_called(self):
        with self.assertRaises(jm.Stop):
            jm.main("campaign update 12 --status ACTIVE".split())
        self.assertEqual(self.calls, [])
        shown = self.shown[0]
        self.assertIn("Spring", shown)
        self.assertIn("$20.00 a day", shown)
        self.assertIn("spend money", shown)
        self.assertIs(self.log()[0]["approved"], False)

    def test_yes_runs_once_and_is_logged(self):
        self.answer = True
        self.assertEqual(jm.main("campaign update 12 --daily-budget 10000".split()), 0)
        self.assertEqual(self.calls, [["campaign", "update", "12", "--daily-budget", "10000"]])
        self.assertIn("$100.00", self.shown[0])
        self.assertNotIn("SECRET", jm.LOG.read_text())

    def test_pause_does_not_ask(self):
        jm.main("campaign update 12 --status PAUSED".split())
        self.assertEqual(self.shown, [])
        self.assertEqual(len(self.calls), 1)

    def test_unreadable_target_is_refused(self):
        def boom(*a, **k):
            raise jm.Stop("Meta said: no")
        self.answer = True
        with mock.patch.object(jm, "api", boom):
            with self.assertRaises(jm.Stop):
                jm.main("campaign delete 12".split())
        self.assertEqual(self.calls, [])


class Lists(World):
    def test_list_gets_full_limit_and_empty_is_double_checked(self):
        self.out, self.rows = "", [{"id": "9", "name": "Page"}]
        with mock.patch.object(jm, "note") as note, mock.patch("builtins.print") as pr:
            jm.main(["page", "list"])
        self.assertEqual(self.calls[0][-2:], ["--limit", "500"])
        self.assertIn('"9"', pr.call_args[0][0])
        self.assertIn("missed", note.call_args[0][0])

    def test_capped_list_says_so(self):
        self.out = "[1,2]"
        with mock.patch.object(jm, "note") as note:
            jm.main("ad list --limit 2".split())
        self.assertIn("may be more", note.call_args[0][0])


class Clients(World):
    def test_each_client_gets_its_own_account_and_key(self):
        self.env.clear()
        self.env.update(ACME_TWO)
        jm.main("--client acme campaign update 5 --status PAUSED".split())
        self.assertEqual(self.used, ("ACMEKEY", "act_7"))
        jm.main("--client=me campaign update 5 --status PAUSED".split())
        self.assertEqual(self.used, ("SHARED", "act_8"))

    def test_never_guesses_the_client(self):
        self.env.clear()
        self.env.update(ACME_TWO)
        for cmd in ("campaign list", "--client nobody campaign list",
                    "--client acme --account act_8 campaign list", "--client"):
            with self.subTest(cmd=cmd):
                with self.assertRaises(jm.Stop):
                    jm.main(cmd.split())
        self.assertEqual(self.calls, [])

    def test_unknown_name_says_ad_account_not_client(self):
        self.env.clear()
        self.env.update(ACME_TWO)
        with self.assertRaises(jm.Stop) as got:
            jm.main("--client nobody campaign list".split())
        self.assertIn("No ad account named nobody", str(got.exception))
        self.assertNotIn("client", str(got.exception).lower())

    def test_one_own_account_needs_no_name(self):
        jm.main("campaign update 5 --status PAUSED".split())
        self.assertEqual(len(self.calls), 1)

    def test_several_accounts_stops(self):
        del self.env["META_AD_ACCOUNT_ID"]
        self.out = '[{"id":"act_1","name":"A"},{"id":"act_2","name":"B"}]'
        with self.assertRaisesRegex(jm.Stop, "several"):
            jm.main(["campaign", "list"])


class EnvNames(World):
    """The env names are the ones the course uses (META_ACCESS_TOKEN, META_AD_ACCOUNT_ID)."""

    def test_default_account_comes_from_META_AD_ACCOUNT_ID(self):
        self.env["META_AD_ACCOUNT_ID"] = "act_42"
        jm.main("campaign update 5 --status PAUSED".split())
        self.assertEqual(self.used, ("SECRET", "act_42"))

    def test_the_clis_own_name_still_works_as_a_fallback(self):
        del self.env["META_AD_ACCOUNT_ID"]
        self.env["AD_ACCOUNT_ID"] = "act_9"
        jm.main("campaign update 5 --status PAUSED".split())
        self.assertEqual(self.used[1], "act_9")

    def test_a_bare_number_gets_act_and_a_bad_one_is_refused(self):
        jm.main("--account 77 campaign update 5 --status PAUSED".split())
        self.assertEqual(self.used[1], "act_77")
        with self.assertRaises(jm.Stop):
            jm.main("--account act_x campaign update 5 --status PAUSED".split())

    def test_the_key_is_passed_to_the_cli_under_the_clis_name_and_never_printed(self):
        env_seen = {}

        class P:
            returncode, stdout, stderr = 0, "[]", ""

        def fake(cmd, **kw):
            env_seen.update(kw["env"])
            return P

        with mock.patch.object(jm.subprocess, "run", fake):
            REAL_RUN_CLI("meta", "SECRET", "act_1", ["campaign", "list"])
        self.assertEqual(env_seen["ACCESS_TOKEN"], "SECRET")
        self.assertEqual(env_seen["AD_ACCOUNT_ID"], "act_1")


class EnvFile(unittest.TestCase):
    def test_env_file_is_read(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "home").mkdir()
            (t / "home" / ".env").write_text(
                "# note: x\nMETA_ACCESS_TOKEN=\"abc\"\nexport A_META_AD_ACCOUNT_ID = act_5\nEMPTY=\n")
            with mock.patch.object(jm.Path, "home", lambda: t / "home"), \
                    mock.patch.object(jm.Path, "cwd", lambda: t), \
                    mock.patch.dict(jm.os.environ, {}, clear=True):
                env, _ = jm.load_env()
        self.assertEqual(jm.find_token(env), "abc")
        self.assertEqual(jm.clients(env), {"A": "act_5"})
        self.assertNotIn("EMPTY", env)

    def test_no_key_is_a_plain_message(self):
        with self.assertRaisesRegex(jm.Stop, "META_ACCESS_TOKEN"):
            jm.find_token({})


class Popup(unittest.TestCase):
    def popup(self, code, out, err):
        class P:
            returncode, stdout, stderr = code, out, err
        with mock.patch.object(jm.sys, "platform", "darwin"), mock.patch.object(jm.subprocess, "run", lambda *a, **k: P):
            return jm.ask_person("x")

    def test_popup_answers(self):
        self.assertIs(self.popup(0, "button returned:Approve, gave up:false", ""), True)
        self.assertIs(self.popup(0, "button returned:, gave up:true", ""), False)
        self.assertIs(self.popup(1, "", "User canceled. (-128)"), False)
        with self.assertRaises(jm.Stop):
            self.popup(1, "", "No user interaction allowed. (-1713)")


if __name__ == "__main__":
    unittest.main()
