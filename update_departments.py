# update_departments.py
from database import SessionLocal
import models

db = SessionLocal()

# Example: map old names to new ones
department_mapping = {
    "IT Support": "BTS",
    "Customer Support": "Customer Service",
    "Quality Assurance": "Quality Assurance Department (QAD)",}

for old_name, new_name in department_mapping.items():
    updated = db.query(models.Employee).filter(models.Employee.department == old_name).update({"department": new_name})
    print(f"Updated {updated} employee(s) from '{old_name}' to '{new_name}'.")

db.commit()
db.close()