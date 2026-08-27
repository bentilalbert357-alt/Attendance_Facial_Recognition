# **To Add Departments**
Go to your config.py and add it there

# **To Delete Employee**
<!-- Quick one-liner in VS Code terminal--> 
 python -c "from database import SessionLocal; import models, os; db = SessionLocal(); emp = db.query(models.Employee).filter(models.Employee.name == '*Albert*').first(); os.remove(emp.photo_path) if emp and emp.photo_path and os.path.exists(emp.photo_path) else None; db.delete(emp) if emp else None; db.commit(); print('Employee deleted successfully!')""



