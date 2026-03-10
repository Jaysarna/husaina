# Copyright (c) 2025, Husaina and contributors
# For license information, please see license.txt

import frappe
import json
import os


def execute():
	"""Add custom fields to Serial and Batch Bundle and Serial and Batch Entry"""
	
	# Get the path to custom fields JSON following repo structure
	app_path = frappe.get_app_path("husaina")
	json_file_path = os.path.join(
		app_path,
		"husaina",
		"custom_stock",
		"customization",
		"serial_and_batch_bundle",
		"custom_fields.json"
	)
	
	# Read custom fields from JSON file
	with open(json_file_path, 'r') as f:
		custom_fields = json.load(f)
	
	# Add fields for each doctype
	for doctype, fields in custom_fields.items():
		for field in fields:
			create_custom_field(doctype, field)
	
	frappe.db.commit()


def create_custom_field(doctype, field_data):
	"""Create a custom field if it doesn't exist"""
	fieldname = field_data.get("fieldname")
	
	# Check if field already exists
	if frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fieldname}):
		frappe.log_error(f"Custom field {fieldname} already exists for {doctype}")
		return
	
	# Create custom field
	custom_field = frappe.get_doc({
		"doctype": "Custom Field",
		"dt": doctype,
		**field_data
	})
	custom_field.insert(ignore_permissions=True)
	frappe.log_error(f"Created custom field {fieldname} for {doctype}")

