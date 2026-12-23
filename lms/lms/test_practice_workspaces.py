# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from pydantic import TypeAdapter

from lms.lms.ai import workspaces
from lms.lms.ai.tools import Moment

MEMBER = "learner@example.com"


def _workspace(**values):
	doc = frappe.new_doc("LMS Practice Workspace")
	doc.update(
		{
			"title": "ERPNext",
			"kind": "Frappe Site",
			"site_url": "https://practice.example.com",
			"allowed_doctypes": "Company\nCustomer",
			"scope_doctype": "Company",
			"role_profile": "Practice Learner",
			**values,
		}
	)
	return workspaces.FrappeSite(doc)


def _task(**values):
	return {
		"idea": 0,
		"kind": "workspace",
		"workspace": "ERPNext",
		"prompt": "Create a company for your shop.",
		"open": "/app/company/new",
		"checks": [
			{
				"label": "Use INR as the default currency",
				"doctype": "Company",
				"fields": [{"field": "default_currency", "value": "INR"}],
			}
		],
		**values,
	}


class TestPracticeWorkspaces(IntegrationTestCase):
	"""A workspace task: what Lumi may set, and how the practice site's answer is read."""

	def test_a_workspace_task_is_a_moment(self):
		moment = TypeAdapter(Moment).validate_python(_task())
		self.assertEqual(moment.kind, "workspace")

	def test_a_task_outside_the_workspace_is_sent_back(self):
		workspace = _workspace()
		self.assertIsNone(workspace.refusal(_task()))
		self.assertIn("/app/company/new", workspace.refusal(_task(open="https://evil.example.com")))
		elsewhere = _task(checks=[{"label": "x", "doctype": "User", "fields": []}])
		self.assertIn("User cannot be checked", workspace.refusal(elsewhere))
		unsafe = _task(checks=[{"label": "x", "doctype": "Company", "fields": [{"field": "a;b"}]}])
		self.assertIn("field name", workspace.refusal(unsafe))

	def test_a_matching_document_passes(self):
		documents = [{"name": "Oakline Furniture", "default_currency": "inr"}]
		with patch.object(workspaces.FrappeSite, "_list", return_value=documents) as listed:
			result = _workspace()._check_one(MEMBER, _task()["checks"][0])
		self.assertTrue(result["ok"])
		self.assertEqual(result["found"], "Oakline Furniture")
		# Only what the learner made is ever looked at.
		self.assertEqual(listed.call_args.args[1], [["owner", "=", MEMBER]])

	def test_a_wrong_value_says_what_was_found(self):
		documents = [{"name": "Oakline Furniture", "default_currency": "USD"}]
		with patch.object(workspaces.FrappeSite, "_list", return_value=documents):
			result = _workspace()._check_one(MEMBER, _task()["checks"][0])
		self.assertFalse(result["ok"])
		self.assertEqual(result["detail"], "Default currency is USD")

	def test_nothing_made_yet_fails(self):
		with patch.object(workspaces.FrappeSite, "_list", return_value=[]):
			result = _workspace()._check_one(MEMBER, _task()["checks"][0])
		self.assertFalse(result["ok"])
		self.assertEqual(result["detail"], "No Company of yours yet")

	def test_any_value_will_do_when_none_is_asked(self):
		self.assertTrue(workspaces._satisfies("Oakline", None))
		self.assertFalse(workspaces._satisfies("", None))
		self.assertTrue(workspaces._satisfies(1, "1"))

	def test_a_learner_is_limited_to_what_they_made(self):
		calls = []

		def listed(self, doctype, filters, fields):
			return [{"name": "Oakline Furniture"}] if doctype == "Company" else []

		def requested(self, method, path, **kwargs):
			calls.append((method, path, kwargs.get("json")))

		with (
			patch.object(workspaces.FrappeSite, "_list", listed),
			patch.object(workspaces.FrappeSite, "_request", requested),
		):
			_workspace()._limit_to_own(MEMBER)
		self.assertEqual(
			calls,
			[
				(
					"POST",
					"/api/resource/User Permission",
					{"user": MEMBER, "allow": "Company", "for_value": "Oakline Furniture"},
				),
				# Limited to their company, they get the full set of roles.
				(
					"PUT",
					"/api/resource/User/learner%40example.com",
					{"role_profile_name": "Practice Learner"},
				),
			],
		)

	def test_a_learner_is_found_by_email_on_the_practice_site(self):
		"""A user's ID differs between the two sites, so the email is what joins them."""
		member = frappe.get_doc(
			{
				"doctype": "User",
				"email": "joined@example.com",
				"first_name": "Joined",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
		asked = []

		def listed(self, doctype, filters, fields):
			asked.append((doctype, filters))
			return [{"name": "remote-id"}] if doctype == "User" else []

		workspace = _workspace(title="Joined by email")
		frappe.cache.delete_value(f"lms:practice-user-id:{workspace.doc.name}:{member.name}")
		with patch.object(workspaces.FrappeSite, "_list", listed):
			self.assertEqual(workspace.provision(member.name), "remote-id")
			workspace.check(member.name, _task()["checks"])
		self.assertEqual(asked[0], ("User", [["email", "=", "joined@example.com"]]))
		self.assertIn(("Company", [["owner", "=", "remote-id"]]), asked)

	def test_a_hands_on_lesson_uses_the_workspace_early(self):
		from lms.lms.ai import tools

		choose = {"kind": "choose", "idea": 1}
		lesson = (_workspace(), MEMBER)
		with patch.object(workspaces, "for_session", return_value=lesson):
			with patch.object(tools, "_answered_moments", return_value=[]):
				self.assertIsNone(tools._workspace_unused("s", choose))
			with patch.object(tools, "_answered_moments", return_value=[{"kind": "choose"}]):
				self.assertIn("has not used it yet", tools._workspace_unused("s", choose))
				self.assertIsNone(tools._workspace_unused("s", _task()))
			answered = [{"kind": "choose"}, {"kind": "workspace"}]
			with patch.object(tools, "_answered_moments", return_value=answered):
				self.assertIsNone(tools._workspace_unused("s", choose))
		# A lesson with no workspace is never held to this.
		with (
			patch.object(workspaces, "for_session", return_value=(None, None)),
			patch.object(tools, "_answered_moments", return_value=[{"kind": "choose"}]),
		):
			self.assertIsNone(tools._workspace_unused("s", choose))

	def test_the_author_chooses_which_exercises_a_lesson_has(self):
		from lms.lms.ai import tools

		workspace = _workspace(title="Chosen exercises", api_key="k", site_url="https://practice.example.com")
		workspace.doc.insert(ignore_permissions=True)
		course = frappe.get_doc(
			{
				"doctype": "LMS Course",
				"title": "Chosen exercises",
				"short_introduction": "x",
				"description": "x",
				"practice_workspace": workspace.doc.name,
				"instructors": [{"instructor": "Administrator"}],
			}
		).insert(ignore_permissions=True)
		self.assertEqual(workspaces.brief(course.name)["practice_workspace"]["exercises"], "mix")

		course.db_set("practice_exercises", workspaces.GENERIC_ONLY)
		self.assertEqual(workspaces.brief(course.name), {})

		course.db_set("practice_exercises", workspaces.WORKSPACE_ONLY)
		only = workspaces.for_course(course.name)
		self.assertEqual(only.describe()["exercises"], "workspace only")
		with patch.object(workspaces, "for_session", return_value=(only, MEMBER)):
			self.assertIn("Every exercise", tools._workspace_unused("s", {"kind": "choose"}))
			self.assertIsNone(tools._workspace_unused("s", _task()))

	def test_a_new_learner_starts_with_one_role(self):
		scoped = _workspace(starting_role="Practice Starter", role_profile="Practice Learner")
		self.assertEqual(scoped._first_roles(), {"roles": [{"role": "Practice Starter"}]})
		open_site = _workspace(scope_doctype=None, role_profile="Practice Learner")
		self.assertEqual(open_site._first_roles(), {"role_profile_name": "Practice Learner"})

	def test_the_task_is_read_from_what_lumi_sent(self):
		calls = frappe.as_json([{"id": "call-1", "name": "show_moment", "arguments": {"moment": _task()}}])
		with patch.object(frappe, "get_all", return_value=[calls]):
			self.assertEqual(workspaces.shown_moment("session", "call-1")["open"], "/app/company/new")
			self.assertIsNone(workspaces.shown_moment("session", "call-2"))
