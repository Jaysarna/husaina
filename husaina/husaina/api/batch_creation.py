# Copyright (c) 2024, Husaina and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import parse_json
from erpnext.stock.doctype.batch.batch import make_batch


@frappe.whitelist()
def generate_batch_number(item_code, existing_batches=None):
	"""
	Generate batch number based on item's custom series field.
	Uses Frappe's naming series system to generate sequential batch numbers.
	"""
	if not item_code:
		frappe.throw(_("Item Code is required"))
	
	# Get item details and custom series field
	item = frappe.get_cached_value(
		"Item",
		item_code,
		["item_code", "batch_number_series", "batch_series", "naming_series", "item_series"],
		as_dict=1
	)
	
	if not item:
		frappe.throw(_("Item {0} not found").format(item_code))
	
	# Try to get series from batch_number_series first, then fallback to other field names
	series = item.get("batch_number_series") or item.get("batch_series") or item.get("item_series") or item.get("naming_series")
	
	if not series:
		# Fallback to standard batch naming
		from erpnext.stock.doctype.batch.batch import _get_batch_prefix
		series = _get_batch_prefix() or "BATCH-"
	
	# Get all existing batches for this item to find the highest number
	existing_batch_nos = []
	if existing_batches:
		existing_batch_nos.extend(existing_batches)
	
	# Get existing batches from database for this item
	db_batches = frappe.get_all(
		"Batch",
		filters={"item": item_code},
		fields=["name"],
		order_by="creation DESC",
		limit=100
	)
	for batch in db_batches:
		if batch.name not in existing_batch_nos:
			existing_batch_nos.append(batch.name)
	
	# Extract the numeric part from existing batches to find the next number
	import re
	max_num = 0
	series_prefix = None
	
	# Try to extract pattern from series (e.g., WR/5.5/1006.#####)
	# Find the numeric placeholder pattern
	series_pattern = series
	
	# Extract prefix before the numeric part
	# For pattern like "WR/5.5/1006.#####", we want "WR/5.5/1006."
	match = re.search(r'\.*#+$', series)
	if match:
		series_prefix = series[:match.start()]
		padding = len(match.group().replace('.', ''))
	else:
		# Fallback: try to find last number in series
		match = re.search(r'(\d+)$', series)
		if match:
			series_prefix = series[:match.start()]
			padding = len(match.group(1))
		else:
			series_prefix = series
			padding = 5
	
	# Find highest number from existing batches
	for batch_name in existing_batch_nos:
		if series_prefix and batch_name.startswith(series_prefix):
			# Extract number after prefix
			num_part = batch_name[len(series_prefix):]
			match = re.search(r'^(\d+)', num_part)
			if match:
				try:
					num = int(match.group(1))
					if num > max_num:
						max_num = num
				except ValueError:
					pass
	
	# Generate next batch number
	next_num = max_num + 1
	batch_no = f"{series_prefix}{str(next_num).zfill(padding)}"
	
	# Verify it doesn't exist (safety check)
	max_attempts = 100
	attempt = 0
	while (existing_batches and batch_no in existing_batches) or frappe.db.exists("Batch", batch_no):
		attempt += 1
		if attempt > max_attempts:
			frappe.throw(_("Unable to generate unique batch number after {0} attempts").format(max_attempts))
		next_num += 1
		batch_no = f"{series_prefix}{str(next_num).zfill(padding)}"
	
	return batch_no


@frappe.whitelist()
def create_batches_for_item(item_code, batch_details):
	"""
	Create Batch doctype records for given batch numbers if they don't exist.
	
	Args:
		item_code: Item code
		batch_details: List of batch details with batch_no (can be list or JSON string)
	"""
	# Parse JSON string if needed (Frappe API may pass it as string)
	if isinstance(batch_details, str):
		batch_details = parse_json(batch_details)
	
	created_batches = []
	
	for batch_detail in batch_details:
		batch_no = batch_detail.get("batch_no")
		if not batch_no:
			continue
		
		# Check if batch exists
		if not frappe.db.exists("Batch", batch_no):
			# Create batch - make_batch expects a dict-like object with 'item' attribute
			from frappe import _dict
			batch_kwargs = _dict({
				"item": item_code,
				"batch_id": batch_no
			})
			batch_doc = make_batch(batch_kwargs)
			created_batches.append(batch_no)
		else:
			created_batches.append(batch_no)
	
	return created_batches


@frappe.whitelist()
def create_item_batch_and_get_pdf(item_batch_data, pdf_url_pattern=None, format_name="TAG", letterhead="HUSAINA METAL INDUSTRIES"):
	"""
	Create Item Batch doctype record and return PDF URL.
	
	Args:
		item_batch_data: Dictionary with Item Batch fields (can be dict or JSON string)
		pdf_url_pattern: Custom URL pattern for PDF (optional)
		format_name: Print format name (default: "TAG")
		letterhead: Letterhead name (default: "HUSAINA METAL INDUSTRIES")
	"""
	if not item_batch_data:
		frappe.throw(_("Item Batch data is required"))
	
	# Parse JSON string if needed (Frappe API may pass it as string)
	if isinstance(item_batch_data, str):
		item_batch_data = parse_json(item_batch_data)
	
	# Create Item Batch record
	item_batch = frappe.new_doc("Item Batch")
	
	# Set fields from data
	for key, value in item_batch_data.items():
		if hasattr(item_batch, key):
			setattr(item_batch, key, value)
	
	item_batch.insert()
	
	# Generate PDF URL
	if pdf_url_pattern:
		# Replace placeholders in URL pattern
		pdf_url = pdf_url_pattern.replace("{name}", item_batch.name)
		pdf_url = pdf_url.replace("{doctype}", "Item Batch")
		pdf_url = pdf_url.replace("{format}", format_name)
		pdf_url = pdf_url.replace("{letterhead}", letterhead)
	else:
		# Default custom URL pattern based on provided format
		import urllib.parse
		doctype_encoded = urllib.parse.quote("Item Batch")
		name_encoded = urllib.parse.quote(item_batch.name)
		format_encoded = urllib.parse.quote(format_name)
		letterhead_encoded = urllib.parse.quote(letterhead)
		settings_encoded = urllib.parse.quote("{}")
		
		pdf_url = (
			f"/api/method/frappe.utils.print_format.download_pdf"
			f"?doctype={doctype_encoded}"
			f"&name={name_encoded}"
			f"&format={format_encoded}"
			f"&no_letterhead=0"
			f"&letterhead={letterhead_encoded}"
			f"&settings={settings_encoded}"
			f"&_lang=en"
		)
	
	return {
		"item_batch_name": item_batch.name,
		"pdf_url": pdf_url
	}


@frappe.whitelist()
def delete_batches_for_bundle(batch_numbers, bundle_name=None):
	"""
	Delete Batch documents when rows are removed from Serial and Batch Bundle.
	Only deletes batches if the bundle is in draft status.
	
	Args:
		batch_numbers: List of batch numbers to delete (can be list or JSON string)
		bundle_name: Optional bundle name to verify draft status
	"""
	if not batch_numbers:
		return {"success": True, "message": "No batches to delete"}
	
	# Parse JSON string if needed
	if isinstance(batch_numbers, str):
		batch_numbers = parse_json(batch_numbers)
	
	# Filter out empty batch numbers
	batch_numbers = [b for b in batch_numbers if b]
	
	if not batch_numbers:
		return {"success": True, "message": "No valid batches to delete"}
	
	# Check bundle status if bundle_name is provided
	if bundle_name:
		if not frappe.db.exists("Serial and Batch Bundle", bundle_name):
			return {"success": False, "message": "Bundle not found"}
		
		bundle_docstatus = frappe.db.get_value("Serial and Batch Bundle", bundle_name, "docstatus")
		if bundle_docstatus != 0:
			return {
				"success": False,
				"message": "Cannot delete batches. Bundle is not in draft status."
			}
	
	deleted_batches = []
	failed_batches = []
	
	for batch_no in batch_numbers:
		if not batch_no:
			continue
		
		# Check if batch exists
		if not frappe.db.exists("Batch", batch_no):
			# Batch doesn't exist, skip silently
			continue
		
		# Check if batch is used in submitted transactions
		# Check Stock Ledger Entry for submitted transactions
		sle_exists = frappe.db.exists(
			"Stock Ledger Entry",
			{
				"batch_no": batch_no,
				"docstatus": 1  # Submitted
			}
		)
		
		if sle_exists:
			failed_batches.append({
				"batch_no": batch_no,
				"reason": "Batch is used in submitted transactions"
			})
			continue
		
		# Check if batch is used in other submitted Serial and Batch Bundles
		# Only check other bundles (exclude current bundle if provided)
		has_submitted_bundle = False
		
		# Query for all bundles using this batch
		all_bundles = frappe.get_all(
			"Serial and Batch Entry",
			filters={"batch_no": batch_no},
			fields=["parent"],
			group_by="parent"
		)
		
		# Check each bundle to see if it's submitted (and not the current bundle)
		for entry in all_bundles:
			# Skip current bundle
			if bundle_name and entry.parent == bundle_name:
				continue
			
			# Check if this bundle is submitted
			parent_docstatus = frappe.db.get_value(
				"Serial and Batch Bundle",
				entry.parent,
				"docstatus"
			)
			if parent_docstatus == 1:  # Submitted
				has_submitted_bundle = True
				failed_batches.append({
					"batch_no": batch_no,
					"reason": f"Batch is used in submitted bundle: {entry.parent}"
				})
				break
		
		# Delete batch if not used in submitted bundles
		if not has_submitted_bundle:
			try:
				# Check if batch still exists (might have been deleted already)
				if frappe.db.exists("Batch", batch_no):
					frappe.delete_doc("Batch", batch_no, force=1)
					deleted_batches.append(batch_no)
				else:
					# Batch already deleted, consider it successful
					deleted_batches.append(batch_no)
			except Exception as e:
				frappe.log_error(f"Error deleting batch {batch_no}: {str(e)}", "Batch Deletion Error")
				failed_batches.append({
					"batch_no": batch_no,
					"reason": str(e)
				})
	
	frappe.db.commit()
	
	return {
		"success": len(failed_batches) == 0,
		"deleted_batches": deleted_batches,
		"failed_batches": failed_batches,
		"message": f"Deleted {len(deleted_batches)} batch(es). {len(failed_batches)} failed."
	}

