"""Practice workspaces: a place outside the lesson where a learner does a task Lumi sets, such
as an ERPNext site. A workspace is one LMS Practice Workspace record. Its kind names the class
that talks to it, so another product plugs in as a new kind, not as a change to Lumi."""

import json
import re
from typing import Literal
from urllib.parse import quote

import frappe
import requests
from frappe import _
from pydantic import BaseModel, Field

# Kinds this app ships. Another app adds its own under the `lms_practice_workspace_kinds` hook,
# as {"Kind name": "dotted.path.to.Class"}.
KINDS = {"Frappe Site": "lms.lms.ai.workspaces.FrappeSite"}
# What the course's author chose for the exercises of Lumi's lessons: LMS Course.practice_exercises.
WORKSPACE_ONLY = "Hands-on tasks only"
GENERIC_ONLY = "Quick exercises only"
CHECKED_DOCUMENTS = 20
TIMEOUT = 15
SAFE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_ ]*$")
SAFE_PATH = re.compile(r"^/[A-Za-z0-9_\-/]+$")


class WorkspaceField(BaseModel):
	field: str = Field(description="The field's name on the document, e.g. default_currency")
	value: str | None = Field(
		None,
		description="What the field must hold, e.g. INR. Leave it out when any value will do, "
		"such as a name the learner chooses.",
	)


class WorkspaceCheck(BaseModel):
	label: str = Field(description="One thing the learner must do, as a short instruction")
	doctype: str = Field(description="The document type to look in, from the workspace's list")
	fields: list[WorkspaceField] = Field(
		default_factory=list,
		description="What a document they made must hold for this to count. Empty: any document "
		"of this type that they made counts.",
	)


class WorkspaceMoment(BaseModel):
	idea: int = Field(description="The key idea this moment checks, numbered from 0 as in the brief")
	kind: Literal["workspace"]
	workspace: str = Field(description="The workspace's name, as the brief gives it")
	prompt: str = Field(description="The task in one sentence, e.g. Create a company for your shop")
	open: str = Field(description="The screen to open in the workspace, as a path, e.g. /app/company/new")
	checks: list[WorkspaceCheck] = Field(description="1 to 4 things to check once they say they are done")


class Workspace:
	"""What every kind of workspace does. A kind overrides the methods it supports."""

	def __init__(self, doc, only: bool = False):
		self.doc = doc
		# Every exercise of the lesson is a task here: the author wants no other kind.
		self.only = only

	def describe(self) -> dict:
		"""What Lumi is told about this workspace in the lesson's brief."""
		return {
			"name": self.doc.title,
			"exercises": "workspace only" if self.only else "mix",
			"how_to_use_it": self.doc.instructions or "",
			"document_types_you_can_check": self.doctypes(),
		}

	def doctypes(self) -> list[str]:
		return [line.strip() for line in (self.doc.allowed_doctypes or "").splitlines() if line.strip()]

	def refusal(self, moment: dict) -> str | None:
		"""Why a task cannot be shown, in words for Lumi; None when it can."""
		if not SAFE_PATH.match(moment.get("open") or ""):
			return _("The screen to open must be a path such as /app/company/new.")
		allowed = self.doctypes()
		for check in moment.get("checks") or []:
			if check["doctype"] not in allowed:
				return _("{0} cannot be checked in this workspace. Use one of: {1}.").format(
					check["doctype"], ", ".join(allowed)
				)
			if any(not SAFE_NAME.match(field["field"]) for field in check.get("fields") or []):
				return _("A field to check must be a field name, such as default_currency.")
		return None

	def open_url(self, member: str, path: str) -> str:
		raise NotImplementedError

	def check(self, member: str, checks: list[dict]) -> list[dict]:
		raise NotImplementedError


class FrappeSite(Workspace):
	"""A Frappe site that learners practise on, reached with an API key of that site."""

	def open_url(self, member: str, path: str) -> str:
		self.provision(member)
		# The site's login page sends a signed-in learner straight on to the screen.
		return f"{self.site}/login?redirect-to={quote(path, safe='/')}"

	def check(self, member: str, checks: list[dict]) -> list[dict]:
		user = self.provision(member)
		results = [self._check_one(user, check) for check in checks]
		# Administrator previewing a lesson is never limited: the practice site is theirs to run.
		if member != "Administrator":
			self._limit_to_own(user)
		return results

	def provision(self, member: str) -> str:
		"""The learner's user on the practice site, made on first use. Returns its ID there: the
		two sites share the email, and a user's ID is the email only on an older Frappe."""
		key = f"lms:practice-user-id:{self.doc.name}:{member}"
		user = frappe.cache.get_value(key)
		if user:
			return user
		email, first_name = frappe.db.get_value("User", member, ["email", "first_name"])
		found = self._list("User", [["email", "=", email]], ["name"])
		if found:
			user = found[0]["name"]
		else:
			new = {"email": email, "first_name": first_name or email.split("@")[0], "send_welcome_email": 0}
			user = self._request("POST", "/api/resource/User", json={**new, **self._first_roles()})["name"]
		frappe.cache.set_value(key, user, expires_in_sec=24 * 60 * 60)
		return user

	def _first_roles(self) -> dict:
		"""What a new learner may do. With a scope they start with one role, enough for the task
		that makes their scope document, and get the role profile once they are limited to it."""
		if self.doc.scope_doctype and self.doc.starting_role:
			return {"roles": [{"role": self.doc.starting_role}]}
		return {"role_profile_name": self.doc.role_profile or None}

	@property
	def site(self) -> str:
		return (self.doc.site_url or "").rstrip("/")

	def _check_one(self, user: str, check: dict) -> dict:
		wanted = check.get("fields") or []
		documents = self._list(
			check["doctype"],
			[["owner", "=", user]],
			["name", *[field["field"] for field in wanted]],
		)
		result = {"label": check["label"], "ok": False, "found": None, "detail": None}
		if not documents:
			result["detail"] = _("No {0} of yours yet").format(check["doctype"])
			return result
		for document in documents:
			if not _mismatches(document, wanted):
				return {**result, "ok": True, "found": document["name"]}
		# The newest one says what to fix.
		field, value = _mismatches(documents[0], wanted)[0]
		result["found"] = documents[0]["name"]
		result["detail"] = _field_reads(field, value)
		return result

	def _limit_to_own(self, user: str) -> None:
		"""Each document of the scope type that the learner made becomes all they see of that
		type, and of everything linked to it."""
		scope = self.doc.scope_doctype
		if not scope:
			return
		for document in self._list(scope, [["owner", "=", user]], ["name"]):
			permission = {"user": user, "allow": scope, "for_value": document["name"]}
			if self._list(
				"User Permission", [[key, "=", value] for key, value in permission.items()], ["name"]
			):
				continue
			self._request("POST", "/api/resource/User Permission", json=permission)
			if self.doc.role_profile:
				self._request(
					"PUT",
					f"/api/resource/User/{quote(user)}",
					json={"role_profile_name": self.doc.role_profile},
				)

	def _list(self, doctype: str, filters: list, fields: list[str]) -> list[dict]:
		return self._request(
			"GET",
			f"/api/resource/{quote(doctype)}",
			params={
				"filters": json.dumps(filters),
				"fields": json.dumps(fields),
				"order_by": "creation desc",
				"limit_page_length": CHECKED_DOCUMENTS,
			},
		)

	def _request(self, method: str, path: str, **kwargs):
		secret = self.doc.get_password("api_secret", raise_exception=False)
		try:
			response = requests.request(
				method,
				self.site + path,
				headers={"Authorization": f"token {self.doc.api_key}:{secret}"},
				timeout=TIMEOUT,
				**kwargs,
			)
			response.raise_for_status()
		except requests.RequestException:
			frappe.log_error(title=f"Practice workspace {self.doc.name}: {method} {path} failed")
			frappe.throw(
				_("The practice site did not answer. Try again in a minute."),
				title=_("Practice site unavailable"),
				exc=frappe.ValidationError,
			)
		return response.json().get("data")


def for_course(course: str) -> Workspace | None:
	"""The course's practice workspace, when it has one that is enabled."""
	name, exercises = frappe.db.get_value("LMS Course", course, ["practice_workspace", "practice_exercises"])
	if not name or exercises == GENERIC_ONLY:
		return None
	if not frappe.db.get_value("LMS Practice Workspace", name, "enabled"):
		return None
	doc = frappe.get_cached_doc("LMS Practice Workspace", name)
	kinds = {
		**KINDS,
		**{k: v[-1] for k, v in (frappe.get_hooks("lms_practice_workspace_kinds") or {}).items()},
	}
	return frappe.get_attr(kinds[doc.kind])(doc, only=exercises == WORKSPACE_ONLY)


def for_session(session: str) -> tuple[Workspace | None, str | None]:
	"""The workspace of the course a lesson's conversation belongs to, and its learner."""
	lesson = frappe.db.get_value(
		"LMS Lesson Evidence", {"flow_session": session}, ["course", "member"], as_dict=True
	)
	if not lesson:
		return None, None
	return for_course(lesson.course), lesson.member


def brief(course: str) -> dict:
	"""The part of a lesson's brief that tells Lumi about the course's workspace."""
	workspace = for_course(course)
	return {"practice_workspace": workspace.describe()} if workspace else {}


def refusal(session: str, moment: dict) -> str | None:
	"""Why a workspace task is sent back to Lumi; None when it can be shown."""
	workspace, _member = for_session(session)
	if not workspace:
		return _("This course has no practice workspace. Check this idea with another kind of exercise.")
	return workspace.refusal(moment)


def shown_moment(session: str, moment: str) -> dict | None:
	"""The workspace task Lumi showed under this id, as it was sent: never as the page says."""
	for calls in frappe.get_all(
		"Flow Session Message",
		filters={"parent": session, "role": "assistant", "tool_calls": ("like", f"%{moment}%")},
		pluck="tool_calls",
	):
		for call in json.loads(calls or "[]"):
			if call.get("id") != moment:
				continue
			arguments = call.get("arguments") or call.get("function", {}).get("arguments") or {}
			if isinstance(arguments, str):
				arguments = json.loads(arguments or "{}")
			task = arguments.get("moment") or {}
			return task if task.get("kind") == "workspace" else None
	return None


def _mismatches(document: dict, wanted: list[dict]) -> list[tuple[str, object]]:
	"""Each wanted field the document does not satisfy, with what it holds."""
	return [
		(field["field"], document.get(field["field"]))
		for field in wanted
		if not _satisfies(document.get(field["field"]), field.get("value"))
	]


def _satisfies(held, wanted: str | None) -> bool:
	if wanted is None:
		return held not in (None, "")
	try:
		return float(held) == float(wanted)
	except (TypeError, ValueError):
		return str(held or "").strip().casefold() == wanted.strip().casefold()


def _field_reads(field: str, value) -> str:
	label = field.replace("_", " ").capitalize()
	if value in (None, ""):
		return _("{0} is empty").format(label)
	return _("{0} is {1}").format(label, value)
