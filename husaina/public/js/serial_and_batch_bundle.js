// Copyright (c) 2025, Husaina and contributors
// For license information, please see license.txt

frappe.ui.form.on("Serial and Batch Bundle", {
    refresh(frm) {
        setup_print_button_handler(frm);
        
        // Add button with voucher_type as label, route to voucher_no doctype form
        if (frm.doc.voucher_type && frm.doc.voucher_no) {
            frm.add_custom_button(__(`Back to ${frm.doc.voucher_type}`), function() {
                let doctype = frm.doc.voucher_type;
                let docname = frm.doc.voucher_no;
                
                // Clear cached document and navigate to force fresh load
                frappe.model.clear_doc(doctype, docname);
                frappe.set_route("Form", doctype, docname);
            });
        }
    },


    distribution_type(frm) {
        if (frm.doc.distribution_type === "Equal Distribution") {
            frm.set_df_property("nos", "hidden", 0);
            frm.set_df_property("nos", "reqd", 1);
            if (frm.doc.nos && frm.doc.total_qty) {
                divide_qty(frm);
            }
        } else {
            frm.set_df_property("nos", "hidden", 1);
            frm.set_df_property("nos", "reqd", 0);
        }
    },

    nos(frm) {
        if (frm.doc.distribution_type === "Equal Distribution" && frm.doc.nos && frm.doc.total_qty) {
            divide_qty(frm);
        }
    },

    total_qty(frm) {
        if (frm.doc.distribution_type === "Equal Distribution" && frm.doc.nos && frm.doc.total_qty) {
            divide_qty(frm);
        }
    },

   
});

// Handle entries table for Manual Distribution
frappe.ui.form.on("Serial and Batch Entry", {
     // Handle row addition in entries table for Manual Distribution
     entries_add(frm, cdt, cdn) {
        if (frm.doc.distribution_type === "Manual Distribution" && frm.doc.item_code) {
            handle_manual_distribution_row_add(frm, cdt, cdn);
        }
    },
    
    // Handle row removal - delete batch if bundle is draft
    entries_remove(frm, cdt, cdn) {
        if (frm.doc.docstatus === 0) {  // Only if bundle is in draft
            let row = locals[cdt][cdn];
            if (row && row.batch_no) {
                delete_batch_on_row_remove(frm, row.batch_no);
            }
        }
    },
    
    qty(frm, cdt, cdn) {
        // Batch quantity will be updated on save/validate
        // No action needed here for Manual Distribution
    },

    batch_no(frm, cdt, cdn) {
        let row = locals[cdt][cdn];
        // Ensure qty is 1 when batch_no is set manually
        if (row.batch_no && (!row.qty || row.qty === 0)) {
            frappe.model.set_value(cdt, cdn, "qty", 1);
        }
    }
});

// Setup print button handler for entries table
function setup_print_button_handler(frm) {
    if (!frm.fields_dict.entries || !frm.fields_dict.entries.grid) {
        return;
    }

    // Remove existing handlers to prevent duplicates
    frm.fields_dict.entries.grid.wrapper.off('click', '.grid-row .btn[data-fieldname="print_flag"]');
    
    // Add click handler for print button
    frm.fields_dict.entries.grid.wrapper.on('click', '.grid-row .btn[data-fieldname="print_flag"]', function(e) {
        e.stopPropagation();
        let row_idx = $(e.currentTarget).closest('.grid-row').data('idx') - 1;
        
        if (row_idx >= 0 && frm.doc.entries && frm.doc.entries[row_idx]) {
            handle_print_button_click(frm, frm.doc.entries[row_idx]);
        }
    });
}

// Handle print button click
function handle_print_button_click(frm, row) {
    if (!row.batch_no) {
        frappe.msgprint({
            title: __("Validation Error"),
            message: __("Batch No is required"),
            indicator: "red"
        });
        return;
    }

    // First, fetch the custom_print_format from Item doctype
    frappe.db.get_value("Item", frm.doc.item_code, "custom_print_format", (item) => {
        let print_format = item.custom_print_format || frm.doc.p_format || "TAG";

        let payload = {
            doctype: "Item Batch",
            item: frm.doc.item_code,
            uom: frm.doc.custom_uom,
            coil_no:row.idx+1,
            date: frappe.datetime.get_today(),
            order_no: frm.doc.voucher_no || "",
            batch_no: row.batch_no,
            weight: row.qty || 0,
            uts: row.uts || "",
            barcode: row.batch_no,
            truck_number: frm.doc.truck_number || ""
        };

        frappe.call({
            method: "husaina.husaina.api.batch_creation.create_item_batch_and_get_pdf",
            args: {
                item_batch_data: payload,
                pdf_url_pattern: null,
                format_name: print_format,
                letterhead: "HUSAINA METAL INDUSTRIES"
            },
            callback: function (r) {
                if (!r.exc && r.message) {
                    let docname = r.message.item_batch_name;
                    let pdf_url = r.message.pdf_url;
                    
                    frappe.show_alert({
                        message: __("Batch Created: {0}", [docname]),
                        indicator: "green"
                    }, 3);

                    // Build printview URL dynamically
                    let base_url = window.location.origin;
                    let doctype_encoded = encodeURIComponent("Item Batch");
                    let name_encoded = encodeURIComponent(docname);
                    let format_encoded = encodeURIComponent(print_format);
                    let letterhead_encoded = encodeURIComponent("HUSAINA METAL INDUSTRIES");
                    let settings_encoded = encodeURIComponent("{}");
                    
                    let printview_url = `${base_url}/printview?doctype=${doctype_encoded}&name=${name_encoded}&trigger_print=1&format=${format_encoded}&no_letterhead=0&letterhead=${letterhead_encoded}&settings=${settings_encoded}&_lang=en`;
                    
                    // Always redirect user to the specific print URL
                    window.location.href = printview_url;
                }
            }
        });
    });
}

// Handle manual distribution row addition
function handle_manual_distribution_row_add(frm, cdt, cdn) {
    let row = locals[cdt][cdn];
    
    // Set default qty to 1
    if (!row.qty || row.qty === 0) {
        frappe.model.set_value(cdt, cdn, "qty", 1);
    }
    
    // Get existing batch numbers to avoid duplicates
    let existing_batches = (frm.doc.entries || [])
        .filter(e => e.batch_no && e.name !== cdn)
        .map(e => e.batch_no);
    
    // Auto-generate batch number
    frappe.call({
        method: "husaina.husaina.api.batch_creation.generate_batch_number",
        args: {
            item_code: frm.doc.item_code,
            existing_batches: existing_batches
        },
        callback: function(r) {
            if (!r.exc && r.message) {
                frappe.model.set_value(cdt, cdn, "batch_no", r.message);
                // Batch will be created during validation
            }
        }
    });
}

// Divide quantity equally
function divide_qty(frm) {
    if (!frm.doc.nos || frm.doc.nos < 1 || !frm.doc.total_qty) {
        return;
    }

    let total_qty = frm.doc.total_qty;
    let nos = frm.doc.nos;
    let each_qty = parseFloat((total_qty / nos).toFixed(2));

    // Collect batch numbers from existing entries before clearing (for bulk deletion)
    let batches_to_delete = [];
    if (frm.doc.docstatus === 0 && frm.doc.entries && frm.doc.entries.length > 0) {
        batches_to_delete = frm.doc.entries
            .filter(e => e.batch_no)
            .map(e => e.batch_no);
    }

    // Clear existing entries
    frm.clear_table("entries");
    frm.refresh_field("entries");

    // Delete batches from cleared entries if bundle is draft
    if (batches_to_delete.length > 0 && frm.doc.docstatus === 0) {
        delete_batches_for_bundle(frm, batches_to_delete);
    }

    // Generate batch numbers automatically for all rows
    generate_batch_numbers_for_rows(frm, nos, each_qty);
}

// Generate batch numbers for rows (optimized)
function generate_batch_numbers_for_rows(frm, nos, each_qty) {
    // First, create empty rows
    for (let i = 0; i < nos; i++) {
        let entry = frm.add_child("entries");
        entry.qty = each_qty;
    }
    frm.refresh_field("entries");

    // Generate batch numbers sequentially
    let generated_batches = [];
    let current_index = 0;

    function generate_next_batch() {
        if (current_index >= nos) {
            // All batch numbers generated, just refresh the field
            // Batches will be created during validation
            frm.refresh_field("entries");
            return;
        }

        frappe.call({
            method: "husaina.husaina.api.batch_creation.generate_batch_number",
            args: {
                item_code: frm.doc.item_code,
                existing_batches: generated_batches
            },
            callback: function(r) {
                if (!r.exc && r.message) {
                    let batch_no = r.message;
                    generated_batches.push(batch_no);
                    
                    if (frm.doc.entries && frm.doc.entries[current_index]) {
                        frappe.model.set_value(
                            "Serial and Batch Entry",
                            frm.doc.entries[current_index].name,
                            "batch_no",
                            batch_no
                        );
                    }
                    
                    current_index++;
                    generate_next_batch();
                } else {
                    frappe.msgprint({
                        title: __("Error"),
                        message: __("Error generating batch number: {0}", [r.exc || "Unknown error"]),
                        indicator: "red"
                    });
                }
            }
        });
    }

    generate_next_batch();
}

// Delete batch when row is removed
function delete_batch_on_row_remove(frm, batch_no) {
    if (!batch_no) {
        console.warn("No batch_no provided for deletion");
        return;
    }
    
    if (frm.doc.docstatus !== 0) {
        console.warn("Cannot delete batch - bundle is not in draft status");
        return;
    }

    console.log("Attempting to delete batch:", batch_no, "from bundle:", frm.doc.name);

    frappe.call({
        method: "husaina.husaina.api.batch_creation.delete_batches_for_bundle",
        args: {
            batch_numbers: [batch_no],
            bundle_name: frm.doc.name || null
        },
        callback: function(r) {
            if (r.exc) {
                console.error("Error deleting batch:", r.exc);
                frappe.show_alert({
                    message: __("Error deleting batch: {0}", [r.exc]),
                    indicator: "red"
                }, 5);
            } else if (r.message) {
                console.log("Batch deletion result:", r.message);
                if (r.message.deleted_batches && r.message.deleted_batches.length > 0) {
                    console.log("Successfully deleted batches:", r.message.deleted_batches);
                }
                if (r.message.failed_batches && r.message.failed_batches.length > 0) {
                    console.warn("Failed to delete batches:", r.message.failed_batches);
                    frappe.show_alert({
                        message: __("Could not delete batch: {0}", [r.message.failed_batches[0].reason || "Unknown error"]),
                        indicator: "orange"
                    }, 5);
                }
            }
        }
    });
}

// Delete batches for bundle (used for bulk deletion)
function delete_batches_for_bundle(frm, batch_numbers) {
    if (!batch_numbers || batch_numbers.length === 0 || frm.doc.docstatus !== 0) {
        return;
    }

    frappe.call({
        method: "husaina.husaina.api.batch_creation.delete_batches_for_bundle",
        args: {
            batch_numbers: batch_numbers,
            bundle_name: frm.doc.name || null
        },
        callback: function(r) {
            if (r.exc) {
                console.error("Error deleting batches:", r.exc);
            } else if (r.message) {
                if (r.message.failed_batches && r.message.failed_batches.length > 0) {
                    // Log failed deletions but don't block user
                    console.warn("Some batches could not be deleted:", r.message.failed_batches);
                }
            }
        }
    });
}

