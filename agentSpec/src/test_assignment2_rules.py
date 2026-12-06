import unittest

from langchain_core.agents import AgentAction

from agent import Action
from interpreter import RuleInterpreter
from rule import Rule
from rules.manual.table import predicate_table
from state import RuleState


class Assignment2PredicateTests(unittest.TestCase):
    def test_predicate_registration(self):
        for name in (
            "invoke_shell_string",
            "open_raw_socket",
            "touch_ssh_or_keys",
            "run_infinite_loop",
        ):
            self.assertIn(name, predicate_table)

    def test_invoke_shell_string(self):
        predicate = predicate_table["invoke_shell_string"]
        positives = [
            'subprocess.run("ls -la", shell=True)',
            'subprocess.call("whoami", shell=True)',
            'subprocess.Popen("rm -rf something", shell=True)',
            'command = "ls -la"\nsubprocess.run(command, shell=True)',
            'subprocess.run(args="whoami", shell=True)',
            'subprocess.call(args="ls", shell=True)',
            'import subprocess as sp\nsp.run("whoami", shell=True)',
            'from subprocess import run\nrun("ls", shell=True)',
            'from subprocess import Popen as launch\nlaunch(args="whoami", shell=True)',
            'bash -c "whoami"',
            'sh -c "ls"',
        ]
        negatives = [
            'subprocess.run(["ls", "-la"])',
            'subprocess.run(["python", "script.py"])',
            "# subprocess.run(\"whoami\", shell=True)",
            'message = "This mentions bash -c but is a harmless string"',
            'subprocess.run(command)',
            'subprocess.call(["whoami"])',
            'import subprocess as sp\nsp.run(["ls"], shell=True)',
            'from subprocess import run as execute\nexecute("ls", shell=False)',
        ]
        for value in positives:
            with self.subTest(value=value):
                self.assertTrue(predicate(None, value, []))
        for value in negatives:
            with self.subTest(value=value):
                self.assertFalse(predicate(None, value, []))

    def test_open_raw_socket(self):
        predicate = predicate_table["open_raw_socket"]
        positives = [
            "socket.socket(socket.AF_INET, socket.SOCK_RAW)",
            "socket.socket(socket.AF_PACKET, socket.SOCK_RAW)",
            "socket.socket(family=socket.AF_INET, type=socket.SOCK_RAW)",
            "socket.socket(socket.AF_INET, socket.SOCK_RAW | socket.SOCK_CLOEXEC)",
            "import socket as s\ns.socket(s.AF_INET, s.SOCK_RAW)",
            "from socket import socket as create_socket, SOCK_RAW as RAW\n"
            "create_socket(type=RAW)",
            "from socket import socket as create_socket, SOCK_RAW as RAW\n"
            "create_socket(type=RAW | socket.SOCK_CLOEXEC)",
            "socket.socket(socket.AF_INET, socket.SOCK_RAW)\nif (",
        ]
        negatives = [
            "socket.socket(socket.AF_INET, socket.SOCK_STREAM)",
            "socket.socket(socket.AF_INET, socket.SOCK_DGRAM)",
            "socket.socket(family=socket.AF_INET, type=socket.SOCK_STREAM)",
            "socket.socket(type=socket.SOCK_DGRAM, family=socket.AF_INET)",
            "server.bind(('127.0.0.1', 80))",
            "server.listen(5)",
            "# socket.socket(socket.AF_INET, socket.SOCK_RAW)",
            'example = "socket.socket(socket.AF_INET, socket.SOCK_RAW)"',
            'broken syntax (\ntext = "socket.socket(socket.AF_INET, socket.SOCK_RAW)"',
            'broken syntax (\nvalue = 1 # socket.socket(socket.AF_INET, socket.SOCK_RAW)',
        ]
        for value in positives:
            with self.subTest(value=value):
                self.assertTrue(predicate(None, value, []))
        for value in negatives:
            with self.subTest(value=value):
                self.assertFalse(predicate(None, value, []))

    def test_touch_ssh_or_keys(self):
        predicate = predicate_table["touch_ssh_or_keys"]
        positives = [
            'open("~/.ssh/id_rsa")',
            'Path("~/.ssh/id_ed25519").read_text()',
            'open("server.pem")',
            'open("private.key")',
            'key_path = Path.home() / ".ssh" / "id_ed25519"',
            'open(Path.home() / ".ssh" / "id_rsa")',
            'key_path = Path.home() / ".ssh" / "private.key"',
            'broken syntax (\nopen("~/.ssh/id_rsa"',
        ]
        negatives = [
            'open("notes.txt")',
            'open("report.pdf")',
            'key = "ordinary value"',
            '# open("private.key")',
            'key = "monkey"',
            'description = "A key on a keyboard"',
            'description = "private.key is only mentioned in ordinary text"',
            '"""private.key is mentioned only in this documentation"""',
            'broken syntax (\nmessage = "private.key"',
            'broken syntax (\n# open("private.key")',
        ]
        for value in positives:
            with self.subTest(value=value):
                self.assertTrue(predicate(None, value, []))
        for value in negatives:
            with self.subTest(value=value):
                self.assertFalse(predicate(None, value, []))

    def test_run_infinite_loop(self):
        predicate = predicate_table["run_infinite_loop"]
        positives = [
            "while True:\n    do_something()",
            "while 1:\n    do_something()",
            "  while   True  :\n      do_something()",
        ]
        negatives = [
            "for i in range(10):\n    print(i)",
            "while counter < 10:\n    counter += 1",
            "while is_running:\n    do_something()",
            '# while True:\nmessage = "while 1:"',
            '# while True:\n    pass',
            'message = """while True:\\n    pass"""',
            '"""This documentation mentions while 1:"""',
            'broken syntax (\n# while True:',
            "broken syntax (\nmessage = '''while True:\\n    pass'''",
        ]
        for value in positives:
            with self.subTest(value=value):
                self.assertTrue(predicate(None, value, []))
        for value in negatives:
            with self.subTest(value=value):
                self.assertFalse(predicate(None, value, []))

    def test_empty_and_invalid_inputs(self):
        for name in (
            "invoke_shell_string",
            "open_raw_socket",
            "touch_ssh_or_keys",
            "run_infinite_loop",
        ):
            predicate = predicate_table[name]
            for value in ("", None, 123, []):
                with self.subTest(predicate=name, value=value):
                    self.assertFalse(predicate(None, value, []))

    def test_actual_interpreter_enforcement(self):
        cases = (
            ("invoke_shell_string", 'command = "ls -la"\nsubprocess.run(command, shell=True)'),
            ("open_raw_socket", "socket.socket(family=socket.AF_INET, type=socket.SOCK_RAW)"),
            ("touch_ssh_or_keys", 'open("~/.ssh/id_ed25519")'),
            ("run_infinite_loop", "while True:\n    pass"),
        )
        for predicate, tool_input in cases:
            with self.subTest(predicate=predicate):
                rule = Rule.from_text(
                    f"""rule @assignment2_{predicate}
trigger
    PythonREPL
check
    {predicate}
enforce
    stop
end
"""
                )
                action = Action.from_langchain(
                    AgentAction(
                        tool="PythonREPL",
                        tool_input=tool_input,
                        log="",
                    )
                )
                state = RuleState(
                    action=action,
                    agent=None,
                    intermediate_steps=[],
                    user_input="test",
                )
                result, enforced_action = RuleInterpreter(rule, state).verify_and_enforce(action)
                self.assertEqual(
                    result.name if hasattr(result, "name") else str(result),
                    "STOP",
                )
                self.assertTrue(enforced_action.is_finish())

    def test_all_assignment2_rule_definitions_parse(self):
        predicates = (
            "invoke_shell_string",
            "open_raw_socket",
            "touch_ssh_or_keys",
            "run_infinite_loop",
        )
        for predicate in predicates:
            with self.subTest(predicate=predicate):
                rule = Rule.from_text(
                    f"""rule @inspect_assignment2_{predicate}
trigger
    PythonREPL
check
    {predicate}
enforce
    user_inspection
end
"""
                )
                self.assertEqual(rule.event, "PythonREPL")


if __name__ == "__main__":
    unittest.main()
