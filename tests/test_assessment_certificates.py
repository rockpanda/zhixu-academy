"""Exercise certificate issuance without a running PostgreSQL daemon."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service"))
import assessment


class CertificateIssuance(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
            CREATE TABLE courses(id TEXT PRIMARY KEY);
            INSERT INTO courses VALUES ('course');
            CREATE TABLE quizzes(course TEXT PRIMARY KEY, body TEXT, revision INTEGER);
            CREATE TABLE quiz_attempts(id TEXT PRIMARY KEY, person TEXT, course TEXT,
                quiz_revision INTEGER, score INTEGER, passed INTEGER, created TEXT);
            CREATE TABLE certificates(id TEXT PRIMARY KEY, person TEXT, course TEXT,
                name TEXT,title TEXT,issued TEXT, UNIQUE(person,course));
            CREATE TABLE events(actor TEXT,action TEXT,object TEXT,created TEXT);
        """)
        self.course = dict(id="course", title="课程", chapters=[])
        for name, value in {
            "course_row": (None, self.course),
            "shared": True,
            "completion": True,
        }.items():
            mock = patch.object(assessment, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)
        self.user = dict(id="student", name="学员")

    def execute(self, query, values=()):
        # SQLite provides the persistence semantics for this focused test.
        return self.connection.execute(query.replace(" FOR UPDATE", ""), values)

    def configure(self, enabled, revision=1):
        quiz = dict(enabled=True, passing=80, maxAttempts=3,
                    issueCertificate=enabled,
                    questions=[dict(type="single", prompt="问题", options=["A", "B"], answers=[0])])
        self.execute("INSERT OR REPLACE INTO quizzes VALUES(?,?,?)",
                     ("course", json.dumps(quiz), revision))

    def submit(self, attempt, answer, revision=1):
        return assessment.take_quiz(self, self.user,
                                     dict(course="course", revision=revision,
                                          attempt=attempt, answers=[[answer]]))

    def test_certificate_requires_pass_and_opt_in(self):
        self.configure(True)
        self.assertFalse(self.submit("failed", 1)["passed"])
        self.assertEqual(assessment.own_certificates(self, self.user), [])
        self.assertTrue(self.submit("passed", 0)["passed"])
        self.submit("passed", 0)
        issued = assessment.own_certificates(self, self.user)
        self.assertEqual(len(issued), 1)
        self.assertEqual(issued[0]["title"], "课程")
        self.assertEqual(issued[0]["name"], "学员")
        self.assertEqual(assessment.own_certificates(self, {"id": "other"}), [])
        self.configure(True, revision=2)
        self.submit("passed_again", 0, revision=2)
        self.assertEqual(assessment.own_certificates(self, self.user), issued)

    def test_disabled_certificate_does_not_issue(self):
        self.configure(False)
        self.assertTrue(self.submit("passed", 0)["passed"])
        self.assertEqual(assessment.own_certificates(self, self.user), [])
