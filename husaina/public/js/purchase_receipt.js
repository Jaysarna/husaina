frappe.ui.form.on("Purchase Receipt Item", {
    custom_make_batch(frm, cdt, cdn) {
        if (frm.doc.__islocal) {
            frappe.msgprint("Please save the purchase receipt first");
            return;
        }
        let row = locals[cdt][cdn];

        // Check if Serial and Batch Bundle exists for this Purchase Receipt Item
        if (row.serial_and_batch_bundle) {
            // Open existing bundle
            frappe.set_route("Form", "Serial and Batch Bundle", row.serial_and_batch_bundle);
        } else {
            // Create new Serial and Batch Bundle via backend API
            frappe.call({
                method: "husaina.husaina.api.create_serial_and_batch_bundle.create_serial_and_batch_bundle",
                args: {
                    purchase_receipt: frm.doc.name,
                    item_row_name: cdn,
                    item_code: row.item_code,
                    warehouse: row.warehouse,
                    posting_date: frm.doc.posting_date || frappe.datetime.get_today(),
                    posting_time: frm.doc.posting_time || frappe.datetime.now_time(),
                    total_qty: row.qty
                },
                callback: function (r) {
                    if (!r.exc && r.message) {
                        let new_doc = frappe.model.sync(r.message)[0];
                        frappe.set_route("Form", "Serial and Batch Bundle", new_doc.name);
                    } else if (r.exc) {
                        frappe.msgprint({
                            title: __("Error"),
                            message: __("Error creating Serial and Batch Bundle: {0}", [r.exc]),
                            indicator: "red"
                        });
                    }
                }
            });
        }
    }
});
