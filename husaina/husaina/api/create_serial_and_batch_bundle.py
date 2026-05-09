import frappe
from frappe import _
from frappe.utils import flt
from husaina.husaina.api.batch_creation import generate_batch_number


@frappe.whitelist()
def create_serial_and_batch_bundle(purchase_receipt, item_row_name, item_code=None, warehouse=None, posting_date=None, posting_time=None, total_qty=None):
	"""
	Create Serial and Batch Bundle for Purchase Receipt Item.
	
	Args:
		purchase_receipt: Purchase Receipt name
		item_row_name: Purchase Receipt Item name (row identifier)
		item_code: Item code (optional, will be fetched from PR Item if not provided)
		warehouse: Warehouse (optional, will be fetched from PR Item if not provided)
		posting_date: Posting date (optional, will be fetched from PR if not provided)
		posting_time: Posting time (optional, will be fetched from PR if not provided)
		total_qty: Total quantity (optional, will be fetched from PR Item if not provided)
	"""
	if not purchase_receipt:
		frappe.throw(_("Purchase Receipt is required"))
	
	if not item_row_name:
		frappe.throw(_("Purchase Receipt Item is required"))
	
	# Get Purchase Receipt details
	pr_doc = frappe.get_doc("Purchase Receipt", purchase_receipt)
	
	# Get Purchase Receipt Item details
	pr_item = frappe.get_doc("Purchase Receipt Item", item_row_name)
	
	# Use provided values or fetch from documents
	item_code = item_code or pr_item.item_code
	warehouse = warehouse or pr_item.warehouse
	posting_date = posting_date or pr_doc.posting_date or frappe.utils.today()
	posting_time = posting_time or pr_doc.posting_time or frappe.utils.nowtime()
	total_qty = flt(total_qty or pr_item.qty)
	
	# Check if bundle already exists
	if pr_item.serial_and_batch_bundle:
		# Return existing bundle
		return frappe.get_doc("Serial and Batch Bundle", pr_item.serial_and_batch_bundle).as_dict()
	
	# Create new Serial and Batch Bundle
	bundle = frappe.new_doc("Serial and Batch Bundle")
	bundle.company = pr_doc.company
	bundle.item_code = item_code
	bundle.voucher_type = "Purchase Receipt"
	bundle.voucher_no = purchase_receipt
	bundle.voucher_detail_no = item_row_name
	bundle.type_of_transaction = "Inward"
	bundle.warehouse = warehouse
	bundle.posting_date = posting_date
	bundle.posting_time = posting_time
	bundle.has_serial_no = 0
	bundle.has_batch_no = 1
	bundle.total_qty = total_qty
	bundle.distribution_type = "Manual Distribution"

	# Create at least one entry (entries is mandatory)
	batch_no = generate_batch_number(item_code)
	bundle.append(
		"entries",
		{
			"batch_no": batch_no,
			"qty": total_qty,
			"warehouse": warehouse,
		},
	)
	bundle.insert()
	return bundle.as_dict()


@frappe.whitelist()
def create_serial_and_batch_bundle_for_stock_entry(stock_entry, item_row_name, item_code=None, source_warehouse=None, target_warehouse=None, posting_date=None, posting_time=None, total_qty=None, stock_entry_type=None):
	"""
	Create Serial and Batch Bundle for Stock Entry Detail.
	
	Args:
		stock_entry: Stock Entry name
		item_row_name: Stock Entry Detail name (row identifier)
		item_code: Item code (optional, will be fetched from SE Detail if not provided)
		source_warehouse: Source warehouse (optional, will be fetched from SE Detail if not provided)
		target_warehouse: Target warehouse (optional, will be fetched from SE Detail if not provided)
		posting_date: Posting date (optional, will be fetched from SE if not provided)
		posting_time: Posting time (optional, will be fetched from SE if not provided)
		total_qty: Total quantity (optional, will be fetched from SE Detail if not provided)
		stock_entry_type: Stock Entry Type (Material Transfer for Manufacture / Manufacture)
	"""
	if not stock_entry:
		frappe.throw(_("Stock Entry is required"))
	
	if not item_row_name:
		frappe.throw(_("Stock Entry Detail is required"))
	
	# Get Stock Entry details
	se_doc = frappe.get_doc("Stock Entry", stock_entry)
	
	# Get Stock Entry Detail details
	se_item = frappe.get_doc("Stock Entry Detail", item_row_name)
	
	# Use provided values or fetch from documents
	item_code = item_code or se_item.item_code
	source_warehouse = source_warehouse or se_item.s_warehouse
	target_warehouse = target_warehouse or se_item.t_warehouse
	posting_date = posting_date or se_doc.posting_date or frappe.utils.today()
	posting_time = posting_time or se_doc.posting_time or frappe.utils.nowtime()
	total_qty = flt(total_qty or se_item.qty)
	stock_entry_type = stock_entry_type or se_doc.stock_entry_type
	
	# Check if bundle already exists
	if se_item.serial_and_batch_bundle:
		# Return existing bundle
		return frappe.get_doc("Serial and Batch Bundle", se_item.serial_and_batch_bundle).as_dict()
	
	# Determine transaction type and warehouse based on stock_entry_type
	if stock_entry_type == "Material Transfer for Manufacture":
		type_of_transaction = "Outward"
		warehouse = source_warehouse
	elif stock_entry_type == "Manufacture":
		type_of_transaction = "Inward"
		warehouse = target_warehouse
	else:
		frappe.throw(_("Stock Entry Type must be 'Material Transfer for Manufacture' or 'Manufacture'"))
	
	# Create new Serial and Batch Bundle
	bundle = frappe.new_doc("Serial and Batch Bundle")
	bundle.company = se_doc.company
	bundle.item_code = item_code
	bundle.voucher_type = "Stock Entry"
	bundle.voucher_no = stock_entry
	bundle.voucher_detail_no = item_row_name
	bundle.type_of_transaction = type_of_transaction
	# Only set warehouse if available (warehouse is optional)
	if warehouse:
		bundle.warehouse = warehouse
	bundle.posting_date = posting_date
	bundle.posting_time = posting_time
	bundle.has_serial_no = 0
	bundle.has_batch_no = 1
	bundle.total_qty = total_qty
	bundle.distribution_type = "Manual Distribution"

	# Create entries (entries is mandatory). For outward, prefer existing batches.
	if type_of_transaction == "Outward":
		entries = _build_entries_for_outward(
			item_code=item_code,
			warehouse=warehouse,
			posting_date=posting_date,
			posting_time=posting_time,
			total_qty=total_qty,
		)
	else:
		entries = _build_entries_for_inward(item_code=item_code, warehouse=warehouse, total_qty=total_qty)

	for entry in entries:
		bundle.append("entries", entry)
	bundle.insert()
	return bundle.as_dict()


def _build_entries_for_inward(item_code, warehouse, total_qty):
	batch_no = generate_batch_number(item_code)
	return [
		{
			"batch_no": batch_no,
			"qty": flt(total_qty),
			"warehouse": warehouse,
		}
	]


def _build_entries_for_outward(item_code, warehouse, posting_date, posting_time, total_qty):
	if not warehouse:
		frappe.throw(_("Warehouse is required for outward transactions"))

	available_batches = get_available_batches_from_warehouse(
		item_code=item_code,
		warehouse=warehouse,
		posting_date=posting_date,
		posting_time=posting_time,
	)

	if not available_batches:
		frappe.throw(_("No available batches found in warehouse {0}").format(warehouse))

	remaining = flt(total_qty)
	entries = []
	for batch in available_batches:
		if remaining <= 0:
			break
		alloc_qty = min(flt(batch.get("available_qty") or 0), remaining)
		if alloc_qty <= 0:
			continue
		entries.append(
			{
				"batch_no": batch.get("batch_no"),
				"qty": alloc_qty,
				"warehouse": warehouse,
			}
		)
		remaining -= alloc_qty

	if remaining > 0:
		frappe.throw(
			_("Insufficient batch quantity in warehouse {0}. Remaining qty: {1}").format(
				warehouse, remaining
			)
		)

	return entries


@frappe.whitelist()
def get_available_batches_from_warehouse(item_code, warehouse, posting_date=None, posting_time=None):
	"""
	Get available batches for an item from a specific warehouse.
	
	Args:
		item_code: Item code
		warehouse: Warehouse name
		posting_date: Posting date (optional, defaults to today)
		posting_time: Posting time (optional, defaults to now)
	
	Returns:
		List of dictionaries with batch_no and available_qty
	"""
	if not item_code:
		frappe.throw(_("Item Code is required"))
	
	if not warehouse:
		frappe.throw(_("Warehouse is required"))
	
	posting_date = posting_date or frappe.utils.today()
	posting_time = posting_time or frappe.utils.nowtime()
	
	# Get available batches using Stock Ledger Entry
	from erpnext.stock.utils import get_stock_balance
	
	# Get all batches for this item
	batches = frappe.get_all(
		"Batch",
		filters={"item": item_code},
		fields=["name", "batch_id"]
	)
	
	available_batches = []
	
	for batch in batches:
		# Get available quantity in the warehouse
		available_qty = get_stock_balance(
			item_code,
			warehouse,
			posting_date=posting_date,
			posting_time=posting_time,
			batch_no=batch.name
		)
		
		if available_qty > 0:
			available_batches.append({
				"batch_no": batch.name,
				"batch_id": batch.batch_id,
				"available_qty": available_qty
			})
	
	# Sort by batch_no for consistency
	available_batches.sort(key=lambda x: x["batch_no"])
	
	return available_batches


def auto_submit_stock_entry_bundles(doc, method):
	"""
	Auto-submit all Serial and Batch Bundles linked to Stock Entry Detail rows when Stock Entry is submitted.
	
	Args:
		doc: Stock Entry document
		method: Method name (on_submit)
	"""
	if not doc.items:
		return
	
	# Collect all bundle names from items
	bundle_names = []
	for item in doc.items:
		if item.serial_and_batch_bundle:
			bundle_names.append(item.serial_and_batch_bundle)
	
	if not bundle_names:
		return
	
	# Submit each bundle
	for bundle_name in bundle_names:
		try:
			bundle_doc = frappe.get_doc("Serial and Batch Bundle", bundle_name)
			
			# Only submit if bundle is in draft status
			if bundle_doc.docstatus == 0:
				bundle_doc.submit()
				frappe.db.commit()
		except Exception as e:
			# Log error but don't block Stock Entry submission
			frappe.log_error(
				f"Error auto-submitting bundle {bundle_name} for Stock Entry {doc.name}: {str(e)}",
				"Stock Entry Bundle Auto-Submit Error"
			)
