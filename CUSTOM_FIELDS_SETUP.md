# Custom Fields Setup for Serial and Batch Bundle

## Custom Fields Required

### Serial and Batch Bundle Doctype

Add the following custom fields via **Customize Form** in Frappe:

1. **truck_number**
   - Field Type: Data
   - Label: Truck Number
   - Required: Yes
   - Insert After: (any appropriate field)

2. **distribution_type**
   - Field Type: Select
   - Label: Distribution Type
   - Options: 
     ```
     Equal Distribution
     Manual Distribution
     ```
   - Default: Equal Distribution
   - Required: Yes
   - Insert After: truck_number

3. **nos**
   - Field Type: Int
   - Label: NOS
   - Required: Yes (when distribution_type = "Equal Distribution")
   - Depends On: `eval:doc.distribution_type == "Equal Distribution"`
   - Insert After: distribution_type

### Serial and Batch Entry (Child Table)

Add the following custom fields via **Customize Form**:

1. **uts**
   - Field Type: Data
   - Label: UTS
   - Insert After: batch_no (or appropriate field)

2. **print_flag**
   - Field Type: Button
   - Label: Print
   - Insert After: uts

## Steps to Add Custom Fields

1. Go to **Customize Form** in Frappe
2. Select **Serial and Batch Bundle** doctype
3. Click **Add Custom Field**
4. Add each field as specified above
5. Save and repeat for **Serial and Batch Entry** child table

## Notes

- Custom fields are stored in the database and will be automatically included in the doctype
- The JavaScript and Python code will work once these fields are added
- After adding fields, run: `bench --site all migrate` to update the database schema
