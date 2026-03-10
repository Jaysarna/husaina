# Copyright (c) 2025, tranqwality and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from io import BytesIO
import barcode
from barcode.writer import ImageWriter
import base64


class ItemBatch(Document):
	def get_barcode_image(self) -> str:
		"""Generate Code39 barcode image from batch_no and return as base64 string"""
		if not self.batch_no:
			return ""
		
		try:
			# Initialize the barcode class for Code39
			CODE39 = barcode.get_barcode_class("code39")
			
			# Create a BytesIO buffer to hold the barcode image
			buffer = BytesIO()
			
			# Generate the barcode and write it to the buffer
			CODE39(self.batch_no, writer=ImageWriter()).write(buffer)
			
			# Encode the image to base64
			img_str = base64.b64encode(buffer.getvalue()).decode()
			
			# Close the buffer
			buffer.close()
			
			return img_str
		except Exception as e:
			frappe.log_error(
				f"Error generating barcode for batch {self.batch_no}: {str(e)}",
				"Item Batch Barcode Generation Error"
			)
			return ""
