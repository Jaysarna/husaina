# Copyright (c) 2025, Husaina and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from erpnext.stock.doctype.serial_and_batch_bundle.serial_and_batch_bundle import SerialandBatchBundle


class CustomSerialandBatchBundle(SerialandBatchBundle):
	def _validate_links(self):
		"""Override to create batches before link validation"""
		# Create batches before validating links
		self._create_batches_if_needed()
		# Commit batches so they're available for link validation
		frappe.db.commit()
		# Now call parent validation
		super()._validate_links()
	
	def before_insert(self):
		"""Create batches before insert so they exist during link validation"""
		self._create_batches_if_needed()
	
	def validate(self):
		"""Update batch quantities and warehouse when entry quantities change"""
		super().validate()
		# Also create batches during validate (for updates)
		self._create_batches_if_needed()


		self._update_batch_qty_and_warehouse()
	
	def _create_batches_if_needed(self):
		"""Create batches for all entries (both Equal Distribution and Manual Distribution)"""
		if self.entries and self.item_code:
			from erpnext.stock.doctype.batch.batch import make_batch
			from frappe import _dict
			
			for entry in self.entries:
				if entry.batch_no:
					# Ensure batch exists, create if it doesn't
					if not frappe.db.exists("Batch", entry.batch_no):
						batch_kwargs = _dict({
							"item": self.item_code,
							"batch_id": entry.batch_no,
						})
						# Only include warehouse if available (warehouse is optional)
						if getattr(self, "warehouse", None):
							batch_kwargs["warehouse"] = self.warehouse
						# Only include qty if available
						if getattr(entry, "qty", None) is not None:
							batch_kwargs["qty"] = entry.qty
						make_batch(batch_kwargs)
					# Note: Batch quantity is managed through Stock Ledger Entry
					# The entry qty will be used when creating the bundle
	
	def _update_batch_qty_and_warehouse(self):
		"""Update batch quantity and warehouse for all entries (robust version)."""
		if not self.entries:
			return

		try:
			batch_meta = frappe.get_meta("Batch")
		except Exception as e:
			frappe.log_error(f"Error loading Batch doctype meta: {str(e)}", "Batch Update Error")
			return

		has_warehouse_field = False
		has_qty_field = False
		qty_field = None

		try:
			has_warehouse_field = batch_meta.has_field("warehouse")
			if batch_meta.has_field("qty"):
				has_qty_field = True
				qty_field = "qty"
			elif batch_meta.has_field("batch_qty"):
				has_qty_field = True
				qty_field = "batch_qty"
		except Exception as e:
			frappe.log_error(f"Error checking Batch fields: {str(e)}", "Batch Update Error")

		for entry in self.entries:
			if not getattr(entry, "batch_no", None):
				continue

			if not frappe.db.exists("Batch", entry.batch_no):
				continue

			update_fields = {}

			# Only try to update warehouse if valid and present
			if has_warehouse_field and getattr(self, "warehouse", None):
				update_fields["warehouse"] = self.warehouse

			# Only update qty if available and entry.qty is not None or zero
			if has_qty_field and qty_field and getattr(entry, "qty", None) is not None:
				update_fields[qty_field] = entry.qty

			# Actually perform update, only if relevant fields exist
			if update_fields:
				try:
					frappe.db.set_value("Batch", entry.batch_no, update_fields)
				except Exception as e:
					frappe.log_error(
						f"Error updating batch {entry.batch_no}: {str(e)}",
						"Batch Update Error"
					)
					
	def after_insert(self):
		"""Link Serial and Batch Bundle to voucher item after creation"""
		self._link_to_voucher_item()
	
	def on_update(self):
		"""Ensure link is maintained when bundle is updated"""
		self._link_to_voucher_item()
	
	def on_submit(self):
		"""Recalculate batch quantities for all batches in entries after submission"""
		if not self.entries:
			return
		
		# Collect unique batch numbers from entries
		unique_batches = set()
		for entry in self.entries:
			if entry.batch_no:
				unique_batches.add(entry.batch_no)
		
		# Recalculate batch qty for each unique batch
		for batch_no in unique_batches:
			try:
				if frappe.db.exists("Batch", batch_no):
					batch_doc = frappe.get_doc("Batch", batch_no)
					# Call the recalculate_batch_qty method
					batch_doc.recalculate_batch_qty()
			except Exception as e:
				# Log error but don't block submission
				frappe.log_error(
					f"Error recalculating batch qty for {batch_no} in bundle {self.name}: {str(e)}",
					"Batch Qty Recalculation Error"
				)
	
	def _link_to_voucher_item(self):
		"""Update voucher item's serial_and_batch_bundle field"""
		if not self.voucher_type:
			return
		
		if not self.voucher_detail_no:
			return
		
		# Route to appropriate linking method based on voucher_type
		if self.voucher_type == "Purchase Receipt":
			self._link_to_purchase_receipt_item()
		elif self.voucher_type == "Stock Entry":
			self._link_to_stock_entry_item()
	
	def _link_to_purchase_receipt_item(self):
		"""Update Purchase Receipt Item's serial_and_batch_bundle field"""
		if not self.voucher_detail_no:
			return
		
		# Verify the Purchase Receipt Item exists
		if not frappe.db.exists("Purchase Receipt Item", self.voucher_detail_no):
			frappe.log_error(
				f"Purchase Receipt Item {self.voucher_detail_no} not found for bundle {self.name}",
				"Serial and Batch Bundle Link Error"
			)
			return
		
		try:
			# Update the Purchase Receipt Item's serial_and_batch_bundle field
			frappe.db.set_value("Purchase Receipt Item", self.voucher_detail_no, "serial_and_batch_bundle", self.name)
			frappe.db.set_value("Purchase Receipt Item", self.voucher_detail_no, "use_serial_batch_fields", 0)
			frappe.db.set_value("Purchase Receipt Item", self.voucher_detail_no, "qty", self.total_qty)
			frappe.db.set_value("Purchase Receipt Item", self.voucher_detail_no, "received_qty", self.total_qty)

			frappe.db.commit()
		except Exception as e:
			# Log error but don't block save
			frappe.log_error(
				f"Error linking bundle {self.name} to Purchase Receipt Item {self.voucher_detail_no}: {str(e)}",
				"Serial and Batch Bundle Link Error"
			)
	
	def _link_to_stock_entry_item(self):
		"""Update Stock Entry Detail's serial_and_batch_bundle field"""
		if not self.voucher_detail_no:
			return
		
		# Verify the Stock Entry Detail exists
		if not frappe.db.exists("Stock Entry Detail", self.voucher_detail_no):
			frappe.log_error(
				f"Stock Entry Detail {self.voucher_detail_no} not found for bundle {self.name}",
				"Serial and Batch Bundle Link Error"
			)
			return
		
		try:
			# Update the Stock Entry Detail's serial_and_batch_bundle field
			frappe.db.set_value("Stock Entry Detail", self.voucher_detail_no, "serial_and_batch_bundle", self.name)
			frappe.db.set_value("Stock Entry Detail", self.voucher_detail_no, "use_serial_batch_fields", 0)
			frappe.db.set_value("Stock Entry Detail", self.voucher_detail_no, "qty", self.total_qty)

			frappe.db.commit()
		except Exception as e:
			# Log error but don't block save
			frappe.log_error(
				f"Error linking bundle {self.name} to Stock Entry Detail {self.voucher_detail_no}: {str(e)}",
				"Serial and Batch Bundle Link Error"
			)

