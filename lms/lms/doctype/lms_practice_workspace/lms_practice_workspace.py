# Copyright (c) 2026, Frappe and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class LMSPracticeWorkspace(Document):
	def validate(self):
		from lms.lms.ai import workspaces

		kinds = {**workspaces.KINDS, **(frappe.get_hooks("lms_practice_workspace_kinds") or {})}
		if self.kind not in kinds:
			frappe.throw(_("No app on this site provides the kind {0}.").format(self.kind))
		self.site_url = (self.site_url or "").strip().rstrip("/")
