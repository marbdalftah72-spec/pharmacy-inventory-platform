# Data model

- **Drug** — `sku` (unique, normalized upper-case), name, generic name,
  dosage form, unit price, optional barcode (unique), manufacturer, strength,
  storage class (`ambient`, `refrigerated`, `frozen`, `controlled_room`),
  `prescription_required`, `controlled`, reorder level/quantity, active flag.
- **Batch** — lot-level stock for one SKU: quantity, reserved quantity,
  expiry/manufacture dates, unit cost, supplier reference, quarantine flag.
  Available = quantity − reserved; usable stock excludes expired and
  quarantined batches.
- **Supplier** — name (unique), contact details, lead time in days, running
  average rating with count, active flag.
- **PurchaseOrder** — supplier, lines (SKU, quantity, unit cost, received),
  status lifecycle `draft → submitted → approved → partially_received →
  received`, or `cancelled` from any non-final state.
- **Sale** — SKU, quantity, unit price snapshot, discount/tax percentages,
  computed subtotal/discount/tax/total, customer and prescription references,
  and the FEFO batch allocations that funded it.
- **PrescriptionRecord** — reference (unique), SKU, prescribed quantity,
  issued/expiry dates, refills allowed/used, patient/prescriber references.
- **User** — username/email (unique), role (`admin`, `pharmacist`,
  `technician`, `auditor`, `viewer`), PBKDF2 credential hash, active flag.
- **AuditEvent / Notification** — append-only operational records.

Snapshots (`storage.py`) serialize all of the above plus configuration into a
single versioned JSON document.
