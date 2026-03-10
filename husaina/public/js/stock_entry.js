// Copyright (c) 2025, Husaina and contributors
// For license information, please see license.txt

frappe.ui.form.on("Stock Entry", {
    refresh(frm) {
        // Add buttons to items table based on stock_entry_type
        if (frm.doc.stock_entry_type && frm.doc.items) {
            // Use setTimeout to ensure grid is fully rendered
            setTimeout(() => {
                add_batch_buttons_to_items(frm);
            }, 100);
        }
    },

    stock_entry_type(frm) {
        // Refresh buttons when stock entry type changes
        if (frm.doc.items && frm.doc.items.length > 0) {
            setTimeout(() => {
                add_batch_buttons_to_items(frm);
            }, 100);
        }
    },

    items_add(frm, cdt, cdn) {
        // Add button when new row is added
        if (frm.doc.stock_entry_type) {
            setTimeout(() => {
                add_batch_button_to_row(frm, cdn);
            }, 100);
        }
    },

    items_remove(frm, cdt, cdn) {
        // Button will be removed automatically when row is removed
    }
});

frappe.ui.form.on("Stock Entry Detail", {
    custom_get_batch(frm, cdt, cdn) {
        // Handle "Get Batch" for Material Transfer for Manufacture
        handle_get_batch(frm, cdt, cdn);
    },

    custom_make_batch(frm, cdt, cdn) {
        // Handle "Make Batch" for Manufacture
        handle_make_batch(frm, cdt, cdn);
    }
});

// Add batch buttons to all items in the table
function add_batch_buttons_to_items(frm) {
    if (!frm.doc.items || frm.doc.items.length === 0) {
        return;
    }

    // Check if grid exists and is initialized
    if (!frm.fields_dict.items || !frm.fields_dict.items.grid || !frm.fields_dict.items.grid.grid_rows) {
        return;
    }

    // Remove existing buttons first
    frm.fields_dict.items.grid.grid_rows.forEach((row) => {
        // Add null check for $wrapper
        if (row && row.$wrapper) {
            let button_wrapper = row.$wrapper.find('.custom-batch-button-wrapper');
            if (button_wrapper.length) {
                button_wrapper.remove();
            }
        }
    });

    // Add buttons to each row
    frm.doc.items.forEach((item) => {
        if (item.name) {
            add_batch_button_to_row(frm, item.name);
        }
    });
}

// Add batch button to a specific row
function add_batch_button_to_row(frm, cdn) {
    // Check if locals object exists for Stock Entry Detail
    if (!locals || !locals["Stock Entry Detail"]) {
        return;
    }
    
    // Check if the row exists in locals
    if (!locals["Stock Entry Detail"][cdn]) {
        return;
    }
    
    let row = locals["Stock Entry Detail"][cdn];
    if (!row) {
        return;
    }

    // Determine which button to show based on stock_entry_type
    let stock_entry_type = frm.doc.stock_entry_type;
    let button_label = "";
    let button_field = "";

    if (stock_entry_type === "Material Transfer for Manufacture") {
        button_label = __("Get Batch");
        button_field = "custom_get_batch";
    } else if (stock_entry_type === "Manufacture") {
        button_label = __("Make Batch");
        button_field = "custom_make_batch";
    } else {
        // Don't show button for other stock entry types
        return;
    }

    // Add grid existence check
    if (!frm.fields_dict.items || !frm.fields_dict.items.grid || !frm.fields_dict.items.grid.grid_rows_by_docname) {
        return;
    }

    // Get the grid row
    let grid_row = frm.fields_dict.items.grid.grid_rows_by_docname[cdn];
    if (!grid_row || !grid_row.$wrapper) {
        return;
    }

    // Check if button already exists
    let existing_button_wrapper = grid_row.$wrapper.find('.custom-batch-button-wrapper');
    if (existing_button_wrapper.length > 0) {
        // Update existing button
        let existing_button = existing_button_wrapper.find('button');
        if (existing_button.length) {
            // Update button label
            existing_button.text(button_label);
            // Update data attributes
            existing_button.attr('data-fieldname', button_field);
            existing_button.attr('data-cdn', cdn);
            // Remove old click handlers and add new one
            existing_button.off('click').on('click', function(e) {
                e.stopPropagation();
                e.preventDefault();
                if (button_field === "custom_get_batch") {
                    handle_get_batch(frm, "Stock Entry Detail", cdn);
                } else if (button_field === "custom_make_batch") {
                    handle_make_batch(frm, "Stock Entry Detail", cdn);
                }
            });
            // Ensure button is visible
            existing_button_wrapper.show();
        }
        return;
    }

    // Find a suitable column to add the button (preferably the last visible column)
    let row_wrapper = grid_row.$wrapper;
    let grid_body = row_wrapper.closest('.grid-body');
    
    // Try to find the last data cell in the row
    let cells = row_wrapper.find('.grid-row .data-row');
    let last_cell = cells.last();
    
    // If no data cells found, try to append to the row wrapper
    if (last_cell.length === 0) {
        last_cell = row_wrapper.find('.grid-row').first();
    }

    // Create button wrapper
    let button_wrapper = $(`
        <div class="custom-batch-button-wrapper" style="display: inline-block; margin-left: 10px; vertical-align: middle;">
            <button class="btn btn-xs btn-primary" data-fieldname="${button_field}" data-cdn="${cdn}" type="button">
                ${button_label}
            </button>
        </div>
    `);

    // Append button to the last cell or row
    if (last_cell.length) {
        last_cell.append(button_wrapper);
    } else {
        // Fallback: append to row wrapper
        row_wrapper.append(button_wrapper);
    }

    // Add click handler
    button_wrapper.find('button').on('click', function(e) {
        e.stopPropagation();
        e.preventDefault();
        if (button_field === "custom_get_batch") {
            handle_get_batch(frm, "Stock Entry Detail", cdn);
        } else if (button_field === "custom_make_batch") {
            handle_make_batch(frm, "Stock Entry Detail", cdn);
        }
    });
}

// Handle "Get Batch" for Material Transfer for Manufacture
function handle_get_batch(frm, cdt, cdn) {
    if (frm.doc.__islocal) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Please save the Stock Entry first"),
            indicator: "orange"
        });
        return;
    }

    let row = locals[cdt][cdn];

    if (!row.item_code) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Item Code is required"),
            indicator: "red"
        });
        return;
    }

    // Check if Serial and Batch Bundle exists for this Stock Entry Detail
    if (row.serial_and_batch_bundle) {
        // Open existing bundle
        frappe.set_route("Form", "Serial and Batch Bundle", row.serial_and_batch_bundle);
    } else {
        // Create new Serial and Batch Bundle via backend API
        frappe.call({
            method: "husaina.husaina.api.create_serial_and_batch_bundle.create_serial_and_batch_bundle_for_stock_entry",
            args: {
                stock_entry: frm.doc.name,
                item_row_name: cdn,
                item_code: row.item_code,
                source_warehouse: row.s_warehouse,
                target_warehouse: row.t_warehouse,
                posting_date: frm.doc.posting_date || frappe.datetime.get_today(),
                posting_time: frm.doc.posting_time || frappe.datetime.now_time(),
                total_qty: row.qty,
                stock_entry_type: frm.doc.stock_entry_type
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

// Handle "Make Batch" for Manufacture
function handle_make_batch(frm, cdt, cdn) {
    if (frm.doc.__islocal) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Please save the Stock Entry first"),
            indicator: "orange"
        });
        return;
    }

    let row = locals[cdt][cdn];

    if (!row.item_code) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Item Code is required"),
            indicator: "red"
        });
        return;
    }

    if (!row.t_warehouse) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Target Warehouse is required for Manufacture"),
            indicator: "red"
        });
        return;
    }

    // Check if Serial and Batch Bundle exists for this Stock Entry Detail
    if (row.serial_and_batch_bundle) {
        // Open existing bundle
        frappe.set_route("Form", "Serial and Batch Bundle", row.serial_and_batch_bundle);
    } else {
        // Create new Serial and Batch Bundle via backend API
        frappe.call({
            method: "husaina.husaina.api.create_serial_and_batch_bundle.create_serial_and_batch_bundle_for_stock_entry",
            args: {
                stock_entry: frm.doc.name,
                item_row_name: cdn,
                item_code: row.item_code,
                source_warehouse: row.s_warehouse,
                target_warehouse: row.t_warehouse,
                posting_date: frm.doc.posting_date || frappe.datetime.get_today(),
                posting_time: frm.doc.posting_time || frappe.datetime.now_time(),
                total_qty: row.qty,
                stock_entry_type: frm.doc.stock_entry_type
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
